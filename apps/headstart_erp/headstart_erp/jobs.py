import json

import frappe
import requests
from frappe.utils import now_datetime


def retry_failed_integration_logs():
    logs = frappe.get_all(
        "ERP Integration Log",
        filters={"status": "Failed", "retry_count": ["<", 3], "request_url": ["is", "set"]},
        fields=["name", "request_url", "request_payload"],
        limit=20,
    )

    for row in logs:
        log = frappe.get_doc("ERP Integration Log", row.name)
        try:
            payload = json.loads(log.request_payload or "{}")
            response = requests.post(log.request_url, json=payload, timeout=15)
            response.raise_for_status()
            log.status = "Success"
            log.response_status = response.status_code
            log.response_body = response.text[:10000]
        except Exception as exc:
            log.retry_count = (log.retry_count or 0) + 1
            log.last_retry_at = now_datetime()
            log.error = str(exc)
        log.save(ignore_permissions=True)
