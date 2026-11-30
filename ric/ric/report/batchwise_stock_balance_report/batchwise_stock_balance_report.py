# Copyright (c) 2026, Innosphereconsulting and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import cint, cstr, flt
from frappe.utils.nestedset import get_descendants_of


# columns the Group By filter can group on; only AUoM for now
GROUPABLE = ("alternate_uom",)
# summed (or derived from sums) when rows merge; every other column keeps a value only if all merged rows share it
QTY_FIELDS = ("stock_qty", "alt_qty")
# shown only in the detailed report, hidden while Group By is applied
BATCH_ONLY_COLUMNS = ("batch_no", "expiry_date")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	precision = cint(frappe.db.get_default("float_precision")) or 3
	data = get_data(filters, precision)

	group_by = get_group_by(filters)
	if not group_by:
		return get_columns(), data

	return get_columns(grouped=True), merge_rows(data, group_by, precision)


def get_columns(grouped=False):
	"""All report columns; the grouped view leaves out the per-batch ones."""
	columns = [
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 180},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 150},
		{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 130},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 100},
		{"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 140},
		{"label": _("Stock in BUoM"), "fieldname": "stock_qty", "fieldtype": "Float", "width": 120},
		{"label": _("BUoM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 80},
		# units of different AUoMs (bags, drums) cannot be added up, so only Stock in BUoM is totalled
		{"label": _("Stock in AUoM"), "fieldname": "alt_qty", "fieldtype": "Float", "width": 120, "disable_total": 1},
		{"label": _("AUoM"), "fieldname": "alternate_uom", "fieldtype": "Link", "options": "UOM", "width": 110},
		{"label": _("Batch ID"), "fieldname": "batch_no", "fieldtype": "Link", "options": "Batch", "width": 160},
		{"label": _("Expiry Date"), "fieldname": "expiry_date", "fieldtype": "Date", "width": 100},
		{"label": _("Conversion Factor"), "fieldname": "conversion_factor", "fieldtype": "Float", "width": 120, "disable_total": 1},
	]
	if grouped:
		columns = [column for column in columns if column["fieldname"] not in BATCH_ONLY_COLUMNS]
	return columns


def get_group_by(filters):
	"""Group By filter as a list of known fieldnames, in the order the user picked them."""
	selected = filters.get("group_by") or []
	if isinstance(selected, str):
		selected = frappe.parse_json(selected) if selected.startswith("[") else [selected]
	return list(dict.fromkeys(field for field in selected if field in GROUPABLE))


def merge_rows(data, group_by, precision):
	"""One row per distinct value of the Group By columns, with all report columns kept.

	Stock in BUoM is summed. Stock in AUoM is summed only when the merged rows share one AUoM and
	every row could be converted; the conversion factor is shown as is, never summed. Any other
	column is left blank when the merged rows differ in it (e.g. Warehouse when an AUoM is in several).
	"""
	groups = {}
	for row in data:
		groups.setdefault(tuple(row.get(field) for field in group_by), []).append(row)

	fieldnames = [column["fieldname"] for column in get_columns(grouped=True) if column["fieldname"] not in QTY_FIELDS]
	result = []
	for rows in groups.values():
		merged = frappe._dict({field: shared_value(rows, field) for field in fieldnames})
		merged.stock_qty = flt(sum(flt(row.stock_qty) for row in rows), precision)
		# bags of different items are still bags, so one shared AUoM is enough to add them up
		same_unit = merged.alternate_uom and all(row.alt_qty is not None for row in rows)
		merged.alt_qty = flt(sum(flt(row.alt_qty) for row in rows), precision) if same_unit else None
		result.append(merged)

	result.sort(key=lambda d: tuple(cstr(d.get(field)) for field in group_by))
	return result


def shared_value(rows, fieldname):
	"""The value all merged rows have in common, else None (shown blank)."""
	values = {row.get(fieldname) for row in rows}
	return values.pop() if len(values) == 1 else None


def get_data(filters, precision):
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
