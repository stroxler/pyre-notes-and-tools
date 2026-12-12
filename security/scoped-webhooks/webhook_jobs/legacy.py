"""Static migration fixture. No direct HTTP call in this module is executed."""

from typing import Any

from httpx import post as send_http

from scoped_webhooks import InternalFailure, PartnerEndpoint, Webhooks


def legacy_notify(url: str, failure: InternalFailure) -> None:
    send_http(
        url,
        json={"job_id": str(failure.job_id), "debug_context": failure.debug_context},
    )


def mismatched(webhooks: Webhooks, failure: InternalFailure) -> None:
    webhooks.post(PartnerEndpoint.CUSTOMER, event=failure)  # type error: wrong scope
    webhooks.post_partner(
        PartnerEndpoint.CUSTOMER, event=failure
    )  # type error: wrong payload


def untyped(webhooks: Webhooks, endpoint: Any, event: Any) -> None:
    webhooks.post_partner(endpoint, event=event)  # types alone cannot reject this
