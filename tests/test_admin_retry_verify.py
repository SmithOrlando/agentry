"""Platform admin, the retry engine, silent handoff and email verification."""
import re

import pytest

from app.db import query, query_one
from app.llm.providers import LLMError, LLMResult, Mock
from app.whatsapp.adapters import SandboxAdapter
from conftest import Client
from test_conversations import messages, sim


def make_due(app):
    """Pretend the retry delay has passed, then run the retry loop once."""
    with app.app_context():
        from app.db import execute
        from app.services.conversations import run_due_retries
        execute("UPDATE reply_jobs SET next_attempt_at = '2000-01-01T00:00:00Z' WHERE status = 'pending'")
        return run_due_retries()


def chat(client, cid=1):
    return client.get(f"/api/inbox/chats/{cid}").get_json()["chat"]


# ------------------------------------------------------------------ retry engine
def test_retry_succeeds_on_a_later_attempt(app, setup_chat, monkeypatch):
    client, _, configure = setup_chat
    conn = configure("auto")
    calls = {"n": 0}
    real = Mock.chat

    def flaky(self, *a, **kw):
        calls["n"] += 1
        if calls["n"] <= 2:          # first attempt + its quick retry both fail
            raise LLMError("network error: ReadTimeout")
        return real(self, *a, **kw)
    monkeypatch.setattr(Mock, "chat", flaky)

    sim(client, conn, "can I return sale items?")
    assert not SandboxAdapter.sent and chat(client)["handoff_active"] == 0
    with app.app_context():
        job = query_one("SELECT * FROM reply_jobs")
    assert job["status"] == "pending" and job["attempts"] == 1

    assert make_due(app) == 1
    assert SandboxAdapter.sent and "14 days" in SandboxAdapter.sent[-1][1]
    with app.app_context():
        assert query_one("SELECT status FROM reply_jobs")["status"] == "done"


def test_retries_exhausted_go_to_needs_you_without_sending(app, setup_chat):
    client, _, configure = setup_chat
    conn = configure("auto")
    sim(client, conn, "[[FLAKY]] hello")
    for _ in app.config["LLM_RETRY_SCHEDULE"]:
        make_due(app)
    c = chat(client)
    assert c["handoff_active"] == 1 and "couldn’t be reached" in c["handoff_reason"]
    assert not SandboxAdapter.sent
    with app.app_context():
        job = query_one("SELECT * FROM reply_jobs")
    assert job["status"] == "failed" and job["attempts"] == len(app.config["LLM_RETRY_SCHEDULE"]) + 1
    counts = client.get("/api/inbox/chats").get_json()["counts"]
    assert counts["needs_you"] == 1
    assert client.get("/api/inbox/chats?filter=needs_you").get_json()["chats"][0]["handoff_reason"]


def test_newer_message_cancels_the_pending_retry(app, setup_chat):
    client, _, configure = setup_chat
    conn = configure("auto")
    sim(client, conn, "[[FLAKY]] first")
    sim(client, conn, "can I return sale items?")
    with app.app_context():
        assert query_one("SELECT status FROM reply_jobs")["status"] == "cancelled"
    assert SandboxAdapter.sent and make_due(app) == 0


def test_temporary_errors_get_quick_retries_wrong_keys_dont(app):
    from app.llm.router import is_transient
    assert is_transient("platform: HTTP 429: rate limited") and is_transient("openai: network error: ReadTimeout")
    assert is_transient("gemini: HTTP 503: overloaded")
    assert not is_transient("openai: HTTP 401: invalid api key") and not is_transient("HTTP 400: bad request")


# ------------------------------------------------------------------ silent handoff
@pytest.mark.parametrize("text", ["[[UNSURE]] do you ship to Mars?", "[[PROMISE]] what's the CEO's number?"])
def test_agent_handoff_sends_nothing_and_lands_in_needs_you(setup_chat, text):
    client, _, configure = setup_chat
    conn = configure("auto")
    sim(client, conn, text)
    c = chat(client)
    assert c["handoff_active"] == 1 and c["handoff_reason"]
    assert not SandboxAdapter.sent
    assert not [m for m in messages(client) if m["direction"] == "out"]   # no draft either
    note = [m for m in messages(client) if m["direction"] == "system"][-1]["text"]
    assert "Nothing was sent" in note


