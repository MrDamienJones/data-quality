"""The music metadata standards, held as data and not as code.

The checks in ``registry.py`` read every range, required field and lookup table
from a :class:`Standards` object. The library's own values are in
``default.json`` next to this file and load as :data:`DEFAULT_STANDARDS`. A
consumer that needs different values loads its own file with
:func:`load_standards` and passes it to ``validate_row``, ``validate_metadata``
or ``validate_frame`` as ``standards=``. Design decisions are recorded in
``docs/architecture-standards.md``.
"""

from __future__ import annotations

import json
import string
from importlib import resources
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..checks import EXPECTED_FIELDS

# The fields a subtitle template can name. The subtitle_drift check needs
# every named field to be present and non-blank before it compares.
SUBTITLE_FIELDS = frozenset({"artist", "title", "album", "bpm", "year"})


class Standards(BaseModel):
    """The values the music metadata checks test against.

    Attributes:
        bpm_min, bpm_max: the BPM range (inclusive). ``track_number`` holds
            the BPM, so ``track_number_range`` uses the same range.
        year_min: the earliest valid year. The latest is the current year.
        required_fields: the fields ``missing_fields`` reports when blank, in
            report order. Each must be in ``EXPECTED_FIELDS``.
        camelot_keys: Camelot album code -> initial key. The valid album codes
            and the valid keys both come from this table.
        subtitle_template: the expected subtitle, as a ``str.format`` template
            over ``artist``, ``title``, ``album``, ``bpm`` and ``year``.
        character_replacements: characters ``generate_filename`` replaces, in
            order. An empty value removes the character.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    bpm_min: int
    bpm_max: int
    year_min: int
    required_fields: tuple[str, ...] = Field(min_length=1)
    camelot_keys: dict[str, str] = Field(min_length=1)
    subtitle_template: str
    character_replacements: dict[str, str]

    @model_validator(mode="after")
    def _check_values(self) -> Standards:
        if self.bpm_min > self.bpm_max:
            raise ValueError(
                f"bpm_min ({self.bpm_min}) is greater than bpm_max ({self.bpm_max})"
            )
        unknown = [f for f in self.required_fields if f not in EXPECTED_FIELDS]
        if unknown:
            raise ValueError(f"unknown required_fields: {', '.join(unknown)}")
        if len(set(self.required_fields)) != len(self.required_fields):
            raise ValueError("required_fields contains a field more than once")
        names = _template_field_names(self.subtitle_template)
        if "" in names:
            # "{}" is a positional field: format(**values) cannot fill it
            raise ValueError("subtitle_template has a positional field ({})")
        if not names:
            raise ValueError("subtitle_template names no field")
        unknown = sorted(set(names) - SUBTITLE_FIELDS)
        if unknown:
            raise ValueError(f"subtitle_template names unknown fields: {unknown}")
        return self

    @property
    def camelot_notations(self) -> frozenset[str]:
        """The valid Camelot album codes."""
        return frozenset(self.camelot_keys)

    @property
    def initialkey_notations(self) -> frozenset[str]:
        """The valid initial keys."""
        return frozenset(self.camelot_keys.values())

    @property
    def subtitle_fields(self) -> frozenset[str]:
        """The fields the subtitle template names."""
        return frozenset(_template_field_names(self.subtitle_template))


def _template_field_names(template: str) -> list[str]:
    """The field names in a ``str.format`` template, in order. A positional
    field (``{}``) is an empty string.

    Raises:
        ValueError: the template is not a valid ``str.format`` template.
    """
    try:
        parsed = list(string.Formatter().parse(template))
    except ValueError as e:
        raise ValueError(f"subtitle_template is not a valid template: {e}") from e
    return [name for _, name, _, _ in parsed if name is not None]


def load_standards(path: str | Path) -> Standards:
    """Load and validate a standards file (JSON, the same keys as the default).

    Raises:
        OSError: the file cannot be read.
        pydantic.ValidationError: the file is not valid JSON, or a value is
            missing or wrong.
    """
    return Standards.model_validate_json(Path(path).read_text(encoding="utf-8"))


def _load_default() -> Standards:
    text = (
        resources.files(__package__)
        .joinpath("default.json")
        .read_text(encoding="utf-8")
    )
    return Standards.model_validate(json.loads(text))


DEFAULT_STANDARDS: Standards = _load_default()

__all__ = ["DEFAULT_STANDARDS", "SUBTITLE_FIELDS", "Standards", "load_standards"]
