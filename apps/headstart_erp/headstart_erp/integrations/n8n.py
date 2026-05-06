import frappe

from headstart_erp.integrations.common import get_password, post_json


WEBHOOK_FIELD_BY_EVENT = {
    "sales_order.created": "n8n_order_webhook_url",
    "sales_order.submitted": "n8n_order_webhook_url",
    "sales_order.updated": "n8n_order_webhook_url",
    "stock.updated": "n8n_stock_webhook_url",
    "invoice.created": "n8n_invoice_webhook_url",
    "invoice.submitted": "n8n_invoice_webhook_url",
    "invoice.updated": "n8n_invoice_webhook_url",
    "fulfillment.created": "n8n_fulfillment_webhook_url",
    "fulfillment.submitted": "n8n_fulfillment_webhook_url",
    "fulfillment.updated": "n8n_fulfillment_webhook_url",
}


def trigger(event_name: str, payload: dict, reference_doctype: str | None = None, reference_name: str | None = None):
    settings = frappe.get_single("ERP Integration Settings")
    if not settings.n8n_enabled:
        return None

    fieldname = WEBHOOK_FIELD_BY_EVENT.get(event_name)
    webhook_url = settings.get(fieldname) if fieldname else None
    if not webhook_url:
        return None

    secret = get_password("ERP Integration Settings", "ERP Integration Settings", "n8n_webhook_secret")
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if secret:
        headers["X-HeadStart-ERP-Secret"] = secret

    return post_json(
        integration="n8n",
        event_name=event_name,
        url=webhook_url,
        payload={"event": event_name, "payload": payload},
        headers=headers,
        timeout=settings.request_timeout_seconds or 15,
        reference_doctype=reference_doctype,
        reference_name=reference_name,
    )
