"""Verify both adapters end to end on the synthetic example."""

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent


def run(*args: str | Path, cwd: Path) -> None:
    subprocess.run(args, cwd=cwd, check=True)


def verify(work: Path) -> None:
    project = work / "example"
    shutil.copytree(ROOT / "example", project)
    rule = project / "rule.yml"
    # Enable cross-file taint in the one shared rule for this OpenGrep run.
    document = yaml.safe_load(rule.read_text())
    document["rules"][0]["options"] = {"taint_interfile": True}
    rule.write_text(yaml.safe_dump(document, sort_keys=False))
    report, converted, database = (
        work / name for name in ("scan.json", "trace.jsonl", "sapp.db")
    )
    with report.open("w") as stream:
        subprocess.run(
            [
                "opengrep",
                "scan",
                "--enable-interfile",
                "--project-root",
                project,
                "--config",
                rule,
                "--json",
                "src",
            ],
            cwd=project,
            check=True,
            stdout=stream,
        )
    scan = json.loads(report.read_text())
    assert not scan["errors"] and "Python" in scan["interfile_languages_used"]
    assert {(r["path"], r["start"]["line"]) for r in scan["results"]} == {
        ("src/demo.py", 8),
        ("src/relay.py", 5),
    }
    run(
        sys.executable,
        ROOT / "traces_to_sapp.py",
        report,
        "--output",
        converted,
        cwd=project,
    )
    run(
        "sapp",
        "--repository",
        project,
        "--database-name",
        database,
        "analyze",
        converted,
        cwd=project,
    )
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM issues").fetchone() == (2,)
        assert db.execute(
            "SELECT count(*) FROM issue_instance_trace_frame_assoc"
        ).fetchone() == (4,)
        locations = set(
            db.execute("""
            SELECT messages.contents, trace_frames.callee_location
            FROM trace_frames JOIN messages ON messages.id = trace_frames.filename_id
        """)
        )
        # Cross-file frames: the source lives in demo.py; the sink lives in relay.py.
        assert any(
            file == "src/demo.py" and pos.startswith("16|") for file, pos in locations
        ), locations
        assert any(
            file == "src/relay.py" and pos.startswith("5|") for file, pos in locations
        ), locations
        print(
            f"SAPP: 2 issues, {db.execute('SELECT count(*) FROM trace_frames').fetchone()[0]} trace frames"
        )

    models, results = work / "models", work / "pysa"
    run(
        sys.executable,
        ROOT / "rules_to_pysa.py",
        rule,
        "--source-root",
        project / "src",
        "--output",
        models,
        cwd=project,
    )
    run(
        "pyre",
        "--log-level",
        "ERROR",
        "--noninteractive",
        "analyze",
        "--taint-models-path",
        models,
        "--rule",
        "8001",
        "--save-results-to",
        results,
        cwd=project,
    )
    issues = json.loads((results / "errors.json").read_text())
    assert {issue["define"] for issue in issues} == {
        "demo.positive",
        "demo.cross_file",
    }, issues
    print("Pysa: 2 findings from the converted rule; constant-input control is clean")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--output", type=Path, help="Keep the generated files in this new directory"
    )
    output = cli.parse_args().output
    if output is not None:
        output = output.resolve()
        output.mkdir()
        verify(output)
    else:
        with tempfile.TemporaryDirectory(prefix="taint-adapters-") as directory:
            verify(Path(directory))


if __name__ == "__main__":
    main()
