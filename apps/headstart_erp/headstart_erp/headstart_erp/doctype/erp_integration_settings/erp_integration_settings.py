import frappe


def get_settings():
    return frappe.get_single("ERP Integration Settings")
