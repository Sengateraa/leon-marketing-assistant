import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = Path(os.getenv("LEON_WORKSPACE", ROOT / "workspace")).resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)
DB_PATH = ROOT / "leon.db"

MODEL = os.getenv("LEON_MODEL", "claude-sonnet-5-5")
TOKEN = os.getenv("LEON_TOKEN", "")
USER_NAME = os.getenv("LEON_USER_NAME", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
SITE_KEY = os.getenv("LEON_SITE_KEY", "")
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("LEON_ALLOWED_ORIGINS", "").split(",") if o.strip()]
SITE_PERSONA = os.getenv("LEON_SITE_PERSONA", "You are the assistant for this website.")
MAX_TOOL_ROUNDS = 12
MAX_MESSAGE_CHARS = 20_000
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_CONVERSATION_ID_CHARS = 80
