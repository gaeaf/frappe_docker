import frappe
from frappe.utils import add_days, flt, nowdate


@frappe.whitelist()
def health():
    return {"status": "ok", "app": "headstart_erp", "erp_core": "erpnext"}


@frappe.whitelist()
def get_dashboard_summary():
    return {
        "sales_orders": frappe.db.count("Sales Order"),
        "open_sales_orders": frappe.db.count("Sales Order", {"status": ["not in", ["Closed", "Completed", "Cancelled"]]}),
        "sales_invoices": frappe.db.count("Sales Invoice"),
        "delivery_notes": frappe.db.count("Delivery Note"),
        "items": frappe.db.count("Item"),
        "customers": frappe.db.count("Customer"),
        "failed_integrations": frappe.db.count("ERP Integration Log", {"status": "Failed"}),
    }


@frappe.whitelist()
def create_product(sku, item_name, standard_rate=0, item_group=None, stock_uom=None, publish_to_cms=0, marketplace_enabled=0):
    existing = frappe.db.exists("Item", sku)
    item = frappe.get_doc("Item", existing) if existing else frappe.new_doc("Item")
    item.item_code = sku
    item.item_name = item_name
    item.item_group = item_group or _default_item_group()
    item.stock_uom = stock_uom or _default_uom()
    item.is_stock_item = 1
    item.is_sales_item = 1
    item.standard_rate = flt(standard_rate)

    if frappe.get_meta("Item").has_field("headstart_publish_to_cms"):
        item.headstart_publish_to_cms = int(publish_to_cms or 0)
    if frappe.get_meta("Item").has_field("headstart_marketplace_enabled"):
        item.headstart_marketplace_enabled = int(marketplace_enabled or 0)

    item.save(ignore_permissions=True)
    return item.as_dict()


@frappe.whitelist()
def create_order(customer, items, channel="API", external_order_id=None, delivery_date=None):
    customer_data = _parse(customer)
    item_data = _parse(items)
    if isinstance(item_data, dict):
        item_data = [item_data]

    if external_order_id and frappe.get_meta("Sales Order").has_field("headstart_external_order_id"):
        existing = frappe.db.get_value("Sales Order", {"headstart_external_order_id": external_order_id}, "name")
        if existing:
            return frappe.get_doc("Sales Order", existing).as_dict()

    customer_name = _upsert_customer(customer_data)
    delivery_date = delivery_date or add_days(nowdate(), 7)
    order = frappe.get_doc(
        {
            "doctype": "Sales Order",
            "company": _default_company(),
            "customer": customer_name,
            "transaction_date": nowdate(),
            "delivery_date": delivery_date,
            "headstart_channel": channel,
            "headstart_external_order_id": external_order_id,
            "items": [_sales_order_item(row, delivery_date) for row in item_data],
        }
    )
    order.insert(ignore_permissions=True)
    return order.as_dict()


@frappe.whitelist()
def confirm_order(sales_order):
    order = frappe.get_doc("Sales Order", sales_order)
    if order.docstatus == 0:
        order.submit()

    invoice = create_invoice(order.name)
    fulfillment = create_fulfillment(order.name)
    return {
        "sales_order": order.name,
        "invoice": invoice.get("name"),
        "delivery_note": fulfillment.get("name"),
    }


@frappe.whitelist()
def create_invoice(sales_order):
    existing = _existing_sales_invoice(sales_order)
    if existing:
        return frappe.get_doc("Sales Invoice", existing).as_dict()

    try:
        from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice

        invoice = make_sales_invoice(sales_order)
    except Exception:
        invoice = _manual_sales_invoice(sales_order)

    invoice.insert(ignore_permissions=True)
    return invoice.as_dict()


@frappe.whitelist()
def issue_invoice(invoice=None, sales_order=None):
    if not invoice and sales_order:
        invoice = create_invoice(sales_order).get("name")
    if not invoice:
        frappe.throw("Pass either invoice or sales_order.")

    doc = frappe.get_doc("Sales Invoice", invoice)
    if doc.docstatus == 0:
        doc.submit()
    return doc.as_dict()


@frappe.whitelist()
def update_stock(item_code=None, sku=None, movement_type="Receipt", quantity=0, warehouse=None, target_warehouse=None, notes=None):
    item_code = item_code or sku
    if not item_code or not frappe.db.exists("Item", item_code):
        frappe.throw("A valid item_code or sku is required.")

    quantity = flt(quantity)
    if not quantity:
        frappe.throw("Quantity is required.")

    stock_entry_type, source_warehouse, destination_warehouse, qty = _stock_entry_args(
        movement_type,
        quantity,
        warehouse,
        target_warehouse,
    )

    stock_entry = frappe.get_doc(
        {
            "doctype": "Stock Entry",
            "company": _default_company(),
            "stock_entry_type": stock_entry_type,
            "posting_date": nowdate(),
            "remarks": notes,
            "items": [
                {
                    "item_code": item_code,
                    "qty": qty,
                    "s_warehouse": source_warehouse,
                    "t_warehouse": destination_warehouse,
                    "basic_rate": _item_rate(item_code),
                }
            ],
        }
    )
    stock_entry.insert(ignore_permissions=True)
    stock_entry.submit()
    return stock_entry.as_dict()


