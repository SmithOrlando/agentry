from datetime import datetime, timezone

from flask import current_app, g, jsonify, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .. import i18n
from ..db import insert, jdump, query_one, update, utcnow
from ..security import check_password, csrf_token, hash_password, login_required
from ..services import mailer, platform
from ..services.platform import STARTER_AGENTS
from ..services.settings import DEFAULT_HOURS, audit, update_section
from . import body, bp, err


def _login(user_id: int):
    session.clear()
    session["uid"] = user_id
    session.permanent = True
    csrf_token()
    update("users", user_id, {"last_active_at": utcnow()})


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="agentry-verify-email")


def send_verification(user: dict) -> bool:
    """Email a verification link. Returns False (and logs) if it couldn't be sent."""
    token = _serializer().dumps({"uid": user["id"], "email": user["email"]})
    link = f"{current_app.config['FRONTEND_URL']}/verify?token={token}"
    hours = current_app.config["VERIFY_TOKEN_HOURS"]
    lang = user.get("language") or (query_one("SELECT language FROM users WHERE id = ?", [user["id"]]) or {}).get("language")
    subject, text, html = mailer.verification_email(user["name"], link, hours, i18n.normalize(lang) or "en")
    update("users", user["id"], {"verification_sent_at": utcnow()})
    try:
        mailer.send(user["email"], subject, text, html)
        return True
    except mailer.MailError as exc:
        current_app.logger.error("verification email to %s not sent: %s", user["email"], exc)
        return False


def _new_workspace(name: str, workspace: str) -> int:
    """A workspace with the admin's starter agents; the default agent answers new chats."""
    starters = platform.get("agents")
    wsid = insert("workspaces", {"name": (workspace or f"{name}'s workspace").strip()[:120],
                                 "business_hours": jdump(DEFAULT_HOURS), "created_at": utcnow(),
                                 "away_message": "Thanks for your message! We're closed right now and will reply when we open."})
    now, first_id, default_id = utcnow(), None, None
    for a in starters["starters"] or STARTER_AGENTS:
        if not (a.get("name") or "").strip():
            continue
        aid = insert("agents", {"workspace_id": wsid, "name": a["name"].strip()[:80],
                                "description": (a.get("description") or "")[:200], "color": a.get("color") or "#1F6FEB",
                                "instructions": a.get("instructions") or "", "active": 1, "created_at": now, "updated_at": now})
        first_id = first_id or aid
        if a["name"].strip() == starters["default_agent"]:
            default_id = aid
    default_id = default_id or first_id  # the named default, else the first starter
    mode = starters["default_mode"] if starters["default_mode"] in ("auto", "draft", "off") else "draft"
    update_section(wsid, "whatsapp_settings", {"default_agent_id": default_id, "default_mode": mode})
    return wsid


