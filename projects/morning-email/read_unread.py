#!/usr/bin/env python3
"""Read unread Gmail inbox messages received in the last 12 hours as JSON."""

import argparse
import base64
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]
HERE = Path(__file__).resolve().parent
SECRETS = HERE.parents[1] / "secrets"
CLIENT_FILE = SECRETS / "gmail-oauth-client.json"
TOKEN_FILE = SECRETS / "gmail-token.json"
MAX_MESSAGES = 200
MAX_BODY_CHARS = 12_000


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _decode_part(data):
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")


def _text_from_payload(payload):
    plain = []
    html = []

    def visit(part):
        mime = part.get("mimeType", "").lower()
        body = _decode_part(part.get("body", {}).get("data", ""))
        if mime == "text/plain" and body:
            plain.append(body)
        elif mime == "text/html" and body:
            html.append(body)
        for child in part.get("parts", []):
            visit(child)

    visit(payload)
    if plain:
        text = "\n".join(plain)
    elif html:
        parser = _HTMLText()
        parser.feed("\n".join(html))
        text = " ".join(parser.parts)
        text = re.sub(r"\s+", " ", text).strip()
    else:
        text = ""
    return text[:MAX_BODY_CHARS]


def _header_map(payload):
    return {
        item.get("name", "").lower(): item.get("value", "")
        for item in payload.get("headers", [])
    }


def _credentials():
    if not CLIENT_FILE.is_file():
        raise FileNotFoundError(
            "Missing Gmail OAuth client file: " + str(CLIENT_FILE) +
            "\nDownload a Desktop app OAuth JSON from Google Cloud and save it there."
        )

    creds = None
    if TOKEN_FILE.is_file():
        try:
            token_info = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
            granted_scopes = set(token_info.get("scopes", []))
            if set(SCOPES).issubset(granted_scopes):
                creds = Credentials.from_authorized_user_file(str(TOKEN_FILE))
        except (OSError, ValueError):
            creds = None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
        TOKEN_FILE.chmod(0o600)
    return creds


def _message_data(service, message_id, cutoff_ms):
    msg = service.users().messages().get(
        userId="me", id=message_id, format="full"
    ).execute()
    internal_ms = int(msg.get("internalDate", "0"))
    if internal_ms < cutoff_ms:
        return None

    payload = msg.get("payload", {})
    headers = _header_map(payload)
    body = _text_from_payload(payload)
    received = datetime.fromtimestamp(internal_ms / 1000, tz=timezone.utc)
    date_header = headers.get("date")
    if date_header:
        try:
            date_header = parsedate_to_datetime(date_header).isoformat()
        except (TypeError, ValueError, OverflowError):
            pass

    return {
        "id": msg.get("id"),
        "thread_id": msg.get("threadId"),
        "received_at": received.isoformat(),
        "from": headers.get("from", ""),
        "to": headers.get("to", ""),
        "subject": headers.get("subject", "(no subject)"),
        "date_header": date_header or "",
        "body": body,
        "truncated": len(body) >= MAX_BODY_CHARS,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=float, default=12)
    args = parser.parse_args()
    if args.hours <= 0:
        parser.error("--hours must be greater than zero")

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=args.hours)
    cutoff_ms = int(cutoff.timestamp() * 1000)
    query = "in:inbox is:unread after:{}".format(int(cutoff.timestamp()))

    service = build("gmail", "v1", credentials=_credentials(), cache_discovery=False)
    messages = []
    page_token = None
    while len(messages) < MAX_MESSAGES:
        response = service.users().messages().list(
            userId="me",
            q=query,
            maxResults=min(100, MAX_MESSAGES - len(messages)),
            pageToken=page_token,
        ).execute()
        for item in response.get("messages", []):
            data = _message_data(service, item["id"], cutoff_ms)
            if data is not None:
                messages.append(data)
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    json.dump(
        {
            "window_start": cutoff.isoformat(),
            "window_end": now.isoformat(),
            "count": len(messages),
            "messages": messages,
        },
        sys.stdout,
        ensure_ascii=False,
        indent=2,
    )
    sys.stdout.write("\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Email fetch failed: {}".format(exc), file=sys.stderr)
        sys.exit(1)
