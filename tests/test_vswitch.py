"""ADR-0030: vSwitch を L1 の機器として書く

- D6 の 5 つの検査 (error の見本はそれぞれ狙った 1 つだけに当たる)
- D5 の導出 (載る先のホスト、L1 IF の載る先、VM が外へ出る経路)
- D9 のエクスポーターの attached_interfaces
- D10 の規約 (VM を別のホストに移すとき、直すのは VM の attaches_to とポートの node だけ)
"""

from __future__ import annotations

from pathlib import Path

import pytest

from mlndl import parse_file
from mlndl.constants import CANONICAL_ROLES, MANAGEMENT_AXIS_LABEL_KEYS
from mlndl.derive import l1_interface_supports, l1_node_hosts, vlan_endpoints, vm_egress_paths
from mlndl.exporter import cytoscape
from mlndl.parser import parse
from mlndl.validator import validate_all

FIXTURES = Path(__file__).parent / "fixtures"
KVM = FIXTURES / "valid_vswitch_kvm_sriov.yaml"
DC = FIXTURES / "valid_virtualized_dc.yaml"


# ── D6: 検査 ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("name, path, phrase", [
    ("invalid_vswitch_two_links.yaml", "layer1.links[1]", "L1 リンク 1 本の端にしかなれません"),
    ("invalid_vswitch_attaches_to_other_host.yaml", "layer1.interfaces[4].attaches_to.interface", "L1 IF が載る先は"),
    ("invalid_vswitch_two_stacks_same_base.yaml", "layer1.interfaces[3].attaches_to.interface", "載る別の機器の L1 IF は 1 つだけ"),
    ("invalid_vswitch_link_to_other_host.yaml", "layer1.links[2]", "同じホストの機器か、ホスト自身"),
    ("invalid_vswitch_stacked_and_linked.yaml", "layer1.links[1]", "L1 リンクの端にはなれません"),
])
def test_each_invalid_fixture_hits_one_check(name, path, phrase):
    result = validate_all(parse_file(FIXTURES / name))
    assert len(result.errors) == 1, [str(e) for e in result.errors]
    err = result.errors[0]
    assert err.path == path
    assert phrase in err.message
    assert "(ADR-0030 D6)" in err.message


@pytest.mark.parametrize("path", [KVM, DC])
def test_valid_fixtures_are_clean(path):
    result = validate_all(parse_file(path))
    assert result.errors == [] and result.warnings == [] and result.notes == []


def _kvm_text() -> str:
    return KVM.read_text()


def test_many_vfs_on_one_pf_are_allowed():
    """D6 (3) の例外: 同じ機器 (ホスト) の L1 IF は、1 つの PF にいくつでも載せられる"""
    text = _kvm_text().replace(
        "    - { id: kvm-01-enp2s0-mv0,",
        "    - { id: kvm-01-enp2s0-vf1, node: kvm-01, name: enp2s0v1, attaches_to: {interface: kvm-01-enp2s0} }\n"
        "    - { id: kvm-01-enp2s0-mv0,",
    )
    assert validate_all(parse(text)).errors == []


def test_vf_on_another_hosts_nic_is_rejected():
    """D6 (2): VF はホストの IF。別の機器の NIC には載せられない"""
    text = _kvm_text().replace(
        "{ id: kvm-01-enp2s0-vf0, node: kvm-01, name: enp2s0v0, attaches_to: {interface: kvm-01-enp2s0} }",
        "{ id: kvm-01-enp2s0-vf0, node: kvm-01, name: enp2s0v0, attaches_to: {interface: tor1-swp2} }",
    )
    errors = validate_all(parse(text)).errors
    assert any("L1 IF が載る先は" in e.message for e in errors)


# ── D5: 導出 ──────────────────────────────────────────────────────────────

def test_l1_node_hosts():
    hosts = l1_node_hosts(parse_file(KVM))
    assert hosts == {
        "vsw-kvm-01-br-ext": "kvm-01", "vsw-kvm-01-br-internal": "kvm-01",
        "vm-a": "kvm-01", "vm-b": "kvm-01", "vm-c": "kvm-01",
    }


