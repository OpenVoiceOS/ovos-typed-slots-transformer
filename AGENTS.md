# AGENTS.md for ovos-typed-slots-transformer

A typed-slots transformer plugin (OVOS-TRANSFORM-1 §3.7). It computes the
`typed_slots` map of OVOS-INTENT-1 §5.6 for `number`, `date`, `duration`,
`color` and `language` with parser libraries.

## Map

| Path | Content |
|---|---|
| `ovos_typed_slots_transformer/__init__.py` | `TypedSlotsTransformer`, one extractor function for each type, time zone choice, validation |
| `ovos_typed_slots_transformer/version.py` | The version block. CI changes it |
| `tests/test_plug.py` | Tests of the plugin instance and of its entry point |
| `docs/` | User pages. `docs/index.md` is the reading order |
| `docs/check_examples.py` | Compares the pages with the source and the tests |
| `pyproject.toml` | Dependencies and the entry point `opm.transformer.typed_slots` |

## Setup and test

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e ".[test]"
.venv/bin/python -m pytest tests
python3 docs/check_examples.py
```

- `.github/workflows/build-tests.yml` installs the `test` extra and runs `tests`.
- `.github/workflows/coverage.yml` measures the coverage of `ovos_typed_slots_transformer`.
- `.github/workflows/lint.yml` runs `ruff check`. A `ruff` finding does not fail the job.
- `.github/workflows/opm-check.yml` checks the plugin entry point.

## Rules that the tests enforce

- `transform` does not change the input list of utterances.
- Each entry obeys `utterance[start:end] == surface`.
- The map holds only types that have at least one entry.
- A parser that fails, or is not installed, drops only its own type.
- A language without a number parser gives a warning, not an error or a traceback.
- A `location.tz` that the host does not know falls back to the configured zone.
- `priority` comes from the config section of the plugin.
- `supported_types` holds the five types, and each one is a registered type.
- A `date` value carries the offset of the session zone.

## Repository rules

- Work goes to `dev`. `master` is the stable branch.
- Do not edit `version.py`. CI sets the version from the labels of the pull request. `.github/workflows/conventional-label.yml` sets the labels from the prefix of the pull request title.
- The base class forbids a change to `utterances` or `Message.context`.
- Reusable workflows of `OpenVoiceOS/gh-automations` are referenced at `@dev`.
