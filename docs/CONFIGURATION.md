# Configuration

All settings are environment variables (a `.env` file is loaded by `wsgi.py`). Defaults are for
local development. Source of truth: `app/config.py`.

## Must set in production
| Variable | Why |
|---|---|
| `SECRET_KEY` | Signs session cookies. Long random string. Changing it logs everyone out. |
| `ENCRYPTION_KEY` | Fernet key that encrypts API keys and WhatsApp credentials. Generate: `python3 -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`. **Back it up. Losing it makes stored keys unreadable** (users would re-enter them). If unset, a key is generated into `INSTANCE_DIR/encryption.key` (OK for dev, risky in containers without a volume). |
| `PUBLIC_BASE_URL` | Public https URL of the site (the nginx `web` container); used to build webhook URLs given to WhatsApp providers. |
| `FRONTEND_URL` | Where people open the Vue app; used in invite links. Same as `PUBLIC_BASE_URL` behind nginx. |
| `SESSION_COOKIE_SECURE=true` | Cookies only over HTTPS. |
| `PLATFORM_LLM_*` | The hidden default model (below). |

## All variables
| Variable | Default | Meaning |
|---|---|---|
| `SECRET_KEY` | `dev-insecure-change-me` | see above |
| `INSTANCE_DIR` | `./instance` | Runtime data folder |
| `DATABASE_PATH` | `INSTANCE_DIR/agentry.db` | SQLite file |
| `UPLOAD_DIR` | `INSTANCE_DIR/uploads` | Knowledge files, one subfolder per workspace |
| `MAX_UPLOAD_MB` | `20` | Request size limit (413 above it) |
| `PUBLIC_BASE_URL` | `http://localhost:5001` | see above |
| `FRONTEND_URL` | `http://localhost:5173` | see above (Vite dev server by default) |
| `ENCRYPTION_KEY` | generated file | see above |
| `ALLOW_REGISTRATION` | `true` | Default for Admin › Sign-up › "Anyone can create an account" (the admin page wins once saved). `false` = only invites |
| `PLATFORM_ADMIN_EMAILS` | empty | Comma-separated emails that are always platform admins. The first account on a fresh install is one automatically; `flask make-admin EMAIL` adds more |
| `VERIFY_TOKEN_HOURS` | `48` | How long an email confirmation link works |
| `INVITE_EXPIRY_DAYS` | `7` | How long a team invite link works (Settings › Team › Resend makes a fresh one) |
| `SESSION_COOKIE_SECURE` | `false` | |
| `LOG_LEVEL` | `INFO` | |
| `PLATFORM_LLM_PROVIDER` | empty (none) | `openai`, `anthropic`, `gemini`, `deepseek`, `qwen`, `openai_compatible`. Empty = no hidden default: every workspace adds its own key |
| `PLATFORM_LLM_MODEL` | empty | Model id for that provider |
| `PLATFORM_LLM_API_KEY` | — | Key for that provider |
| `PLATFORM_LLM_BASE_URL` | provider default | Needed for `openai_compatible`; optional otherwise (proxies) |
| `LLM_TIMEOUT_SECONDS` | `60` | Per model call |
| `LLM_QUICK_RETRY_DELAYS` | `2,5` | Seconds between quick retries when every model failed with a temporary error (timeout, 429, 5xx). Not used for wrong keys |
| `LLM_RETRY_SCHEDULE` | `30,120,600` | Seconds until each later retry of a reply whose model call failed (stored in the database, survives restarts). After the last one the chat goes to **Needs you**; nothing is sent to the customer |
| `RETRY_POLL_SECONDS` | `10` | How often the API checks for retries that are due |
| `ENABLE_TEST_TOOLS` | `false` | Developers only: Sandbox numbers, the Simulate button and the placeholder `mock` model. **Never on a public server** |
| `META_GRAPH_VERSION` | `v24.0` | Graph API version for Cloud API sends. Meta retires versions about 2 years after release: bump it when they deprecate |
| `WHATSAPP_HTTP_TIMEOUT` | `20` | Per provider call |
| `REPLY_DELAYS_ENABLED` | `true` | Human-like random wait before auto replies (`false` in dev/tests) |
| `EVOLUTION_SERVER_URL` / `EVOLUTION_API_KEY` | empty | Shared Evolution server for QR-linked numbers (Admin › WhatsApp server overrides). With the bundled server: `http://evolution:8080` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME` | empty, `587`, `starttls`, …, `Agentry` | Outgoing email for confirmation links (Admin › Email overrides). Email confirmation is only enforced once a host and From address are set |
| `WORKER_THREADS` | `4` | Background job threads (replies + indexing in parallel) |
| `WORKER_MODE` | `thread` | `thread` or `sync` (inline; tests) |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `900` / `120` | Characters per knowledge chunk. Run `flask reindex` after changing |
| `RETRIEVAL_TOP_K` | `4` | Chunks put in each prompt |
| `ALLOW_PRIVATE_URL_FETCH` | `false` | Allow "Add a web page" to fetch internal IPs (SSRF guard off). Keep false |

## Platform settings (Admin pages, stored in the database)
The platform admin edits these at **/admin**; they apply to every workspace and override the matching
environment variables once saved (`app/services/platform.py`): the default model and its key, starter agents
and the default agent/reply mode for new workspaces, the shared Evolution server, SMTP, and sign-up rules
(open registration, email confirmation). Keys and passwords are stored encrypted with `ENCRYPTION_KEY` and
never sent back to the browser.

## Settings that live in the database (per workspace, edited in the UI)
Defaults are in `app/services/settings.py`: model source/provider/model/temperature/max tokens/
fallback; WhatsApp defaults and sending limits; opt-out and handoff keywords; never-talk-about
topics; reply signature; business hours; away message; retention days.

## Frontend
The Vue app has no runtime configuration: it always calls `/api` on its own origin.
For development, `AGENTRY_API` (default `http://localhost:5001`) tells the Vite dev proxy where Flask runs.
