// Copyright (c) 2026, Innosphereconsulting and contributors
// For license information, please see license.txt

frappe.query_reports["Batchwise Stock Balance Report"] = {
	// Group By choices: label is what the user sees, value is the fieldname sent to the server
	group_by_columns: [
		{ value: "alternate_uom", label: __("AUoM"), description: "" },
	],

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
		{
			// empty = the detailed report; picked columns = rows merged per distinct value, all columns kept
			fieldname: "group_by",
			label: __("Group By"),
			fieldtype: "MultiSelectList",
			get_data: (txt) => {
				const search = (txt || "").toLowerCase();
				return frappe.query_reports["Batchwise Stock Balance Report"].group_by_columns.filter((c) =>
					c.label.toLowerCase().includes(search)
				);
			},
		},
	],

	onload(report) {
		// A Group By value restored from the URL is rebuilt by Frappe from the bare fieldname, so the
		// dropdown would show "alternate_uom". Put the labelled options back in its place, and drop
		// values that are no longer offered (an old link may still carry group_by=["item_code"]).
		const group_by = report.get_filter("group_by");
		const columns = this.group_by_columns;
		group_by.values = group_by.values.filter((value) => columns.some((c) => c.value === value));
		group_by._options = columns.slice();
		group_by._selected_values = columns.filter((c) => group_by.values.includes(c.value));
		group_by.update_status();
	},

	formatter(value, row, column, data, default_formatter) {
		// the total row has no data; only Stock in BUoM is totalled, the untotalled columns show empty, not 0
		if (!data && ["alt_qty", "conversion_factor"].includes(column.fieldname)) {
			return "";
		}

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
