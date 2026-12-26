# ovos-typed-slots-transformer
<!-- agent-hint
covers: what the plugin computes, how to install and configure it, one Python example
source: ovos_typed_slots_transformer/__init__.py, pyproject.toml, tests/test_plug.py
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

This [OpenVoiceOS](https://github.com/OpenVoiceOS) plugin finds typed values in an utterance: numbers, dates, durations, colors and language names. For each value it gives the position, the text and a normalized form. A skill then reads a date as a timestamp and does not parse the text itself.

The plugin is a typed-slots transformer (OVOS-TRANSFORM-1 §3.7). `ovos-core` runs it after the utterance and metadata transformers and before intent matching.

## Install

```bash
uv pip install --prerelease=allow ovos-typed-slots-transformer
```

Every release of this plugin is a prerelease, and it needs prereleases of its parsers.

Install it in the environment that runs `ovos-core`, then restart `ovos-core`. The typed-slots stage needs `ovos-core` 3.3.0a1 or later. The `plugins` extra of `ovos-core` 3.4.0a1 and later includes this plugin.

## Configuration

`ovos-core` loads the plugin only when `mycroft.conf` names it. The default configuration of `ovos-config` 3.5.0a1 and later names it.

```json
{
  "typed_slots_transformers": {
    "ovos-typed-slots-transformer": {
      "priority": 50,
      "all_types": false
    }
  }
}
```

| Key | Default | Effect |
|---|---|---|
| `priority` | `50` | Without an `order` list, `ovos-core` runs the typed-slots plugin that has the lowest number |
| `all_types` | `false` | `true` computes every supported type, also a type that no intent declares |

## Example

```python
from ovos_spec_tools import Session
from ovos_typed_slots_transformer import TypedSlotsTransformer

plugin = TypedSlotsTransformer(config={"all_types": False})
slots = plugin.transform(["speak in German please"], {"language"}, Session(lang="en-US"))
print(slots)
```

Output:

```text
{'language': [{'span': [9, 15], 'surface': 'German', 'value': {'code': 'de', 'name': 'Deutsch'}}]}
```

## Documentation

| Page | What you get there |
|---|---|
| [Slot types](docs/slot-types.md) | What each type matches, its value, the language coverage and the limits |
| [Running the plugin](docs/running.md) | The flow in `ovos-core`, the time zone, the log messages and the use from Python |
| [OVOS technical manual: Transformer Plugins](https://openvoiceos.github.io/beta-technical-manual/transformer-plugins/) | The typed-slots stage among the other transformer stages |

## License

[Apache-2.0](LICENSE)
