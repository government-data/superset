"""The advisors' dashboard's "Registros por corregir" tab (core decision
0098, the user's rulings of 2026-12-08), over gold's
`v_chart_advisor_records`: each client record that fails a rule at the
newest cut, with who the client is (document type and number, name, as
the dataset's mapping marks them), its last update in the source and the
record's fields' values. Personal data: Trino's row filter gives an
advisor their own clients' rows (an office supervisor their offices', a
delegate the codes delegated to them) and anyone else only the datasets
whose personal data they may see; a supervisor without it sees the
tab empty. Two charts:

- Registros por corregir: one row per client and failing rule, with the
  rule's field and its value now, the rule's text and severity;
- Datos del cliente: the clients as rows and their fields as columns.
  The fields shown are the ones its "Campos" filter names; with none
  named, the fields of the rules each client fails, or every field when
  the "Documento" filter names clients (the dataset's Jinja reads both
  filters, ENABLE_TEMPLATE_PROCESSING).

Generic: no organisation's field names (they come from gold's map of the
record's values). Read by advisors.py; the texts people read are the only
Spanish here.
"""

V, D, B, F = "VARCHAR", "DATE", "BIGINT", "DOUBLE"

COLUMNS = {
    "document_type": "Tipo de documento", "document_number": "Documento",
    "display_name": "Nombre", "last_update": "Última actualización",
    "rule": "Regla", "field": "Campo", "current_value": "Valor actual",
    "rule_text": "Descripción", "severity": "Severidad", "failures": "Reglas que falla",
    "record_field": "Campo del registro", "record_value": "Valor",
}

TEXTS = {
    "records": "Registros por corregir",
    "records_note": ("Cada cliente que falla una regla en el corte, con la regla, el campo y su "
                     "valor actual. Solo el último corte. Ve los clientes que tiene a cargo; "
                     "quien no lee datos personales los ve vacíos."),
    "values": "Datos del cliente",
    "values_note": ("Los campos del registro de cada cliente. Elija en «Campos» los que necesita; "
                    "sin elegir, se muestran los campos de las reglas que falla, o todos si "
                    "elige clientes en «Documento»."),
    "filter_fields": "Campos", "filter_document": "Documento",
}

RECORD_COLS = [("document_type", V), ("document_number", V), ("display_name", V),
               ("last_update", D), ("rule", V), ("field", V), ("current_value", V),
               ("rule_text", V), ("severity", V), ("failures", B)]
VALUE_COLS = [("document_type", V), ("document_number", V), ("display_name", V),
              ("last_update", D), ("record_field", V), ("record_value", V)]


def records_sql(advisor, office):
    """One row per client and failing rule; the rule's field, text and
    severity from the advisor's rules (`v_chart_advisor_fields`). Only the
    failing fields' values go through the join: with every field's (about
    a hundred per record) a reader of every advisor's records went over
    Trino's 512 MB per query."""
    return ("SELECT t.dataset, t.cut, " + advisor + ", " + office + ",\n"
            "  t.document_type, t.document_number, t.display_name, t.last_update, u.rule,\n"
            "  f.field, element_at(t.field_values, f.field) AS current_value, f.rule_text,\n"
            "  f.severity, t.failures\n"
            "FROM (SELECT dataset, cut, advisor, document_type, document_number, display_name,\n"
            "    last_update, rules, failures,\n"
            "    map_filter(field_values, (k, v) -> contains(fields, k)) AS field_values\n"
            "  FROM quality_gold.v_chart_advisor_records) t\n"
            "CROSS JOIN UNNEST(t.rules) AS u (rule)\n"
            "LEFT JOIN quality_gold.v_chart_advisor_fields f ON f.dataset = t.dataset\n"
            "  AND f.cut = t.cut AND f.advisor = t.advisor AND f.rule = u.rule\n"
            "LEFT JOIN quality_gold.v_advisor_office o ON o.advisor = t.advisor")


def values_sql(advisor, office):
    """One row per client and field. Without a field or a client chosen,
    only the fields of the rules the client fails. Valid SQL with the
    Jinja tags taken out (the sign-in's dataset check parses it so)."""
    return ("SELECT t.dataset, t.cut, " + advisor + ", " + office + ",\n"
            "  t.document_type, t.document_number, t.display_name, t.last_update,\n"
            "  v.record_field, v.record_value\n"
            "FROM quality_gold.v_chart_advisor_records t\n"
            "CROSS JOIN UNNEST(t.field_values) AS v (record_field, record_value)\n"
            "LEFT JOIN quality_gold.v_advisor_office o ON o.advisor = t.advisor\n"
            "WHERE ({% if filter_values('record_field') or filter_values('document_number') %}"
            "TRUE OR {% endif %}contains(t.fields, v.record_field))")


def fields_sql(advisor, office):
    """The "Campos" filter's choices: each dataset's field names, one
    record's map per advisor read, not every record's."""
    return ("SELECT t.dataset, t.cut, " + advisor + ", " + office + ", k.record_field\n"
            "FROM (SELECT dataset, cut, advisor, arbitrary(map_keys(field_values)) AS names\n"
            "  FROM quality_gold.v_chart_advisor_records GROUP BY dataset, cut, advisor) t\n"
            "CROSS JOIN UNNEST(t.names) AS k (record_field)\n"
            "LEFT JOIN quality_gold.v_advisor_office o ON o.advisor = t.advisor")


def tables(advisor, office):
    """(key, sql, columns) of the tab's datasets."""
    return [("records", records_sql(advisor, office), RECORD_COLS),
            ("values", values_sql(advisor, office), VALUE_COLS),
            ("record_fields", fields_sql(advisor, office), [("record_field", V)])]


def filters(lang):
    """(key, name, column, dataset key, required, parent, multi)."""
    return [("record_field", TEXTS["filter_fields"], "record_field",
             f"advisor_record_fields_{lang}", False, None, True),
            ("document", TEXTS["filter_document"], "document_number",
             f"advisor_records_{lang}", False, None, True)]


def pivot():
    """Clients as rows, their fields as columns; a value is text, so the
    aggregate lists it as it is."""
    return {"viz_type": "pivot_table_v2",
            "groupbyRows": ["document_type", "document_number", "display_name", "last_update"],
            "groupbyColumns": ["record_field"],
            "metrics": [{"expressionType": "SQL", "sqlExpression": "MAX(record_value)",
                         "label": COLUMNS["record_value"], "hasCustomLabel": True,
                         "optionName": "metric_record_value"}],
            "metricsLayout": "COLUMNS", "aggregateFunction": "List Unique Values",
            "adhoc_filters": [], "row_limit": 10000, "series_limit": 0,
            "order_desc": True, "rowOrder": "key_a_to_z", "colOrder": "key_a_to_z",
            "rowTotals": False, "colTotals": False, "rowSubTotals": False,
            "colSubTotals": False, "transposePivot": False, "combineMetric": False,
            "valueFormat": "SMART_NUMBER", "date_format": "%Y-%m-%d",
            "time_grain_sqla": "P1D", "temporal_columns_lookup": {"last_update": True},
            "currency_format": {}}


def charts(ch, table):
    """The tab's charts: `ch` and `table` are advisors.py's."""
    return [
        ch("records", "records", "records", "records", 12, 70,
           table(["document_type", "document_number", "display_name", "last_update", "rule",
                  "field", "current_value", "rule_text", "severity"],
                 [("document_number", True), ("rule", True)], {}), TEXTS["records_note"]),
        ch("values", "records", "values", "values", 12, 70, pivot(), TEXTS["values_note"]),
    ]
