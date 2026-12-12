# Two interoperability adapters for Python taint analysis

One adapter reuses **the trace viewer**; the other reuses **a rule**. Both use harmless marker strings and a no-op recorder. Nothing is executed by the analyzed application, stored in a live service, or sent over a network.

## 1. OpenGrep and Semgrep traces → SAPP

`traces_to_sapp.py` converts JSON findings with dataflow traces into the Pysa v3 JSON Lines that `sapp --tool pysa analyze` understands. The formats are not the same: OpenGrep 2.1 has a tree of trace events; Semgrep's [published JSON schema](https://raw.githubusercontent.com/semgrep/semgrep-interfaces/main/semgrep_output_v1.jsonschema) has separate source, sink, and intermediate locations; SAPP's Pysa parser expects issues and linked model frames.

The adapter creates synthetic frame identifiers and uses the original file and position for each available step. SAPP itself builds and saves the SQLite database. The bridge preserves reported locations, including cross-file locations, but does not reconstruct a Pysa call graph or claim to translate entire trace trees losslessly. It projects a trace with one explicit source and one explicit sink into a navigable sequence, rejects multiple endpoints, and warns before skipping trace-less findings. Multiline spans retain their start line. Rule codes are assigned locally per report; use this for exploration, not as a stable issue-tracking feed. Trace input can contain snippets of source code; use only data you intend to put into the local SAPP database.

**Verified:** real OpenGrep output imported into SAPP: **2 findings and 10 trace frames** on the example, including a flow whose source and sink are in different files. A separate schema-based Semgrep trace fixture also imported into SAPP. Semgrep CE 1.170.1 matched the local case using the same YAML, but its CLI JSON in this run did **not** include a trace even with `--dataflow-traces`; end-to-end import of live Semgrep trace output was not verified.

## 2. A Semgrep/OpenGrep Python rule → Pysa

`rules_to_pysa.py` compiles a small fragment of Python taint YAML: a fully qualified, exact `package.source()` call and a fully qualified, exact `package.sink($ARG)` call focused on `$ARG`. It reads the Python definitions to get the sink's formal parameter name. For [`example/rule.yml`](example/rule.yml) it emits:

```python
def markers.sample() -> TaintSource[ImportedSource1]: ...
def markers.record(value: TaintSink[ImportedSink1]): ...
```

It also writes `taint.config`, pairing the generated source and sink kinds under the original rule ID and message. **Verified:** Pysa + Pyrefly ran the generated model without hand edits. It found the local and cross-file marker flows and did not report the constant-input control.

The converter supports undecorated module-level functions with the simple signatures above. It rejects unsupported rule clauses rather than silently dropping sanitizers, propagators, contextual patterns, or rule options. The converter accepts OpenGrep's `taint_interfile: true` as an engine setting that doesn't translate to a Pysa model. Rule severity is not translated. A syntactic argument pattern and a Pysa formal-parameter model are not equivalent at every call site (for example keyword arguments); sharing a rule doesn't make the engines' analysis semantics identical.

## Reproduce

Tested on Linux x86-64 with Python 3.12, OpenGrep 2.1.0, Pysa 0.10.0 / Pyrefly 1.5.3, and SAPP 0.5.9. Put the [OpenGrep 2.1.0 binary](https://github.com/opengrep/opengrep/releases/tag/v2.1.0) on `PATH` as `opengrep`. No account or credentials are needed.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python verify.py --output /tmp/taint-interop-demo  # directory must not exist
```

The runner saves the raw OpenGrep `scan.json`, the converted `trace.jsonl`, `sapp.db`, the generated `models/`, and Pysa's `errors.json` under `pysa/`. To browse the saved database:

```sh
sapp --repository /tmp/taint-interop-demo/example \
     --database-name /tmp/taint-interop-demo/sapp.db explore
```

## Proposal wording

> The scanners don't need identical engines to share parts of the workflow. Our prototypes load an OpenGrep cross-file trace into SAPP and run a small Semgrep/OpenGrep rule in Pysa without hand-writing a model. A native implementation could teach SAPP to ingest the scanner trace format directly and Pysa to read a supported subset of Python taint YAML, rather than making either adapter's output format permanent.
