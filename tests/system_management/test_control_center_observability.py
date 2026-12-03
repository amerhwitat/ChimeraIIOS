import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def test_control_center_exposes_history_and_driver_rollback_surfaces():
    html=(ROOT/"web/system_control_center.html").read_text()
    js=(ROOT/"web/system_control_center.js").read_text()
    contract=json.loads((ROOT/"web/system_control_center.json").read_text())
    assert 'data-tab="drivers"' in html
    assert 'id="historyCharts"' in html
    assert "driver.rollback-request" in js
    assert "/api/system/history" in js
    assert contract["capabilities"]["driver_rollback"] is False
    assert contract["endpoints"]["history"] == "/api/system/history"

def test_dashboard_chart_metrics_have_source_attribution():
    dashboard=json.loads((ROOT/"system/observability/dashboard.json").read_text())
    assert dashboard["provenance"]["required"] == ["source","timestamp","confidence"]
    assert dashboard["provenance"]["unknown_values"] == "never fabricate"
    metrics={metric for panel in dashboard["panels"] for metric in panel["metrics"]}
    assert {"cpu.utilization","memory.utilization","network.rx_rate","network.tx_rate"} <= metrics

def test_driver_rollback_is_explicit_and_hash_verified():
    source=(ROOT/"drivers/python/driver_rollback.py").read_text()
    assert "explicit_user_approval" in source
    assert "verify_package" in source
    assert "activate_binding" in source
    assert "os.replace" in source
