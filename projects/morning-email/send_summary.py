#!/usr/bin/env python3
"""Send a completed morning summary to the connected Gmail account."""

import base64
from datetime import datetime
from email.message import EmailMessage
import os
from pathlib import Path
import sys

from googleapiclient.discovery import build

from read_unread import _credentials


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: send_summary.py SUMMARY_FILE")

    summary = Path(sys.argv[1]).read_text(encoding="utf-8").strip()
    if not summary:
        raise SystemExit("Summary is empty; not sending an email.")

    service = build("gmail", "v1", credentials=_credentials(), cache_discovery=False)
    sender = service.users().getProfile(userId="me").execute()["emailAddress"]
    recipient = os.environ.get("MORNING_EMAIL_RECIPIENT", sender).strip()
    if not recipient:
        raise SystemExit("MORNING_EMAIL_RECIPIENT is empty; not sending an email.")

    subject_date = datetime.now().astimezone().strftime("%Y-%m-%d")
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = "Morning email summary — {}".format(subject_date)
    message.set_content(summary)

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    service.users().messages().send(
        userId="me", body={"raw": raw}
    ).execute()
    print("Summary email sent.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Email delivery failed: {}".format(exc), file=sys.stderr)
        sys.exit(1)
