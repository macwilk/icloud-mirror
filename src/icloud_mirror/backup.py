import logging
import shutil
import subprocess
import sys
import time
lazy from pathlib import Path

lazy from icloud_mirror.settings import Settings

logger = logging.getLogger(__name__)

# rsync's codes for files that changed or vanished mid-copy (24) and for reaching --max-delete (25). The copy itself
# went through in both, and the next run picks up what's left.
VANISHED = 24
MAX_DELETE_REACHED = 25
MAX_DELETE_MESSAGE = "Deletions stopped due to --max-delete limit"
# The file that marks the folder to back up. A source without it is never copied.
MARKER = ".icloud-mirror-source"
STATS = (
    "Number of regular files transferred",
    "Number of files transferred",
    "Number of deleted files",
    "Total file size",
)


class BackupError(Exception):
    pass


def rsync_command(settings: Settings, *, dry_run: bool = False) -> list[str]:
    rsync = shutil.which("rsync")
    if rsync is None:
        msg = "rsync isn't installed"
        raise BackupError(msg)
    command = [
        rsync,
        "-rlptW",
        "--delete",
        "--delete-excluded",
        f"--max-delete={settings.max_delete}",
        *(f"--exclude={pattern}" for pattern in settings.exclude),
    ]
    command += ["--dry-run", "--itemize-changes"] if dry_run else ["--stats"]
    # The trailing slash copies what's in the source rather than the source folder itself.
    return [*command, f"{settings.source}/", f"{settings.destination}/"]


def check_source(source: Path) -> None:
    """Refuse a source that isn't the marked folder, since copying another one with --delete would empty the backup.

    An empty check isn't enough: when iCloud restores a folder under the same name, the one at the path has a few
    stray files in it and the real one has been renamed.
    """
    try:
        names = {path.name for path in source.iterdir()}
    except OSError as err:
        msg = f"can't read {source}: {err.strerror}"
        raise BackupError(msg) from err
    if MARKER not in names:
        msg = f"{source} has no {MARKER} file, so the backup was left alone. Create it in the folder to back up."
        raise BackupError(msg)


def back_up(settings: Settings, *, dry_run: bool = False) -> None:
    check_source(settings.source)
    if not settings.destination.is_dir():
        msg = f"{settings.destination} isn't a folder"
        raise BackupError(msg)
    started = time.monotonic()
    result = subprocess.run(rsync_command(settings, dry_run=dry_run), capture_output=True, text=True, check=False)
    output = result.stdout + result.stderr
    if result.returncode not in {0, VANISHED, MAX_DELETE_REACHED}:
        msg = f"rsync exited with {result.returncode}: {result.stderr.strip()[-2000:]}"
        raise BackupError(msg)
    if dry_run:
        sys.stdout.write(result.stdout)
        return
    summary = "; ".join(line.strip() for line in result.stdout.splitlines() if line.strip().startswith(STATS))
    logger.info(
        "copied %s to %s in %.0fs: %s", settings.source, settings.destination, time.monotonic() - started, summary
    )
    if result.returncode == VANISHED:
        logger.warning("some files changed or vanished while copying, the next run picks them up")
    if MAX_DELETE_MESSAGE in output:
        logger.warning("stopped after deleting %d files, the rest go on later runs", settings.max_delete)
