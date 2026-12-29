# Running the plugin
<!-- agent-hint
covers: the flow in ovos-core, plugin selection, time zone, log messages and use from Python
source: ovos_typed_slots_transformer/__init__.py, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: slot-types.md
-->

This page says how `ovos-core` uses the plugin, what the plugin reads from the session and what it logs.

## Flow

```mermaid
flowchart TD
    A[Candidate utterances] --> B[Utterance and metadata transformers]
    B --> C[Typed-slots transformer]
    C --> D[Intent matching]
    D --> E[Skill handler]
```

1. `ovos-core` collects the slot types that the registered intents declare. An intent template declares a type as `{type:name}`, for example `{date:when}`.
2. `ovos-core` calls `transform(utterances, declared_types, session)`.
3. The plugin computes the declared types that it supports. With `all_types` set to `true`, it computes all five types.
4. `ovos-core` puts the map in `message.data["typed_slots"]`. The map replaces one that a producer put there.

A skill reads the value of a slot with `self.typed_slot(message, "when")` from `ovos-workshop` 9.7.0a1 or later. See [Typed slots](https://openvoiceos.github.io/beta-technical-manual/intents-padatious/#typed-slots) in the technical manual.

## Selection

`ovos-core` runs one typed-slots plugin. With an `order` list in `typed_slots_transformers`, it takes the first loaded plugin of that list. Without the list, it takes the plugin with the lowest `priority` number.

Set `"active": false` in the section of a plugin to stop its load.

## Time zone

A `date` value needs a current time and a time zone. The plugin takes the first zone that it can use:

1. `location.tz` of the session.
2. `location.timezone.code` in `mycroft.conf`.
3. The local zone of the host.

## Log messages

A failure of one type does not stop the other types.

| Level | Message | Cause |
|---|---|---|
| warning | `session location.tz '<tz>' is not a known timezone, using the deployment zone` | The session names an unknown zone |
| warning | `configured location.timezone.code '<code>' is not a known timezone, using local time` | `mycroft.conf` names an unknown zone |
| warning | `no parser installed for '<type>' slots, the type will not be computed` | The parser package does not import |
| warning | `'<type>' slots are not supported in '<lang>', the type will not be computed` | The parser raises `NotImplementedError` or `ValueError` |
| error | `'<type>' extraction failed, dropping the type` | The parser raises a different error. The log has the traceback |
| error | `dropping malformed '<type>' slots: <error>` | The entries do not agree with OVOS-INTENT-1 §5.6 |

Each warning shows one time for each value in a process.

## Use from Python

The class is `ovos_typed_slots_transformer.TypedSlotsTransformer`. Its entry point is `ovos-typed-slots-transformer`, in the group `opm.transformer.typed_slots`.

```python
TypedSlotsTransformer(name="ovos-typed-slots-transformer", priority=50, config=None)
TypedSlotsTransformer.transform(utterances, declared_types, session)
```

- `utterances` is a list of strings.
- `declared_types` is a set of type names. The plugin ignores a name that it does not support.
- `session` needs the attributes `lang` and `location`.
- `supported_types` is the set of the five types.

Without a `config` argument, the plugin reads its section of `mycroft.conf`.

To load the plugin through the plugin manager:

```python
from ovos_plugin_manager.typed_slots_transformers import find_typed_slots_transformer_plugins

plugin = find_typed_slots_transformer_plugins()["ovos-typed-slots-transformer"]()
```

---
[← Prev](slot-types.md) · [Home](index.md)
