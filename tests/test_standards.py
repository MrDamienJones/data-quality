"""Tests for the standards held as data: the default file, custom files, and
the checks reading the standards passed to them."""

import json

import pytest
from pydantic import ValidationError

from data_quality.music_edm import (
    BPM_MAX,
    BPM_MIN,
    CAMELOT_KEYS,
    CAMELOT_NOTATIONS,
    CHARACTER_REPLACEMENTS,
    DEFAULT_STANDARDS,
    INITIALKEY_NOTATIONS,
    YEAR_MIN,
    Standards,
    generate_filename,
    load_standards,
    validate_metadata,
    validate_row,
)
from test_music_edm_checks import VALID_FILENAME_STEM, valid_fields


def custom(**changes) -> Standards:
    """The default standards with some values changed, validated."""
    return Standards.model_validate({**DEFAULT_STANDARDS.model_dump(), **changes})


def codes(result) -> set:
    return {issue.code for issue in result.issues}


# --- The default standards -------------------------------------------------


def test_default_standards_hold_the_documented_values():
    assert (DEFAULT_STANDARDS.bpm_min, DEFAULT_STANDARDS.bpm_max) == (100, 200)
    assert DEFAULT_STANDARDS.year_min == 1970
    assert len(DEFAULT_STANDARDS.camelot_keys) == 24
    assert DEFAULT_STANDARDS.camelot_keys["08B-CM"] == "C"
    assert DEFAULT_STANDARDS.required_fields[0] == "title"
    assert DEFAULT_STANDARDS.subtitle_template == (
        "{artist} - {title} {album} {bpm} {year}"
    )


def test_constants_are_copies_of_the_default_standards():
    """Code written for 0.3.0 still imports the constants."""
    assert (BPM_MIN, BPM_MAX, YEAR_MIN) == (100, 200, 1970)
    assert CAMELOT_KEYS == DEFAULT_STANDARDS.camelot_keys
    assert CAMELOT_NOTATIONS == set(DEFAULT_STANDARDS.camelot_notations)
    assert INITIALKEY_NOTATIONS == set(DEFAULT_STANDARDS.initialkey_notations)
    assert CHARACTER_REPLACEMENTS == DEFAULT_STANDARDS.character_replacements


def test_notations_come_from_the_camelot_table():
    standards = custom(camelot_keys={"01A-Abm": "Abm"})
    assert standards.camelot_notations == {"01A-Abm"}
    assert standards.initialkey_notations == {"Abm"}


def test_derived_values_follow_a_copy():
    """Regression: cached values were copied by model_copy, so a copy with a
    new Camelot table kept the old notations."""
    copy = DEFAULT_STANDARDS.model_copy(
        update={"camelot_keys": {"8B": "C"}, "subtitle_template": "{artist}"}
    )
    assert copy.camelot_notations == {"8B"}
    assert copy.subtitle_fields == {"artist"}


def test_standards_are_frozen():
    with pytest.raises(ValidationError):
        DEFAULT_STANDARDS.bpm_min = 90


# --- Loading a standards file ----------------------------------------------


def _write(tmp_path, data) -> str:
    path = tmp_path / "standards.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_load_standards_reads_a_custom_file(tmp_path):
    data = DEFAULT_STANDARDS.model_dump()
    data["bpm_min"] = 90
    standards = load_standards(_write(tmp_path, data))
    assert standards.bpm_min == 90
    assert standards.camelot_keys == DEFAULT_STANDARDS.camelot_keys


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"bpm_min": 201}, "greater than bpm_max"),
        ({"required_fields": ["title", "colour"]}, "unknown required_fields"),
        ({"required_fields": ["title", "title"]}, "more than once"),
        ({"required_fields": []}, "at least 1"),
        ({"camelot_keys": {}}, "at least 1"),
        ({"subtitle_template": "{artist} {label}"}, "unknown fields"),
        ({"subtitle_template": "no fields"}, "names no field"),
        ({"subtitle_template": "{artist"}, "not a valid template"),
        # Regression: "{}" passed validation, then subtitle_drift raised IndexError
        ({"subtitle_template": "{} - {title}"}, "positional field"),
        ({"genre_list": ["House"]}, "Extra inputs"),
    ],
)
def test_load_standards_rejects_bad_values(tmp_path, change, message):
    data = DEFAULT_STANDARDS.model_dump()
    data.update(change)
    with pytest.raises(ValidationError, match=message):
        load_standards(_write(tmp_path, data))


def test_load_standards_rejects_a_missing_value(tmp_path):
    data = DEFAULT_STANDARDS.model_dump()
    del data["year_min"]
    with pytest.raises(ValidationError, match="year_min"):
        load_standards(_write(tmp_path, data))


# --- The checks use the standards passed to them ---------------------------


