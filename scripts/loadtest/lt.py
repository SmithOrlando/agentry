"""Agentry load test driver.

  python3 lt.py setup N_NUMBERS          create admin, model key, agent, N generic numbers -> rig.json
  python3 lt.py burst CHATS [RATE]       CHATS new customers write at once (or RATE msgs/s); measure intake + reply latency
  python3 lt.py outage CHATS             model down for a while mid-burst, then back
  python3 lt.py restart CHATS            burst, kill the server mid-way, restart, see what was lost
  python3 lt.py dupes CHATS              every webhook delivered twice (providers retry)
Results are appended to results.jsonl.
"""
import json, os, random, statistics, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import requests

os.environ["NO_PROXY"] = "127.0.0.1,localhost"
API = os.environ.get("AGENTRY_URL", "http://127.0.0.1:8000")
GW = os.environ.get("FAKE_GATEWAY", "http://127.0.0.1:9102")
MODEL = os.environ.get("FAKE_MODEL", "http://127.0.0.1:9101")
HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.join(HERE, "rig.json")
RUN = os.environ.get("RUN_LABEL", "")


def session():
    s = requests.Session(); s.trust_env = False
    return s


def login(s, rig):
    r = s.post(API + "/api/auth/login", json={"email": rig["email"], "password": rig["password"]})
    r.raise_for_status()
    s.headers["X-CSRF-Token"] = s.get(API + "/api/me").json()["csrf"]