@frappe.whitelist()
def create_fulfillment(sales_order):
    existing = _existing_delivery_note(sales_order)
    if existing:
        return frappe.get_doc("Delivery Note", existing).as_dict()

    try:
        from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note

        delivery_note = make_delivery_note(sales_order)
    except Exception:
        delivery_note = _manual_delivery_note(sales_order)

    if frappe.get_meta("Delivery Note").has_field("headstart_fulfillment_status"):
        delivery_note.headstart_fulfillment_status = "Pending"
    delivery_note.insert(ignore_permissions=True)
    return delivery_note.as_dict()


@frappe.whitelist()
def update_fulfillment(delivery_note=None, sales_order=None, fulfillment_status="Shipped", carrier=None, tracking_number=None):
    if not delivery_note and sales_order:
        delivery_note = create_fulfillment(sales_order).get("name")
    if not delivery_note:
        frappe.throw("Pass either delivery_note or sales_order.")

    doc = frappe.get_doc("Delivery Note", delivery_note)
    if frappe.get_meta("Delivery Note").has_field("headstart_fulfillment_status"):
        doc.headstart_fulfillment_status = fulfillment_status
    if carrier and frappe.get_meta("Delivery Note").has_field("transporter_name"):
        doc.transporter_name = carrier
    if tracking_number and frappe.get_meta("Delivery Note").has_field("lr_no"):
        doc.lr_no = tracking_number

    doc.save(ignore_permissions=True)
    if fulfillment_status in ("Shipped", "Delivered") and doc.docstatus == 0:
        doc.submit()
    return doc.as_dict()


@frappe.whitelist()
def register_marketplace_extension(extension):
    data = _parse(extension)
    existing = frappe.db.get_value(
        "ERP Marketplace Extension",
        {"extension_name": data["extension_name"]},
        "name",
    )
    doc = frappe.get_doc("ERP Marketplace Extension", existing) if existing else frappe.new_doc("ERP Marketplace Extension")
    doc.extension_name = data["extension_name"]
    doc.enabled = data.get("enabled", 1)
    doc.extension_type = data.get("extension_type", "Custom")
    doc.provider = data.get("provider")
    doc.endpoint_url = data.get("endpoint_url")
    doc.subscribed_events = data.get("subscribed_events")
    doc.configuration_json = data.get("configuration_json")
    if data.get("api_key"):
        doc.api_key = data.get("api_key")
    doc.save(ignore_permissions=True)
    return doc.as_dict()


def _upsert_customer(data):
    customer_name = data.get("customer") or data.get("customer_name") or data.get("name")
    email = data.get("email") or data.get("email_id")
    existing = data.get("customer") if data.get("customer") and frappe.db.exists("Customer", data.get("customer")) else None

    if not existing and email:
        existing = frappe.db.get_value("Contact Email", {"email_id": email}, "parent")
        if existing:
            existing = frappe.db.get_value(
                "Dynamic Link",
                {"parent": existing, "parenttype": "Contact", "link_doctype": "Customer"},
                "link_name",
            )

    customer = frappe.get_doc("Customer", existing) if existing else frappe.new_doc("Customer")
    customer.customer_name = customer_name or email
    if not customer.customer_name:
        frappe.throw("Customer name or email is required.")
    customer.customer_type = data.get("customer_type") or "Individual"
    customer.customer_group = data.get("customer_group") or _default_customer_group()
    customer.territory = data.get("territory") or _default_territory()
    customer.save(ignore_permissions=True)

    _upsert_contact(customer.name, data)
    return customer.name


def _upsert_contact(customer_name, data):
    email = data.get("email") or data.get("email_id")
    phone = data.get("phone") or data.get("mobile_no")
    if not email and not phone:
        return None

    contact_name = frappe.db.get_value("Contact Email", {"email_id": email}, "parent") if email else None
    contact = frappe.get_doc("Contact", contact_name) if contact_name else frappe.new_doc("Contact")
    contact.first_name = data.get("first_name") or data.get("customer_name") or data.get("name") or email or customer_name
    if email and not any(row.email_id == email for row in (contact.get("email_ids") or [])):
        contact.append("email_ids", {"email_id": email, "is_primary": 1})
    if phone and not any(row.phone == phone for row in (contact.get("phone_nos") or [])):
        contact.append("phone_nos", {"phone": phone, "is_primary_mobile_no": 1})
    if not any(row.link_doctype == "Customer" and row.link_name == customer_name for row in (contact.get("links") or [])):
        contact.append("links", {"link_doctype": "Customer", "link_name": customer_name})
    contact.save(ignore_permissions=True)
    return contact.name


