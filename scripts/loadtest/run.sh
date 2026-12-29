#!/bin/bash
# Start the fakes and a throwaway Agentry (its own database in /tmp/agentry-load), ready for lt.py.
#   WORKER_THREADS=32 scripts/loadtest/run.sh        # then: python3 scripts/loadtest/lt.py setup 10
set -e
cd "$(dirname "$0")"
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
export SECRET_KEY=loadtest-only-not-a-real-secret-123456 INSTANCE_DIR=/tmp/agentry-load DATABASE_PATH=/tmp/agentry-load/agentry.db
export PUBLIC_BASE_URL=http://127.0.0.1:8000 FRONTEND_URL=http://127.0.0.1:8000 LOG_LEVEL=WARNING
export ENCRYPTION_KEY=$(python3 -c "import base64;print(base64.urlsafe_b64encode(b'k'*32).decode())")
pgrep -f "loadtest/fakes.py" >/dev/null || (nohup python3 fakes.py > fakes.log 2>&1 &)
pkill -f "loadtest/serve.py" || true; sleep 1
[ "$1" = fresh ] && rm -rf /tmp/agentry-load
mkdir -p /tmp/agentry-load
nohup python3 serve.py > server.log 2>&1 &
for i in $(seq 1 40); do curl -s --noproxy '*' -o /dev/null http://127.0.0.1:8000/healthz && break; sleep 0.5; done
tail -1 server.log
