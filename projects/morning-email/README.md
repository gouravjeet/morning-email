# Morning Email

This first workflow uses the Gmail API directly for fetching, then makes one
Codex model call for the complete batch. The fetch step is ordinary Python/API
work and does not call a model. It reads unread messages in the inbox from the
last 12 hours, gathers their text, and writes JSON to stdout. The runner pipes
that JSON to one `codex exec` call to produce one paragraph.

The fetcher uses Gmail's `gmail.readonly` scope and does not mark messages read
or change labels. After one batch summarization call, a separate ordinary Gmail
API request emails the paragraph to the connected account. This adds the
`gmail.send` scope. The recipient defaults to the connected account; set
`MORNING_EMAIL_RECIPIENT` to override it. Email bodies are sent together to the
model configured for the Codex CLI. The OAuth client and token stay in
`my-agent/secrets/`, which is git-ignored.

## Set it up

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project, enable the [Gmail API](https://console.cloud.google.com/marketplace/product/google/gmail.googleapis.com),
   configure the OAuth consent screen, and create an OAuth client of type
   **Desktop app**. Download its JSON file.
2. Save the downloaded file as
   `my-agent/secrets/gmail-oauth-client.json`. Do not commit it.
   Restrict its local permissions with `chmod 600 ../../secrets/gmail-oauth-client.json`.
3. From this folder, create a virtual environment and install the dependencies:

   ```sh
   cd my-agent/projects/morning-email
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

4. Fetch a batch and inspect the JSON without summarizing it:

   ```sh
   .venv/bin/python read_unread.py
   ```

   The first run opens Google's consent page. Sign into the account whose
   inbox you want to read and grant read-only access plus permission to send
   the summary email. The token is saved
   locally in `my-agent/secrets/gmail-token.json` for later runs. Google recommends
   the installed desktop OAuth flow for local apps; see [OAuth for desktop apps](https://developers.google.com/identity/protocols/oauth2/native-app).
5. Run the complete one-call workflow:

   ```sh
   ./run_morning_email.sh
   ```

   This uses the Codex CLI already present on this Mac, makes one model call,
   emails the result to your Gmail account, and prints the paragraph in the
   terminal. To send elsewhere, set `MORNING_EMAIL_RECIPIENT` before running.

## What the fetcher selects

It asks Gmail for messages matching `in:inbox is:unread` newer than the exact
12-hour cutoff, then verifies each result against Gmail's internal received
timestamp. It processes at most 200 messages in a run and caps each extracted
body at 12,000 characters. Attachments are skipped. The JSON is streamed to the
model rather than written to a file.

## Google setup notes

Google currently classifies `gmail.readonly` as a restricted scope ([scope list](https://developers.google.com/workspace/gmail/api/auth/scopes)). For a
personal, local tool, configure the OAuth consent screen for testing and add
the account being connected as a test user if Google asks. Google may show an
unverified-app warning during local development. Organization-managed Google
accounts may require administrator approval.

### Authorization status

The OAuth flow has succeeded with read-only access. Because sending was added
later, the next run must approve the additional `gmail.send` permission in
Google's consent page before any email is sent. If access is denied while the
consent screen is in testing mode, add the account under **Google Auth platform
→ Audience → Test users**.
