import shutil
lazy from pathlib import Path

import pytest

from icloud_mirror.backup import BackupError, back_up
from icloud_mirror.settings import Settings

MARKER = ".icloud-mirror-source"
KEPT = {MARKER, "repo/app.py", "repo/notes 2.txt", "repo/.git/HEAD", "repo/.git/refs/heads/main"}


@pytest.fixture
def source(tmp_path: Path) -> Path:
    root = tmp_path / "source"
    for name, text in [
        (MARKER, ""),
        ("repo/app.py", "print('hi')\n"),
        ("repo/notes 2.txt", "named like a conflict copy, but it's real\n"),
        ("repo/.git/HEAD", "ref: refs/heads/main\n"),
        ("repo/.git/refs/heads/main", "1111111111111111111111111111111111111111\n"),
        ("repo/node_modules/pkg/index.js", "module.exports = 1\n"),
        ("repo/lib/__pycache__/app.cpython-315.pyc", "cache\n"),
    ]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


@pytest.fixture
def settings(source: Path, tmp_path: Path) -> Settings:
    destination = tmp_path / "backup"
    destination.mkdir()
    return Settings(source=source, destination=destination)


def files(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


def test_copies_everything_but_the_excluded_folders(settings: Settings) -> None:
    back_up(settings)
    assert files(settings.destination) == KEPT
    assert (settings.destination / "repo/app.py").read_text() == "print('hi')\n"


def test_removes_conflict_copies_icloud_adds_to_the_backup(settings: Settings) -> None:
    back_up(settings)
    for name in ["repo/app 2.py", "repo/.git/refs/heads/main 2", "repo/.git/index 2", "repo 2/app.py"]:
        path = settings.destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("conflict copy\n")
    back_up(settings)
    assert files(settings.destination) == KEPT, "the copies go, and the real file named like one stays"


def test_removes_excluded_folders_from_the_backup(settings: Settings) -> None:
    stale = settings.destination / "repo/node_modules/old/index.js"
    stale.parent.mkdir(parents=True)
    stale.write_text("old\n")
    back_up(settings)
    assert files(settings.destination) == KEPT


def test_copies_changes_and_deletions(settings: Settings) -> None:
    back_up(settings)
    (settings.source / "repo/app.py").write_text("print('changed')\n")
    (settings.source / "repo/notes 2.txt").unlink()
    back_up(settings)
    assert files(settings.destination) == KEPT - {"repo/notes 2.txt"}
    assert (settings.destination / "repo/app.py").read_text() == "print('changed')\n"


def test_leaves_the_backup_alone_when_the_source_is_empty(settings: Settings) -> None:
    back_up(settings)
    shutil.rmtree(settings.source)
    settings.source.mkdir()
    with pytest.raises(BackupError, match=f"has no {MARKER}"):
        back_up(settings)
    assert files(settings.destination) == KEPT


def test_leaves_the_backup_alone_when_another_folder_takes_the_sources_place(settings: Settings) -> None:
    back_up(settings)
    # Like the folder iCloud restores under the same name: not empty, but not the one being backed up.
    shutil.rmtree(settings.source)
    leftover = settings.source / "old_repos/repo/node_modules/pkg"
    leftover.mkdir(parents=True)
    (settings.source / ".DS_Store").write_text("finder\n")
    with pytest.raises(BackupError, match=f"has no {MARKER}"):
        back_up(settings)
    assert files(settings.destination) == KEPT


def test_leaves_the_backup_alone_when_the_source_is_missing(settings: Settings) -> None:
    back_up(settings)
    shutil.rmtree(settings.source)
    with pytest.raises(BackupError, match="can't read"):
        back_up(settings)
    assert files(settings.destination) == KEPT


def test_deletes_at_most_max_delete_files_a_run(settings: Settings) -> None:
    back_up(settings)
    for name in ["repo/app.py", "repo/notes 2.txt", "repo/.git/HEAD"]:
        (settings.source / name).unlink()
    back_up(settings.model_copy(update={"max_delete": 1}))
    assert len(files(settings.destination)) == len(KEPT) - 1
    back_up(settings)
    assert files(settings.destination) == {MARKER, "repo/.git/refs/heads/main"}


def test_a_dry_run_changes_nothing(settings: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    back_up(settings, dry_run=True)
    assert files(settings.destination) == set()
    assert "app.py" in capsys.readouterr().out


def test_needs_the_destination_folder(settings: Settings) -> None:
    settings.destination.rmdir()
    with pytest.raises(BackupError, match="isn't a folder"):
        back_up(settings)
