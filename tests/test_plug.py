import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from ovos_utils.log import LOG

import ovos_typed_slots_transformer as plug
from ovos_typed_slots_transformer import TypedSlotsTransformer

LISBON = ZoneInfo("Europe/Lisbon")
ALL_TYPES = frozenset({"number", "date", "duration", "color", "language"})


class StubSession:
    def __init__(self, lang="en-US", tz="Europe/Lisbon"):
        self.lang = lang
        self.location = {"tz": tz}


def assert_invariant(typed_slots, utterances):
    for entries in typed_slots.values():
        for entry in entries:
            start, end = entry["span"]
            assert any(utt[start:end] == entry["surface"] for utt in utterances)
            assert start <= end


@pytest.fixture
def ovos_caplog(caplog, monkeypatch):
    """`caplog`, wired to see the OVOS logger.

    `LOG.create_logger` caches loggers and turns propagation off on them, so
    pytest's root handler never sees a record unless both are undone.
    """
    create = LOG.create_logger.__func__

    def propagating(cls, name, tostdout=True):
        logger = create(cls, name, tostdout)
        logger.propagate = True
        return logger

    monkeypatch.setattr(LOG, "_loggers", {})
    monkeypatch.setattr(LOG, "create_logger", classmethod(propagating))
    caplog.set_level(logging.DEBUG)
    return caplog


def transform(utterances, declared_types, config=None, session=None):
    plugin = TypedSlotsTransformer(config=config)
    return plugin.transform(utterances, declared_types, session or StubSession())


def test_number_entries_carry_a_json_number():
    utterances = ["turn the volume up to fifty two"]
    slots = transform(utterances, {"number"})
    assert_invariant(slots, utterances)
    values = [e["value"] for e in slots["number"]]
    assert 52 in values
    assert all(isinstance(v, (int, float)) for v in values)


@pytest.mark.parametrize("lang, utterance, expected", [
    ("en-US", "the twenty first floor", [("twenty first", 21)]),
    ("en-US", "add a third of a cup", [("a third", 1 / 3)]),
    ("en-US", "open the second and the fifth tab", [("second", 2), ("fifth", 5)]),
    ("pt-PT", "põe o volume a vinte e cinco por cento", [("vinte e cinco", 25)]),
    ("pt-PT", "vinte e um e vinte", [("vinte e um", 21), ("vinte", 20)]),
    ("pt-PT", "conta-me uma curiosidade sobre o número sete", [("sete", 7)]),
    ("pt-PT", "Dá-me um segundo facto.", [("segundo", 2)]),
    ("pt-PT", "o vigésimo primeiro andar", [("vigésimo primeiro", 21)]),
    ("pt-PT", "abre o segundo e o quinto separador", [("segundo", 2), ("quinto", 5)]),
])
def test_each_number_in_the_utterance_is_one_entry(lang, utterance, expected):
    slots = transform([utterance], {"number"}, session=StubSession(lang=lang))
    gold, start = [], 0
    for surface, value in expected:
        start = utterance.index(surface, start)
        gold.append({"span": [start, start + len(surface)], "surface": surface,
                     "value": value})
        start += len(surface)
    assert slots["number"] == gold
    assert [type(e["value"]) for e in slots["number"]] == [type(v) for _, v in expected]


def test_duration_entries_are_seconds():
    utterances = ["set a timer for two hours and thirty minutes"]
    slots = transform(utterances, {"duration"})
    assert_invariant(slots, utterances)
    assert [e["value"] for e in slots["duration"]] == [2 * 3600 + 30 * 60]


@pytest.mark.parametrize("lang, utterance, expected", [
    ("en-US", "boil for 5 minutes then rest 10 minutes", [300, 600]),
    ("pt-PT", "põe um temporizador de duas horas", [7200]),
    ("de-DE", "stelle einen timer auf zehn minuten", [600]),
])
def test_each_duration_in_the_utterance_is_one_entry(lang, utterance, expected):
    slots = transform([utterance], {"duration"}, session=StubSession(lang=lang))
    assert_invariant(slots, [utterance])
    assert [e["value"] for e in slots["duration"]] == expected


def test_a_month_is_a_duration():
    # its length depends on the day of the utterance
    slots = transform(["pause the plan for 3 months"], {"duration"})
    [entry] = slots["duration"]
    assert 89 <= entry["value"] / 86400 <= 92


