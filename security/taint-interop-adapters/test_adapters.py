import copy
import json
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from rules_to_pysa import compile_rules
from traces_to_sapp import convert

ROOT = Path(__file__).resolve().parent


class RuleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rule = yaml.safe_load((ROOT / "example/rule.yml").read_text())
        self.source = ROOT / "example/src"

    def test_python_call_rule(self) -> None:
        models, config = compile_rules(self.rule, self.source)
        self.assertIn("markers.sample() -> TaintSource[ImportedSource1]", models)
        self.assertIn("markers.record(value: TaintSink[ImportedSink1])", models)
        self.assertEqual(config["rules"][0]["name"], "synthetic-marker")

    def test_does_not_silently_ignore_unsupported_semantics(self) -> None:
        for key, value in [
            ("pattern-sanitizers", [{"pattern": "clean(...)"}]),
            ("options", {"taint_assume_safe_functions": True}),
        ]:
            with self.subTest(key=key):
                unsupported = copy.deepcopy(self.rule)
                unsupported["rules"][0][key] = value
                with self.assertRaises(ValueError):
                    compile_rules(unsupported, self.source)


class SemgrepSchemaTest(unittest.TestCase):
    def test_published_trace_shape(self) -> None:
        # This fixture is authored against semgrep_output_v1, not captured
        # from a scanner build that emits traces in JSON.
        def loc(path: str, line: int) -> dict:
            return {
                "path": path,
                "start": {"line": line, "col": 4, "offset": 0},
                "end": {"line": line, "col": 8, "offset": 4},
            }

        sink = loc("src/demo.py", 8)
        report = {
            "results": [
                {
                    "check_id": "marker",
                    **sink,
                    "extra": {
                        "message": "marker reaches recorder",
                        "dataflow_trace": {
                            "taint_source": [
                                "CliCall",
                                [
                                    [loc("src/demo.py", 6), "relay()"],
                                    [],
                                    ["CliLoc", [loc("src/relay.py", 3), "sample()"]],
                                ],
                            ],
                            "intermediate_vars": [
                                {"location": loc("src/demo.py", 7), "content": "alias"}
                            ],
                            "taint_sink": ["CliLoc", [sink, "alias"]],
                        },
                    },
                }
            ]
        }
        records = list(convert(report))
        header, issue, *models = records
        self.assertEqual(header["file_version"], 3)
        self.assertEqual(issue["data"]["line"], 8)
        self.assertEqual(
            [model["data"]["filename"] for model in models],
            ["src/demo.py", "src/demo.py", "src/relay.py"],
        )
        self.assertEqual(
            models[-1]["data"]["sources"][0]["taint"][0]["origin"]["line"], 3
        )
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "example.db"
            trace = Path(directory) / "semgrep.jsonl"
            trace.write_text("\n".join(map(json.dumps, records)) + "\n")
            run = subprocess.run(
                [
                    "sapp",
                    "--repository",
                    ROOT / "example",
                    "--database-name",
                    database,
                    "analyze",
                    trace,
                ],
                capture_output=True,
                check=False,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            with sqlite3.connect(database) as db:
                self.assertEqual(
                    db.execute("SELECT count(*) FROM issues").fetchone(), (1,)
                )
                self.assertEqual(
                    db.execute("SELECT count(*) FROM trace_frames").fetchone(), (5,)
                )


if __name__ == "__main__":
    unittest.main()
