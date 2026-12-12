from scoped_webhooks import InternalEndpoint, InternalFailure, PartnerEndpoint, Webhooks


def notify(webhooks: Webhooks, failure: InternalFailure) -> None:
    webhooks.post(InternalEndpoint.OPS, event=failure)
    webhooks.post_partner(PartnerEndpoint.CUSTOMER, event=failure.for_partner())
