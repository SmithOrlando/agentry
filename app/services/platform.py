"""Platform-wide settings, set by the platform admin (the /admin pages).

Each section is one row in `platform_settings` (JSON). Secret fields are stored
encrypted and never sent to the browser: the API returns `<field>_set: true`
instead. A section that has never been saved falls back to the environment
variables that configured these things before (PLATFORM_LLM_*, EVOLUTION_*,
SMTP_*, ALLOW_REGISTRATION), so existing deployments keep working.
"""
from __future__ import annotations

from flask import current_app

from ..db import execute, jdump, jload, query_one, utcnow
from ..security import decrypt, encrypt

# Default starter agents for new workspaces (the admin can edit these).
STARTER_AGENTS = [
    {"name": "Customer Service", "description": "Orders, returns, FAQs", "color": "#1F6FEB",
     "instructions": "You are the customer service agent for {business}. Be warm and brief: two or three "
                     "sentences. Help customers with orders, returns and questions about {business}."},
    {"name": "Project Manager", "description": "Tasks, deadlines, follow-ups", "color": "#E8590C",
     "instructions": "You coordinate projects for {business}. Confirm dates, owners and next steps clearly. "
                     "Never promise a date that is not in the sources."},
    {"name": "Marketing", "description": "Promos, campaigns, new leads", "color": "#D6336C",
     "instructions": "You handle marketing conversations for {business}. Be upbeat and concise, describe current "
                     "promotions only from the sources, and ask interested people what they are looking for."},
    {"name": "Sales", "description": "Quotes and product questions", "color": "#0E9F6E",
     "instructions": "You answer product and pricing questions for {business}. Quote only prices found in the "
                     "sources; if a price is not there, hand the chat to a teammate."},
]

SECTIONS = {
    # The AI model every workspace uses until it adds its own key.
    "llm": {"provider": "", "model": "", "api_key": "", "base_url": ""},
    # The Evolution API server new WhatsApp numbers link through (users then only scan a QR code).
    "evolution": {"server_url": "", "api_key": ""},
    # Outgoing email (verification links).
    "email": {"host": "", "port": 587, "security": "starttls", "username": "", "password": "",
              "from_email": "", "from_name": "Agentry"},
    # Who can create an account.
    "signup": {"allow_registration": True, "require_verification": True},
    # What a new workspace starts with.
    "agents": {"starters": STARTER_AGENTS, "default_agent": "Customer Service", "default_mode": "draft"},
}
SECRETS = {"llm": {"api_key"}, "evolution": {"api_key"}, "email": {"password"}}


def _env_defaults(section: str) -> dict:
    """What the environment says, for sections the admin hasn't saved yet."""
    c = current_app.config
    if section == "llm":
        return {"provider": c["PLATFORM_LLM_PROVIDER"], "model": c["PLATFORM_LLM_MODEL"],
                "api_key": c["PLATFORM_LLM_API_KEY"], "base_url": c["PLATFORM_LLM_BASE_URL"]}
    if section == "evolution":
        # EVOLUTION_API_KEY alone is the bundled server's key (filled in by init-env.sh); it only counts
        # as the platform server's key when EVOLUTION_SERVER_URL says where that server is.
        url = c.get("EVOLUTION_SERVER_URL", "")
        return {"server_url": url, "api_key": c.get("EVOLUTION_API_KEY", "") if url else ""}
    if section == "email":
        return {"host": c.get("SMTP_HOST", ""), "port": c.get("SMTP_PORT", 587), "security": c.get("SMTP_SECURITY", "starttls"),
                "username": c.get("SMTP_USERNAME", ""), "password": c.get("SMTP_PASSWORD", ""),
                "from_email": c.get("SMTP_FROM_EMAIL", ""), "from_name": c.get("SMTP_FROM_NAME", "Agentry")}
    if section == "signup":
        return {"allow_registration": bool(c["ALLOW_REGISTRATION"])}
    return {}


def get(section: str) -> dict:
    """The section with secrets decrypted. Server-side use only."""
    if section not in SECTIONS:
        raise ValueError(section)
    row = query_one("SELECT value FROM platform_settings WHERE key = ?", [section])
    out = {**SECTIONS[section], **_env_defaults(section)}
    if row:
        stored = jload(row["value"], {})
        for k in SECTIONS[section]:
            if k in SECRETS.get(section, ()):
                if f"{k}_enc" in stored:
                    out[k] = decrypt(stored[f"{k}_enc"])
            elif k in stored:
                out[k] = stored[k]
    return out


def public(section: str) -> dict:
    """The section as the admin page sees it: secrets replaced by `<field>_set`."""
    data = get(section)
    for k in SECRETS.get(section, ()):
        data[f"{k}_set"] = bool(data.pop(k))
    return data


def update(section: str, patch: dict) -> dict:
    """Save known keys. A secret is replaced only when a new value is sent; `<field>_clear: true` removes it."""
    if section not in SECTIONS:
        raise ValueError(section)
    row = query_one("SELECT value FROM platform_settings WHERE key = ?", [section])
    stored = jload(row["value"], {}) if row else {}
    if not row:  # first save: start from what the environment had, so saving one field keeps the rest
        current = get(section)
        for k, v in current.items():
            if k in SECRETS.get(section, ()):
                if v:
                    stored[f"{k}_enc"] = encrypt(v)
            else:
                stored[k] = v
    for k, default in SECTIONS[section].items():
        if k in SECRETS.get(section, ()):
            if patch.get(f"{k}_clear"):
                stored.pop(f"{k}_enc", None)
            elif isinstance(patch.get(k), str) and patch[k].strip():
                stored[f"{k}_enc"] = encrypt(patch[k].strip())
        elif k in patch:
            stored[k] = _coerce(patch[k], default)
            if section == "email" and k == "host":
                stored[k] = clean_host(stored[k])
    execute("INSERT INTO platform_settings (key, value, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            [section, jdump(stored), utcnow()])
    return public(section)


def clean_host(host: str) -> str:
    """'smtps://smtp.hostinger.com:465/ ' -> 'smtp.hostinger.com' (people paste URLs and ports)."""
    host = (host or "").strip()
    host = host.split("://", 1)[-1].split("/", 1)[0]
    if host.count(":") == 1:
        host = host.split(":", 1)[0]
    return host.strip().lower()


def _coerce(value, default):
    if isinstance(default, bool):
        return bool(value)
    if isinstance(default, int):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
    if isinstance(default, str):
        return str(value or "").strip()
    return value


# ---------------------------------------------------------------- shortcuts used by the app
def smtp_ready() -> bool:
    e = get("email")
    return bool(e["host"] and e["from_email"])


def evolution_ready() -> bool:
    e = get("evolution")
    return bool(e["server_url"] and e["api_key"])


def llm_ready() -> bool:
    lm = get("llm")
    return bool(lm["provider"] and lm["model"] and (lm["api_key"] or lm["provider"] == "mock"))


def verification_required() -> bool:
    """Verification is enforced only once email can actually be sent."""
    return bool(get("signup")["require_verification"]) and smtp_ready()


def registration_open() -> bool:
    return bool(get("signup")["allow_registration"])
