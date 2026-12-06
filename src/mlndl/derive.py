"""導出する関係 — 構文を足さず、既存の参照 (id) をたどって求める

  ethernet_segments(topology) Ethernet Segment の脚・機器・脚の L1 IF (ADR-0023)
  l1_node_hosts(topology)     L1 ノードが載るホスト (attaches_to の 1 段先。ADR-0030)
  l1_interface_supports(topology) L1 IF が載る L1 IF (attaches_to: {interface:} の 1 段。ADR-0030 D5)
  vm_egress_paths(topology)   VM の vNIC・ホストの vmk がホストの外へ出る経路 (ADR-0030 D5)
  vlan_endpoints(topology)    VLAN の端点 (ADR-0013 D7)
  vlan_svi_networks(topology) VLAN の SVI のサブネット
  vlan_port_nodes(topology)   VLAN のポートを持つ機器 (ADR-0026 D4)
  vlan_svi_nodes(topology)    VLAN の SVI を持つ機器 (ADR-0026 D4)
  l2vni_participants(topology) L2VNI の参加機器 (VTEP から。ADR-0014 D3)
  l2vni_node_vlans(topology)  L2VNI ごとの参加機器とその機器の VLAN (ADR-0026 D4)
  vlan_l2vnis(topology)       VLAN を載せた L2VNI (逆引き。ADR-0026)
  l3_attachments(topology)    L3 IF が何の上に載るか (ADR-0011 D11)
  l3_roles(topology)          L3 IF がほかから参照されている役割 (ADR-0011 D11)
  bgp_session_views(topology) BGP セッションの両端・AS・eBGP / iBGP・通り道 (ADR-0010 D7・D11)
  igp_adjacency_views(topology) OSPF / IS-IS の隣接の通り道 (ADR-0018 D4)
  end_path_labels(topology)   セッションの端ごとの通り道の呼び名 (食い違いのメッセージ用。ADR-0018 D6)

通り道は、両端の基盤が同じリンク / LAG でつながるか、同じ bridge に届くか (ADR-0018 D2)、
対になるトンネル IF か (ADR-0018 D3) で決める。

エクスポーターと validator が同じ関数を使う。参照先が存在しない id は黙って飛ばす
(存在の検査は validator の _check_refs が行う)。
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network
from typing import Literal

from .schema.control_plane import BgpInsideEndpoint, BgpInstance, BgpSession, IsisAdjacency, OspfAdjacency
from .schema.layer3 import L3Interface, TunnelInterface
from .schema.topology import MLNDLTopology

Resolution = Literal["direct", "tag_match", "ambiguous", "no_l3"]
Attachment = Literal["l1_interface", "lag", "vlan", "subinterface", "unattached"]
Role = Literal["update_source", "vtep_source"]


@dataclass
class VlanEndpoint:
    """VLAN の端点 — VLAN のポートの対向で、その VLAN のフレームを受ける機器の IF (ADR-0013 D7)

    - port_node: VLAN のポートを持つノード。端点はこのノードにローカル
    - node: 端点の機器
    - interfaces: 端点の L1 IF の id (bond のメンバーで複数の脚が届けば複数)
    - lag: 端点側の LAG (bond)。なければ None
    - tagged: ポートがフレームにタグを付けるか (native でない trunk_ports)
    - resolution: direct (参照で確定) / tag_match (タグの一致から推定) / ambiguous (候補が複数) / no_l3 (L3 IF なし)
    - l3_interfaces: 候補の L3 IF。direct / tag_match ならちょうど 1 つ
    """

    vlan: str
    port_node: str
    node: str
    interfaces: list[str]
    lag: str | None
    tagged: bool
    resolution: Resolution
    l3_interfaces: list[L3Interface] = field(default_factory=list)


@dataclass
class SegmentInfo:
    """Ethernet Segment の脚をたどった結果 (ADR-0023)

    - members: 脚 (LAG / L1 IF の id)。書いた順。参照先が未定義のものは除く
    - nodes: 脚の機器。書いた順で重複なし
    - legs: 脚の L1 IF。LAG はメンバーに展開する
    """

    members: list[str] = field(default_factory=list)
    nodes: list[str] = field(default_factory=list)
    legs: list[str] = field(default_factory=list)


def ethernet_segments(topology: MLNDLTopology) -> dict[str, SegmentInfo]:
    """Ethernet Segment の id → 脚・機器・脚の L1 IF。参照先が存在しない脚は飛ばす"""
    if not topology.layer1:
        return {}
    l1 = topology.layer1
    iface_node = {i.id: i.node for i in l1.interfaces}
    lags = {g.id: g for g in l1.lags}
    out: dict[str, SegmentInfo] = {}
    for es in l1.ethernet_segments:
        info = SegmentInfo()
        for m in es.members:
            if m.lag is not None and m.lag in lags:
                node, legs = lags[m.lag].node, list(lags[m.lag].members)
            elif m.interface is not None and m.interface in iface_node:
                node, legs = iface_node[m.interface], [m.interface]
            else:
                continue
            info.members.append(m.target)
            if node not in info.nodes:
                info.nodes.append(node)
            info.legs.extend(leg for leg in legs if leg not in info.legs)
        out[es.id] = info
    return out


def port_legs(port, topology: MLNDLTopology, segments: dict[str, SegmentInfo] | None = None) -> list[str]:
    """VLAN / bridge のポートが指す L1 IF。LAG はメンバーに、Ethernet Segment は脚の L1 IF に展開する"""
    lags = {g.id: g for g in topology.layer1.lags} if topology.layer1 else {}
    if port.ethernet_segment is not None:
        segs = segments if segments is not None else ethernet_segments(topology)
        info = segs.get(port.ethernet_segment)
        return list(info.legs) if info else []
    if port.lag is not None:
        return list(lags[port.lag].members) if port.lag in lags else []
    return [port.interface]


def l1_node_hosts(topology: MLNDLTopology) -> dict[str, str]:
    """L1 ノードの id → そのノードが載るホスト (attaches_to の 1 段先のノード。ADR-0030)

    attaches_to が文字列か {node:} で、参照先が定義済みのノードだけを入れる。連鎖はたどらない
    """
    if not topology.layer1:
        return {}
    node_ids = {n.id for n in topology.layer1.nodes}
    out: dict[str, str] = {}
    for node in topology.layer1.nodes:
        at = node.attaches_to
        host = at if isinstance(at, str) else (at.node if at is not None else None)
        if host is not None and host in node_ids:
            out[node.id] = host
    return out


def l1_interface_supports(topology: MLNDLTopology) -> dict[str, str]:
    """L1 IF の id → attaches_to: {interface:} の先の L1 IF の id (1 段だけ。ADR-0030 D5)

    vSwitch のアップリンク → vmnic、SR-IOV の VF / macvtap → PF / 親の vmnic。
    参照先が定義済みの L1 IF でないものは入れない (参照の検査は validator が行う)。LAG のメンバーは含めない
    """
    if not topology.layer1:
        return {}
    iface_ids = {i.id for i in topology.layer1.interfaces}
    out: dict[str, str] = {}
    for iface in topology.layer1.interfaces:
        at = iface.attaches_to
        target = getattr(at, "interface", None) if at is not None and not isinstance(at, str) else None
        if target is not None and target in iface_ids:
            out[iface.id] = target
    return out


@dataclass
class EgressPath:
    """L1 IF (VM の vNIC・ホストの vmk など) がホストの外へ出る経路の 1 本 (ADR-0030 D5)

    - source: 出発の L1 IF (線の端)
    - peer: 線の相手の L1 IF (vSwitch のポート、または VF / macvtap の IF)
    - via: 線の相手の機器 (vSwitch)。線の相手の IF 自身が出口 (VF / macvtap) なら None
    - uplink: 外に出る L1 IF (vSwitch のアップリンク、または VF / macvtap の IF 自身)
    - uplink_lag: uplink をメンバーに持つ LAG。なければ None
    - vmnic: uplink の attaches_to の先 (ホストの NIC)
    - external_link / external_peer: vmnic が端の L1 リンクとその対向の L1 IF。線がなければ None
    """

    source: str
    peer: str
    via: str | None
    uplink: str
    uplink_lag: str | None
    vmnic: str
    external_link: str | None
    external_peer: str | None


def vm_egress_paths(topology: MLNDLTopology) -> dict[str, list[EgressPath]]:
    """L1 IF の id → そこから線の相手を通ってホストの外へ出る経路 (ADR-0030 D5)

    role は読まない。線の相手の IF 自身が別の L1 IF に載っていれば (VF / macvtap) それが出口。
    載っていなければ、相手の機器の IF のうち別の機器の IF に載るもの (vSwitch のアップリンク) が出口で、
    LAG のメンバーならメンバーごとに 1 本ずつ返す。VLAN では絞らない (使う側で VLAN のポートと交差させる)。
    出口が 1 つもない L1 IF (物理スイッチのポート、vSwitch のポートの側から見た線など) は入れない
    """
    if not topology.layer1:
        return {}
    l1 = topology.layer1
    iface_node = {i.id: i.node for i in l1.interfaces}
    supports = l1_interface_supports(topology)
    peer, link_of = _l1_peers(topology)
    member_lag = {m: g.id for g in l1.lags for m in g.members}
    uplinks_of: dict[str, list[str]] = defaultdict(list)    # 機器 → 別の機器の IF に載る、その機器の IF
    for iface in l1.interfaces:
        t = supports.get(iface.id)
        if t is not None and iface_node[t] != iface.node:
            uplinks_of[iface.node].append(iface.id)

    def path(source: str, peer_if: str, via: str | None, uplink: str) -> EgressPath:
        vmnic = supports[uplink]
        ext = peer.get(vmnic)
        return EgressPath(source, peer_if, via, uplink, member_lag.get(uplink), vmnic,
                          link_of.get(frozenset((vmnic, ext))) if ext else None, ext)

    out: dict[str, list[EgressPath]] = {}
    for link in l1.links:
        for x, y in (link.endpoints, tuple(reversed(link.endpoints))):
            if x not in iface_node or y not in iface_node or x in supports:
                continue
            if y in supports:
                paths = [path(x, y, None, y)]
            else:
                via = iface_node[y]
                paths = [path(x, y, via, u) for u in uplinks_of.get(via, [])]
            if paths:
                out[x] = paths
    return out


def vlan_endpoints(topology: MLNDLTopology) -> list[VlanEndpoint]:
    """VLAN の端点を、ポート → L1 リンクの対向 → 対向の L3 IF の順にたどって求める (1 ホップ)"""
    if not topology.layer1 or not topology.layer2:
        return []
    l1 = topology.layer1
    l1ifs = {i.id: i for i in l1.interfaces}
    lags = {g.id: g for g in l1.lags}
    lags_of: dict[str, list[str]] = defaultdict(list)       # L1 IF id → それをメンバーに持つ LAG
    for g in l1.lags:
        for m in g.members:
            lags_of[m].append(g.id)
    peer: dict[str, str] = {}                                # L1 IF id → リンクの対向の L1 IF id
    for link in l1.links:
        a, b = link.endpoints
        peer[a], peer[b] = b, a
    subifs_on: dict[str, list] = defaultdict(list)           # 基盤 (L1 IF / LAG の id) → その上のサブ IF
    for si in topology.layer2.subinterfaces:
        subifs_on[si.attaches_to.target].append(si)
    l3_on: dict[str, list[L3Interface]] = defaultdict(list)  # attaches_to の参照先 id → L3 IF
    if topology.layer3:
        for iface in topology.layer3.interfaces:
            ref = iface.attachment_ref()
            if ref is not None:
                l3_on[ref].append(iface)

    segments = ethernet_segments(topology)
    result: list[VlanEndpoint] = []
    for vlan in topology.layer2.vlans:
        ports = [(pr, False) for pr in vlan.access_ports] + [(pr, not pr.native) for pr in vlan.trunk_ports]
        # ポートの脚 (LAG はメンバー、Ethernet Segment は脚の L1 IF に展開。ADR-0023)
        legs_of_port = [(pr, tagged, port_legs(pr, topology, segments)) for pr, tagged in ports]
        port_l1 = {x for _, _, legs in legs_of_port for x in legs}
        groups: dict[tuple[str, str, str], VlanEndpoint] = {}
        for pr, tagged, legs in legs_of_port:
            for x in legs:
                y = peer.get(x)
                if x not in l1ifs or y not in l1ifs:
                    continue
                # 対向もこの VLAN のポートなら、ポートを持つノード同士のリンク (D7 手順 3)
                if y in port_l1:
                    continue
                host = l1ifs[y].node
                host_lag = next((g for g in lags_of[y] if g in lags), None)
                key = (l1ifs[x].node, host, host_lag or y)
                ep = groups.get(key)
                if ep is None:
                    bases = [y] + ([host_lag] if host_lag else [])
                    if tagged:
                        cands = [l3 for b in bases for si in subifs_on[b] if si.vlan_id == vlan.vlan_id
                                 for l3 in l3_on[si.id]]
                    else:
                        cands = [l3 for b in bases for l3 in l3_on[b]]
                    resolution: Resolution = (
                        "no_l3" if not cands
                        else "ambiguous" if len(cands) > 1
                        else "tag_match" if tagged else "direct"
                    )
                    ep = VlanEndpoint(vlan.id, l1ifs[x].node, host, [], host_lag, tagged, resolution, cands)
                    groups[key] = ep
                    result.append(ep)
                if y not in ep.interfaces:
                    ep.interfaces.append(y)
    return result


def vlan_svi_networks(topology: MLNDLTopology) -> dict[str, list[IPv4Network | IPv6Network]]:
    """VLAN の id → その VLAN の SVI (attaches_to: {vlan:}) のサブネット"""
    nets: dict[str, list[IPv4Network | IPv6Network]] = defaultdict(list)
    if topology.layer3:
        for iface in topology.layer3.interfaces:
            if iface.attaches_to is None or iface.attaches_to.kind != "vlan":
                continue
            for addr in (iface.ip, iface.ipv6):
                if addr is not None and addr.network not in nets[iface.attaches_to.target]:
                    nets[iface.attaches_to.target].append(addr.network)
    return nets


def vlan_port_nodes(topology: MLNDLTopology,
                    segments: dict[str, SegmentInfo] | None = None) -> dict[str, set[str]]:
    """VLAN の id → ポートを持つ機器 (ADR-0013 D2・ADR-0026 D4)

    ポートは interface / lag / ethernet_segment (ES は脚の全機器)。VLAN の端点・エクスポーターの
    vlan_member エッジは、これだけを使う (SVI は数えない)
    """
    out: dict[str, set[str]] = defaultdict(set)
    if not topology.layer2:
        return out
    l1 = topology.layer1
    iface_node = {i.id: i.node for i in l1.interfaces} if l1 else {}
    lag_node = {g.id: g.node for g in l1.lags} if l1 else {}
    segs = segments if segments is not None else ethernet_segments(topology)
    for vlan in topology.layer2.vlans:
        out[vlan.id]                                         # ポートのない VLAN も空集合で載せる
        for pr in [*vlan.trunk_ports, *vlan.access_ports]:
            if pr.interface is not None and pr.interface in iface_node:
                out[vlan.id].add(iface_node[pr.interface])
            elif pr.lag is not None and pr.lag in lag_node:
                out[vlan.id].add(lag_node[pr.lag])
            elif pr.ethernet_segment is not None and pr.ethernet_segment in segs:
                out[vlan.id].update(segs[pr.ethernet_segment].nodes)
    return out


def vlan_svi_nodes(topology: MLNDLTopology) -> dict[str, set[str]]:
    """VLAN の id → その VLAN を attaches_to: {vlan:} で指す SVI の node (ADR-0026 D4)"""
    out: dict[str, set[str]] = defaultdict(set)
    if topology.layer3:
        for iface in topology.layer3.interfaces:
            if iface.attaches_to is not None and iface.attaches_to.kind == "vlan":
                out[iface.attaches_to.target].add(iface.node)
    return out


def l2vni_participants(topology: MLNDLTopology) -> dict[str, set[str]]:
    """L2VNI の id → 参加機器 (vteps の各 VTEP の sources の L3 IF の node。ADR-0014 D3)"""
    out: dict[str, set[str]] = {}
    if not topology.layer2:
        return out
    l3_node = {i.id: i.node for i in topology.layer3.interfaces} if topology.layer3 else {}
    vtep_nodes = {v.id: {l3_node[s] for s in v.sources if s in l3_node} for v in topology.layer2.vteps}
    for vx in topology.layer2.vxlans:
        if vx.type == "l2vni":
            out[vx.id] = set().union(*(vtep_nodes.get(t, set()) for t in vx.vteps))
    return out


def l2vni_node_vlans(topology: MLNDLTopology,
                     segments: dict[str, SegmentInfo] | None = None) -> dict[str, list[tuple[str, str]]]:
    """L2VNI の id → (参加機器, その機器の VLAN の id) の組 (ADR-0026 D4)

    その L2VNI の vlans に書いた VLAN のうち、ポートか SVI が参加機器にあるもの。
    VLAN が決まらない参加機器は含めない。1 台に 2 つの VLAN があれば両方を返す (validator が error にする)。
    並びは vlans の順、その中は機器の id の順
    """
    out: dict[str, list[tuple[str, str]]] = {}
    if not topology.layer2:
        return out
    ports = vlan_port_nodes(topology, segments)
    svis = vlan_svi_nodes(topology)
    participants = l2vni_participants(topology)
    for vx in topology.layer2.vxlans:
        if vx.type != "l2vni":
            continue
        members = participants.get(vx.id, set())
        out[vx.id] = [
            (node, vlan)
            for vlan in vx.vlans
            for node in sorted((ports.get(vlan, set()) | svis.get(vlan, set())) & members)
        ]
    return out


def vlan_l2vnis(topology: MLNDLTopology) -> dict[str, list[str]]:
    """VLAN の id → その VLAN を vlans に書いた L2VNI の id (書いた順。ADR-0026 D5 の逆引き)"""
    out: dict[str, list[str]] = defaultdict(list)
    if topology.layer2:
        for vx in topology.layer2.vxlans:
            if vx.type == "l2vni":
                for vlan in vx.vlans:
                    if vx.id not in out[vlan]:
                        out[vlan].append(vx.id)
    return out


# ── オーバーレイのドメイン (ADR-0029) ─────────────────────────────────────────

IMPLICIT_DOMAIN = ""
"""どの VTEP にも overlay_domain を書かないときの暗黙のドメイン (ADR-0029 D3)。id の文法に合わないので YAML の id と衝突しない"""


def vtep_overlay_domains(topology: MLNDLTopology) -> dict[str, str]:
    """VTEP の id → 属するオーバーレイのドメインの id。書いていなければ IMPLICIT_DOMAIN (ADR-0029 D3)"""
    if not topology.layer2:
        return {}
    return {v.id: v.overlay_domain or IMPLICIT_DOMAIN for v in topology.layer2.vteps}


def vtep_nodes(topology: MLNDLTopology) -> dict[str, set[str]]:
    """VTEP の id → 終端する機器 (sources の L3 IF の node。ADR-0014)"""
    if not topology.layer2:
        return {}
    l3_node = {i.id: i.node for i in topology.layer3.interfaces} if topology.layer3 else {}
    return {v.id: {l3_node[s] for s in v.sources if s in l3_node} for v in topology.layer2.vteps}


def _l2vnis(topology: MLNDLTopology) -> list:
    return [vx for vx in topology.layer2.vxlans if vx.type == "l2vni"] if topology.layer2 else []


def l2vni_overlay_domains(topology: MLNDLTopology) -> dict[str, list[str]]:
    """L2VNI の id → その vteps の VTEP が属するドメイン (vteps の順に初めて出た順。ADR-0029 D4)"""
    domain_of = vtep_overlay_domains(topology)
    out: dict[str, list[str]] = {}
    for vx in _l2vnis(topology):
        doms: list[str] = []
        for t in vx.vteps:
            d = domain_of.get(t)
            if d is not None and d not in doms:
                doms.append(d)
        out[vx.id] = doms
    return out


def l2vni_tunnel_pairs(topology: MLNDLTopology) -> dict[str, list[tuple[str, str, str]]]:
    """L2VNI の id → トンネルの対 (VTEP, VTEP, ドメイン) (ADR-0029 D4)

    同じ L2VNI の vteps にあり、同じドメインに属する VTEP どうしの順不同の対。ドメインをまたぐ対は出さない。
    暗黙のドメインの対も返す (ドメインは IMPLICIT_DOMAIN)。並びは vteps の順
    """
    domain_of = vtep_overlay_domains(topology)
    out: dict[str, list[tuple[str, str, str]]] = {}
    for vx in _l2vnis(topology):
        vteps = [t for t in dict.fromkeys(vx.vteps) if t in domain_of]
        out[vx.id] = [
            (a, b, domain_of[a])
            for i, a in enumerate(vteps) for b in vteps[i + 1:]
            if domain_of[a] == domain_of[b]
        ]
    return out


def l2vni_domain_gateways(topology: MLNDLTopology) -> dict[str, set[str]]:
    """L2VNI の id → その L2VNI の 2 つ以上のドメインに VTEP を持つ機器 (= BGW。ADR-0029 D4)

    L2VNI のドメインが 1 つ (暗黙のドメインだけを含む) なら空
    """
    domain_of = vtep_overlay_domains(topology)
    nodes_of = vtep_nodes(topology)
    out: dict[str, set[str]] = {}
    for vx in _l2vnis(topology):
        node_domains: dict[str, set[str]] = defaultdict(set)
        for t in vx.vteps:
            if t in domain_of:
                for n in nodes_of.get(t, set()):
                    node_domains[n].add(domain_of[t])
        out[vx.id] = {n for n, ds in node_domains.items() if len(ds) >= 2}
    return out


def vrf_l2vnis(topology: MLNDLTopology) -> dict[str, list[str]]:
    """VRF の id → その VRF の L2VNI (vlans のどれかの SVI がその VRF にある L2VNI。ADR-0029 D4)"""
    out: dict[str, list[str]] = defaultdict(list)
    if not topology.layer3:
        return out
    svi_vrfs: dict[str, set[str]] = defaultdict(set)      # VLAN の id → その VLAN の SVI の vrf
    for iface in topology.layer3.interfaces:
        if iface.attaches_to is not None and iface.attaches_to.kind == "vlan" and iface.vrf is not None:
            svi_vrfs[iface.attaches_to.target].add(iface.vrf)
    for vx in _l2vnis(topology):
        for vrf in sorted(set().union(*(svi_vrfs.get(v, set()) for v in vx.vlans))):
            out[vrf].append(vx.id)
    return out


def l3vni_overlay_domains(topology: MLNDLTopology) -> dict[str, list[str]]:
    """L3VNI の id → ドメイン。同じ VRF の L2VNI のドメインの和集合 (ADR-0029 D4)"""
    by_vrf = vrf_l2vnis(topology)
    l2_domains = l2vni_overlay_domains(topology)
    out: dict[str, list[str]] = {}
    if topology.layer2:
        for vx in topology.layer2.vxlans:
            if vx.type == "l3vni":
                doms: list[str] = []
                for l2 in by_vrf.get(vx.vrf, []):
                    doms += [d for d in l2_domains.get(l2, []) if d not in doms]
                out[vx.id] = doms
    return out


def l3vni_tunnel_pairs(topology: MLNDLTopology) -> dict[str, list[tuple[str, str, str]]]:
    """L3VNI の id → トンネルの対。同じ VRF の L2VNI のトンネルの対の和集合 (ADR-0029 D4)"""
    by_vrf = vrf_l2vnis(topology)
    l2_pairs = l2vni_tunnel_pairs(topology)
    out: dict[str, list[tuple[str, str, str]]] = {}
    if topology.layer2:
        for vx in topology.layer2.vxlans:
            if vx.type == "l3vni":
                pairs: list[tuple[str, str, str]] = []
                seen: set[frozenset[str]] = set()
                for l2 in by_vrf.get(vx.vrf, []):
                    for a, b, d in l2_pairs.get(l2, []):
                        if frozenset((a, b)) not in seen:
                            seen.add(frozenset((a, b)))
                            pairs.append((a, b, d))
                out[vx.id] = pairs
    return out


def outside_svi_subnet(endpoint: VlanEndpoint, svi_nets: dict[str, list[IPv4Network | IPv6Network]]) -> list[str]:
    """端点の IP のうち、その VLAN の同じアドレスファミリーの SVI のどのサブネットにも入らないもの (ADR-0013 D7 検査)"""
    if endpoint.resolution not in ("direct", "tag_match"):
        return []
    nets = svi_nets.get(endpoint.vlan, [])
    out: list[str] = []
    for addr in (endpoint.l3_interfaces[0].ip, endpoint.l3_interfaces[0].ipv6):
        if addr is None:
            continue
        same_af = [n for n in nets if n.version == addr.version]
        if same_af and not any(addr.ip in n for n in same_af):
            out.append(str(addr))
    return out


def l3_attachments(topology: MLNDLTopology) -> dict[str, Attachment]:
    """L3 IF の id → 何の上に載るか (ADR-0011 D11)

    attaches_to のキーで決め、name では決めない。attaches_to がなければ unattached
    (ループバックとはみなさない)
    """
    if not topology.layer3:
        return {}
    by_key: dict[str, Attachment] = {"interface": "l1_interface", "lag": "lag", "vlan": "vlan",
                                     "subinterface": "subinterface"}
    out: dict[str, Attachment] = {}
    for iface in topology.layer3.interfaces:
        at = iface.attaches_to
        out[iface.id] = "unattached" if at is None else by_key[at.kind]
    return out


def l3_roles(topology: MLNDLTopology) -> dict[str, list[Role]]:
    """L3 IF の id → ほかのエンティティから参照されている役割 (ADR-0011 D11)

    update_source: control_plane.routing_neighbors の BGP セッションの update_source が指している (ADR-0010)
    vtep_source:   layer2.vteps の sources が指している (ADR-0014)
    """
    roles: dict[str, list[Role]] = defaultdict(list)

    def add(l3_id: str | None, role: Role) -> None:
        if l3_id is not None and role not in roles[l3_id]:
            roles[l3_id].append(role)

    if topology.control_plane:
        for session in topology.control_plane.routing_neighbors:
            if isinstance(session, BgpSession):
                for end in (session.from_, session.to):
                    if isinstance(end, BgpInsideEndpoint):
                        add(end.update_source, "update_source")
    if topology.layer2:
        for vtep in topology.layer2.vteps:
            for src in vtep.sources:
                add(src, "vtep_source")
    return dict(roles)


# ---------------------------------------------------------------------------
# BGP セッション (ADR-0010)
# ---------------------------------------------------------------------------

@dataclass
class SessionEnd:
    """セッションの片端。トポロジー外の相手は node と l3_interface が None で、address を持つ

    l3_interface: update_source が指す L3 IF かトンネル IF (ADR-0018 D3)。どちらも id / node / ip / ipv6 / vrf を持つ
    """

    node: str | None
    l3_interface: L3Interface | TunnelInterface | None
    address: IPv4Address | IPv6Address | None
    local_as: int | None
    route_reflector_client: bool = False

    @property
    def unnumbered(self) -> bool:
        """update_source が ip も ipv6 も持たない L3 IF を指す (ADR-0010 D4)"""
        return self.l3_interface is not None and self.l3_interface.ip is None and self.l3_interface.ipv6 is None

    @property
    def transport_afs(self) -> set[int]:
        """セッションを張る IP のアドレスファミリー (4 / 6)。unnumbered なら空"""
        if self.address is not None:
            return {self.address.version}
        if self.l3_interface is None:
            return set()
        return {a.version for a in (self.l3_interface.ip, self.l3_interface.ipv6) if a is not None}


@dataclass
class TransportLink:
    """single-hop のセッションが流れる通り道。どれか 1 つだけを持つ

    - link: リンク 1 本
    - lags: 両端の LAG (from 側, to 側)
    - bridge: 両端が届く bridge (ADR-0018 D2)
    - tunnels: 対になるトンネル IF (from 側, to 側) (ADR-0018 D3)
    """

    link: str | None = None
    lags: list[str] = field(default_factory=list)
    bridge: str | None = None
    tunnels: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        """エクスポーターの transport_link の値 (ADR-0010 D11・ADR-0018 D5)"""
        if self.link:
            return {"link": self.link}
        if self.lags:
            return {"lag": list(self.lags)}
        if self.bridge:
            return {"bridge": self.bridge}
        return {"tunnel": list(self.tunnels)}


@dataclass
class BgpSessionView:
    """参照をたどって決めた BGP セッションの値。validator とエクスポーターが共有する (ADR-0010 D11)

    - instance: セッションが属するインスタンス (instance 省略時は、BGP のエントリがちょうど 1 つならそれ)
    - bgp_type: 両端の AS が決まれば ebgp / ibgp
    - transport: single-hop なら通り道。multihop・SVI・トポロジー外の相手なら None (D7)
    - transport_mismatch: 両端の update_source から導いた通り道が食い違う
    """

    index: int
    session: BgpSession
    instance: BgpInstance | None
    from_: SessionEnd
    to: SessionEnd
    bgp_type: Literal["ebgp", "ibgp"] | None
    transport: TransportLink | None
    transport_mismatch: bool

    @property
    def vrf(self) -> str | None:
        """インスタンスの VRF。None は default VRF"""
        return self.instance.vrf if self.instance else None


def bgp_session_views(topology: MLNDLTopology) -> list[BgpSessionView]:
    """control_plane.routing_neighbors の BGP セッションごとに、両端・AS・通り道を求める"""
    cp = topology.control_plane
    if cp is None:
        return []
    instances = {b.id: b for b in cp.bgp}
    only = cp.bgp[0] if len(cp.bgp) == 1 else None
    l3ifs = l3_and_tunnels(topology)
    basis = _l3_basis(topology)
    fabric = _Fabric(topology)

    views: list[BgpSessionView] = []
    for i, session in enumerate(cp.routing_neighbors):
        if not isinstance(session, BgpSession):
            continue
        inst = instances.get(session.instance) if session.instance else only
        as_of = {n.node: n.local_as for n in inst.nodes} if inst else {}

        def end(ep) -> SessionEnd:
            if isinstance(ep, BgpInsideEndpoint):
                return SessionEnd(ep.node, l3ifs.get(ep.update_source), None, as_of.get(ep.node),
                                  ep.route_reflector_client)
            return SessionEnd(None, None, ep.address, ep.local_as)

        a, b = end(session.from_), end(session.to)
        bgp_type = None
        if a.local_as is not None and b.local_as is not None:
            bgp_type = "ibgp" if a.local_as == b.local_as else "ebgp"
        transport, mismatch = None, False
        if a.l3_interface is not None and b.l3_interface is not None:
            transport, mismatch = _transport(basis.get(a.l3_interface.id), basis.get(b.l3_interface.id), fabric)
        views.append(BgpSessionView(i, session, inst, a, b, bgp_type, transport, mismatch))
    return views


@dataclass
class AdjacencyView:
    """OSPF / IS-IS の隣接の通り道 (ADR-0018 D4)。両端は interface の id (OSPF は L3 IF かトンネル IF、IS-IS は L1 IF)"""

    index: int
    session: OspfAdjacency | IsisAdjacency
    transport: TransportLink | None
    transport_mismatch: bool


def igp_adjacency_views(topology: MLNDLTopology) -> list[AdjacencyView]:
    """control_plane.routing_neighbors の OSPF / IS-IS の隣接ごとに、通り道を求める (BGP と同じ規則)"""
    cp = topology.control_plane
    if cp is None:
        return []
    basis = _l3_basis(topology)
    fabric = _Fabric(topology)
    l1ifs = {i.id for i in topology.layer1.interfaces} if topology.layer1 else set()
    views: list[AdjacencyView] = []
    for i, session in enumerate(cp.routing_neighbors):
        if isinstance(session, OspfAdjacency):
            a, b = basis.get(session.from_.interface), basis.get(session.to.interface)
        elif isinstance(session, IsisAdjacency):
            # IS-IS の interface は L1 IF。L3 IF から基盤をたどる 1 段を省く (ADR-0018 D2)
            a, b = (("l1", ep.interface, None) if ep.interface in l1ifs else None for ep in (session.from_, session.to))
        else:
            continue
        transport, mismatch = _transport(a, b, fabric)
        views.append(AdjacencyView(i, session, transport, mismatch))
    return views


def l3_and_tunnels(topology: MLNDLTopology) -> dict[str, L3Interface | TunnelInterface]:
    """update_source / OSPF の interface が指せるもの: L3 IF とトンネル IF (ADR-0018 D3)"""
    if not topology.layer3:
        return {}
    return {i.id: i for i in [*topology.layer3.interfaces, *topology.layer3.tunnel_interfaces]}


# L3 IF の基盤: ("l1", L1 IF id, タグ) / ("lag", LAG id, タグ) / ("vlan", VLAN id, None) / ("tunnel", トンネル IF id, None)。
# タグはサブ IF の vlan_id
_Basis = tuple[str, str, int | None]


def _l3_basis(topology: MLNDLTopology) -> dict[str, _Basis]:
    """L3 IF / トンネル IF の id → 何の上に載るか。サブ IF はその基盤 (L1 IF / LAG) とタグに展開する

    トンネル IF は 4 つ目の種類として足す (ADR-0018 D3)。l3_attachments (ADR-0011 D11) には入れない
    """
    if not topology.layer3:
        return {}
    attachments = l3_attachments(topology)
    subifs = {si.id: si for si in topology.layer2.subinterfaces} if topology.layer2 else {}
    out: dict[str, _Basis] = {}
    for iface in topology.layer3.interfaces:
        ref = iface.attachment_ref()
        kind = attachments.get(iface.id)
        if ref is None or kind == "unattached":
            continue
        if kind == "subinterface" and ref in subifs:
            base = subifs[ref].attaches_to
            out[iface.id] = ("lag" if base.kind == "lag" else "l1", base.target, subifs[ref].vlan_id)
        elif kind == "l1_interface":
            out[iface.id] = ("l1", ref, None)
        elif kind in ("lag", "vlan"):
            out[iface.id] = (kind, ref, None)
    for tun in topology.layer3.tunnel_interfaces:
        out[tun.id] = ("tunnel", tun.id, None)
    return out


def _l1_peers(topology: MLNDLTopology) -> tuple[dict[str, str], dict[frozenset[str], str]]:
    """L1 IF id → リンクの対向の L1 IF id、L1 IF の組 → リンク id"""
    peer: dict[str, str] = {}
    link_of: dict[frozenset[str], str] = {}
    if topology.layer1:
        for link in topology.layer1.links:
            x, y = link.endpoints
            peer[x], peer[y] = y, x
            link_of[frozenset((x, y))] = link.id
    return peer, link_of


def end_path_labels(topology: MLNDLTopology) -> dict[str, str]:
    """セッションの端 (L3 IF / トンネル IF / L1 IF) の id → その端から見た通り道の呼び名

    通り道の食い違いのメッセージで、両端がそれぞれ何の上にあるかを示すのに使う (ADR-0018 D6)
    """
    fabric = _Fabric(topology)
    bases: dict[str, _Basis | None] = {}
    if topology.layer1:
        bases.update({i.id: ("l1", i.id, None) for i in topology.layer1.interfaces})
    basis = _l3_basis(topology)
    bases.update({i: basis.get(i) for i in l3_and_tunnels(topology)})

    def label(b: _Basis | None) -> str:
        if b is None:
            return "なし (ループバック等)"
        kind, ref, tag = b
        if kind == "tunnel":
            return f"トンネル {ref}"
        if kind == "vlan":
            return f"VLAN {ref}"
        if kind == "lag":
            text = f"LAG {ref}"
        else:
            other = fabric.peer.get(ref)
            text = f"リンク {fabric.link_of[frozenset((ref, other))]}" if other else f"{ref} (リンクなし)"
        if tag is not None:
            text += f" のタグ {tag}"
        reached = sorted(fabric.reached_bridges(b))
        if reached:
            text += f" (bridge {' / '.join(reached)} に届く)"
        return text

    return {i: label(b) for i, b in bases.items()}


class _Fabric:
    """通り道を導くのに使う L1 のつながり・bridge・トンネル"""

    def __init__(self, topology: MLNDLTopology) -> None:
        self.peer, self.link_of = _l1_peers(topology)
        l1 = topology.layer1
        self.lag_members = {g.id: set(g.members) for g in l1.lags} if l1 else {}
        # L1 IF id → それをポートに持つ bridge (LAG のポートはメンバーに展開する)
        self.bridges_of: dict[str, set[str]] = defaultdict(set)
        if topology.layer2:
            segments = ethernet_segments(topology)
            for br in topology.layer2.bridges:
                for port in br.ports:
                    for leg in port_legs(port, topology, segments):
                        self.bridges_of[leg].add(br.id)
        self.tunnels = {t.id: t for t in topology.layer3.tunnel_interfaces} if topology.layer3 else {}

    def reached_bridges(self, basis: _Basis) -> set[str]:
        """基盤の L1 リンクの対向がポートになっている bridge (1 ホップ。ADR-0018 D2)"""
        legs = self.lag_members.get(basis[1], set()) if basis[0] == "lag" else {basis[1]}
        out: set[str] = set()
        for leg in legs:
            out |= self.bridges_of.get(self.peer.get(leg, ""), set())
        return out


def _transport(a: _Basis | None, b: _Basis | None, fabric: _Fabric) -> tuple[TransportLink | None, bool]:
    """両端の基盤から通り道を導く (ADR-0010 D7・ADR-0018 D2 / D3)。戻り値は (通り道, 食い違い)

    - トンネル IF: 両端が対になるトンネル IF なら通り道。片方だけトンネル IF、または対になっていなければ食い違い。
      どちらかが destination_ip (相手がトポロジー外) なら対を確かめられないので、導かず食い違いともしない
    - どちらかが基盤なし (ループバック等): multihop。食い違いとはしない
    - SVI: 通り道は決めない。両端とも SVI なら同じ VLAN でなければ食い違い (片方だけ SVI は、ルーテッド IF との接続として正当)
    - 直結の IF / LAG / サブ IF: 両端が同じリンク (または LAG のメンバーどうし) でつながり、タグが一致すれば single-hop。
      そうでなくても両端が同じ bridge に届けば single-hop (タグは比べない。タグ変換のある契約では違うのが正しい)。
      どちらでもなければ食い違い
    """
    if (a is not None and a[0] == "tunnel") or (b is not None and b[0] == "tunnel"):
        if a is None or b is None or a[0] != b[0]:
            return None, True
        x, y = fabric.tunnels.get(a[1]), fabric.tunnels.get(b[1])
        if x is None or y is None or x.destination_interface is None or y.destination_interface is None:
            return None, False
        if x.destination_interface == y.source and y.destination_interface == x.source:
            return TransportLink(tunnels=[a[1], b[1]]), False
        return None, True
    if a is None or b is None:
        return None, False
    if a[0] == "vlan" or b[0] == "vlan":
        return None, a[0] == b[0] == "vlan" and a[1] != b[1]
    direct = _direct(a, b, fabric)
    if direct is not None:
        return direct, False
    common = fabric.reached_bridges(a) & fabric.reached_bridges(b)
    if common:
        return TransportLink(bridge=sorted(common)[0]), False
    return None, True


def _direct(a: _Basis, b: _Basis, fabric: _Fabric) -> TransportLink | None:
    """両端が同じリンク (または LAG のメンバーどうし) でつながり、タグが一致すれば通り道"""
    if a[2] != b[2] or a[0] != b[0]:
        return None
    if a[0] == "l1":
        if fabric.peer.get(a[1]) != b[1]:
            return None
        link = fabric.link_of.get(frozenset((a[1], b[1])))
        return TransportLink(link=link) if link else None
    members_b = fabric.lag_members.get(b[1], set())
    if any(fabric.peer.get(m) in members_b for m in fabric.lag_members.get(a[1], set())):
        return TransportLink(lags=[a[1], b[1]])
    return None
