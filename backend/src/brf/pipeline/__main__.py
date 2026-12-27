"""The command that downloads faculty lists. From backend/, run:

uv run python -m brf.pipeline aos
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from brf.pipeline.fetch import FetchResult, fetch_sources, make_client
from brf.pipeline.parse_faculty import PARSERS, TooFewPeopleError, parse_faculty
from brf.pipeline.sources import SOURCES, Source
from brf.pipeline.storage import LocalRawStore, RawStore, load_history

# backend/data/raw, no matter which folder the command is run from
DATA_FOLDER = Path(__file__).parents[3] / "data" / "raw"


async def download(sources: list[Source], store: RawStore) -> list[FetchResult]:
    async with make_client() as client:
        return await fetch_sources(client, sources, store)


def show_people(result: FetchResult, store: RawStore) -> bool:
    """Print one department's people. Returns False if anything went wrong."""
    source = result.source
    if result.problem:
        print(f"{source.name}: FAILED, {result.problem}")
        return False

    newest = load_history(store, f"faculty/{source.department}")[-1]
    try:
        people = parse_faculty(store.load(newest.storage_key), source)
    except TooFewPeopleError as error:
        print(f"{source.name}: FAILED, {error}. See {newest.storage_key}")
        return False

    status = "saved a new version" if result.changed else "no change"
    print(f"{source.name}: {len(people)} people ({status})")
    for person in people:
        title = person.title or "(no title)"
        website = person.website or "(no website)"
        print(f"  {person.full_name} | {title} | {website}")
    return True


def main(arguments: list[str]) -> int:
    """Returns 0 if every department worked, otherwise 1."""
    ready = {s.department: s for s in SOURCES if s.kind in PARSERS}
    parser = argparse.ArgumentParser(prog="python -m brf.pipeline")
    parser.add_argument("departments", nargs="+", choices=ready)
    departments = parser.parse_args(arguments).departments

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    store = LocalRawStore(DATA_FOLDER)
    results = asyncio.run(download([ready[name] for name in departments], store))
    worked = [show_people(result, store) for result in results]
    return 0 if all(worked) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
