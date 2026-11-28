"""Stage 3: streaming chat API.  Run:  uvicorn app.api:app --port 8000

POST /chat  {message, sessionId}  ->  Server-Sent Events, one JSON ChatEvent per `data:` line
(token, tool_start, tool_end, sources, done, error). Same protocol as frontend/src/lib/chat-types.ts.
"""

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel

from app import retention, runtime
from app.google import alerts as google_alerts
from app.config import get_settings
from app.guard import REFUSE_LEAK, SESSION_ID_RE, UsageLimits, check_input, leaks_prompt
from app.notify import get_notifier
from app.ratelimit import guard
from app.rag.agent import build_agent, fallback_models
from app.requests_store import MemoryStore, PgStore
from app.schedule_api import router as schedule_router

log = logging.getLogger("chat")
logging.basicConfig(level=logging.INFO, format="%(message)s")
for noisy in ("httpx", "httpcore"):  # their INFO lines contain request URLs, and Telegram URLs contain the bot token
    logging.getLogger(noisy).setLevel(logging.WARNING)

TOOL_LABELS = {"search_profile", "check_availability", "current_datetime", "propose_schedule_form"}
REFUSAL_PREFIXES = ("i don't have that information", "i can only", "sorry")


class ChatRequest(BaseModel):
    message: str
    sessionId: str


def sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def friendly_error(exc: Exception) -> str:
    text = f"{type(exc).__name__} {exc}".lower()
    if "429" in text or "rate" in text and "limit" in text:
        return "The assistant is busy right now. Please try again in a minute."
    if "timeout" in text or "timed out" in text:
        return "The assistant took too long to answer. Please try again."
    return "Something went wrong on my side. Please try again, or email ganeshkambalapally@gmail.com."


def _text(content) -> str:
    if isinstance(content, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return content or ""


async def _init_schema_until_ready(store: PgStore, delay_s: float = 60.0) -> None:
    """Create or update the tables; if the database is unreachable, keep trying instead of crashing the API."""
    while True:
        try:
            await asyncio.to_thread(store.init_schema)
            return
        except Exception as exc:
            log.error("database not ready (%s); retrying in %ds", type(exc).__name__, int(delay_s))
            await asyncio.sleep(delay_s)


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    schema_job = None
    if app.state.configure_runtime:
        if s.database_url:
            store = PgStore(s.database_url)
            schema_job = asyncio.create_task(_init_schema_until_ready(store))  # chat must not depend on the database being up at start
        else:
            logging.getLogger("chat").warning("DATABASE_URL not set: interview requests are kept in memory only")
            store = MemoryStore()
        runtime.configure(store, get_notifier())
        try:
            from app.telegram_setup import register_webhook

            if await asyncio.to_thread(register_webhook):
                logging.getLogger("chat").info("Telegram webhook registered")
        except Exception as exc:
            logging.getLogger("chat").warning("Telegram webhook not registered: %s", type(exc).__name__)
    app.state.agent = app.state.agent_override or build_agent(checkpointer=InMemorySaver(), scheduling_stubs=True, fallbacks=fallback_models())
    app.state.limits = UsageLimits(s.session_message_cap, s.daily_message_cap)
    jobs = [asyncio.create_task(retention.run_forever()), asyncio.create_task(google_alerts.watch_google())] if app.state.configure_runtime else []
    yield
    for job in jobs + ([schema_job] if schema_job else []):
        job.cancel()


def create_app(agent=None, configure_runtime: bool = True) -> FastAPI:
    """`agent` lets tests inject an agent built on a scripted model; tests set `configure_runtime=False` and use runtime.configure."""
    app = FastAPI(title="Resume chat API", lifespan=lifespan)
    app.state.agent_override = agent
    app.state.configure_runtime = configure_runtime
    app.include_router(schedule_router)
    s = get_settings()
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()], allow_methods=["POST", "GET"], allow_headers=["*"])

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        log.exception("unhandled error on %s", request.url.path)  # details stay in the log, never in the response
        return JSONResponse({"error": "Something went wrong on the server. Please try again in a moment.", "alternatives": []}, status_code=500)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        return resp

    @app.get("/")
    def root():
        """Hosts probe `/`; give them (and curious visitors) a plain answer instead of a 404."""
        return {"service": "resume-assistant-api", "status": "ok"}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/chat")
    async def chat(req: ChatRequest, request: Request):
        s = get_settings()
        if (denied := guard(request, "chat", [(s.chat_per_ip_minute, 60), (s.chat_per_ip_hour, 3600)])) is not None:
            return denied
        message = req.message.strip()
        if not message:
            return JSONResponse({"error": "Message is required"}, status_code=400)
        if not SESSION_ID_RE.match(req.sessionId):
            return JSONResponse({"error": "Invalid session id"}, status_code=400)

        refusal = check_input(message, s.max_message_chars) or app.state.limits.try_consume(req.sessionId)
        if refusal:
            log.info(json.dumps({"event": "blocked", "session": req.sessionId[:8], "reason": refusal[:40]}))

            async def blocked():
                yield sse({"type": "token", "text": refusal})
                yield sse({"type": "done"})

            return StreamingResponse(blocked(), media_type="text/event-stream", headers={"Cache-Control": "no-cache, no-transform"})

        return StreamingResponse(
            run_agent(app.state.agent, message, req.sessionId, s.agent_recursion_limit),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
        )

    return app


