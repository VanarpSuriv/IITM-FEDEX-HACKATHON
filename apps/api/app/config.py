import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
DATA = ROOT / "data"
STORE = Path(os.getenv("RELAY_STORE", ROOT / "artifacts")).absolute()
PROVIDER = os.getenv("PROVIDER", "mock")
if PROVIDER not in {"mock", "openai"}:
    raise ValueError("PROVIDER must be mock or openai")
MODEL = "local-rules-v1" if PROVIDER == "mock" else os.getenv("MODEL", "gpt-4o-mini")
PROMPT_VERSION = "planner-1.0"


class Limits(BaseModel):
    seconds: float = Field(gt=0, le=3600)
    calls: int = Field(ge=1, le=50)
    hypotheses: int = Field(ge=1, le=8)
    rounds: int = Field(ge=1, le=10)
    tokens: int = Field(ge=1, le=100000)


LIMITS = Limits(
    seconds=os.getenv("MAX_SECONDS", 900),
    calls=os.getenv("MAX_CALLS", 12),
    hypotheses=os.getenv("MAX_HYPOTHESES", 4),
    rounds=os.getenv("MAX_ROUNDS", 4),
    tokens=os.getenv("MAX_TOKENS", 4096),
)