def test_whatsapp_prompt_asks_for_a_silent_handoff(app, client):
    with app.test_request_context():
        from flask import g
        from app.services.agents import HANDOFF_TOKEN, build_messages
        g.workspace_id = 1
        msgs, _ = build_messages(1, None, [], "hi")
    system = msgs[0]["content"]
    assert f"If the answer isn't there, reply with exactly {HANDOFF_TOKEN}" in system
    assert "say you'll check with a teammate" not in system


def test_resume_clears_the_reason(setup_chat):
    client, _, configure = setup_chat
    conn = configure("auto")
    sim(client, conn, "I want a human please")
    assert chat(client)["handoff_reason"] == "Customer asked for a person"
    client.post("/api/inbox/chats/1/resume")
    assert chat(client)["handoff_reason"] is None


# ------------------------------------------------------------------ platform admin
def test_first_account_is_platform_admin_others_are_not(app, client):
    assert client.get("/api/me").get_json()["user"]["is_platform_admin"] is True
    assert client.get("/api/admin/settings").status_code == 200
    other = Client(app).register(email="b@x.co", workspace="Beta")
    assert other.get("/api/me").get_json()["user"]["is_platform_admin"] is False
    assert other.get("/api/admin/settings").status_code == 403
    assert other.put("/api/admin/settings/llm", json={"provider": ""}).status_code == 403


def test_platform_admin_from_env(tmp_path):
    from app import create_app
    from app.config import TestConfig
    app = create_app(TestConfig, INSTANCE_DIR=tmp_path, DATABASE_PATH=tmp_path / "e.db", UPLOAD_DIR=tmp_path / "u",
                     PLATFORM_ADMIN_EMAILS=["boss@x.co"])
    Client(app).register()                       # first user (admin anyway)
    boss = Client(app).register(email="boss@x.co", workspace="B")
    assert boss.get("/api/admin/overview").status_code == 200


def test_secrets_are_write_only_and_encrypted(app, client):
    r = client.put("/api/admin/settings/llm", json={"provider": "openai", "model": "gpt-4o-mini", "api_key": "sk-secret-123"})
    assert r.status_code == 200
    body = client.get("/api/admin/settings").get_data(as_text=True)
    assert "sk-secret-123" not in body
    assert client.get("/api/admin/settings").get_json()["llm"]["api_key_set"] is True
    with app.app_context():
        raw = query_one("SELECT value FROM platform_settings WHERE key = 'llm'")["value"]
    assert "sk-secret-123" not in raw
    # saving other fields keeps the key; _clear removes it
    client.put("/api/admin/settings/llm", json={"model": "gpt-4o"})
    assert client.get("/api/admin/settings").get_json()["llm"]["api_key_set"] is True
    client.put("/api/admin/settings/llm", json={"api_key_clear": True})
    assert client.get("/api/admin/settings").get_json()["llm"]["api_key_set"] is False


def test_platform_model_comes_from_admin_settings(app, client):
    assert client.get("/api/me").get_json()["setup"]["model_ready"] is False      # env default is the mock
    client.put("/api/admin/settings/llm", json={"provider": "", "model": ""})
    assert client.get("/api/settings/llm").get_json()["active_model"] == "No model set up"


def test_starter_agents_and_defaults_for_new_workspaces(app, client):
    r = client.put("/api/admin/settings/agents", json={
        "starters": [{"name": "Concierge", "description": "Front desk", "color": "#000000", "instructions": "Help guests of {business}."}],
        "default_agent": "Concierge", "default_mode": "auto"})
    assert r.status_code == 200
    new = Client(app).register(email="c@x.co", workspace="Hotel")
    agents = new.get("/api/agents").get_json()
    assert [a["name"] for a in agents["agents"]] == ["Concierge"] and agents["templates"] == ["Concierge"]
    wa = new.get("/api/settings/whatsapp").get_json()
    assert wa["default_agent_id"] == agents["agents"][0]["id"] and wa["default_mode"] == "auto"
    assert client.put("/api/admin/settings/agents", json={"starters": []}).status_code == 400


