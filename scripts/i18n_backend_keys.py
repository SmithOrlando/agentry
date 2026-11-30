#!/usr/bin/env python3
"""Phrases the API can show people (errors, inbox notes, emails), and which ones each app/locales/<code>.json lacks.

    python3 scripts/i18n_backend_keys.py            summary
    python3 scripts/i18n_backend_keys.py --keys     every phrase (JSON)
"""
import json, pathlib, re, sys

APP = pathlib.Path(__file__).resolve().parent.parent / "app"
import ast

CALLS = {"err", "tr", "translate", "msg", "_note", "_handoff", "_set_handoff",
         "ValueError", "LookupError", "PermissionError", "WhatsAppError", "MailError"}
PLURAL_CALLS = {"trn", "plural"}
PLURAL_ONLY = {"{n} days", "{n} hours", "{n} minutes", "{n} seconds", "{n} tries", "{n} more times"}
VARS = {"hint", "line"}   # fixed phrases assigned to these names, then translated


def _name(f):
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def _text(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def collect():
    keys, plurals = set(), set(PLURAL_ONLY)
    for f in APP.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Call):
                name = _name(node.func)
                args = [_text(a) for a in node.args]
                if name in CALLS:
                    for a in args[:2]:
                        if a and re.search(r"[A-Za-z]{2}", a):
                            keys.add(a)
                            break
                elif name in PLURAL_CALLS and len(args) > 1 and args[1]:
                    plurals.add(args[1])
            elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in VARS for t in node.targets):
                for sub in ast.walk(node.value):
                    if _text(sub) and re.search(r"[A-Za-z]{2} ", _text(sub)):
                        keys.add(_text(sub))
    keys |= {"role:owner", "role:admin", "role:supervisor", "role:agent", "role:viewer", "Hi,"}
    return sorted(keys - plurals), sorted(plurals)


if __name__ == "__main__":
    keys, plurals = collect()
    if "--keys" in sys.argv:
        print(json.dumps({"keys": keys, "plurals": plurals}, ensure_ascii=False, indent=1))
        sys.exit()
    print(f"{len(keys)} phrases, {len(plurals)} plural phrases")
    for code in ("fr", "zh", "ru", "ro"):
        path = APP / "locales" / f"{code}.json"
        cat = json.loads(path.read_text()) if path.exists() else {}
        missing = [k for k in keys + plurals if k not in cat]
        print(f"{code}: {len(missing)} missing")