def setup(n_numbers):
    s = session()
    email, pw = "load@test.co", "password123"
    r = s.post(API + "/api/auth/register", json={"email": email, "password": pw, "name": "Load", "workspace_name": "Load Co"})
    if r.status_code != 200:
        s.post(API + "/api/auth/login", json={"email": email, "password": pw}).raise_for_status()
    s.headers["X-CSRF-Token"] = s.get(API + "/api/me").json()["csrf"]
    s.put(API + "/api/settings/providers/openai_compatible", json={"api_key": "fake", "base_url": MODEL + "/v1"}).raise_for_status()
    s.patch(API + "/api/settings/llm", json={"source": "byok", "provider": "openai_compatible", "model": "fake-model", "fallback": False}).raise_for_status()
    agents = s.get(API + "/api/agents").json()["agents"]
    agent_id = agents[0]["id"]
    wa = {"default_agent_id": agent_id, "default_mode": "auto", "max_per_minute": int(os.environ.get("MAX_PER_MIN", "20"))}
    s.patch(API + "/api/settings/whatsapp", json=wa).raise_for_status()
    # business hours: open all day so "auto" always answers
    hours = {d: ["00:00", "23:59"] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
    s.patch(API + "/api/settings/general", json={"business_hours": hours}).raise_for_status()
    hooks = []
    for i in range(n_numbers):
        r = s.post(API + "/api/whatsapp/connections", json={"name": f"Line {i+1}", "provider": "generic",
                                                             "config": {"send_url": f"{GW}/send/{i}"}})
        r.raise_for_status(); c = r.json()["connection"]
        s.patch(API + f"/api/whatsapp/connections/{c['id']}", json={"default_agent_id": agent_id, "default_mode": "auto"})
        hooks.append(c["webhook_url"].replace(c["webhook_url"].split("/webhooks/")[0], API))
    json.dump({"email": email, "password": pw, "hooks": hooks, "agent_id": agent_id}, open(RIG, "w"))
    print("rig ready:", len(hooks), "numbers")


def pct(xs, p):
    if not xs: return None
    xs = sorted(xs); k = (len(xs) - 1) * p / 100
    f = int(k); c = min(f + 1, len(xs) - 1)
    return round(xs[f] + (xs[c] - xs[f]) * (k - f), 2)


def send_inbound(hook, sender, text, mid):
    t = time.time()
    try:
        r = requests.post(hook, json={"from": sender, "name": "Cust " + sender[-4:], "text": text, "id": mid},
                          timeout=60, proxies={"http": None, "https": None})
        return sender, t, time.time() - t, r.status_code
    except Exception as e:
        return sender, t, time.time() - t, repr(e)[:60]


class InboxProbe(threading.Thread):
    """A teammate with the inbox open: lists chats every 0.5 s and records how long each load takes."""
    def __init__(self, rig):
        super().__init__(daemon=True); self.rig = rig; self.times = []; self.errors = 0; self.stop = False

    def run(self):
        s = session(); login(s, self.rig)
        while not self.stop:
            t = time.time()
            try:
                r = s.get(API + "/api/inbox/chats", timeout=60)
                if r.status_code != 200: self.errors += 1
            except Exception:
                self.errors += 1
            self.times.append(time.time() - t)
            time.sleep(0.5)


def sent_by_sender():
    sent = requests.get(GW + "/sent", proxies={"http": None, "https": None}).json()["sent"]
    out = {}
    for m in sent: out.setdefault(m["to"], []).append(m["at"])
    return out


def chats_state(rig):
    s = session(); login(s, rig)
    allc = s.get(API + "/api/inbox/chats?filter=all", timeout=60).json()
    needs = s.get(API + "/api/inbox/chats?filter=needs_you", timeout=60).json()
    drafts = s.get(API + "/api/inbox/chats?filter=drafts", timeout=60).json()
    return allc, needs, drafts


def burst(chats, rate=None, wait=300, label="burst", prefix=None, dupes=False, on_progress=None):
    rig = json.load(open(RIG)); hooks = rig["hooks"][:int(os.environ.get("NUMBERS", "999"))]
    requests.post(GW + "/reset", proxies={"http": None, "https": None})
    prefix = prefix or time.strftime("%H%M%S")
    senders = [f"57{prefix}{i:05d}" for i in range(chats)]
    probe = InboxProbe(rig); probe.start()
    t0 = time.time(); results = []
    with ThreadPoolExecutor(max_workers=min(200, chats)) as ex:
        futs = []
        for i, snd in enumerate(senders):
            if rate:
                due = t0 + i / rate
                while time.time() < due: time.sleep(0.002)
            hook = hooks[i % len(hooks)]
            futs.append(ex.submit(send_inbound, hook, snd, f"Hello, what are your opening hours? ({i})", f"m-{prefix}-{i}"))
            if dupes:
                futs.append(ex.submit(send_inbound, hook, snd, f"Hello, what are your opening hours? ({i})", f"m-{prefix}-{i}"))
        results = [f.result() for f in futs]
    intake_s = time.time() - t0
    sent_at = {r[0]: r[1] for r in results}
    # wait for replies
    deadline = time.time() + wait; replied = {}
    while time.time() < deadline:
        got = sent_by_sender()
        replied = {k: v for k, v in got.items() if k in sent_at}
        if on_progress: on_progress(time.time() - t0, len(replied))
        if len(replied) >= chats: break
        time.sleep(1)
    probe.stop = True; probe.join(timeout=5)
    lat = [min(v) - sent_at[k] for k, v in replied.items()]
    acc = [r[2] for r in results]; errs = [r for r in results if r[3] != 200]
    doubles = sum(1 for v in replied.values() if len(v) > 1)
    out = {"run": RUN, "label": label, "chats": chats, "rate": rate, "numbers": len(hooks),
           "intake_seconds": round(intake_s, 2), "webhook_ok": len(results) - len(errs), "webhook_errors": len(errs),
           "error_kinds": sorted({str(e[3]) for e in errs})[:5],
           "accept_p50": pct(acc, 50), "accept_p95": pct(acc, 95), "accept_max": round(max(acc), 2),
           "replied": len(replied), "waited_s": round(time.time() - t0, 1), "double_replies": doubles,
           "reply_p50": pct(lat, 50), "reply_p95": pct(lat, 95), "reply_max": round(max(lat), 1) if lat else None,
           "inbox_p50": pct(probe.times, 50), "inbox_p95": pct(probe.times, 95), "inbox_max": round(max(probe.times), 2) if probe.times else None,
           "inbox_errors": probe.errors, "senders": senders}
    return out


def record(out):
    keep = {k: v for k, v in out.items() if k != "senders"}
    with open(os.path.join(HERE, "results.jsonl"), "a") as f: f.write(json.dumps(keep) + "\n")
    print(json.dumps(keep))


def model(mode, **kw):
    requests.post(MODEL + "/control", json={"mode": mode, **kw}, proxies={"http": None, "https": None})


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "setup":
        setup(int(sys.argv[2]))
    elif cmd == "burst":
        chats = int(sys.argv[2]); rate = float(sys.argv[3]) if len(sys.argv) > 3 else None
        record(burst(chats, rate, wait=int(os.environ.get("WAIT", "300")), label=os.environ.get("LABEL", "burst")))
    elif cmd == "dupes":
        record(burst(int(sys.argv[2]), wait=int(os.environ.get("WAIT", "300")), label="duplicate webhooks", dupes=True))


def set_wa(**kw):
    rig = json.load(open(RIG)); s = session(); login(s, rig)
    s.patch(API + "/api/settings/whatsapp", json=kw).raise_for_status()


if __name__ == "__main__" and sys.argv[1] == "wa":
    set_wa(**{k: (int(v) if v.isdigit() else v) for k, v in (a.split("=") for a in sys.argv[2:])})
    print("ok")


def outage(chats, back_after, wait):
    """Model is down when the burst arrives; it comes back after back_after seconds (or never if < 0)."""
    model("down")
    holder = {}
    def prog(el, n):
        if back_after >= 0 and el >= back_after and not holder.get("up"):
            model("ok", min=1.0, max=5.0); holder["up"] = el
    out = burst(chats, wait=wait, label=f"model down, back after {back_after}s" if back_after >= 0 else "model down the whole time",
                on_progress=prog)
    rig = json.load(open(RIG))
    import sqlite3
    db = sqlite3.connect(os.environ.get("DATABASE_PATH", "/tmp/agentry-load/agentry.db"))
    snd = set(out["senders"])
    rows = db.execute("SELECT ct.wa_id, c.handoff_active, "
                      "(SELECT COUNT(*) FROM messages m WHERE m.chat_id=c.id AND m.direction='out' AND m.status='sent') "
                      "FROM chats c JOIN contacts ct ON ct.id=c.contact_id").fetchall()
    mine = [r for r in rows if r[0] in snd]
    out["needs_you"] = sum(1 for r in mine if r[1])
    out["neither_replied_nor_needs_you"] = sum(1 for r in mine if not r[1] and r[2] == 0)
    out["model_calls_total"] = requests.get(MODEL + "/state", proxies={"http": None}).json()["calls"]
    out["pending_retry_jobs"] = db.execute("SELECT COUNT(*) FROM reply_jobs WHERE status='pending'").fetchone()[0]
    model("ok", min=1.0, max=5.0)
    return out


if __name__ == "__main__" and sys.argv[1] == "outage":
    record(outage(int(sys.argv[2]), int(sys.argv[3]), int(os.environ.get("WAIT", "300"))))
