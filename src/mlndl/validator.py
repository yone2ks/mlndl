"""クロスフィールドの整合性バリデーター

検査は 3 種類に分かれる (ADR-0015)。

  1. 参照の存在 — スキーマの Ref 宣言から _check_refs が検査する。どのフィールドがどこを指すかは
     スキーマ (src/mlndl/schema/*.py の Annotated[..., Ref("<パス>")]) を見る。ここには一覧を書かない
  2. キーで参照先を選ぶ参照 — attaches_to と VLAN のポート (ADR-0001 D8 / ADR-0013 D1)。
     _resolve_ref がキーごとに参照先を引く。{interface: <LAG 等>} のようなキーの取り違えには正しいキーを示す
  3. 意味の検査 — ネットワークとしての整合性。手書き。主なもの:
     - ID: 文法 (ADR-0002 D1)、L1 IF / LAG / VLAN / サブ IF の ID 重複、L3 IF とトンネルの ID 重複 (ADR-0002 D5)
     - L1: Ethernet Segment の脚 (機器の重複、2 つの ES に入る脚、LAG とメンバーの併記、脚どうしのリンク。ADR-0023 D7)
     - L2: LAG とメンバー・ES と脚の併記、
       ES の脚の一部だけ (warning)、同じ端点の重複、同一ノード上の vlan_id 重複 (ES は脚の全機器で数える)、サブ IF のタグ重複、
       VNI 番号の重複、L2VNI の機器ごとの VLAN (ADR-0026 D5)、VTEP の検査 (ADR-0014 D5)、
       VLAN の端点の IP が SVI のサブネット外 (info。ADR-0013 D7)、
       bridge のポート (同じポートを 2 つの bridge に、LAG とメンバー、ポートが 1 つ、ルーターのポートらしいもの、
       VLAN と bridge の両方にあるポート。ADR-0018 D1)
     - L3: VRF ↔ L3VNI の双方向一致、RD / RT の形式、L3 IF の (node, name) 重複と参照先のノード所属、
       gateway_redundancy (VIP のサブネット・group_id 重複)、anycast gateway の ip / ipv6 の一致、
       トンネル (source のノード、自己トンネル、外側の AF、片側だけのトンネル)
     - control_plane (ADR-0010 D10): インスタンスの省略、端の機器とインスタンス・update_source の機器と VRF、
       両端から導いた通り道の食い違い (BGP も OSPF / IS-IS も error。ADR-0018 D4・ADR-0025 D2)、
       トランスポートのアドレスファミリー、セッションの重複、RR は iBGP、
       同一ノード・同一 VRF の AS、同一 VRF の BGP エントリ、default 以外の VRF の EVPN / VPN (warning)、BFD のタイマー
     - 規約 (warning): 推奨プレフィックス (ADR-0002 D7)、SVI らしい名前で attaches_to なし、labels のキー、
       link_speed の正規形 (ADR-0021 D3)
     - 旧形式は読み替えない。スキーマが移動先を示すエラーにする (ADR-0025 D1)

Severity (ADR-0002 D8):
  error   仕様違反。トポロジーは無効
  warning 仕様上は合法だが規約違反。validate() の戻り値には含めない
  info    注意喚起のみ

  validate(topology)              → error のみの list（後方互換）
  validate_all(topology, strict=) → ValidationResult(errors / warnings / notes)
                                    strict=True で warning を error に昇格
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel

from .derive import (bgp_session_views, end_path_labels, ethernet_segments, igp_adjacency_views,
                     l2vni_participants, vlan_l2vnis, vlan_port_nodes, vlan_svi_nodes,
                     IMPLICIT_DOMAIN, l2vni_domain_gateways, l2vni_overlay_domains,
                     l1_interface_supports, l1_node_hosts,
                     l3_and_tunnels, outside_svi_subnet, vlan_endpoints, vlan_svi_networks)
from .schema.control_plane import BgpInsideEndpoint, BgpSession, OspfAdjacency
from .schema.layer3 import L3_ATTACH_KEYS, TunnelInterface
from .schema.layer1 import AttachesToObj, canonical_link_speed
from .schema.layer2 import PORT_KEYS, L2VxLAN, L3VxLAN
from .schema.topology import MLNDLTopology
from .schema.refs import COLLECTION_LABELS, Ref
from .index import SECTIONS, IdIndex

_RT_PATTERN = re.compile(r"^\d+\.\d+\.\d+\.\d+:\d+$|^\d+:\d+$")

# ADR-0002 D1
_ID_PATTERN = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
_ID_MAX_LEN = 63    # DNS ラベルの上限を継承 (ADR-0002 D1)

# ID を持つエンティティのリストを探すセクション。リストの列挙はスキーマから行うので、
# エンティティを追加しても文法チェックの対象から漏れない
_ID_SECTIONS = ("layer1", "layer2", "layer3", "control_plane")

# ADR-0002 D7 推奨プレフィックス（隣接関係は type ごとに異なる）
_ADJ_PREFIX = {"bgp": "bgp-peer-", "ospf": "ospf-adj-", "isis": "isis-adj-"}

Severity = Literal["error", "warning", "info"]


@dataclass
class ValidationError:
    """バリデーション結果 1 件。severity は ADR-0002 D8 に従う"""
    path: str
    message: str
    severity: Severity = "error"

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


@dataclass
class ValidationResult:
    """validate_all() の戻り値"""
    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationError] = field(default_factory=list)
    notes: list[ValidationError] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """error が 1 件もなければ True（warning / info は問わない）"""
        return not self.errors


def validate(topology: MLNDLTopology) -> list[ValidationError]:
    """トポロジーの参照整合性・整合性ルールを検証する。

    Returns:
        severity が error の ValidationError のリスト。空リストなら問題なし。
        warning / info を含めた結果が必要な場合は validate_all() を使う。
    """
    return validate_all(topology).errors


def validate_all(topology: MLNDLTopology, *, strict: bool = False) -> ValidationResult:
    """error / warning / info をすべて返す。

    Args:
        strict: True なら warning を error に昇格する (ADR-0002 D8 の strict モード)
    """
    issues = _collect(topology)
    result = ValidationResult()
    for issue in issues:
        if issue.severity == "warning" and strict:
            issue = ValidationError(issue.path, f"{issue.message} (strict)", "error")
        {"error": result.errors, "warning": result.warnings, "info": result.notes}[issue.severity].append(issue)
    return result


def _collect(topology: MLNDLTopology) -> list[ValidationError]:
    errors: list[ValidationError] = []

    # ── ID レジストリを収集 ──────────────────────────────────────────────
    node_ids: set[str] = set()
    interface_ids: set[str] = set()
    lag_ids: set[str] = set()
    vlan_ids: set[str] = set()
    l3vni_ids: set[str] = set()
    vrf_ids: set[str] = set()
    l3interface_ids: set[str] = set()
    iface_node: dict[str, str] = {}      # L1 interface id → node id
    lag_nodes: dict[str, set[str]] = {}  # LAG id → node id (LAG は機器 1 台。ADR-0023 D1)
    es_ids: set[str] = set()
    member_lag: dict[str, str] = {}      # LAG のメンバー L1 IF id → LAG id
    subif_ids: set[str] = set()
    subif_nodes: dict[str, set[str]] = {}  # サブ IF id → 親から導出した node id 群
    l3iface_node: dict[str, str] = {}    # L3 interface id → node id

    if topology.layer1:
        l1 = topology.layer1
        node_ids = {n.id for n in l1.nodes}
        interface_ids = {i.id for i in l1.interfaces}
        lag_ids = {lag.id for lag in l1.lags}
        iface_node = {i.id: i.node for i in l1.interfaces}
        lag_nodes = {lag.id: {lag.node} for lag in l1.lags}
        member_lag = {m: lag.id for lag in l1.lags for m in lag.members}
        es_ids = {es.id for es in l1.ethernet_segments}
    segments = ethernet_segments(topology)

    if topology.layer2:
        l2 = topology.layer2
        vlan_ids = {v.id for v in l2.vlans}
        l3vni_ids = {v.id for v in l2.vxlans if v.type == "l3vni"}
        subif_ids = {si.id for si in l2.subinterfaces}
        for si in l2.subinterfaces:
            parent = si.attaches_to.target
            if parent in iface_node:
                subif_nodes[si.id] = {iface_node[parent]}
            elif parent in lag_nodes:
                subif_nodes[si.id] = set(lag_nodes[parent])

    if topology.layer3:
        l3 = topology.layer3
        vrf_ids = {v.id for v in l3.vrfs}
        l3interface_ids = {i.id for i in l3.interfaces}
        l3iface_node = {i.id: i.node for i in l3.interfaces}

    # VTEP id → 終端するノード群 (sources の L3 IF から導出。ADR-0014)
    vtep_nodes: dict[str, set[str]] = {}
    if topology.layer2:
        vtep_nodes = {
            v.id: {l3iface_node[s] for s in v.sources if s in l3iface_node}
            for v in topology.layer2.vteps
        }

    # ── ID の文法 (ADR-0002 D1) ──────────────────────────────────────────
    _check_id_grammar(topology, errors)

    # ── 参照の存在 (ADR-0015): スキーマの Ref を読んで、全参照を検査する ────
    _check_refs(topology, topology.index(), errors)

    # attaches_to / VLAN のポートのキーが指す ID 空間 (ADR-0001 D8)
    spaces = {
        "node": node_ids, "interface": interface_ids, "lag": lag_ids,
        "vlan": vlan_ids, "subinterface": subif_ids, "ethernet_segment": es_ids,
    }

    # ── ID の一意性 (ADR-0002 D5) ───────────────────────────────────────
    _check_id_uniqueness(topology, errors)

    # ── Layer 1 ──────────────────────────────────────────────────────────
    if topology.layer1:
        _validate_l1(topology.layer1, iface_node, member_lag, spaces, errors)
        _validate_l1_stacking(topology, errors)

    # ── L2VNI と機器ごとの VLAN の文脈 (ADR-0026) ──────────────────────────
    segment_of = _segment_of_leg(topology.layer1)
    vni_ctx = _L2vniContext.build(topology, segments, segment_of)

    # ── Layer 2 ──────────────────────────────────────────────────────────
    if topology.layer2:
        _validate_l2(
            topology.layer2,
            node_ids, iface_node, lag_nodes, member_lag, spaces, segments, segment_of,
            vtep_nodes, vni_ctx,
            errors,
        )

    # ── bridge (ADR-0018 D1) ─────────────────────────────────────────────
    if topology.layer2 and topology.layer2.bridges:
        _validate_bridges(topology, spaces, member_lag, segments, errors)

    # ── Layer 3 ──────────────────────────────────────────────────────────
    if topology.layer3:
        _validate_l3(
            topology.layer3, topology.layer2,
            node_ids, iface_node, lag_nodes, subif_nodes, spaces,
            l3vni_ids, vrf_ids, l3interface_ids, l3iface_node, vlan_ids,
            errors,
        )

    # ── L2VNI の VLAN と anycast gateway (ADR-0026 D5・D6) ─────────────────
    _validate_l2vnis(topology, vni_ctx, node_ids, errors)
    _validate_overlay_domains(topology, errors)
    if topology.layer3:
        _check_anycast_consistency(topology.layer3, vlan_ids, vni_ctx, errors)

    # ── VTEP (ADR-0014) ──────────────────────────────────────────────────
    if topology.layer2 and topology.layer2.vteps:
        _validate_vteps(topology, vtep_nodes, segments, errors)

    # ── VLAN の端点 (ADR-0013 D7) ─────────────────────────────────────────
    _check_vlan_endpoints(topology, errors)

    # ── 制御プレーン (ADR-0010) ──────────────────────────────────────────
    if topology.control_plane:
        _validate_control_plane(topology, errors)

    # ── 規約 (warning) ───────────────────────────────────────────────────
    _check_conventions(topology, errors)

    return errors


# ---------------------------------------------------------------------------
# Layer 1
# ---------------------------------------------------------------------------

def _validate_l1(l1, iface_node, member_lag, spaces, errors):
    # 参照の存在 (node / endpoints / members) は _check_refs が検査する (ADR-0015)
    _validate_ethernet_segments(l1, iface_node, member_lag, spaces, errors)

    # attaches_to
    for i, node in enumerate(l1.nodes):
        if node.attaches_to is not None:
            _check_attaches_to(node.attaches_to, f"layer1.nodes[{i}].attaches_to", spaces, errors)
    for i, iface in enumerate(l1.interfaces):
        if iface.attaches_to is not None:
            _check_attaches_to(iface.attaches_to, f"layer1.interfaces[{i}].attaches_to", spaces, errors)


def _validate_l1_stacking(topology: MLNDLTopology, errors: list[ValidationError]) -> None:
    """L1 IF の線と載り方 (ADR-0030 D6)

    role は読まず、参照の形だけで決める。「ホスト」は機器の attaches_to の 1 段先 (連鎖はたどらない)。
      1. 1 つの L1 IF は L1 リンク 1 本の端にしかならない
      2. L1 IF の attaches_to: {interface:} の先の IF の機器は、自分の機器か、自分の機器のホスト
      3. 1 つの L1 IF の上に載る IF のうち、載る先と別の機器のものは 1 つまで (同じ機器の VF などは数えない)
      4. L1 リンクの片端の機器がホスト H に載るなら、もう片端の機器は H か、H に載る機器
      5. 別の機器の L1 IF の上に載る L1 IF は、L1 リンクの端にならない
    端や載る先の id が未定義なら出さない (_check_refs / _check_attaches_to が出す)
    """
    l1 = topology.layer1
    if l1 is None:
        return
    iface_node = {i.id: i.node for i in l1.interfaces}
    index_of = {i.id: n for n, i in enumerate(l1.interfaces)}
    hosts = l1_node_hosts(topology)
    supports = l1_interface_supports(topology)

    # 1. 1 つの L1 IF は L1 リンク 1 本の端
    first_link: dict[str, str] = {}
    for n, link in enumerate(l1.links):
        for end in dict.fromkeys(link.endpoints):
            if end not in iface_node:
                continue
            if end in first_link:
                errors.append(ValidationError(
                    f"layer1.links[{n}]",
                    f"'{end}' はすでに L1 リンク '{first_link[end]}' の端です。1 つの L1 IF は L1 リンク 1 本の端にしかなれません。"
                    f"別のポートを足すか、片方のリンクを消してください。vSwitch のアップリンクは vmnic と線で結ばず、"
                    f"attaches_to: {{interface: <vmnic>}} で載せます (ADR-0030 D6)",
                ))
            else:
                first_link[end] = link.id

    # 2. 載る先の IF の機器は、自分の機器か、自分の機器のホスト
    wrong_host: set[str] = set()
    for iface_id, target in supports.items():
        own, target_node = iface_node[iface_id], iface_node[target]
        if target_node == own or hosts.get(own) == target_node:
            continue
        wrong_host.add(iface_id)
        where = f"自分の機器 '{own}' か、'{own}' が載るホスト '{hosts[own]}' " if own in hosts else f"自分の機器 '{own}' "
        errors.append(ValidationError(
            f"layer1.interfaces[{index_of[iface_id]}].attaches_to.interface",
            f"'{iface_id}' は機器 '{own}' の IF ですが、載る先の '{target}' は機器 '{target_node}' の IF です。"
            f"L1 IF が載る先は、{where}の L1 IF です (ADR-0030 D6)",
        ))

    # 3. 1 つの L1 IF の上に載る別の機器の IF は 1 つまで
    stacked: dict[str, list[str]] = defaultdict(list)
    for iface_id, target in supports.items():
        if iface_id not in wrong_host and iface_node[iface_id] != iface_node[target]:
            stacked[target].append(iface_id)
    for target, ifaces in stacked.items():
        for iface_id in ifaces[1:]:
            errors.append(ValidationError(
                f"layer1.interfaces[{index_of[iface_id]}].attaches_to.interface",
                f"'{target}' の上には、別の機器の '{ifaces[0]}' がすでに載っています ('{iface_id}' は機器 '{iface_node[iface_id]}' の IF)。"
                f"1 つの L1 IF の上に載る別の機器の L1 IF は 1 つだけです。1 つの vmnic を 2 つの vSwitch や 2 つのアップリンクで"
                f"使っていないか確かめてください。同じ機器の L1 IF (SR-IOV の VF など) はいくつでも載せられます (ADR-0030 D6)",
            ))

    # 4. ホストに載る機器の線は、同じホストの中だけ
    for n, link in enumerate(l1.links):
        a, b = link.endpoints
        if a not in iface_node or b not in iface_node:
            continue
        for x, y in ((a, b), (b, a)):
            nx, ny = iface_node[x], iface_node[y]
            h = hosts.get(nx)
            if h is None or ny == h or hosts.get(ny) == h:
                continue
            errors.append(ValidationError(
                f"layer1.links[{n}]",
                f"片端 '{x}' の機器 '{nx}' はホスト '{h}' に載りますが、もう片端 '{y}' の機器 '{ny}' は '{h}' 自身でも、"
                f"'{h}' に載る機器でもありません。ホストに載る機器を線で結べるのは、同じホストの機器か、ホスト自身です。"
                f"VM の vNIC は、同じホストの vSwitch のポートと結んでください (ADR-0030 D6)",
            ))
            break

    # 5. 別の機器の IF の上に載る L1 IF は、L1 リンクの端にならない
    for n, link in enumerate(l1.links):
        for end in dict.fromkeys(link.endpoints):
            target = supports.get(end)
            if target is None or iface_node[target] == iface_node[end]:
                continue
            errors.append(ValidationError(
                f"layer1.links[{n}]",
                f"'{end}' は attaches_to で別の機器 '{iface_node[target]}' の L1 IF '{target}' の上に載っているので、"
                f"L1 リンクの端にはなれません。載る関係は attaches_to だけで書き、線は書かないでください。"
                f"VF や macvtap のように線を持たせるなら、載る先と同じ機器 (ホスト) の L1 IF にします (ADR-0030 D6)",
            ))


def _validate_ethernet_segments(l1, iface_node, member_lag, spaces, errors):
    """Ethernet Segment の脚 (ADR-0023 D7)

    - 脚は機器ごとに 1 つ (同じ機器の中で束ねるのは LAG)
    - 1 つの脚 (と、その L1 IF) は 1 つの ES にだけ入る
    - LAG とそのメンバーを同じ ES に併記しない。LAG のメンバーだけを書いたら LAG を促す (warning)
    - 脚どうしが L1 リンクでつながっていたら、2 台をつなぐピアリンクを脚にした疑い
    """
    peer: dict[str, str] = {}
    for link in l1.links:
        x, y = link.endpoints
        peer[x], peer[y] = y, x
    lags = {g.id: g for g in l1.lags}
    owner: dict[str, str] = {}              # 脚の参照先・脚の L1 IF → それを脚に持つ最初の ES
    for i, es in enumerate(l1.ethernet_segments):
        written = {m.target for m in es.members}
        node_of: dict[str, str] = {}        # 機器 → その機器の脚
        legs_of: dict[str, set[str]] = {}   # 脚 → 脚の L1 IF
        for j, m in enumerate(es.members):
            path = f"layer1.ethernet_segments[{i}].members[{j}].{m.kind}"
            kind = _resolve_ref(m.kind, m.target, spaces, path, errors, accepts=("interface", "lag"))
            if kind is None:
                continue
            if m.target in legs_of:
                errors.append(ValidationError(path, f"'{m.target}' はこの Ethernet Segment にすでに書かれています (ADR-0023 D7)"))
                continue
            if kind == "interface" and member_lag.get(m.target) is not None:
                lag = member_lag[m.target]
                if lag in written:
                    errors.append(ValidationError(
                        path,
                        f"'{m.target}' は LAG '{lag}' のメンバーです。LAG とそのメンバーを同じ Ethernet Segment に"
                        f"書くことはできません。LAG だけを書いてください (ADR-0023 D7)",
                    ))
                    continue
                errors.append(ValidationError(
                    path,
                    f"'{m.target}' は LAG '{lag}' のメンバーです。脚が LAG なら LAG を指して書いてください (lag: {lag})"
                    f" (ADR-0023 D3)",
                    "warning",
                ))
            if kind == "lag":
                node, legs = lags[m.target].node, set(lags[m.target].members)
            else:
                node, legs = iface_node[m.target], {m.target}
            legs_of[m.target] = legs
            if node in node_of:
                errors.append(ValidationError(
                    path,
                    f"機器 '{node}' の脚が '{node_of[node]}' と '{m.target}' の 2 つあります。Ethernet Segment の脚は"
                    f"機器ごとに 1 つです。同じ機器のポートを束ねるなら、その機器の LAG にまとめてください (ADR-0023 D2)",
                ))
            node_of.setdefault(node, m.target)
            for key in sorted({m.target} | legs):
                if key in owner and owner[key] != es.id:
                    errors.append(ValidationError(
                        path,
                        f"'{key}' は Ethernet Segment '{owner[key]}' の脚でもあります。1 つの脚は 1 つの"
                        f" Ethernet Segment にだけ入ります (ADR-0023 D7)",
                    ))
                    break
            for key in {m.target} | legs:
                owner.setdefault(key, es.id)

        # 脚どうしがリンクでつながっている = ピアリンクを脚にした疑い
        leg_owner = {leg: t for t, legs in legs_of.items() for leg in legs}
        reported: set[frozenset[str]] = set()
        for j, m in enumerate(es.members):
            for leg in sorted(legs_of.get(m.target, ())):
                other = leg_owner.get(peer.get(leg, ""))
                pair = frozenset((m.target, other or ""))
                if other is None or other == m.target or pair in reported:
                    continue
                reported.add(pair)
                errors.append(ValidationError(
                    f"layer1.ethernet_segments[{i}].members[{j}]",
                    f"脚 '{m.target}' と '{other}' が L1 リンクでつながっています。Ethernet Segment の脚は相手 (ホスト / CE)"
                    f" に向かうポートです。2 台をつなぐピアリンクは脚にせず、普通の LAG として書きます (ADR-0023 D6)",
                ))


# ---------------------------------------------------------------------------
# Layer 2
# ---------------------------------------------------------------------------

def _port_nodes(kind, target, iface_node, lag_nodes, segments) -> set[str]:
    """VLAN のポートが載るノード群を返す。ノードは interface / lag / ethernet_segment から導く (ADR-0013 D2)"""
    if kind == "interface":
        return {iface_node[target]}
    if kind == "lag":
        return set(lag_nodes[target])
    if kind == "ethernet_segment":
        return set(segments[target].nodes) if target in segments else set()
    return set()


def _segment_of_leg(l1) -> dict[str, str]:
    """Ethernet Segment の脚 (LAG / L1 IF の id) と、脚の LAG のメンバー → ES の id"""
    if l1 is None:
        return {}
    lag_members = {g.id: g.members for g in l1.lags}
    out: dict[str, str] = {}
    for es in l1.ethernet_segments:
        for m in es.members:
            out.setdefault(m.target, es.id)
            for leg in (lag_members.get(m.target, []) if m.lag is not None else []):
                out.setdefault(leg, es.id)
    return out


def _check_segment_ports(ports, listed, segment_of, segments, what, adr, errors, partial_ok=False) -> set[int]:
    """ポートの並び (VLAN / bridge) で、Ethernet Segment とその脚の併記 (error) と、脚の一部だけ (warning) を検査する

    ports: (パス, ポート) の並び。戻り値は ES との併記で error にしたポートの位置 (ほかの検査を重ねないため)
    """
    skipped: set[int] = set()
    partial: dict[str, list[tuple[str, str]]] = {}      # ES id → この並びに書かれた脚 (パス, 参照先)
    for k, (path, pr) in enumerate(ports):
        if pr.kind == "ethernet_segment":
            continue
        es = segment_of.get(pr.target)
        if es is None:
            continue
        if es in listed:
            skipped.add(k)
            errors.append(ValidationError(
                f"{path}.{pr.kind}",
                f"'{pr.target}' は Ethernet Segment '{es}' の脚です。Ethernet Segment とその脚を同じ{what}に"
                f"書くことはできません。{{ethernet_segment: {es}}} だけを書いてください ({adr} / ADR-0023 D7)",
            ))
        elif es in segments and pr.target in segments[es].members:
            partial.setdefault(es, []).append((path, pr.target))
    for es, got in partial.items():
        if partial_ok:
            break                       # 脚が番号の違う VLAN に分かれた error を出す VLAN には重ねない (ADR-0026 D5)
        written = {t for _, t in got}
        missing = [m for m in segments[es].members if m not in written]
        if missing:
            path, target = got[0]
            errors.append(ValidationError(
                path,
                f"'{target}' は Ethernet Segment '{es}' の脚ですが、この{what}には同じ Ethernet Segment の"
                f" {' / '.join(missing)} がありません。脚のすべての機器に載せるなら {{ethernet_segment: {es}}} と"
                f"書いてください (ADR-0023 D7)",
                "warning",
            ))
    return skipped


def _validate_l2(l2, node_ids, iface_node, lag_nodes, member_lag, spaces, segments, segment_of,
                 vtep_nodes, vni_ctx, errors):
    # VLAN trunk_ports / access_ports (ADR-0013)
    # interface (L1 IF)・lag (LAG)・ethernet_segment (ES) で指す。node は書かず、参照先から導出する
    vlans_on_node: dict[tuple[str, int], list[str]] = {}
    for i, vlan in enumerate(l2.vlans):
        ports = [(f"trunk_ports[{j}]", pr) for j, pr in enumerate(vlan.trunk_ports)]
        ports += [(f"access_ports[{j}]", pr) for j, pr in enumerate(vlan.access_ports)]
        listed = {pr.target for _, pr in ports}
        skipped = _check_segment_ports([(f"layer2.vlans[{i}].{w}", pr) for w, pr in ports], listed,
                                       segment_of, segments, " VLAN ", "ADR-0013 D3", errors,
                                       partial_ok=vlan.id in vni_ctx.es_split_vlans)
        seen: dict[str, str] = {}
        for k, (where, pr) in enumerate(ports):
            path = f"layer2.vlans[{i}].{where}"
            if pr.target in seen:
                errors.append(ValidationError(
                    f"{path}.{pr.kind}",
                    f"'{pr.target}' はこの VLAN の {seen[pr.target]} にも書かれています (ADR-0013 D4)",
                ))
            else:
                seen[pr.target] = where
            kind = _resolve_ref(pr.kind, pr.target, spaces, f"{path}.{pr.kind}", errors, accepts=PORT_KEYS)
            nodes = _port_nodes(kind, pr.target, iface_node, lag_nodes, segments)
            for node in nodes:
                owners = vlans_on_node.setdefault((node, vlan.vlan_id), [])
                if vlan.id not in owners:
                    owners.append(vlan.id)

            # LAG のメンバーに VLAN は設定しない。設定は LAG 側にあり、メンバーはそれを継承する
            lag = member_lag.get(pr.target) if kind == "interface" else None
            if lag is None or k in skipped:
                continue
            if lag in listed:
                errors.append(ValidationError(
                    f"{path}.interface",
                    f"'{pr.target}' は LAG '{lag}' のメンバーです。LAG とそのメンバーを同じ VLAN に"
                    f"書くことはできません。LAG だけを書いてください (ADR-0013 D3)",
                ))
            else:
                errors.append(ValidationError(
                    f"{path}.interface",
                    f"'{pr.target}' は LAG '{lag}' のメンバーです。VLAN は LAG を指して書いてください"
                    f" (lag: {lag}) (ADR-0013 D3)",
                    "warning",
                ))

    # VLAN ID — 同一ノード上で別の VLAN エントリが同じ vlan_id を使っていないか
    # (別ノードで同じ番号を使うのはサイトローカルな再利用として許容する)。
    # SVI もその機器の番号を使うので数える (ADR-0026 D4)
    via_svi: set[tuple[str, int, str]] = set()
    for vlan in l2.vlans:
        for node in sorted(vni_ctx.svi_nodes.get(vlan.id, ())):
            owners = vlans_on_node.setdefault((node, vlan.vlan_id), [])
            if vlan.id not in owners:
                owners.append(vlan.id)
                via_svi.add((node, vlan.vlan_id, vlan.id))
    for (node, vid), owners in vlans_on_node.items():
        if len(owners) > 1:
            svi = [o for o in owners if (node, vid, o) in via_svi]
            note = (f"。'{node}' の SVI が {' / '.join(svi)} を指しています (SVI もその機器の番号を使います。ADR-0026 D4)"
                    if svi else "")
            errors.append(ValidationError(
                f"layer2.vlans[{', '.join(owners)}]",
                f"ノード '{node}' 上で VLAN ID {vid} が重複しています ({' / '.join(owners)}){note}",
            ))

    # Subinterfaces (ADR-0012)
    seen_tag: dict[tuple[str, int], int] = {}
    for i, si in enumerate(l2.subinterfaces):
        at = si.attaches_to
        _resolve_ref(at.kind, at.target, spaces, f"layer2.subinterfaces[{i}].attaches_to.{at.kind}", errors,
                     accepts=("interface", "lag"))
        key = (at.target, si.vlan_id)
        if key in seen_tag:
            errors.append(ValidationError(
                f"layer2.subinterfaces[{i}].vlan_id",
                f"'{at.target}' 上で VLAN タグ {si.vlan_id} が subinterfaces[{seen_tag[key]}] と"
                f"重複しています (ADR-0012 D5)",
            ))
        else:
            seen_tag[key] = i

    # VxLAN — VNI 一意性チェック
    seen_vnis: dict[int, str] = {}
    for i, vx in enumerate(l2.vxlans):
        if vx.vni in seen_vnis:
            errors.append(ValidationError(
                f"layer2.vxlans[{i}].vni",
                f"VNI {vx.vni} が '{seen_vnis[vx.vni]}' と重複しています",
            ))
        else:
            seen_vnis[vx.vni] = vx.id

        if isinstance(vx, L2VxLAN):
            _check_vni_vteps(vx, i, vtep_nodes, errors)
            # 参加機器の VLAN は _validate_l2vnis で見る (ADR-0026 D5)


@dataclass
class _L2vniContext:
    """L2VNI と機器ごとの VLAN を見る検査が共有する値 (ADR-0026 D4・D5)

    - port_nodes / svi_nodes: VLAN の id → ポート / SVI を持つ機器
    - vlan_l2vnis: VLAN の id → その VLAN を vlans に書いた L2VNI の id
    - bad_vlans: 2 つ以上の L2VNI に入った VLAN (D5 の 4)。ほかの L2VNI の検査と D6 から外す
    - bad_nodes: L2VNI の id → その L2VNI の VLAN が 2 つ以上ある機器 (D5 の 5)。D5 の 7 と D6 から外す
    - es_splits: (L2VNI の位置, ES の id, VLAN の id 群)。ES の脚が番号の違う VLAN に分かれたもの (D5 の 6)
    - es_split_vlans: es_splits の VLAN。ADR-0023 D7 の「脚の一部だけ」の warning を重ねない
    """

    port_nodes: dict[str, set[str]] = field(default_factory=dict)
    svi_nodes: dict[str, set[str]] = field(default_factory=dict)
    vlan_l2vnis: dict[str, list[str]] = field(default_factory=dict)
    bad_vlans: set[str] = field(default_factory=set)
    bad_nodes: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    es_splits: list[tuple[int, str, list[str]]] = field(default_factory=list)
    es_split_vlans: set[str] = field(default_factory=set)

    @classmethod
    def build(cls, topology: MLNDLTopology, segments, segment_of) -> "_L2vniContext":
        ctx = cls(port_nodes=vlan_port_nodes(topology, segments), svi_nodes=vlan_svi_nodes(topology),
                  vlan_l2vnis=vlan_l2vnis(topology))
        if not topology.layer2:
            return ctx
        ctx.bad_vlans = {v for v, vnis in ctx.vlan_l2vnis.items() if len(vnis) > 1}
        vlans = {v.id: v for v in topology.layer2.vlans}
        for i, vx in enumerate(topology.layer2.vxlans):
            if not isinstance(vx, L2VxLAN):
                continue
            mine = [v for v in vx.vlans if v in vlans and v not in ctx.bad_vlans]
            # D5 の 5: 1 台の機器に、この L2VNI の VLAN が 2 つ以上
            per_node: dict[str, list[str]] = {}
            for v in mine:
                for node in ctx.port_nodes.get(v, set()) | ctx.svi_nodes.get(v, set()):
                    per_node.setdefault(node, []).append(v)
            ctx.bad_nodes[vx.id] = {n: vs for n, vs in per_node.items() if len(vs) > 1}
            # D5 の 6: 同じ ES の脚が、この L2VNI の番号の違う VLAN に分かれている
            per_es: dict[str, list[str]] = {}
            for v in mine:
                for pr in [*vlans[v].trunk_ports, *vlans[v].access_ports]:
                    es = pr.ethernet_segment if pr.ethernet_segment is not None else segment_of.get(pr.target)
                    if es is not None and v not in per_es.setdefault(es, []):
                        per_es[es].append(v)
            for es, vs in per_es.items():
                if len({vlans[v].vlan_id for v in vs}) > 1:
                    ctx.es_splits.append((i, es, vs))
                    ctx.es_split_vlans.update(vs)
        return ctx


def _validate_l2vnis(topology: MLNDLTopology, ctx: _L2vniContext, node_ids, errors) -> None:
    """L2VNI の vlans の検査 (ADR-0026 D5)。機器は ポート ∪ SVI で数える (D4)"""
    if not topology.layer2:
        return
    vlans = {v.id: v for v in topology.layer2.vlans}
    l2vnis = [(i, vx) for i, vx in enumerate(topology.layer2.vxlans) if isinstance(vx, L2VxLAN)]
    index_of = {vx.id: i for i, vx in l2vnis}
    participants = l2vni_participants(topology)
    gateways = l2vni_domain_gateways(topology)       # ADR-0029 D6: ドメインをまたぐ機器 (BGW) には 10 を出さない
    svis_of: dict[str, list] = {}
    if topology.layer3:
        for iface in topology.layer3.interfaces:
            if iface.attaches_to is not None and iface.attaches_to.kind == "vlan":
                svis_of.setdefault(iface.attaches_to.target, []).append(iface)

    # 4: 1 つの VLAN が 2 つ以上の L2VNI に
    for v in sorted(ctx.bad_vlans):
        first, *rest = ctx.vlan_l2vnis[v]
        for other in rest:
            i = index_of[other]
            j = topology.layer2.vxlans[i].vlans.index(v)
            errors.append(ValidationError(
                f"layer2.vxlans[{i}].vlans[{j}]",
                f"VLAN '{v}' は L2VNI '{first}' と '{other}' の両方の vlans にあります。"
                f"1 つの VLAN は 1 つの L2VNI に載せます (ADR-0026 D5)",
            ))

    for i, vx in l2vnis:
        path = f"layer2.vxlans[{i}]"
        mine = [v for v in vx.vlans if v in vlans and v not in ctx.bad_vlans]
        bad_nodes = ctx.bad_nodes.get(vx.id, {})

        # 5: 1 台の機器に 2 つ以上
        for node in sorted(bad_nodes):
            errors.append(ValidationError(
                f"{path}.vlans",
                f"機器 '{node}' に、L2VNI '{vx.id}' の VLAN が {len(bad_nodes[node])} つあります"
                f" ({' / '.join(bad_nodes[node])})。1 つのブロードキャストドメインを 1 台の機器の中で "
                f"2 つの番号にすることになります。1 台の機器で 1 つの VNI に載せる VLAN は 1 つです (ADR-0026 D5)",
            ))

        # 6: ES の脚が番号の違う VLAN に
        for k, es, vs in ctx.es_splits:
            if k != i:
                continue
            listed = " / ".join(f"{v} ({vlans[v].vlan_id})" for v in vs)
            errors.append(ValidationError(
                f"{path}.vlans",
                f"Ethernet Segment '{es}' の脚が、L2VNI '{vx.id}' の番号の違う VLAN に分かれています ({listed})。"
                f"相手からは 1 本の LAG に見えるので、脚の機器の番号は 1 つです。"
                f"{{ethernet_segment: {es}}} を 1 つの VLAN に書いてください (ADR-0026 D5)",
            ))

        # 7: SVI の vrf の食い違い (5 の機器は外す)
        svis = [s for v in mine for s in svis_of.get(v, []) if s.node not in bad_nodes]
        if svis:
            first = svis[0]
            other = next((s for s in svis[1:] if s.vrf != first.vrf), None)
            if other is not None:
                errors.append(ValidationError(
                    f"{path}.vlans",
                    f"L2VNI '{vx.id}' の SVI の vrf が食い違っています: '{first.id}' は {first.vrf or '(vrf なし)'}、"
                    f"'{other.id}' は {other.vrf or '(vrf なし)'}。同じブロードキャストドメインのゲートウェイは"
                    f"同じ VRF に置きます (ADR-0026 D5)",
                ))

        # 9: 同じ番号の VLAN が 2 つ
        by_vid: dict[int, list[str]] = {}
        for v in [v for v in vx.vlans if v in vlans]:
            by_vid.setdefault(vlans[v].vlan_id, []).append(v)
        for vid, vs in by_vid.items():
            if len(vs) > 1:
                errors.append(ValidationError(
                    f"{path}.vlans",
                    f"L2VNI '{vx.id}' の vlans に、番号 {vid} の VLAN が {len(vs)} つあります ({' / '.join(vs)})。"
                    f"同じブロードキャストドメインの同じ番号は、1 つの VLAN のエントリにまとめてください (ADR-0026 D3)",
                    "warning",
                ))

        # 10: 参加機器に vlans のどの VLAN もない。どの VLAN にもポートと SVI がなければ判断できないので見ない
        carried = set().union(*(ctx.port_nodes.get(v, set()) | ctx.svi_nodes.get(v, set())
                                for v in vx.vlans if v in vlans))
        if carried:
            for m in sorted(participants.get(vx.id, set()) - carried - gateways.get(vx.id, set())):
                if m in node_ids:
                    errors.append(ValidationError(
                        path,
                        f"機器 '{m}' は VTEP で L2VNI '{vx.id}' に参加していますが、vlans のどの VLAN のポートも"
                        f" SVI もありません。VNI を中継するだけの機器なら、このままでかまいません。"
                        f"そうでなければ VLAN の載せ忘れか、vlans への書き忘れです (ADR-0026 D5)",
                        "warning",
                    ))


def _validate_overlay_domains(topology: MLNDLTopology, errors) -> None:
    """オーバーレイのドメイン (ADR-0029 D5)。参照の存在は Ref の汎用の検査"""
    l2 = topology.layer2
    if not l2:
        return
    with_domain = [v for v in l2.vteps if v.overlay_domain is not None]
    without = [v for v in l2.vteps if v.overlay_domain is None]

    # 2: 書いた VTEP と書かない VTEP の混在
    if with_domain and without:
        i = next(k for k, v in enumerate(l2.vteps) if v.overlay_domain is None)
        listed = " / ".join(v.id for v in without[:3]) + (" など" if len(without) > 3 else "")
        errors.append(ValidationError(
            f"layer2.vteps[{i}].overlay_domain",
            f"VTEP '{with_domain[0].id}' には overlay_domain が書いてありますが、{listed} には書いてありません。"
            f"overlay_domain を使うなら、すべての VTEP に書いてください。書かない VTEP があると、"
            f"暗黙の 1 つのドメインなのか書き忘れなのか分かりません (ADR-0029 D3・D5)",
        ))
    else:
        # 3: ドメインをまたぐ L2VNI に、ドメインをつなぐ機器がない (2 の error があるときは出さない)
        domains = l2vni_overlay_domains(topology)
        gateways = l2vni_domain_gateways(topology)
        defined = {od.id for od in l2.overlay_domains}
        for i, vx in enumerate(l2.vxlans):
            if not isinstance(vx, L2VxLAN):
                continue
            doms = [d for d in domains.get(vx.id, []) if d != IMPLICIT_DOMAIN]
            if any(d not in defined for d in doms):
                continue                     # 未定義のドメインは Ref の error で示す。重ねて出さない
            if len(doms) >= 2 and not gateways.get(vx.id):
                errors.append(ValidationError(
                    f"layer2.vxlans[{i}].vteps",
                    f"L2VNI '{vx.id}' の VTEP は {len(doms)} つのオーバーレイのドメイン ({' / '.join(doms)}) にまたがっていますが、"
                    f"2 つ以上のドメインに VTEP を持つ機器がありません。ドメインのあいだはトンネルを張らないので、"
                    f"このままでは L2VNI がドメインごとに分かれます。ドメインをつなぐ機器 (境界ゲートウェイ、BGW) の VTEP を"
                    f"それぞれのドメインに書き、vteps に足してください (ADR-0029 D5)",
                ))

    # 4: どの VTEP も属さないドメイン
    used = {v.overlay_domain for v in with_domain}
    for i, od in enumerate(l2.overlay_domains):
        if od.id not in used:
            errors.append(ValidationError(
                f"layer2.overlay_domains[{i}]",
                f"オーバーレイのドメイン '{od.id}' に属する VTEP がありません。VTEP の overlay_domain に書くか、"
                f"使わないなら overlay_domains から外してください (ADR-0029 D5)",
                "warning",
            ))


def _validate_bridges(topology: MLNDLTopology, spaces, member_lag, segments, errors) -> None:
    """bridge のポート (ADR-0018 D1)。ポートの形は VLAN のポートと同じ (ADR-0013 / ADR-0023 D5)"""
    l2 = topology.layer2
    peer: dict[str, str] = {}
    if topology.layer1:
        for link in topology.layer1.links:
            x, y = link.endpoints
            peer[x], peer[y] = y, x
    lag_members = {g.id: set(g.members) for g in topology.layer1.lags} if topology.layer1 else {}
    segment_of = _segment_of_leg(topology.layer1)
    vlan_ports = {pr.target for v in l2.vlans for pr in [*v.trunk_ports, *v.access_ports]}
    owner: dict[str, str] = {}          # ポートの参照先 → それを書いた最初の bridge
    for i, br in enumerate(l2.bridges):
        if len(br.ports) == 1:
            errors.append(ValidationError(
                f"layer2.bridges[{i}].ports",
                f"bridge '{br.id}' のポートが 1 つしかありません。L2 セグメントは 2 つ以上のポートのあいだでフレームを転送します。"
                f"相手の拠点がトポロジー外なら、このままでかまいません (ADR-0018 D1)",
                "warning",
            ))
        listed = {p.target for p in br.ports}
        skipped = _check_segment_ports([(f"layer2.bridges[{i}].ports[{j}]", p) for j, p in enumerate(br.ports)],
                                       listed, segment_of, segments, " bridge ", "ADR-0018 D1", errors)
        legs_of: dict[str, set[str]] = {}
        for j, port in enumerate(br.ports):
            key = port.kind
            path = f"layer2.bridges[{i}].ports[{j}].{key}"
            kind = _resolve_ref(key, port.target, spaces, path, errors, accepts=PORT_KEYS)
            if port.target in legs_of:
                errors.append(ValidationError(path, f"'{port.target}' はこの bridge にすでに書かれています (ADR-0018 D1)"))
                continue
            if kind == "lag":
                legs_of[port.target] = lag_members.get(port.target, set())
            elif kind == "ethernet_segment":
                legs_of[port.target] = set(segments[port.target].legs) if port.target in segments else set()
            else:
                legs_of[port.target] = {port.target}
            if j in skipped:
                continue
            if port.target in owner and owner[port.target] != br.id:
                errors.append(ValidationError(
                    path,
                    f"'{port.target}' は bridge '{owner[port.target]}' のポートでもあります。1 つのポートは 1 つの L2 セグメントに"
                    f"しか属しません (ADR-0018 D1)",
                ))
            owner.setdefault(port.target, br.id)
            if port.target in vlan_ports:
                errors.append(ValidationError(
                    path,
                    f"'{port.target}' は VLAN のポートにも書かれています。事業者網の箱のポートは bridge にだけ書きます"
                    f" (ADR-0018 D1)",
                    "warning",
                ))
            lag = member_lag.get(port.target) if kind == "interface" else None
            if lag is not None:
                errors.append(ValidationError(
                    path,
                    f"'{port.target}' は LAG '{lag}' のメンバーです。LAG とそのメンバーを同じ bridge に書くことはできません。"
                    f"LAG だけを書いてください (ADR-0018 D1)" if lag in listed else
                    f"'{port.target}' は LAG '{lag}' のメンバーです。bridge には LAG を書いてください (lag: {lag}) (ADR-0018 D1)",
                    "error" if lag in listed else "warning",
                ))
        # ポートの対向が同じ bridge のポートなら、拠点のルーター (bridge を使う側) のポートを書いた疑い
        all_legs = set().union(*legs_of.values()) if legs_of else set()
        for j, port in enumerate(br.ports):
            if any(peer.get(leg) in all_legs for leg in legs_of.get(port.target, ())):
                errors.append(ValidationError(
                    f"layer2.bridges[{i}].ports[{j}].{port.kind}",
                    f"'{port.target}' の L1 リンクの対向も、この bridge のポートです。ports には転送する側 (事業者網の箱) の"
                    f"ポートだけを書き、拠点のルーターのポートは書きません (ADR-0018 D1)",
                    "warning",
                ))


def _check_vni_vteps(vx, i, vtep_nodes, errors) -> set[str]:
    """VNI の vteps を解決し、参加するノード群を返す (ADR-0014 D3)"""
    participants: set[str] = set()
    seen: set[str] = set()
    for j, vt in enumerate(vx.vteps):
        path = f"layer2.vxlans[{i}].vteps[{j}]"
        if vt in seen:
            errors.append(ValidationError(path, f"VTEP '{vt}' が重複しています (ADR-0014 D3)"))
            continue
        seen.add(vt)
        participants |= vtep_nodes.get(vt, set())     # 未定義の VTEP は _check_refs が検査する
    return participants


def _validate_vteps(topology: MLNDLTopology, vtep_nodes: dict[str, set[str]], segments, errors) -> None:
    """layer2.vteps の検証 (ADR-0014 D5)"""
    l3ifs = {i.id: i for i in topology.layer3.interfaces} if topology.layer3 else {}
    used_by: dict[str, str] = {}             # L3 IF id → それを使う VTEP の id
    by_address: dict[object, str] = {}      # VTEP のアドレス → VTEP の id
    for i, vtep in enumerate(topology.layer2.vteps):
        path = f"layer2.vteps[{i}]"
        node_of: dict[str, str] = {}
        for j, src in enumerate(vtep.sources):
            spath = f"{path}.sources[{j}]"
            iface = l3ifs.get(src)
            if iface is None:
                continue                                # 未定義は _check_refs が検査する
            if src in used_by:
                same = used_by[src] == vtep.id
                errors.append(ValidationError(
                    spath,
                    f"'{src}' はこの VTEP に 2 回書かれています (ADR-0014 D5)" if same else
                    f"'{src}' は VTEP '{used_by[src]}' でも使われています。1 つの L3 IF が終端する VTEP は"
                    f" 1 つです (ADR-0014 D5)",
                ))
                continue
            used_by[src] = vtep.id
            if iface.node in node_of:
                errors.append(ValidationError(
                    spath,
                    f"ノード '{iface.node}' の L3 IF が、この VTEP に '{node_of[iface.node]}' と '{src}' の 2 つ"
                    f"書かれています。1 ノードからは 1 つだけ書きます (ADR-0014 D5)",
                ))
            node_of.setdefault(iface.node, src)

        # アドレス: sources が 1 つなら省略でき、その L3 IF の ip / ipv6 になる (ADR-0014 D2)
        effective = []
        if len(vtep.sources) == 1 and vtep.sources[0] in l3ifs:
            src = l3ifs[vtep.sources[0]]
            for fld, given, own in (("address", vtep.address, src.ip),
                                    ("address_v6", vtep.address_v6, src.ipv6)):
                if given is not None and own is not None and given.ip != own.ip:
                    errors.append(ValidationError(
                        f"{path}.{fld}",
                        f"{fld} {given} が source '{src.id}' のアドレス {own} と異なります。"
                        f"1 ノードの VTEP は source のアドレスを使うので、{fld} は省略できます (ADR-0014 D2)",
                        "warning",
                    ))
                addr = given if given is not None else own
                if addr is not None:
                    effective.append(addr.ip)
            if not effective:
                errors.append(ValidationError(
                    f"{path}.sources[0]",
                    f"VTEP のアドレスが決まりません。source '{src.id}' に ip / ipv6 を書くか、"
                    f"address を書いてください (ADR-0014 D2)",
                ))
        else:
            effective = [a.ip for a in (vtep.address, vtep.address_v6) if a is not None]
        for addr in effective:
            if addr in by_address:
                errors.append(ValidationError(
                    path,
                    f"VTEP のアドレス {addr} が VTEP '{by_address[addr]}' と重複しています。"
                    f"複数のノードで共有するなら、1 つの VTEP の sources に並べてください (ADR-0014 D5)",
                ))
            else:
                by_address[addr] = vtep.id

    # Ethernet Segment の機器の一部だけが VTEP を終端している (書き忘れの可能性。ADR-0014 D5 / ADR-0023 D7)
    # 脚の機器がそろって VTEP を終端していないと、VTEP のない機器に着いたホストの通信が VXLAN に出られない
    terminating = set().union(*vtep_nodes.values()) if vtep_nodes else set()
    for i, es in enumerate(topology.layer1.ethernet_segments if topology.layer1 else []):
        nodes = segments.get(es.id).nodes if es.id in segments else []
        having = [n for n in nodes if n in terminating]
        missing = [n for n in nodes if n not in terminating]
        if having and missing:
            errors.append(ValidationError(
                f"layer1.ethernet_segments[{i}]",
                f"Ethernet Segment '{es.id}' の機器のうち {' / '.join(having)} は VTEP を終端していますが、"
                f"{' / '.join(missing)} はどの VTEP も終端していません。脚の機器はそろって VTEP を終端します"
                f" (ADR-0014 D5 / ADR-0023 D7)",
                "warning",
            ))


# ---------------------------------------------------------------------------
# Layer 3
# ---------------------------------------------------------------------------

def _check_vlan_endpoints(topology: MLNDLTopology, errors: list[ValidationError]) -> None:
    """VLAN の端点の IP が、その VLAN の SVI のサブネットに入っているか (info。ADR-0013 D7)

    L2 だけのセグメントや設計途中の構成があるので warning にはしない。
    """
    if not topology.layer3:
        return
    l3_index = {iface.id: i for i, iface in enumerate(topology.layer3.interfaces)}
    svi_nets = vlan_svi_networks(topology)
    seen: set[tuple[str, str]] = set()      # MLAG の両脚から同じ L3 IF に届いても 1 回だけ
    for ep in vlan_endpoints(topology):
        outside = outside_svi_subnet(ep, svi_nets)
        l3 = ep.l3_interfaces[0] if ep.l3_interfaces else None
        if not outside or l3 is None or (ep.vlan, l3.id) in seen:
            continue
        seen.add((ep.vlan, l3.id))
        nets = ", ".join(str(n) for n in svi_nets[ep.vlan])
        errors.append(ValidationError(
            f"layer3.interfaces[{l3_index[l3.id]}]",
            f"VLAN '{ep.vlan}' の端点 '{l3.id}' ({ep.node}) の {', '.join(outside)} が、この VLAN の SVI の"
            f"サブネット ({nets}) に入っていません (ADR-0013 D7)",
            "info",
        ))


def _validate_l3(l3, l2, node_ids, iface_node, lag_nodes, subif_nodes, spaces,
                 l3vni_ids, vrf_ids, l3interface_ids, l3iface_node, vlan_ids, errors):
    l3vni_vrf = {vx.id: vx.vrf for vx in (l2.vxlans if l2 else []) if isinstance(vx, L3VxLAN)}
    vxlan_index = {vx.id: k for k, vx in enumerate(l2.vxlans if l2 else [])}
    vrf_l3vni = {v.id: v.l3vni for v in l3.vrfs}

    # VRF
    for i, vrf in enumerate(l3.vrfs):
        if vrf.l3vni in l3vni_ids and l3vni_vrf.get(vrf.l3vni) != vrf.id:
            errors.append(ValidationError(
                f"layer3.vrfs[{i}].l3vni",
                f"VRF '{vrf.id}' は L3VNI '{vrf.l3vni}' を指していますが、その L3VNI は"
                f" VRF '{l3vni_vrf.get(vrf.l3vni)}' を指しています (ADR-0011 D9)",
            ))
        # Route Distinguisher / Route Target フォーマット
        if vrf.rd and not _RT_PATTERN.match(vrf.rd):
            errors.append(ValidationError(
                f"layer3.vrfs[{i}].rd",
                f"RD フォーマット不正: '{vrf.rd}'（ASN:NN または IP:NN 形式が必要）",
            ))
        if vrf.route_targets:
            for j, rt in enumerate(vrf.route_targets.import_):
                if not _RT_PATTERN.match(rt):
                    errors.append(ValidationError(
                        f"layer3.vrfs[{i}].route_targets.import[{j}]",
                        f"RT フォーマット不正: '{rt}'",
                    ))
            for j, rt in enumerate(vrf.route_targets.export):
                if not _RT_PATTERN.match(rt):
                    errors.append(ValidationError(
                        f"layer3.vrfs[{i}].route_targets.export[{j}]",
                        f"RT フォーマット不正: '{rt}'",
                    ))

    # L3VNI → VRF の逆方向。VRF 側が別の L3VNI を指していれば矛盾
    for vx_id, vrf_id in l3vni_vrf.items():
        other = vrf_l3vni.get(vrf_id)
        if other is not None and other != vx_id and other in l3vni_ids:
            errors.append(ValidationError(
                f"layer2.vxlans[{vxlan_index[vx_id]}].vrf",
                f"L3VNI '{vx_id}' は VRF '{vrf_id}' を指していますが、その VRF は"
                f" L3VNI '{other}' を指しています (ADR-0011 D9)",
            ))

    # L3 Interfaces (ADR-0011 D3・D4・D9)
    seen_if: dict[tuple[str, str], str] = {}
    for i, iface in enumerate(l3.interfaces):
        path = f"layer3.interfaces[{i}]"

        key = (iface.node, iface.name)
        if key in seen_if:
            errors.append(ValidationError(
                f"{path}.name",
                f"ノード '{iface.node}' のインターフェース '{iface.name}' が"
                f" '{seen_if[key]}' と重複して定義されています (ADR-0011 D9)",
            ))
        else:
            seen_if[key] = iface.id

        # 参照解決と、参照先の node (群) に L3 IF の node が含まれるか (ADR-0001 D8 / ADR-0011 D9)
        at = iface.attaches_to
        if at is not None:
            kind = _resolve_ref(at.kind, at.target, spaces, f"{path}.attaches_to.{at.kind}", errors,
                                accepts=L3_ATTACH_KEYS)
            if kind == "interface":
                owners = {iface_node[at.target]}
            elif kind == "lag":
                owners = lag_nodes[at.target]
            elif kind == "subinterface":
                owners = subif_nodes.get(at.target)     # 基盤が未定義なら None
            else:
                owners = None                           # VLAN は node を持たない
            if owners and iface.node in node_ids and iface.node not in owners:
                errors.append(ValidationError(
                    f"{path}.attaches_to.{at.kind}",
                    f"{_KIND_LABEL[kind]} '{at.target}' はノード {'/'.join(sorted(owners))} のものであり、"
                    f"'{iface.node}' のものではありません (ADR-0011 D9)",
                ))

        # gateway_redundancy
        seen_group: dict[tuple[str, int, int], int] = {}
        for j, gw in enumerate(iface.gateway_redundancy):
            gpath = f"{path}.gateway_redundancy[{j}]"
            if gw.mode == "anycast_gateway":
                continue
            af = gw.vip.version
            gkey = (gw.mode, af, gw.group_id)
            if gkey in seen_group:
                errors.append(ValidationError(
                    f"{gpath}.group_id",
                    f"{gw.mode} の group_id {gw.group_id} (IPv{af}) が"
                    f" gateway_redundancy[{seen_group[gkey]}] と重複しています (ADR-0011 D9)",
                ))
            else:
                seen_group[gkey] = j
            if af == 4 and iface.ip is not None and gw.vip not in iface.ip.network:
                errors.append(ValidationError(
                    f"{gpath}.vip",
                    f"VIP {gw.vip} がインターフェースのサブネット {iface.ip.network} に含まれていません"
                    f" (ADR-0011 D9)",
                ))
            elif af == 4 and iface.ip is None:
                # VIP だけがあって IF 自身の IPv4 がない。サブネットが決まらず VRRP / HSRP は組めない (round4 E9)
                errors.append(ValidationError(
                    f"{gpath}.vip",
                    f"IPv4 の VIP {gw.vip} がありますが、インターフェースに ip がありません。"
                    f"ip を書いてください (ADR-0011 D9)",
                    "warning",
                ))

    # Tunnel Interfaces (ADR-0011 D6)
    l3iface = {iface.id: iface for iface in l3.interfaces}
    for i, tun in enumerate(l3.tunnel_interfaces):
        path = f"layer3.tunnel_interfaces[{i}]"
        if tun.source in l3iface_node and tun.node in node_ids and l3iface_node[tun.source] != tun.node:
            errors.append(ValidationError(
                f"{path}.source",
                f"source '{tun.source}' はノード '{l3iface_node[tun.source]}' に属しており、"
                f"トンネルのノード '{tun.node}' のものではありません",
            ))
        if tun.destination_interface in l3iface_node and l3iface_node[tun.destination_interface] == tun.node:
            errors.append(ValidationError(
                f"{path}.destination_interface",
                f"destination_interface '{tun.destination_interface}' はトンネルと同じノード"
                f" '{tun.node}' のものです。対向ノードの L3 インターフェースを指してください (ADR-0011 D6)",
            ))

        # 外側のパケットは source と destination が同じ AF でないと組めない
        src_afs = _l3_afs(l3iface.get(tun.source))
        if tun.destination_ip is not None:
            dst_afs = {tun.destination_ip.version}
        else:
            dst_afs = _l3_afs(l3iface.get(tun.destination_interface))
        if src_afs and dst_afs and not (src_afs & dst_afs):
            errors.append(ValidationError(
                f"{path}.source",
                f"source '{tun.source}' のアドレスは {_af_names(src_afs)}、destination は"
                f" {_af_names(dst_afs)} で、外側のアドレスファミリーが一致しません (ADR-0011 D6)",
            ))

    # 対向がトポロジー内なのに、逆向きのトンネルが書かれていない (round4 E8)
    back = {(t.source, t.destination_interface) for t in l3.tunnel_interfaces}
    for i, tun in enumerate(l3.tunnel_interfaces):
        if (tun.destination_interface in l3iface_node
                and l3iface_node[tun.destination_interface] != tun.node
                and (tun.destination_interface, tun.source) not in back):
            errors.append(ValidationError(
                f"layer3.tunnel_interfaces[{i}]",
                f"対向 '{tun.destination_interface}' のノード '{l3iface_node[tun.destination_interface]}' に、"
                f"逆向きのトンネル (source: {tun.destination_interface}, destination_interface: {tun.source}) が"
                f"ありません (ADR-0011 D6)",
                "info",
            ))



# ---------------------------------------------------------------------------
# 制御プレーン (ADR-0010 D10)
# ---------------------------------------------------------------------------

# default 以外の VRF のセッションが運ぶのは珍しい AF (RFC 4364 / RFC 7432)
_DEFAULT_VRF_AFS = ("l2vpn_evpn", "vpnv4", "vpnv6")


def _validate_control_plane(topology: MLNDLTopology, errors: list[ValidationError]) -> None:
    cp = topology.control_plane
    l3ifs = l3_and_tunnels(topology)      # update_source / OSPF の interface はトンネル IF も指せる (ADR-0018 D3)
    l1if_node = {i.id: i.node for i in topology.layer1.interfaces} if topology.layer1 else {}
    instances = {"bgp": cp.bgp, "ospf": cp.ospf, "isis": cp.isis}
    members = {(t, inst.id): {n.node for n in inst.nodes} for t, lst in instances.items() for inst in lst}

    # インスタンス: 同一 VRF に BGP エントリは 1 つ、同一ノード・同一 VRF で AS は 1 つ (F4)
    by_vrf: dict[str | None, list[int]] = {}
    for i, inst in enumerate(cp.bgp):
        by_vrf.setdefault(inst.vrf, []).append(i)
        seen_as: dict[str, int] = {}
        for j, n in enumerate(inst.nodes):
            if n.node in seen_as and seen_as[n.node] != n.local_as:
                errors.append(ValidationError(
                    f"control_plane.bgp[{i}].nodes[{j}]",
                    f"ノード '{n.node}' が同じインスタンスに異なる local_as ({seen_as[n.node]} と {n.local_as}) で書かれています"
                    f"。1 台の BGP スピーカーは 1 つの VRF で 1 つの AS を持ちます (ADR-0010 D5)",
                ))
            seen_as.setdefault(n.node, n.local_as)
    for vrf, idx in by_vrf.items():
        for i in idx[1:]:
            errors.append(ValidationError(
                f"control_plane.bgp[{i}]",
                f"{vrf or 'default'} VRF の BGP インスタンスが 2 つ以上あります ('{cp.bgp[idx[0]].id}' と '{cp.bgp[i].id}')。"
                f"BGP のエントリは VRF ごとに 1 つです。underlay / overlay でエントリを分けず、セッションの address_families で書き分けます (ADR-0010 D5)",
            ))
    instance_vrfs = {inst.vrf for inst in cp.bgp if inst.vrf is not None}

    # セッション: インスタンスの省略と、端の機器がインスタンスに参加しているか
    wrong_end: set[int] = set()     # update_source / interface が別の機器のもの。通り道の食い違いは重ねて出さない
    for i, nb in enumerate(cp.routing_neighbors):
        path = f"control_plane.routing_neighbors[{i}]"
        entries = instances[nb.type]
        if nb.instance is None and len(entries) != 1:
            errors.append(ValidationError(
                f"{path}.instance",
                f"control_plane.{nb.type} のエントリが {len(entries)} つあるので、instance でどれに属するかを指定してください (ADR-0010 D3)",
            ))
            continue
        inst_id = nb.instance or entries[0].id
        for side, ep in (("from", nb.from_), ("to", nb.to)):
            node = getattr(ep, "node", None)
            if node is None:
                continue
            if (nb.type, inst_id) in members and node not in members[(nb.type, inst_id)]:
                errors.append(ValidationError(
                    f"{path}.{side}.node",
                    f"ノード '{node}' がインスタンス '{inst_id}' の nodes にありません (ADR-0010 D5)",
                ))
            # update_source / interface の機器が端の機器と一致するか
            if isinstance(nb, BgpSession):
                ref, owner = ep.update_source, getattr(l3ifs.get(ep.update_source), "node", None)
                field_name = "update_source"
            elif isinstance(nb, OspfAdjacency):
                ref, owner, field_name = ep.interface, getattr(l3ifs.get(ep.interface), "node", None), "interface"
            else:
                ref, owner, field_name = ep.interface, l1if_node.get(ep.interface), "interface"
            if owner is not None and owner != node:
                wrong_end.add(i)
                errors.append(ValidationError(
                    f"{path}.{side}.{field_name}",
                    f"'{ref}' はノード '{owner}' のインターフェースです。この端のノードは '{node}' です (ADR-0010 D3)",
                ))

    # 通り道の食い違い: BGP と同じく error (ADR-0018 D4・ADR-0025 D2)
    tunnels = {t.id for t in topology.layer3.tunnel_interfaces} if topology.layer3 else set()
    labels = end_path_labels(topology)
    for v in igp_adjacency_views(topology):
        if v.transport_mismatch and v.index not in wrong_end:
            errors.append(ValidationError(
                f"control_plane.routing_neighbors[{v.index}]",
                _mismatch_message("interface", v.session.from_.interface, v.session.to.interface, tunnels, labels,
                                  over_tunnel=v.session.type != "isis"),
            ))

    # BGP セッション: 導いた値 (derive.bgp_session_views) を検査する
    bfd_nodes = {n for b in cp.bfd for n in b.nodes}
    seen_pairs: dict[tuple, int] = {}
    for v in bgp_session_views(topology):
        path = f"control_plane.routing_neighbors[{v.index}]"
        s = v.session
        # update_source の VRF とインスタンスの VRF
        for side, end in (("from", v.from_), ("to", v.to)):
            iface = end.l3_interface
            if iface is None or v.instance is None:
                continue
            if v.vrf is not None and iface.vrf != v.vrf or v.vrf is None and iface.vrf in instance_vrfs:
                kind = "トンネル" if isinstance(iface, TunnelInterface) else "L3 インターフェース"
                errors.append(ValidationError(
                    f"{path}.{side}.update_source",
                    f"'{iface.id}' は VRF '{iface.vrf or 'default'}' の{kind}ですが、"
                    f"インスタンス '{v.instance.id}' は {v.vrf or 'default'} VRF です (ADR-0010 D10)",
                ))
        if v.transport_mismatch and v.index not in wrong_end:
            errors.append(ValidationError(
                path, _mismatch_message("update_source", v.from_.l3_interface.id, v.to.l3_interface.id, tunnels, labels),
            ))
        afs_a, afs_b = v.from_.transport_afs, v.to.transport_afs
        if afs_a and afs_b and not afs_a & afs_b:
            errors.append(ValidationError(
                path,
                f"セッションを張るアドレスのアドレスファミリーが一致しません ({_af_names(afs_a)} と {_af_names(afs_b)})"
                f"。トランスポートは同じアドレスファミリーで張ります (ADR-0010 D10)",
            ))
        key = (v.instance.id if v.instance else None,
               frozenset(str(e.l3_interface.id if e.l3_interface else e.address) for e in (v.from_, v.to)))
        if key in seen_pairs:
            errors.append(ValidationError(
                path,
                f"routing_neighbors[{seen_pairs[key]}] と同じ両端 (同じ update_source の組) のセッションです (ADR-0010 D10)",
            ))
        seen_pairs.setdefault(key, v.index)
        rr = any(isinstance(ep, BgpInsideEndpoint) and ep.route_reflector_client for ep in (s.from_, s.to))
        if rr and v.bgp_type == "ebgp":
            errors.append(ValidationError(
                path,
                f"route_reflector_client は iBGP のセッションにしか付けられません (両端の AS は {v.from_.local_as} と {v.to.local_as})。"
                f"ルートリフレクションは iBGP の仕組みです (RFC 4456。ADR-0010 D10)",
            ))
        if v.vrf is not None:
            odd = [af for af in s.address_families if af in _DEFAULT_VRF_AFS]
            if odd:
                errors.append(ValidationError(
                    f"{path}.address_families",
                    f"{v.vrf} のセッションが {', '.join(odd)} を運んでいます。これらの経路は default VRF のセッションで運ぶのが通常です (ADR-0010 D10)",
                    "warning",
                ))
        if s.bfd:
            missing = [e.node for e in (v.from_, v.to) if e.node is not None and e.node not in bfd_nodes]
            if missing:
                errors.append(ValidationError(
                    f"{path}.bfd",
                    f"bfd: true ですが、{', '.join(missing)} はどの control_plane.bfd の nodes にもありません (ADR-0010 D10)",
                ))


def _mismatch_message(field: str, a: str, b: str, tunnels: set[str], labels: dict[str, str],
                      *, over_tunnel: bool = True) -> str:
    """通り道の食い違いのメッセージ。両端の通り道を示し、書き手の意図ごとに次の手を示す (ADR-0018 D6)

    over_tunnel: トンネルの上で張る直し方 (c) を示すか。IS-IS の interface はトンネル IF を指せない (ADR-0018 D3)
    """
    message = (f"両端の {field} から導いた通り道が食い違います (from の {a} の通り道: {labels.get(a, '?')}、"
               f"to の {b} の通り道: {labels.get(b, '?')})。")
    if (a in tunnels) != (b in tunnels):
        tun, other, side = (a, b, "to") if a in tunnels else (b, a, "from")
        message += (f"{side} 側の '{other}' はトンネル IF ではありません。相手の機器のトンネル IF"
                    f" (destination_interface が '{tun}' の source を指すもの) を書いてください。")
    message += (
        "次のどれかで直してください: (a) 直結のリンクの上で張るなら、両端の L3 IF を同じ L1 リンクの両端に載せる。"
        "(b) 事業者網をはさむなら、両端のポートの対向 (箱のポート) を同じ layer2.bridges[].ports に書く。"
    )
    if over_tunnel:
        message += f"(c) トンネルの上で張るなら、両端の {field} を対になるトンネル IF にする。"
    return message.removesuffix("。") + " (ADR-0018 D6)"


# ---------------------------------------------------------------------------
# attaches_to 参照チェック（共通）
# ---------------------------------------------------------------------------

def _ja(label: str) -> str:
    """日本語の地の文に埋め込むとき、英字で始まる語の前後に空白を入れる"""
    return f" {label} " if label[:1].isascii() else label


_KIND_LABEL = {
    "node": "ノード", "interface": "L1 インターフェース", "lag": "LAG", "vlan": "VLAN",
    "subinterface": "サブインターフェース", "ethernet_segment": "Ethernet Segment",
}


def _resolve_ref(kind, target, spaces, path, errors, accepts=()) -> str | None:
    """キー kind で書かれた参照 target を、そのキーの ID 空間で解決する (ADR-0001 D8)

    解決できた種類を返す。未定義なら error を出して None を返す。
    accepts: この場所に書けるほかのキー。target がそのどれかの種類なら、正しいキーを示す
    (旧形式 {interface: <LAG / VLAN / サブ IF の id>} は読み替えない。ADR-0025 D1)
    """
    if target in spaces[kind]:
        return kind
    actual = next((k for k, ids in spaces.items() if target in ids), None)
    if actual is not None and actual in accepts:
        only = "{interface:} は L1 インターフェース専用です。" if kind == "interface" else ""
        note = "機器上の名前は name に書き、参照先の種類は attaches_to のキーで示します。" if ".attaches_to." in path else ""
        errors.append(ValidationError(
            path,
            f"{only}'{target}' は{_ja(_KIND_LABEL[actual])}なので {{{actual}: {target}}} と書いてください。{note}"
            f"(ADR-0001 D8・ADR-0025)",
        ))
        return None
    if actual is not None and accepts:
        hint = f"。'{target}' は{_ja(_KIND_LABEL[actual])}で、ここには書けません"
    elif actual is not None:
        hint = f"。'{target}' は{_ja(_KIND_LABEL[actual])}です。{{{actual}: {target}}} の誤りではありませんか"
    else:
        hint = ""
    errors.append(ValidationError(path, f"未定義の{_ja(_KIND_LABEL[kind]).rstrip()} '{target}' を参照しています{hint}"))
    return None


def _check_attaches_to(attaches_to, path, spaces, errors):
    """L1 ノード・L1 IF の attaches_to を検証する (書けるキーはスキーマで制限済み)"""
    if isinstance(attaches_to, str):
        if attaches_to not in spaces["node"]:
            errors.append(ValidationError(
                path, f"未定義のノード '{attaches_to}' を参照しています",
            ))
    elif isinstance(attaches_to, AttachesToObj):
        _resolve_ref(attaches_to.kind, attaches_to.target, spaces, f"{path}.{attaches_to.kind}", errors)


def _check_id_uniqueness(topology: MLNDLTopology, errors: list[ValidationError]) -> None:
    """すべての id がトポロジー全体で一意か (ADR-0002 D5)

    同じ一覧の中の重複も、別の一覧との重複も error にする。重複を許すと、参照がどれを指すか決まらず、
    索引 (IdIndex) は先に書いたほうだけを引くので、後に書いたほうが黙って見えなくなる。
    キーの取り違えのヒントや、L3 IF とトンネル IF のどちらも指せる update_source も、
    id から種類が一意に決まることに頼っている (ADR-0001 D8、ADR-0018 D3)
    """
    first: dict[str, tuple[str, int]] = {}   # id → 最初に書いた (一覧のパス, 位置)
    for section_name in SECTIONS:
        section = getattr(topology, section_name, None)
        if section is None:
            continue
        for list_name in type(section).model_fields:
            items = getattr(section, list_name)
            if not isinstance(items, list):
                continue
            path = f"{section_name}.{list_name}"
            for i, item in enumerate(items):
                entity_id = getattr(item, "id", None)
                if not isinstance(entity_id, str):
                    continue
                if entity_id not in first:
                    first[entity_id] = (path, i)
                    continue
                first_path, first_i = first[entity_id]
                where = (f"{_collection_label(path)} の中で 2 回使われています ({first_path}[{first_i}] と {path}[{i}])"
                         if first_path == path else
                         f"{_collection_label(first_path)} と {_collection_label(path)} の両方で使われています")
                errors.append(ValidationError(
                    f"{path}[{i}].id",
                    f"ID '{entity_id}' が {where}。ID はグローバルに一意である必要があります (ADR-0002 D5)",
                ))


def _collection_label(path: str) -> str:
    return COLLECTION_LABELS.get(path) or {"control_plane.bfd": "BFD"}.get(path, path)


def _id_grammar_problems(entity_id: str) -> list[str]:
    """ADR-0002 D1 に違反している理由を返す。違反がなければ空リスト"""
    if _ID_PATTERN.match(entity_id):
        return [] if len(entity_id) <= _ID_MAX_LEN else [
            f"{_ID_MAX_LEN} 文字を超えています ({len(entity_id)} 文字)"
        ]
    problems = []
    if not entity_id[:1].islower() or not entity_id[:1].isascii():
        problems.append("先頭は英小文字にしてください")
    if any(c.isupper() for c in entity_id):
        problems.append("大文字は使えません")
    if "_" in entity_id:
        problems.append("アンダースコアは使えません。ハイフンで区切ってください")
    if entity_id.endswith("-") or "--" in entity_id:
        problems.append("末尾のハイフンと連続したハイフンは使えません")
    others = sorted({c for c in entity_id if not (c.isascii() and (c.isalnum() or c in "-_"))})
    if others:
        problems.append("使えない文字を含みます: " + " ".join(repr(c) for c in others))
    if len(entity_id) > _ID_MAX_LEN:
        problems.append(f"{_ID_MAX_LEN} 文字を超えています ({len(entity_id)} 文字)")
    return problems


def _check_refs(topology: MLNDLTopology, index: IdIndex, errors: list[ValidationError]) -> None:
    """Ref が付いたフィールドの値が、参照先のコレクションに実在するか (ADR-0015)

    スキーマを辿って Ref を探すので、構文を足しても Ref を書けば検査が付く。
    参照先の種類をキーで選ぶ参照 (attaches_to、VLAN のポート) は _resolve_ref が検査する
    """
    for section_name in _ID_SECTIONS:
        section = getattr(topology, section_name)
        if section is not None:
            _walk_refs(section, section_name, index, errors)


def _walk_refs(model: BaseModel, path: str, index: IdIndex, errors: list[ValidationError]) -> None:
    for name, info in type(model).model_fields.items():
        value = getattr(model, name)
        if value is None:
            continue
        field_path = f"{path}.{info.alias or name}"
        ref = next((m for m in info.metadata if isinstance(m, Ref)), None)
        if ref is not None:
            valid = index.ids(ref.paths, ref.where)
            targets = value if isinstance(value, list) else [value]
            for j, target in enumerate(targets):
                if target not in valid:
                    errors.append(ValidationError(
                        f"{field_path}[{j}]" if isinstance(value, list) else field_path,
                        _undefined_ref_message(ref, target, index),
                    ))
        elif isinstance(value, BaseModel):
            _walk_refs(value, field_path, index, errors)
        elif isinstance(value, list):
            for j, item in enumerate(value):
                if isinstance(item, BaseModel):
                    _walk_refs(item, f"{field_path}[{j}]", index, errors)


def _undefined_ref_message(ref: Ref, target: str, index: IdIndex) -> str:
    message = f"未定義の{_ja(ref.label).rstrip()} '{target}' を参照しています"
    if ref.where is not None and target in index.ids(ref.paths):
        field, value = ref.where
        return f"{message}。'{target}' は {field}: {value} ではありません"
    elsewhere = index.paths_of(target)
    if elsewhere:
        kinds = " / ".join(COLLECTION_LABELS.get(p, p) for p in elsewhere)
        return f"{message}。'{target}' は{_ja(kinds)}です"
    return message


def _check_id_grammar(topology: MLNDLTopology, errors: list[ValidationError]) -> None:
    """すべてのエンティティの id が ADR-0002 D1 の文法に従っているか (error)

    ID は参照のキーであり、DNS ラベルとして下流ツールにそのまま渡りうる。
    アダプターに暗黙の正規化を許さない (ADR-0002 D6 の 5) のと対になる検査。
    """
    for section_name in _ID_SECTIONS:
        section = getattr(topology, section_name)
        if section is None:
            continue
        for list_name in type(section).model_fields:
            entities = getattr(section, list_name)
            if not isinstance(entities, list):
                continue
            for i, entity in enumerate(entities):
                entity_id = getattr(entity, "id", None)
                if not isinstance(entity_id, str):
                    continue
                problems = _id_grammar_problems(entity_id)
                if problems:
                    errors.append(ValidationError(
                        f"{section_name}.{list_name}[{i}].id",
                        f"ID '{entity_id}' は ID の文法 ^[a-z][a-z0-9]*(-[a-z0-9]+)*$ に"
                        f"従っていません: {' / '.join(problems)} (ADR-0002 D1)",
                    ))


def _l3_afs(iface) -> set[int]:
    """L3 IF が持つアドレスファミリー (4 / 6) の集合"""
    if iface is None:
        return set()
    return {af for af, addr in ((4, iface.ip), (6, iface.ipv6)) if addr is not None}


def _af_names(afs: set[int]) -> str:
    return " / ".join(f"IPv{af}" for af in sorted(afs))


def _check_anycast_consistency(l3, vlan_ids, ctx: _L2vniContext, errors: list[ValidationError]) -> None:
    """同じブロードキャストドメインの anycast gateway の SVI 群で、ip / ipv6 が揃っているか (ADR-0011 D4・ADR-0026 D6)

    SVI の VLAN が L2VNI の vlans にあれば、その L2VNI の SVI 全体で比べる。どの L2VNI にもなければ VLAN ごとに比べる。
    anycast gateway は全ノードが同じアドレスで応答する。1 台でも違えば、
    そのノードに着いたホストのゲートウェイが変わってしまう。未指定の値は比べない。
    MAC アドレスは書かないので比べない (ADR-0022 D2)。
    2 つの L2VNI に入った VLAN、1 台に同じ L2VNI の VLAN が 2 つある機器は比べない (ADR-0026 D5 の重ねない規則)
    """
    anycast: dict[tuple[str, str], list[tuple[int, object]]] = {}
    vrrp: dict[tuple[str, str], list[tuple[int, object]]] = {}
    for i, iface in enumerate(l3.interfaces):
        ref = iface.attachment_ref()
        if ref not in vlan_ids or not iface.gateway_redundancy or ref in ctx.bad_vlans:
            continue
        vnis = ctx.vlan_l2vnis.get(ref, [])
        if vnis:
            if iface.node in ctx.bad_nodes.get(vnis[0], {}):
                continue
            key = ("l2vni", vnis[0])
        else:
            key = ("vlan", ref)
        is_anycast = any(gw.mode == "anycast_gateway" for gw in iface.gateway_redundancy)
        (anycast if is_anycast else vrrp).setdefault(key, []).append((i, iface))

    def unit(key, iface) -> str:
        return f"L2VNI '{key[1]}'" if key[0] == "l2vni" else f"VLAN '{key[1]}'"

    def where(key, iface) -> str:
        return (f"'{iface.id}' (VLAN '{iface.attachment_ref()}')" if key[0] == "l2vni" else f"'{iface.id}'")

    for key, members in anycast.items():
        first_i, first = members[0]
        for i, iface in members[1:]:
            path = f"layer3.interfaces[{i}]"
            for fld in ("ip", "ipv6"):
                a, b = getattr(first, fld), getattr(iface, fld)
                if a is not None and b is not None and a != b:
                    if key[0] == "l2vni":
                        message = (f"{unit(key, iface)} の anycast gateway で {fld} が食い違っています: "
                                   f"{where(key, iface)} は {b}、{where(key, first)} は {a}。"
                                   f"anycast gateway は VNI のすべての機器で同じアドレスにします (ADR-0026 D6)")
                    else:
                        message = (f"VLAN '{key[1]}' の anycast gateway で {fld} が {b} ですが、"
                                   f"layer3.interfaces[{first_i}] ('{first.id}') は {a} です。"
                                   f"anycast gateway は全ノードで同じアドレスにします (ADR-0011 D4)")
                    errors.append(ValidationError(f"{path}.{fld}", message))
        # anycast gateway と、それ以外のゲートウェイの冗長 (vrrp) が混ざっている
        if key in vrrp:
            i, other = vrrp[key][0]
            errors.append(ValidationError(
                f"layer3.interfaces[{i}].gateway_redundancy",
                f"{unit(key, other)} のゲートウェイで、{where(key, first)} は anycast gateway、"
                f"{where(key, other)} は {other.gateway_redundancy[0].mode} です。着いた機器によってホストのゲートウェイが"
                f"変わります。方式をそろえてください (ADR-0026 D6)",
                "warning",
            ))


# ---------------------------------------------------------------------------
# 規約 (severity = warning)
# ---------------------------------------------------------------------------

def _warn_prefix(errors, path: str, entity_id: str, prefix: str, what: str) -> None:
    if not entity_id.startswith(prefix):
        errors.append(ValidationError(
            path,
            f"{what} の ID '{entity_id}' は推奨プレフィックス '{prefix}' で始まっていません (ADR-0002 D7)",
            "warning",
        ))


def _check_conventions(topology: MLNDLTopology, errors: list[ValidationError]) -> None:
    if topology.layer1:
        for i, link in enumerate(topology.layer1.links):
            _warn_prefix(errors, f"layer1.links[{i}].id", link.id, "link-", "L1 リンク")
            if link.link_speed and (canonical := canonical_link_speed(link.link_speed)) != link.link_speed:
                errors.append(ValidationError(
                    f"layer1.links[{i}].link_speed",
                    f"link_speed '{link.link_speed}' は '{canonical}' と書くとそろいます。"
                    f"数値が 1 以上 1000 未満になる単位で書きます (ADR-0021 D3)",
                    "warning",
                ))
        for i, lag in enumerate(topology.layer1.lags):
            _warn_prefix(errors, f"layer1.lags[{i}].id", lag.id, "lag-", "LAG")
        for i, es in enumerate(topology.layer1.ethernet_segments):
            _warn_prefix(errors, f"layer1.ethernet_segments[{i}].id", es.id, "es-", "Ethernet Segment")
        for i, node in enumerate(topology.layer1.nodes):
            for key in (node.labels or {}):
                if not _ID_PATTERN.match(key):
                    errors.append(ValidationError(
                        f"layer1.nodes[{i}].labels.{key}",
                        f"labels のキー '{key}' は ID 正規表現 ^[a-z][a-z0-9]*(-[a-z0-9]+)*$ に"
                        f"従っていません。表記揺れの原因になります (ADR-0009 D3)",
                        "warning",
                    ))

    if topology.layer2:
        for i, vlan in enumerate(topology.layer2.vlans):
            _warn_prefix(errors, f"layer2.vlans[{i}].id", vlan.id, "vlan-", "VLAN")
        for i, vx in enumerate(topology.layer2.vxlans):
            _warn_prefix(errors, f"layer2.vxlans[{i}].id", vx.id, "vni-", "VNI")
        for i, vtep in enumerate(topology.layer2.vteps):
            _warn_prefix(errors, f"layer2.vteps[{i}].id", vtep.id, "vtep-", "VTEP")
        for i, od in enumerate(topology.layer2.overlay_domains):
            _warn_prefix(errors, f"layer2.overlay_domains[{i}].id", od.id, "od-", "オーバーレイのドメイン")
        for i, si in enumerate(topology.layer2.subinterfaces):
            _warn_prefix(errors, f"layer2.subinterfaces[{i}].id", si.id, "subif-", "サブインターフェース")
        for i, br in enumerate(topology.layer2.bridges):
            _warn_prefix(errors, f"layer2.bridges[{i}].id", br.id, "bridge-", "bridge")

    if topology.layer3:
        for i, vrf in enumerate(topology.layer3.vrfs):
            _warn_prefix(errors, f"layer3.vrfs[{i}].id", vrf.id, "vrf-", "VRF")
        for i, tun in enumerate(topology.layer3.tunnel_interfaces):
            _warn_prefix(errors, f"layer3.tunnel_interfaces[{i}].id", tun.id, "tunnel-", "トンネル")
        for i, iface in enumerate(topology.layer3.interfaces):
            # SVI のつもりで VLAN に紐づけ忘れた書き方への合図 (ADR-0011 D3)。
            # name で分類しない (ADR-0011 D11) ので、--strict で落ちない info にとどめる (ADR-0031)
            if iface.attaches_to is None and "vlan" in iface.name.lower():
                errors.append(ValidationError(
                    f"layer3.interfaces[{i}].attaches_to",
                    f"name '{iface.name}' に vlan を含みますが attaches_to がありません。"
                    f"SVI のつもりなら attaches_to: {{vlan: <VLAN id>}} を書いてください。"
                    f"name からは SVI と判定しません (ADR-0011 D3・D11)",
                    "info",
                ))

    if topology.control_plane:
        for i, nb in enumerate(topology.control_plane.routing_neighbors):
            _warn_prefix(errors, f"control_plane.routing_neighbors[{i}].id", nb.id,
                         _ADJ_PREFIX[nb.type], "BGP セッション" if nb.type == "bgp" else f"{nb.type.upper()} 隣接")
        for i, bfd in enumerate(topology.control_plane.bfd):
            _warn_prefix(errors, f"control_plane.bfd[{i}].id", bfd.id, "bfd-", "BFD")
