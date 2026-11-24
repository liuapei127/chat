import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)
DATA = Path(os.getenv("CHAT_DATA_DIR", str(ROOT / ".data"))).resolve()
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / "chat.sqlite3"
FRONTEND = ROOT / "frontend" / "dist"
API_KEY = os.getenv("CHAT_API_KEY", "").strip()
BASE_URL = os.getenv("CHAT_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1").rstrip("/")
MODEL = os.getenv("CHAT_MODEL", "qwen-plus")
MEMORY_MODEL = os.getenv("CHAT_MEMORY_MODEL", "qwen-turbo")
INVITE = os.getenv("CHAT_INVITE_CODE", "")
DAILY_LIMIT = max(0, int(os.getenv("CHAT_DAILY_LIMIT", "100")))
HISTORY_PAIRS = max(1, min(20, int(os.getenv("CHAT_HISTORY_PAIRS", "10"))))
MEMORY_INTERVAL = max(2, int(os.getenv("CHAT_MEMORY_INTERVAL", "6")))
SECURE_COOKIE = os.getenv("CHAT_SECURE_COOKIE", "false").lower() == "true"
ALLOW_PRIVATE = os.getenv("CHAT_ALLOW_PRIVATE_PROVIDERS", "false").lower() == "true"
MILVUS_URI = os.getenv("CHAT_MILVUS_URI", "").strip()
MILVUS_TOKEN = os.getenv("CHAT_MILVUS_TOKEN", "").strip()
EMBEDDING_MODEL = os.getenv("CHAT_EMBEDDING_MODEL", "text-embedding-v4")
EMBEDDING_DIM = int(os.getenv("CHAT_EMBEDDING_DIM", "1024"))
