import json
from typing import Any
from urllib.parse import urljoin

import frappe
import requests
from frappe.utils.password import get_decrypted_password


def normalize_url(base_url: str, path: str = "") -> str:
    base_url = (base_url or "").rstrip("/") + "/"
    path = (path or "").lstrip("/")
    return urljoin(base_url, path)


def get_password(doctype: str, name: str, fieldname: str) -> str | None:
    try:
        return get_decrypted_password(doctype, name, fieldname)
    except Exception:
        return None


def as_json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, default=str)


def create_log(
    *,
    integration: str,
    event_name: str,
    payload: dict,
    reference_doctype: str | None = None,
    reference_name: str | None = None,
    request_url: str | None = None,
    status: str = "Queued",
):
    return frappe.get_doc(
        {
            "doctype": "ERP Integration Log",
            "integration": integration,
            "event_name": event_name,
            "status": status,
            "reference_doctype": reference_doctype,
            "reference_name": reference_name,
            "request_url": request_url,
            "request_payload": as_json(payload),
        }
    ).insert(ignore_permissions=True)


def complete_log(log, response: requests.Response | None = None, error: Exception | str | None = None):
    if error:
        log.status = "Failed"
        log.error = str(error)
    else:
        log.status = "Success"

    if response is not None:
        log.response_status = response.status_code
        try:
            log.response_body = as_json(response.json())
        except Exception:
            log.response_body = response.text[:10000]

    log.save(ignore_permissions=True)
    return log


def post_json(
    *,
    integration: str,
    event_name: str,
    url: str,
    payload: dict,
    headers: dict | None = None,
    timeout: int = 15,
    reference_doctype: str | None = None,
    reference_name: str | None = None,
):
    log = create_log(
        integration=integration,
        event_name=event_name,
        payload=payload,
        reference_doctype=reference_doctype,
        reference_name=reference_name,
        request_url=url,
    )

    try:
        response = requests.post(url, json=payload, headers=headers or {}, timeout=timeout)
        response.raise_for_status()
        complete_log(log, response=response)
        return response
    except Exception as exc:
        complete_log(log, error=exc)
        raise
