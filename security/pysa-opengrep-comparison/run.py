"""Run a marker-flow benchmark without importing or launching the application."""

import argparse
import io
import json
import re
import shutil
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FASTAPI_REV = "a79cf1cd4c4b3884b24a9361844726736ae423fb"
LABEL = re.compile(r"# oracle: ([+-]) ([\w-]+)$")


def run(project: Path, output: Path, target: str, oracle: Path) -> dict:
    output.mkdir()
    pysa = output / "pysa"
    subprocess.run(
        [
            "pyre",
            "--log-level",
            "ERROR",
            "--noninteractive",
            "analyze",
            "--taint-models-path",
            "pysa",
            "--rule",
            "8001",
            "--show-type-errors",
            "--save-results-to",
            str(pysa),
        ],
        cwd=project,
        check=True,
    )
    og = output / "opengrep.json"
    with og.open("w") as stream:
        subprocess.run(
            [
                "opengrep",
                "scan",
                "--enable-interfile",
                "--exclude",
                "alembic",
                "--project-root",
                str(project),
                "--config",
                "opengrep.yml",
                "--json",
                target,
            ],
            cwd=project,
            check=True,
            stdout=stream,
        )

    og_result = json.loads(og.read_text())
    if og_result["errors"] or og_result.get("skipped_rules"):
        raise RuntimeError(f"OpenGrep did not complete the scan: {og_result['errors']}")
    if "Python" not in og_result.get("interfile_languages_used", []):
        raise RuntimeError("OpenGrep did not use cross-file analysis for Python")
    finding_sites = {
        "pysa+pyrefly": {
            (f["path"], f["line"])
            for f in json.loads((pysa / "errors.json").read_text())
        },
        "opengrep": {(f["path"], f["start"]["line"]) for f in og_result["results"]},
    }
    labels = {}
    for line, text in enumerate((project / oracle).read_text().splitlines(), 1):
        if (match := LABEL.search(text)) is not None:
            labels[(str(oracle), line)] = match.groups()
    report = {}
    for tool, hits in finding_sites.items():
        if extra := hits - labels.keys():
            raise RuntimeError(f"{tool} reported unlabelled sites: {sorted(extra)}")
        report[tool] = {key: [] for key in ("TP", "FP", "FN", "TN")}
        for site, (expected, name) in labels.items():
            hit = site in hits
            category = ("T" if hit == (expected == "+") else "F") + (
                "P" if hit else "N"
            )
            report[tool][category].append(name)
    return report


def stage_fastapi(checkout: Path, destination: Path) -> Path:
    tree = subprocess.check_output(
        ["git", "-C", str(checkout), "archive", FASTAPI_REV, "backend/app"],
    )
    destination.mkdir()
    with tarfile.open(fileobj=io.BytesIO(tree)) as archive:
        archive.extractall(destination, filter="data")
    backend = destination / "backend"
    shutil.copytree(ROOT / "fastapi", backend, dirs_exist_ok=True)
    return backend


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fastapi-checkout", required=True, type=Path)
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="New directory for worktrees and raw results",
    )
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir()

    typed = output / "typed"
    erased = output / "erased"
    shutil.copytree(ROOT / "controls", typed)
    shutil.copytree(typed, erased)
    controls = Path("src/controls.py")
    erased_source = erased / controls
    source = erased_source.read_text()
    signature = "carry(value: T) -> T"
    if source.count(signature) != 1:
        raise RuntimeError(
            "Could not locate the annotation for the type-erasure control"
        )
    erased_source.write_text(
        source.replace("import TypeVar", "import Any, TypeVar").replace(
            signature, "carry(value: T) -> Any"
        )
    )

    app = stage_fastapi(args.fastapi_checkout.resolve(), output / "upstream")
    report = {
        "typed": run(typed, output / "typed-results", "src", controls),
        "erased": run(erased, output / "erased-results", "src", controls),
        "fastapi": run(
            app, output / "fastapi-results", "app", Path("app/benchmark_subjects.py")
        ),
    }
    summary = json.dumps(report, indent=2)
    (output / "summary.json").write_text(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main()
