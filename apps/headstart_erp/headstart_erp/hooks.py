app_name = "headstart_erp"
app_title = "HeadStart ERP"
app_publisher = "HeadStart Digital"
app_description = "Custom Frappe ERP app integrated with EspoCRM, Strapi, and n8n"
app_email = "admin@example.com"
app_license = "MIT"
required_apps = ["erpnext"]

doctype_js = {}

after_install = "headstart_erp.install.after_install"
after_migrate = "headstart_erp.install.after_migrate"

doc_events = {
    "Item": {
        "on_update": "headstart_erp.events.item_updated",
    },
    "Sales Order": {
        "after_insert": "headstart_erp.events.sales_order_created",
        "on_update": "headstart_erp.events.sales_order_updated",
        "on_submit": "headstart_erp.events.sales_order_submitted",
    },
    "Sales Invoice": {
        "after_insert": "headstart_erp.events.invoice_created",
        "on_update": "headstart_erp.events.invoice_updated",
        "on_submit": "headstart_erp.events.invoice_submitted",
    },
    "Delivery Note": {
        "after_insert": "headstart_erp.events.delivery_note_created",
        "on_update": "headstart_erp.events.delivery_note_updated",
        "on_submit": "headstart_erp.events.delivery_note_submitted",
    },
    "Stock Entry": {
        "on_submit": "headstart_erp.events.stock_entry_submitted",
    },
}

scheduler_events = {
    "hourly": [
        "headstart_erp.jobs.retry_failed_integration_logs",
    ],
}

website_route_rules = [
    {"from_route": "/headstart", "to_route": "headstart"},
]
