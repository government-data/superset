"""The owners' dashboard's "Registros por corregir" tab (core decision
0098, the user's rulings of 2026-12-08), over gold's
`v_chart_owner_records`: each client record that fails a rule at the
newest cut, with who the client is (document type and number, name, as
the dataset's mapping marks them), its last update in the source and the
record's fields' values. Personal data: Trino's row filter gives an
owner their own clients' rows (an owner_group supervisor their groups', a
delegate the codes delegated to them) and anyone else only the datasets
whose personal data they may see; a supervisor without it sees the
tab empty. Two charts:

- Registros por corregir: one row per client and failing rule, with the
  rule's field and its value now, the rule's text and severity;
- Datos del cliente: the clients as rows (who, last update, the fields
  they fail) and every field of their record as columns; its "Campos"
  filter narrows the columns. At most CLIENTS clients, the highest
  priority first: one owner's 22 000, or everyone's 400 000 by 122
  fields, would not fit a query nor a page. The dashboard's Asesor,
  Oficina and Documento filters are read inside the dataset's SQL, before
  that limit (Jinja, ENABLE_TEMPLATE_PROCESSING), so they choose which
  clients come.

Generic: no organisation's field names (they come from gold's map of the
record's values). Read by owners.py; the texts people read are the only
Spanish here.
"""

V, D, B, F = "VARCHAR", "DATE", "BIGINT", "DOUBLE"

COLUMNS = {
    "document_type": "Tipo de documento", "document_number": "Documento",
    "display_name": "Nombre", "last_update": "Última actualización",
    "rule": "Regla", "field": "Campo", "current_value": "Valor actual",
    "rule_text": "Descripción", "severity": "Severidad", "failures": "Reglas que falla",
    "record_field": "Campo del [[record]]", "record_value": "Valor",
    "failing_fields": "Campos con error",
}

# The dashboard's own CSS: the tab's two tables keep every cell on one
# line, so a column is as wide as its text (the user: "amplíe las columnas
# completas a su tamaño, se ven las columnas amontonadas") and a table
# wider than its chart scrolls sideways; the other tabs' tables wrap as
# before. image/head_custom_extra.html marks those two charts (class
# qd-wide, by their titles, TEXTS) and keeps their first four columns (who
# the client is, the last update) and the header in place as they scroll.
# The table chart's borders separate, not collapsed: with collapsed borders
# Chrome painted a scrolled column's text in the sliver between two frozen
# cells.
CSS = (".qd-wide table th,\n"
       ".qd-wide table td { white-space: nowrap !important; }\n"
       ".qd-wide table:not(.pvtTable) { border-collapse: separate !important;"
       " border-spacing: 0 !important; }\n"
       # "Campos con error" (the user: "hay que corregir la columna larga"):
       # at most two lines 300 px wide ending in "…", the whole list in the
       # cell's tooltip. The script copies the cell's text into
       # data-qd-short (and title); the cell's own text, which the pivot
       # owns, is hidden, and the copy drawn and clamped after it.
       ".qd-wide th[data-qd-short] { font-size: 0 !important;"
       " white-space: normal !important; vertical-align: top !important; }\n"
       ".qd-wide th[data-qd-short]::after { content: attr(data-qd-short);"
       " font-size: var(--qd-fs, 12px); display: -webkit-box;"
       " -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden;"
       " width: 300px; white-space: normal !important; overflow-wrap: anywhere;"
       " text-align: left; }\n"
       # The KPI tiles of "Mi calidad" are two columns wide: the filter
       # badge and the menu, with their gaps, left their titles ~60 px and
       # cut "Clientes", "Abiertos", "Vencidos" at 1440 px. Without the gaps
       # the titles fit (checked in the core's frame).
       ".header-controls { gap: 0 !important; }\n"
       ".header-controls > * { margin: 0 !important;"
       " padding-left: 0 !important; }\n")

