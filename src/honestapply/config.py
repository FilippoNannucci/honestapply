"""Settings. Read from .env (copy .env.example); every value has a default for the local setup."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]  # the project folder
load_dotenv(ROOT / ".env")

# Generative LLM (decoder). Ollama, Groq and Gemini all accept the same OpenAI-style requests.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:8b")
LLM_API_KEY = os.getenv("LLM_API_KEY", "ollama")  # Ollama ignores it

# Embeddings (encoder). Always local, so the CV text never leaves the laptop for this step.
EMBED_BASE_URL = os.getenv("EMBED_BASE_URL", "http://localhost:11434/v1")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")  # multilingual: Italian postings vs English CV


def _flag(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes")


# Thinking per step: qwen3 "thinks" before answering, which is ~40x slower.
# Off by default; we turn it on only where the eval shows it helps (decided 18 Nov).
THINKING = {
    "extract_requirements": _flag("THINK_EXTRACT", False),
    "judge": _flag("THINK_JUDGE", False),
}

TRACE_DIR = ROOT / "traces"  # git-ignored: traces contain CV text