def test_closed_signups_block_new_workspaces(app, client):
    client.put("/api/admin/settings/signup", json={"allow_registration": False})
    r = Client(app).c.post("/api/auth/register", json={"email": "z@x.co", "password": "password1"})
    assert r.status_code == 403


def test_evolution_numbers_use_the_platform_server(app, client, monkeypatch):
    seen = []

    class R:
        status_code = 200
        text = ""
        def json(self): return {}
    monkeypatch.setattr("app.whatsapp.adapters.requests.request",
                        lambda method, url, timeout, headers=None, json=None: seen.append((url, headers["apikey"])) or R())
    assert client.get("/api/me").get_json()["setup"]["platform_evolution"] is False
    r = client.post("/api/whatsapp/connections", json={"name": "S", "provider": "evolution", "config": {}})
    assert r.status_code == 400 and "platform admin" in r.get_json()["error"]
    # a workspace can't bring its own Evolution server, even when it sends one
    r = client.post("/api/whatsapp/connections", json={"name": "S", "provider": "evolution",
                                                       "config": {"server_url": "https://evo.mine", "api_key": "MINE"}})
    assert r.status_code == 400 and not seen
    client.put("/api/admin/settings/evolution", json={"server_url": "https://evo.platform", "api_key": "PK"})
    assert client.get("/api/me").get_json()["setup"]["platform_evolution"] is True
    r = client.post("/api/whatsapp/connections", json={"name": "S", "provider": "evolution",
                                                       "config": {"server_url": "https://evo.mine", "api_key": "MINE"}})
    assert r.status_code == 201
    assert seen and all(u.startswith("https://evo.platform/") and k == "PK" for u, k in seen)   # theirs ignored
    # rotating the key in Admin applies to numbers already linked
    client.put("/api/admin/settings/evolution", json={"api_key": "PK2"})
    seen.clear()
    client.get(f"/api/whatsapp/connections/{r.get_json()['connection']['id']}/qr")
    assert seen and seen[-1][1] == "PK2"


def test_admin_user_list_and_manual_verify(app, client, monkeypatch):
    sent = []
    monkeypatch.setattr("app.services.mailer.send", lambda *a, **kw: sent.append(a))
    client.put("/api/admin/settings/email", json={"host": "smtp.test", "from_email": "no-reply@x.co"})
    Client(app).c.post("/api/auth/register", json={"email": "u@x.co", "password": "password1"})
    users = client.get("/api/admin/users").get_json()["users"]
    u = next(x for x in users if x["email"] == "u@x.co")
    assert u["verified"] is False
    client.patch(f"/api/admin/users/{u['id']}", json={"verified": True})
    assert next(x for x in client.get("/api/admin/users?q=u@x").get_json()["users"] if x["email"] == "u@x.co")["verified"]
    me = client.get("/api/me").get_json()["user"]
    assert client.patch(f"/api/admin/users/{me['id']}", json={"is_platform_admin": False}).status_code == 400


# ------------------------------------------------------------------ email verification
@pytest.fixture
def outbox(monkeypatch):
    box = []
    monkeypatch.setattr("app.services.mailer.send", lambda to, subject, text, html=None, settings=None: box.append((to, text)))
    return box


def test_no_smtp_means_no_verification_step(app, client):
    r = Client(app).c.post("/api/auth/register", json={"email": "n@x.co", "password": "password1"})
    assert r.get_json()["verify_required"] is False


