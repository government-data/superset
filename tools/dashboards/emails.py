"""The data quality dashboard's e-mail section, at the end of its "Reglas y
campos" tab (core decision 0097: e-mail domains checked by DNS), over
gold's `v_chart_email_domains`: per e-mail field a `domain_resolves` rule
checks, each domain of the records the rule evaluates, with its records
and its state (resolves, does not resolve, unknown; a value without a
domain apart) and the resolver's reason. Domains only, never an address.
tools/dashboards/quality.py places it after its applicability table
(tools/dashboards/applies.py). Read from left to right, then down:

- the share of the evaluated e-mails whose domain does not resolve;
- the domains that do not resolve with the most records;
- every domain with its state, reason and records, the search box
  filtering by state (or any text).

A domain with fewer than FEWEST records could name a person through a
corporate domain: the core counts those of a field and state in one row,
shown as "otros (menos de 5 registros)".

Spanish only. Read by generate.py and quality.py; the texts people read
are the only Spanish here.
"""

import quality as q

V, B, F = q.V, q.B, q.F
LANGS = q.LANGS

# The core's threshold (quality_rules_trino::EMAIL_DOMAINS_FEWEST).
FEWEST = 5

STATES = {"es": {"does_not_resolve": "No resuelve", "resolves": "Resuelve",
                 "unknown": "Desconocido", "no_domain": "Sin dominio"}}
# The table's order: what fails first.
STATE_ORDER = ("does_not_resolve", "unknown", "no_domain", "resolves")
OTHERS = {"es": f"otros (menos de {FEWEST} registros)"}
NO_DOMAIN = {"es": "(sin dominio)"}
# The resolver's reasons (the engine's DNS lookup), as people read them.
REASONS = {"es": {
    "mx": "Tiene registro MX", "a": "Sin MX; tiene registro A",
    "aaaa": "Sin MX; tiene registro AAAA", "null_mx": "MX nulo: no recibe correo",
    "nxdomain": "El dominio no existe (NXDOMAIN)", "no_records": "Sin registros MX, A ni AAAA",
    "timeout": "El DNS no respondió a tiempo", "servfail": "El DNS falló (SERVFAIL)",
    "refused": "El DNS rechazó la consulta (REFUSED)",
    "no_resolver": "La instalación no tiene DNS de salida",
    "not_ascii": "Dominio con caracteres no ASCII", "budget": "Sin revisar: se agotó el tiempo",
}}
NO_REASON = {"es": {"grouped": "(varios dominios)", "no_domain": "El valor no tiene @dominio",
                    "unchecked": "Aún no revisado"}}

COLUMNS = {"es": {
    "dataset": "Conjunto de datos", "cut": "Corte", "field": "Campo",
    "domain": "Dominio (clave)", "domain_label": "Dominio", "state": "Estado (clave)",
    "state_label": "Estado", "state_order": "Orden del estado", "reason": "Motivo (clave)",
    "reason_label": "Motivo", "records": "Registros", "domains": "Dominios",
    "grouped": "Agrupado (sí o no)", "domain_rank": "Orden (más registros primero)",
    "share": "Correos cuyo dominio no resuelve"}}

TEXTS = {"es": {
    "tile": "Correos cuyo dominio no resuelve",
    "tile_note": ("De los correos que evalúan las reglas de dominio (domain_resolves), la "
                  "proporción cuyo dominio no resuelve por DNS. Un registro con dos campos de "
                  "correo cuenta dos veces."),
    "bars": f"Dominios que no resuelven (los {q.TOP} con más registros)",
    "bars_note": (f"Registros por dominio que no resuelve, sumados entre campos. Los dominios "
                  f"con menos de {FEWEST} registros van juntos en «{OTHERS['es']}»: uno así "
                  "podría señalar a una persona."),
    "table": "Dominios de correo revisados (tabla)",
    "table_note": ("Por campo y dominio: su estado, el motivo del DNS y sus registros. Para filtrar "
                   "por estado, escribirlo en la búsqueda («No resuelve», «Desconocido», "
                   "«Sin dominio», «Resuelve»). Desconocido no falla la regla."),
}}