@bp.post("/auth/register")
def register():
    """Create a workspace and its owner (or join one with an invite token).

    The very first account on a fresh install becomes the platform admin. When email
    verification is on (Admin › Sign-up, and email is set up), the account must confirm
    its address before it can sign in.
    """
    d = body()
    email = (d.get("email") or "").strip().lower()
    password = d.get("password") or ""
    name = (d.get("name") or "").strip()[:80] or email.split("@")[0]
    language = i18n.normalize(d.get("language")) or i18n.current_lang()
    if "@" not in email or "." not in email.split("@")[-1] or len(password) < 8:
        return err("Enter a valid email and a password of at least 8 characters")
    if query_one("SELECT id FROM users WHERE email = ?", [email]):
        return err("An account with this email already exists", 409)
    first_user = not query_one("SELECT id FROM users LIMIT 1")
    token = d.get("invite_token")
    now = utcnow()
    if token:
        inv = query_one("SELECT * FROM invites WHERE token = ? AND accepted_at IS NULL", [token])
        if not inv or inv["email"].lower() != email:
            return err("This invite is invalid or was already used", 400)
        sent = datetime.strptime(inv["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - sent).days >= current_app.config["INVITE_EXPIRY_DAYS"]:
            return err("This invite has expired. Ask the person who invited you to send a new one.", 400, code="invite_expired")
        # The invite was made out to this address by a workspace admin, so it counts as verified.
        uid = insert("users", {"workspace_id": inv["workspace_id"], "email": email, "name": name,
                               "password_hash": hash_password(password), "role": inv["role"],
                               "created_at": now, "email_verified_at": now, "language": language})
        update("invites", inv["id"], {"accepted_at": now})
        audit(inv["workspace_id"], uid, "joined workspace", email)
    else:
        if not first_user and not platform.registration_open() and not current_app.config.get("_CLI_REGISTER"):
            return err("Sign-ups are closed. Ask the platform admin for an account.", 403)
        verify = platform.verification_required() and not first_user and not current_app.config.get("_CLI_REGISTER")
        wsid = _new_workspace(name, d.get("workspace") or "")
        uid = insert("users", {"workspace_id": wsid, "email": email, "name": name,
                               "password_hash": hash_password(password), "role": "owner", "created_at": now,
                               "email_verified_at": None if verify else now,
                               "is_platform_admin": 1 if first_user else 0, "language": language})
        audit(wsid, uid, "created workspace")
        if verify:
            sent = send_verification(query_one("SELECT id, email, name FROM users WHERE id = ?", [uid]))
            return jsonify(ok=True, verify_required=True, email=email, email_sent=sent)
    _login(uid)
    return jsonify(ok=True, verify_required=False)


@bp.post("/auth/login")
def login():
    d = body()
    user = query_one("SELECT * FROM users WHERE email = ?", [(d.get("email") or "").strip().lower()])
    if not user or not check_password(user["password_hash"], d.get("password") or ""):
        return err("Wrong email or password", 401)
    if not user["email_verified_at"] and platform.verification_required():
        return err("Confirm your email first. We sent you a link when you signed up.", 403,
                   code="email_unverified", email=user["email"])
    _login(user["id"])
    return jsonify(ok=True)


@bp.post("/auth/verify")
def verify_email():
    """Open the link from the email: confirm the address and sign in."""
    token = body().get("token") or ""
    try:
        data = _serializer().loads(token, max_age=current_app.config["VERIFY_TOKEN_HOURS"] * 3600)
    except SignatureExpired:
        return err("This link has expired. Sign in to get a new one.", 400, code="expired")
    except BadSignature:
        return err("This link isn't valid. Check you copied all of it.", 400, code="invalid")
    user = query_one("SELECT * FROM users WHERE id = ?", [data.get("uid")])
    if not user or user["email"] != data.get("email"):
        return err("This link isn't valid any more.", 400, code="invalid")
    if not user["email_verified_at"]:
        update("users", user["id"], {"email_verified_at": utcnow()})
        audit(user["workspace_id"], user["id"], "verified email", user["email"])
        _login(user["id"])
    return jsonify(ok=True)


@bp.post("/auth/resend")
def resend_verification():
    """Send the link again. Always answers ok, so it can't be used to find out who has an account."""
    email = (body().get("email") or "").strip().lower()
    user = query_one("SELECT id, email, name, email_verified_at, verification_sent_at FROM users WHERE email = ?", [email])
    if user and not user["email_verified_at"]:
        last = user["verification_sent_at"]
        recent = last and (datetime.now(timezone.utc) - datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ")
                           .replace(tzinfo=timezone.utc)).total_seconds() < 60
        if recent:
            return err("We just sent one. Wait a minute before asking again.", 429)
        send_verification(user)
    return jsonify(ok=True)


@bp.post("/auth/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@bp.post("/auth/password")
@login_required
def change_password():
    d = body()
    user = query_one("SELECT * FROM users WHERE id = ?", [g.user["id"]])
    if not check_password(user["password_hash"], d.get("current") or ""):
        return err("Current password is wrong", 403)
    if len(d.get("new") or "") < 8:
        return err("New password must be at least 8 characters")
    update("users", user["id"], {"password_hash": hash_password(d["new"])})
    audit(g.workspace_id, user["id"], "changed password")
    return jsonify(ok=True)


@bp.patch("/me/language")
@login_required
def me_language():
    """Each person's own interface language (also used for the emails Agentry sends them)."""
    lang = i18n.normalize(body().get("language"))
    if not lang:
        return err("Choose English, Français, 简体中文, Русский or Română.")
    update("users", g.user["id"], {"language": lang})
    return jsonify(ok=True, language=lang)


@bp.get("/me")
@login_required
def me():
    ws = query_one("SELECT id, name FROM workspaces WHERE id = ?", [g.workspace_id])
    return jsonify(user=g.user, workspace=ws, csrf=csrf_token(), setup=setup_status(g.workspace_id))


def setup_status(workspace_id: int) -> dict:
    """What still stands between this workspace and real use. Shown as banners in the app."""
    from ..llm.router import model_ready
    real = query_one("SELECT COUNT(*) AS n FROM wa_connections WHERE workspace_id = ? AND provider != 'sandbox'", [workspace_id])
    return {"model_ready": model_ready(workspace_id), "real_whatsapp": bool(real["n"]),
            "test_tools": bool(current_app.config.get("ENABLE_TEST_TOOLS")),
            # True when the admin set a shared Evolution server: linking a number is just a QR scan.
            "platform_evolution": platform.evolution_ready()}
