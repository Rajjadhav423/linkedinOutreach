# Architecture

## Modules

- `config.py`: Loads `.env`, validates limits, and creates local directories.
- `sheets.py`: Provides CSV and Google Sheets repositories behind the same interface.
- `state.py`: Stores durable local state in SQLite using `schema.sql`.
- `browser.py`: Owns Playwright profile navigation, context extraction, sending, screenshots, and pause conditions.
- `llm.py`: Performs draft generation and second-pass review with an OpenAI-compatible API.
- `jitter.py`: Applies small wording and punctuation variations while respecting the character limit.
- `runner.py`: Coordinates read, state sync, browser automation, LLM notes, sheet updates, delays, and errors.
- `followup.py`: Checks stale sent invitations and marks accepted or withdrawn.
- `cli.py`: Exposes `init-db`, `outreach`, and `followup` commands.

## Design Choices

The pipeline keeps Google Sheets as the examiner-visible source of truth and SQLite as the local durable execution log. This prevents duplicate sends if the process crashes mid-run and gives a local audit trail even when sheet updates fail.

The browser uses Playwright with a persistent Chromium user-data directory so the examiner can sign in manually and reuse that session. The code avoids private LinkedIn APIs and pauses on checkpoint-like pages instead of trying to bypass them.

The note flow uses two LLM calls in live mode. The first creates a draft from visible profile context and target metadata. The second acts as a stricter reviewer that can reject or rewrite the note. Jitter happens around this flow and is clipped to the configured `NOTE_MAX_CHARS`.

CSV mode exists so the project can be executed locally without Google credentials. `DRY_RUN=true` also avoids browser sends and uses a deterministic fallback note when no LLM key is configured.

## Failure Handling

Each target is isolated. A normal target failure is marked `failed_retryable`, logged, screenshotted when a browser exists, and the run continues. Pause conditions such as captcha, login, or restriction warnings mark the target `paused` and stop the run to avoid unsafe repeated actions.

## State Lifecycle

1. Read targets from sheet/CSV.
2. Upsert targets into SQLite.
3. Select rows in `new`, `queued`, or `failed_retryable`.
4. Extract context and save it.
5. Generate/review note.
6. Send or simulate request.
7. Mark `sent` and sync back to sheet/CSV.
8. Follow-up job checks old `sent` rows and updates final status.

## Limitations

LinkedIn intentionally changes UI and restricts automation patterns. Selectors may need maintenance, and the tool should be operated with conservative limits. Acceptance and withdrawal are necessarily heuristic because LinkedIn does not provide a public API for this workflow.
