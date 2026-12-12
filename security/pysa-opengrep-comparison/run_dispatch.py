"""Compare two method-boundary flows with inferred, explicit, or erased types."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
METHODS = ("sink_in_method", "source_in_method")


def compare(project: Path, results: Path) -> dict[str, list[str]]:
    results.mkdir()
    pysa = results / "pysa"
    subprocess.run(
        ["pyre", "--log-level", "ERROR", "--noninteractive", "analyze",
         "--taint-models-path", "pysa", "--rule", "8001", "--save-results-to", str(pysa)],
        cwd=project, check=True,
    )
    og = subprocess.check_output(
        ["opengrep", "scan", "--enable-interfile", "--project-root", str(project),
         "--config", "opengrep.yml", "--json", "src"],
        cwd=project, text=True,
    )
    (results / "opengrep.json").write_text(og)
    scan = json.loads(og)
    if scan["errors"] or scan.get("skipped_rules") or "Python" not in scan.get("interfile_languages_used", []):
        raise RuntimeError("OpenGrep did not complete Python cross-file analysis")

    # Pysa anchors both findings at the caller. OpenGrep anchors the first
    # finding inside Recorder.publish and the second at the caller's sink.
    definitions = {e["define"] for e in json.loads((pysa / "errors.json").read_text())}
    paths = {e["path"] for e in scan["results"]}
    return {
        "pysa+pyrefly": [m for m in METHODS if f"method_flow.{m}" in definitions],
        "opengrep": [m for m, path in zip(METHODS, ("endpoints.py", "method_flow.py"), strict=True)
                     if f"src/{path}" in paths],
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True, help="A new output directory")
    output = cli.parse_args().output.resolve()
    output.mkdir()
    results = {}
    for variant in ("inferred", "explicit", "erased"):
        project = output / variant
        shutil.copytree(ROOT / "controls", project)
        for fixture in (ROOT / "method-dispatch").glob("*.py"):
            shutil.copy(fixture, project / "src")
        path = project / "src" / "method_flow.py"
        code = path.read_text()
        if variant == "explicit":
            code = code.replace("recorder =", "recorder: Recorder =").replace("reader =", "reader: Reader =")
        if variant == "erased":
            code = code.replace("import TypeVar", "import Any, TypeVar").replace("-> T:", "-> Any:")
        path.write_text(code)
        results[variant] = compare(project, output / f"{variant}-results")
    report = json.dumps(results, indent=2) + "\n"
    (output / "summary.json").write_text(report)
    print(report, end="")


if __name__ == "__main__":
    main()
