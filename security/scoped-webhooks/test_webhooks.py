import json
import unittest
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx

from lint_webhooks import lint_project
from scoped_webhooks import InternalEndpoint, InternalFailure, PartnerEndpoint, Webhooks
from webhook_jobs.notify import notify

ROOT = Path(__file__).resolve().parent


class WebhookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.requests: list[httpx.Request] = []
        self.failure = InternalFailure(UUID(int=1), "synthetic internal diagnostics")

        def handle(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return httpx.Response(204)

        self.client = self.enterContext(
            httpx.Client(transport=httpx.MockTransport(handle))
        )
        self.webhooks = Webhooks(self.client)

    def test_scoped_delivery(self) -> None:
        notify(self.webhooks, self.failure)
        internal, partner = self.requests
        self.assertEqual(internal.url.host, "ops.example.invalid")
        self.assertEqual(partner.url.host, "customer.example.invalid")
        self.assertEqual(
            json.loads(internal.content)["debug_context"], self.failure.debug_context
        )
        self.assertEqual(
            json.loads(partner.content),
            {"job_id": str(self.failure.job_id), "status": "failed"},
        )

    def test_untyped_boundary_blocks_wrong_scope_wrong_schema_and_raw_url(self) -> None:
        endpoint: Any = PartnerEndpoint.CUSTOMER
        event: Any = self.failure
        raw_url: Any = InternalEndpoint.OPS.value
        with self.assertRaises(TypeError):
            self.webhooks.post(endpoint, event=self.failure)
        with self.assertRaises(TypeError):
            self.webhooks.post_partner(PartnerEndpoint.CUSTOMER, event=event)
        with self.assertRaises(TypeError):
            self.webhooks.post(raw_url, event=self.failure)
        self.assertEqual(self.requests, [])

    def test_does_not_follow_redirect_even_if_client_default_would(self) -> None:
        def redirect(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return httpx.Response(
                307, headers={"Location": PartnerEndpoint.CUSTOMER.value}
            )

        with httpx.Client(
            transport=httpx.MockTransport(redirect), follow_redirects=True
        ) as client:
            response = Webhooks(client).post(InternalEndpoint.OPS, event=self.failure)
        self.assertEqual(response.status_code, 307)
        self.assertEqual(
            [req.url.host for req in self.requests], ["ops.example.invalid"]
        )

    def test_lint_only_flags_the_legacy_job(self) -> None:
        # The wrapper and these tests can import HTTPX. The webhook jobs use the wrapper.
        self.assertEqual(lint_project(ROOT), [(Path("webhook_jobs/legacy.py"), 5)])


if __name__ == "__main__":
    unittest.main()