def case(column, names, default):
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in names.items())
    return f"CASE {column} {whens} ELSE {default} END"


def domains_sql(lang):
    """The rows with their labels and, per state, each domain's rank by its
    records summed over the fields. Native filters wrap this query, so the
    windows are per dataset and cut."""
    none = NO_REASON[lang]
    reason = (f"CASE WHEN grouped THEN '{none['grouped']}' "
              f"WHEN state = 'no_domain' THEN '{none['no_domain']}' "
              f"WHEN reason IS NULL THEN '{none['unchecked']}' "
              f"ELSE {case('reason', REASONS[lang], 'reason')} END")
    order = " ".join(f"WHEN '{s}' THEN {n}" for n, s in enumerate(STATE_ORDER, 1))
    return (
        "SELECT dataset, cut, field, domain, domain_label, state, state_label, state_order,\n"
        "  reason, reason_label, records, domains, grouped,\n"
        f"  dense_rank() OVER ({q.PER}, state ORDER BY domain_records DESC, domain_label) "
        "AS domain_rank\n"
        "FROM (SELECT *, sum(records) OVER (PARTITION BY dataset, cut, state, domain_label) "
        "AS domain_records\n"
        "  FROM (SELECT dataset, cut, field, domain, state, reason, records, domains, grouped,\n"
        f"    CASE WHEN grouped THEN '{OTHERS[lang]}' WHEN domain IS NULL "
        f"THEN '{NO_DOMAIN[lang]}' ELSE domain END AS domain_label,\n"
        f"    {case('state', STATES[lang], 'state')} AS state_label,\n"
        f"    CASE state {order} END AS state_order,\n"
        f"    {reason} AS reason_label\n"
        "    FROM quality_gold.v_chart_email_domains) e) t")


COLS = [("field", V), ("domain", V), ("domain_label", V), ("state", V), ("state_label", V),
        ("state_order", B), ("reason", V), ("reason_label", V), ("records", B),
        ("domains", B), ("grouped", "BOOLEAN"), ("domain_rank", B)]


def datasets():
    return [{"key": f"email_{lang}", "name": f"qd_quality_email_domains_{lang}",
             "sql": domains_sql(lang), "dttm": None,
             "columns": [(k, ty, COLUMNS[lang][k]) for k, ty in q.KEYS + COLS]}
            for lang in LANGS]


def tile(lang):
    expr = ("SUM(CASE WHEN state = 'does_not_resolve' THEN records ELSE 0 END) "
            "/ CAST(NULLIF(SUM(records), 0) AS DOUBLE)")
    return {**q.tile(expr, COLUMNS[lang]["share"], ".1%"), "adhoc_filters": []}


def charts(lang):
    """The e-mail section's charts, in order, in the rules' tab."""
    t, c = TEXTS[lang], COLUMNS[lang]

    def ch(key, row, width, height, params):
        return {"tab": "rules", "key": f"email_{key}", "title": t[key],
                "description": t[f"{key}_note"], "dataset": f"email_{lang}", "row": row,
                "width": width, "height": height, "params": params}

    bars = q.bars("domain_label", "SUM(records)", c["records"],
                  [q.where("state = 'does_not_resolve'"), q.where(f"domain_rank <= {q.TOP}")],
                  ",d", False, "high")
    table = {**q.table(["field", "domain_label", "state_label", "reason_label", "records",
                        "domains"], [("state_order", True), ("records", False),
                                     ("domain_label", True)], {}),
             "show_cell_bars": False}
    return [
        ch("tile", "email", 4, 70, tile(lang)),
        ch("bars", "email", 8, 70, bars),
        ch("table", "email_table", 12, 60, table),
    ]
