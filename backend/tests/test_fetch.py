"""Tests for the downloader. Fake websites answer, so nothing uses the internet."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import httpx2
import pytest

from brf.pipeline import fetch
from brf.pipeline.fetch import FetchResult, fetch_sources, make_client
from brf.pipeline.sources import Source
from brf.pipeline.storage import LocalRawStore, load_history

AOS = Source("aos", "AOS", "aos_html", "https://aos.example.edu/faculty/", 1)
CS = Source("cs", "CS", "uw_staff", "https://cs.example.edu/staff?per_page=100", 1)

GOOD_HTML = httpx2.Response(200, html="<td>Ada Lovelace, Professor</td>")
GOOD_JSON = httpx2.Response(200, json=[{"id": 1}], headers={"X-WP-Total": "1"})

FakeWebsite = Callable[[httpx2.Request], httpx2.Response]


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep three tries, but don't really wait between them."""
    monkeypatch.setattr(fetch, "RETRY_WAITS", (0, 0, 0))


def run(website: FakeWebsite, sources: list[Source], folder: Path) -> list[FetchResult]:
    async def main() -> list[FetchResult]:
        async with make_client(httpx2.MockTransport(website)) as client:
            return await fetch_sources(client, sources, LocalRawStore(folder))

    return asyncio.run(main())


def always(reply: httpx2.Response) -> FakeWebsite:
    """A website with no robots.txt that gives the same reply to everything else."""

    def website(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/robots.txt":
            return httpx2.Response(404)
        return httpx2.Response(
            reply.status_code, headers=reply.headers, content=reply.content
        )

    return website


def test_good_pages_are_saved(tmp_path: Path) -> None:
    [aos] = run(always(GOOD_HTML), [AOS], tmp_path)
    [cs] = run(always(GOOD_JSON), [CS], tmp_path)

    assert (aos.changed, aos.problem) == (True, None)
    assert (cs.changed, cs.problem) == (True, None)
    store = LocalRawStore(tmp_path)
    [saved] = load_history(store, "faculty/aos")
    assert store.load(saved.storage_key) == GOOD_HTML.content


def test_same_page_twice_saves_nothing_new(tmp_path: Path) -> None:
    run(always(GOOD_HTML), [AOS], tmp_path)
    [second] = run(always(GOOD_HTML), [AOS], tmp_path)

    assert (second.changed, second.problem) == (False, None)
    assert len(load_history(LocalRawStore(tmp_path), "faculty/aos")) == 1


@pytest.mark.parametrize(
    ("source", "good", "bad", "problem"),
    [
        (AOS, GOOD_HTML, httpx2.Response(202), "expected status 200, got 202"),
        (AOS, GOOD_HTML, httpx2.Response(404), "expected status 200, got 404"),
        (AOS, GOOD_HTML, httpx2.Response(200, html="Loading…"), "no professors"),
        (CS, GOOD_JSON, httpx2.Response(200, html="Loading…"), "expected JSON"),
        (CS, GOOD_JSON, httpx2.Response(200, json=[]), "empty"),
        (
            CS,
            GOOD_JSON,
            httpx2.Response(200, json=[{"id": 1}], headers={"X-WP-Total": "140"}),
            "got 1 people, but the site counts 140",
        ),
        (
            CS,
            GOOD_JSON,
            httpx2.Response(
                200, content=b"[{", headers={"Content-Type": "application/json"}
            ),
            "broken",
        ),
    ],
)
def test_bad_page_is_reported_and_old_data_stays(
    source: Source,
    good: httpx2.Response,
    bad: httpx2.Response,
    problem: str,
    tmp_path: Path,
) -> None:
    run(always(good), [source], tmp_path)
    [result] = run(always(bad), [source], tmp_path)

    assert result.problem is not None and problem in result.problem
    store = LocalRawStore(tmp_path)
    [saved] = load_history(store, f"faculty/{source.department}")
    assert store.load(saved.storage_key) == good.content


@pytest.mark.parametrize(
    ("replies", "tries", "works"),
    [
        ([503, 429, 200], 3, True),
        ([503, 503, 503], 3, False),
        ([404], 1, False),  # trying again won't bring a missing page back
    ],
)
def test_tries_again_only_when_the_site_is_busy(
    replies: list[int], tries: int, works: bool, tmp_path: Path
) -> None:
    seen: list[int] = []

    def website(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/robots.txt":
            return httpx2.Response(404)
        seen.append(replies[len(seen)])
        return httpx2.Response(seen[-1], html="Professor")

    [result] = run(website, [AOS], tmp_path)

    assert len(seen) == tries
    assert (result.problem is None) is works


def test_a_site_that_never_answers_is_reported(tmp_path: Path) -> None:
    def website(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("too slow", request=request)

    [result] = run(website, [AOS], tmp_path)

    assert result.problem is not None and "ReadTimeout" in result.problem


@pytest.mark.parametrize(
    "robots",
    [
        httpx2.Response(200, text="User-agent: *\nDisallow: /faculty/"),
        httpx2.Response(403),  # we can't read the rules, so we don't guess
    ],
)
def test_page_is_never_requested_without_permission(
    robots: httpx2.Response, tmp_path: Path
) -> None:
    requested: list[str] = []

    def website(request: httpx2.Request) -> httpx2.Response:
        requested.append(request.url.path)
        return robots

    [result] = run(website, [AOS], tmp_path)

    assert requested == ["/robots.txt"]
    assert result.problem is not None and "robots.txt" in result.problem


def test_one_failure_does_not_stop_the_others(tmp_path: Path) -> None:
    def website(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "cs.example.edu":
            return httpx2.Response(500)
        return always(GOOD_HTML)(request)

    cs, aos = run(website, [CS, AOS], tmp_path)

    assert cs.problem is not None
    assert aos.changed is True


def test_moved_page_is_saved_with_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def website(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/faculty/":
            return httpx2.Response(301, headers={"Location": "/people/"})
        return always(GOOD_HTML)(request)

    [result] = run(website, [AOS], tmp_path)

    assert result.changed is True
    assert "moved to https://aos.example.edu/people/" in caplog.text


def test_websites_can_see_who_we_are(tmp_path: Path) -> None:
    names: list[str] = []

    def website(request: httpx2.Request) -> httpx2.Response:
        names.append(request.headers["User-Agent"])
        return always(GOOD_HTML)(request)

    run(website, [AOS], tmp_path)

    assert len(names) == 2  # robots.txt, then the page
    assert all(name.startswith("BadgerResearchFinder/") for name in names)


def test_never_more_than_four_downloads_at_once(tmp_path: Path) -> None:
    active = 0
    most = 0

    async def website(request: httpx2.Request) -> httpx2.Response:
        nonlocal active, most
        active += 1
        most = max(most, active)
        await asyncio.sleep(0.01)  # stay busy long enough for downloads to overlap
        active -= 1
        return always(GOOD_HTML)(request)

    async def main() -> list[FetchResult]:
        sources = [
            Source(f"d{n}", "", "aos_html", f"https://d{n}.example.edu/", 1)
            for n in range(12)
        ]
        async with make_client(httpx2.MockTransport(website)) as client:
            return await fetch_sources(client, sources, LocalRawStore(tmp_path))

    results = asyncio.run(main())

    assert most == 4
    assert [result.source.department for result in results] == [
        f"d{n}" for n in range(12)
    ]
