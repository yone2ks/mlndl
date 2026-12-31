"""Cytoscape.js JSON エクスポーター (ndl-viz 向け)

設計方針:
  - L1 が常時表示の基盤レイヤー
  - L2 / L3 / 制御プレーン (BGP / OSPF / IS-IS) は L1 ノードに重ねるオーバーレイ
  - 全エッジの source/target は L1 ノード ID を直接参照（prefix なし）
  - ノードは L1 の `node` タイプのみ。L3 IP・VRF・VLAN 情報はデータに埋め込む
"""

from __future__ import annotations

import json
from collections import defaultdict

from ..derive import (BgpSessionView, SessionEnd, bgp_session_views, ethernet_segments, igp_adjacency_views,
                      l2vni_node_vlans, IMPLICIT_DOMAIN, l2vni_tunnel_pairs, l3vni_overlay_domains,
                      l3vni_tunnel_pairs, vtep_overlay_domains, l3_and_tunnels, l3_attachments, l3_roles, outside_svi_subnet, vlan_endpoints,
                      vlan_svi_networks)
from ..schema.control_plane import BgpSession
from ..schema.layer2 import L2VxLAN, L3VxLAN
from ..schema.topology import MLNDLTopology
from ..version import __version__


def export(topology: MLNDLTopology) -> dict:
    elements: dict[str, list] = {"nodes": [], "edges": []}

    # インターフェース ID → ノード ID / 名前マップ
    if_to_node: dict[str, str] = {}
    if_to_name: dict[str, str] = {}
    if topology.layer1:
        for iface in topology.layer1.interfaces:
            if_to_node[iface.id] = iface.node
            if_to_name[iface.id] = iface.name or iface.id

    _export_nodes(topology, elements)
    _export_l1_edges(topology, if_to_node, if_to_name, elements)
    _export_ethernet_segments(topology, elements)
    _export_l2_overlay(topology, if_to_name, elements)
    _export_bridges(topology, elements)
    _export_tunnels(topology, elements)
    _export_routing_neighbors(topology, elements)

    # ルートの meta (規範キー。ADR-0027 D6): 入力の YAML の ndl_version と、出力した mlndl のバージョン。
    # 入力の meta (下流のツールの設定など) は流さない (ADR-0027 D7)
    return {"meta": {"ndl_version": topology.ndl_version, "mlndl_version": __version__}, **elements}


def export_json(topology: MLNDLTopology, indent: int = 2) -> str:
    return json.dumps(export(topology), ensure_ascii=False, indent=indent)


def _interface_nodes(topology: MLNDLTopology) -> dict[str, list[str]]:
    """L1 IF / LAG / Ethernet Segment の id → それが載るノード群。Ethernet Segment は脚の全機器 (ADR-0023)"""
    nodes: dict[str, list[str]] = {}
    if topology.layer1:
        for iface in topology.layer1.interfaces:
            nodes[iface.id] = [iface.node]
        for lag in topology.layer1.lags:
            nodes[lag.id] = [lag.node]
        for es_id, info in ethernet_segments(topology).items():
            nodes[es_id] = list(info.nodes)
    return nodes


def _port_nodes(pr, interface_nodes: dict[str, list[str]]) -> list[str]:
    """PortRef が載るノード群。ノードは interface / lag / ethernet_segment から導出する (ADR-0013 D2)"""
    return interface_nodes.get(pr.target, [])


def _port_names(pr, interface_nodes, if_to_name, segment_members) -> list[tuple[str, str]]:
    """VLAN のポートを (ノード, ポートの名前) に開く。名前は L1 IF なら name、LAG なら LAG の id

    Ethernet Segment は脚ごとに、その機器の LAG の id (または L1 IF の name) に開く。ビューワはリンクの lag_id と照合できる
    """
    targets = segment_members.get(pr.target, []) if pr.kind == "ethernet_segment" else [pr.target]
    out = []
    for t in targets:
        name = if_to_name.get(t, t)
        out.extend((nid, name) for nid in interface_nodes.get(t, []))
    return out


