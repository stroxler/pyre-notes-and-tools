"""Project Semgrep/OpenGrep JSON taint traces onto SAPP's Pysa v3 format."""

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class Step:
    kind: str
    path: str
    position: dict[str, int]
    text: str


def step(kind: str, loc: dict, text: str = "") -> Step:
    start, end = loc["start"], loc["end"]
    # Source reports use one-based columns with an exclusive end; Pysa
    # uses a zero-based start. Preserve the start line for multiline spans.
    stop = end["col"] - 1 if start["line"] == end["line"] else start["col"]
    return Step(
        kind,
        loc["path"],
        {
            "line": start["line"],
            "start": start["col"] - 1,
            "end": max(stop, start["col"]),
        },
        text,
    )


def opengrep_steps(nodes: list) -> Iterator[Step]:
    for node in nodes:
        kind = node["kind"]
        here = step(kind, node["location"], node.get("content", ""))
        children = node.get("children", [])
        if kind == "source_in_call":
            yield from opengrep_steps(children)
            yield here
        else:
            yield here
            yield from opengrep_steps(children)


def semgrep_endpoint(node: list, kind: str) -> list[Step]:
    tag, payload = node
    if tag == "CliLoc":
        return [step(kind, *payload)]
    if tag == "CliCall":
        location, intermediates, inner = payload
        call = step(f"{kind}_in_call", *location)
        via = [
            step("through", item["location"], item.get("content", ""))
            for item in intermediates
        ]
        remote = semgrep_endpoint(inner, kind)
        return [*remote, *via, call] if kind == "source" else [call, *via, *remote]
    raise ValueError(f"unknown Semgrep trace tag: {tag}")


def trace_steps(trace: list | dict) -> list[Step]:
    if isinstance(trace, list):
        return list(opengrep_steps(trace))
    return [
        *semgrep_endpoint(trace["taint_source"], "source"),
        *(
            step("through", item["location"], item.get("content", ""))
            for item in trace.get("intermediate_vars", [])
        ),
        *semgrep_endpoint(trace["taint_sink"], "sink"),
    ]


def fragment(
    here: Step, direction: str, rule: str, remaining: int, target: str | None = None
) -> dict:
    leaf = {"kind": f"{rule}:{direction}", "length": remaining}
    if target is None:
        leaf["leaves"] = [{"name": f"imported:{direction}", "port": direction}]
        return {"origin": here.position, "kinds": [leaf]}
    return {
        "call": {"position": here.position, "resolves_to": [target], "port": "result"},
        "kinds": [leaf],
    }


def trace_chain(
    anchor: Step, nodes: list[Step], direction: str, rule: str, handle: str
) -> tuple[dict, list[dict]]:
    names = [
        f"imported:{handle}:{direction}:{i} {node.kind} {' '.join(node.text.split())[:75]}"
        for i, node in enumerate(nodes)
    ]
    if len(nodes) == 1 and nodes[0].path == anchor.path:
        return fragment(nodes[0], direction, rule, 0), []
    root = fragment(anchor, direction, rule, len(nodes), names[0])
    models = []
    for i, (node, name) in enumerate(zip(nodes, names, strict=True)):
        target = names[i + 1] if i + 1 < len(nodes) else None
        models.append(
            {
                "kind": "model",
                "data": {
                    "callable": name,
                    "filename": node.path,
                    "sources" if direction == "source" else "sinks": [
                        {
                            "port": "result",
                            "taint": [
                                fragment(
                                    node, direction, rule, len(nodes) - i - 1, target
                                )
                            ],
                        }
                    ],
                },
            }
        )
    return root, models


def convert(report: dict) -> Iterator[dict]:
    results = report["results"]
    codes = {
        rule: 9000 + i
        for i, rule in enumerate(sorted({f["check_id"] for f in results}), 1)
    }
    yield {"file_version": 3, "config": {}}
    for finding in results:
        rule, extra = finding["check_id"], finding["extra"]
        anchor = step("finding", finding)
        trace = extra.get("dataflow_trace")
        if not trace:
            print(
                f"skipping {rule} at {anchor.path}:{anchor.position['line']}: no dataflow trace",
                file=sys.stderr,
            )
            continue
        steps = trace_steps(trace)
        sources = [s for s in steps if s.kind == "source"]
        sinks = [s for s in steps if s.kind == "sink"]
        if len(sources) != 1 or len(sinks) != 1:
            raise ValueError(
                f"{rule}: expected a single reported source and sink, not a trace with multiple alternatives"
            )
        between = [s for s in steps if s.kind not in {"source", "sink"}]
        identity = [
            rule,
            finding["path"],
            finding["start"],
            finding["end"],
            extra.get("fingerprint"),
        ]
        handle = hashlib.sha256(
            json.dumps(identity, sort_keys=True).encode()
        ).hexdigest()[:24]
        forward, forward_models = trace_chain(
            anchor, [*reversed(between), sources[0]], "source", rule, handle
        )
        backward, backward_models = trace_chain(anchor, sinks, "sink", rule, handle)
        yield {
            "kind": "issue",
            "data": {
                "callable": f"imported:{handle}",
                "code": codes[rule],
                "filename": anchor.path,
                "message": f"[{rule}] {extra['message']}",
                "master_handle": f"imported:{handle}",
                **anchor.position,
                "callable_line": anchor.position["line"],
                "features": [],
                "traces": [
                    {"name": "forward", "roots": [forward]},
                    {"name": "backward", "roots": [backward]},
                ],
            },
        }
        yield from forward_models
        yield from backward_models


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    try:
        lines = [
            json.dumps(record)
            for record in convert(json.loads(args.report.read_text()))
        ]
        with args.output.open("x") as output:
            output.write("\n".join(lines) + "\n")
    except (TypeError, KeyError, ValueError, OSError) as exc:
        cli.exit(2, f"{cli.prog}: {exc}\n")


if __name__ == "__main__":
    main()
