import frappe

from headstart_erp.integrations import espocrm, marketplace, n8n, strapi


def _enqueue(method, **kwargs):
    frappe.enqueue(method, queue="short", enqueue_after_commit=True, **kwargs)


def _doc_payload(doc):
    data = doc.as_dict()
    for key in ("owner", "modified_by", "idx"):
        data.pop(key, None)
    return data


def item_updated(doc, method=None):
    payload = _doc_payload(doc)
    if getattr(doc, "headstart_publish_to_cms", 0):
        _enqueue(strapi.publish_item, item_code=doc.name)
    _enqueue(
        marketplace.notify_extensions,
        event_name="item.updated",
        payload=payload,
        reference_doctype=doc.doctype,
        reference_name=doc.name,
    )


def sales_order_created(doc, method=None):
    payload = _doc_payload(doc)
    _enqueue(espocrm.sync_sales_order, order_name=doc.name)
    _emit("sales_order.created", doc, payload)


def sales_order_updated(doc, method=None):
    _emit("sales_order.updated", doc, _doc_payload(doc))


def sales_order_submitted(doc, method=None):
    if frappe.get_meta("Sales Order").has_field("headstart_last_automation_event"):
        doc.db_set("headstart_last_automation_event", "sales_order.submitted")
    _enqueue(espocrm.sync_sales_order, order_name=doc.name)
    _emit("sales_order.submitted", doc, _doc_payload(doc))


def invoice_created(doc, method=None):
    _emit("invoice.created", doc, _doc_payload(doc))


def invoice_updated(doc, method=None):
    _emit("invoice.updated", doc, _doc_payload(doc))


def invoice_submitted(doc, method=None):
    _emit("invoice.submitted", doc, _doc_payload(doc))


def delivery_note_created(doc, method=None):
    _emit("fulfillment.created", doc, _doc_payload(doc))


def delivery_note_updated(doc, method=None):
    _emit("fulfillment.updated", doc, _doc_payload(doc))


def delivery_note_submitted(doc, method=None):
    _emit("fulfillment.submitted", doc, _doc_payload(doc))


def stock_entry_submitted(doc, method=None):
    payload = _doc_payload(doc)
    _enqueue(strapi.publish_stock_entry, stock_entry_name=doc.name)
    _emit("stock.updated", doc, payload)


def _emit(event_name, doc, payload):
    _enqueue(
        n8n.trigger,
        event_name=event_name,
        payload=payload,
        reference_doctype=doc.doctype,
        reference_name=doc.name,
    )
    _enqueue(
        marketplace.notify_extensions,
        event_name=event_name,
        payload=payload,
        reference_doctype=doc.doctype,
        reference_name=doc.name,
    )