def test_l1_interface_supports():
    assert l1_interface_supports(parse_file(KVM)) == {
        "kvm-01-enp2s0-vf0": "kvm-01-enp2s0",
        "kvm-01-enp2s0-mv0": "kvm-01-enp2s0",
        "vsw-kvm-01-br-ext-up0": "kvm-01-enp1s0",
    }


def test_egress_through_bridge_vf_and_macvtap():
    paths = vm_egress_paths(parse_file(KVM))
    view = {k: [(p.via, p.uplink, p.vmnic, p.external_peer) for p in v] for k, v in paths.items()}
    # bridge 経由: bridge のアップリンクから enp1s0 を通って tor1-swp1 へ
    assert view["vm-a-eth0"] == [("vsw-kvm-01-br-ext", "vsw-kvm-01-br-ext-up0", "kvm-01-enp1s0", "tor1-swp1")]
    # ホストの管理用の IF も同じ形で出る
    assert view["kvm-01-mgmt0"] == view["vm-a-eth0"]
    # VF / macvtap: vSwitch を通らず、線の相手の IF 自身が出口
    assert view["vm-b-eth0"] == [(None, "kvm-01-enp2s0-vf0", "kvm-01-enp2s0", "tor1-swp2")]
    assert view["vm-c-eth0"] == [(None, "kvm-01-enp2s0-mv0", "kvm-01-enp2s0", "tor1-swp2")]
    # アップリンクのない内部用の bridge からは外へ出ない
    assert "vm-b-eth1" not in paths and "vm-c-eth1" not in paths


def test_vlan_endpoints_reach_vms():
    """VLAN の端点は、vSwitch のポート・VF・macvtap の線の相手の VM の IP まで届く (D5)"""
    eps = vlan_endpoints(parse_file(KVM))
    reached = {(e.vlan, l3.id) for e in eps for l3 in e.l3_interfaces if e.resolution == "direct"}
    assert {("vlan-10", "vm-a-eth0-l3"), ("vlan-10", "kvm-01-mgmt0-l3"),
            ("vlan-100", "vm-b-eth0-l3"), ("vlan-100", "vm-c-eth0-l3")} <= reached


# ── D9: エクスポーター ────────────────────────────────────────────────────

def test_attached_interfaces_for_vf_and_macvtap():
    nodes = {n["data"]["id"]: n["data"] for n in cytoscape.export(parse_file(KVM))["nodes"]}
    host = {a["id"]: a["attaches_to"] for a in nodes["kvm-01"]["attached_interfaces"]}
    assert host == {
        "kvm-01-enp2s0-vf0": {"interface": "kvm-01-enp2s0", "interface_name": "enp2s0", "node": "kvm-01"},
        "kvm-01-enp2s0-mv0": {"interface": "kvm-01-enp2s0", "interface_name": "enp2s0", "node": "kvm-01"},
    }
    assert [a["id"] for a in nodes["vsw-kvm-01-br-ext"]["attached_interfaces"]] == ["vsw-kvm-01-br-ext-up0"]
    assert "attached_interfaces" not in nodes["vsw-kvm-01-br-internal"]


# ── D8・D10: 推奨語彙と規約 ──────────────────────────────────────────────

def test_vocabulary():
    assert "vswitch" in CANONICAL_ROLES
    assert "cluster" in MANAGEMENT_AXIS_LABEL_KEYS


def test_moving_a_vm_changes_only_its_host_and_ports():
    """D10: ポートの id にホスト名を入れなければ、VM を移すのは attaches_to とポートの node の書き換えだけ"""
    text = DC.read_text()
    vm = "device_type: fortigate_vm, attaches_to: esxi-01 }\n    - { id: vfw-a2"
    assert vm in text
    text = text.replace(vm, vm.replace("esxi-01", "esxi-02"), 1)
    for port in ("port-vfw-a1-port1", "port-vfw-a1-port2"):
        old = f"{{ id: {port}, node: vsw-esxi01-prod"
        assert old in text
        text = text.replace(old, f"{{ id: {port}, node: vsw-esxi02-prod")
    topo = parse(text)
    result = validate_all(topo)
    assert result.errors == [] and result.warnings == []
    assert {p.vmnic for p in vm_egress_paths(topo)["vfw-a1-port1"]} == {"esxi-02-vmnic0", "esxi-02-vmnic1"}
