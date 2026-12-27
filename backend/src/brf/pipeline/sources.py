"""The departments we download, and where each faculty list lives."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Source:
    department: str  # short name used in commands and folder names
    name: str
    kind: Literal["aos_html", "uw_staff"]  # decides which parser reads it
    url: str
    min_people: int  # fewer than this means something is wrong with the page


# min_people is about 80% of the count on December 26, 2026.
SOURCES = [
    Source(
        department="aos",
        name="Atmospheric and Oceanic Sciences",
        kind="aos_html",
        url="https://www.aos.wisc.edu/faculty/",
        min_people=16,
    ),
    Source(
        department="cs",
        name="Computer Sciences",
        kind="uw_staff",
        url="https://www.cs.wisc.edu/wp-json/wp/v2/uw_staff?uw_staff_type=5&per_page=100",
        min_people=44,
    ),
    Source(
        department="statistics",
        name="Statistics",
        kind="uw_staff",
        url="https://stat.wisc.edu/wp-json/wp/v2/uw_staff?uw_staff_type=7&per_page=100",
        min_people=28,
    ),
    Source(
        department="psychology",
        name="Psychology",
        kind="uw_staff",
        url="https://psych.wisc.edu/wp-json/wp/v2/uw_staff?uw_staff_type=5&per_page=100",
        min_people=28,
    ),
    Source(
        department="biochemistry",
        name="Biochemistry",
        kind="uw_staff",
        url="https://biochem.wisc.edu/wp-json/wp/v2/uw_staff?uw_staff_type=17&per_page=100",
        min_people=21,
    ),
    Source(
        department="kinesiology",
        name="Kinesiology",
        kind="uw_staff",
        url="https://kinesiology.education.wisc.edu/wp-json/wp/v2/uw_staff?uw_staff_type=36&per_page=100",
        min_people=20,
    ),
]
