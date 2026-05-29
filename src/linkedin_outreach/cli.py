from __future__ import annotations

import argparse
from .config import Settings
from .logging import logger
from .state import StateStore


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LinkedIn outreach automation")
    parser.add_argument("--env-file", default=None, help="Path to .env file")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("init-db", help="Create or update local SQLite schema")
    subparsers.add_parser("outreach", help="Run connection request pipeline")
    followup = subparsers.add_parser("followup", help="Check/withdraw stale invitations")
    followup.add_argument("--schedule", action="store_true", help="Run every 14 days until stopped")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings.load(args.env_file)
    if args.command == "init-db":
        settings.ensure_directories()
        StateStore(settings.state_db_path).initialize()
        logger.info("Initialized {}", settings.state_db_path)
        return
    if args.command == "outreach":
        from .runner import OutreachRunner

        OutreachRunner(settings).run()
        return
    if args.command == "followup" and args.schedule:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from .followup import FollowUpRunner

        scheduler = BlockingScheduler()
        scheduler.add_job(lambda: FollowUpRunner(settings).run(), "interval", days=14, next_run_time=None)
        logger.info("Scheduled follow-up job every 14 days")
        scheduler.start()
        return
    if args.command == "followup":
        from .followup import FollowUpRunner

        FollowUpRunner(settings).run()


if __name__ == "__main__":
    main()
