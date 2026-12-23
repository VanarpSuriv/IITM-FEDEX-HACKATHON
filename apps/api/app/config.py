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
AGENT_PROMPT_VERSION = "agent-1.0"


class Limits(BaseModel):
    seconds: float = Field(gt=0, le=3600)
    calls: int = Field(ge=1, le=50)
    hypotheses: int = Field(ge=1, le=8)
    rounds: int = Field(ge=1, le=10)
    tokens: int = Field(ge=1, le=100000)
    model_calls: int = Field(default=12, ge=1, le=50)
    evidence_records: int = Field(default=200, ge=1, le=2000)
    evidence_bytes: int = Field(default=24000, ge=500, le=200000)
    model_timeout_seconds: float = Field(default=60.0, gt=0, le=300)


LIMITS = Limits(
    seconds=float(os.getenv("MAX_SECONDS", "900")),
    calls=int(os.getenv("MAX_CALLS", "12")),
    hypotheses=int(os.getenv("MAX_HYPOTHESES", "4")),
    rounds=int(os.getenv("MAX_ROUNDS", "4")),
    tokens=int(os.getenv("MAX_TOKENS", "4096")),
    model_calls=int(os.getenv("MAX_MODEL_CALLS", "12")),
    evidence_records=int(os.getenv("MAX_EVIDENCE_RECORDS", "200")),
    evidence_bytes=int(os.getenv("MAX_EVIDENCE_BYTES", "24000")),
    model_timeout_seconds=float(os.getenv("MODEL_TIMEOUT_SECONDS", "60.0")),
)
