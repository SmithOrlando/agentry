"""Run Agentry the way production does: one process, a fixed pool of request threads (like gunicorn --threads 16).
gunicorn isn't installed here, so this wraps werkzeug's server with a bounded thread pool."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from werkzeug.serving import BaseWSGIServer
from app import create_app

THREADS = int(os.environ.get("HTTP_THREADS", "16"))


class PoolServer(BaseWSGIServer):
    request_queue_size = 1024
    pool = ThreadPoolExecutor(max_workers=THREADS)

    def process_request(self, request, client_address):
        self.pool.submit(self._handle, request, client_address)

    def _handle(self, request, client_address):
        try:
            self.finish_request(request, client_address)
        except Exception:
            self.handle_error(request, client_address)
        finally:
            self.shutdown_request(request)


if __name__ == "__main__":
    app = create_app()
    import logging; logging.getLogger("werkzeug").setLevel(logging.ERROR)
    srv = PoolServer("127.0.0.1", int(os.environ.get("PORT", "8000")), app)
    print(f"agentry up, {THREADS} http threads, {app.config['WORKER_THREADS']} reply workers", flush=True)
    srv.serve_forever()
