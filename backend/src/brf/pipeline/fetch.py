"""Downloads faculty pages politely and saves only the good ones."""

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx2

from brf.pipeline.sources import Source
from brf.pipeline.storage import RawStore, save_page

logger = logging.getLogger(__name__)

# Tells website owners who we are.
USER_AGENT = (
    "BadgerResearchFinder/0.1 (+https://github.com/asavarkar/badger-research-finder)"
)

# Seconds to wait before each try: three tries, waiting longer each time.
RETRY_WAITS = (0, 1, 3)


class BadPageError(Exception):
    """The website didn't give us a page we can trust."""


@dataclass(frozen=True)
class FetchedPage:
    status: int
    content_type: str
    body: bytes
    expected_people: str | None  # the site's own count, if it sends one
    redirected_to: str | None


@dataclass(frozen=True)
class FetchResult:
    source: Source
    changed: bool = False
    problem: str | None = None


def make_client(
    transport: httpx2.AsyncBaseTransport | None = None,
) -> httpx2.AsyncClient:
    """Tests pass a fake transport, so they never touch the internet."""
    return httpx2.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        timeout=30,
        follow_redirects=True,
        transport=transport,
    )


async def fetch_page(client: httpx2.AsyncClient, url: str) -> FetchedPage:
    """Download one page. Tries again only if the site is busy or unreachable."""
    problem = ""
    for wait in RETRY_WAITS:
        await asyncio.sleep(wait)
        try:
            response = await client.get(url)
        except httpx2.RequestError as error:  # timeout, no connection, ...
            problem = type(error).__name__
            continue
        if response.status_code == 429 or response.status_code >= 500:
            problem = f"status {response.status_code}"
            continue
        return FetchedPage(
            status=response.status_code,
            content_type=response.headers.get("Content-Type", ""),
            body=response.content,
            expected_people=response.headers.get("X-WP-Total"),
            redirected_to=str(response.url) if response.history else None,
        )
    raise BadPageError(f"gave up on {url} after {len(RETRY_WAITS)} tries: {problem}")


async def check_robots(client: httpx2.AsyncClient, url: str) -> None:
    """Stop if the site's robots.txt asks programs not to download this page."""
    robots = await fetch_page(client, urljoin(url, "/robots.txt"))
    if robots.status == 404:
        return  # no robots.txt means no rules
    if robots.status != 200:
        raise BadPageError(f"couldn't read robots.txt: status {robots.status}")
    rules = RobotFileParser()
    rules.parse(robots.body.decode("utf-8", errors="replace").splitlines())
    if not rules.can_fetch(USER_AGENT, url):
        raise BadPageError("robots.txt doesn't allow this page")


def check_page(source: Source, page: FetchedPage) -> None:
    """Raise BadPageError unless this looks like the real faculty list."""
    if page.status != 200:
        raise BadPageError(f"expected status 200, got {page.status}")

    if source.kind == "aos_html":
        if b"Professor" not in page.body:
            raise BadPageError("no professors on the page")
        return

    if not page.content_type.startswith("application/json"):
        raise BadPageError(f"expected JSON, got {page.content_type or 'nothing'}")
    try:
        people = json.loads(page.body)
    except ValueError:
        raise BadPageError("the JSON is broken") from None
    if not isinstance(people, list) or not people:
        raise BadPageError("the list of people is empty")
    if str(len(people)) != page.expected_people:
        raise BadPageError(
            f"got {len(people)} people, but the site counts {page.expected_people}"
        )


async def fetch_source(
    client: httpx2.AsyncClient, source: Source, store: RawStore
) -> FetchResult:
    """Download, check and save one department. Bad pages are never saved."""
    try:
        await check_robots(client, source.url)
        page = await fetch_page(client, source.url)
        check_page(source, page)
    except BadPageError as error:
        logger.error("%s (%s): %s", source.department, source.url, error)
        return FetchResult(source, problem=str(error))

    if page.redirected_to:
        logger.warning(
            "%s moved to %s, update sources.py", source.url, page.redirected_to
        )
    changed = save_page(
        store,
        folder=f"faculty/{source.department}",
        url=source.url,
        body=page.body,
        extension="html" if source.kind == "aos_html" else "json",
        checked_at=datetime.now(UTC),
    )
    return FetchResult(source, changed=changed)


async def fetch_sources(
    client: httpx2.AsyncClient,
    sources: list[Source],
    store: RawStore,
    max_at_once: int = 4,
) -> list[FetchResult]:
    """Download several departments. One failing doesn't stop the others."""
    passes = asyncio.Semaphore(max_at_once)

    async def fetch_with_pass(source: Source) -> FetchResult:
        async with passes:  # waits here if all the passes are taken
            return await fetch_source(client, source, store)

    return await asyncio.gather(*(fetch_with_pass(source) for source in sources))