def _vtep_info(topology: MLNDLTopology) -> dict[str, dict]:
    """VTEP の id → {"nodes": 終端するノード, "sources": ノード → L3 IF, アドレス}

    ノードは sources の各 L3 IF から決まる。アドレスは address / address_v6 を使い、
    省略されていれば (sources が 1 つのとき) その L3 IF の ip / ipv6 を使う (ADR-0014 D2)。
    """
    if not topology.layer2 or not topology.layer3:
        return {}
    l3ifs = {i.id: i for i in topology.layer3.interfaces}
    info: dict[str, dict] = {}
    for vtep in topology.layer2.vteps:
        srcs = [l3ifs[s] for s in vtep.sources if s in l3ifs]
        own = srcs[0] if len(vtep.sources) == 1 and srcs else None
        address    = vtep.address    or (own.ip   if own else None)
        address_v6 = vtep.address_v6 or (own.ipv6 if own else None)
        entry: dict = {
            "nodes":   list(dict.fromkeys(i.node for i in srcs)),
            "sources": {i.node: i for i in srcs},
        }
        if address:    entry["address"]    = str(address)
        if address_v6: entry["address_v6"] = str(address_v6)
        info[vtep.id] = entry
    return info


def _l3vni_vteps(topology: MLNDLTopology, vx: L3VxLAN, vteps: dict[str, dict]) -> list[str]:
    """L3VNI が載る VTEP。L3VNI は vteps を持たないので、VRF から導く (ADR-0014 D3)

    その VRF に属する L3 IF を持つノードが終端する VTEP。1 ノードが複数の VTEP を
    終端していれば (Multi-Site BGW 等)、その全部に載るとみなす。
    """
    if not topology.layer3:
        return []
    vrf_nodes = {i.node for i in topology.layer3.interfaces if i.vrf == vx.vrf}
    return [vid for vid, v in vteps.items() if vrf_nodes & set(v["nodes"])]


# ---------------------------------------------------------------------------
# ノード（L1 のみ、全レイヤー情報を data に埋め込む）
# ---------------------------------------------------------------------------

