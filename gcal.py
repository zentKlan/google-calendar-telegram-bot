"""
OAuth test: log in once, save the tokens, print the next 5 calendar events.
 
Needs client_secret.json (OAuth client of type "Desktop app", downloaded from Google Cloud).
Creates token.json (access + refresh token). Never commit either file.
 
Install: pip install google-auth-oauthlib httpx
"""
import os, httpx
from datetime import datetime, timezone
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

try: 
    # Rights we ask for: see and edit events (this text is shown on Google's consent screen)
    SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
    TOKEN_FILE = "token.json"
 


    def login_in_browser():
        """Full OAuth flow: opens the browser, the user clicks Allow, we get the tokens."""
        flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
        # run_local_server starts a temporary server on localhost, which is our redirect_uri.
        # access_type=offline asks for a refresh token, prompt=consent forces the consent screen
        # (otherwise Google may not send the refresh token a second time).
        return flow.run_local_server(port=0, access_type="offline", prompt="consent")
 
 
    # 1. Try to reuse tokens from the previous run
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
 
    # 2. Access token lives about an hour: renew it silently with the refresh token
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError:
            # The user revoked access (or the refresh token expired): ask again
            print("Access was revoked or expired, logging in again...")
            creds = login_in_browser()
 
    # 3. No tokens at all (first run): full login in the browser
    elif not creds or not creds.valid:
        creds = login_in_browser()
 
    # Save the tokens, readable only by the owner. This file is as secret as a password.
    with open(TOKEN_FILE, "w") as f:
        f.write(creds.to_json())
    os.chmod(TOKEN_FILE, 0o600)
 
    # 4. First real API request: the token goes into the Authorization header
    r = httpx.get(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events",
        headers={"Authorization": f"Bearer {creds.token}"},
        params={
            "timeMin": datetime.now(timezone.utc).isoformat(),  # only upcoming events
            "maxResults": 5,
            "singleEvents": "true",
            "orderBy": "startTime",
        },
        timeout=10,
    )
    r.raise_for_status()
 
    events = r.json().get("items", [])
    if not events:
        print("Login works, but there are no upcoming events. Create one in the calendar.")
    for ev in events:
        print(ev["start"].get("dateTime") or ev["start"].get("date"), ev.get("summary"))
except KeyboardInterrupt:
    print("Script stopped Ctrl^C")
 
