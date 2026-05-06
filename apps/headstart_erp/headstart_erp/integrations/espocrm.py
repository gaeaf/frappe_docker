import frappe

from headstart_erp.integrations.common import get_password, normalize_url, post_json


def _settings():
    return frappe.get_single("ERP Integration Settings")


def _headers(settings):
    api_key = get_password("ERP Integration Settings", "ERP Integration Settings", "espocrm_api_key")
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Api-Key": api_key or "",
    }


def _request(path: str, payload: dict, event_name: str, reference_doctype: str, reference_name: str):
    settings = _settings()
    if not settings.espocrm_enabled or not settings.espocrm_base_url:
        return None

    return post_json(
        integration="EspoCRM",
        event_name=event_name,
        url=normalize_url(settings.espocrm_base_url, path),
        payload=payload,
        headers=_headers(settings),
        timeout=settings.request_timeout_seconds or 15,
        reference_doctype=reference_doctype,
        reference_name=reference_name,
    )


def sync_customer(customer_name: str):
    customer = frappe.get_doc("Customer", customer_name)

    account_payload = {
        "name": customer.customer_name,
        "phoneNumber": getattr(customer, "mobile_no", None) or getattr(customer, "phone", None),
        "website": getattr(customer, "website", None),
        "description": f"ERPNext Customer: {customer.name}",
    }
    account_response = _request(
        "api/v1/Account",
        account_payload,
        "customer.account.sync",
        "Customer",
        customer.name,
    )

    if account_response:
        account_id = (account_response.json() or {}).get("id")
        if account_id and frappe.get_meta("Customer").has_field("headstart_espocrm_account_id"):
            customer.db_set("headstart_espocrm_account_id", account_id)

    contact_payload = _contact_payload(customer)
    if contact_payload:
        contact_response = _request(
            "api/v1/Contact",
            contact_payload,
            "customer.contact.sync",
            "Customer",
            customer.name,
        )
        if contact_response:
            contact_id = (contact_response.json() or {}).get("id")
            if contact_id and frappe.get_meta("Customer").has_field("headstart_espocrm_contact_id"):
                customer.db_set("headstart_espocrm_contact_id", contact_id)

    return customer.name


def sync_sales_order(order_name: str):
    order = frappe.get_doc("Sales Order", order_name)
    customer = frappe.get_doc("Customer", order.customer)
    sync_customer(customer.name)
    customer.reload()

    payload = {
        "name": f"Order {order.name}",
        "stage": "Closed Won" if order.docstatus == 1 else "Qualification",
        "amount": order.grand_total,
        "accountId": getattr(customer, "headstart_espocrm_account_id", None),
        "contactsIds": [getattr(customer, "headstart_espocrm_contact_id", None)]
        if getattr(customer, "headstart_espocrm_contact_id", None)
        else [],
        "description": (
            f"Channel: {getattr(order, 'headstart_channel', '') or ''}; "
            f"External order: {getattr(order, 'headstart_external_order_id', '') or ''}"
        ),
    }
    response = _request(
        "api/v1/Opportunity",
        payload,
        "sales_order.opportunity.sync",
        "Sales Order",
        order.name,
    )

    if response:
        opportunity_id = (response.json() or {}).get("id")
        if opportunity_id and frappe.get_meta("Sales Order").has_field("headstart_espocrm_opportunity_id"):
            order.db_set("headstart_espocrm_opportunity_id", opportunity_id)

    return order.name


def _contact_payload(customer):
    contact = _primary_contact(customer)
    email = getattr(customer, "email_id", None)
    phone = getattr(customer, "mobile_no", None) or getattr(customer, "phone", None)

    if contact:
        email = email or getattr(contact, "email_id", None)
        phone = phone or getattr(contact, "mobile_no", None) or getattr(contact, "phone", None)

    if not email and not phone:
        return None

    return {
        "name": customer.customer_name,
        "emailAddress": email,
        "phoneNumber": phone,
        "accountId": getattr(customer, "headstart_espocrm_account_id", None),
    }


def _primary_contact(customer):
    contact_name = getattr(customer, "customer_primary_contact", None)
    if contact_name and frappe.db.exists("Contact", contact_name):
        return frappe.get_doc("Contact", contact_name)

    link = frappe.db.get_value(
        "Dynamic Link",
        {
            "link_doctype": "Customer",
            "link_name": customer.name,
            "parenttype": "Contact",
        },
        "parent",
    )
    if link:
        return frappe.get_doc("Contact", link)
    return None