def _export_nodes(topology: MLNDLTopology, elements: dict) -> None:
    if not topology.layer1:
        return

    # L3 情報をノード別に集約。IP は構造化配列 l3_interfaces として出力する
    # （旧 "ifname:ip" 文字列パッキングは廃止 — lossy・パース脆弱のため）
    # ip / ipv6 は IPv4Interface / IPv6Interface なので、JSON 化のため str() する (ADR-0011 D5)
    node_l3ifs: dict[str, list[dict]] = defaultdict(list)
    node_vrfs: dict[str, list[str]]  = defaultdict(list)
    node_tunnels: dict[str, list[dict]] = defaultdict(list)
    node_subifs: dict[str, list[dict]] = defaultdict(list)
    node_vteps: dict[str, list[dict]] = defaultdict(list)
    node_lags: dict[str, list[dict]] = defaultdict(list)

    # LAG は機器 1 台なので、その機器に埋め込む (ADR-0023)。メンバーは L1 IF の name (リンクの source_if と同じ)。
    # lacp ({mode}) と min_links は書かれたときだけ出す (言語として既定値を定めない。ADR-0028 D4)。Ethernet Segment の脚なら、その ES の id を添える
    if_name = {i.id: i.name or i.id for i in topology.layer1.interfaces}
    lag_segment = {m: es_id for es_id, info in ethernet_segments(topology).items() for m in info.members}
    for lag in topology.layer1.lags:
        entry = {"id": lag.id}
        if lag.name: entry["name"] = lag.name
        entry["members"] = [if_name.get(m, m) for m in lag.members]
        if lag.lacp is not None: entry["lacp"] = {"mode": lag.lacp.mode}
        if lag.min_links is not None: entry["min_links"] = lag.min_links
        if lag.id in lag_segment: entry["ethernet_segment"] = lag_segment[lag.id]
        if lag.description: entry["description"] = lag.description
        node_lags[lag.node].append(entry)

    # attaches_to: {interface:} を持つ L1 IF (vSwitch のアップリンク・SR-IOV の VF・macvtap) をその機器に埋め込む。
    # 載る先は YAML と同じキーで出し、解決した name と機器を添える (ADR-0030 D9)
    node_attached_ifs: dict[str, list[dict]] = defaultdict(list)
    l1if_by_id = {i.id: i for i in topology.layer1.interfaces}
    for iface in topology.layer1.interfaces:
        at = iface.attaches_to
        target = getattr(at, "interface", None) if at is not None and not isinstance(at, str) else None
        if target is None:
            continue
        entry = {"id": iface.id}
        if iface.name: entry["name"] = iface.name
        ref: dict = {"interface": target}
        if target in l1if_by_id:
            ref["interface_name"] = l1if_by_id[target].name or target
            ref["node"] = l1if_by_id[target].node
        entry["attaches_to"] = ref
        node_attached_ifs[iface.node].append(entry)

    # サブ IF は親 (L1 IF / LAG) のノードに埋め込む (ADR-0012)
    parent_nodes = _interface_nodes(topology)
    subifs = {si.id: si for si in topology.layer2.subinterfaces} if topology.layer2 else {}
    for si in subifs.values():
        entry = {"id": si.id, "parent": si.attaches_to.target, "vlan_id": si.vlan_id}
        if si.name: entry["name"] = si.name
        if si.description: entry["description"] = si.description
        for nid in parent_nodes.get(si.attaches_to.target, []):
            node_subifs[nid].append(entry)
    attachments = l3_attachments(topology)
    roles = l3_roles(topology)
    if topology.layer3:
        for iface in topology.layer3.interfaces:
            if iface.ip or iface.ipv6:
                attachment = attachments[iface.id]
                # 分類と役割は参照から決める (ADR-0011 D11)。attaches_to は YAML と同じ形で出す
                entry: dict = {"id": iface.id, "name": iface.name, "attachment": attachment}
                if iface.attaches_to is not None:
                    entry["attaches_to"] = {iface.attaches_to.kind: iface.attaches_to.target}
                if roles.get(iface.id): entry["roles"] = roles[iface.id]
                if iface.ip:   entry["ip"]   = str(iface.ip)
                if iface.ipv6: entry["ipv6"] = str(iface.ipv6)
                if iface.vrf:  entry["vrf"]  = iface.vrf
                if iface.description: entry["description"] = iface.description
                gws = [gw.model_dump(mode="json", exclude_none=True)
                       for gw in iface.gateway_redundancy]
                if gws:        entry["gateway_redundancy"] = gws
                node_l3ifs[iface.node].append(entry)
            if iface.vrf and iface.vrf not in node_vrfs[iface.node]:
                node_vrfs[iface.node].append(iface.vrf)
        for tun in topology.layer3.tunnel_interfaces:
            node_tunnels[tun.node].append(
                tun.model_dump(mode="json", exclude_none=True, exclude={"node"})
            )

    # 終端する VTEP をノードに埋め込む。共有 VTEP (sources が複数) は各ノードに載り、
    # shared_with に相手のノードが入る (ADR-0014)
    vtep_domain = vtep_overlay_domains(topology)
    for vid, v in _vtep_info(topology).items():
        for nid in v["nodes"]:
            entry = {"id": vid, "source": v["sources"][nid].name}
            if "address" in v:    entry["address"]    = v["address"]
            if "address_v6" in v: entry["address_v6"] = v["address_v6"]
            if vtep_domain.get(vid, IMPLICIT_DOMAIN) != IMPLICIT_DOMAIN:
                entry["overlay_domain"] = vtep_domain[vid]      # ADR-0029 D7
            others = [n for n in v["nodes"] if n != nid]
            if others:            entry["shared_with"] = others
            node_vteps[nid].append(entry)

    # L2 VLAN メンバーシップをノード別に集約
    node_vlans: dict[str, list[str]] = defaultdict(list)
    if topology.layer2:
        for vlan in topology.layer2.vlans:
            for pr in [*vlan.trunk_ports, *vlan.access_ports]:
                for nid in _port_nodes(pr, parent_nodes):
                    if vlan.id not in node_vlans[nid]:
                        node_vlans[nid].append(vlan.id)

    # BGP の AS 番号をノード別に (機器カードの表示用)。default VRF のインスタンスを優先し、なければ最初に出てくるもの
    node_local_as: dict[str, int] = {}
    if topology.control_plane:
        for inst in sorted(topology.control_plane.bgp, key=lambda b: b.vrf is not None):
            for n in inst.nodes:
                node_local_as.setdefault(n.node, n.local_as)

    # BGP セッションをノード別に。相手がトポロジー外のセッションも含め、その機器のセッションをすべて入れる
    # (トンネルの tunnels と同じ形。ADR-0010 D11)
    node_bgp_sessions: dict[str, list[dict]] = defaultdict(list)
    for v in bgp_session_views(topology):
        for own, other in ((v.from_, v.to), (v.to, v.from_)):
            if own.node is not None:
                node_bgp_sessions[own.node].append({**_session_data(v), "local": _end_data(own), "peer": _end_data(other)})

    for node in topology.layer1.nodes:
        # 基本ラベル（hostname のみ。IP は overlay 有効時に CSS クラスで表示）
        data: dict = {
            "id":    node.id,
            "label": node.name or node.id,
            "layer": "layer1",
            "type":  "node",
        }
        if node.role:           data["role"] = node.role
        if node.implementation: data["implementation"] = node.implementation
        if node.device_type:    data["device_type"] = node.device_type
        if node.labels:         data["labels"] = dict(node.labels)  # ADR-0009 多軸分類
        if node.description:    data["description"] = node.description

        # L3 データを埋め込む（overlay 有効時に参照）
        if node_lags[node.id]:        data["lags"]           = node_lags[node.id]
        if node_attached_ifs[node.id]: data["attached_interfaces"] = node_attached_ifs[node.id]
        if node_tunnels[node.id]:     data["tunnels"]        = node_tunnels[node.id]
        if node_subifs[node.id]:      data["subinterfaces"]  = node_subifs[node.id]
        if node_vteps[node.id]:       data["vteps"]          = node_vteps[node.id]
        if node_l3ifs[node.id]:       data["l3_interfaces"]  = node_l3ifs[node.id]
        if node_vrfs[node.id]:        data["vrfs"]           = node_vrfs[node.id]

        # L2 VLAN データを埋め込む
        if node_vlans[node.id]:       data["vlans"]    = node_vlans[node.id]

        # BGP (ADR-0010 D11)
        if node.id in node_local_as:   data["local_as"]     = node_local_as[node.id]
        if node_bgp_sessions[node.id]: data["bgp_sessions"] = node_bgp_sessions[node.id]

        elements["nodes"].append({"data": data})


