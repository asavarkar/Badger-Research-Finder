from brf.pipeline.sources import SOURCES


def test_lists_six_departments_once_each() -> None:
    departments = [source.department for source in SOURCES]

    assert len(departments) == 6
    assert len(set(departments)) == 6


def test_every_source_is_a_secure_wisc_address() -> None:
    for source in SOURCES:
        assert source.url.startswith("https://")
        assert ".wisc.edu/" in source.url
