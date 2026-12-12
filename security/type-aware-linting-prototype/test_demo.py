import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYRE = ["pyre", "--log-level", "ERROR", "--noninteractive"]


class DemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.project = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        shutil.copy(ROOT / ".pyre_configuration", cls.project)
        shutil.copytree(ROOT / "examples", cls.project / "examples")
        subprocess.run([*PYRE, "start", "--no-watchman"], cwd=cls.project, check=True)
        cls.addClassCleanup(
            subprocess.run, [*PYRE, "stop"], cwd=cls.project, check=True
        )

    def lint(self, example: str) -> list[str]:
        result = subprocess.run(
            [sys.executable, str(ROOT / "literal_lint.py"), f"examples/{example}"],
            check=False,
            cwd=self.project,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout.splitlines()

    def test_same_fstring_different_types(self) -> None:
        ruff = subprocess.run(
            [
                "ruff",
                "check",
                "--isolated",
                "--select",
                "S704",
                "--output-format",
                "json",
                "examples/demo.py",
            ],
            check=False,
            cwd=self.project,
            capture_output=True,
            text=True,
        )
        self.assertEqual(ruff.returncode, 1, ruff.stderr)
        self.assertEqual(
            [item["location"]["row"] for item in json.loads(ruff.stdout)],
            [6, 10, 14, 23],
        )
        self.assertEqual(
            self.lint("demo.py"),
            [
                "examples/demo.py:10:12: LM001 Markup input is not known to be a literal string (inferred str)",
                "examples/demo.py:23:12: LM001 Markup input is not known to be a literal string (inferred typing.Any)",
            ],
        )

    def test_imports_types_and_exact_expression_ranges(self) -> None:
        findings = self.lint("cases.py")
        lines = (self.project / "examples" / "cases.py").read_text().splitlines()
        self.assertEqual(
            [int(finding.split(":")[1]) for finding in findings],
            [i for i, line in enumerate(lines, 1) if "# warn" in line],
        )
        # The two calls after the astral character differ only by their interpolation.
        self.assertTrue(findings[-1].endswith("(inferred str)"), findings[-1])
        self.assertIn("(inferred typing.Any)", findings[1])
        self.assertIn("(no usable type)", findings[-2])

    def test_sql_lint_and_gradual_typing_report_different_calls(self) -> None:
        pyre = subprocess.run(
            [*PYRE, "--output=json", "check"],
            check=False,
            cwd=self.project,
            capture_output=True,
            text=True,
        )
        self.assertEqual(pyre.returncode, 1, pyre.stderr)
        # In the entire project, Pyre reports SQL(str) but not SQL(Any) or any Markup call.
        self.assertEqual(
            [
                (error["path"], error["line"], error["code"])
                for error in json.loads(pyre.stdout)
            ],
            [("examples/sql_demo.py", 9, 62)],
        )
        self.assertEqual(
            self.lint("sql_demo.py"),
            [
                "examples/sql_demo.py:10:5: SQL001 Any passed to psycopg.sql.SQL; expected a literal string"
            ],
        )
