import argparse
import logging
import signal
import sys
import threading
from pathlib import Path
lazy from types import FrameType

from icloud_mirror.backup import BackupError, back_up
from icloud_mirror.settings import Settings, SettingsError, load_settings

logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Copy a folder into iCloud Drive on a timer.")
    parser.add_argument(
        "--config",
        type=Path,
        help="config file, read from ./config.yml or $XDG_CONFIG_HOME/icloud-mirror/config.yml when there's one there",
    )
    parser.add_argument("--once", action="store_true", help="back up once and exit")
    parser.add_argument("--dry-run", action="store_true", help="list what a backup would change, change nothing, exit")
    return parser.parse_args()


def attempt(settings: Settings) -> str | None:
    """Back up once, returning why it failed, if it did."""
    try:
        back_up(settings)
    except BackupError as err:
        return str(err)
    return None


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    args = parse_args()
    try:
        settings = load_settings(args.config)
    except SettingsError as err:
        sys.exit(str(err))

    if args.once or args.dry_run:
        try:
            back_up(settings, dry_run=args.dry_run)
        except BackupError as err:
            sys.exit(str(err))
        return

    stopping = threading.Event()

    def stop(_signal: int, _frame: FrameType | None) -> None:
        stopping.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    logger.info("backing up %s to %s every %ds", settings.source, settings.destination, settings.interval)
    while not stopping.is_set():
        if failure := attempt(settings):
            logger.error("backup failed: %s", failure)
        stopping.wait(settings.interval)
