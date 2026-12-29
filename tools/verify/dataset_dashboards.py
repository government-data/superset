"""The own dashboards' pure parts (config/qd_dataset_dashboards.py)
against the shipped generic dashboard: titles, UUIDs, the fixed and hidden
dataset filter, and the roles a sign-in gives. Run by tools/check.sh.

    python3 tools/verify/dataset_dashboards.py
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "config"))

import qd_dataset_dashboards as own  # noqa: E402


def main():
    generic = json.loads((ROOT / "assets/dashboards/qd-quality-es.yaml").read_text())
    assert generic["uuid"] == own.GENERIC_UUID, "the generic dashboard's UUID moved"

    rows = [("clientes", True, "Quality · Clientes"), ("clientes_b", True, "Quality · Clientes"),
            ("asesores", True, "Quality · Asesores"), ("oculto", False, "Quality · Oculto")]
    assert own.wanted(rows) == {"clientes": "Quality · Clientes (clientes)",
                                "clientes_b": "Quality · Clientes (clientes_b)",
                                "asesores": "Quality · Asesores"}, own.wanted(rows)
    assert own.dashboard_uuid("clientes") == own.dashboard_uuid("clientes")
    assert own.dashboard_uuid("clientes") != own.dashboard_uuid("asesores")

    meta = own.fixed_metadata(generic["metadata"], "clientes")
    ids = [f["id"] for f in meta["native_filter_configuration"]]
    assert own.FIXED_FILTER in ids and own.GENERIC_FILTER not in ids, ids
    fixed = next(f for f in meta["native_filter_configuration"] if f["id"] == own.FIXED_FILTER)
    assert fixed["defaultDataMask"]["filterState"]["value"] == ["clientes"]
    assert fixed["controlValues"]["defaultToFirstItem"] is False
    assert all(own.GENERIC_FILTER not in f.get("cascadeParentIds", [])
               for f in meta["native_filter_configuration"])
    assert meta[own.MARK] == "clientes"
    assert own.GENERIC_FILTER in [f["id"] for f in generic["metadata"]["native_filter_configuration"]]
    css = (ROOT / "image/head_custom_extra.html").read_text()
    assert 'NATIVE_FILTER-dataset_fixed' in css and own.FIXED_FILTER.endswith("dataset_fixed")

    roles = {n: NS(name=n) for n in ("QD Dataset clientes", "QD Dataset asesores")}
    user = NS(roles=[NS(name="QD Viewer"), NS(name="QD Dataset viejo")])
    assert own.grant(user, ["clientes", "sin_tablero"], roles.get)
    assert sorted(r.name for r in user.roles) == ["QD Dataset clientes", "QD Viewer"]
    assert not own.grant(user, ["clientes"], roles.get)
    print("dataset dashboards: OK")


if __name__ == "__main__":
    main()
