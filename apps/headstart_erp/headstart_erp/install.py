import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def after_install():
    create_headstart_custom_fields()


def after_migrate():
    create_headstart_custom_fields()


def create_headstart_custom_fields():
    custom_fields = {
        "Customer": [
            {
                "fieldname": "headstart_section",
                "fieldtype": "Section Break",
                "label": "HeadStart Integrations",
                "insert_after": "disabled",
                "collapsible": 1,
            },
            {
                "fieldname": "headstart_espocrm_account_id",
                "fieldtype": "Data",
                "label": "EspoCRM Account ID",
                "insert_after": "headstart_section",
                "read_only": 1,
            },
            {
                "fieldname": "headstart_espocrm_contact_id",
                "fieldtype": "Data",
                "label": "EspoCRM Contact ID",
                "insert_after": "headstart_espocrm_account_id",
                "read_only": 1,
            },
        ],
        "Item": [
            {
                "fieldname": "headstart_marketplace_section",
                "fieldtype": "Section Break",
                "label": "HeadStart Marketplace",
                "insert_after": "description",
                "collapsible": 1,
            },
            {
                "fieldname": "headstart_publish_to_cms",
                "fieldtype": "Check",
                "label": "Publish to Strapi",
                "insert_after": "headstart_marketplace_section",
            },
            {
                "fieldname": "headstart_strapi_document_id",
                "fieldtype": "Data",
                "label": "Strapi Document ID",
                "insert_after": "headstart_publish_to_cms",
                "read_only": 1,
            },
            {
                "fieldname": "headstart_marketplace_enabled",
                "fieldtype": "Check",
                "label": "Marketplace Enabled",
                "insert_after": "headstart_strapi_document_id",
            },
            {
                "fieldname": "headstart_marketplace_category",
                "fieldtype": "Data",
                "label": "Marketplace Category",
                "insert_after": "headstart_marketplace_enabled",
            },
        ],
        "Sales Order": [
            {
                "fieldname": "headstart_section",
                "fieldtype": "Section Break",
                "label": "HeadStart",
                "insert_after": "customer",
                "collapsible": 1,
            },
            {
                "fieldname": "headstart_channel",
                "fieldtype": "Select",
                "label": "Channel",
                "options": "Storefront\nMarketplace\nManual\nAPI",
                "insert_after": "headstart_section",
            },
            {
                "fieldname": "headstart_external_order_id",
                "fieldtype": "Data",
                "label": "External Order ID",
                "insert_after": "headstart_channel",
            },
            {
                "fieldname": "headstart_espocrm_opportunity_id",
                "fieldtype": "Data",
                "label": "EspoCRM Opportunity ID",
                "insert_after": "headstart_external_order_id",
                "read_only": 1,
            },
            {
                "fieldname": "headstart_last_automation_event",
                "fieldtype": "Data",
                "label": "Last Automation Event",
                "insert_after": "headstart_espocrm_opportunity_id",
                "read_only": 1,
            },
        ],
        "Sales Invoice": [
            {
                "fieldname": "headstart_section",
                "fieldtype": "Section Break",
                "label": "HeadStart",
                "insert_after": "customer",
                "collapsible": 1,
            },
            {
                "fieldname": "headstart_external_invoice_id",
                "fieldtype": "Data",
                "label": "External Invoice ID",
                "insert_after": "headstart_section",
            },
        ],
        "Delivery Note": [
            {
                "fieldname": "headstart_section",
                "fieldtype": "Section Break",
                "label": "HeadStart Fulfillment",
                "insert_after": "customer",
                "collapsible": 1,
            },
            {
                "fieldname": "headstart_fulfillment_status",
                "fieldtype": "Select",
                "label": "Fulfillment Status",
                "options": "Pending\nPacked\nShipped\nDelivered\nCancelled",
                "insert_after": "headstart_section",
            },
        ],
    }

    create_custom_fields(custom_fields, ignore_validate=True)
    frappe.db.commit()
