# Known Limitations

- LinkedIn UI selectors can change without notice; failed targets are logged with screenshots when possible.
- Captcha, login checkpoints, unusual activity warnings, and account restrictions require manual action.
- Acceptance detection is heuristic. A visible `Message` button on a profile is treated as accepted.
- Withdrawal detection depends on LinkedIn showing `Pending` and `Withdraw` controls.
- The project uses browser automation only and does not call private or reverse-engineered LinkedIn APIs.
- `DRY_RUN=true` is intended for setup validation and does not verify the final LinkedIn click path.