def test_color_entries_carry_hex_and_name():
    utterances = ["paint the kitchen light red"]
    slots = transform(utterances, {"color"})
    assert_invariant(slots, utterances)
    assert slots["color"]
    for entry in slots["color"]:
        assert set(entry["value"]) == {"hex", "name"}
        assert len(entry["value"]["hex"]) == 7
        assert entry["value"]["hex"].startswith("#")
        int(entry["value"]["hex"][1:], 16)


def test_language_entries_carry_code_and_autonym():
    utterances = ["speak in German please"]
    slots = transform(utterances, {"language"})
    assert_invariant(slots, utterances)
    assert slots["language"] == [{
        "span": [9, 15], "surface": "German",
        "value": {"code": "de", "name": "Deutsch"},
    }]


def test_language_name_is_the_primary_subtag_autonym():
    # §5.6: name is the autonym of the primary subtag, not a regional variant
    utterances = ["speak Brazilian Portuguese"]
    slots = transform(utterances, {"language"})
    assert slots["language"] == [{
        "span": [6, 26], "surface": "Brazilian Portuguese",
        "value": {"code": "pt-br", "name": "Português"},
    }]


def test_date_values_are_rfc3339_in_the_session_zone():
    utterances = ["remind me next friday at 5 pm"]
    slots = transform(utterances, {"date"})
    assert_invariant(slots, utterances)
    assert slots["date"]
    for entry in slots["date"]:
        value = datetime.fromisoformat(entry["value"])
        assert value.utcoffset() == LISBON.utcoffset(value.replace(tzinfo=None))


#: a Tuesday in summer time; Lisbon is UTC+1 from late March to late October
ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=LISBON)


def _freeze(monkeypatch, moment):
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return moment.astimezone(tz)

    monkeypatch.setattr(plug, "datetime", Frozen)


@pytest.fixture
def frozen_now(monkeypatch):
    _freeze(monkeypatch, ANCHOR)


@pytest.mark.parametrize("lang, utterance, value", [
    # the surfaces ovos-m2v-pipeline writes into {date:...} slots with
    # nice_date; the value is the date nice_date was given, at the midnight
    # that starts it in Lisbon (UTC+0 in March, UTC+1 in July)
    ("en-US", "friday, march fifteenth, twenty twenty four", "2024-03-15T00:00:00+00:00"),
    ("en-US", "thursday, july fourth, twenty twenty four", "2024-07-04T00:00:00+01:00"),
    ("de-DE", "Freitag, fünfzehnter März, zweitausendvierundzwanzig",
     "2024-03-15T00:00:00+00:00"),
    # a year names the year, which starts on 1 January
    ("en-US", "2022", "2022-01-01T00:00:00+00:00"),
])
def test_a_spoken_date_is_one_entry_with_its_own_value(frozen_now, lang, utterance, value):
    slots = transform([utterance], {"date"}, session=StubSession(lang=lang))
    assert slots["date"] == [{"span": [0, len(utterance)], "surface": utterance,
                              "value": value}]


def test_a_weekend_is_its_saturday_and_a_count_is_no_date(frozen_now):
    # 2017-06-27 is a Tuesday, so this weekend starts on Saturday 1 July
    utterance = "nine red balloons this weekend"
    slots = transform([utterance], {"date"})
    assert slots["date"] == [{"span": [18, 30], "surface": "this weekend",
                              "value": "2017-07-01T00:00:00+01:00"}]


