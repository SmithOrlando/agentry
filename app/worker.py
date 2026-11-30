"""Background job runner.

`enqueue(fn, *args)` runs `fn` outside the HTTP request, inside an app context
with its own DB connection. Two modes (WORKER_MODE):

* thread (default) – a fixed in-process thread pool. Fine for one web process.
* sync             – run inline; used by tests.

Jobs must be idempotent: a crash mid-job loses it (no persistence). The one exception is
model retries: they are stored in the reply_jobs table and a small loop thread starts them
when due, so they survive restarts. For
multi-process / multi-server deployments replace this module with RQ or Celery
(same `enqueue` signature) — see docs/MAINTENANCE.md › "Scaling the worker".
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from flask import Flask, current_app

log = logging.getLogger(__name__)
_pool: ThreadPoolExecutor | None = None
_app: Flask | None = None


def init_worker(app: Flask) -> None:
    global _pool, _app
    _app = app
    if app.config["WORKER_MODE"] == "thread" and _pool is None:
        _pool = ThreadPoolExecutor(max_workers=app.config["WORKER_THREADS"], thread_name_prefix="agentry-job")
        _start_retry_loop(app)


def _start_retry_loop(app: Flask) -> None:
    """Every RETRY_POLL_SECONDS, start replies whose model retry is due (see conversations.run_due_retries).
    Retries are stored in the database, so a restart doesn't lose them."""
    every = app.config.get("RETRY_POLL_SECONDS", 0)
    if every <= 0:
        return

    def loop():
        from .services.conversations import run_due_retries
        while True:
            time.sleep(every)
            try:
                with app.app_context():
                    run_due_retries()
            except Exception:
                log.exception("retry loop failed")

    threading.Thread(target=loop, name="agentry-retries", daemon=True).start()


def _run(fn, args, kwargs):
    app = _app or current_app._get_current_object()
    with app.app_context():
        try:
            fn(*args, **kwargs)
        except Exception:
            log.exception("background job %s failed", getattr(fn, "__name__", fn))


def enqueue(fn, *args, **kwargs) -> None:
    app = _app or current_app._get_current_object()
    if app.config["WORKER_MODE"] == "sync" or _pool is None:
        _run(fn, args, kwargs)
    else:
        _pool.submit(_run, fn, args, kwargs)
