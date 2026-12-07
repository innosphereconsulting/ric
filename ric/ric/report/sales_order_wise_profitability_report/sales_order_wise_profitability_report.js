// Copyright (c) 2026, Innosphereconsulting and contributors
// For license information, please see license.txt

frappe.query_reports["Sales Order wise Profitability Report"] = {
	filters: [
		{
			fieldname: "sales_order",
			label: __("Sales Order"),
			fieldtype: "Link",
			options: "Sales Order",
		},
		{
			fieldname: "production_plan",
			label: __("Production Plan"),
			fieldtype: "Link",
			options: "Production Plan",
		},
		{
			fieldname: "finished_good",
			label: __("Finished Good"),
			fieldtype: "Link",
			options: "Item",
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
	],
};
