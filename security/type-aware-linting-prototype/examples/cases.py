from typing import Any, Literal, LiteralString

import markupsafe as ms
from markupsafe import Markup as HTML


def template() -> LiteralString:
    return "<b>Fixed</b>"


def plain(text: str) -> str:
    return text


def cases(
    trusted: LiteralString,
    dynamic: str,
    unknown: Any,
    options: Literal["x", "y"],
    mixed: Literal["x", 1],
) -> None:
    HTML("<b>Static</b>")
    HTML("<b>" "Static</b>")  # fmt: skip
    HTML()
    HTML(object=trusted)
    ms.Markup(options)
    HTML(template())
    HTML(f"<p>{trusted}</p>")
    HTML(f"<p>{dynamic}</p>")  # warn
    HTML(unknown)  # warn
    HTML(mixed)  # warn
    HTML(plain(trusted))  # warn
    HTML(*(trusted,))  # warn
    "🐍"
    HTML(f"<p>{trusted}</p>")
    HTML(f"<p>{dynamic}</p>")  # warn once; fmt: skip
    HTML((
        f"""<p>
    {trusted}</p>"""
    ))


def shadowed(HTML: Any, dynamic: str) -> None:
    HTML(dynamic)
