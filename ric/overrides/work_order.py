import frappe
from frappe import _
from frappe.model.naming import make_autoname


def autoname(doc, method=None):
	if not doc.get("custom_order_category"):
		return

	series = frappe.db.get_value(
		"Naming Category Series",
		{
			"parenttype": "Naming Category",
			"parent": doc.custom_order_category,
			"document_type": "Work Order",
		},
		"series",
	)
	if not series:
		frappe.throw(
			_("Naming Category {0} has no series for Work Order. Add it in the Naming Category.").format(
				frappe.bold(doc.custom_order_category)
			)
		)

	doc.naming_series = series
	doc.name = make_autoname(series, doc=doc)


def before_insert(doc, method=None):
	if doc.get("production_plan"):
		order_category = frappe.db.get_value("Production Plan", doc.production_plan, "custom_order_category")

		if order_category:
			doc.custom_order_category = order_category
