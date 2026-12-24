"""v0.5.0: stray spaces, the file extension in any case, and a required BPM.

The cases come from a real Mp3tag export: an artist "Generator " and a
grouping "Monster Pure " with trailing spaces, and a file "Track.Mp3".
"""

import pandas as pd
import pytest

from data_quality.music_edm import (
    categorize_issue,
    reconcile_frames,
    validate_frame,
    validate_metadata,
)
from data_quality.music_edm.registry import validate_row


def _codes(result):
    return {(issue.code, issue.field) for issue in result.issues}


# ---------------------------------------------------------------------------
# Stray spaces
# ---------------------------------------------------------------------------


def test_a_trailing_space_is_reported_with_the_value():
    result = validate_row({"grouping": "Monster Pure "})

    (issue,) = result.issues
    assert (issue.code, issue.field) == ("whitespace", "grouping")
    assert issue == "Stray space in grouping: 'Monster Pure '"


def test_a_leading_space_is_reported_too():
    assert _codes(validate_row({"title": " Shivers (Mix)"})) == {
        ("whitespace", "title")
    }


def test_the_other_checks_compare_trimmed_values():
    """Publisher and grouping are the same label: only the space is reported."""
    result = validate_row({"publisher": "Monster Pure", "grouping": "Monster Pure "})

    assert _codes(result) == {("whitespace", "grouping")}
    assert result.fields["grouping"] == "Monster Pure"


def test_a_space_in_the_artist_is_reported_and_the_subtitle_is_compared_trimmed():
    """The subtitle was made from the untrimmed artist, so it has two spaces."""
    fields = {
        "artist": "Generator ",
        "title": "Where Are You Now (Wid & Ben Remix)",
        "album": "01A-Abm",
        "bpm": 145,
        "year": 2004,
        "subtitle": "Generator  - Where Are You Now (Wid & Ben Remix) 01A-Abm 145 2004",
    }

    codes = _codes(validate_row(fields))

    assert ("whitespace", "artist") in codes
    assert ("subtitle_drift", "subtitle") in codes


def test_blank_text_is_missing_not_a_stray_space():
    result = validate_metadata({"title": "   "}, "x")

    assert ("whitespace", "title") not in _codes(result)
    assert any(i.code == "missing_fields" and "title" in i.field for i in result.issues)


def test_spaces_inside_a_value_are_not_reported():
    assert validate_row({"title": "Lost In Love (Spin Club Mix)"}).issues == []


@pytest.mark.parametrize("value", ["Label\t", "Label\n"])
def test_other_whitespace_at_the_ends_counts_too(value):
    assert _codes(validate_row({"publisher": value})) == {("whitespace", "publisher")}


def test_the_whitespace_check_can_be_excluded():
    result = validate_row({"grouping": "Label "}, exclude=["whitespace"])

    assert result.issues == []
    assert "whitespace" not in result.ran


def test_a_dataframe_cell_with_a_stray_space_is_reported():
    """The adapter passes raw text, so validate_frame sees the space too."""
    df = pd.DataFrame(
        [{"MTG-Publisher": "Monster Pure", "MTG-GroupDescription": "Monster Pure "}]
    )

    summary = validate_frame(df, source="mp3tag_csv")

    assert summary.issue_counts["whitespace"] == 1
    assert "publisher_grouping" not in summary.issue_counts


def test_a_plain_stray_space_message_is_categorised():
    assert categorize_issue("Stray space in grouping: 'Label '") == (
        "whitespace",
        "grouping",
    )


# ---------------------------------------------------------------------------
# The file extension in any letter case
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("extension", [".mp3", ".Mp3", ".MP3"])
def test_the_extension_is_removed_in_any_case(extension):
    df = pd.DataFrame(
        [
            {
                "MTG-Filename": f"MichaelBadal-Colours-OriginalMix{extension}",
                "MTG-Artist": "Michael Badal",
                "MTG-Title": "Colours (Original Mix)",
            }
        ]
    )

    summary = validate_frame(df, source="mp3tag_csv", include=["filename_drift"])

    assert summary.issue_counts == {}


def test_reconcile_joins_filenames_whatever_the_extension_case():
    itunes = pd.DataFrame([{"Location": r"C:\M\Track-A-Mix.MP3", "Name": "A (Mix)"}])
    mp3tag = pd.DataFrame([{"MTG-Filename": "Track-A-Mix.mp3", "MTG-Title": "A (Mix)"}])

    summary = reconcile_frames(
        itunes,
        mp3tag,
        left_source="itunes_txt",
        right_source="mp3tag_csv",
        on="filename",
    )

    assert summary.only_left == [] and summary.only_right == []


# ---------------------------------------------------------------------------
# BPM is required
# ---------------------------------------------------------------------------


def test_a_missing_bpm_is_reported_first():
    fields = {
        "title": "T (Mix)",
        "artist": "A",
        "album": "08A-Am",
        "initialkey": "Am",
        "encodedby": "E",
        "album_artist": "A",
        "album_artist_sort": "A",
        "subtitle": "A - T (Mix) 08A-Am None 2020",
        "year": 2020,
        "track_number": 130,
        "publisher": "L",
        "grouping": "L",
    }

    result = validate_metadata(fields, "A-T-Mix")

    (missing,) = [i for i in result.issues if i.code == "missing_fields"]
    assert missing == "Missing fields: bpm"


def test_a_bpm_that_is_not_a_whole_number_is_still_a_pydantic_error():
    result = validate_row({"bpm": "128.5"})

    assert ("pydantic_error", "bpm") in _codes(result)
