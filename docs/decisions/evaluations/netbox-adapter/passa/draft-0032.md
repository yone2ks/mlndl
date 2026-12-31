# ADR-0032: NetBox → mlndl の写像 (informative)

- **Status**: Superseded (Pass A の草案。確定版は Pass C で書き直した ADR-0031・ADR-0032)
- **Date**: 2026-12-09
- **Deciders**: mlndl-spec-architect, mlndl-linguist, mlndl-dsl-designer, network-tech-reviewer, ecosystem-reviewer, mlndl-example-author (割れた D5・D6・D7・D8・D9・D11 の論点は 2026-12-09 に利用者が推奨どおりに決めた。[まとめ §3](../passa/summary.md) の S5〜S8・S10・S11)
- **Pass**: A
- **関連**: ADR-0031 (契約)、ADR-0002 (ID)、ADR-0005 D3-1 (IF 種別の表を置き換える)、ADR-0011 D11 (名前からの推定の禁止)、ADR-0012・ADR-0013・ADR-0017 D7・ADR-0023・ADR-0026 D3・ADR-0030
- **関連**: [Pass A のまとめ](../passa/summary.md)・[Pass B のまとめ](../passb/summary.md)

## Context

ADR-0031 で「mlndl は NetBox を知らない」の境界を決めた。アダプターの実装で参照するための「NetBox → mlndl の写像の表」が要る。写像は情報であって言語の規範ではないので、この ADR は informative 扱い (スキーマ・validator を変えない)。

ADR-0005 D3-1 末尾の IF 種別の表は、`layer1.port_channels`・「name が `vlan-N` なら SVI」を前提にしていて、ADR-0011 D11・ADR-0023・ADR-0026・ADR-0028・ADR-0030 の後は古い。この ADR で置き換える。

NetBox と mlndl の間には、**同じ語で別の意味を持つ 4 つの語** (`bridge` / `role` / `virtual` / `label`) と、ほか数個の弱い衝突がある。表の前に明示する。

## Decision

### D1. 用語の衝突の警告 (ADR-0032 の冒頭に置く)

| 語 | NetBox での意味 | mlndl での意味 | 扱い |
|---|---|---|---|
| **`bridge`** | Interface の type (`type: bridge`)、Interface の `bridge` フィールド | `layer2.bridges` (ADR-0018)。vSwitch は `layer1.nodes` の `role: vswitch` (ADR-0030) | NetBox の `type: bridge` を `layer2.bridges` にそのまま写すのは誤り。vSwitch か bridge かは補足で決める (ADR-0030 と ADR-0018) |
| **`role`** | DeviceRole (`spine` / `leaf` ...)、IPAddress の role (`loopback` / `anycast` / `vip` / `secondary` ...)、VLAN role (タグの用途)、CircuitTermination の role、TunnelTermination の role | `layer1.nodes[].role`、`gateway_redundancy[].mode: anycast_gateway`、`link_role`、トンネルの種別 | 3 つの違う意味を混ぜない。DeviceRole → `role`、IP role: anycast → `gateway_redundancy: [{mode: anycast_gateway}]`、VLAN role → mlndl にない (捨てて報告) |
| **`virtual`** | Interface `type: virtual` (サブ IF / SVI / ループバック)、VirtualMachine、VirtualChassis、VirtualDeviceContext | `implementation: vm`、過去の `type: virtual` (ADR-0004 で廃止) | NetBox の Interface `type: virtual` は **`implementation: vm` ではない**。IF の分類。D3 の表に従う |
| **`label`** / **`labels`** | Interface の `label` (人間向けの表示名)、CustomField の `label`、Tag の表示名 | ADR-0002 で `label` / `tag` は予約語 (フィールド名として禁止)、`labels` は多軸分類の map | NetBox の Interface の `label` は mlndl の `name` に写す。NetBox の Tag は mlndl の `labels` に写せる (キー・値ともに自由文字列、ADR-0009) |
| **`interface` / `Interface`** | 1 モデル (`type` で場合分け) | 4 種類に分かれる (L1 IF / L3 IF / サブ IF / トンネル IF) | 1 対多の写像。D3 の表 |
| `parent` | Interface の `parent` (サブ IF の基盤)、DeviceRole 4.3 の階層、Location の階層 | `parent:` (Containment、未実装) | NetBox の `parent` は mlndl の `attaches_to` に写す別の概念。DeviceRole / Location の階層は捨てる |
| `platform` | Platform (OS) | `device_type` (抽象キー) | D4 の表 |
| `identifier` | L2VPN.identifier (VNI などを入れる慣用) | mlndl にはこの語がなく `vni` を直接書く | 慣行が確立していないので補足 YAML で明示するのを推奨 |

