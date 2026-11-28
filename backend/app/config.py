from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    groq_api_key: str = ""
    groq_model: str = ""
    groq_fallback_models: str = ""  # comma-separated, tried in order when the main model errors (rate limit, outage)

    google_client_id: str = ""
    google_client_secret: str = ""
    google_calendar_id: str = "primary"
    google_scopes: str = "https://www.googleapis.com/auth/calendar.freebusy,https://www.googleapis.com/auth/calendar.events,https://www.googleapis.com/auth/gmail.send"  # comma-separated
    google_fake_outbox_file: str = ""  # dev/test only: events and emails are appended here as JSON lines instead of being sent
    google_token_file: str = ".google_token.json"
    google_token_json: str = ""  # hosting: the token file content as a secret (the disk is not persistent there)
    google_fake_busy_file: str = ""  # dev/test only: JSON list of busy intervals used instead of the real calendar

    # interview availability rules (owner's)
    availability_tz: str = "Asia/Kolkata"
    availability_windows: str = "09:00-12:00,18:00-21:00"  # local times in availability_tz, every day
    notice_hours: int = 24
    buffer_minutes: int = 0  # free time kept before and after each existing event
    slot_minutes: int = 30  # default interview length (30, 45 or 60)
    slot_step_minutes: int = 30  # granularity of suggested start times

    # scheduling requests and owner approval (Stage 5)
    database_url: str = ""  # empty -> in-memory store (lost on restart; dev and tests only)
    telegram_bot_token: str = ""  # from @BotFather
    telegram_chat_id: str = ""  # the owner's chat; only this chat may approve (find it with python -m app.telegram_setup)
    telegram_webhook_secret: str = ""  # optional; derived from approval_signing_secret when empty
    approval_signing_secret: str = ""
    public_base_url: str = ""  # public address of this API (tunnel in dev); used in approval links and as the Telegram webhook address
    owner_email: str = ""  # shown to visitors as the fallback contact in error messages; also the sender in Stage 6
    owner_phone: str = ""  # shown in the email signature
    request_ttl_hours: int = 48
    max_pending_per_email: int = 2
    max_pending_per_ip: int = 5

    qdrant_url: str = ""  # empty -> local on-disk Qdrant
    qdrant_api_key: str = ""
    qdrant_collection: str = "profile_kb"
    qdrant_local_path: str = ".qdrant_local"

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    sparse_model: str = "Qdrant/bm25"
    retrieval_mode: str = "hybrid"  # "dense" or "hybrid" (dense + BM25 fused by Qdrant)
    docs_dir: str = "../pdfs_corrected"

    # chunking (owner-specified)
    chunk_size: int = 300
    chunk_overlap: int = 100

    # retrieval
    top_k: int = 4
    strip_name_from_query: bool = True  # drop the owner's name before searching
    neighbor_expansion: bool = True  # also fetch the chunks next to each hit (facts often straddle 300-char chunks)
    max_context_chunks: int = 8  # hits + neighbours returned to the agent
    score_threshold: float = 0.0  # applies to dense mode only (cosine); hybrid scores are rank-fusion scores, so unused

    # chat service (Stage 3)
    max_output_tokens: int = 700
    max_message_chars: int = 1000
    session_message_cap: int = 20  # messages one chat session may send
    daily_message_cap: int = 500  # messages the whole site may send per day (spend guard); 0 = unlimited
    agent_recursion_limit: int = 12  # about 4 tool calls (each is a model step plus a tool step)
    cors_origins: str = ""  # browsers talk to the website, which proxies to this API, so no origin needs direct access
    proxy_secret: str = ""  # shared with the website (PROXY_SECRET); when set, /chat and /schedule only accept calls carrying it
    chat_per_ip_minute: int = 12
    chat_per_ip_hour: int = 80
    schedule_per_ip_hour: int = 6  # form submissions
    status_per_ip_minute: int = 30  # status polling (the widget polls every 8 seconds)
    retention_days: int = 90  # decided or expired scheduling requests are deleted after this many days

    @property
    def docs_path(self) -> Path:
        p = Path(self.docs_dir)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def local_qdrant_path(self) -> Path:
        p = Path(self.qdrant_local_path)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()

