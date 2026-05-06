import frappe


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/headstart"
        raise frappe.Redirect

    context.no_cache = 1
    context.metrics = [
        {
            "label": "Sales Orders",
            "value": frappe.db.count("Sales Order"),
            "route": "/app/sales-order",
        },
        {
            "label": "Open Orders",
            "value": frappe.db.count("Sales Order", {"status": ["not in", ["Closed", "Completed", "Cancelled"]]}),
            "route": "/app/sales-order",
        },
        {
            "label": "Invoices",
            "value": frappe.db.count("Sales Invoice"),
            "route": "/app/sales-invoice",
        },
        {
            "label": "Failed Integrations",
            "value": frappe.db.count("ERP Integration Log", {"status": "Failed"}),
            "route": "/app/erp-integration-log",
        },
    ]
