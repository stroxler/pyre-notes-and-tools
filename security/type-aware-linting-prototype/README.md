# Two type-aware lints for literal strings

These rules show two things a linter can do with inferred types: remove a warning that syntax alone can't rule out, and add a warning where a gradual type checker deliberately stays silent.

## LM001: Use types to reduce lint noise

[Ruff S704](https://docs.astral.sh/ruff/rules/unsafe-markup-use/) flags nonliteral arguments to `markupsafe.Markup`, which marks its input as HTML without escaping it. [`examples/demo.py`](examples/demo.py) passes the same f-string to `Markup` in three contexts:

| Interpolated value | Ruff S704 | LM001 |
| --- | --- | --- |
| Name assigned a fixed string | Warns | No warning |
| Caller parameter typed `str` | Warns | Warns |
| Caller parameter typed `LiteralString` | Warns | No warning |

Both rules also flag `Markup(content)` when `content` is `Any`. MarkupSafe 3.0.4 types the constructor input as `Any`, so Pyre accepts all these calls. `Markup("<b>{}</b>").format(content)` escapes the inserted string; neither lint warns on that example. **`LiteralString` is not an HTML sanitizer.** Hard-coded markup can still do harmful things; this lint asks only whether its input comes from string literals.

## SQL001: Enforce a stricter rule at one boundary

[Psycopg 3's `sql.SQL`](https://www.psycopg.org/psycopg3/docs/api/sql.html#psycopg.sql.SQL) takes a `LiteralString`. [`examples/sql_demo.py`](examples/sql_demo.py) passes a fixed query, a `LiteralString` argument, a `str`, and an `Any` to it.

| `sql.SQL` argument | Pyre type checker | SQL001 |
| --- | --- | --- |
| String literal or `LiteralString` | Accepts | No warning |
| `str` | Rejects | No warning: the type checker already covers this |
| `Any` | Accepts | Warns: `Any` is not evidence of literal provenance |

No database is needed. SQL001 checks the type of the argument at this call; it does not track `Any` through casts or annotated boundaries. It does not warn on missing types or unpacked arguments. Run it **alongside**, not instead of, the type checker.

## Run it

Tested on Linux with Python 3.12 and the public packages in `requirements.txt`. No Watchman, database, or internal service is needed.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt

ruff check --isolated --select S704 --output-format concise examples/demo.py
pyre --log-level ERROR --noninteractive check

pyre --log-level ERROR --noninteractive start --no-watchman
python literal_lint.py examples/demo.py
python literal_lint.py examples/sql_demo.py
pyre --log-level ERROR --noninteractive stop

python -m unittest -v
```

Ruff reports four Markup calls. Pyre reports only `SQL(str)` at `examples/sql_demo.py:9`. The two demo lint runs report:

```text
examples/demo.py:10:12: LM001 Markup input is not known to be a literal string (inferred str)
examples/demo.py:23:12: LM001 Markup input is not known to be a literal string (inferred typing.Any)
examples/sql_demo.py:10:5: SQL001 Any passed to psycopg.sql.SQL; expected a literal string
```

These findings are intentional: the check and lint commands exit `1` when they report them. Run from the included Pyre project root. If you edit the examples, restart the no-Watchman server before linting again so it doesn't return stale types. The tests start their own fresh server on a temporary copy of the examples.

## How it works

LibCST resolves the callee's import name (including import aliases). A small metadata adapter reuses LibCST's Pyre `types(...)` query, but attaches results to *all* expressions, not just names, attributes, and calls. Exact source ranges let LM001 ask for the type of the **whole f-string**, rather than trying to infer it from its interpolations. LM001 accepts literal syntax, `LiteralString`, string-only `Literal[...]`, and unions made up of those types; it keeps the warning without usable type information. SQL001 reports only when the whole argument is inferred as `Any`.

This is a proof of concept. It does not implement Ruff's configurable sinks or exceptions, resolve dynamic aliases or re-exports, bind `*args`/`**kwargs`, or perform taint analysis. Type errors, ignored errors, and casts can undermine the inferred types.

## Proposal blurb

Type information can make a linter both quieter and stricter. Two calls to `Markup(f"<b>{content}</b>")` look identical to a syntax-only linter; inferred types let us keep the warning for an arbitrary `str` and drop it when `content` comes from a fixed string. At a SQL boundary, gradual typing does the opposite: it rejects `str` but accepts `Any` even when the API asks for `LiteralString`. A targeted lint catches that call without changing how `Any` works in the rest of the codebase. The prototype uses LibCST and Pyre; the rule logic is separate from where the inferred types come from.
