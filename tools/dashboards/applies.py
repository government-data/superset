"""What the data quality dashboard applies to (core decision 0103: no
orphan dashboards in BI), placed by tools/dashboards/quality.py:

- the dataset and cut filters' source: every cut with a run evaluated
  (rows in gold's `v_run_summary`), rules or not, so a dataset just mapped
  (a files source's too) is offered as soon as its first cut is done; its
  summary tab then says whether it has rules (`rules_defined`, below);
- on each tab whose charts need something of the dataset, a small table
  first that says, per chart of the tab, whether it applies to the chosen
  dataset and cut or "No aplica: requiere …" with what it needs, from
  gold's `v_dataset_charts` (chart, met, needs), which the evaluation
  writes per dataset and cut.

Superset has no per-chart conditional rendering: a chart the dataset does
not meet has no rows and draws Superset's own empty state. A row standing
in for the explanation cannot show in a tile or a line (no category to
name), and in a bar chart it would read as a zero; so the tab says it once,
above its charts, in a table every chart of the tab is named in. The
filters and the people's row filter (core decision 0089) apply to it as to
any chart: it reads a `SECURITY INVOKER` view keyed by dataset and cut.

Spanish only. Read by generate.py and quality.py; the texts people read
are the only Spanish here.
"""

import emails as m
import entity as e
import groups as g
import quality as q
import sfc as s

V, D, B = q.V, q.D, q.B
LANGS = q.LANGS

COLUMNS = {"es": {"dataset": "Conjunto de datos", "cut": "Corte", "chart": "Gráfico (clave)",
                  "opens_first": "Gráficos que aplican (orden del filtro)",
                  "cut_first": "Orden del filtro de cortes",
                  "met": "Aplica (sí o no)", "chart_label": "Gráfico", "state": "Estado",
                  "position": "Orden"}}

# What a chart needs, as people read it: a field role by its name in the
# mapping (as the core's texts name them), or measures declared.
NEEDS = {"es": {"rules": "reglas: definirlas en el formulario de mapeo",
                "measures": "medidas declaradas (measures)",
                "domain_resolves": "una regla aprobada de dominio de correo (domain_resolves)"}}
ROLE = {"es": "el rol "}
AND = {"es": " y "}
APPLIES = {"es": "Aplica"}
NOT_APPLIES = {"es": "No aplica: requiere "}

# Per tab, the catalog's charts it draws, in the order it draws them, and
# the name people read for each.
TABS = {
    # The summary's: whether the dataset has rules at all (a row of every
    # evaluated cut, not of `v_dataset_charts`).
    "summary": ("rules_defined",),
    "dimensions": ("dimensions_by_field", "dimensions_by_cut"),
    # The rules' tab: its e-mail section only (its other charts need nothing).
    "rules": ("email_domains",),
    "entity": ("icd_distribution", "band_transitions", "bands_by_segment", "update_recency"),
    "sfc": ("sfc_view",),
    "groups": ("groups_p_chart", "largest_groups", "groups_changed", "remediation_queues",
               "outliers_by_group", "psi_by_decile"),
}
LABELS = {"es": {
    "rules_defined": "Reglas del conjunto (conformidad, IGCD y fallos)",
    "dimensions_by_field": "Dimensiones del corte y por campo",
    "dimensions_by_cut": "Dimensiones en los últimos cortes",
    "icd_distribution": e.TEXTS["es"]["icd"],
    "band_transitions": e.TEXTS["es"]["moves"],
    "bands_by_segment": e.TEXTS["es"]["segments"],
    "update_recency": e.TEXTS["es"]["age"],
    "sfc_view": s.TEXTS["es"]["matrix"],
    "groups_p_chart": g.TEXTS["es"]["p_chart"],
    "largest_groups": g.TEXTS["es"]["largest"],
    "groups_changed": g.TEXTS["es"]["changed"],
    "remediation_queues": g.TEXTS["es"]["queues"],
    "outliers_by_group": g.TEXTS["es"]["outliers"],
    "psi_by_decile": g.TEXTS["es"]["psi"],
    "email_domains": m.TEXTS["es"]["table"].removesuffix(" (tabla)"),
}}

TEXTS = {"es": {
    "applies": "Qué gráficos de esta pestaña aplican al conjunto",
    "applies_note": ("Cada gráfico necesita algo del conjunto de datos (un rol en su mapeo, "
                     "medidas declaradas o una regla aprobada de un patrón). Uno que no aplica "
                     "aparece vacío: aquí se dice qué requiere."),
    "applies_rules": "Si aplica la sección de correos al conjunto",
    "applies_summary": "Si el conjunto tiene reglas",
}}


def quoted(text):
    return "'" + text.replace("'", "''") + "'"


# What applies to each evaluated cut: `v_dataset_charts`, and whether the
# dataset has rules (a cut of a dataset without any, as a files source's
# just mapped, has rows in `v_run_summary` and none in `v_rule_results`).
CHARTS = (
    "SELECT dataset, cut, chart, met, needs FROM quality_gold.v_dataset_charts\n"
    "UNION ALL\n"
    "SELECT s.dataset, s.cut, 'rules_defined' AS chart, r.dataset IS NOT NULL AS met,\n"
    "  ARRAY[CAST('rules' AS varchar)] AS needs\n"
    "FROM (SELECT DISTINCT dataset, cut FROM quality_gold.v_run_summary) s\n"
    "LEFT JOIN (SELECT DISTINCT dataset, cut FROM quality_gold.v_rule_results) r\n"
    "  ON r.dataset = s.dataset AND r.cut = s.cut")


