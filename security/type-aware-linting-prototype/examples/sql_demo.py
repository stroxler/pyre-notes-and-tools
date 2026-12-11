from typing import Any, LiteralString

from psycopg import sql


def build_query(template: LiteralString, dynamic: str, untyped: Any) -> None:
    sql.SQL("SELECT 1")  # Neither reports a problem.
    sql.SQL(template)  # Neither reports a problem.
    sql.SQL(dynamic)  # Type checker rejects str.
    sql.SQL(obj=untyped)  # Type checker accepts Any; the lint rejects it.
