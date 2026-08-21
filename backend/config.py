import os
from pathlib import Path
from dotenv import load_dotenv

# Base paths
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
UPLOAD_DIR = PROJECT_ROOT / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True, parents=True)

# Load environment variables
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BACKEND_DIR / ".env")

class Config:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    DEFAULT_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    FALLBACK_MODELS: list = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"]
    
    # Document chunking config
    CHUNK_SIZE: int = 500  # characters per chunk
    CHUNK_OVERLAP: int = 80  # character overlap

    @classmethod
    def set_api_key(cls, key: str):
        cls.GEMINI_API_KEY = key.strip()
        os.environ["GEMINI_API_KEY"] = cls.GEMINI_API_KEY

    @classmethod
    def get_api_key(cls) -> str:
        return cls.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY", "")

config = Config()