def test_default_and_explicit_default_standards_agree():
    fields = valid_fields()
    fields["bpm"] = 250
    a = validate_row(fields, filename_stem=VALID_FILENAME_STEM)
    b = validate_row(
        fields, filename_stem=VALID_FILENAME_STEM, standards=DEFAULT_STANDARDS
    )
    assert [str(i) for i in a.issues] == [str(i) for i in b.issues]


def test_bpm_range_comes_from_the_standards():
    fields = valid_fields()
    fields.update(bpm=90, track_number=90)
    fields["subtitle"] = fields["subtitle"].replace(" 128 ", " 90 ")

    assert "value_out_of_range" in codes(validate_row(fields))
    result = validate_row(fields, standards=custom(bpm_min=80), include=["bpm_range"])
    assert result.passed
    result = validate_row(fields, standards=custom(bpm_min=95), include=["bpm_range"])
    assert "BPM out of range: 90 (must be 95-200)" in [str(i) for i in result.issues]


def test_track_number_range_comes_from_the_standards():
    fields = {"track_number": 90}
    assert not validate_row(fields, include=["track_number_range"]).passed
    assert validate_row(
        fields, include=["track_number_range"], standards=custom(bpm_min=80)
    ).passed


def test_year_min_comes_from_the_standards():
    fields = {"year": 1965}
    assert not validate_row(fields, include=["year_range"]).passed
    assert validate_row(
        fields, include=["year_range"], standards=custom(year_min=1960)
    ).passed


def test_camelot_table_comes_from_the_standards():
    fields = {"album": "8B", "initialkey": "C"}
    standards = custom(camelot_keys={"8B": "C"})

    assert {"invalid_camelot"} <= codes(validate_row(fields))
    result = validate_row(
        fields,
        include=["invalid_camelot", "invalid_key", "key_album_mismatch"],
        standards=standards,
    )
    assert result.passed, [str(i) for i in result.issues]


def test_required_fields_come_from_the_standards():
    fields = {"title": "", "encodedby": ""}
    standards = custom(required_fields=("title",))

    default = validate_row(fields, include=["missing_fields"])
    assert default.issues[0].field == "title, encodedby"
    narrowed = validate_row(fields, include=["missing_fields"], standards=standards)
    assert narrowed.issues[0].field == "title"


def test_missing_fields_gate_follows_the_required_fields():
    """With encodedby no longer required, a source that has only encodedby
    gives missing_fields nothing to check, so it is skipped."""
    fields = {"encodedby": ""}
    standards = custom(required_fields=("title",))

    assert validate_row(fields, include=["missing_fields"]).ran == ["missing_fields"]
    result = validate_row(fields, include=["missing_fields"], standards=standards)
    assert result.skipped == ["missing_fields"]


def test_subtitle_template_comes_from_the_standards():
    fields = valid_fields()
    fields["subtitle"] = "Artist | Some Track (Extended Mix)"
    standards = custom(subtitle_template="{artist} | {title}")

    assert "subtitle_drift" in codes(validate_row(fields))
    result = validate_row(fields, include=["subtitle_drift"], standards=standards)
    assert result.passed, [str(i) for i in result.issues]


def test_subtitle_drift_needs_only_the_fields_its_template_names():
    """A template without bpm and year runs on a source with no BPM or year."""
    fields = {"artist": "A", "title": "T (Mix)", "subtitle": "wrong"}
    standards = custom(subtitle_template="{artist} - {title}")

    assert validate_row(fields, include=["subtitle_drift"]).skipped == [
        "subtitle_drift"
    ]
    result = validate_row(fields, include=["subtitle_drift"], standards=standards)
    assert result.ran == ["subtitle_drift"]
    assert "subtitle_drift" in codes(result)


def test_character_replacements_come_from_the_standards():
    standards = custom(character_replacements={"&": "N"})
    assert generate_filename("A & B", "T") == "AAndB-T"
    assert generate_filename("A & B", "T", standards=standards) == "ANB-T"

    fields = {"artist": "A & B", "title": "T"}
    result = validate_row(
        fields, include=["filename_drift"], filename_stem="ANB-T", standards=standards
    )
    assert result.passed


def test_validate_metadata_passes_the_standards_on():
    fields = valid_fields()
    fields.update(year=1965)
    fields["subtitle"] = fields["subtitle"].replace("2020", "1965")

    assert not validate_metadata(fields, VALID_FILENAME_STEM).passed
    assert validate_metadata(
        fields, VALID_FILENAME_STEM, standards=custom(year_min=1960)
    ).passed


def test_validate_frame_passes_the_standards_on():
    pd = pytest.importorskip("pandas")
    from data_quality.music_edm import validate_frame

    df = pd.DataFrame({"bpm": [90]})
    default = validate_frame(df, field_map={"bpm": "bpm"}, include=["bpm_range"])
    widened = validate_frame(
        df,
        field_map={"bpm": "bpm"},
        include=["bpm_range"],
        standards=custom(bpm_min=80),
    )
    assert (default.passed, widened.passed) == (0, 1)
