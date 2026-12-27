"""Turns a saved page into a list of people. Never uses the internet."""

from pydantic import BaseModel
from selectolax.lexbor import LexborHTMLParser, LexborNode

from brf.pipeline.sources import Source


class FacultyRecord(BaseModel):
    """One person, in the same format for every department."""

    department: str
    full_name: str
    first_name: str | None = None  # only when the source splits the name for us
    last_name: str | None = None
    title: str | None = None
    email: str | None = None
    website: str | None = None
    source_url: str


def parse_aos(body: bytes, source: Source) -> list[FacultyRecord]:
    """Read the people in the "Faculty" table of the AOS page."""
    page = LexborHTMLParser(body.decode("utf-8"))
    people = []
    heading = ""
    # Go down the page in order, remembering the last heading we passed. The
    # emeritus and affiliate tables look the same, so only the heading tells
    # them apart.
    for node in page.css("h1, h2, h3, table"):
        if node.tag != "table":
            heading = node.text(strip=True)
        elif heading == "Faculty":
            for row in node.css("tr"):
                person = parse_aos_row(row, source)
                if person is not None:
                    people.append(person)
    return people


def parse_aos_row(row: LexborNode, source: Source) -> FacultyRecord | None:
    about = row.css_first("td.aos-table-name")
    if about is None:
        return None
    # One line of text for each <br>: the name, then the title, then extras.
    lines = [" ".join(line.split()) for line in about.text(separator="\n").split("\n")]
    lines = [line for line in lines if line]
    if not lines:
        return None

    # Without a title, the second line would be a degree, such as "PhD ...".
    title = lines[1] if len(lines) > 1 and "Professor" in lines[1] else None
    email = first_link(row, "mailto:")
    return FacultyRecord(
        department=source.department,
        full_name=lines[0],
        title=title,
        email=email.removeprefix("mailto:") if email else None,
        website=first_link(row, "http"),
        source_url=source.url,
    )


def first_link(row: LexborNode, start: str) -> str | None:
    """The first contact link that begins with `start`, or None."""
    link = row.css_first(f'td.aos-table-contact a[href^="{start}"]')
    return link.attributes["href"] if link else None