# ---------------------------------------------------------------------------
# L1 エッジ（物理リンク・LAG タグ付き）
# ---------------------------------------------------------------------------

def _export_l1_edges(topology, if_to_node, if_to_name, elements):
    if not topology.layer1:
        return
    l1 = topology.layer1

    # LAG メンバーシップマップ。LAG が Ethernet Segment の脚なら、その ES も載せる (ADR-0023 D8)
    segment_of: dict[str, str] = {}      # 脚の L1 IF → Ethernet Segment の id
    for es_id, info in ethernet_segments(topology).items():
        for leg in info.legs:
            segment_of.setdefault(leg, es_id)
    lag_membership: dict[str, dict] = {}
    for lag in l1.lags:
        for member in lag.members:
            lag_membership[member] = {"lag_id": lag.id}

    for link in l1.links:
        ep0, ep1 = link.endpoints[0], link.endpoints[1]
        src = if_to_node.get(ep0, ep0)
        tgt = if_to_node.get(ep1, ep1)
        if src == tgt:
            continue
        data: dict = {
            "id":        link.id,
            "source":    src,
            "target":    tgt,
            "layer":     "layer1",
            "type":      "link",
            "source_if": if_to_name.get(ep0, ep0),
            "target_if": if_to_name.get(ep1, ep1),
            # 端の L1 IF の id。L3 IF・サブ IF の attaches_to: {interface:} と id で突き合わせるのに使う (name では引かない)
            "source_interface": ep0,
            "target_interface": ep1,
        }
        if link.link_speed: data["link_speed"] = link.link_speed
        if link.link_role:  data["link_role"]  = link.link_role
        if link.description: data["description"] = link.description

        lag_info = lag_membership.get(ep0) or lag_membership.get(ep1)
        if lag_info:
            data["lag_id"] = lag_info["lag_id"]
        # 端ごとの LAG。LAG は機器 1 台なので、両端が別々の LAG のメンバーになりうる (ADR-0023)
        if ep0 in lag_membership: data["source_lag"] = lag_membership[ep0]["lag_id"]
        if ep1 in lag_membership: data["target_lag"] = lag_membership[ep1]["lag_id"]
        segment = segment_of.get(ep0) or segment_of.get(ep1)
        if segment:
            data["ethernet_segment"] = segment

        elements["edges"].append({"data": data})

    # LAG バンドエッジ（太い半透明の束背景）
    # 各 (src, tgt, lag_id) ペアごとに 1 本だけ追加
    bundle_counts: dict[tuple, dict] = {}
    for link in l1.links:
        ep0, ep1 = link.endpoints[0], link.endpoints[1]
        src = if_to_node.get(ep0, ep0)
        tgt = if_to_node.get(ep1, ep1)
        if src == tgt:
            continue
        lag_info = lag_membership.get(ep0) or lag_membership.get(ep1)
        if not lag_info:
            continue
        key = (min(src, tgt), max(src, tgt), lag_info["lag_id"])
        if key not in bundle_counts:
            bundle_counts[key] = {"src": src, "tgt": tgt,
                                  "lag_id": lag_info["lag_id"],
                                  "segment": segment_of.get(ep0) or segment_of.get(ep1),
                                  "count": 0,
                                  "speed": link.link_speed or ""}
        bundle_counts[key]["count"] += 1

    for key, info in bundle_counts.items():
        n = info["count"]
        speed_label = f" {info['speed']}" if info["speed"] else ""
        bundle = {
            "id":           f"bundle-{info['lag_id']}-{info['src']}-{info['tgt']}",
            "source":       info["src"],
            "target":       info["tgt"],
            "layer":        "layer1",
            "type":         "lag_bundle",
            "lag_id":       info["lag_id"],
            "member_count": n,
            "label":        f"×{n}{speed_label}",
        }
        if info["segment"]:
            bundle["ethernet_segment"] = info["segment"]
        elements["edges"].append({"data": bundle})

    # attaches_to（supporting 関係）
    for node in l1.nodes:
        at = node.attaches_to
        if at is None:
            continue
        target = at if isinstance(at, str) else getattr(at, "node", None)
        if target:
            elements["edges"].append({"data": {
                "id":     f"attaches-{node.id}-{target}",
                "source": node.id,
                "target": target,
                "layer":  "cross",
                "type":   "attaches_to",
            }})


