# Slot types
<!-- agent-hint
covers: the entry format, the five slot types, language coverage and limits
source: ovos_typed_slots_transformer/__init__.py, tests/test_plug.py
generated: no
verify: python3 docs/check_examples.py
see: running.md
-->

This page says what each slot type matches, what value it gives and where it fails.

## The map

The plugin returns a map from a type name to a list of entries. Each entry has three keys.

| Key | Content |
|---|---|
| `span` | `[start, end]`: code point offsets into the utterance, with `end` excluded |
| `surface` | The text `utterance[start:end]` |
| `value` | The normalized value of the type |

- A type is in the map only when it has at least one entry. An empty list never occurs.
- The plugin reads every candidate utterance. For each type, one list holds the entries of all candidates.
- An entry has no candidate number. Find its candidate with `utterance[start:end] == surface`.
- The plugin does not change the utterances or the message context.

## The types

| Type | Parser | Value |
|---|---|---|
| `number` | `numtag` | A JSON integer or float |
| `date` | `chronologia` | An RFC 3339 timestamp |
| `duration` | `chronologia` | A number of seconds |
| `color` | `ovos-color-parser` | `{"hex": "#rrggbb", "name": ...}` |
| `language` | `ovos-lang-parser` | `{"code": ..., "name": ...}` |

OVOS-INTENT-1 §5.6 also registers the `location` and `timezone` types. The plugin does not compute them.

## number

Each number in a candidate gives one entry. Ordinals and fractions are numbers too. A whole value is a JSON integer. A decimal or a fraction is a JSON float.

An article alone before its noun is not a number. An example is "uma" in "uma casa".

| Language | Utterance | Entries |
|---|---|---|
| pt-PT | põe o volume a vinte e cinco por cento | `vinte e cinco` → `25` |
| pt-PT | vinte e um e vinte | `vinte e um` → `21`, `vinte` → `20` |
| pt-PT | o vigésimo primeiro andar | `vigésimo primeiro` → `21` |
| en-US | the twenty first floor | `twenty first` → `21` |
| en-US | add a third of a cup | `a third` → `0.3333333333333333` |
| en-US | open the second and the fifth tab | `second` → `2`, `fifth` → `5` |

For "vinte e um e vinte" the map is:

```json
{"number": [{"span": [0, 10], "surface": "vinte e um", "value": 21},
            {"span": [13, 18], "surface": "vinte", "value": 20}]}
```

## date

Each date or time that `chronologia` finds gives one entry, if `chronologia` also gives its position and its start. The span is the mention that `chronologia` reports.

The value is the moment when the named time starts, in the time zone of the session. "tomorrow" is its midnight, and "this weekend" is its Saturday. A year is its first day. A part of the day is the middle of its hours: "tomorrow morning" is 09:00 in English. When that middle has passed and the part of the day has not, the value is the current time. See [Time zone](running.md#time-zone).

These values are for a session in `Europe/Lisbon`. The last two rows are for the current time `2017-06-27 13:04`.

| Language | Utterance | `surface` | `value` |
|---|---|---|---|
| de-DE | Freitag, fünfzehnter März, zweitausendvierundzwanzig | the whole utterance | `2024-03-15T00:00:00+00:00` |
| en-US | friday, march fifteenth, twenty twenty four | the whole utterance | `2024-03-15T00:00:00+00:00` |
| en-US | thursday, july fourth, twenty twenty four | the whole utterance | `2024-07-04T00:00:00+01:00` |
| en-US | 2022 | the whole utterance | `2022-01-01T00:00:00+00:00` |
| en-US | nine red balloons this weekend | `this weekend` | `2017-07-01T00:00:00+01:00` |
| en-US | remind me tonight | `tonight` | `2017-06-27T22:30:00+01:00` |

Limit: `chronologia` does not read "tomorrow" in "five red balloons in two minutes tomorrow, speak German" ([chronologia#992](https://github.com/TigreGotico/chronologia/issues/992)).

## duration

The value is the length in seconds, as a float.

Each length in the utterance gives one entry. "two hours and thirty minutes" is one entry of 9000 seconds, and "boil for 5 minutes then rest 10 minutes" gives two entries. The span does not include a word such as "for".

A month and a year count from the time of the utterance, because their length in days is not fixed.

Limit: "a second" with another word behind it can be the ordinal, as in "a second chance". The plugin then gives no entry, also in "set a timer for a second please".

## color

A color entry needs an exact color name from the table of the language. In a language that puts spaces between words, a name has at most three words. Letter case does not matter. The plugin does no fuzzy match, so a misspelled name gives no entry.

`hex` is a lowercase `#rrggbb` string. `name` is the name that the table holds.

With all five types declared, "turn the lamp red" gives a map with the `color` key only.

## language

The plugin finds the names of languages. `code` is a lowercase BCP-47 tag. `name` is the name of the primary language in that language, or `null`.

| Language | Utterance | `surface` | `code` | `name` |
|---|---|---|---|---|
| en-US | speak in German please | `German` | `de` | `Deutsch` |
| en-US | speak Brazilian Portuguese | `Brazilian Portuguese` | `pt-br` | `Português` |

A name matches as whole words only. The longest name wins, so two entries do not overlap.

Limit: a name that touches a punctuation mark gives no entry ([ovos-lang-parser#56](https://github.com/OpenVoiceOS/ovos-lang-parser/issues/56)).

## Language coverage

The parser of each type sets the languages. The plugin gives the parser the standardized language tag of the session. The links show the data on the `dev` branch of each parser.

| Type | Language data | A language without data |
|---|---|---|
| `number` | [`numtag` languages](https://github.com/TigreGotico/numtag/blob/dev/docs/languages/index.md), without the rows that say "no reader" | No `number` key, and a warning |
| `date` | [`chronologia` languages](https://github.com/TigreGotico/chronologia/blob/dev/docs/languages/index.md#support-table) | No `date` key, and a warning |
| `duration` | [`chronologia` languages](https://github.com/TigreGotico/chronologia/blob/dev/docs/languages/index.md#support-table) | No `duration` key, and a warning |
| `color` | [`ovos-color-parser` tables](https://github.com/OpenVoiceOS/ovos-color-parser/tree/dev/ovos_color_parser/res) | No `color` key, and no warning |
| `language` | [`ovos-lang-parser` word lists](https://github.com/OpenVoiceOS/ovos-lang-parser/tree/dev/ovos_lang_parser/res) | No `language` key, and a warning |

---
[Home](index.md) · [Next →](running.md)
