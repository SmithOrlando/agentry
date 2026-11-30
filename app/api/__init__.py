"""JSON API under /api. All routes are workspace-scoped through g.workspace_id."""
from flask import Blueprint, g, jsonify, request

bp = Blueprint("api", __name__, url_prefix="/api")


def body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def ws() -> int:
    return g.workspace_id


# Errors from services we call (AI providers, the WhatsApp server, SMTP) use 424 Failed Dependency, not 502:
# Cloudflare replaces a 502 from the origin with its own HTML page, hiding the real message from the app.
def err(message: str, status: int = 400, **extra):
    """JSON error. Fixed English messages are translated to the reader's language (see app/i18n.py);
    build messages with values using tr("… {x} …", x=value)."""
    from ..i18n import tr
    return jsonify(error=tr(message), **extra), status


from . import auth, playground, agents, knowledge, whatsapp, inbox, settings, admin  # noqa: E402,F401
