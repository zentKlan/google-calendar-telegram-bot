"""
OAuth test: log in once, save the tokens, print the next 5 calendar events.
 
Needs client_secret.json (OAuth client of type "Desktop app", downloaded from Google Cloud).
Creates token.json (access + refresh token). Never commit either file.
 
Install: pip install google-auth-oauthlib httpx
"""
import os, httpx, sqlite3
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow


try: 
    # Rights we ask for: see and edit events (this text is shown on Google's consent screen)
    SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
    TOKEN_FILE = "token.json"
    tz = ZoneInfo("Europe/Dublin")
    url = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
    db = sqlite3.connect("events.db")
    db.execute("""
            CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY,
            eventName TEXT NOT NULL UNIQUE,
            durationMin INTEGER NOT NULL,
            date TEXT NOT NULL
            )
            """
            )

    def login_in_browser():
        """Full OAuth flow: opens the browser, the user clicks Allow, we get the tokens."""
        flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
        # run_local_server starts a temporary server on localhost, which is our redirect_uri.
        # access_type=offline asks for a refresh token, prompt=consent forces the consent screen
        # (otherwise Google may not send the refresh token a second time).
        return flow.run_local_server(port=0, access_type="offline", prompt="consent")
    
    def overlaps(a_start, a_end, b_start, b_end):
        return a_start < b_end and b_start < a_end

    def free_slots(day_start, day_end, duration, busy):
        slots = []        
        start = day_start
        while start + duration <= day_end:
            end = start + duration
            is_free = True
            for busy_start, busy_end in busy:
                if overlaps(start, end, busy_start, busy_end) == True:
                    is_free = False
            if is_free:
                slots.append(start)
            start += timedelta(minutes=15)
        return slots
    
    def getToken():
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
        return creds

               
    
    def findEvents():
         # 4. First real API request: the token goes into the Authorization header         
        r = httpx.get(
            url,
            headers={"Authorization": f"Bearer {getToken().token}"},
            params={
                "timeMin": datetime.now(timezone.utc).isoformat(),  # only upcoming events
                "singleEvents": "true",
                "orderBy": "startTime",
            },
            timeout=10,
        )
        r.raise_for_status()        
        events = r.json().get("items", [])
        if not events:
            print("Login works, but there are no upcoming events. Create one in the calendar.")            
        busy = []
        for ev in events:
            if "dateTime" not in ev["start"]:
                continue
            daTis = datetime.fromisoformat(ev["start"].get("dateTime"))
            daTie = datetime.fromisoformat(ev["end"].get("dateTime"))
            print(f"Start at {daTis.astimezone(timezone.utc)}, end at {daTie.astimezone(timezone.utc)} {ev.get("summary")}")            
            busy.append((daTis, daTie))
        return busy

    def fillSlot(day_start, day_end, duration):
        busy = findEvents()    
        slots = free_slots(day_start, day_end, duration, busy)
        times = [s.strftime("%H:%M") for s in slots]
        print("Free slots are:")
        for i, s in enumerate(slots):
            print(i, s.strftime("%H:%M"))
        choice = int(input("Enter the number of the slot: "))
        summary = input("Name of the event you are adding: ")
        start = slots[choice]
        end = start + duration        
        body = {
            "summary": summary,
            "start": {"dateTime": start.astimezone(timezone.utc).isoformat()},
            "end": {"dateTime": end.astimezone(timezone.utc).isoformat()},
        }        
        r = httpx.post(url, headers={"Authorization": f"Bearer {getToken().token}"}, json=body, timeout=10)
        r.raise_for_status()
        print(f"Event on {start} was created")    
        with db:
            db.execute(
                    "INSERT OR IGNORE INTO history (eventName, durationMin, date) VALUES (?, ?, ?)", (summary, int(duration.total_seconds() // 60), start.isoformat())
            )
    fillSlot(datetime(2026, 12, 27, 9, 0, tzinfo=tz), datetime(2026, 12, 27, 18, 0, tzinfo=tz), timedelta(minutes=int(input("Enter the duration of the event in minutes: "))))

except KeyboardInterrupt:
    print("Script stopped Ctrl^C")
 
