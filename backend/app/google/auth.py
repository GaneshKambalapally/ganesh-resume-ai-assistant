"""Google OAuth for the calendar MCP server: one-time consent writes a refresh token, later runs refresh silently."""

import json
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from app.config import BACKEND_DIR, get_settings

SCOPES = [x.strip() for x in get_settings().google_scopes.split(",") if x.strip()]  # free/busy, calendar events, Gmail send


class NotAuthorized(RuntimeError):
    """No usable Google token: the owner must run `python -m app.google.consent`."""


def token_path() -> Path:
    p = Path(get_settings().google_token_file)
    return p if p.is_absolute() else BACKEND_DIR / p


def client_config() -> dict:
    s = get_settings()
    if not s.google_client_id or not s.google_client_secret:
        raise NotAuthorized("GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are not set in backend/.env")
    return {
        "installed": {
            "client_id": s.google_client_id,
            "client_secret": s.google_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }


def load_credentials() -> Credentials:
    raw = get_settings().google_token_json  # hosting: the token is a secret, not a file (refreshed in memory only)
    path = None if raw else token_path()
    if path is not None and not path.exists():
        raise NotAuthorized("Google Calendar is not connected yet (run `python -m app.google.consent`).")
    info = json.loads(raw if raw else path.read_text(encoding="utf-8"))
    missing = set(SCOPES) - set(info.get("scopes") or [])
    if missing:
        raise NotAuthorized("Google consent is missing permissions (run `python -m app.google.consent` again): " + ", ".join(sorted(m.rsplit("/", 1)[-1] for m in missing)))
    creds = Credentials.from_authorized_user_info(info, SCOPES)
    if not creds.valid:
        try:
            creds.refresh(Request())
        except RefreshError as exc:  # revoked, or the 7-day testing-mode expiry
            raise NotAuthorized("Google consent expired or was revoked (run `python -m app.google.consent` again).") from exc
        if path is not None:
            path.write_text(creds.to_json(), encoding="utf-8")
    return creds
