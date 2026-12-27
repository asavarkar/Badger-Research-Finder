"""Saves raw pages exactly as we downloaded them, plus a history of each page."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, TypeAdapter


class RawDocument(BaseModel):
    """One saved version of a page."""

    url: str
    fetched_at: datetime  # when we first saved this version
    last_checked_at: datetime  # when we last saw the page unchanged
    content_hash: str
    storage_key: str


# Turns a list of RawDocuments into JSON and back.
HISTORY = TypeAdapter(list[RawDocument])


class RawStore(Protocol):
    """What any storage must be able to do. Local folder now, S3 later."""

    def save(self, key: str, body: bytes) -> None: ...

    def load(self, key: str) -> bytes: ...


class LocalRawStore:
    """Keeps files in a folder on this computer."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def save(self, key: str, body: bytes) -> None:
        path = self.folder / key
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write a temporary file, then rename it. A crash halfway through
        # leaves the old file untouched instead of half-written.
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(body)
        temporary.replace(path)

    def load(self, key: str) -> bytes:
        """Raises FileNotFoundError if nothing was saved under this key."""
        return (self.folder / key).read_bytes()


def load_history(store: RawStore, folder: str) -> list[RawDocument]:
    """Every saved version of a page, oldest first."""
    try:
        return HISTORY.validate_json(store.load(f"{folder}/history.json"))
    except FileNotFoundError:
        return []


def save_page(
    store: RawStore,
    folder: str,
    url: str,
    body: bytes,
    extension: str,
    checked_at: datetime,
) -> bool:
    """Save the page if it changed. Returns True if a new version was saved."""
    history = load_history(store, folder)
    content_hash = hashlib.sha256(body).hexdigest()
    changed = not history or history[-1].content_hash != content_hash

    if changed:
        timestamp = checked_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
        key = f"{folder}/{timestamp}-{content_hash[:8]}.{extension}"
        # Save the page before the history, so the history never points to
        # a file that doesn't exist.
        store.save(key, body)
        history.append(
            RawDocument(
                url=url,
                fetched_at=checked_at,
                last_checked_at=checked_at,
                content_hash=content_hash,
                storage_key=key,
            )
        )
    else:
        history[-1].last_checked_at = checked_at

    store.save(f"{folder}/history.json", HISTORY.dump_json(history, indent=2))
    return changed
