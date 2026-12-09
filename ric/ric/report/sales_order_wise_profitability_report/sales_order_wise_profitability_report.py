# Copyright (c) 2026, Innosphereconsulting and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters: dict | None = None):
	"""Return columns and data for the report."""
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)

	return columns, data


def execute_snapshot_report(filters: dict | None = None):
	"""Return columns and data for the snapshot report."""
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)

	return columns, data


def get_data(filters: dict) -> list[dict]:
	"""Return one row per finished good of each Production Plan, narrowed by the filters set."""
	query_data = frappe.db.sql("""
		SELECT
			ppi.sales_order AS sales_order,
			(
				SELECT cust.customer_name
				FROM `tabCustomer` cust
				WHERE cust.name = so.customer
			) AS customer,
			pp.name AS production_plan,
			ppi.item_code AS finished_good,
			(
				SELECT itm.item_name
				FROM `tabItem` itm
				WHERE itm.name = ppi.item_code
			) AS finished_good_name,
			ppi.ordered_qty AS qty,
			soi.rate AS so_rate,
			soi.amount AS so_amount,
			ppi.name AS ppi_line_item
		FROM
			`tabProduction Plan` pp
		LEFT JOIN
			`tabProduction Plan Item` ppi
				ON ppi.parent = pp.name
				AND ppi.parenttype = 'Production Plan'
				AND ppi.parentfield = 'po_items'
		LEFT JOIN
			`tabSales Order` so
				ON so.name = ppi.sales_order
		LEFT JOIN
			`tabSales Order Item` soi
				ON soi.name = ppi.sales_order_item
		{0}
		ORDER BY
			pp.name, ppi.idx
	""".format(validate_filters(filters)), filters, as_dict=1)
	calculated_data = calculate_and_modify_data(query_data)
	return calculated_data


def validate_filters(filters: dict) -> str:
	"""Build the WHERE clause; values are passed as query parameters, never joined into the SQL."""
	conditions = []

	if filters.get("sales_order"):
		conditions.append("ppi.sales_order = %(sales_order)s")
	if filters.get("production_plan"):
		conditions.append("pp.name = %(production_plan)s")
	if filters.get("finished_good"):
		conditions.append("ppi.item_code = %(finished_good)s")
	if filters.get("customer"):
		# the filter holds the Customer ID; the column still shows the customer name
		conditions.append("so.customer = %(customer)s")

	return ("WHERE " + " AND ".join(conditions)) if conditions else ""





def get_columns() -> list[dict]:
	"""Return columns for the report.

	One field definition per column, just like a DocType field definition.
	"""
	return [
		{
			"label": _("Sales Order"),
			"fieldname": "sales_order",
			"fieldtype": "Link",
			"options": "Sales Order",
		},
		{
			"label": _("Customer"),
			"fieldname": "customer",
			"fieldtype": "Data"
		},
		{
			"label": _("Production Plan"),
			"fieldname": "production_plan",
			"fieldtype": "Link",
			"options": "Production Plan",
		},
		{
			"label": _("Finished Good"),
			"fieldname": "finished_good",
			"fieldtype": "Link",
			"options": "Item",
		},
		{
			"label": _("Finished Good Name"),
			"fieldname": "finished_good_name",
			"fieldtype": "Data"
		},
		{
			"label": _("Qty"),
			"fieldname": "qty",
			"fieldtype": "Data"
		},
		{
			"label": _("Order Rate"),
			"fieldname": "so_rate",
			"fieldtype": "Float"
		},
		{
			"label": _("Order Value (ex GST)"),
			"fieldname": "so_amount",
			"fieldtype": "Float"
		},
		{
			"label": _("Work Order"),
			"fieldname": "work_order",
			"fieldtype": "Link",
			"options": "Work Order"
		},
		{
			"label": _("Stock Entry"),
			"fieldname": "stock_entry",
			"fieldtype": "Link",
			"options": "Stock Entry"
		},
		{
			"label": _("Component Cost"),
			"fieldname": "component_cost",
			"fieldtype": "Float"
		},
		{
			"label": _("Overhead Cost"),
			"fieldname": "overhead_cost",
			"fieldtype": "Float"
		},
		{
			"label": _("Total Cost"),
			"fieldname": "total_cost",
			"fieldtype": "Float"
		},
		{
			"label": _("Profit"),
			"fieldname": "profit",
			"fieldtype": "Float"
		},
		{
			"label": _("Profit %"),
			"fieldname": "profit_per",
			"fieldtype": "Percent"
		},
		{
			"label": _("Component % of Value"),
			"fieldname": "component_per_of_value",
			"fieldtype": "Percent"
		},
		{
			"label": _("Labour+OH+Misc % of Value"),
			"fieldname": "labouroh_misc_per_of_value",
			"fieldtype": "Percent"
		}
	]



