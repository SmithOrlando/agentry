# Load test

Runs Agentry against a fake model and a fake WhatsApp gateway, so nothing real is messaged and no AI costs are spent.
Never point it at your production server: it creates a workspace, numbers and thousands of chats.

```bash
WORKER_THREADS=4 scripts/loadtest/run.sh fresh      # fakes + a throwaway Agentry on :8000
python3 scripts/loadtest/lt.py setup 10             # admin, model key, agent, 10 numbers (Auto mode)
python3 scripts/loadtest/lt.py burst 200            # 200 new chats at once
python3 scripts/loadtest/lt.py burst 120 1          # 1 new chat a second for 2 minutes
python3 scripts/loadtest/lt.py dupes 200            # every webhook sent twice
LLM_RETRY_SCHEDULE=10,20,40 RETRY_POLL_SECONDS=2 WORKER_THREADS=32 scripts/loadtest/run.sh
python3 scripts/loadtest/lt.py outage 200 45        # model down, back after 45 s (-1 = never)
python3 scripts/loadtest/lt.py wa max_per_minute=1000   # change WhatsApp settings
```

Each run prints one line and appends it to `results.jsonl`: intake time, reply wait (median, 95th percentile, last),
replies sent twice, and inbox load times seen by a teammate refreshing every half second.
`WAIT=` sets how long to wait for replies (seconds), `NUMBERS=` how many numbers to use, `RUN_LABEL=` a name for the run.
The fake model answers in 1-5 s; `POST :9101/control {"mode":"ok","min":1,"max":5}` changes that.
Results from 2 December 2026 are in the "Agentry stress test" doc.