def _export_ethernet_segments(topology, elements):
    """Ethernet Segment を要素として出す (ADR-0023 D8)。描き方 (枠など) はビューワが決める

    members は YAML と同じ形 ({lag:} / {interface:}) に、脚の機器 node を添える。
    redundancy_mode は書かれていれば出し、書かれていなければ出さない (既定値で埋めない)
    """
    if not topology.layer1 or not topology.layer1.ethernet_segments:
        return
    l1 = topology.layer1
    node_of = {i.id: i.node for i in l1.interfaces} | {g.id: g.node for g in l1.lags}
    infos = ethernet_segments(topology)
    for es in l1.ethernet_segments:
        data: dict = {
            "id":      es.id,
            "label":   es.name or es.id,
            "layer":   "layer1",
            "type":    "ethernet_segment",
            "members": [{m.kind: m.target, "node": node_of.get(m.target)} for m in es.members],
            "nodes":   list(infos[es.id].nodes),
        }
        if es.name:            data["name"] = es.name
        if es.redundancy_mode: data["redundancy_mode"] = es.redundancy_mode
        if es.description:     data["description"] = es.description
        elements["nodes"].append({"data": data})


# ---------------------------------------------------------------------------
# L2 オーバーレイ（VLAN ノード + メンバーエッジ）
# ---------------------------------------------------------------------------

