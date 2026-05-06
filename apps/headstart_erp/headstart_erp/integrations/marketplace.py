import frappe

from headstart_erp.integrations.common import get_password, post_json


def notify_extensions(event_name: str, payload: dict, reference_doctype: str | None = None, reference_name: str | None = None):
    extensions = frappe.get_all(
        "ERP Marketplace Extension",
        filters={"enabled": 1},
        fields=["name", "endpoint_url", "subscribed_events"],
    )

    for extension in extensions:
        if not extension.endpoint_url:
            continue

        subscribed_events = {
            item.strip()
            for item in (extension.subscribed_events or "").split(",")
            if item.strip()
        }
        if subscribed_events and event_name not in subscribed_events:
            continue

        api_key = get_password("ERP Marketplace Extension", extension.name, "api_key")
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if api_key:
            headers["X-Api-Key"] = api_key

        post_json(
            integration="Marketplace",
            event_name=event_name,
            url=extension.endpoint_url,
            payload={"event": event_name, "payload": payload},
            headers=headers,
            reference_doctype=reference_doctype,
            reference_name=reference_name,
        )