**原則の再掲** (ADR-0011 D11): `name: "Vlan100"` などの名前から SVI と判定しない。SVI は補足 YAML か CF で明示する。アダプターにも及ぶ。

### D2. 写像の表 (NetBox 4.7 → mlndl)

network-tech §ADR-0032 の 47 行を土台に、ecosystem の確認 (1-1〜1-5)・linguist の命名・example-author の試し書きで直した。

| # | NetBox (API 名) | mlndl | 既定の動き | 注意 |
|---|---|---|---|---|
| 1 | Site | `labels.site` | 写す | 値は slug か name か (D9。slug に決めた) |
| 2 | Rack | `labels.rack` | 写す | 値は Rack の `name` |
| 3 | Tenant | `labels.tenant` | 写す | 値は slug 推奨 |
| 4 | Cluster | `labels.cluster` | 写す (ADR-0030 D10) | — |
| 5 | Device | `layer1.nodes` | 写す | id は ADR-0002 D6 の正規化。name は NetBox の `name` そのまま |
| 6 | DeviceRole (`slug`) | `role` | 写す | 推奨語彙にあれば slug、無ければ自由値。4.3 の `parent` 階層は捨てて報告。slug は `(parent, slug)` で一意なので、親の違う同名 (`core/leaf` と `edge/leaf`) に備え、設定で上書き写像を受けられるようにする (ecosystem 4 の指摘) |
| 7 | Platform / DeviceType | `device_type` | **Platform があればその slug、無ければ DeviceType の slug** | 両方無ければ省略。Platform も `(manufacturer, slug)` で一意 |
| 8 | VirtualChassis | 1 L1 ノード + 必要なら 1 LAG | **D6 の規約**で畳む | §4 の衝突処理 |
| 9 | Device の `primary_ip4`/`primary_ip6` | ループバック L3 IF (または Mgmt の L3 IF) | 写す | NetBox の `assigned_object` から IF を取る |
| 10 | Interface (物理メディア) | `layer1.interfaces` | 写す | `speed` は `link_speed` の元 (D10) |
| 11 | Cable + FrontPort / RearPort | `layer1.links` | パッチパネルを畳んで 1 本 (ADR-0005 D3-2) | 経由は `description`。分岐 (非 1:1) は止める、不完全 (`connected_endpoints` 空) と `mark_connected` は捨てて報告 |
| 12 | Interface `type: lag` + メンバーの `lag` | `layer1.lags` | 写す | LAG の入れ子は**止める**。`lacp.mode` は NetBox にないので書かない (ADR-0028 D4) |
| 13 | MLAG / vPC / ESI-LAG | `layer1.ethernet_segments` | NetBox のコアにない | 補足 YAML (ADR-0031 D8)。`pv2b/netbox-plugin-mclag` は 4.2 向け・リリースなしで標準の入力にしない |
| 14 | VLAN (`vid`, `group`, `site`) | `layer2.vlans` | id は **D5 の規約** | スコープが Location / Rack / Cluster のときも slug |
| 15 | IF `mode: access` + `untagged_vlan` | VLAN の `access_ports: [{interface:}]` | 写す | LAG メンバーに付いた VLAN は `{lag:}` で書く (ADR-0013) |
| 16 | IF `mode: tagged` + `tagged_vlans` | 各 VLAN の `trunk_ports` | 写す | `untagged_vlan` 併用なら `native: true` |
| 17 | IF `mode: tagged-all` | — | **捨てて報告** | 全 VLAN への展開は VLAN Group のスコープの推定が入る (ADR-0011 D11 と衝突)。NetBox は 4.2.5 から `tagged-all` + `tagged_vlans` 併記を拒否するので二重には書かれない |
| 18 | IF `type: virtual` + `parent` | `layer2.subinterfaces` + L3 IF (`{subinterface:}`) | **D7 の規約**でタグ番号を決める | 基盤は `parent` の種類で `{interface:}` / `{lag:}` |
| 19 | IF `type: virtual` + parent 無し + IP あり | L3 IF (`attaches_to` 無しまたは `{vlan:}`) | 既定は `attaches_to` 無し。**補足で SVI 化** | 名前や Prefix.vlan から推定しない (D1 の原則) |
| 20 | IF `type: bridge` | — | **捨てて報告** | 補足で vSwitch 化 (ADR-0030) |
| 21 | IF `type: channel` (4.7、ブレークアウト) | — | **捨てて報告** | mlndl のブレークアウトは先送り |
| 22 | IF + TunnelTermination | `layer3.tunnel_interfaces` | §8 | hub/spoke は捨てる |
| 23 | IF `mgmt_only: true` | `link_role: management` | **既定で写さない** (推定) | 補足か報告だけ |
| 24 | IF `mtu` | — | **写さない** (ADR-0020) | トンネル IF の `mtu` は写す |
| 25 | IPAddress + Interface の `vrf` | `layer3.interfaces` | 1 IPv4 + 1 IPv6 を 1 エントリに。secondary は**捨てて報告** (ADR-0031 D11-1) | **IF の `vrf` と IP の `vrf` 食い違いは止める (アダプター側の検査、mlndl の validator ではない)。mlndl のモデル内では IF の VRF は 1 つなので、mlndl 内では食い違いは起きない** |
| 26 | VRF (`rd`, RT) | `layer3.vrfs` | 写す | `rd` が空なら省略 |
| 27 | RouteTarget | `vrfs.route_targets` | 写す | `ASN:NN` / `IP:NN` を検査 |
| 28 | FHRPGroup + Assignment | `gateway_redundancy` | `vrrp2` / `vrrp3` → `vrrp`、`hsrp` → `hsrp`、`glbp` / `carp` / `clusterxl` / `other` は**捨てて報告** | anycast gateway は補足 (D8) |
| 29 | IPAddress `role: anycast` | — | **D8 の規約で扱う** | — |
| 30 | L2VPN `type: vxlan` / `vxlan-evpn` + Termination | `layer2.vxlans` (L2VNI) | `identifier` を VNI に、`vlans` は Termination の VLAN から | EVPN かは control_plane 側で (ADR-0022) |
| 31 | L2VPN その他 (`vpls` / `mpls-evpn` / `epl` / `evpl` 等) | — | **捨てて報告** | mlndl の L2VNI ではない |
| 32 | L3VNI | — | NetBox に明示が無い | 補足 YAML。VRF ↔ L3VNI バインディングも補足 |
| 33 | VTEP | `layer2.vteps` | NetBox にコアモデル無し | 補足 YAML。sources・address・overlay_domain |
| 34 | overlay_domain | `layer2.overlay_domains` | NetBox に無し | 補足 YAML (Multi-Site が無いなら任意) |
| 35 | Tunnel + TunnelTermination | `layer3.tunnel_interfaces` | `gre`・`ip-ip`→`ipip`・`wireguard` はそのまま。`ipsec-tunnel` は条件つき `ipsec_vti` (§4) | hub/spoke は捨てる。終端がトポロジー外なら `destination_ip` |
| 36 | Circuit (Device 終端) | `L1Link` | 回線 ID・事業者は `description` | ADR-0017 D7 |
| 37 | Circuit (ProviderNetwork 終端) | 箱 (`role: provider-network`) + `L1Link` | 箱の `name` は ProviderNetwork の name | ADR-0017 D7 |
| 38 | Circuit (Region / SiteGroup / Location 終端) | 箱 (`role: provider-network`) + `L1Link` | 箱の `name` はその場所の name | **ADR-0017 D7 に追加する行 (ADR-0031 D11-4)**。箱は自社内の見えない網 |
| 39 | VirtualMachine | L1 ノード (`implementation: vm`, `attaches_to: <host>`, `labels.cluster`) | **D8 の規約**で device なし VM を扱う | — |
| 40 | VMInterface | L1 IF + (IP があれば) L3 IF | 書く。vSwitch と仮想の線は補足で (ADR-0030) | VMInterface に VLAN が付くのは、vSwitch 補足を書いたときにだけ VLAN のポートに入れる (既定は書かない) |
| 41 | vSwitch | ADR-0030 の L1 ノード (`role: vswitch`) | NetBox に無し | 補足 YAML |
| 42 | BGP / OSPF / IS-IS / BFD | `control_plane` | **最初の版では出さない** | 実装 3 でプラグインから。推奨は `DanSheps/netbox-routing` (**個人のリポジトリで公式ではない**。p0 の記述を訂正) |
| 43 | ASN / Site の `asns` | `local_as` | 実装 3 | — |
| 44 | WirelessLink / MACAddress / VLAN Translation / Q-in-Q | — | **範囲外・捨てて報告** | MAC は ADR-0022、Q-in-Q は先送り |
| 45 | ConfigContext / CustomField / Tag | 補足 YAML の入れ物 (ADR-0031 D8・D9) | — | — |
| 46 | VirtualDeviceContext | — | **範囲外** (粒度とずれる) | — |
| 47 | Module / ModuleBay / DeviceBay | IF の `name` の元 | IF 名は template の結果を使う | 子機器概念は mlndl にない |
| 48 | Interface `speed` (Kbps) | `link_speed` | 両端の min、ADR-0021 の正規形 | 食い違いは報告。片側だけに `speed` があればそれを使う。どちらにも無ければ書かない |