def applies_select(lang):
    charts = [c for tab in TABS.values() for c in tab]
    label = " ".join(f"WHEN '{c}' THEN {quoted(LABELS[lang][c])}" for c in charts)
    order = " ".join(f"WHEN '{c}' THEN {n}" for n, c in enumerate(charts, 1))
    needs = " ".join(f"WHEN '{k}' THEN {quoted(v)}" for k, v in NEEDS[lang].items())
    need = f"CASE n {needs} ELSE {quoted(ROLE[lang])} || n END"
    return (
        "SELECT dataset, cut, chart, met,\n"
        f"  CASE chart {label} ELSE chart END AS chart_label,\n"
        f"  CASE WHEN met THEN {quoted(APPLIES[lang])}\n"
        f"    ELSE {quoted(NOT_APPLIES[lang])} || "
        f"array_join(transform(needs, n -> {need}), {quoted(AND[lang])}) END AS state,\n"
        f"  CASE chart {order} END AS position\n"
        f"FROM ({CHARTS}) c")


# The filters' source, each dataset and cut with how many of the
# dashboard's charts apply to it (`opens_first`), and a tie broken by name
# (the first in the alphabet a little higher): the dataset filter lists the
# datasets by it, the most first, and the dashboard opens on that one, not
# on the first in the alphabet (a reference without key fields, whose tabs
# would mostly say "No aplica").
# `cut_first` orders the cut filter: the dataset's place in the dataset
# filter first (its highest `opens_first`, in 1/10000 steps), then the cut's
# day. Superset picks the cut filter's first value from its own query
# before the dataset filter's value reaches it (the cascade comes later and
# is only shown, never applied, until someone presses Apply): sorted by
# date alone that first value is the newest cut of any dataset, and when
# the dataset the dashboard opens on has no cut that day every chart said
# "No data". Sorted by `cut_first` the unfiltered first value is the newest
# cut of the dataset the dashboard opens on, the one the cascade then
# shows; within one dataset it is still the newest cut first.
RUNS = (
    "SELECT dataset, cut, opens_first,\n"
    "  CAST(round(max(opens_first) OVER (PARTITION BY dataset) * 10000) AS bigint) * 100000\n"
    "    + date_diff('day', DATE '1970-01-01', cut) AS cut_first\n"
    "FROM (SELECT r.dataset, r.cut,\n"
    "  coalesce(a.met, 0) + dense_rank() OVER (ORDER BY r.dataset DESC) / 10000.0 AS opens_first\n"
    "FROM (SELECT DISTINCT dataset, cut FROM quality_gold.v_run_summary) r\n"
    "LEFT JOIN (SELECT dataset, cut, count_if(met) AS met FROM quality_gold.v_dataset_charts\n"
    "  GROUP BY dataset, cut) a ON a.dataset = r.dataset AND a.cut = r.cut) runs")
# The dataset filter's order: a dataset's newest count across its cuts.
OPENS_FIRST = {"metric_name": "opens_first", "expression": "MAX(opens_first)"}
# The cut filter's order (above).
CUT_FIRST = {"metric_name": "cut_first", "expression": "MAX(cut_first)"}


def datasets():
    out = []
    for lang in LANGS:
        c = COLUMNS[lang]
        out.append({"key": f"runs_{lang}", "name": f"qd_quality_runs_{lang}", "sql": RUNS,
                    "dttm": None, "metrics": [{**OPENS_FIRST, "verbose_name": c["opens_first"]},
                                                {**CUT_FIRST, "verbose_name": c["cut_first"]}],
                    "columns": [(k, ty, c[k]) for k, ty in
                                q.KEYS + [("opens_first", "DOUBLE"), ("cut_first", "BIGINT")]]})
        cols = q.KEYS + [("chart", V), ("met", "BOOLEAN"), ("chart_label", V), ("state", V),
                         ("position", B)]
        out.append({"key": f"applies_{lang}", "name": f"qd_quality_applies_{lang}",
                    "sql": applies_select(lang), "dttm": None,
                    "columns": [(k, ty, c[k]) for k, ty in cols]})
    return out


def charts(lang, tab):
    """The applicability table of `tab`, first in it: one row per chart."""
    t = TEXTS[lang]
    inside = ", ".join(f"'{c}'" for c in TABS[tab])
    params = {**q.table(["chart_label", "state"], [("position", True)], {}),
              "adhoc_filters": [q.where(f"chart IN ({inside})")], "include_search": False,
              "show_cell_bars": False}
    return [{"tab": tab, "key": f"applies_{tab}", "title": t.get(f"applies_{tab}", t["applies"]),
             "description": t["applies_note"], "dataset": f"applies_{lang}",
             "row": "applies", "width": 12, "height": 14 + 6 * len(TABS[tab]),
             "params": params}]