@pytest.mark.parametrize("said, lang, utterance, surface, value", [
    # the middle of the band that CLDR gives the part of the day; the English
    # night is 21:00 to 06:00 and is cut at midnight before its middle is taken
    ("13:04", "en-US", "remind me tonight", "tonight", "2017-06-27T22:30:00+01:00"),
    ("13:04", "en-US", "remind me tomorrow morning", "tomorrow morning", "2017-06-28T09:00:00+01:00"),
    ("13:04", "en-US", "remind me this afternoon", "this afternoon", "2017-06-27T15:00:00+01:00"),
    ("13:04", "de-DE", "erinnere mich heute abend", "heute abend", "2017-06-27T21:00:00+01:00"),
    ("13:04", "fr-FR", "rappelle-moi demain matin", "demain matin", "2017-06-28T08:00:00+01:00"),
    ("13:04", "pt-PT", "lembra-me hoje à noite", "hoje à noite", "2017-06-27T21:30:00+01:00"),
    # after the middle the answer is the time of the request, not a past time
    ("22:00", "en-US", "remind me tonight", "tonight", "2017-06-27T22:30:00+01:00"),
    ("23:00", "en-US", "remind me tonight", "tonight", "2017-06-27T23:00:00+01:00"),
    # a day and a clock time keep their start
    ("13:04", "en-US", "remind me tomorrow", "tomorrow", "2017-06-28T00:00:00+01:00"),
    ("13:04", "en-US", "remind me tomorrow at noon", "tomorrow at noon", "2017-06-28T12:00:00+01:00"),
    ("13:04", "en-US", "remind me tomorrow at 6 pm for 3 hours", "tomorrow at 6 pm for 3 hours",
     "2017-06-28T18:00:00+01:00"),
    ("13:04", "en-US", "do not disturb me until friday", "friday", "2017-06-30T00:00:00+01:00"),
])
def test_a_part_of_the_day_is_its_middle(monkeypatch, said, lang, utterance, surface, value):
    hour, minute = map(int, said.split(":"))
    _freeze(monkeypatch, ANCHOR.replace(hour=hour, minute=minute))
    slots = transform([utterance], {"date"}, session=StubSession(lang=lang))
    assert [(e["surface"], e["value"]) for e in slots["date"]] == [(surface, value)]


@pytest.mark.xfail(strict=True, reason="chronologia reads no mention here: "
                                       "TigreGotico/chronologia#992")
def test_tomorrow_after_a_counted_offset_is_read(frozen_now):
    utterance = "five red balloons in two minutes tomorrow, speak German"
    slots = transform([utterance], {"date"})
    assert "tomorrow" in [entry["surface"] for entry in slots.get("date", [])]