async def run_agent(agent, message: str, session_id: str, recursion_limit: int):
    started = time.perf_counter()
    answer, tools_used, sources, tokens, models = [], [], [], {"in": 0, "out": 0}, []
    streamed_this_step = False
    try:
        async for mode, data in agent.astream(
            {"messages": [{"role": "user", "content": message}]},
            config={"configurable": {"thread_id": session_id}, "recursion_limit": recursion_limit},
            stream_mode=["messages", "updates"],
        ):
            if mode == "messages":
                chunk, _meta = data
                if isinstance(chunk, AIMessageChunk) and not chunk.tool_call_chunks:
                    text = _text(chunk.content)
                    if text:
                        streamed_this_step = True
                        answer.append(text)
                        yield sse({"type": "token", "text": text})
                continue
            for node, update in data.items():
                for m in (update or {}).get("messages", []):
                    if isinstance(m, AIMessage):
                        name = (m.response_metadata or {}).get("model_name")
                        if name and name not in models:
                            models.append(name)
                        usage = m.usage_metadata or {}
                        tokens["in"] += usage.get("input_tokens", 0)
                        tokens["out"] += usage.get("output_tokens", 0)
                        for tc in m.tool_calls:
                            if tc["name"] in TOOL_LABELS:
                                tools_used.append(tc["name"])
                                yield sse({"type": "tool_start", "name": tc["name"]})
                        if not m.tool_calls and not streamed_this_step and _text(m.content):  # model that does not stream
                            answer.append(_text(m.content))
                            yield sse({"type": "token", "text": _text(m.content)})
                        streamed_this_step = False
                    elif isinstance(m, ToolMessage):
                        yield sse({"type": "tool_end", "name": m.name or ""})
                        if m.name == "propose_schedule_form" and isinstance(m.artifact, dict):
                            yield sse({"type": "form", "form": m.artifact})
                        for a in (m.artifact if m.name == "search_profile" and isinstance(m.artifact, list) else []):
                            ref = {"file": a["doc_title"], "section": a["section"]}
                            if ref not in sources:
                                sources.append(ref)
        full = "".join(answer).strip()
        if leaks_prompt(full):
            log.warning(json.dumps({"event": "leak_blocked", "session": session_id[:8]}))
            yield sse({"type": "error", "message": REFUSE_LEAK})
            return
        if sources and not full.lower().startswith(REFUSAL_PREFIXES):
            yield sse({"type": "sources", "sources": sources[:4]})
        yield sse({"type": "done"})
    except Exception as exc:  # Groq 429/timeouts, tool failures: tell the visitor, log the detail
        log.exception("chat failed")
        yield sse({"type": "error", "message": friendly_error(exc)})
    finally:
        log.info(json.dumps({
            "event": "chat", "session": session_id[:8], "models": models, "tools": tools_used, "sources": len(sources),
            "latency_ms": round((time.perf_counter() - started) * 1000), "tokens_in": tokens["in"], "tokens_out": tokens["out"],
            "answer_chars": len("".join(answer)),
        }))


app = create_app()
