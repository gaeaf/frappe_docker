import frappe

from headstart_erp.integrations.common import get_password, normalize_url, post_json


def _settings():
    return frappe.get_single("ERP Integration Settings")


def _headers():
    token = get_password("ERP Integration Settings", "ERP Integration Settings", "strapi_api_token")
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"bearer {token}"
    return headers


def publish_item(item_code: str):
    settings = _settings()
    if not settings.strapi_enabled or not settings.strapi_base_url:
        return None

    item = frappe.get_doc("Item", item_code)
    if not getattr(item, "headstart_publish_to_cms", 0):
        return None

    stock = _stock_summary(item.item_code)
    payload = {
        "data": {
            "sku": item.item_code,
            "name": item.item_name,
            "description": item.description,
            "price": getattr(item, "standard_rate", 0),
            "stockUom": item.stock_uom,
            "actualQty": stock.get("actual_qty"),
            "projectedQty": stock.get("projected_qty"),
            "marketplaceEnabled": bool(getattr(item, "headstart_marketplace_enabled", 0)),
            "marketplaceCategory": getattr(item, "headstart_marketplace_category", None),
        }
    }

    response = post_json(
        integration="Strapi",
        event_name="item.publish",
        url=normalize_url(settings.strapi_base_url, settings.strapi_product_endpoint),
        payload=payload,
        headers=_headers(),
        timeout=settings.request_timeout_seconds or 15,
        reference_doctype="Item",
        reference_name=item.name,
    )

    document_id = ((response.json() or {}).get("data") or {}).get("documentId")
    if document_id and frappe.get_meta("Item").has_field("headstart_strapi_document_id"):
        item.db_set("headstart_strapi_document_id", document_id)

    return item.name


def publish_stock_entry(stock_entry_name: str):
    settings = _settings()
    if not settings.strapi_enabled or not settings.strapi_base_url:
        return None

    stock_entry = frappe.get_doc("Stock Entry", stock_entry_name)
    payload = {
        "data": {
            "stockEntry": stock_entry.name,
            "stockEntryType": stock_entry.stock_entry_type,
            "postingDate": stock_entry.posting_date,
            "postingTime": stock_entry.posting_time,
            "items": [
                {
                    "sku": row.item_code,
                    "itemName": row.item_name,
                    "quantity": row.qty,
                    "sourceWarehouse": row.s_warehouse,
                    "targetWarehouse": row.t_warehouse,
                }
                for row in stock_entry.items
            ],
        }
    }

    return post_json(
        integration="Strapi",
        event_name="stock.publish",
        url=normalize_url(settings.strapi_base_url, settings.strapi_stock_endpoint),
        payload=payload,
        headers=_headers(),
        timeout=settings.request_timeout_seconds or 15,
        reference_doctype="Stock Entry",
        reference_name=stock_entry.name,
    )


def _stock_summary(item_code):
    bins = frappe.get_all(
        "Bin",
        filters={"item_code": item_code},
        fields=["actual_qty", "projected_qty"],
    )
    return {
        "actual_qty": sum(row.actual_qty or 0 for row in bins),
        "projected_qty": sum(row.projected_qty or 0 for row in bins),
    }
