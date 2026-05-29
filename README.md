# AI-Powered LinkedIn Outreach Automation

Local Python automation for personalized LinkedIn connection requests with Google Sheets or CSV input, SQLite state tracking, two-pass LLM note generation, jitter, Playwright browser automation, screenshots on failure, and a 14-day follow-up job.

## What It Does

- Reads LinkedIn profile URLs and metadata from Google Sheets or `linkedin_targets_template.csv`.
- Opens each profile with Playwright and extracts visible context.
- Generates a personalized note, applies small human-style variations, then runs an LLM review pass.
- Sends a connection request with a note when `DRY_RUN=false`.
- Updates the sheet/CSV and local SQLite state with status, note, timestamps, and errors.
- Checks stale sent invitations after 14 days and marks accepted or withdraws pending requests when possible.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
python -m playwright install chromium
copy .env.example .env
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
python -m playwright install chromium
cp .env.example .env
```

Keep `DRY_RUN=true` for the first run. Set `LLM_API_KEY` before live LLM calls.

## Google Sheets Setup

1. Create a Google Cloud service account and enable Google Sheets API.
2. Download the service account JSON as `service-account.json`.
3. Share the Google Sheet with the service account email.
4. Add columns matching `linkedin_targets_template.csv`.
5. Set:

```env
DATA_SOURCE=google
GOOGLE_SHEET_ID=your_sheet_id
GOOGLE_WORKSHEET_NAME=Targets
GOOGLE_SERVICE_ACCOUNT_JSON=service-account.json
```

For local testing without Google, keep `DATA_SOURCE=csv`.

## LLM Configuration

Any OpenAI-compatible chat-completions API can be used, including OpenAI, OpenRouter, or NVIDIA-hosted endpoints:

```env
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=your_key
LLM_MODEL=gpt-4o-mini
```

The note pipeline is intentionally two-step:

1. Draft personalized note from profile context.
2. Review/rewrite note for relevance, tone, spamminess, and `NOTE_MAX_CHARS`.

## Run

Initialize state:

```bash
linkedin-outreach init-db
```

Run outreach:

```bash
linkedin-outreach outreach
```

Run follow-up once:

```bash
linkedin-outreach followup
```

Run follow-up as a blocking scheduler:

```bash
linkedin-outreach followup --schedule
```

Expected console output includes loaded target counts, dry-run send notices, sent statuses, retryable failures, and pause reasons.

## LinkedIn Login

The browser uses a persistent profile at `LINKEDIN_USER_DATA_DIR`. For live mode, start once with `DRY_RUN=false` and `HEADLESS=false`, sign in manually when the browser opens, then rerun. The session should persist locally.

## Safety Configuration

Defaults are conservative:

```env
MAX_REQUESTS_PER_RUN=25
MAX_DAILY_REQUESTS=25
MIN_DELAY_SECONDS=120
MAX_DELAY_SECONDS=300
PAUSE_ON_CAPTCHA=true
PAUSE_ON_LOGIN_REQUIRED=true
PAUSE_ON_LINKEDIN_WARNING=true
```

The tool pauses on login prompts, security checks, captcha text, unusual-activity warnings, or restriction text. It does not claim to be undetectable and does not use private LinkedIn APIs.

## Sheet Updates

The following fields are written back when available:

- `status`: `sent`, `paused`, `failed_retryable`, `accepted`, `withdrawn`, or `followup_failed`
- `final_note`
- `sent_timestamp`
- `accepted_timestamp`
- `withdrawn_timestamp`
- `error`

## Manual Intervention Points

- LinkedIn UI changes may require selector updates.
- Captcha, checkpoint, or account warnings require a human to resolve manually.
- Acceptance detection is heuristic: visible `Message` is treated as accepted.
- Pending withdrawal depends on LinkedIn exposing the expected pending/withdraw controls.