def _export_l2_overlay(topology, if_to_name, elements):
    if not topology.layer2:
        return
    interface_nodes = _interface_nodes(topology)

    # VLAN セグメント情報を layer3.interfaces (SVI) からサブネット・VRF を抽出
    # key: vlan.id (例: "vlan-100") → {subnet, vrf}
    # SVI の VLAN は attaches_to: {vlan:} で解決する (ADR-0011 D3)。
    # ip は型で検証済みなので、旧実装の try/except ValueError による握りつぶしは不要になった
    vlan_segment: dict[str, dict] = {}
    if topology.layer3:
        vlan_ids = {vlan.id for vlan in topology.layer2.vlans}
        for iface in topology.layer3.interfaces:
            key = iface.attachment_ref()
            if key not in vlan_ids:
                continue
            seg = vlan_segment.setdefault(key, {})
            if iface.ip and "subnet" not in seg:
                seg["subnet"] = str(iface.ip.network)       # 192.168.100.1/24 → 192.168.100.0/24
            if iface.ipv6 and "subnet_v6" not in seg:
                seg["subnet_v6"] = str(iface.ipv6.network)
            if iface.vrf and "vrf" not in seg:
                seg["vrf"] = iface.vrf

    # Ethernet Segment の id → 脚 (LAG / L1 IF の id)。ES のポートは機器ごとの脚に開いて出す (ADR-0023 D8)
    segment_members = {es_id: info.members for es_id, info in ethernet_segments(topology).items()}

    # VLAN の端点 (ADR-0013 D7)。vlan_member エッジ (VLAN, ポートのノード) ごとに出す
    endpoints = _vlan_endpoint_data(topology)

    # VLAN ノード
    for vlan in topology.layer2.vlans:
        data: dict = {
            "id":      vlan.id,
            "label":   f"VLAN {vlan.vlan_id}" + (f"\n{vlan.name}" if vlan.name else ""),
            "layer":   "layer2",
            "type":    "vlan",
            "vlan_id": vlan.vlan_id,
        }
        if vlan.name:
            data["name"] = vlan.name
        if vlan.description:
            data["description"] = vlan.description
        seg = vlan_segment.get(vlan.id, {})
        if seg.get("subnet"):  data["subnet"]  = seg["subnet"]
        if seg.get("subnet_v6"): data["subnet_v6"] = seg["subnet_v6"]
        if seg.get("vrf"):     data["vrf_name"] = seg["vrf"]
        elements["nodes"].append({"data": data})
        # メンバーエッジ（VLAN → L1 ノード）。trunk(tagged) と access(untagged) を
        # 区別して保持する（ビューワのリンク沿い VLAN 表示用）。
        # trunk_ports のうち native=True は untagged 扱い。
        # LAG を指すポートは LAG の id のまま出す。Ethernet Segment は脚の全機器に、ES の id で出す (ADR-0013 / ADR-0023)
        tagged: dict[str, list[str]] = {}
        untagged: dict[str, list[str]] = {}
        for pr, is_tagged in [*((p, not p.native) for p in vlan.trunk_ports), *((p, False) for p in vlan.access_ports)]:
            for nid, name in _port_names(pr, interface_nodes, if_to_name, segment_members):
                (tagged if is_tagged else untagged).setdefault(nid, []).append(name)
        for node_id in dict.fromkeys([*tagged, *untagged]):     # ポートを書いた順 (集合の順序に頼らない)
            data_e: dict = {
                "id":     f"vlan-{vlan.id}-{node_id}",
                "source": vlan.id,
                "target": node_id,       # L1 ノード ID を直接参照
                "layer":  "layer2",
                "type":   "vlan_member",
                "vlan_id": vlan.vlan_id,
            }
            if tagged.get(node_id):   data_e["tagged_on"]   = tagged[node_id]
            if untagged.get(node_id): data_e["untagged_on"] = untagged[node_id]
            if endpoints.get((vlan.id, node_id)):
                data_e["endpoints"] = endpoints[(vlan.id, node_id)]
            elements["edges"].append({"data": data_e})

    # オーバーレイのドメインのノード (ADR-0029 D7)。書いたものだけ (暗黙のドメインは出さない)
    vtep_domain = vtep_overlay_domains(topology)
    for od in topology.layer2.overlay_domains:
        od_data: dict = {"id": od.id, "label": od.name or od.id, "layer": "layer2", "type": "overlay_domain",
                         "vteps": [vid for vid, d in vtep_domain.items() if d == od.id]}
        if od.description:
            od_data["description"] = od.description
        elements["nodes"].append({"data": od_data})

    def _pairs(pairs: list[tuple[str, str, str]]) -> list[dict]:
        return [{"endpoints": [a, b], "overlay_domain": d} for a, b, d in pairs]

    # VxLAN ノード。vteps は L2VNI なら書かれたもの、L3VNI なら VRF から導いたもの
    vteps = _vtep_info(topology)
    node_vlans = l2vni_node_vlans(topology)
    # トンネルの対はドメインを書いたときだけ出す。書かなければ今までどおり vteps のフルメッシュと読む (ADR-0029 D7)
    has_domains = any(d != IMPLICIT_DOMAIN for d in vtep_domain.values())
    l2_pairs = l2vni_tunnel_pairs(topology) if has_domains else {}
    l3_pairs = l3vni_tunnel_pairs(topology) if has_domains else {}
    l3_domains = l3vni_overlay_domains(topology) if has_domains else {}
    for vx in topology.layer2.vxlans:
        data: dict = {"layer": "layer2", "vni": vx.vni}
        if isinstance(vx, L2VxLAN):
            data.update({"id": vx.id, "label": f"L2VNI {vx.vni}", "type": "l2vni",
                         "vlans": list(vx.vlans)})   # ADR-0026 D7
            if vx.vteps:
                data["vteps"] = list(vx.vteps)       # ADR-0014
            pairs = node_vlans.get(vx.id, [])
            if pairs:
                # 参加機器とその機器の VLAN (ADR-0026 D4)。導いた値で、YAML には書けない
                data["node_vlans"] = [{"node": n, "vlan": v} for n, v in pairs]
            if vx.id in l2_pairs:
                data["tunnel_pairs"] = _pairs(l2_pairs[vx.id])      # ADR-0029 D7
        elif isinstance(vx, L3VxLAN):
            data.update({"id": vx.id, "label": f"L3VNI {vx.vni}", "type": "l3vni",
                         "vrf": vx.vrf})
            derived = _l3vni_vteps(topology, vx, vteps)
            if derived:
                data["vteps"] = derived              # ADR-0014 D3
            if l3_domains.get(vx.id):
                data["overlay_domains"] = l3_domains[vx.id]        # ADR-0029 D7
            if vx.id in l3_pairs:
                data["tunnel_pairs"] = _pairs(l3_pairs[vx.id])
                # ドメインを書いたときは、トンネルの対に出る VTEP (BGW など VRF の L3 IF を書かない機器) も vteps に足す
                in_pairs = [t for a, b, _ in l3_pairs[vx.id] for t in (a, b)]
                merged = list(dict.fromkeys([*data.get("vteps", []), *in_pairs]))
                if merged:
                    data["vteps"] = merged
        if vx.description:
            data["description"] = vx.description
        elements["nodes"].append({"data": data})