### D3. IF 種別の振り分け (ADR-0005 D3-1 末尾の表を置き換える)

NetBox の Interface の `type` / `parent` / `lag` / `bridge` / `mode` と、IP の有無で場合分けする。名前からは推定しない (ADR-0011 D11)。

| NetBox の Interface | mlndl | 推定なしで決まらないこと |
|---|---|---|
| 物理メディア、IP なし | L1 IF | — |
| 物理メディア、IP あり | L1 IF + L3 IF (`attaches_to: {interface:}`) | IF と IP の VRF 食い違い (D2 #25、止める)、IP が複数 (secondary は捨てて報告) |
| 物理メディア、`mode: access` + `untagged_vlan` | L1 IF + VLAN の `access_ports: [{interface:}]` | — |
| 物理メディア、`mode: tagged` | L1 IF + 各 VLAN の `trunk_ports`。`untagged_vlan` は `native: true` | — |
| 物理メディア、`mode: tagged-all` | **決まらない** | VLAN Group のスコープまで展開するか (条件つき展開は Pass B で試す) |
| 物理メディア、`lag` あり | その LAG の `members` | メンバー側に付いた VLAN / IP は捨てる (ADR-0013 の重複検査) |
| `type: lag` | `layer1.lags` (+ IP があれば L3 IF `{lag:}`、VLAN があれば `{lag:}` のポート) | LAG の入れ子は止める |
| `type: virtual`、`parent` あり | `layer2.subinterfaces` + L3 IF `{subinterface:}` | **タグ番号** (`untagged_vlan` があればその `vid`、なければ捨てて報告。D7) |
| `type: virtual`、`parent` なし、IP あり | L3 IF。既定は `attaches_to` なし | **SVI かどうか** は補足で明示 (D2 #19) |
| `type: virtual`、TunnelTermination あり | `layer3.tunnel_interfaces` | §4 |
| `type: bridge` | 決まらない (`layer2.bridges` か vSwitch か) | 捨てて報告 |
| `type: channel` (4.7) | 決まらない (ブレークアウトは先送り) | 捨てて報告 |
| 無線・セルラー・スタック用の型 | — | 捨てて報告 |
| FHRPGroupAssignment あり | その L3 IF の `gateway_redundancy` | anycast gateway は D8 |
| VC のメンバーの IF | VC の L1 ノードの IF | 同じ名前の IF の重複 (D6) |

### D4. トンネルの `ipsec-tunnel` → `ipsec_vti` の条件

次のすべてを満たすとき写す。そうでなければ**捨てて報告**。

1. `TunnelTermination.termination` が Interface で `type: virtual`
2. その Interface に IP が付いている
3. `outside_ip` が別の (同じ機器の物理 / loopback の) L1 IF の IP として存在
4. 両端が条件 1〜3 を満たす (片側だけなら次)
5. 片側だけ上記を満たし反対側が `outside_ip` のみならトポロジー外として `destination_ip` で書く

hub/spoke は捨てて報告 (ADR-0011 D2 で mGRE / DMVPN は書かないと決まっている)。

### D5. VLAN ID の衝突回避の id — 規約

**割れた論点**: スコープを id のどこに入れるか。スコープがないときに `global` を付けるか。

| 案 | 立場 | 形 |
|---|---|---|
| A | mlndl-linguist・mlndl-example-author | `vlan-<vid>-<scope-slug>` (末尾にスコープ)。スコープなし = `vlan-<vid>` のまま |
| B | network-tech-reviewer | `vlan-<scope-slug>-<vid>` (スコープを先、VID を末尾)。スコープなし = `vlan-<scope-slug>-<vid>` で `global` を入れる |
| **C** (**推奨**) | 中間 | スコープなし = `vlan-<vid>` (ADR-0002 D7 の推奨形から離れない)。衝突または `(group, vid)` でスコープ指定があるとき = `vlan-<vid>-<scope-slug>` (A の形)。`global` は入れない |

**推奨は C**。理由は 2 つ。(1) ADR-0002 D7 で推奨の形は `vlan-<N>` で、スコープがないケースを特別扱いしない方が既存 ADR と整合する (`vlan-global-100` は冗長)。(2) 末尾にスコープを入れると ADR-0002 D7 の推奨形から「右側に追加のサフィックス」で読める。先頭に入れると `vlan-<N>` のパターンマッチが効かない。

**`<scope-slug>` の優先順位**:
1. VLANGroup があれば `VLANGroup.slug`
2. Group が無く Site スコープなら `Site.slug`
3. Group も Site スコープもない (同じ vid が複数) なら衝突で `-N` (ADR-0002 D6)

このルールは **アダプターの既定の規約**として ADR-0032 に書き、ADR-0026 D3 の「id の付け方はこの ADR では決めない」の空白を埋める。ADR-0026 本文は変えない。

### D6. VirtualChassis を 1 台のノードに畳む規約

**割れた論点**: ノード id の元 (master.name / VC.name / 最初のメンバー)、master 未設定で止めるか、メンバー間で同じ名前の IF をどう扱うか。

| 要素 | 規約 (**推奨**) |
|---|---|
| ノードの id | VC の `name` の slug → 無ければ master の `name` の slug → 無ければ **止める** |
| ノードの `name` | VC の `name` → 無ければ master の `name` |
| `labels.site` | master の site。メンバーが違う site なら**止める** |
| `device_type` | master の Platform から。メンバーで食い違うなら**止める** |
| IF の id | `<vc-node-id>-<normalized-if-name>` (NetBox の IF 名を ADR-0002 D6 で正規化) |
| IF の `name` | NetBox のメンバー別の IF 名のまま (`ge-0/0/1` / `ge-1/0/1` の `fpc0` / `fpc1` のような位置情報が名前に入る機器では衝突しない) |
| 衝突時の IF の `name` | **`<name>-fpc<vc_position>`** の形で書き換える (最小限の改名)。報告に「VC のため名前を変更した」と出す。device_type 別の rename 規則は補足 YAML で受けられるようにする |
| `vc_position` が未設定 | **止める** (推定で先頭を master にしない) |
| 管理 IP | master の `primary_ip` のみ。メンバーの `Mgmt0` に付く IP は捨てて報告 |
| `source_refs` | VC → Device の 1 対多を `meta.netbox.source_refs` に残す (ADR-0031 D7 B) |

**割れた点の推奨判断**:

1. **ノード id の元** (3 案): VC の `name` → master の `name` → 止める。両方なければ止める (linguist 2b の「master 未設定で止める」と network-tech §4 の「master 未設定 → 最初のメンバー」の間を取る)。VC には NetBox で `name` フィールドがあり、master より VC そのものの名前が運用で付けやすいので VC name を優先する
2. **メンバー間で同じ名前の IF**: ADR-0011 D3 (name は機器上の名前そのまま) との衝突は、報告に明示したうえで「VC で 1 台に畳んだ結果の実機の名前」とみなせる (Junos / Cisco VSS では集約後の装置から見た名前が自動で区別される)。example-author の `Mgmt0-fpc0` も、network-tech の `fpc<N>:<name>` も、同じ趣旨の書き換え。推奨は `<name>-fpc<vc_position>` (vc_position がない場合は NetBox のメンバー Device の slug を接尾辞に)
3. **master 未設定**: 止める。推定で先頭を master にしない (ADR-0002 D6.5 の「サイレント変換禁止」)

### D7. サブ IF のタグ番号を `untagged_vlan.vid` から取る

**割れた論点**: `untagged_vlan.vid` を使うのは推定か値の取り出しか。

- **network-tech**: 取ってよい (推定ではなく値の取り出し)。ADR-0012 D3 は「`subinterfaces[].vlan_id` はリンク上のタグ番号で VLAN への参照ではない」としており、`untagged_vlan` の `vid` を**値として**使うのは参照の変換ではない
- **その他**: 保留

**推奨**: **`untagged_vlan.vid` を使う**。報告に「`untagged_vlan` をサブ IF のタグ番号として解釈した」と明示し、補足で上書きできるようにする (NetBox でサブ IF の `untagged_vlan` を「タグ剥がし」の意味で書いている現場に備える)。`untagged_vlan` もない場合は捨てて報告。

理由は network-tech と同じ。ADR-0011 D11 は「L3 IF の分類」での名前推定の禁止であり、サブ IF のタグ番号を `untagged_vlan.vid` から取るのはこの範囲ではない (推定ではなく、NetBox の公式のフィールドの値を使う変換)。`ADR-0012 D3` の「`vlan_id` は参照ではない」とも矛盾しない。

### D8. anycast gateway の手がかり

**割れた論点**: NetBox の IP の `role: anycast` を入力として採るか、既定は捨てて補足だけで扱うか。

- **ecosystem-reviewer**: IP の `role: anycast` は NetBox のデータで、**入力に使ってよい** (推定ではない)。Issue #18994 で要望があり、Nautobot でも Anycast は既定の role
- **network-tech**: 既定は**捨てて報告**、anycast gateway は補足で与える

**推奨**: **IP の `role: anycast` と、同じ IP が複数の IF に付く**の 2 つがそろうときに `gateway_redundancy: [{mode: anycast_gateway}]` に写す (ecosystem の案)。片方だけなら捨てて報告、報告に「2 つそろえば anycast gateway に写せる」と出す。この判定は NetBox の公式フィールドの値の読みであって推定ではない (example-author の試し書き a2-supplement-b の `role: anycast` + CF の併用と整合的だが、CF は補助で足りる)。

理由は、`role: anycast` の semantics は NetBox 側で意味が与えられている ("Address designated for shared use by multiple hosts") で、mlndl の anycast_gateway と意味が合う。これを「推定」として退けると、NetBox の正式な表現を使っている現場でも補足 YAML の義務が発生し、D1 の「名前からの推定の禁止」の趣旨 (名前のパターン依存) とも異なる。

### D9. `labels.site` の値は slug か name か

**割れた論点**: ADR-0017 D1 は「サイトの名前そのまま」(`site: tokyo`、`site-tokyo` としない)。NetBox の Site の `name` にスペースや日本語が入ると、id 文法にも labels のキーの軸名の推奨にも合わない。

- **example-author**: slug を採った (`east-dc`)
- **linguist**: ADR-0017 D1 は `name` としている
- **network-tech**: slug ではなく name と書いたが、空白・日本語の扱いが未定

**決定** (2026-12-09、利用者が推奨どおり): **slug を採る** (example-author の判断を採用)。ADR-0017 D1 の「サイトの名前そのまま」の趣旨は、「`site-tokyo` のような冗長な接頭辞を付けない」ことにあり、Site の名前そのもの (name か slug か) は決まっていない。NetBox の文脈では slug が ASCII の制約下で付けられていて、id 文法とも整合する。ADR-0017 D1 を加筆する (CLAUDE.md の §11 と ADR-0017 D1 の文言に「アダプターからの変換では slug を使ってよい」の注記を足す)。この加筆は ADR-0032 で提案し、ADR-0017 本文は別 PR で直す (加算・緩和なので 1.x でも許される)。

### D10. ケーブルの速度と経路

`link_speed`:
- 両端同じなら ADR-0021 の書式で正規形に (例: `10000000` Kbps → `10G`)
- **食い違いは両端の最小値**を採り、報告に出す (物理的な回線速度は低い方で律速される)
- 片側だけに `speed` があればそれを使う
- どちらにも無ければ **書かない**

経路:
- パッチパネル越しは `connected_endpoints` / `trace` で畳む (ADR-0005 D3-2)
- 分岐 (非 1:1) は止める
- `connected_endpoints` が空 (不完全) は L1Link を作らず報告
- `mark_connected: true` は L1Link を作らず報告
- 経由した盤は `description` に 1 行で書く。書式は決めない (ADR-0017 D4)
- ProviderNetwork で終わる Cable の終点は IF ではなく ProviderNetwork (ecosystem 1-5)

### D11. VM の扱い

- **device があり cluster も指定された VM**: `implementation: vm`、`attaches_to: <device>`、`labels.cluster: <cluster name>`
- **device が空の VM**: cluster があれば **L1 ノードだけ作り `attaches_to` は書かず報告** (network-tech §7-1)。cluster もない VM は捨てて報告 (推奨は network-tech 案)。example-author は「捨てる」だったが、ADR-0030 D10 の「VM の配置はある時点の配置」と `attaches_to` が任意であることから、ノードだけでも valid で、情報を残す方を採る
- **VMInterface**: 書く (L1 IF + IP があれば L3 IF)。vSwitch と仮想の線は補足で (ADR-0030)

## Consequences

**良い影響:**
- ADR-0005 D3-1 末尾の表が今の構文 (ADR-0023・ADR-0026・ADR-0028・ADR-0030) に合う
- ADR-0017 D7 に Region / Location 終端の 1 行が足され、CircuitTermination の汎用化 (4.2) に対応する
- VLAN id の衝突回避の規約 (D5) が ADR-0026 D3 の未決の空白を埋める
- VC の畳み方 (D6) が決まり、NetBox の複数の Device → mlndl の 1 L1 ノードの対応が実装に落とせる

**悪い影響 / トレードオフ:**
- D5 の「衝突時だけスコープを足す」は、同じ vid の衝突の発生が NetBox 側のデータに依存するので、id の揺れを招く可能性がある (同じトポロジーでも NetBox のデータが育つと id が変わる)。報告で `source_refs` を残すことで追跡する
- D6 の `<name>-fpc<vc_position>` は ADR-0011 D3 の「name は機器上の名前そのまま」から離れる。VC に特有の例外として明示する
- D7 の `untagged_vlan.vid` を使う判断は、NetBox でサブ IF の `untagged_vlan` を「タグ剥がし」の意味で書く現場では意味が逆になる。報告に明示し補足で上書きできる形にする

**影響を受けるコンポーネント:**
- スキーマ: 変更なし
- バリデーター: 変更なし
- エクスポーター: 変更なし
- サンプル: 変更なし
- 文書: `ADR-0005 D3-1 末尾の表`を D3 に差し替え (ADR-0005 本文の直し) / `ADR-0017 D7` の表に Region / SiteGroup / Location 終端の 1 行を足す (ADR-0017 本文の直し) / `CLAUDE.md §11` の `labels.site` の注記を加筆 (slug を採ってよい) / `docs/role-vocabulary.md` に NetBox DeviceRole の 対応表を確認 / `docs/style-guide.ja.md` に VLAN id の衝突回避の規約 (D5) を informative で書き足す

## Alternatives Considered

- **D5 案 A (`vlan-<vid>-<scope>` + スコープなしは `vlan-<vid>`)**: 推奨の形と同じ
- **D5 案 B (`vlan-<scope>-<vid>` + `global`)**: 却下。ADR-0002 D7 の推奨形から離れる。`global` は冗長
- **D6 代替 (master 未設定で先頭をマスタに)**: 却下。ADR-0002 D6.5 のサイレント変換禁止
- **D6 代替 (VC のメンバー名変更をしない)**: 却下。同じ名前の IF が衝突すると mlndl の `(node, name)` の重複検査に当たる
- **D7 代替 (`untagged_vlan.vid` を使わず常に捨てる)**: 却下。NetBox の公式のフィールドの値を使う変換なので「推定」と呼ぶのは強すぎ、情報を残せる場面で捨てるのは惜しい
- **D8 代替 (IP の `role: anycast` を常に補足待ち)**: 却下。NetBox 側の公式の意味が一致している

## References

- `docs/decisions/evaluations/netbox-adapter/p0-model-map.md` (特に §3 の IF 種別の表と §4 の危険な写像)
- network-tech-reviewer の Pass A 報告 (特に ADR-0032 草案の 47 行)
- ecosystem-reviewer の Pass A 報告 (特に 1-1〜1-5 の原文確認と Nautobot の anycast)
- mlndl-linguist の Pass A 報告 (特に 7 の語彙の衝突)
- mlndl-example-author の Pass A 試し書き a1〜a3
- ADR-0002 D7・ADR-0005 D3-1・ADR-0011 D11・ADR-0012 D3・ADR-0013・ADR-0017 D1 / D4 / D7・ADR-0022・ADR-0023・ADR-0026 D3・ADR-0030 D10
