// Copyright (c) 2026, Innosphereconsulting and contributors
// For license information, please see license.txt

// Order Category For PO is mandatory once any sub assembly is subcontracted.
// The server checks the same rule on save.
frappe.ui.form.on("Production Plan", {
	setup(frm) {
		// only categories that have a Work Order series
		frm.set_query("custom_order_category", () => ({
			filters: [["Naming Category Series", "document_type", "=", "Work Order"]],
		}));
		// only categories that have a Purchase Order series
		frm.set_query("custom_order_category_for_po", () => ({
			filters: [["Naming Category Series", "document_type", "=", "Purchase Order"]],
		}));
	},

	refresh(frm) {
		toggle_po_category_reqd(frm);
	},

	// the sub assembly rows arrive from the server after this call returns
	get_sub_assembly_items(frm) {
		frappe.after_ajax(() => toggle_po_category_reqd(frm));
	},

	sub_assembly_items_remove(frm) {
		toggle_po_category_reqd(frm);
	},
});

frappe.ui.form.on("Production Plan Sub Assembly Item", {
	type_of_manufacturing(frm) {
		toggle_po_category_reqd(frm);
	},

	sub_assembly_items_add(frm) {
		toggle_po_category_reqd(frm);
	},
});

function toggle_po_category_reqd(frm) {
	const has_subcontract = (frm.doc.sub_assembly_items || []).some(
		(row) => row.type_of_manufacturing === "Subcontract"
	);
	frm.toggle_reqd("custom_order_category_for_po", has_subcontract);
}