@frappe.whitelist()
def calculate_and_modify_data(query_data):
	try:
		final_list = []
		for data in query_data:
			# fix 1: the report is sales order wise; plan rows made without a sales order are skipped
			if not data.get("sales_order"):
				continue

			temp_dict = data

			work_order = frappe.db.get_value("Work Order",
			    {
			        "sales_order": data.get("sales_order"),
			        "production_plan": data.get("production_plan"),
			        "production_plan_item": data.get("ppi_line_item"),
			        "docstatus": ["!=", 2],
			    },
			    "name",
			    order_by="creation desc",
			)

			work_order = frappe.db.get_value("Work Order",
			    {
			        "sales_order": data.get("sales_order"),
			        "production_plan": data.get("production_plan"),
			        "production_plan_item": data.get("ppi_line_item"),
			        "docstatus": ["!=", 2],
			    },
			    "name",
			    order_by="creation desc",
			)

			# fix 3: without a work order the filter becomes "work_order IS NULL" and would pick
			# any manufacture entry made without a work order, so skip the lookup
			stock_entry = None
			if work_order:
				stock_entry = frappe.db.get_value(
				    "Stock Entry",
				    {
				        "work_order": work_order,
				        "stock_entry_type": "Manufacture",
				        "docstatus": 1,
				    },
				    ["name", "total_outgoing_value"],
				    order_by="creation desc",
				    as_dict=True,
				)


			if stock_entry:
			    stock_entry["additional_costs"] = frappe.get_all(
			        "Landed Cost Taxes and Charges",
			        filters={
			            "parent": stock_entry.name,
			            "parenttype": "Stock Entry",
			            "parentfield": "additional_costs",
			        },
			        fields=["amount"],
			        order_by="idx asc",
			    )
			    oc_sum = 0
			    for oc in stock_entry.get("additional_costs"):
			    	# fix 4: an empty amount counts as 0
			    	oc_sum = oc_sum + (oc.get("amount") or 0)

			temp_dict["work_order"] = work_order
			
			if stock_entry:
				temp_dict["stock_entry"] = stock_entry.get("name")
				temp_dict["component_cost"] = stock_entry.get("total_outgoing_value") or 0
				temp_dict["overhead_cost"] = oc_sum
				temp_dict["total_cost"] = temp_dict["component_cost"] + oc_sum
			else:
				temp_dict["stock_entry"] = ""
				temp_dict["component_cost"] = 0
				temp_dict["overhead_cost"] = 0
				temp_dict["total_cost"] = 0



			# fix 1: a missing amount counts as 0
			so_amount = temp_dict.get("so_amount") or 0
			temp_dict["profit"] = so_amount - temp_dict.get("total_cost")

			# fix 2: no division when the order value is 0
			if so_amount > 0:
				temp_dict["profit_per"] = (temp_dict.get("profit") / so_amount)*100
				temp_dict["component_per_of_value"] = (temp_dict.get("component_cost") / so_amount)*100
				temp_dict["labouroh_misc_per_of_value"] = (temp_dict.get("overhead_cost") / so_amount)*100
			else:
				temp_dict["profit_per"] = 0
				temp_dict["component_per_of_value"] = 0
				temp_dict["labouroh_misc_per_of_value"] = 0
			final_list.append(temp_dict)
		return final_list
	except Exception as e:
		raise e