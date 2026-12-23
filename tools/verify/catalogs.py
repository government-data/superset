"""The dataset catalogs' pure parts (config/qd_catalogs.py and
qd_reads.statement): a configuration release's neutral names read from the
catalog quality says each dataset's layers are in, nothing else touched,
idempotent; quality's document (its route's contract) read as it answers.
Run by tools/check.sh; with sqlglot (the image's), also qd_reads.tables_of.

    python3 tools/verify/catalogs.py
"""

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "config"))

import qd_catalogs as cat  # noqa: E402
import qd_reads  # noqa: E402

# Quality's route's answer as its contract test writes it
# (quality crates/quality/tests/dataset_catalogs.rs).
DOCUMENT = {"default": "gold_qd_lake", "datasets": [
    {"dataset": "asesores", "bucket": "datos-a", "catalog": "gold_datos_a",
     "schemas": ["asesores_bronze", "asesores_silver"]},
    {"dataset": "clientes", "bucket": "datos-b", "catalog": "gold_datos_b",
     "schemas": ["clientes_bronze", "clientes_silver"]},
    {"dataset": "detallado", "bucket": "qd-lake", "catalog": "gold_qd_lake",
     "schemas": ["detallado_bronze", "detallado_silver"]},
]}
WHERE = cat.places(DOCUMENT)

# One of Confiar's demo datasets, as its release writes it (two datasets,
# here in two buckets: each table from its own catalog).
CONFIAR = (
    "SELECT TipoPersona, Ciiu FROM (\n"
    "  SELECT 'Persona natural' AS TipoPersona, Ciiu FROM (SELECT * FROM \"clientes_silver\".\"clientes\" "
    "WHERE cut = (SELECT max(cut) FROM \"clientes_silver\".\"clientes\")) c\n"
    "  UNION ALL\n"
    "  SELECT 'Persona jurídica' AS TipoPersona, Ciiu FROM \"detallado_silver\".\"detallado\" d\n"
    ") u WHERE Ciiu IS NOT NULL AND $x = '\"clientes_silver\".\"clientes\"'")


def check(cond, what):
    if not cond:
        raise SystemExit(f"catalogs: {what}")