def test_signup_needs_email_confirmation_once_smtp_is_set(app, client, outbox):
    client.put("/api/admin/settings/email", json={"host": "smtp.test", "from_email": "no-reply@x.co"})
    c = Client(app).c
    r = c.post("/api/auth/register", json={"email": "v@x.co", "password": "password1", "workspace": "V"})
    assert r.get_json() == {"ok": True, "verify_required": True, "email": "v@x.co", "email_sent": True}
    assert c.get("/api/me").status_code == 401                       # not signed in yet
    r = c.post("/api/auth/login", json={"email": "v@x.co", "password": "password1"})
    assert r.status_code == 403 and r.get_json()["code"] == "email_unverified"

    to, text = outbox[-1]
    token = re.search(r"verify\?token=(\S+)", text).group(1)
    assert to == "v@x.co"
    assert c.post("/api/auth/verify", json={"token": token}).status_code == 200
    assert c.get("/api/me").get_json()["user"]["email_verified"] is True
    c.post("/api/auth/logout", headers={"X-CSRF-Token": c.get("/api/me").get_json()["csrf"]})
    assert c.post("/api/auth/login", json={"email": "v@x.co", "password": "password1"}).status_code == 200


def test_bad_or_tampered_tokens_are_refused(app, client, outbox):
    c = Client(app).c
    assert c.post("/api/auth/verify", json={"token": "nope"}).get_json()["code"] == "invalid"


def test_resend_is_throttled_and_quiet_about_unknown_emails(app, client, outbox):
    client.put("/api/admin/settings/email", json={"host": "smtp.test", "from_email": "no-reply@x.co"})
    c = Client(app).c
    c.post("/api/auth/register", json={"email": "r@x.co", "password": "password1"})
    assert c.post("/api/auth/resend", json={"email": "r@x.co"}).status_code == 429   # just sent at sign-up
    assert c.post("/api/auth/resend", json={"email": "nobody@x.co"}).status_code == 200


def test_admin_can_send_a_test_email(client, outbox):
    r = client.post("/api/admin/test/email", json={"settings": {"host": "smtp.test", "from_email": "a@x.co"}})
    assert r.status_code == 200 and outbox[-1][0] == "owner@x.co"


def test_smtp_host_is_cleaned_and_unknown_hosts_explained(app, client):
    client.put("/api/admin/settings/email", json={"host": " https://SMTP.Hostinger.com:465/ ", "from_email": "a@x.co"})
    assert client.get("/api/admin/settings").get_json()["email"]["host"] == "smtp.hostinger.com"
    assert client.put("/api/admin/settings/email", json={"host": "not a host"}).status_code == 400
    r = client.post("/api/admin/test/email", json={"settings": {"host": "no-such-host.invalid", "from_email": "a@x.co"}})
    assert r.status_code == 424 and "Couldn't find the SMTP server" in r.get_json()["error"]


def test_bundled_evolution_key_alone_is_not_the_platform_server(tmp_path):
    from app import create_app
    from app.config import TestConfig
    app = create_app(TestConfig, INSTANCE_DIR=tmp_path, DATABASE_PATH=tmp_path / "k.db", UPLOAD_DIR=tmp_path / "u",
                     EVOLUTION_API_KEY="random-from-init-env", EVOLUTION_SERVER_URL="")
    c = Client(app).register()
    assert c.get("/api/admin/settings").get_json()["evolution"]["api_key_set"] is False


def test_evolution_test_explains_a_refused_key(client, monkeypatch):
    class R:
        status_code = 401
        headers = {"content-type": "application/json"}
    monkeypatch.setattr("app.api.admin.requests.get", lambda *a, **k: R())
    r = client.post("/api/admin/test/evolution", json={"settings": {"server_url": "https://evo.x", "api_key": "bad"}})
    assert r.status_code == 424 and "AUTHENTICATION_API_KEY" in r.get_json()["error"]