# The most clients "Datos del cliente" shows at once (× their fields: a
# page's cells, a query's rows).
CLIENTS = 200

TEXTS = {
    "records": "Registros por corregir",
    "records_note": ("Cada [[record]] que falla una regla en el corte, con la regla, el campo y su "
                     "valor actual. Solo el último corte. Cada persona ve los [[records]] que tiene a cargo; "
                     "quien no lee datos personales los ve vacíos."),
    "values": "Datos del [[record]]",
    "values_note": ("Todos los campos de cada [[record]], con su última actualización y "
                    "los campos con error. En «Campos», elegir los necesarios. Muestra hasta "
                    f"{CLIENTS} [[records]], los de mayor prioridad: para ver otros, elegir «[[Owner]]», "
                    "«[[Group]]» o «Documento»."),
    "filter_fields": "Campos", "filter_document": "Documento",
}

RECORD_COLS = [("document_type", V), ("document_number", V), ("display_name", V),
               ("last_update", D), ("rule", V), ("field", V), ("current_value", V),
               ("rule_text", V), ("severity", V), ("failures", B)]
VALUE_COLS = [("document_type", V), ("document_number", V), ("display_name", V),
              ("last_update", D), ("failing_fields", V), ("record_field", V), ("record_value", V)]


def records_sql(owner, owner_group):
    """One row per client and failing rule; the rule's field, text and
    severity from the owner's rules (`v_chart_owner_fields`). Only the
    failing fields' values go through the join: with every field's (about
    a hundred per record) a reader of every owner's records went over
    Trino's 512 MB per query."""
    return ("SELECT t.dataset, t.cut, " + owner + ", " + owner_group + ",\n"
            "  t.document_type, t.document_number, t.display_name, t.last_update, u.rule,\n"
            "  f.field, element_at(t.field_values, f.field) AS current_value, f.rule_text,\n"
            "  f.severity, t.failures\n"
            "FROM (SELECT dataset, cut, owner, document_type, document_number, display_name,\n"
            "    last_update, rules, failures,\n"
            "    map_filter(field_values, (k, v) -> contains(fields, k)) AS field_values\n"
            "  FROM quality_gold.v_chart_owner_records) t\n"
            "CROSS JOIN UNNEST(t.rules) AS u (rule)\n"
            "LEFT JOIN quality_gold.v_chart_owner_fields f ON f.dataset = t.dataset\n"
            "  AND f.cut = t.cut AND f.owner = t.owner AND f.rule = u.rule\n"
            "LEFT JOIN quality_gold.v_owner_group o ON o.owner = t.owner")


def chosen(column, expr):
    """Jinja: ` AND expr IN (…)` with the values the dashboard's filter on
    `column` holds, nothing without. All of it inside `{{ }}`: with the
    tags taken out the SQL stays valid."""
    return ("{{ (\" AND " + expr + " IN \" ~ (filter_values('" + column + "')|where_in)) "
            "if filter_values('" + column + "') else \"\" }}")


def values_sql(owner, owner_group, no_owner="", no_group=""):
    """One row per client and field: every field of the record. The
    clients first, at most CLIENTS, the highest priority first, chosen by
    the Asesor, Oficina and Documento filters before the limit; then
    their fields, so a query reads CLIENTS records' maps at most."""
    who = f"CASE WHEN r.owner = '' THEN '{no_owner}' ELSE r.owner END"
    where = (chosen("owner", who) + chosen("owner_group", f"coalesce(ro.group_code, '{no_group}')")
             + chosen("document_number", "r.document_number"))
    return ("SELECT t.dataset, t.cut, " + owner + ", " + owner_group + ",\n"
            "  t.document_type, t.document_number, t.display_name, t.last_update,\n"
            "  array_join(t.fields, ', ') AS failing_fields, v.record_field, v.record_value\n"
            "FROM (SELECT r.dataset, r.cut, r.owner, r.document_type, r.document_number,\n"
            "    r.display_name, r.last_update, r.fields, r.field_values\n"
            "  FROM quality_gold.v_chart_owner_records r\n"
            "  LEFT JOIN quality_gold.v_owner_group ro ON ro.owner = r.owner\n"
            "  WHERE TRUE" + where + "\n"
            f"  ORDER BY r.priority DESC, r.document_number LIMIT {CLIENTS}) t\n"
            "CROSS JOIN UNNEST(t.field_values) AS v (record_field, record_value)\n"
            "LEFT JOIN quality_gold.v_owner_group o ON o.owner = t.owner")


