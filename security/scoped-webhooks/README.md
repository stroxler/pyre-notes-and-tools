# Scoped webhooks: secure by default, not by remembering the right URL

A Python service wants to send a job-failure notice to its operations team and a smaller notification to a customer's registered webhook. **Both payloads are valid JSON and both URLs are legitimate.** The mistake is sending internal diagnostics to the wrong audience. No injection or malicious input is needed.

## The Android analogy

[SecureLinkLauncher](https://engineering.fb.com/2025/12/15/android/how-ai-transforming-secure-by-default-mobile-frameworks-adoption/) wraps Android's intent launcher with explicit recipient scopes. An intent's payload may be fine; the risk is that the sender hasn't constrained who can receive it. A webhook has no Android-style intent resolver. The analogous mistake happens when a service passes a URL from the wrong recipient catalog to an unscoped HTTP client. In both settings the wrapper keeps the delivery API familiar, but makes the intended audience explicit and checks it before delegating to the underlying transport.

## Demo

```python
# Usual path: configured internal destination; the full event is okay here.
webhooks.post(InternalEndpoint.OPS, event=failure)

# External delivery is explicit, with a reviewed payload projection.
webhooks.post_partner(PartnerEndpoint.CUSTOMER, event=failure.for_partner())
```

The default `post` does not accept a URL or a partner endpoint. `post_partner` requires a partner endpoint and a `PartnerFailure`, and serializes only the approved fields: the job ID and status. Both call HTTPX with redirects disabled so the delegated request doesn't silently change recipients. The two destination enums stand in for an application-owned registry. For context, [webhook subscriptions](https://docs.github.com/en/webhooks/about-webhooks) are a real way to send event data to registered external servers; these particular events and endpoints are invented.

### Three checks, three jobs

| Layer | What it prevents or detects | What it doesn't do |
| --- | --- | --- |
| **Types** | Reject pairing the internal send with a partner destination, or passing the full internal event to the partner send. | Can't enforce a policy on valid `httpx.post(url, json=...)` code or reject every `Any`. |
| **Runtime API** | Check the route and payload classes before sending, including when callers use `Any`. Select the URL from the catalog, serialize only approved fields, and don't follow redirects. | Doesn't stop code from calling HTTPX directly. |
| **Programmable lint** | Enforce an application-specific dependency rule: `webhook_jobs/` must use the scoped adapter rather than importing HTTPX directly. The adapter and unrelated modules can still use HTTPX. | Not a network sandbox; it doesn't detect dynamic imports, re-exports, or other HTTP clients. |

This is a useful migration sequence: introduce a compatible safe path, use the lint to find direct transport imports in webhook jobs, and have the code owner decide which audience and payload each migrated call should use. Don't guess the audience in an autofix. After migration, keep the lint enabled so new code takes the safe path.

## Reproduce

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v

# The intentionally unmigrated file triggers one lint diagnostic.
python lint_webhooks.py

# The same file has two intentional type errors; the migrated caller is clean.
pyrefly check --preset default --python-interpreter-path "$(command -v python)" \
  webhook_jobs/legacy.py webhook_jobs/notify.py
```

All runtime tests use `httpx.MockTransport`; no HTTP requests leave the process. This is not a production webhook system: it doesn't authenticate partners, enforce tenant-level authorization, or address arbitrary user-provided URLs or DNS. A production version would need a trusted destination registry and a separately reviewed data-sharing policy. A typed event schema doesn't prove that an otherwise permitted field is appropriate for a given recipient.

## How it fits the talk

The literal-string demo uses type evidence to refine a lint on an **existing API**. The taint pilot shows where type inference helps track flows across **existing calls**. Scoped webhooks asks what happens when we can **change the API**: types express which calls make sense, the library enforces the boundary at runtime, and an application-specific lint makes the safe API the normal path. The security policy is about *who receives the data*, not *how to escape it*.
