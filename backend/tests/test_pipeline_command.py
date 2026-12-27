"""Runs the whole command against a fake website."""

from pathlib import Path

import httpx2
import pytest

from brf.pipeline import __main__ as command
from brf.pipeline.fetch import make_client
from brf.pipeline.sources import Source
from brf.pipeline.storage import LocalRawStore, load_history

AOS = Source("aos", "AOS", "aos_html", "https://aos.example.edu/faculty/", 3)
AOS_PAGE = (Path(__file__).parent / "fixtures" / "aos_faculty.html").read_bytes()


@pytest.fixture
def replies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[httpx2.Response]:
    """The fake website gives these replies in order, one for each run."""
    waiting: list[httpx2.Response] = []

    def website(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/robots.txt":
            return httpx2.Response(404)
        return waiting.pop(0)

    monkeypatch.setattr(command, "SOURCES", [AOS])
    monkeypatch.setattr(command, "DATA_FOLDER", tmp_path)
    monkeypatch.setattr(
        command, "make_client", lambda: make_client(httpx2.MockTransport(website))
    )
    return waiting


def test_prints_and_saves_the_people(
    replies: list[httpx2.Response], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    replies += [httpx2.Response(200, content=AOS_PAGE) for _ in range(2)]

    assert command.main(["aos"]) == 0
    first = capsys.readouterr().out
    assert command.main(["aos"]) == 0
    second = capsys.readouterr().out

    assert "AOS: 3 people (saved a new version)" in first
    assert "Ángela F. Pérez Soto | Associate Professor" in first
    assert "Sam O'Brien | (no title) | (no website)" in first
    assert "AOS: 3 people (no change)" in second
    assert len(load_history(LocalRawStore(tmp_path), "faculty/aos")) == 1


def test_changed_layout_fails_and_keeps_both_pages(
    replies: list[httpx2.Response], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    changed = AOS_PAGE.replace(b">Faculty</h1>", b">Our Faculty</h1>")
    replies += [httpx2.Response(200, content=body) for body in (AOS_PAGE, changed)]

    command.main(["aos"])

    assert command.main(["aos"]) == 1
    assert "FAILED, found 0 people, expected at least 3" in capsys.readouterr().out
    store = LocalRawStore(tmp_path)
    good, bad = load_history(store, "faculty/aos")
    assert store.load(good.storage_key) == AOS_PAGE
    assert store.load(bad.storage_key) == changed  # kept so we can look at it


def test_failed_download_fails_the_command(
    replies: list[httpx2.Response], capsys: pytest.CaptureFixture[str]
) -> None:
    replies.append(httpx2.Response(202))

    assert command.main(["aos"]) == 1
    assert "AOS: FAILED, expected status 200, got 202" in capsys.readouterr().out


def test_unknown_department_is_refused(replies: list[httpx2.Response]) -> None:
    with pytest.raises(SystemExit):
        command.main(["astrology"])
