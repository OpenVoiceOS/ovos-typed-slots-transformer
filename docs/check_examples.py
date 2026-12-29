#!/usr/bin/env python3
"""Compare the README and docs/ with the source, the project file and the tests.

It reads the files as text or as a syntax tree. It imports only the standard
library. It exits 1 when it finds a difference.
"""
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


SOURCE = ast.parse(read("ovos_typed_slots_transformer/__init__.py"))
TESTS = ast.parse(read("tests/test_plug.py"))
PROJECT = tomllib.loads(read("pyproject.toml"))["project"]
README, SLOTS, RUNNING, INDEX = (read(p) for p in
                                 ("README.md", "docs/slot-types.md", "docs/running.md", "docs/index.md"))
errors, compared = [], 0


def check(label, got, want):
    global compared
    compared += 1
    if got != want:
        errors.append(f"{label}: pages say {got!r}, the code says {want!r}")


def table(page, header):
    """The body rows of the table whose first header cells are ``header``."""
    lines = page.splitlines()
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip("|").split("|")]
        if line.startswith("|") and cells[:len(header)] == header:
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                rows.append([c.strip() for c in row.strip("|").split("|")])
            return rows
    errors.append(f"no table with the header {header}")
    return []


def code(cell):
    return cell.strip("`")


def block(page, language):
    return re.findall(rf"^```{language}\n(.*?)^```", page, re.M | re.S)


def function(tree, name):
    return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)


def assigned(function_node, target):
    """The literal that ``function_node`` compares with ``target``."""
    for node in ast.walk(function_node):
        if isinstance(node, ast.Compare) and ast.unparse(node.left) == target:
            return ast.literal_eval(node.comparators[0])
    raise LookupError(f"{function_node.name}: no comparison of {target}")


def parametrize(name):
    for decorator in function(TESTS, name).decorator_list:
        if isinstance(decorator, ast.Call) and ast.unparse(decorator.func).endswith("parametrize"):
            return [tuple(eval(compile(ast.Expression(e), "row", "eval"), {"__builtins__": {}})
                          for e in row.elts) for row in decorator.args[1].elts]
    raise LookupError(f"{name}: not parametrized")


cls = next(n for n in SOURCE.body if isinstance(n, ast.ClassDef) and n.name == "TypedSlotsTransformer")
init, transform = function(cls, "__init__"), function(cls, "transform")
defaults = dict(zip([a.arg for a in init.args.args][-len(init.args.defaults):],
                    [ast.literal_eval(d) for d in init.args.defaults]))

# types and parsers
supported = next(ast.literal_eval(n.value.args[0]) for n in cls.body
                 if isinstance(n, ast.AnnAssign) and n.target.id == "supported_types")
extractors = next(n.value for n in SOURCE.body
                  if isinstance(n, ast.Assign) and n.targets[0].id == "_EXTRACTORS")
parsers = {}
for key, value in zip(extractors.keys, extractors.values):
    imported = next(n for n in ast.walk(function(SOURCE, value.id)) if isinstance(n, ast.ImportFrom))
    parsers[key.value] = imported.module.replace("_", "-")
dependencies = {re.split(r"[<>=!\[ ]", d)[0] for d in PROJECT["dependencies"]}
check("types of _EXTRACTORS", set(parsers), supported)
check("parsers in the dependencies", sorted(set(parsers.values()) - dependencies), [])
rows = table(SLOTS, ["Type", "Parser", "Value"])
check("type and parser table", {code(r[0]): code(r[1]) for r in rows}, parsers)
check("types in the coverage table", {code(r[0]) for r in table(SLOTS, ["Type", "Language data"])}, supported)
for page, name in ((INDEX, "docs/index.md"), (read("AGENTS.md"), "AGENTS.md")):
    check(f"types named in {name}", sorted(t for t in supported if f"`{t}`" not in page), [])

# configuration
keys = {n.args[0].value for n in ast.walk(cls)
        if isinstance(n, ast.Call) and ast.unparse(n.func) == "self.config.get"}
want = {"priority": defaults["priority"], "all_types": False}
check("config keys of the code", sorted(want), sorted(keys))
check("config table", {code(r[0]): json.loads(code(r[1])) for r in table(README, ["Key", "Default"])}, want)
check("config block", json.loads(block(README, "json")[0]),
      {"typed_slots_transformers": {defaults["name"]: want}})

