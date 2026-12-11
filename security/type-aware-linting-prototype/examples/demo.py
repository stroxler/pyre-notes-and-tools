from typing import Any, LiteralString

from markupsafe import Markup

content = "<em>Hello, world!</em>"
fixed = Markup(f"<b>{content}</b>")  # Ruff warns; the demo does not.


def from_caller(content: str) -> Markup:
    return Markup(f"<b>{content}</b>")  # Both warn.


def from_literal(content: LiteralString) -> Markup:
    return Markup(f"<b>{content}</b>")  # Ruff warns; the demo does not.


def escaped(content: str) -> Markup:
    # Markup.format escapes the inserted value; neither tool warns.
    return Markup("<b>{}</b>").format(content)


def from_untyped_boundary(content: Any) -> Markup:
    return Markup(content)  # Both warn, even though it type checks.
