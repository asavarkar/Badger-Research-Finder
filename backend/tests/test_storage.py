from datetime import UTC, datetime
from pathlib import Path

import pytest

from brf.pipeline.storage import LocalRawStore, load_history, save_page

FOLDER = "faculty/aos"
URL = "https://example.com/faculty/"
MONDAY = datetime(2026, 12, 28, 15, 0, 0, tzinfo=UTC)
TUESDAY = datetime(2026, 12, 29, 15, 0, 0, tzinfo=UTC)
WEDNESDAY = datetime(2026, 12, 30, 15, 0, 0, tzinfo=UTC)


# tmp_path is a new empty folder that pytest makes for each test.
def saved_pages(tmp_path: Path) -> list[Path]:
    return sorted((tmp_path / FOLDER).glob("*.html"))


def test_first_save_keeps_the_exact_bytes(tmp_path: Path) -> None:
    store = LocalRawStore(tmp_path)
    body = "Ángel".encode()

    assert save_page(store, FOLDER, URL, body, "html", MONDAY) is True

    [document] = load_history(store, FOLDER)
    assert store.load(document.storage_key) == body
    assert document.storage_key.startswith("faculty/aos/20261228T150000Z-")
    assert document.url == URL


def test_unchanged_page_is_not_saved_again(tmp_path: Path) -> None:
    store = LocalRawStore(tmp_path)
    save_page(store, FOLDER, URL, b"same", "html", MONDAY)

    assert save_page(store, FOLDER, URL, b"same", "html", TUESDAY) is False

    [document] = load_history(store, FOLDER)
    assert document.fetched_at == MONDAY
    assert document.last_checked_at == TUESDAY
    assert len(saved_pages(tmp_path)) == 1


def test_changed_page_keeps_both_versions(tmp_path: Path) -> None:
    store = LocalRawStore(tmp_path)
    save_page(store, FOLDER, URL, b"old", "html", MONDAY)

    assert save_page(store, FOLDER, URL, b"new", "html", TUESDAY) is True

    old, new = load_history(store, FOLDER)
    assert store.load(old.storage_key) == b"old"
    assert store.load(new.storage_key) == b"new"
    assert old.last_checked_at == MONDAY


def test_page_that_changes_back_is_a_new_version(tmp_path: Path) -> None:
    store = LocalRawStore(tmp_path)
    save_page(store, FOLDER, URL, b"first", "html", MONDAY)
    save_page(store, FOLDER, URL, b"second", "html", TUESDAY)

    assert save_page(store, FOLDER, URL, b"first", "html", WEDNESDAY) is True

    assert len(load_history(store, FOLDER)) == 3


def test_crash_while_saving_keeps_the_old_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = LocalRawStore(tmp_path)
    store.save("page.html", b"good")

    def crash(self: Path, body: bytes) -> int:
        with self.open("wb") as file:
            file.write(body[:2])
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_bytes", crash)
    with pytest.raises(OSError, match="disk full"):
        store.save("page.html", b"replacement")

    assert store.load("page.html") == b"good"


def test_no_history_before_the_first_save(tmp_path: Path) -> None:
    assert load_history(LocalRawStore(tmp_path), FOLDER) == []