def _sales_order_item(row, delivery_date):
    item_code = row.get("item_code") or row.get("sku")
    if not item_code or not frappe.db.exists("Item", item_code):
        frappe.throw(f"Unknown item: {item_code}")
    qty = flt(row.get("qty") or row.get("quantity") or 1)
    rate = flt(row.get("rate") or row.get("unit_price") or _item_rate(item_code))
    return {
        "item_code": item_code,
        "qty": qty,
        "rate": rate,
        "delivery_date": row.get("delivery_date") or delivery_date,
    }


def _manual_sales_invoice(sales_order):
    order = frappe.get_doc("Sales Order", sales_order)
    invoice = frappe.new_doc("Sales Invoice")
    invoice.company = order.company
    invoice.customer = order.customer
    invoice.posting_date = nowdate()
    invoice.due_date = add_days(nowdate(), 7)
    for row in order.items:
        invoice.append(
            "items",
            {
                "item_code": row.item_code,
                "qty": row.qty,
                "rate": row.rate,
                "sales_order": order.name,
                "so_detail": row.name,
            },
        )
    return invoice


def _manual_delivery_note(sales_order):
    order = frappe.get_doc("Sales Order", sales_order)
    delivery_note = frappe.new_doc("Delivery Note")
    delivery_note.company = order.company
    delivery_note.customer = order.customer
    delivery_note.posting_date = nowdate()
    for row in order.items:
        delivery_note.append(
            "items",
            {
                "item_code": row.item_code,
                "qty": row.qty,
                "against_sales_order": order.name,
                "so_detail": row.name,
                "warehouse": row.warehouse or _default_warehouse(),
            },
        )
    return delivery_note


def _existing_sales_invoice(sales_order):
    row = frappe.get_all(
        "Sales Invoice Item",
        filters={"sales_order": sales_order, "docstatus": ["!=", 2]},
        fields=["parent"],
        limit=1,
    )
    return row[0].parent if row else None


def _existing_delivery_note(sales_order):
    row = frappe.get_all(
        "Delivery Note Item",
        filters={"against_sales_order": sales_order, "docstatus": ["!=", 2]},
        fields=["parent"],
        limit=1,
    )
    return row[0].parent if row else None


def _stock_entry_args(movement_type, quantity, warehouse, target_warehouse):
    movement_type = movement_type or "Receipt"
    warehouse = warehouse or _default_warehouse()

    if movement_type in ("Receipt", "Material Receipt"):
        return "Material Receipt", None, warehouse, abs(quantity)
    if movement_type in ("Issue", "Shipment", "Material Issue"):
        return "Material Issue", warehouse, None, abs(quantity)
    if movement_type in ("Transfer", "Material Transfer"):
        return "Material Transfer", warehouse, target_warehouse or _default_warehouse(), abs(quantity)
    if movement_type == "Adjustment":
        return ("Material Receipt", None, warehouse, abs(quantity)) if quantity > 0 else ("Material Issue", warehouse, None, abs(quantity))

    frappe.throw(f"Unsupported movement_type: {movement_type}")


def _item_rate(item_code):
    return flt(frappe.db.get_value("Item", item_code, "standard_rate")) or 0


def _default_company():
    company = frappe.defaults.get_global_default("company") or _first("Company")
    if not company:
        frappe.throw("Complete ERPNext setup and create a Company before using HeadStart ERP APIs.")
    return company


def _default_warehouse():
    warehouse = frappe.defaults.get_global_default("warehouse") or _first("Warehouse", {"is_group": 0})
    if not warehouse:
        frappe.throw("Create at least one non-group Warehouse before stock operations.")
    return warehouse


def _default_customer_group():
    customer_group = frappe.defaults.get_global_default("customer_group") or _first("Customer Group", {"is_group": 0})
    if not customer_group:
        frappe.throw("Create at least one Customer Group before creating orders.")
    return customer_group


def _default_territory():
    territory = frappe.defaults.get_global_default("territory") or _first("Territory", {"is_group": 0})
    if not territory:
        frappe.throw("Create at least one Territory before creating orders.")
    return territory


def _default_item_group():
    item_group = frappe.defaults.get_global_default("item_group") or _first("Item Group", {"is_group": 0})
    if not item_group:
        frappe.throw("Create at least one Item Group before creating products.")
    return item_group


def _default_uom():
    uom = frappe.defaults.get_global_default("stock_uom") or ("Nos" if frappe.db.exists("UOM", "Nos") else _first("UOM"))
    if not uom:
        frappe.throw("Create at least one UOM before creating products.")
    return uom


def _first(doctype, filters=None):
    rows = frappe.get_all(doctype, filters=filters or {}, pluck="name", limit=1)
    return rows[0] if rows else None


def _parse(value):
    if isinstance(value, str):
        return frappe.parse_json(value)
    return value