def fields_sql(owner, owner_group):
    """The "Campos" filter's choices: each dataset's field names, one
    record's map per owner read, not every record's."""
    return ("SELECT t.dataset, t.cut, " + owner + ", " + owner_group + ", k.record_field\n"
            "FROM (SELECT dataset, cut, owner, arbitrary(map_keys(field_values)) AS names\n"
            "  FROM quality_gold.v_chart_owner_records GROUP BY dataset, cut, owner) t\n"
            "CROSS JOIN UNNEST(t.names) AS k (record_field)\n"
            "LEFT JOIN quality_gold.v_owner_group o ON o.owner = t.owner")


def tables(owner, owner_group, no_owner="", no_group=""):
    """(key, sql, columns) of the tab's datasets; `no_owner` and
    `no_group` are the names owners.py gives a blank owner and group."""
    return [("records", records_sql(owner, owner_group), RECORD_COLS),
            ("values", values_sql(owner, owner_group, no_owner, no_group), VALUE_COLS),
            ("record_fields", fields_sql(owner, owner_group), [("record_field", V)])]


def filters(lang):
    """(key, name, column, dataset key, required, parent, multi)."""
    return [("record_field", TEXTS["filter_fields"], "record_field",
             f"owner_record_fields_{lang}", False, None, True),
            ("document", TEXTS["filter_document"], "document_number",
             f"owner_records_{lang}", False, None, True)]


def titled(column):
    """A pivot's row or column header under its title (the pivot shows a
    plain column's name, not the dataset's title)."""
    return {"expressionType": "SQL", "sqlExpression": column, "label": COLUMNS[column]}


def pivot():
    """Clients as rows, their fields as columns; a value is text, so the
    aggregate lists it as it is."""
    return {"viz_type": "pivot_table_v2",
            "groupbyRows": [titled(c) for c in ("document_type", "document_number", "display_name",
                                                "last_update", "failing_fields")],
            "groupbyColumns": [titled("record_field")],
            "metrics": [{"expressionType": "SQL", "sqlExpression": "MAX(record_value)",
                         "label": COLUMNS["record_value"], "hasCustomLabel": True,
                         "optionName": "metric_record_value"}],
            "metricsLayout": "COLUMNS", "aggregateFunction": "List Unique Values",
            "adhoc_filters": [], "row_limit": 50000, "series_limit": 0,
            "order_desc": True, "rowOrder": "key_a_to_z", "colOrder": "key_a_to_z",
            "rowTotals": False, "colTotals": False, "rowSubTotals": False,
            "colSubTotals": False, "transposePivot": False, "combineMetric": False,
            "valueFormat": "SMART_NUMBER", "date_format": "%Y-%m-%d",
            "time_grain_sqla": "P1D", "temporal_columns_lookup": {COLUMNS["last_update"]: True},
            "currency_format": {}}


def charts(ch, table):
    """The tab's charts: `ch` and `table` are owners.py's."""
    return [
        ch("records", "records", "records", "records", 12, 70,
           table(["document_type", "document_number", "display_name", "last_update", "rule",
                  "field", "current_value", "rule_text", "severity"],
                 [("document_number", True), ("rule", True)], {}), TEXTS["records_note"]),
        ch("values", "records", "values", "values", 12, 70, pivot(), TEXTS["values_note"]),
    ]
