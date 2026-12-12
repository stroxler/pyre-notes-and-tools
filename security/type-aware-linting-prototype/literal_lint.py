"""Two literal-string lint rules using LibCST and Pyre expression types."""

from __future__ import annotations

import argparse
import ast
import sys
from dataclasses import dataclass
from pathlib import Path
from subprocess import TimeoutExpired
from typing import TypedDict

import libcst as cst
from libcst.metadata import (
    CodePosition,
    CodeRange,
    FullRepoManager,
    MetadataWrapper,
    PositionProvider,
    QualifiedName,
    QualifiedNameProvider,
    QualifiedNameSource,
    TypeInferenceProvider,
    VisitorMetadataProvider,
)
from libcst.metadata.type_inference_provider import TypeInferenceError


class TypeFact(TypedDict):
    location: dict[str, dict[str, int]]
    annotation: str


class PyreExpressionTypes(VisitorMetadataProvider[str]):
    """Attach types to all expressions using LibCST's built-in Pyre query."""

    METADATA_DEPENDENCIES = (PositionProvider,)
    gen_cache = TypeInferenceProvider.gen_cache

    def __init__(self, cache: dict[str, list[TypeFact]]) -> None:
        super().__init__(cache)
        self.types: dict[CodeRange, set[str]] = {}
        for fact in cache["types"]:
            start, stop = (fact["location"][key] for key in ("start", "stop"))
            span = CodeRange(
                CodePosition(start["line"], start["column"]),
                CodePosition(stop["line"], stop["column"]),
            )
            self.types.setdefault(span, set()).add(fact["annotation"])

    def visit_Module(self, node: cst.Module) -> None:
        self.lines = node.code.split("\n")

    def on_visit(self, node: cst.CSTNode) -> bool:
        if isinstance(node, cst.BaseExpression):
            span = self.get_metadata(PositionProvider, node)
            # Pyre counts UTF-8 bytes; LibCST counts Unicode code points.
            byte_span = CodeRange(
                self.byte_column(span.start), self.byte_column(span.end)
            )
            types = self.types.get(byte_span)
            if types and len(types) == 1:
                self.set_metadata(node, next(iter(types)))
        return super().on_visit(node)

    def byte_column(self, position: CodePosition) -> CodePosition:
        prefix = self.lines[position.line - 1][: position.column]
        return CodePosition(position.line, len(prefix.encode("utf-8")))


def literal_string_type(annotation: str) -> bool:
    """Recognize just the string-literal fragment of Pyre's type display."""

    def is_literal(node: ast.expr) -> bool:
        if isinstance(node, ast.Subscript):
            items = (
                node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
            )
            form = ast.unparse(node.value)
            if form in {"typing.Literal", "typing_extensions.Literal"}:
                return bool(items) and all(
                    isinstance(item, ast.Constant) and isinstance(item.value, str)
                    for item in items
                )
            if form == "typing.Union":
                return bool(items) and all(map(is_literal, items))
            return False
        return ast.unparse(node) in {
            "typing.LiteralString",
            "typing_extensions.LiteralString",
        }

    try:
        return is_literal(ast.parse(annotation, mode="eval").body)
    except SyntaxError:
        return False


@dataclass(frozen=True)
class Finding:
    position: CodePosition
    message: str


class LiteralArgumentLint(cst.CSTVisitor):
    METADATA_DEPENDENCIES = (
        PositionProvider,
        QualifiedNameProvider,
        PyreExpressionTypes,
    )

    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def visit_Call(self, node: cst.Call) -> None:
        names = self.get_metadata(QualifiedNameProvider, node.func, set())
        if QualifiedName("markupsafe.Markup", QualifiedNameSource.IMPORT) in names:
            arg = first_argument(node, "object")
            if arg is not None:
                self.check_markup(node, arg)
        if QualifiedName("psycopg.sql.SQL", QualifiedNameSource.IMPORT) in names:
            arg = first_argument(node, "obj")
            if arg is not None and not arg.star:
                annotation = self.get_metadata(PyreExpressionTypes, arg.value, "")
                if annotation in {"Any", "typing.Any"}:
                    self.report(
                        node,
                        "SQL001 Any passed to psycopg.sql.SQL; expected a literal string",
                    )

    def check_markup(self, node: cst.Call, arg: cst.Arg) -> None:
        expr = arg.value
        if (
            not arg.star
            and isinstance(expr, (cst.SimpleString, cst.ConcatenatedString))
            and isinstance(expr.evaluated_value, str)
        ):
            return
        annotation = (
            self.get_metadata(PyreExpressionTypes, expr, "") if not arg.star else ""
        )
        if not literal_string_type(annotation):
            evidence = f"inferred {annotation}" if annotation else "no usable type"
            self.report(
                node,
                f"LM001 Markup input is not known to be a literal string ({evidence})",
            )

    def report(self, node: cst.Call, message: str) -> None:
        span = self.get_metadata(PositionProvider, node)
        assert isinstance(span, CodeRange)
        self.findings.append(Finding(span.start, message))


def first_argument(node: cst.Call, keyword: str) -> cst.Arg | None:
    return next(
        (
            arg
            for arg in node.args
            if arg.star or arg.keyword is None or arg.keyword.value == keyword
        ),
        None,
    )


def lint_file(root: Path, relative_path: str) -> list[Finding]:
    manager = FullRepoManager(root, [relative_path], {PyreExpressionTypes}, timeout=30)
    module = cst.parse_module((root / relative_path).read_bytes())
    rule = LiteralArgumentLint()
    MetadataWrapper(module, cache=manager.get_cache_for_path(relative_path)).visit(rule)
    return rule.findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "file", type=Path, help="Python file under the current Pyre project root"
    )
    args = parser.parse_args()
    root = Path.cwd()
    try:
        relative_path = str(args.file.resolve().relative_to(root))
        if "'" in str(root / relative_path):
            raise ValueError(
                "LibCST's Pyre query does not support single quotes in paths"
            )
        findings = lint_file(root, relative_path)
    except (
        OSError,
        ValueError,
        cst.ParserSyntaxError,
        TypeInferenceError,
        TimeoutExpired,
    ) as exc:
        print(f"literal-lint: {exc}", file=sys.stderr)
        return 2
    for finding in findings:
        pos = finding.position
        print(f"{args.file}:{pos.line}:{pos.column + 1}: {finding.message}")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
