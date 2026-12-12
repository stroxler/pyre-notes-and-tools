"""Compile a small, explicit subset of Python taint rules into Pysa models."""

import argparse
import ast
import json
import re
from collections import defaultdict
from pathlib import Path

import yaml

IDENT = r"[A-Za-z_][A-Za-z_0-9]*"
QUALIFIED = rf"(?:{IDENT}\.)+{IDENT}"
SOURCE = re.compile(rf"({QUALIFIED})\(\)")
SINK = re.compile(rf"({QUALIFIED})\((\$[A-Z][A-Z_0-9]*)\)")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parameter(root: Path, name: str, arity: int) -> str:
    *module, function = name.split(".")
    file = (root.joinpath(*module)).with_suffix(".py")
    definitions = [
        node
        for node in ast.parse(file.read_text()).body
        if isinstance(node, ast.FunctionDef) and node.name == function
    ]
    require(len(definitions) == 1, f"expected one top-level definition for {name}")
    fn = definitions[0]
    args = fn.args
    require(
        len(args.args) == arity
        and not any(
            (
                args.posonlyargs,
                args.vararg,
                args.kwarg,
                args.kwonlyargs,
                args.defaults,
                fn.decorator_list,
            )
        ),
        f"{name} must be undecorated with {arity} required positional-or-keyword parameters",
    )
    return args.args[0].arg if arity else ""


def compile_rules(document: dict, root: Path) -> tuple[str, dict]:
    require(
        isinstance(document, dict) and set(document) == {"rules"},
        "expected a rules document",
    )
    rules = document["rules"]
    require(isinstance(rules, list) and bool(rules), "expected a nonempty rule list")
    returns = defaultdict(list)
    parameters = defaultdict(list)
    output = {"sources": [], "sinks": [], "rules": []}
    identifiers: set[str] = set()
    for index, rule in enumerate(rules, 1):
        prefix = f"rule #{index}: "
        require(isinstance(rule, dict), prefix + "expected a mapping")
        try:
            keys = {
                "id",
                "message",
                "severity",
                "languages",
                "mode",
                "pattern-sources",
                "pattern-sinks",
            }
            require(set(rule) - {"options"} == keys, "unsupported or missing rule keys")
            require(
                rule.get("options") in (None, {"taint_interfile": True}),
                "unsupported options",
            )
            require(
                rule["languages"] == ["python"] and rule["mode"] == "taint",
                "expected Python taint mode",
            )
            rule_id = rule["id"]
            require(
                isinstance(rule_id, str)
                and bool(rule_id)
                and rule_id not in identifiers,
                "missing or duplicate rule id",
            )
            require(isinstance(rule["message"], str), "expected a string message")
            identifiers.add(rule_id)
            sources, sinks = rule["pattern-sources"], rule["pattern-sinks"]
            require(
                isinstance(sources, list) and len(sources) == 1, "expected one source"
            )
            require(isinstance(sinks, list) and len(sinks) == 1, "expected one sink")
            source, sink = sources[0], sinks[0]
            require(
                set(source) == {"pattern", "exact"} and source["exact"] is True,
                "expected an exact call source",
            )
            require(
                set(sink) == {"patterns", "exact"} and sink["exact"] is True,
                "expected an exact focused call sink",
            )
            patterns = sink["patterns"]
            require(
                isinstance(patterns, list) and len(patterns) == 2,
                "expected a sink call and focus",
            )
            require(
                set(patterns[0]) == {"pattern"}
                and set(patterns[1]) == {"focus-metavariable"},
                "unsupported sink clauses",
            )
            source_match = SOURCE.fullmatch(source["pattern"])
            sink_match = SINK.fullmatch(patterns[0]["pattern"])
            require(source_match is not None, "expected module.source()")
            require(sink_match is not None, "expected module.sink($ARG)")
            source_name = source_match.group(1)
            sink_name, metavariable = sink_match.groups()
            require(
                metavariable == patterns[1]["focus-metavariable"],
                "focus must select the sink argument",
            )
            parameter(root, source_name, 0)
            sink_arg = parameter(root, sink_name, 1)
        except (ValueError, TypeError, KeyError, OSError, SyntaxError) as exc:
            raise ValueError(prefix + str(exc)) from exc

        source_kind, sink_kind = f"ImportedSource{index}", f"ImportedSink{index}"
        returns[source_name].append(source_kind)
        parameters[(sink_name, sink_arg)].append(sink_kind)
        output["sources"].append({"name": source_kind})
        output["sinks"].append({"name": sink_kind})
        output["rules"].append(
            {
                "name": rule_id,
                "code": 8000 + index,
                "sources": [source_kind],
                "sinks": [sink_kind],
                "message_format": rule["message"],
            }
        )

    lines = [
        f"def {name}() -> TaintSource[{', '.join(kinds)}]: ..."
        for name, kinds in sorted(returns.items())
    ]
    lines += [
        f"def {name}({arg}: TaintSink[{', '.join(kinds)}]): ..."
        for (name, arg), kinds in sorted(parameters.items())
    ]
    return "\n".join(lines) + "\n", output


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("rule", type=Path)
    cli.add_argument("--source-root", type=Path, required=True)
    cli.add_argument(
        "--output", type=Path, required=True, help="New directory for generated models"
    )
    args = cli.parse_args()
    try:
        models, config = compile_rules(
            yaml.safe_load(args.rule.read_text()), args.source_root
        )
        args.output.mkdir()
        (args.output / "imported.pysa").write_text(models)
        (args.output / "taint.config").write_text(json.dumps(config, indent=2) + "\n")
    except (ValueError, OSError, yaml.YAMLError) as exc:
        cli.exit(2, f"{cli.prog}: {exc}\n")


if __name__ == "__main__":
    main()
