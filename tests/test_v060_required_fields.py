"""v0.6.0: the track number, publisher and grouping are required."""

import pytest

from data_quality.music_edm import validate_row

NEWLY_REQUIRED = ["track_number", "publisher", "grouping"]


def _missing(fields):
    result = validate_row(fields, include=["missing_fields"])
    return [str(i) for i in result.issues]


@pytest.mark.parametrize("name", NEWLY_REQUIRED)
@pytest.mark.parametrize("blank", [None, "", "  "])
def test_a_blank_value_is_reported(name, blank):
    assert _missing({"title": "T (Mix)", name: blank}) == [f"Missing fields: {name}"]


@pytest.mark.parametrize("name", NEWLY_REQUIRED)
def test_a_source_without_the_field_does_not_report_it(name):
    """An iTunes export has no publisher column, so it must not report one."""
    fields = {
        "title": "T (Mix)",
        "track_number": 130,
        "publisher": "L",
        "grouping": "L",
    }
    del fields[name]
    assert _missing(fields) == []
