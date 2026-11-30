// Copyright (c) 2026, Innosphereconsulting and contributors
// For license information, please see license.txt

frappe.query_reports["Batchwise Stock Balance Report"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{
			fieldname: "item_code",
			label: __("Item Code"),
			fieldtype: "Link",
			options: "Item",
			get_query: () => ({ filters: { has_batch_no: 1 } }),
		},
		{
			fieldname: "item_group",
			label: __("Item Group"),
			fieldtype: "Link",
			options: "Item Group",
		},
		{
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
			get_query: () => {
				const company = frappe.query_report.get_filter_value("company");
				return { filters: { ...(company && { company }) } };
			},
		},
		{
			fieldname: "batch_no",
			label: __("Batch No"),
			fieldtype: "Link",
			options: "Batch",
			get_query: () => {
				const item = frappe.query_report.get_filter_value("item_code");
				return { filters: { ...(item && { item }) } };
			},
		},
		{
			fieldname: "alternate_uom",
			label: __("Alternate UOM"),
			fieldtype: "Link",
			options: "UOM",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		// Batch ID opens the Stock Ledger for that batch, as in Batch-Wise Balance History
		if (column.fieldname === "batch_no" && data && data.batch_no) {
			column.link_onclick =
				"frappe.query_reports['Batchwise Stock Balance Report'].open_stock_ledger(" +
				JSON.stringify({ batch_no: data.batch_no, company: data.company }) +
				")";
		}
		return default_formatter(value, row, column, data);
	},

	open_stock_ledger(data) {
		frappe.route_options = { company: data.company, batch_no: data.batch_no };
		frappe.set_route("query-report", "Stock Ledger");
	},
};
