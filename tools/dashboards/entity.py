"""The data quality dashboard's entity tab and its profiling charts (core
decision 0089, point 7; the user guide's Formulaciones, sections 8 to 11
and 18), over gold's `v_chart_<id>`: the entities only as counts.
tools/dashboards/quality.py places them: the entity, bands and recency
charts in the "Entidad" tab, the profiling's in "Reglas y campos".

- the entities by ICD in bins of 0.05, coloured by band (lines at 0.75
  and 0.90 as the guide draws them: the bands' colours);
- each segment's entities by band, the largest segment on top;
- how the entities moved between bands since the previous cut, a 3 x 3
  table (previous cut down, this cut across);
- the records by the age of their update date at the cut, in the guide's
  bands, with the A each band gives a field that expires;
- the emptiest fields on top, and every field's profile in a table.

Spanish only. Read by generate.py and quality.py; the texts people read
are the only Spanish here.
"""

import quality as q

V, D, B, F = q.V, q.D, q.B, q.F
LANGS = q.LANGS

# The guide's bands (section 9) and the colours of the dimensions' bands.
BANDS = {"es": {"high": "1 · Buen estado (≥ 0,90)", "medium": "2 · Regular (0,75–0,90)",
                "low": "3 · Malo (< 0,75)"}}
BAND_COLOURS = {"high": "#1a7f37", "medium": "#d9a400", "low": "#c0392b"}
NO_SEGMENT = {"es": "(sin segmento)"}

# The recency bands (core's RECENCY_DAYS; the web's charts.recencyBand)
# and the A (guide, section 7: 0.5^(max(d, 0)/365)) each one gives.
RECENCY = {"es": [("b1", "1 · Posterior al corte", "1,00"),
                  ("b2", "2 · Hasta 30 días", "1,00–0,94"),
                  ("b3", "3 · 31–90 días", "0,94–0,84"),
                  ("b4", "4 · 91–180 días", "0,84–0,71"),
                  ("b5", "5 · 181 días – 1 año", "0,71–0,50"),
                  ("b6", "6 · 1–2 años", "0,50–0,25"),
                  ("b7", "7 · Más de 2 años", "< 0,25"),
                  ("empty", "8 · Sin fecha", "no tiene A")]}

COLUMNS = {"es": {
    "dataset": "Conjunto de datos", "cut": "Corte", "from_icd": "Tramo de ICD (desde)",
    "bin_label": "Tramo de ICD", "band_label": "Banda", "entities": "Entidades",
    "segment": "Segmento", "high": "Buen estado", "medium": "Regular", "low": "Malo",
    "band_entities": "Entidades en la banda", "from_band": "Banda (clave) en el corte anterior",
    "to_band": "Banda (clave) en este corte", "from_label": "Corte anterior",
    "to_label": "Este corte", "band": "Tramo (clave)", "records": "Registros",
    "position": "Orden", "age_label": "Antigüedad al corte", "a_range": "A del tramo",
    "field": "Campo", "empty": "Vacíos", "empty_share": "Porcentaje vacío",
    "distinct_values": "Valores distintos", "pattern": "Forma más común",
    "floating": "Número de punto flotante", "pattern_share": "Su porcentaje de los llenos",
    "empty_rank": "Orden (más vacío primero)"}}

