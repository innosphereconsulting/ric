frappe.ui.form.on("Work Order", {
	setup(frm) {
		frm.set_query("custom_order_category", () => ({
			filters: [["Naming Category Series", "document_type", "=", "Work Order"]],
		}));
	},

	refresh(frm) {
		toggle_wo_series(frm);
	},

	custom_order_category(frm) {
		toggle_wo_series(frm);
	},
});

function toggle_wo_series(frm) {
	frm.toggle_display("naming_series", !frm.doc.custom_order_category);
}
