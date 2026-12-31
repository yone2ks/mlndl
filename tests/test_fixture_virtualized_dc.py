"""valid_virtualized_dc.yaml: 層をまたいで読む見本 (仮想化 DC と VRF-lite)

見本が示したい 2 つの読み方を、参照をたどって確かめる。
- 冗長の組 (VRRP) の 2 台が、同じホストに載っている
- 1 本の物理リンクに、VRF ごとのセッションが 3 本載っている
- VM が vSwitch を通ってホストのどの vmnic から外へ出るか (ADR-0030)
"""

from __future__ import annotations

from pathlib import Path

from mlndl import parse_file
from mlndl.derive import bgp_session_views, vm_egress_paths
from mlndl.exporter import cytoscape
from mlndl.validator import validate_all

FIXTURE = Path(__file__).parent / "fixtures" / "valid_virtualized_dc.yaml"


def _topo():
    return parse_file(FIXTURE)


def test_valid_without_warnings_or_notes():
    result = validate_all(_topo())
    assert result.errors == [] and result.warnings == [] and result.notes == []


def test_vrrp_pair_shares_one_host():
    """tenant-a の FW の組 (VRRP group 110) は、2 台とも esxi-01 に載る (隠れた単一障害点)"""
    t = _topo()
    pair = {i.node for i in t.layer3.interfaces
            if any(g.mode == "vrrp" and g.group_id == 110 for g in i.gateway_redundancy or [])}
    assert pair == {"vfw-a1", "vfw-a2"}
    hosts = {n.attaches_to for n in t.layer1.nodes if n.id in pair}
    assert hosts == {"esxi-01"}


def test_three_vrfs_on_one_link():
    """link-tor1-border1 の上に、VRF ごとのセッションが 3 本"""
    t = _topo()
    on_link = [v for v in bgp_session_views(t) if v.transport and v.transport.link == "link-tor1-border1"]
    assert sorted(v.vrf or "default" for v in on_link) == ["default", "vrf-tenant-a", "vrf-tenant-b"]


def test_vm_egress_through_vswitch():
    """vfw-a1 の port1 は vSwitch を通り、esxi-01 の vmnic0 / vmnic1 から tor1 / tor2 へ出る (ADR-0030)"""
    paths = vm_egress_paths(_topo())["vfw-a1-port1"]
    assert {p.via for p in paths} == {"vsw-esxi01-prod"}
    assert {(p.uplink, p.vmnic, p.external_peer) for p in paths} == {
        ("vsw-esxi01-prod-uplink0", "esxi-01-vmnic0", "tor1-swp1"),
        ("vsw-esxi01-prod-uplink1", "esxi-01-vmnic1", "tor2-swp1"),
    }
    assert {p.uplink_lag for p in paths} == {"lag-vsw-esxi01-prod-uplink"}


def test_vswitch_uplinks_exported():
    """エクスポーターは vSwitch のアップリンクを attached_interfaces に出す (ADR-0030 D9)"""
    out = cytoscape.export(_topo())
    nodes = {n["data"]["id"]: n["data"] for n in out["nodes"]}
    ups = {a["id"]: a["attaches_to"]["interface"] for a in nodes["vsw-esxi01-prod"]["attached_interfaces"]}
    assert ups == {"vsw-esxi01-prod-uplink0": "esxi-01-vmnic0", "vsw-esxi01-prod-uplink1": "esxi-01-vmnic1"}
    attach = {(e["data"]["source"], e["data"]["target"]) for e in out["edges"] if e["data"]["type"] == "attaches_to"}
    assert {("vfw-a1", "esxi-01"), ("vfw-a2", "esxi-01")} <= attach