def test_only_declared_types_are_computed(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("undeclared type was computed")

    for slot_type in ("date", "duration", "color"):
        monkeypatch.setitem(plug._EXTRACTORS, slot_type, boom)
    slots = transform(["ninety nine red balloons"], {"number"})
    assert set(slots) == {"number"}


def test_all_types_config_ignores_the_declared_set():
    utterances = ["five red balloons tomorrow for two minutes, speak German"]
    slots = transform(utterances, frozenset(), config={"all_types": True})
    assert set(slots) == ALL_TYPES
    assert_invariant(slots, utterances)


def test_every_candidate_is_covered():
    utterances = ["turn on seven lights", "turn on eleven lights"]
    slots = transform(utterances, {"number"})
    assert_invariant(slots, utterances)
    surfaces = {e["surface"] for e in slots["number"]}
    assert {"seven", "eleven"} <= surfaces


def test_the_input_list_is_untouched():
    utterances = ["nine red balloons"]
    before = list(utterances)
    transform(utterances, ALL_TYPES)
    assert utterances == before
    assert utterances[0] is before[0]


def test_unregistered_declared_type_is_ignored():
    slots = transform(["four thirty"], {"number", "shoe_size"})
    assert set(slots) == {"number"}


def test_a_failing_parser_drops_only_its_own_type(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("parser exploded")

    monkeypatch.setitem(plug._EXTRACTORS, "color", boom)
    slots = transform(["nine red balloons"], {"number", "color"})
    assert set(slots) == {"number"}
    assert slots["number"]


def test_a_type_that_finds_nothing_is_omitted():
    utterances = ["turn the lamp red"]
    slots = transform(utterances, ALL_TYPES)
    assert set(slots) == {"color"}  # no number, date or duration was written
    assert_invariant(slots, utterances)


def test_a_missing_parser_drops_only_its_own_type(monkeypatch):
    def missing(*args, **kwargs):
        raise ImportError("no such parser")

    monkeypatch.setitem(plug._EXTRACTORS, "color", missing)
    monkeypatch.setattr(plug, "_warned", set(), raising=False)
    slots = transform(["nine red balloons"], {"number", "color"})
    assert set(slots) == {"number"}


def test_malformed_entries_are_dropped_not_raised(monkeypatch):
    monkeypatch.setitem(plug._EXTRACTORS, "color",
                        lambda *args, **kwargs: [{"span": [0, 3], "surface": "red"}])
    slots = transform(["red nine"], {"number", "color"})
    assert set(slots) == {"number"}


def test_an_empty_declared_set_computes_nothing():
    assert transform(["nine red balloons"], frozenset()) == {}


def test_the_entry_point_is_discoverable():
    from ovos_plugin_manager.typed_slots_transformers import find_typed_slots_transformer_plugins
    plugins = find_typed_slots_transformer_plugins()
    assert plugins["ovos-typed-slots-transformer"] is TypedSlotsTransformer


def test_supported_types_are_registered_and_implemented():
    from ovos_spec_tools import REGISTERED_TYPES
    # location and timezone (§5.6) are registered but not yet computed here
    # (T-2126: pending a gazetteer/zone-table data source)
    assert TypedSlotsTransformer.supported_types <= frozenset(REGISTERED_TYPES)
    assert TypedSlotsTransformer.supported_types == frozenset(
        {"number", "date", "duration", "color", "language"})


def test_priority_comes_from_the_config_section():
    assert TypedSlotsTransformer().priority == 50
    assert TypedSlotsTransformer(config={"priority": 10}).priority == 10


def test_an_unresolvable_session_zone_falls_back_to_the_deployment_zone(monkeypatch):
    monkeypatch.setattr(plug, "_warned", set(), raising=False)
    monkeypatch.setattr(plug, "Configuration",
                        lambda: {"location": {"timezone": {"code": "Asia/Tokyo"}}})
    utterances = ["nine red balloons tomorrow"]
    session = StubSession(tz="Not/AZone")
    slots = TypedSlotsTransformer().transform(utterances, {"number", "color", "date"},
                                              session)
    assert_invariant(slots, utterances)
    assert slots["number"] and slots["color"]
    assert slots["date"]
    for entry in slots["date"]:
        assert datetime.fromisoformat(entry["value"]).utcoffset() == timedelta(hours=9)


def test_an_unsupported_language_warns_once_and_never_raises(ovos_caplog, monkeypatch):
    monkeypatch.setattr(plug, "_warned", set(), raising=False)
    session = StubSession(lang="xx-XX")
    plugin = TypedSlotsTransformer()

    def warnings():
        return [r.getMessage() for r in ovos_caplog.records
                if r.levelno == logging.WARNING and "'number'" in r.getMessage()]

    plugin.transform(["nine red balloons"], {"number"}, session)
    after_first = warnings()
    assert set(after_first) == {"'number' slots are not supported in 'xx-XX', "
                                "the type will not be computed"}

    plugin.transform(["four red balloons"], {"number"}, session)
    assert warnings() == after_first  # the second call warned again about nothing

    # an unsupported language is a warning, not a failure: no error, no traceback
    assert not [r for r in ovos_caplog.records if r.levelno >= logging.ERROR]
    assert not [r for r in ovos_caplog.records if r.exc_info]


def test_an_unsupported_language_yields_no_types_at_all(monkeypatch):
    monkeypatch.setattr(plug, "_warned", set(), raising=False)
    session = StubSession(lang="xx-XX")
    slots = TypedSlotsTransformer().transform(["nine red balloons"], ALL_TYPES, session)
    # the number parser refuses the language and the other three find nothing,
    # so every type is omitted rather than mapped to an empty list
    assert slots == {}


def test_construction_omits_empty_types_without_the_validator(monkeypatch):
    # `_validated` also drops empty-list types (via spec-tools), so this
    # bypasses it to pin the omission rule in `transform` on its own.
    monkeypatch.setattr(plug.TypedSlotsTransformer, "_validated",
                        staticmethod(lambda typed_slots: typed_slots))
    monkeypatch.setitem(plug._EXTRACTORS, "number", lambda *args, **kwargs: [])
    monkeypatch.setitem(plug._EXTRACTORS, "color",
                        lambda *args, **kwargs: [plug._entry(0, 3, "red", "red")])
    slots = transform(["red"], {"number", "color"})
    assert set(slots) == {"color"}


def test_construction_returns_an_empty_map_without_the_validator(monkeypatch):
    monkeypatch.setattr(plug.TypedSlotsTransformer, "_validated",
                        staticmethod(lambda typed_slots: typed_slots))
    for slot_type in ALL_TYPES:
        monkeypatch.setitem(plug._EXTRACTORS, slot_type, lambda *args, **kwargs: [])
    assert transform(["nine red balloons"], ALL_TYPES) == {}
