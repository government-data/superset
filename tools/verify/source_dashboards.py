"""The source dashboards' pure parts (config/qd_source_dashboards.py,
quality decision 0116) against the shipped generic dashboard: names,
UUIDs, the pre-filtered dataset and cut filters, and the roles a sign-in
gives. Run by tools/check.sh.

    python3 tools/verify/source_dashboards.py
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "config"))

import qd_dataset_dashboards as own  # noqa: E402
import qd_source_dashboards as src  # noqa: E402


def main():
    generic = json.loads((ROOT / "assets/dashboards/qd-quality-es.yaml").read_text())
    document = {"sources": [
        {"source": "sqlserver", "title": "Calidad · sqlserver", "datasets": ["clientes", "asesores"]},
        {"source": "vacia", "title": "Calidad · vacia", "datasets": []},
        {"source": "Mal-Nombre", "title": "x", "datasets": ["a"]},
        {"source": "pw_flujo", "datasets": ["ventas", "No-Dataset"]},
    ]}
    want = src.wanted(document)
    assert want == {"sqlserver": ("Calidad · sqlserver", ["asesores", "clientes"]),
                    "pw_flujo": ("Calidad · pw_flujo", ["ventas"])}, want
    assert src.dashboard_uuid("x") == src.dashboard_uuid("x")
    assert src.dashboard_uuid("x") != own.dashboard_uuid("x"), "never a dataset's own UUID"

    meta = src.source_metadata(generic["metadata"], "sqlserver", ["asesores", "clientes"])
    filters = {f["id"]: f for f in meta["native_filter_configuration"]}
    for fid in src.PREFILTERED:
        pre = filters[fid]["adhoc_filters"]
        assert pre[0]["subject"] == "dataset" and pre[0]["operator"] == "IN", pre
        assert pre[0]["comparator"] == ["asesores", "clientes"]
    assert filters[own.GENERIC_FILTER]["controlValues"]["defaultToFirstItem"] is True
    assert meta[src.MARK] == "sqlserver" and meta[src.MARK_DATASETS] == ["asesores", "clientes"]
    assert "adhoc_filters" not in json.dumps(generic["metadata"]), "the generic is left as is"

    assert src.sources_read({"sqlserver": ["asesores", "clientes"], "pw_flujo": ["ventas"]},
                            ["clientes", "otro"]) == ["sqlserver"]
    roles = {n: NS(name=n) for n in ("QD Source sqlserver", "QD Source pw_flujo")}
    user = NS(roles=[NS(name="QD Viewer"), NS(name="QD Source vieja"), NS(name="QD Dataset x")])
    assert src.grant(user, ["sqlserver", "sin_tablero"], roles.get)
    assert sorted(r.name for r in user.roles) == ["QD Dataset x", "QD Source sqlserver", "QD Viewer"]
    assert not src.grant(user, ["sqlserver"], roles.get)
    assert src.report_body({"sqlserver": ["clientes", "asesores"]}) == {
        "held": ["sqlserver"], "datasets": {"sqlserver": ["asesores", "clientes"]}, "error": None}
    assert src.report_body({}, "x" * 300)["error"] == "x" * 200
    print("source dashboards: OK")


if __name__ == "__main__":
    main()
