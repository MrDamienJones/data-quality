# Music EDM Standards Design

This document records why the music metadata standards are data and not code, and how the checks read them. Read it before you add a standard, update the standards file format, or add a check that needs a new value. For usage, see the [music_edm README](../src/data_quality/music_edm/README.md).

Last updated: 2026-12-20.

## Why the Standards Are Data

Up to 0.3.0, the ranges and lookup tables were Python constants in `constants.py`, and the checks imported them. A change to a standard, for example a wider BPM range, needed a code change and a release. A consumer that needed a different value could not supply it.

The checks are rules, and the values they test against are standards. Since 0.4.0 the two are separate:

- The checks stay in `registry.py`.
- The standards are in `standards/default.json`, and a `Standards` model validates them.
- Each runner takes a `standards=` argument. With no argument, the checks use the default standards.

The default values in 0.4.0 are the same as the constants in 0.3.0, so a caller that passes no standards gets the same results.

## Components

| Name | Contents |
|---|---|
| `standards/default.json` | The library's own standards |
| `Standards` | A frozen Pydantic model that validates a standards file |
| `DEFAULT_STANDARDS` | The default standards, loaded from `default.json` when the package is imported |
| `load_standards(path)` | Loads and validates a consumer's standards file |

## What a Standards File Holds

| Key | Used by |
|---|---|
| `bpm_min`, `bpm_max` | `bpm_range` and `track_number_range` (the track number holds the BPM) |
| `year_min` | `year_range`. The latest valid year is the current year, so it is not a standard. |
| `required_fields` | `missing_fields`, in report order. Each field must be in `EXPECTED_FIELDS`. |
| `camelot_keys` | Camelot album code to initial key. `invalid_camelot`, `invalid_key` and `key_album_mismatch` use it. |
| `subtitle_template` | `subtitle_drift`. A `str.format` template over `artist`, `title`, `album`, `bpm` and `year`. |
| `character_replacements` | `generate_filename`, and so `filename_drift`. The replacements are applied in file order. |

The valid album codes and the valid initial keys both come from `camelot_keys`. Thus the three Camelot checks cannot disagree, as separate lists could.

### What Is Not a Standard

These stay in code, because they describe how the checks work, not the values they test:

- `EXPECTED_FIELDS` and `INT_FIELDS`: the canonical field names and their types.
- `CHECK_TYPES`: the dashboard category of each issue code.
- The corrupt-key characters (a null byte and a slash) and the bracketed-number pattern: each check tests one fixed problem.
- The rule that a title has parentheses, and the rule that a Discogs ID is positive. To turn off a check that does not apply, use `exclude`.

## Validation

`Standards` rejects a file that has:

- a missing key, or a key it does not know
- `bpm_min` greater than `bpm_max`
- an empty `required_fields` or `camelot_keys`
- a required field that is not in `EXPECTED_FIELDS`, or the same field twice
- a subtitle template that names no field, has a positional field (`{}`), names a field outside the five above, or is not a valid template

The model is frozen. To use a different value, load a different file, or build a new model with `Standards.model_validate`. `model_copy(update=...)` does not validate the new values.

## Field Sets That Depend on the Standards

Two checks have field sets that come from the standards in use, not from fixed sets:

- `missing_fields` runs when at least one of the standards' `required_fields` is present.
- `subtitle_drift` requires `subtitle` and the fields that the subtitle template names. A template without `{bpm}` and `{year}` can run on a source that has no BPM or year column.

For these checks, `Check.required` and `Check.any_of` are functions that take a `Standards` and return a field set. `Check.can_run(present, standards)` resolves them. All the other checks keep fixed sets.

## Compatibility With 0.3.0

- `validate_row`, `validate_metadata`, `validate_frame` and `generate_filename` give the same results as in 0.3.0 when no standards are passed. The 153 tests from 0.3.0 pass with no change.
- `BPM_MIN`, `BPM_MAX`, `YEAR_MIN`, `CAMELOT_KEYS`, `CAMELOT_NOTATIONS`, `INITIALKEY_NOTATIONS` and `CHARACTER_REPLACEMENTS` are still importable. They are copies of the default standards. The checks do not read them, so a change to one of these names changes no result. Read values from a `Standards` object in new code.
- `Check.can_run` has a new `standards` argument, with the default standards as its default value.

## Packaging

`pyproject.toml` declares `default.json` as package data. The CI `package` job installs the wheel in a clean environment, and `scripts/smoke_test.py` checks that `DEFAULT_STANDARDS` loads from it.
