"""Require the scoped transport in webhook jobs, not everywhere HTTP is used."""

from pathlib import Path

import libcst as cst
from libcst.helpers import get_full_name_for_node
from libcst.metadata import MetadataWrapper, PositionProvider


class RawHttpImports(cst.CSTVisitor):
    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self) -> None:
        self.lines: list[int] = []

    def check(self, module: cst.CSTNode) -> None:
        name = get_full_name_for_node(module)
        if name is not None and name.split(".")[0] == "httpx":
            position = self.get_metadata(PositionProvider, module, None)
            if position is not None:
                self.lines.append(position.start.line)

    def visit_Import(self, node: cst.Import) -> None:
        for alias in node.names:
            self.check(alias.name)

    def visit_ImportFrom(self, node: cst.ImportFrom) -> None:
        if node.module is not None and not node.relative:
            self.check(node.module)


def lint_project(root: Path) -> list[tuple[Path, int]]:
    findings = []
    for file in sorted((root / "webhook_jobs").rglob("*.py")):
        rule = RawHttpImports()
        MetadataWrapper(cst.parse_module(file.read_bytes())).visit(rule)
        findings.extend((file.relative_to(root), line) for line in rule.lines)
    return findings


def main() -> int:
    findings = lint_project(Path(__file__).resolve().parent)
    for path, line in findings:
        print(
            f"{path}:{line}: WH001 use scoped_webhooks instead of httpx in webhook jobs"
        )
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