TEXTS = {"es": {
    "icd": "Distribución del ICD por entidad",
    "icd_note": ("Entidades por tramos de 0,05 nombrados por su inicio; un ICD de 1,00 cuenta "
                 "en el último. Verde desde 0,90, ámbar entre 0,75 y 0,90, rojo por debajo."),
    "segments": "Estado de los datos por segmento",
    "segments_note": ("Las entidades de cada segmento por banda, el segmento más grande arriba. "
                      "Un segmento pequeño puede verse extremo con pocas entidades: mira su "
                      "conteo en la tabla."),
    "moves": "Cómo se movieron las entidades entre bandas",
    "moves_note": ("Corte anterior ↓ / este corte →. Solo las entidades con banda en los dos "
                   "cortes; en el primer corte evaluado no hay transiciones."),
    "age": "Antigüedad de la actualización",
    "age_note": ("Los registros por los días entre su fecha de actualización y la fecha del "
                 "corte, nunca hoy. «Sin fecha»: el campo vacío."),
    "age_table": "Antigüedad de la actualización (tabla, con su A)",
    "segments_table": "Estado por segmento (tabla)",
    "empty": f"Campos más vacíos (los {q.TOP} primeros)",
    "empty_note": "Proporción de registros con el campo vacío (nulo o solo espacios).",
    "profiling": "Perfilado de los campos (tabla)",
    "profiling_note": ("Por campo: vacíos, valores distintos y su forma más común (cada dígito "
                       "es 9 y cada letra A), con su porcentaje de los llenos. Solo formas, "
                       "nunca valores."),
    "entities_word": "Entidades", "records_word": "Registros",
    "empty_share_word": "Porcentaje vacío",
}}


def case(column, pairs, default):
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in pairs)
    return f"coalesce(CASE {column} {whens} END, {default})"


def band_case(column, lang):
    return case(column, BANDS[lang].items(), "NULL")


# Per dataset: its view's SELECT (after dataset and cut), its columns.
def tables(lang):
    bins = "replace(format('%.2f–%.2f', from_icd, from_icd + 0.05), '.', ',')"
    band_of_bin = ("CASE WHEN from_icd >= 0.9 THEN 'high' WHEN from_icd >= 0.75 THEN 'medium' "
                   "ELSE 'low' END")
    unpivot = ("CROSS JOIN UNNEST(ARRAY['high', 'medium', 'low'], ARRAY[high, medium, low]) "
               "AS u (band, band_entities)")
    rank = f"row_number() OVER ({q.PER} ORDER BY empty_share DESC NULLS LAST, field)"
    return {
        "icd_bins": ("v_chart_icd_distribution", "",
                     [("from_icd", F, "from_icd"), ("bin_label", V, bins),
                      ("band_label", V, band_case(band_of_bin, lang)),
                      ("entities", B, "entities")]),
        "segments": ("v_chart_bands_by_segment", unpivot,
                     [("segment", V, f"coalesce(segment, '{NO_SEGMENT[lang]}')"),
                      ("high", B, "high"), ("medium", B, "medium"), ("low", B, "low"),
                      ("entities", B, "entities"), ("band_label", V, band_case("u.band", lang)),
                      ("band_entities", B, "u.band_entities")]),
        "moves": ("v_chart_band_transitions", "",
                  [("from_band", V, "from_band"), ("to_band", V, "to_band"),
                   ("from_label", V, band_case("from_band", lang)),
                   ("to_label", V, band_case("to_band", lang)), ("entities", B, "entities")]),
        "age": ("v_chart_update_recency", "",
                [("band", V, "band"), ("records", B, "records"), ("position", B, "position"),
                 ("age_label", V, case("band", [(k, v) for k, v, _ in RECENCY[lang]], "band")),
                 ("a_range", V, case("band", [(k, a) for k, _, a in RECENCY[lang]], "NULL"))]),
        "profiling": ("v_chart_profiling", "",
                      [("field", V, "field"), ("records", B, "records"), ("empty", B, "empty"),
                       ("empty_share", F, "empty_share"),
                       ("distinct_values", B, "distinct_values"), ("pattern", V, "pattern"),
                       ("floating", "BOOLEAN", "floating"),
                       ("pattern_share", F, "pattern_share"), ("empty_rank", B, rank)]),
    }


