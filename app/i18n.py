"""Server-side translations. Same scheme as the frontend (frontend/src/i18n.js): the English text is the key,
and anything a language lacks falls back to English.

    tr("Wrong email or password.")                     -> text in the current request's language
    tr("The server answered HTTP {status}.", status=502)
    msg("Needs you: {reason}.", reason=msg("Customer asked for a person"))   -> stored, translated when shown
Catalogs: app/locales/<code>.json  ({"English text": "translation"}). Plural entries are objects of
{one, few, many, other}; use trn(n, "{n} days").
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from flask import g, has_request_context, request

LANGS = ("en", "fr", "zh", "ru", "ro")
DEFAULT = "en"
_DIR = Path(__file__).parent / "locales"
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


@lru_cache(maxsize=None)
def catalog(lang: str) -> dict:
    path = _DIR / f"{lang}.json"
    if lang == DEFAULT or not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(code) -> str | None:
    """'fr-CA' -> 'fr'; unknown -> None."""
    if not code:
        return None
    c = str(code).strip().lower().replace("_", "-").split("-")[0]
    return c if c in LANGS else None


def current_lang() -> str:
    """The language for this request: the app's X-Lang header (what the person is looking at right now),
    then their saved choice, then the browser's Accept-Language."""
    if not has_request_context():
        return DEFAULT
    lang = normalize(request.headers.get("X-Lang"))
    if lang:
        return lang
    user = getattr(g, "user", None)
    if user and normalize(user.get("language")):
        return user["language"]
    best = request.accept_languages.best_match(LANGS)
    return best or DEFAULT


def _fill(text: str, params: dict, lang: str) -> str:
    def one(m):
        if m.group(1) not in params:
            return m.group(0)
        v = params[m.group(1)]
        if isinstance(v, dict) and "key" in v:
            return render(v, lang)
        return str(v)
    return _PLACEHOLDER.sub(one, text) if params else text


# English text for keys that aren't themselves English (team roles: "Agent" the person vs an AI agent).
EN_STRINGS = {"role:owner": "Owner", "role:admin": "Admin", "role:supervisor": "Supervisor",
              "role:agent": "Agent", "role:viewer": "Viewer"}


def translate(key: str, lang: str | None = None, **params) -> str:
    lang = lang or current_lang()
    entry = catalog(lang).get(key) or EN_STRINGS.get(key)
    if isinstance(entry, dict):
        entry = entry.get("other")
    return _fill(entry or key, params, lang)


def tr(key: str, **params) -> str:
    return translate(key, None, **params)


def _plural_form(n: int, lang: str) -> str:
    if lang == "zh":
        return "other"
    if lang == "ru":
        if n % 10 == 1 and n % 100 != 11:
            return "one"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return "few"
        return "many"
    if lang == "ro":
        if n == 1:
            return "one"
        if n == 0 or 1 <= n % 100 <= 19:
            return "few"
        return "other"
    if lang == "fr":
        return "one" if n in (0, 1) else "other"
    return "one" if n == 1 else "other"


EN_PLURALS = {
    "{n} days": {"one": "{n} day", "other": "{n} days"},
    "{n} hours": {"one": "{n} hour", "other": "{n} hours"},
    "{n} minutes": {"one": "{n} minute", "other": "{n} minutes"},
    "{n} seconds": {"one": "{n} second", "other": "{n} seconds"},
    "{n} tries": {"one": "{n} try", "other": "{n} tries"},
}


def trn(n: int, key: str, lang: str | None = None, **params) -> str:
    lang = lang or current_lang()
    entry = catalog(lang).get(key) or EN_PLURALS.get(key)
    text = key
    if isinstance(entry, dict):
        text = entry.get(_plural_form(n, lang)) or entry.get("other") or key
    elif isinstance(entry, str):
        text = entry
    return _fill(text, {"n": n, **params}, lang)


# ------------------------------------------------------------ stored messages
def msg(key: str, **params) -> dict:
    """A message to store and translate later, for whoever reads it."""
    return {"key": key, "params": params}


def plural(n: int, key: str, **params) -> dict:
    return {"key": key, "params": params, "n": n}


def render(m, lang: str | None = None) -> str:
    """Text of a stored message in `lang` (English when lang is 'en')."""
    if m is None:
        return ""
    if isinstance(m, str):
        return translate(m, lang)
    lang = lang or current_lang()
    if "n" in m:
        return trn(m["n"], m["key"], lang, **m.get("params", {}))
    return translate(m["key"], lang, **m.get("params", {}))


def dumps(m: dict) -> str:
    return json.dumps(m, ensure_ascii=False)


def loads(raw):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None