def fixed_cases():
    check(WHERE == {"asesores_bronze": "gold_datos_a", "asesores_silver": "gold_datos_a",
                    "clientes_bronze": "gold_datos_b", "clientes_silver": "gold_datos_b",
                    "detallado_bronze": "gold_qd_lake", "detallado_silver": "gold_qd_lake"}, WHERE)
    out, n = cat.resolve(CONFIAR, WHERE)
    check(n == 3, f"two names of clientes, one of detallado: {n}")
    check(out.count('"gold_datos_b"."clientes_silver"."clientes"') == 2, out)
    check('FROM "gold_qd_lake"."detallado_silver"."detallado" d' in out, "qd-lake's named too")
    check(out.endswith("'\"clientes_silver\".\"clientes\"'"), "a literal is never touched")
    check(cat.resolve(out, WHERE) == (out, 0), "resolved twice: the same")
    cases = {
        "SELECT * FROM clientes_silver.t": 'SELECT * FROM "gold_datos_b".clientes_silver.t',
        "SELECT * FROM CLIENTES_SILVER.T": 'SELECT * FROM "gold_datos_b".CLIENTES_SILVER.T',
        "SELECT * FROM gold.clientes_silver.t": 'SELECT * FROM "gold_datos_b".clientes_silver.t',
        'SELECT * FROM "gold_datos_b"."detallado_silver".t': 'SELECT * FROM "gold_qd_lake"."detallado_silver".t',
        "SELECT * FROM detallado_silver.t": 'SELECT * FROM "gold_qd_lake".detallado_silver.t',
        "SELECT * FROM gold.quality_gold.v": 'SELECT * FROM "gold_qd_lake".quality_gold.v',
        'SELECT * FROM "gold"."otro".t': 'SELECT * FROM "gold_qd_lake"."otro".t',
        "SELECT * FROM gold_qd_lake.quality_gold.v": "SELECT * FROM gold_qd_lake.quality_gold.v",
        "SELECT gold.x FROM t": "SELECT gold.x FROM t",
        "SELECT * FROM lake.clientes_silver.t": 'SELECT * FROM "lake_datos_b".clientes_silver.t',
        "SELECT * FROM lake_maint.asesores_bronze.t": 'SELECT * FROM "lake_maint_datos_a".asesores_bronze.t',
        "SELECT * FROM lake.quality_gold.findings": 'SELECT * FROM "lake_qd_lake".quality_gold.findings',
        'SELECT * FROM "lake_maint"."otro".t': 'SELECT * FROM "lake_maint_qd_lake"."otro".t',
        "SELECT * FROM lake_datos_a.clientes_silver.t": 'SELECT * FROM "lake_datos_b".clientes_silver.t',
        "SELECT * FROM lake_qd_lake.quality_gold.findings": "SELECT * FROM lake_qd_lake.quality_gold.findings",
        "SELECT lake.x FROM t": "SELECT lake.x FROM t",
        "SELECT * FROM quality_gold.v_rule_results": "SELECT * FROM quality_gold.v_rule_results",
        "SELECT * FROM x.clientes_silver.t": "SELECT * FROM x.clientes_silver.t",
        "-- clientes_silver.t\nSELECT 1": "-- clientes_silver.t\nSELECT 1",
        "/* clientes_silver.t */ SELECT 1": "/* clientes_silver.t */ SELECT 1",
        "SELECT {{ 'clientes_silver.t' }} FROM asesores_bronze.a":
            "SELECT {{ 'clientes_silver.t' }} FROM \"gold_datos_a\".asesores_bronze.a",
        "SELECT my_clientes_silver.t FROM y": "SELECT my_clientes_silver.t FROM y",
        "SELECT 1.5, clientes_silver": "SELECT 1.5, clientes_silver",
    }
    for sql, want in cases.items():
        got, _ = cat.resolve(sql, WHERE)
        check(got == want, f"{sql!r}: {got!r}")
    check(cat.resolve(CONFIAR, {}) == (CONFIAR, 0), "nothing listed: as written")
    check(cat.resolve("SELECT 1 FROM gold.s.t", {}) == ('SELECT 1 FROM "gold_qd_lake".s.t', 1), "1.4.x's gold")
    check(cat.physical("clientes_silver", None, WHERE) == "gold_datos_b", "physical")
    check(cat.physical("detallado_silver", "gold_datos_b", WHERE) == "gold_qd_lake", "physical to qd-lake")
    check(cat.physical("detallado_silver", None, WHERE) == "gold_qd_lake", "physical named")
    check(cat.physical("quality_gold", "gold", WHERE) == "gold_qd_lake", "physical of 1.4.x's gold")
    check(cat.physical("quality_gold", None, WHERE) is None, "quality_gold on the connection's")
    check(cat.physical("otro", "lake", WHERE) == "lake_qd_lake", "physical of 1.4.x's lake")
    check(cat.physical("otro", "src_x", WHERE) == "src_x", "physical of another catalog")
    check(cat.physical("clientes_silver", "lake", WHERE) == "lake_datos_b", "physical lake listed")
    check(cat.resolve_saved("SELECT * FROM gold.clientes_silver.t", "gold", "quality_gold", WHERE)
          == ('SELECT * FROM "gold_datos_b".clientes_silver.t', "gold_qd_lake"), "a saved query")
    check(cat.resolve_saved("SELECT * FROM t", None, "clientes_silver", WHERE)
          == ("SELECT * FROM t", "gold_datos_b"), "a saved query on a layer schema")
    check(cat.resolve_saved("", None, None, WHERE) == ("", None), "an empty tab")
    params = ('{"metrics": [{"expressionType": "SQL", "sqlExpression": '
              '"(SELECT max(x) FROM gold.clientes_silver.t)"}], "adhoc_filters": '
              '[{"sqlExpression": "a = \'gold.clientes_silver.t\'"}], "viz_type": "table"}')
    out = cat._resolve_json(params, WHERE)
    check(out is not None and '\\"gold_datos_b\\".clientes_silver.t' in out
          and "a = 'gold.clientes_silver.t'" in out, f"a chart's expressions: {out}")
    check(cat._resolve_json(out, WHERE) is None, "a chart resolved twice: unchanged")
    check(cat._resolve_json('{"viz_type": "table"}', WHERE) is None, "no expression: unchanged")
    qc = ('{"queries": [{"extras": {"where": "(EXISTS (SELECT 1 FROM gold.clientes_silver.t))", '
          '"having": "", "time_grain_sqla": "P1D"}}]}')
    out = cat._resolve_json(qc, WHERE)
    check(out is not None and '"gold_datos_b\\".clientes_silver.t' in out and '"having": ""' in out,
          "a query context's extras.where")
    check(cat._resolve_json(out, WHERE) is None, "a query context resolved twice: unchanged")
    check(cat._resolve_json('{"queries": [{"extras": {"where": ""}}]}', WHERE) is None,
          "an empty extras.where: unchanged")
    check(cat._resolve_json("not json sqlExpression", WHERE) is None, "not JSON: unchanged")
    check(cat.places({"datasets": [{"catalog": "bad\"x", "schemas": ["s"]}]}) == {}, "unsafe catalog")
    check(qd_reads.statement([(None, "s", "t"), ("gold_x", "s", 'q"t')])
          == 'EXPLAIN (TYPE VALIDATE) SELECT * FROM "s"."t" CROSS JOIN "gold_x"."s"."q""t"',
          "the readable check names each table's catalog")