def datasets():
    out = []
    for lang in LANGS:
        for key, (view, join, cols) in tables(lang).items():
            select = ",\n  ".join(["dataset", "cut"] + [f"{e} AS {c}" for c, _, e in cols])
            out.append({"key": f"{key}_{lang}", "name": f"qd_quality_{key}_{lang}",
                        "sql": f"SELECT {select}\nFROM quality_gold.{view} {join}".rstrip(),
                        "dttm": None,
                        "columns": [(c, ty, COLUMNS[lang][c])
                                    for c, ty in q.KEYS + [(c, ty) for c, ty, _ in cols]]})
    return out


def label_colours(lang):
    return {BANDS[lang][k]: v for k, v in BAND_COLOURS.items()}


def columns_bar(category, expr, label, groupby, fmt):
    """Vertical bars in the category's own order (its label sorts as the
    guide orders it), stacked by `groupby` when given."""
    return {**q.bars(category, expr, label, [], fmt, False, "high", groupby=groupby),
            "orientation": "vertical", "x_axis_sort": category, "x_axis_sort_asc": True,
            "show_legend": bool(groupby)}


def transitions(lang):
    t = COLUMNS[lang]
    return {"viz_type": "pivot_table_v2", "groupbyRows": ["from_label"],
            "groupbyColumns": ["to_label"], "metrics": [q.metric("SUM(entities)", t["entities"])],
            "metricsLayout": "COLUMNS", "adhoc_filters": [], "row_limit": 10000,
            "series_limit": 0, "aggregateFunction": "Sum", "rowTotals": True,
            "colTotals": True, "rowSubTotals": False, "colSubTotals": False,
            "transposePivot": False, "combineMetric": False, "valueFormat": ",d",
            "date_format": "smart_date", "rowOrder": "key_a_to_z", "colOrder": "key_a_to_z",
            "currency_format": {}, "allow_render_html": False, "conditional_formatting": []}


def charts(lang):
    """(tab, chart) pairs in order: the entity tab's, then the profiling's
    for the rules' tab."""
    t, c = TEXTS[lang], COLUMNS[lang]

    def ch(tab, key, dataset, row, width, height, params, note=None):
        return {"tab": tab, "key": f"entity_{key}", "title": t[key], "description": note,
                "dataset": f"{dataset}_{lang}", "row": row, "width": width, "height": height,
                "params": params}

    top = q.where(f"empty_rank <= {q.TOP}")
    return [
        ch("entity", "icd", "icd_bins", "icd", 8, 60,
           columns_bar("bin_label", "SUM(entities)", c["entities"], "band_label", ",d"),
           t["icd_note"]),
        ch("entity", "moves", "moves", "icd", 4, 60, transitions(lang), t["moves_note"]),
        ch("entity", "segments", "segments", "segments", 6, 70,
           q.bars("segment", "SUM(band_entities)", c["entities"], [], ",d", False, "high",
                  groupby="band_label"), t["segments_note"]),
        ch("entity", "age", "age", "segments", 6, 70,
           columns_bar("age_label", "SUM(records)", c["records"], None, ",d"), t["age_note"]),
        ch("entity", "segments_table", "segments", "tables", 6, 50,
           {**q.table(["segment", "high", "medium", "low", "entities"],
                      [("entities", False), ("segment", True)], {}),
            "adhoc_filters": [q.where(f"band_label = '{BANDS[lang]['high']}'")]}),
        ch("entity", "age_table", "age", "tables", 6, 50,
           q.table(["age_label", "records", "a_range"], [("position", True)], {})),
        ch("rules", "empty", "profiling", "profiling", 12, 70,
           q.bars("field", "MAX(empty_share)", c["empty_share"], [top], ".1%", True, "high"),
           t["empty_note"]),
        ch("rules", "profiling", "profiling", "profiling_table", 12, 60,
           q.table(["field", "empty", "empty_share", "distinct_values", "pattern",
                    "pattern_share"], [("empty_rank", True)],
                   {"empty_share": ".1%", "pattern_share": ".1%"}), t["profiling_note"]),
    ]
