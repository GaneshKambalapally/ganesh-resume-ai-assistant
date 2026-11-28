"""MCP client: starts the calendar MCP server over stdio and calls get_free_busy."""

import asyncio
import json
import os
import sys
from datetime import datetime, timezone

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.availability import Interval
from app.google import alerts
from app.config import BACKEND_DIR

TIMEOUT_S = 25


class CalendarUnavailable(RuntimeError):
    pass


async def call_tool(name: str, args: dict, timeout: float = TIMEOUT_S) -> dict:
    """Call one tool of the Google MCP server and return its JSON result."""

    async def go() -> dict:
        async with stdio_client(_params()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                res = await session.call_tool(name, args)
                text = "".join(getattr(c, "text", "") for c in res.content)
                if res.isError:
                    raise CalendarUnavailable(text or "google error")
                return json.loads(text)

    try:
        return await asyncio.wait_for(go(), timeout)
    except CalendarUnavailable as exc:
        alerts.maybe_alert(str(exc))
        raise
    except Exception as exc:
        alerts.maybe_alert(str(exc))
        raise CalendarUnavailable(str(exc)) from exc


def _params() -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_server.calendar_server"], env=dict(os.environ), cwd=str(BACKEND_DIR))


async def _call(lo: datetime, hi: datetime) -> list[Interval]:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server.calendar_server"],
        env=dict(os.environ),
        cwd=str(BACKEND_DIR),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_free_busy", {"time_min": lo.isoformat(), "time_max": hi.isoformat()})
            text = "".join(getattr(c, "text", "") for c in res.content)
            if res.isError:
                raise CalendarUnavailable(text or "calendar error")
            data = json.loads(text)
    return [(datetime.fromisoformat(b["start"].replace("Z", "+00:00")), datetime.fromisoformat(b["end"].replace("Z", "+00:00"))) for b in data["busy"]]


async def fetch_busy(lo: datetime, hi: datetime) -> list[Interval]:
    lo, hi = lo.astimezone(timezone.utc), hi.astimezone(timezone.utc)
    try:
        return await asyncio.wait_for(_call(lo, hi), TIMEOUT_S)
    except CalendarUnavailable as exc:
        alerts.maybe_alert(str(exc))
        raise
    except Exception as exc:  # timeout, server crash, not authorised
        alerts.maybe_alert(str(exc))
        raise CalendarUnavailable(str(exc)) from exc
