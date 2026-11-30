#!/usr/bin/env python3
"""List interface phrases each language is missing.

The English text is the key (see src/i18n.js). This collects every phrase the app can show:
  - literals passed to t(), tn(), toast(), ask() and ask's title/ok options
  - English text inside <script> blocks and router.js (labels, hints, page titles...), which pages
    translate when they display them
Usage:  python3 frontend/scripts/i18n_check.py            summary per language
        python3 frontend/scripts/i18n_check.py --missing fr   list what French lacks
        python3 frontend/scripts/i18n_check.py --keys          every key (JSON)
"""
import json, pathlib, re, subprocess, sys

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
LANGS = ["fr", "zh", "ru", "ro"]
STR = r'"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\''
CALL = re.compile(r"\b(?:t|toast|ask)\(\s*(?:" + STR + r")")
PLURAL = re.compile(r"\btn\([^,()]+(?:\([^()]*\))?,\s*(?:" + STR + r")")
LIT = re.compile(STR)
SKIP_LINE = re.compile(r"^\s*(import|//|\*|/\*)|console\.|localStorage|querySelector|addEventListener|matchMedia|setAttribute|\$\{")
NOT_TEXT = re.compile(r"^(https?:|/|#|var\(|\.|@|[\w.-]+\.(vue|js|css)$|[a-z0-9_]+$|[a-z]+(-[a-z0-9]+)+$|[A-Z_]+$)")
# Script literals that are not interface text.
IGNORE = {"GET", "POST", "PATCH", "PUT", "DELETE", "Content-Type", "X-CSRF-Token", "X-Lang", "Agentry", "UTC",
          "DELETE", "application/json", "OK"}


def unq(m):
    s = m.group(1) if m.group(1) is not None else m.group(2)
    return s.replace('\\"', '"').replace("\\'", "'").replace('\\n', '\n')


def looks_like_text(s):
    s = s.strip()
    if not s or s in IGNORE or NOT_TEXT.match(s) or "/" in s and " " not in s:
        return False
    if re.fullmatch(r"[\w/]+\.\w+", s) or re.match(r"^[a-z]+:", s):
        return False
    return bool(re.search(r"[A-Za-z]", s)) and (s[0].isupper() or " " in s or s[0] in "{✓•←+")


# Shown the same in every language: product names, language names, protocols, sample addresses.
SAME_EVERYWHERE = {"Agentry", "Anthropic", "DeepSeek", "Google Gemini", "OpenAI", "WhatsApp", "English", "Español",
                   "Français", "Português", "Română", "SSL", "STARTTLS", "PDF, DOCX, XLSX, CSV, TXT, MD",
                   "https://evo.your-domain.com", "https://openrouter.ai/api/v1", "https://…/v1",
                   "no-reply@your-domain.com", "smtp.gmail.com"}


def collect():
    keys, plurals = set(), set()
    files = sorted(list(SRC.rglob("*.vue")) + list(SRC.rglob("*.js")))
    for f in files:
        if f.parent.name == "locales" or f.name in ("i18n.js", "AppIcon.vue", "BrandMark.vue"):
            continue
        text = f.read_text()
        for m in CALL.finditer(text):
            keys.add(unq(m))
        for m in PLURAL.finditer(text):
            plurals.add(unq(m))
        for m in re.finditer(r"\b(?:title|ok):\s*(?:" + STR + r")", text):
            if looks_like_text(unq(m)):
                keys.add(unq(m))
        # script text shown through t(variable) at display time
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", text, re.S) if f.suffix == ".vue" else [text]
        for block in scripts:
            for line in block.splitlines():
                if SKIP_LINE.search(line):
                    continue
                for m in LIT.finditer(line):
                    s = unq(m)
                    if looks_like_text(s):
                        keys.add(s)
    keys -= plurals
    keys -= SAME_EVERYWHERE
    keys = {k for k in keys if not re.search(r"<a href|\\\\w|\{x\}", k)}   # linkify regex, doc examples
    keys |= {f"role:{r}" for r in ("owner", "admin", "supervisor", "agent", "viewer")}
    return sorted(keys), sorted(plurals)


def catalog(code):
    js = SRC / "locales" / f"{code}.js"
    out = subprocess.run(["node", "--input-type=module", "-e",
                          f"import c from '{js.as_uri()}'; console.log(JSON.stringify(c))"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def main():
    keys, plurals = collect()
    if "--keys" in sys.argv:
        print(json.dumps({"keys": keys, "plurals": plurals}, ensure_ascii=False, indent=1))
        return
    if "--missing" in sys.argv:
        code = sys.argv[sys.argv.index("--missing") + 1]
        c = catalog(code)
        for k in keys + plurals:
            if k not in c:
                print(k)
        return
    en = catalog("en")
    bad = [p for p in plurals if p not in en]
    print(f"{len(keys)} phrases, {len(plurals)} plural phrases")
    if bad:
        print("English plural forms missing in locales/en.js:", *bad, sep="\n  ")
    worst = 0
    for code in LANGS:
        c = catalog(code)
        missing = [k for k in keys + plurals if k not in c]
        wrong_plural = [p for p in plurals if p in c and not isinstance(c[p], dict)]
        holes = [k for k in keys if k in c and isinstance(c[k], str) and
                 sorted(re.findall(r"\{\w+\}", k)) != sorted(re.findall(r"\{\w+\}", c[k]))]
        print(f"{code}: {len(missing)} missing, {len(wrong_plural)} plural not an object, {len(holes)} placeholder mismatches")
        for h in holes[:10]:
            print("   placeholder mismatch:", h)
        worst = max(worst, len(missing) + len(wrong_plural) + len(holes))
    sys.exit(1 if bad or ("--strict" in sys.argv and worst) else 0)


if __name__ == "__main__":
    main()