def _export_bridges(topology, elements):
    """bridge を要素として出す (ADR-0018 D5)。番号を持たない L2 セグメント。描き方はビューワが決める"""
    if not topology.layer2:
        return
    interface_nodes = _interface_nodes(topology)
    for br in topology.layer2.bridges:
        ports = []
        for port in br.ports:
            entry = {port.kind: port.target, "nodes": interface_nodes.get(port.target, [])}
            ports.append(entry)
        data: dict = {
            "id":    br.id,
            "label": br.name or br.id,
            "layer": "layer2",
            "type":  "bridge",
            "ports": ports,
            "nodes": list(dict.fromkeys(n for p in ports for n in p["nodes"])),
        }
        if br.name:        data["name"] = br.name
        if br.description: data["description"] = br.description
        elements["nodes"].append({"data": data})


def _vlan_endpoint_data(topology) -> dict[tuple[str, str], list[dict]]:
    """(VLAN id, ポートのノード) → そのノードのポートの対向にいる VLAN の端点 (ADR-0013 D7)

    導出は derive.vlan_endpoints が参照 (id) だけで行う。IF の name では引かない (ADR-0011 D3)。
    L3 IF が 1 つに決まれば (direct / tag_match) その名前とアドレスを、決まらなければ (ambiguous) 候補を出す。
    """
    names = {i.id: i.name or i.id for i in topology.layer1.interfaces} if topology.layer1 else {}
    svi_nets = vlan_svi_networks(topology)
    out: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for ep in vlan_endpoints(topology):
        entry: dict = {
            "node":            ep.node,
            "interfaces":      ep.interfaces,
            "interface_names": [names.get(i, i) for i in ep.interfaces],
            "tagged":          ep.tagged,
            "resolution":      ep.resolution,
        }
        if ep.lag: entry["lag"] = ep.lag
        if ep.resolution in ("direct", "tag_match"):
            l3 = ep.l3_interfaces[0]
            entry["l3_interface"] = l3.id
            entry["name"] = l3.name
            if l3.ip:   entry["ip"]   = str(l3.ip)
            if l3.ipv6: entry["ipv6"] = str(l3.ipv6)
            outside = outside_svi_subnet(ep, svi_nets)
            if outside: entry["outside_svi_subnet"] = outside
        elif ep.resolution == "ambiguous":
            entry["candidates"] = [
                {"l3_interface": c.id, "name": c.name,
                 **({"ip": str(c.ip)} if c.ip else {}), **({"ipv6": str(c.ipv6)} if c.ipv6 else {})}
                for c in ep.l3_interfaces
            ]
        out[(ep.vlan, ep.port_node)].append(entry)
    return out


# ---------------------------------------------------------------------------
# トンネル (ADR-0011 D6)
# ---------------------------------------------------------------------------

def _export_tunnels(topology, elements):
    """対向がトポロジー内にあるトンネルを辺として出力する。

    トンネル IF は destination を自分で持つので、辺は導出する (tunnel_links は持たない)。
    A→B と B→A の両方が書かれていれば 1 本にまとめる。対向が destination_ip のみの
    トンネルは、ノードの data["tunnels"] にだけ現れる。
    """
    if not topology.layer3:
        return
    l3if_node = {i.id: i.node for i in topology.layer3.interfaces}
    seen: set[tuple[str, str]] = set()
    for tun in topology.layer3.tunnel_interfaces:
        peer = l3if_node.get(tun.destination_interface) if tun.destination_interface else None
        if peer is None or peer == tun.node:
            continue
        pair = tuple(sorted((tun.node, peer)))
        if pair in seen:
            continue
        seen.add(pair)
        data: dict = {
            "id":          f"tunnel-{tun.id}",
            "source":      tun.node,
            "target":      peer,
            "layer":       "layer3",
            "type":        "tunnel",
            "tunnel_type": tun.type,
        }
        if tun.vrf: data["vrf"] = tun.vrf
        if tun.description: data["description"] = tun.description
        elements["edges"].append({"data": data})


