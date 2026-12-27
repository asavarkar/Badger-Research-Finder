from dataclasses import replace
from pathlib import Path

import pytest

from brf.pipeline.parse_faculty import (
    FacultyRecord,
    TooFewPeopleError,
    parse_aos,
    parse_faculty,
)
from brf.pipeline.sources import Source

AOS = Source("aos", "AOS", "aos_html", "https://aos.example.edu/faculty/", 1)
AOS_PAGE = (Path(__file__).parent / "fixtures" / "aos_faculty.html").read_bytes()


def test_aos_reads_every_field() -> None:
    angela = parse_aos(AOS_PAGE, AOS)[0]

    assert angela == FacultyRecord(
        department="aos",
        full_name="Ángela F. Pérez Soto",
        first_name=None,  # this page doesn't split names, and we don't guess
        last_name=None,
        title="Associate Professor",
        email="angela@example.edu",
        website="https://angela.example.com/",
        source_url="https://aos.example.edu/faculty/",
    )


def test_aos_leaves_out_emeritus_and_affiliates() -> None:
    names = [person.full_name for person in parse_aos(AOS_PAGE, AOS)]

    assert names == ["Ángela F. Pérez Soto", 'Grace "Bee" Lin', "Sam O'Brien"]


def test_aos_missing_details_are_blank_not_guessed() -> None:
    _, grace, sam = parse_aos(AOS_PAGE, AOS)

    assert grace.email == "grace@example.edu"
    assert grace.website is None
    # Sam has no title, so the next line is his degree. It must not be used.
    assert (sam.title, sam.email, sam.website) == (None, None, None)


def test_aos_changed_layout_gives_nobody() -> None:
    page = AOS_PAGE.replace(b">Faculty</h1>", b">Our People</h1>")

    assert parse_aos(page, AOS) == []


def test_too_few_people_is_an_error() -> None:
    assert len(parse_faculty(AOS_PAGE, replace(AOS, min_people=3))) == 3

    with pytest.raises(TooFewPeopleError, match="found 3 people, expected at least 4"):
        parse_faculty(AOS_PAGE, replace(AOS, min_people=4))
