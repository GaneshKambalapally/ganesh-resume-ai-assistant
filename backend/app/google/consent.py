"""One-time Google consent. Opens a browser, you approve, and a refresh token is saved to backend/.google_token.json.

    python -m app.google.consent
"""

from google_auth_oauthlib.flow import InstalledAppFlow

from app.google.auth import SCOPES, client_config, token_path

if __name__ == "__main__":
    flow = InstalledAppFlow.from_client_config(client_config(), SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    token_path().write_text(creds.to_json(), encoding="utf-8")
    print(f"Saved Google token to {token_path()}")
