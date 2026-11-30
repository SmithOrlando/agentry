"""Platform admin API (/api/admin/*): settings that apply to every workspace.

Only platform admins can call these (users.is_platform_admin, or an email in
PLATFORM_ADMIN_EMAILS). Secrets are write-only: the API reports `<field>_set`.
"""
from __future__ import annotations

import requests
from flask import current_app, g, jsonify, request

from ..db import query, query_one, update, utcnow
from ..i18n import tr
from ..llm.providers import LLMError, make_client
from ..security import platform_admin_required
from ..services import mailer, platform
from ..services.settings import audit
from . import body, bp, err

PROVIDERS = {"openai", "anthropic", "gemini", "deepseek", "qwen", "openai_compatible"}


@bp.get("/admin/overview")
@platform_admin_required
def admin_overview():
    one = lambda sql, p=(): query_one(sql, p)["n"]  # noqa: E731
    stats = {
        "workspaces": one("SELECT COUNT(*) AS n FROM workspaces"),
        "users": one("SELECT COUNT(*) AS n FROM users"),
        "unverified": one("SELECT COUNT(*) AS n FROM users WHERE email_verified_at IS NULL"),
        "numbers": one("SELECT COUNT(*) AS n FROM wa_connections WHERE provider != 'sandbox'"),
        "messages_7d": one("SELECT COUNT(*) AS n FROM messages WHERE created_at >= datetime('now','-7 days')"),
        "needs_you": one("SELECT COUNT(*) AS n FROM chats WHERE handoff_active = 1"),
        "retrying": one("SELECT COUNT(*) AS n FROM reply_jobs WHERE status IN ('pending','running')"),
    }
    workspaces = query(
        "SELECT w.id, w.name, w.created_at, "
        " (SELECT email FROM users u WHERE u.workspace_id = w.id AND u.role = 'owner' ORDER BY u.id LIMIT 1) AS owner, "
        " (SELECT COUNT(*) FROM users u WHERE u.workspace_id = w.id) AS users, "
        " (SELECT COUNT(*) FROM wa_connections c WHERE c.workspace_id = w.id AND c.provider != 'sandbox') AS numbers "
        "FROM workspaces w ORDER BY w.id DESC LIMIT 50")
    checks = {"llm": platform.llm_ready(), "evolution": platform.evolution_ready(), "email": platform.smtp_ready(),
              "verification": platform.verification_required(),
              "verification_wanted": bool(platform.get("signup")["require_verification"]),
              "registration_open": platform.registration_open(), "verify_hours": current_app.config["VERIFY_TOKEN_HOURS"]}
    return jsonify(stats=stats, workspaces=workspaces, checks=checks)


@bp.get("/admin/settings")
@platform_admin_required
def admin_settings():
    return jsonify({s: platform.public(s) for s in platform.SECTIONS})


@bp.put("/admin/settings/<section>")
@platform_admin_required
def admin_settings_save(section):
    if section not in platform.SECTIONS:
        return err("Unknown section", 404)
    d = body()
    problem = _validate(section, d)
    if problem:
        return err(problem)
    saved = platform.update(section, d)
    audit(g.workspace_id, g.user["id"], "changed platform settings", section)
    return jsonify(saved)


def _validate(section: str, d: dict) -> str | None:
    if section == "llm":
        prov = (d.get("provider") or "").strip()
        if prov and prov not in PROVIDERS and not (prov == "mock" and current_app.config.get("ENABLE_TEST_TOOLS")):
            return "Unknown provider"
        if prov and not (d.get("model") or "").strip():
            return "Choose a model for the platform default"
        if prov == "openai_compatible" and not (d.get("base_url") or "").strip():
            return "An OpenAI-compatible provider needs a base URL"
    if section == "evolution" and d.get("server_url") and not str(d["server_url"]).startswith(("http://", "https://")):
        return "The Evolution server URL must start with https:// (or http://)"
    if section == "email":
        if d.get("host") and (" " in platform.clean_host(d["host"]) or "." not in platform.clean_host(d["host"])):
            return "The SMTP server should look like smtp.hostinger.com"
        if d.get("security") and d["security"] not in ("starttls", "ssl", "none"):
            return "Security must be starttls, ssl or none"
        if d.get("from_email") and "@" not in d["from_email"]:
            return "The From address must be an email address"
    if section == "agents":
        starters = d.get("starters")
        if starters is not None:
            if not isinstance(starters, list) or not all(isinstance(a, dict) for a in starters):
                return "Starter agents must be a list"
            names = [(a.get("name") or "").strip() for a in starters]
            if not any(names):
                return "Keep at least one starter agent"
            if len(set(n.lower() for n in names if n)) != len([n for n in names if n]):
                return "Two starter agents have the same name"
        if d.get("default_mode") and d["default_mode"] not in ("auto", "draft", "off"):
            return "Reply mode must be auto, draft or off"
    return None


def _merged(section: str, d: dict) -> dict:
    """Saved settings with any unsaved edits from the form on top (to test before saving)."""
    cfg = platform.get(section)
    for k in platform.SECTIONS[section]:
        if k in platform.SECRETS.get(section, ()):
            if isinstance(d.get(k), str) and d[k].strip():
                cfg[k] = d[k].strip()
        elif k in d:
            cfg[k] = d[k]
    if section == "email":
        cfg["host"] = platform.clean_host(cfg["host"])
    return cfg


