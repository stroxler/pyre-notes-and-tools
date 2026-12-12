# Pysa + Pyrefly vs. OpenGrep: a Python taint-analysis pilot

**Better type information helped both precision and recall in this pilot.** On the original controls and FastAPI fixture, both tools found all labelled positive sites, but Pysa + Pyrefly reported fewer false positives. In a separate [method-dispatch control](#method-dispatch-follow-up), Pysa found two flows that OpenGrep missed when the receiver types had to be inferred. With explicit receiver annotations, both tools found both flows.

## Why the results differ

A taint analyzer tracks whether data from a **source** reaches a **sink**, often through several calls. It summarizes each function: which arguments can reach its return or a sink, and whether it can return data from a source. Receiver types help the analyzer pick the right summary for a call like `channel.relay(...)`.

- **Fewer false positives:** When the source and sink are both visible in the caller, assuming that an unknown method passes taint from its argument to its return can create a spurious flow. Resolving the method can show that it actually discards the input.
- **More true positives:** When the source or sink is *inside* the method, assuming argument-to-return propagation is not enough. Resolving the method gives the analyzer access to the summary that connects the two ends.

The generic-call controls test both effects. The FastAPI case tests something different: whether a flow into one field of a returned object is incorrectly attributed to another field.

## Results: propagation and field precision

These are counts of labelled sink sites, not vulnerabilities. Each tool gets the same single marker source and no-op recorder sink. No built-in vulnerability rules, custom propagation models, or sanitizer models are used. For these cases, reports are deduplicated by relative path and sink line.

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

The tools disagree at `inferred_drop`: both report the flow through the pass-through receiver, but OpenGrep also reports one through the dropping receiver. Its trace on the two inferred cases does not show a resolved `relay` call. When `carry` returns `T`, Pyrefly resolves `channel.relay` on a `Drop` to `Drop.relay`, whose return value does not depend on its argument. Changing only the return annotation of `carry` to `Any` makes Pysa's call graph mark `relay` unresolved. The resulting finding is tagged `obscure:unknown-callee`: Pysa falls back to treating a tainted argument as potentially flowing to the return value. Since `record(channel.relay(sample()))` has a visible sink at the call site, that conservative assumption is enough to report a flow, even though the runtime behavior hasn't changed.

### Real-code case

The fixture imports the email construction helpers from [`app/utils.py` in FastAPI's full-stack application template](https://github.com/fastapi/full-stack-fastapi-template/blob/a79cf1cd4c4b3884b24a9361844726736ae423fb/backend/app/utils.py). The synthetic marker replaces one argument at a time. A no-op sink observes only `EmailData.subject`: two arguments contribute to the subject, while three are passed only into the HTML template context. The fixture is added to a disposable copy of the backend; nothing is served, mailed, or sent to a database.

Both tools reach the two positive subjects. OpenGrep also reaches the three negative subjects; its cross-file traces show the marker flowing through `html_content` in the callee, even though the sink reads `subject`. Pysa does not report those three sites. This shows a difference in the end-to-end analyzers; it does **not** isolate type inference from other differences such as how each engine represents the fields of a returned object.

### Method-dispatch follow-up

The original controls put both source and sink in the caller. The [follow-up](method-dispatch/method_flow.py) moves one endpoint across the call boundary, with the same source/sink models:

- **Sink in method:** `recorder.publish(sample())`, where `Recorder.publish(value)` calls `record(value)` and returns `None`.
- **Source in method:** `record(reader.read())`, where `Reader.read()` takes no data argument and returns `sample()`.

| Receiver types | Pysa + Pyrefly (flows found) | OpenGrep (flows found) |
| --- | ---: | ---: |
| Inferred through `carry(value: T) -> T` | 2/2 | 0/2 |
| Explicit local annotations (`Recorder` and `Reader`) | 2/2 | 2/2 |
| Erased by changing the helper return type to `Any` | 0/2 | 0/2 |

A fallback that copies argument taint to a return value cannot reveal a sink inside an unknown method or a source returned by a method with no tainted inputs. Pyrefly infers `T = Recorder` in `carry(Recorder())` and `T = Reader` in `carry(Reader())`, so Pysa's call graph names `Recorder.publish` and `Reader.read`. With `Any`, it marks both calls unresolved. OpenGrep's cross-file traces show the method boundaries once the same types are written explicitly. The experiment shows that both engines can trace these calls when given usable receiver types; it does not show that their taint analyses are otherwise equivalent.

## Reproduce

Tested on Linux x86-64 with Python 3.14, `pyre-check` 0.10.0 (Pysa), Pyrefly 1.5.3, and OpenGrep 2.1.0. Use the pinned Python dependencies here and put the [OpenGrep 2.1.0 release binary](https://github.com/opengrep/opengrep/releases/tag/v2.1.0) on `PATH` as `opengrep`. The SHA-256 of the Linux x86-64 release binary used here is `d6a68a84c01a3d8ee933f60847decf1b4d0fd7791a26833b32b95922baf28974`.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt

git clone https://github.com/fastapi/full-stack-fastapi-template.git /tmp/fastapi-template
python run.py --fastapi-checkout /tmp/fastapi-template --output /tmp/taint-pilot-results
python run_dispatch.py --output /tmp/taint-dispatch-results  # no FastAPI checkout needed
```

`run.py` uses the pinned upstream commit, skips migration files in both analyzers, and writes raw reports and a labelled `summary.json`. The `# oracle:` comments identify the positive and negative cases. [`results.json`](results.json) records the observed outcomes by site. `run_dispatch.py` writes raw reports and a separate summary of the two method flows under each type variant; [`dispatch-results.json`](dispatch-results.json) records that run. The dispatch runner matches the same logical flows even when Pysa and OpenGrep report them at different source locations.

Pysa 0.10.0 logs a parse diagnostic for a Python 3.14 `except` clause in `app/api/deps.py`. Pyrefly's separate type check reported no errors, and Pysa still returned results for all labelled sites, which do not call into that module. Do not treat this run as a full-backend coverage check.

## What this does not establish

The labels cover one family of deliberately constructed flows in one application template, plus small controlled fixtures. They do not measure application-wide vulnerability recall, false positives from shipped security rules, or how much of the code each tool can analyze correctly. To test a claim about *finding more* real flows, use a larger set of independently labelled flows across multiple applications, match source/sink and external library models, and report both misses and false positives. The controlled comparisons support a narrower claim: **better receiver types can rule out spurious propagation and reveal real flows across a call boundary.**