# entry point and signatures
group = "opm.transformer.typed_slots"
entry = PROJECT["entry-points"][group]
check("entry point", entry, {defaults["name"]: f"ovos_typed_slots_transformer:{cls.name}"})
for text in (group, f"`{defaults['name']}`", f"ovos_typed_slots_transformer.{cls.name}"):
    check(f"docs/running.md names {text}", text in RUNNING, True)
arguments = ", ".join(f"{k}={json.dumps(v) if v is not None else None}" for k, v in defaults.items())
parameters = ", ".join(a.arg for a in transform.args.args[1:])
check("signatures", block(RUNNING, "python")[0].splitlines(),
      [f"{cls.name}({arguments})", f"{cls.name}.transform({parameters})"])


# log messages
def message(node):
    if isinstance(node, ast.Constant):
        return node.value
    return "".join(v.value if isinstance(v, ast.Constant) else "<>" for v in node.values)


logged = set()
for node in ast.walk(SOURCE):
    if isinstance(node, ast.Call):
        called = ast.unparse(node.func)
        if called == "_warn_once" and node.args:
            logged.add(("warning", message(node.args[1])))
        elif called in ("LOG.exception", "LOG.error"):
            logged.add(("error", message(node.args[0])))
check("log message table",
      sorted((r[0], re.sub(r"<[a-z]+>", "<>", code(r[1]))) for r in table(RUNNING, ["Level", "Message"])),
      sorted(logged))

# examples that the tests assert
numbers = {(lang, utterance): expected for lang, utterance, expected
           in parametrize("test_each_number_in_the_utterance_is_one_entry")}
for lang, utterance, entries in table(SLOTS, ["Language", "Utterance", "Entries"]):
    found = [(s, ast.literal_eval(v)) for s, v in re.findall(r"`([^`]+)` → `([^`]+)`", entries)]
    check(f"number row {utterance!r}", found, numbers.get((lang, utterance)))

utterance = "vinte e um e vinte"
start, gold = 0, []
for surface, value in numbers[("pt-PT", utterance)]:
    start = utterance.index(surface, start)
    gold.append({"span": [start, start + len(surface)], "surface": surface, "value": value})
    start += len(surface)
check("number map", json.loads(block(SLOTS, "json")[0]), {"number": gold})

dates = {(lang, text): (text, value) for lang, text, value
         in parametrize("test_a_spoken_date_is_one_entry_with_its_own_value")}
weekend = function(TESTS, "test_a_weekend_is_its_saturday_and_a_count_is_no_date")
text = next(ast.literal_eval(n.value) for n in weekend.body
            if isinstance(n, ast.Assign) and n.targets[0].id == "utterance")
slot = assigned(weekend, "slots['date']")[0]
dates[("en-US", text)] = (slot["surface"], slot["value"])
dates.update({(lang, text): (surface, value) for said, lang, text, surface, value
              in parametrize("test_a_part_of_the_day_is_its_middle")
              if (said, lang, text) == ("13:04", "en-US", "remind me tonight")})
date_rows = table(SLOTS, ["Language", "Utterance", "`surface`", "`value`"])
check("date rows", len(date_rows), len(dates))
for lang, text, surface, value in date_rows:
    surface = text if surface == "the whole utterance" else code(surface)
    check(f"date row {text!r}", (surface, code(value)), dates.get((lang, text)))

languages = []
for name in ("test_language_entries_carry_code_and_autonym", "test_language_name_is_the_primary_subtag_autonym"):
    node = function(TESTS, name)
    said = next(ast.literal_eval(n.value) for n in node.body
                if isinstance(n, ast.Assign) and n.targets[0].id == "utterances")[0]
    languages.append((said, assigned(node, "slots['language']")))
check("language rows",
      [(r[1], code(r[2]), code(r[3]), code(r[4]))
       for r in table(SLOTS, ["Language", "Utterance", "`surface`", "`code`"])],
      [(said, e[0]["surface"], e[0]["value"]["code"], e[0]["value"]["name"]) for said, e in languages])
said, entries = languages[0]
check("README utterance", f'["{said}"]' in block(README, "python")[0], True)
check("README output", ast.literal_eval(block(README, "text")[0].strip()), {"language": entries})

for error in errors:
    print(error)
print(f"compared: {compared}, differences: {len(errors)}")
sys.exit(1 if errors else 0)
