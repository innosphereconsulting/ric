# Copyright (c) 2026, Innosphereconsulting and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def validate(doc, method=None):
	"""Order Category For PO is mandatory once any sub assembly is subcontracted."""
	has_subcontract = any(
		row.type_of_manufacturing == "Subcontract" for row in doc.get("sub_assembly_items")
	)
	if has_subcontract and not doc.get("custom_order_category_for_po"):
		frappe.throw(
			_("Order Category For PO is mandatory when any Sub Assembly Item has Manufacturing Type Subcontract."),
			title=_("Missing Field"),
		)
