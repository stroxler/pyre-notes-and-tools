"""A toy outbound webhook API with explicit recipient scopes."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import final
from uuid import UUID

import httpx


class InternalEndpoint(Enum):
    OPS = "https://ops.example.invalid/events"


class PartnerEndpoint(Enum):
    CUSTOMER = "https://customer.example.invalid/events"


@final
@dataclass(frozen=True)
class InternalFailure:
    job_id: UUID
    debug_context: str

    def for_partner(self) -> PartnerFailure:
        return PartnerFailure(self.job_id)


@final
@dataclass(frozen=True)
class PartnerFailure:
    job_id: UUID


class Webhooks:
    def __init__(self, transport: httpx.Client) -> None:
        self._transport = transport

    def post(
        self, endpoint: InternalEndpoint, *, event: InternalFailure
    ) -> httpx.Response:
        """The routine path sends only to a configured internal receiver."""
        if type(endpoint) is not InternalEndpoint or type(event) is not InternalFailure:
            raise TypeError("post requires an internal endpoint and event")
        return self._transport.post(
            endpoint.value,
            json={
                "job_id": str(event.job_id),
                "status": "failed",
                "debug_context": event.debug_context,
            },
            follow_redirects=False,
        )

    def post_partner(
        self, endpoint: PartnerEndpoint, *, event: PartnerFailure
    ) -> httpx.Response:
        """Crossing the boundary is explicit and sends only the approved schema."""
        if type(endpoint) is not PartnerEndpoint or type(event) is not PartnerFailure:
            raise TypeError("post_partner requires a partner endpoint and event")
        if type(event.job_id) is not UUID:
            raise TypeError("partner job_id must be a UUID")
        return self._transport.post(
            endpoint.value,
            json={"job_id": str(event.job_id), "status": "failed"},
            follow_redirects=False,
        )
