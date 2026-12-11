# Pysa + Pyrefly vs. OpenGrep: a Python taint-analysis pilot

**More precise, not more flows in this sample.** Both tools found every planted positive case with cross-file analysis enabled. Pysa + Pyrefly reported fewer false positives: one fewer on the eight typed controls and three fewer on five marker flows through a real FastAPI application template. Replacing one generic return annotation with `Any` made Pysa + Pyrefly report the same false positive as OpenGrep on the controls.

## Results

These are counts of labelled sink sites, not vulnerabilities. Each tool gets the same single marker source and no-op recorder sink. No built-in vulnerability rules, custom propagation models, or sanitizer models are used. Reports are deduplicated by relative path and sink line.

| Cases | Analyzer | True positives | False positives | False negatives | True negatives |
| --- | --- | ---: | ---: | ---: | ---: |
| Typed controls | Pysa + Pyrefly | 5 | 0 | 0 | 3 |
| Typed controls | OpenGrep | 5 | 1 | 0 | 2 |
| Same controls, one return annotation erased | Pysa + Pyrefly | 5 | 1 | 0 | 2 |
| Same controls, one return annotation erased | OpenGrep | 5 | 1 | 0 | 2 |
| FastAPI template | Pysa + Pyrefly | 2 | 0 | 0 | 3 |
| FastAPI template | OpenGrep | 2 | 3 | 0 | 0 |

### Where types helped

[`controls/src/controls.py`](controls/src/controls.py) tests direct flow, same-file and cross-file calls, two explicitly annotated receiver types, and the same receivers inferred through a generic identity function. `PassThrough.relay` returns the input; `Drop.relay` ignores it. OpenGrep 2.1.0 correctly distinguishes the annotated receivers and traces calls across files with [`--enable-interfile`](https://www.opengrep.dev/docs/flags/enable-interfile.html) and `taint_interfile: true`. It is **not** just an intraprocedural syntax matcher.

The tools disagree at `inferred_drop`: both report the flow through the pass-through receiver, but OpenGrep also reports one through the dropping receiver. Its trace on the two inferred cases does not show a resolved `relay` call. Pyrefly infers `PassThrough` and `Drop` separately when the generic helper returns `T`. Changing only its return annotation from `T` to `Any` leaves runtime behavior unchanged but makes Pysa flag `inferred_drop` too. That is evidence that inferred types improve this particular taint result, not a claim about everything either backend can infer.

### Real-code case

The fixture imports the email construction helpers from [`app/utils.py` in FastAPI's full-stack application template](https://github.com/fastapi/full-stack-fastapi-template/blob/a79cf1cd4c4b3884b24a9361844726736ae423fb/backend/app/utils.py). The synthetic marker replaces one argument at a time. A no-op sink observes only `EmailData.subject`: two arguments contribute to the subject, while three are passed only into the HTML template context. The fixture is added to a disposable copy of the backend; nothing is served, mailed, or sent to a database.

Both tools reach the two positive subjects. OpenGrep also reaches the three negative subjects; its cross-file traces show the marker flowing through `html_content` in the callee, even though the sink reads `subject`. Pysa does not report those three sites. This shows a difference in the end-to-end analyzers; it does **not** isolate type inference from other differences such as how each engine represents the fields of a returned object.

## Reproduce

Tested on Linux x86-64 with Python 3.14, `pyre-check` 0.10.0 (Pysa), Pyrefly 1.5.3, and OpenGrep 2.1.0. Use the pinned Python dependencies here and put the [OpenGrep 2.1.0 release binary](https://github.com/opengrep/opengrep/releases/tag/v2.1.0) on `PATH` as `opengrep`. The SHA-256 of the Linux x86-64 release binary used here is `d6a68a84c01a3d8ee933f60847decf1b4d0fd7791a26833b32b95922baf28974`.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt

git clone https://github.com/fastapi/full-stack-fastapi-template.git /tmp/fastapi-template
python run.py --fastapi-checkout /tmp/fastapi-template --output /tmp/taint-pilot-results
```

The runner uses the pinned upstream commit whether or not it is checked out, skips migration files in both analyzers, and writes raw reports and a labelled `summary.json` to a new directory. The `# oracle:` comments identify each positive or negative case. [`results.json`](results.json) gives the observed outcomes by site.

Pysa 0.10.0 logs a parse diagnostic for a Python 3.14 `except` clause in `app/api/deps.py`. Pyrefly's separate type check reported no errors, and Pysa still returned results for all labelled sites, which do not call into that module. Do not treat this run as a full-backend coverage check.

## What this does not establish

The labels cover one family of deliberately constructed flows in one application template, plus a small controlled fixture. They do not measure application-wide vulnerability recall, false positives from shipped security rules, or how much of the code each tool can analyze correctly. To test a claim about *finding more* real flows, use a larger set of independently labelled flows across multiple applications, match source/sink and external library models, and report both misses and false positives. The controlled type-erasure comparison is the stronger evidence for the narrower claim: **better type information can make an interprocedural taint result more precise.**
