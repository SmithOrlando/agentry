"""Languages: each person's own choice, translated API messages, inbox notes and emails."""
import json
import re
from pathlib import Path

import pytest

from app import i18n
from conftest import Client
from test_admin_retry_verify import chat, make_due, outbox  # noqa: F401  (fixture)
from test_conversations import sim

LOCALES = Path(__file__).resolve().parent.parent / "app" / "locales"


def test_language_is_saved_per_person(app, client):
    assert client.get("/api/me").get_json()["user"]["language"] == "en"
    r = client.patch("/api/me/language", json={"language": "ru"})
    assert r.get_json() == {"ok": True, "language": "ru"}
    assert client.get("/api/me").get_json()["user"]["language"] == "ru"
    assert client.patch("/api/me/language", json={"language": "de"}).status_code == 400

    other = Client(app)
    r = other.c.post("/api/auth/register", json={"email": "z@x.co", "password": "password1", "language": "zh"})
    assert r.status_code == 200
    assert other.c.get("/api/me").get_json()["user"]["language"] == "zh"
    assert client.get("/api/me").get_json()["user"]["language"] == "ru"      # untouched


def test_errors_follow_the_x_lang_header_then_the_saved_language(app, client):
    bad = {"email": "nope", "password": "x"}
    c = Client(app).c
    assert c.post("/api/auth/register", json=bad).get_json()["error"].startswith("Enter a valid email")
    fr = c.post("/api/auth/register", json=bad, headers={"X-Lang": "fr"}).get_json()["error"]
    assert fr.startswith("Saisissez un e-mail valide")
    zh = c.post("/api/auth/register", json=bad, headers={"Accept-Language": "zh-CN,zh;q=0.9"}).get_json()["error"]
    assert "8" in zh and "邮箱" in zh

    client.patch("/api/me/language", json={"language": "ro"})
    r = client.patch("/api/me/language", json={"language": "xx"})       # no header: the saved language
    assert r.get_json()["error"].startswith("Alege English")


def test_inbox_notes_and_needs_you_reasons_are_shown_in_the_readers_language(app, setup_chat):
    client, _, configure = setup_chat
    conn = configure("auto")
    sim(client, conn, "[[FLAKY]] hello")
    for _ in app.config["LLM_RETRY_SCHEDULE"]:
        make_due(app)
    en = chat(client)["handoff_reason"]
    assert "couldn’t be reached after 4 tries" in en

    ru = client.get("/api/inbox/chats/1", headers={**client.h, "X-Lang": "ru"}).get_json()
    assert ru["chat"]["handoff_reason"] == "модель ИИ недоступна после 4 попыток. Возможно, у провайдера сбой"
    notes = [m["text"] for m in ru["messages"] if m["status"] == "note"]
    assert any(n.startswith("Модель ИИ не ответила. Повторим ещё 3 раза в течение") for n in notes)
    assert any(n.startswith("Нужен человек: модель ИИ недоступна") for n in notes)
    row = client.get("/api/inbox/chats?filter=needs_you", headers={**client.h, "X-Lang": "zh"}).get_json()["chats"][0]
    assert row["handoff_reason"].startswith("AI 模型尝试 4 次后仍无法连接")


def test_confirmation_and_invite_emails_use_the_right_language(app, client, outbox):  # noqa: F811
    client.put("/api/admin/settings/email", json={"host": "smtp.test", "from_email": "no-reply@x.co"})
    c = Client(app).c
    c.post("/api/auth/register", json={"email": "ro@x.co", "password": "password1", "language": "ro"})
    to, text = outbox[-1]
    assert to == "ro@x.co" and "Confirmă adresa de e-mail" in text and "48 de ore" in text

    client.patch("/api/me/language", json={"language": "fr"})                  # the inviter writes in French
    client.post("/api/team/invites", json={"emails": "lee@x.co", "role": "viewer"})
    to, text = outbox[-1]
    assert to == "lee@x.co" and "vous invite à rejoindre Acme" in text and "Lecteur" in text and "7 jours" in text


@pytest.mark.parametrize("lang,n,expected", [
    ("ru", 1, "1 день"), ("ru", 3, "3 дня"), ("ru", 11, "11 дней"), ("ru", 22, "22 дня"),
    ("ro", 1, "1 zi"), ("ro", 5, "5 zile"), ("ro", 20, "20 de zile"), ("fr", 0, "0 jour"), ("zh", 3, "3 天"),
    ("en", 1, "1 day"), ("en", 2, "2 days"),
])
def test_plural_forms(lang, n, expected):
    assert i18n.trn(n, "{n} days", lang) == expected


def test_every_server_catalog_keeps_the_placeholders():
    for path in LOCALES.glob("*.json"):
        for key, value in json.loads(path.read_text()).items():
            forms = value.values() if isinstance(value, dict) else [value]
            for v in forms:
                want = set(re.findall(r"\{\w+\}", key)) - {"{n}"}
                assert want <= set(re.findall(r"\{\w+\}", v)), (path.name, key, v)