# ---------------------------------------------------------------------------
# 制御プレーンのセッション (ADR-0010 D11)
# ---------------------------------------------------------------------------

def _end_data(end: SessionEnd) -> dict:
    """セッションの片端。トポロジー外の相手は address と local_as だけ"""
    data: dict = {}
    if end.node is not None:    data["node"] = end.node
    if end.address is not None: data["address"] = str(end.address)
    iface = end.l3_interface
    if iface is not None:
        data["l3_interface"] = iface.id         # トンネル IF のこともある (ADR-0018 D3)
        name = getattr(iface, "name", None)      # トンネル IF は name を持たない
        if name: data["interface_name"] = name
        if iface.ip:   data["ip"]   = str(iface.ip)
        if iface.ipv6: data["ipv6"] = str(iface.ipv6)
        if end.unnumbered: data["unnumbered"] = True
    if end.local_as is not None:   data["local_as"] = end.local_as
    if end.route_reflector_client: data["route_reflector_client"] = True
    return data


def _session_data(v: BgpSessionView) -> dict:
    """BGP セッションの、端に依らない値。どれも参照をたどって決めた値 (derive.bgp_session_views)"""
    data: dict = {"id": v.session.id}
    if v.instance is not None: data["instance"] = v.instance.id
    if v.vrf is not None:      data["vrf"] = v.vrf
    if v.bgp_type is not None: data["bgp_type"] = v.bgp_type
    data["address_families"] = list(v.session.address_families)
    if v.transport is not None:
        data["transport_link"] = v.transport.as_dict()
    data["bfd"] = v.session.bfd
    if v.session.description: data["description"] = v.session.description
    return data


def _export_routing_neighbors(topology, elements):
    """セッションを辺として出力する。1 セッション = 1 辺。

    BGP は両端がトポロジー内のセッションだけを辺にする (相手がトポロジー外のものは、ノードの data["bgp_sessions"] にだけ現れる)。
    通り道 (transport_link) は YAML の attaches_to ではなく、update_source の L3 IF から導いた値 (ADR-0010 D7)。
    """
    if not topology.control_plane:
        return
    for v in bgp_session_views(topology):
        if v.from_.node is None or v.to.node is None:
            continue
        elements["edges"].append({"data": {
            **_session_data(v),
            "source":   v.from_.node,
            "target":   v.to.node,
            "layer":    "control_plane",
            "type":     "routing_neighbor",
            "protocol": "bgp",
            "from":     _end_data(v.from_),
            "to":       _end_data(v.to),
        }})

    l3ifs = l3_and_tunnels(topology)        # OSPF の interface はトンネル IF も指せる (ADR-0018 D3)
    l1ifs = {i.id: i for i in topology.layer1.interfaces} if topology.layer1 else {}
    transports = {v.index: v.transport for v in igp_adjacency_views(topology)}
    for index, nb in enumerate(topology.control_plane.routing_neighbors):
        if isinstance(nb, BgpSession):
            continue
        ifaces = l3ifs if nb.type == "ospf" else l1ifs
        ends = []
        for ep in (nb.from_, nb.to):
            end = {"node": ep.node, "interface": ep.interface}
            name = getattr(ifaces.get(ep.interface), "name", None)
            if name: end["interface_name"] = name
            ends.append(end)
        data: dict = {
            "id":       nb.id,
            "source":   nb.from_.node,
            "target":   nb.to.node,
            "layer":    "control_plane",
            "type":     "routing_neighbor",
            "protocol": nb.type,
            "from":     ends[0],
            "to":       ends[1],
            "bfd":      nb.bfd,
        }
        if nb.instance: data["instance"] = nb.instance
        if transports.get(index) is not None: data["transport_link"] = transports[index].as_dict()   # ADR-0018 D4
        if nb.type == "ospf": data["area"] = nb.area
        else:                 data["level"] = nb.level
        if nb.description: data["description"] = nb.description
        elements["edges"].append({"data": data})