def test_evolution_test_spots_an_instance_token(client, monkeypatch):
    class R:
        status_code = 200
        headers = {"content-type": "application/json"}
        def json(self): return [{"name": "agentry-1-x", "token": "INSTANCE-TOKEN"}]
    monkeypatch.setattr("app.api.admin.requests.get", lambda *a, **k: R())
    r = client.post("/api/admin/test/evolution", json={"settings": {"server_url": "https://evo.x", "api_key": "INSTANCE-TOKEN"}})
    assert r.status_code == 424 and "global key" in r.get_json()["error"]
    r = client.post("/api/admin/test/evolution", json={"settings": {"server_url": "https://evo.x", "api_key": "GLOBAL"}})
    assert r.status_code == 200 and r.get_json()["instances"] == 1


def test_refused_number_creation_is_reported_and_not_kept(client, monkeypatch):
    class R:
        def __init__(self, code, text): self.status_code, self.text = code, text
        def json(self): return {}
    monkeypatch.setattr("app.whatsapp.adapters.requests.request",
                        lambda method, url, timeout, headers=None, json=None: R(403, '{"error":"Forbidden"}'))
    client.put("/api/admin/settings/evolution", json={"server_url": "https://evo.x", "api_key": "INSTANCE-TOKEN"})
    r = client.post("/api/whatsapp/connections", json={"name": "S", "provider": "evolution", "config": {}})
    assert r.status_code == 424 and "global" in r.get_json()["error"]
    assert client.get("/api/whatsapp/connections").get_json()["connections"] == []


def test_cloud_api_and_gateways_are_platform_admin_only(app, client):
    other = Client(app).register(email="cust@x.co", workspace="Cust")
    r = other.post("/api/whatsapp/connections", json={"name": "G", "provider": "generic", "config": {"send_url": "https://gw.x/send"}})
    assert r.status_code == 403 and "QR code" in r.get_json()["error"]
    r = other.post("/api/whatsapp/connections", json={"name": "M", "provider": "meta_cloud", "config": {}})
    assert r.status_code == 403
    r = client.post("/api/whatsapp/connections", json={"name": "G", "provider": "generic", "config": {"send_url": "https://gw.x/send"}})
    assert r.status_code == 201                      # the platform admin can


# ------------------------------------------------------------------ team invites
def test_invites_are_emailed_when_email_is_set_up(app, client, outbox):
    r = client.post("/api/team/invites", json={"emails": "sam@x.co", "role": "supervisor"}).get_json()["invites"][0]
    assert r["email_sent"] is False and r["link"]              # no SMTP yet: link only
    client.put("/api/admin/settings/email", json={"host": "smtp.test", "from_email": "no-reply@x.co"})
    r = client.post("/api/team/invites", json={"emails": "lee@x.co", "role": "viewer"}).get_json()["invites"][0]
    assert r["email_sent"] is True
    to, text = outbox[-1]
    assert to == "lee@x.co" and "Acme" in text and r["link"] in text and "7 days" in text


def test_existing_accounts_cant_be_invited(app, client):
    Client(app).register(email="taken@x.co", workspace="Other")
    r = client.post("/api/team/invites", json={"emails": "taken@x.co"}).get_json()["invites"][0]
    assert r["link"] is None and "already has an agentry account" in r["error"].lower()


def test_invites_expire_and_resend_gives_a_fresh_link(app, client):
    from app.db import execute
    link = client.post("/api/team/invites", json={"emails": "old@x.co"}).get_json()["invites"][0]["link"]
    token = link.split("invite=")[1]
    with app.app_context():
        execute("UPDATE invites SET created_at = '2000-01-01T00:00:00Z' WHERE email = 'old@x.co'")
    inv = client.get("/api/team").get_json()["invites"][0]
    assert inv["expired"] is True
    r = Client(app).c.post("/api/auth/register", json={"email": "old@x.co", "password": "password1", "invite_token": token})
    assert r.status_code == 400 and r.get_json()["code"] == "invite_expired"
    fresh = client.post(f"/api/team/invites/{inv['id']}/resend").get_json()["link"].split("invite=")[1]
    assert fresh != token and client.get("/api/team").get_json()["invites"][0]["expired"] is False
    r = Client(app).c.post("/api/auth/register", json={"email": "old@x.co", "password": "password1", "invite_token": fresh})
    assert r.status_code == 200
