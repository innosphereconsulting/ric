# Copyright (c) 2026, Innosphereconsulting and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import cint, flt
from frappe.utils.nestedset import get_descendants_of


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 180},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 150},
		{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 130},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 100},
		{"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 140},
		{"label": _("Stock in BUoM"), "fieldname": "stock_qty", "fieldtype": "Float", "width": 120},
		{"label": _("BUoM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 80},
		# units of different AUoMs (bags, drums) cannot be added up
		{"label": _("Stock in AUoM"), "fieldname": "alt_qty", "fieldtype": "Float", "width": 120, "disable_total": 1},
		{"label": _("AUoM"), "fieldname": "alternate_uom", "fieldtype": "Link", "options": "UOM", "width": 110},
		{"label": _("Batch ID"), "fieldname": "batch_no", "fieldtype": "Link", "options": "Batch", "width": 160},
		{"label": _("Expiry Date"), "fieldname": "expiry_date", "fieldtype": "Date", "width": 100},
		{"label": _("Conversion Factor"), "fieldname": "conversion_factor", "fieldtype": "Float", "width": 120, "disable_total": 1},
	]


def get_data(filters):
	precision = cint(frappe.db.get_default("float_precision")) or 3
	rows = get_batch_balances(filters)
	factors = get_conversion_factors({row.item_code for row in rows})

	data = []
	for row in rows:
		stock_qty = flt(row.stock_qty, precision)
		if not stock_qty:
			continue

		factor = flt(factors.get((row.item_code, row.alternate_uom)))
		row.stock_qty = stock_qty
		row.conversion_factor = factor or None
		row.alt_qty = flt(stock_qty / factor, precision) if factor else None
		data.append(row)

	data.sort(key=lambda d: (d.item_code, d.warehouse, d.expiry_date is None, d.expiry_date or "", d.batch_no))
	return data


def get_batch_balances(filters):
	"""Balance per company, warehouse and batch: the signed qty (stock UOM) of every submitted, uncancelled bundle entry."""
	sbe = frappe.qb.DocType("Serial and Batch Entry")
	sbb = frappe.qb.DocType("Serial and Batch Bundle")
	batch = frappe.qb.DocType("Batch")
	item = frappe.qb.DocType("Item")

	query = (
		frappe.qb.from_(sbe)
		.inner_join(sbb)
		.on(sbb.name == sbe.parent)
		.inner_join(batch)
		.on(batch.name == sbe.batch_no)
		.inner_join(item)
		.on(item.name == batch.item)
		.select(
			batch.item.as_("item_code"),
			batch.item_name,
			item.item_group,
			sbb.company,
			sbe.warehouse,
			item.stock_uom,
			batch.custom_alternate_uom.as_("alternate_uom"),
			sbe.batch_no,
			batch.expiry_date,
			Sum(sbe.qty).as_("stock_qty"),
		)
		.where((sbb.docstatus == 1) & (sbb.is_cancelled == 0) & (sbe.batch_no.isnotnull()) & (sbe.batch_no != ""))
		.groupby(
			sbb.company,
			sbe.warehouse,
			sbe.batch_no,
			batch.item,
			batch.item_name,
			item.item_group,
			item.stock_uom,
			batch.custom_alternate_uom,
			batch.expiry_date,
		)
		.having(Sum(sbe.qty) != 0)
	)

	if filters.company:
		query = query.where(sbb.company == filters.company)
	if filters.item_code:
		query = query.where(batch.item == filters.item_code)
	if filters.batch_no:
		query = query.where(sbe.batch_no == filters.batch_no)
	if filters.alternate_uom:
		query = query.where(batch.custom_alternate_uom == filters.alternate_uom)
	if filters.item_group:
		query = query.where(item.item_group.isin(with_descendants("Item Group", filters.item_group)))
	if filters.warehouse:
		query = query.where(sbe.warehouse.isin(with_descendants("Warehouse", filters.warehouse)))

	return query.run(as_dict=True)


def with_descendants(doctype, name):
	"""A group record (Item Group, Warehouse) stands for itself and everything under it."""
	if not frappe.db.exists(doctype, name):
		return [name]
	return [name, *get_descendants_of(doctype, name)]


def get_conversion_factors(item_codes):
	"""{(item, uom): conversion factor} from each Item's UOMs table."""
	if not item_codes:
		return {}

	return {
		(row.parent, row.uom): row.conversion_factor
		for row in frappe.get_all(
			"UOM Conversion Detail",
			filters={"parenttype": "Item", "parentfield": "uoms", "parent": ["in", list(item_codes)]},
			fields=["parent", "uom", "conversion_factor"],
		)
	}