@bp.post("/admin/test/email")
@platform_admin_required
def admin_test_email():
    d = body()
    to = (d.get("to") or g.user["email"]).strip()
    cfg = _merged("email", d.get("settings") or {})
    try:
        mailer.send(to, "Agentry test email",
                    "This is a test from Agentry. If you can read it, email is set up correctly.", settings=cfg)
    except mailer.MailError as exc:
        return err(str(exc), 424)
    return jsonify(ok=True, to=to)


@bp.post("/admin/test/llm")
@platform_admin_required
def admin_test_llm():
    cfg = _merged("llm", body().get("settings") or {})
    if not cfg["provider"]:
        return err("Choose a provider first")
    try:
        client = make_client(cfg["provider"], cfg["api_key"], cfg["base_url"], current_app.config["LLM_TIMEOUT_SECONDS"])
        models = client.list_models()
    except LLMError as exc:
        return err(tr("The provider refused: {error}", error=exc), 424)
    return jsonify(ok=True, models=models)


@bp.post("/admin/test/evolution")
@platform_admin_required
def admin_test_evolution():
    cfg = _merged("evolution", body().get("settings") or {})
    if not (cfg["server_url"] and cfg["api_key"]):
        return err("Enter the server URL and API key first")
    try:
        r = requests.get(f"{cfg['server_url'].rstrip('/')}/instance/fetchInstances",
                         headers={"apikey": cfg["api_key"]}, timeout=current_app.config["WHATSAPP_HTTP_TIMEOUT"])
    except requests.RequestException as exc:
        return err(tr("Couldn’t reach the server ({error}). Check the URL.", error=exc.__class__.__name__), 424)
    looks_like_cloudflare = "cloudflare" in r.headers.get("server", "").lower() and "json" not in r.headers.get("content-type", "")
    if r.status_code in (401, 403) and looks_like_cloudflare:
        return err("Cloudflare blocked the request before it reached Evolution. Turn off Bot Fight Mode or add a WAF "
                   "skip rule for this server's IP, or use the server's internal address.", 424)
    if r.status_code in (401, 403):
        typed = bool(((body().get("settings") or {}).get("api_key") or "").strip())
        return err("Evolution refused the API key" + ("" if typed else " that's saved here") +
                   ". Use AUTHENTICATION_API_KEY from the Evolution server's .env.", 424)
    if r.status_code >= 400:
        return err(tr("The server answered HTTP {status}.", status=r.status_code), 424)
    try:
        data = r.json()
    except ValueError:
        return err("That URL answered, but not like an Evolution API server.", 424)
    instances = data if isinstance(data, list) else []
    # An instance's own token can list that one instance (so the URL and key "work") but can't create new
    # numbers. Evolution returns each instance's token, so we can spot it.
    if any(isinstance(i, dict) and (i.get("token") or (i.get("instance") or {}).get("token")) == cfg["api_key"]
           for i in instances):
        return err("That's one number's own token, not the server's global key. Use AUTHENTICATION_API_KEY from "
                   "the Evolution server's .env, or new numbers can't be created.", 424)
    return jsonify(ok=True, instances=len(instances))


@bp.get("/admin/users")
@platform_admin_required
def admin_users():
    q = f"%{(request.args.get('q') or '').strip().lower()}%"
    rows = query("SELECT u.id, u.email, u.name, u.role, u.is_platform_admin, u.email_verified_at, u.verification_sent_at, u.created_at, "
                 " u.last_active_at, w.name AS workspace FROM users u JOIN workspaces w ON w.id = u.workspace_id "
                 "WHERE lower(u.email) LIKE ? OR lower(u.name) LIKE ? OR lower(w.name) LIKE ? "
                 "ORDER BY u.id DESC LIMIT 200", [q, q, q])
    for r in rows:
        r["is_platform_admin"] = bool(r["is_platform_admin"]) or r["email"] in current_app.config["PLATFORM_ADMIN_EMAILS"]
        r["verified"] = bool(r.pop("email_verified_at"))
    return jsonify(users=rows)


@bp.patch("/admin/users/<int:uid>")
@platform_admin_required
def admin_user_update(uid):
    user = query_one("SELECT * FROM users WHERE id = ?", [uid])
    if not user:
        return err("User not found", 404)
    d = body()
    patch = {}
    if "is_platform_admin" in d:
        if uid == g.user["id"] and not d["is_platform_admin"]:
            return err("You can't remove your own admin access. Ask another admin.")
        patch["is_platform_admin"] = 1 if d["is_platform_admin"] else 0
    if d.get("verified") and not user["email_verified_at"]:
        patch["email_verified_at"] = utcnow()
    update("users", uid, patch)
    audit(g.workspace_id, g.user["id"], "changed user", f"{user['email']}: {', '.join(patch) or 'nothing'}")
    return jsonify(ok=True)


@bp.post("/admin/users/<int:uid>/resend")
@platform_admin_required
def admin_user_resend(uid):
    from .auth import send_verification
    user = query_one("SELECT id, email, name, email_verified_at FROM users WHERE id = ?", [uid])
    if not user:
        return err("User not found", 404)
    if user["email_verified_at"]:
        return err("This user is already verified")
    if not send_verification(user):
        return err("The email couldn't be sent. Check Admin › Email.", 424)
    return jsonify(ok=True)
