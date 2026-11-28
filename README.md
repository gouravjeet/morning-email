# Morning Email Agent

Fetches unread Gmail inbox messages from the last 12 hours with the Gmail API,
then makes one Codex CLI model call to produce a one-paragraph summary. After
summarization, it sends the paragraph to the connected Gmail account using the
Gmail API. See [`projects/morning-email/README.md`](projects/morning-email/README.md)
for setup and usage.

## Local data

OAuth client credentials and tokens belong in `secrets/` and are excluded from
git. The Python virtual environment is excluded too. Never commit email content,
OAuth tokens, or client credential files.
