"""Constants and enums for music data quality checks.

The ranges, the Camelot maps and the filename character table are standards,
not code: they live in ``standards/default.json``. The names below are copies
of the default standards, kept so that code written for 0.3.0 still imports
them. New code should read them from a ``Standards`` object, because the
checks use the standards passed to them, not these names.
"""

from enum import Enum

from .standards import DEFAULT_STANDARDS


class AudioFormat(Enum):
    """Supported audio formats."""

    MP3 = "mp3"
    FLAC = "flac"
    WAV = "wav"

    @classmethod
    def from_extension(cls, extension: str) -> "AudioFormat":
        """Get format from a file extension (with or without leading dot)."""
        ext = extension.lower().removeprefix(".")
        try:
            return cls(ext)
        except ValueError as exc:
            raise ValueError(f"Unsupported format: {ext}") from exc


class MetadataField(Enum):
    """Metadata field types."""

    BPM = "bpm"
    KEY = "key"
    DISCOGS_ID = "discogs_id"
    TITLE = "title"
    ARTIST = "artist"
    ALBUM_ARTIST = "album_artist"
    ALBUM_ARTIST_SORT = "album_artist_sort"
    SUBTITLE = "subtitle"
    PUBLISHER = "publisher"
    GROUPING = "grouping"
    TRACK_NUMBER = "track_number"
    ENCODED_BY = "encoded_by"
    YEAR = "year"


# Copies of the default standards (see the module docstring)
BPM_MIN = DEFAULT_STANDARDS.bpm_min
BPM_MAX = DEFAULT_STANDARDS.bpm_max
YEAR_MIN = DEFAULT_STANDARDS.year_min

# Canonical fields whose values validate_row parses to ``int | None`` rather
# than ``str | None``.
INT_FIELDS: frozenset[str] = frozenset({"year", "track_number", "bpm", "discogs_id"})

CAMELOT_KEYS = dict(DEFAULT_STANDARDS.camelot_keys)
CAMELOT_NOTATIONS = set(CAMELOT_KEYS)
INITIALKEY_NOTATIONS = set(CAMELOT_KEYS.values())
CHARACTER_REPLACEMENTS = dict(DEFAULT_STANDARDS.character_replacements)

# Issue code -> dashboard check type
CHECK_TYPES = {
    "unreadable": "file",
    "missing_fields": "field_presence",
    "discogs_missing": "field_presence",
    "value_out_of_range": "value_validity",
    "invalid_camelot": "value_validity",
    "invalid_key": "value_validity",
    "corrupted_field": "value_validity",
    "title_format": "value_validity",
    "bpm_track_mismatch": "cross_field",
    "key_album_mismatch": "cross_field",
    "subtitle_drift": "cross_field",
    "filename_drift": "cross_field",
    "filename_case_drift": "cross_field",
    "artist_field_mismatch": "cross_field",
    "publisher_grouping": "cross_field",
    "bracketed_numbers": "value_validity",
    "whitespace": "value_validity",
    "pydantic_error": "pydantic",
    # reconcile_frames (cross-source) codes
    "unmatched": "join",
    "duplicate_key": "join",
    "missing_key": "join",
    "cross_source_mismatch": "cross_source",
}