FRAGMENTS = ["clientes_silver.t", '"clientes_silver"."t"', "Asesores_Silver.a", "detallado_silver.d",
             "gold.clientes_bronze.r", '"gold_datos_a"."detallado_silver".x', "quality_gold.v",
             "lake.asesores_silver.a", "lake_maint.clientes_bronze.b", "a.b", "x"]
FIXED = ["'clientes_silver.t'", "-- clientes_silver.t\n", "/* asesores_silver.a */",
         "{{ clientes_silver.t }}", "{% if asesores_silver.a %}{% endif %}"]


def randomized(rounds=2000):
    """Random statements of table names, literals, comments and Jinja: the
    fixed parts come out as they went in, a second pass changes nothing, and
    every listed name reads its own catalog."""
    rng = random.Random(20261223)
    for _ in range(rounds):
        parts = [rng.choice(FRAGMENTS + FIXED) for _ in range(rng.randint(1, 8))]
        sql = "SELECT * FROM " + " JOIN ".join(parts)
        out, _ = cat.resolve(sql, WHERE)
        for p in parts:
            if p in FIXED:
                check(p in out, f"{p!r} changed in {out!r}")
        check(cat.resolve(out, WHERE) == (out, 0), f"not idempotent: {sql!r}")
        check("clientes_silver.t" not in out.replace('"gold_datos_b".clientes_silver.t', "")
              .replace("'clientes_silver.t'", "").replace("-- clientes_silver.t", "")
              .replace("{{ clientes_silver.t }}", ""), f"a name left on gold: {out!r}")


def with_sqlglot():
    try:
        import sqlglot  # noqa: F401
    except ImportError:
        print("[NOTE] sqlglot not installed: qd_reads.tables_of skipped")
        return
    out, _ = cat.resolve(CONFIAR, WHERE)
    got = qd_reads.tables_of(out, None, "demo")
    check(got == {("gold_datos_b", "clientes_silver", "clientes"),
                  ("gold_qd_lake", "detallado_silver", "detallado")},
          got)
    check(qd_reads.tables_of("", "clientes_silver", "t", "gold_datos_b")
          == {("gold_datos_b", "clientes_silver", "t")}, "physical")


def main():
    fixed_cases()
    randomized()
    with_sqlglot()
    print("catalogs: OK")


if __name__ == "__main__":
    main()
