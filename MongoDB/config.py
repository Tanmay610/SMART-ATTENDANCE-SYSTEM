import os
from pathlib import Path
from dotenv import load_dotenv
from app_paths import get_bundle_dir, get_data_dir

DEFAULT_MONGODB_URI = "mongodb://localhost:27017/"
MONGO_SERVER_SELECTION_TIMEOUT_MS = 5000


def get_mongodb_uri() -> str:
    """Load MONGODB_URI from .env or environment, falling back to local MongoDB."""
    for env_dir in (get_data_dir(), get_bundle_dir(), Path(__file__).resolve().parent.parent):
        env_file = env_dir / ".env"
        if env_file.exists():
            load_dotenv(dotenv_path=env_file)
            break
    else:
        load_dotenv()
    uri = os.getenv("MONGODB_URI", "").strip()
    return uri or DEFAULT_MONGODB_URI
