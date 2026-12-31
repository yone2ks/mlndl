## 評価対象

NetBox 4.7 → mlndl の変換アダプター (ADR-0031 / ADR-0032) の Pass A 草案の、ネットワーク技術担当からの意見。
p0-model-map.md §3〜§5 と関連 ADR (0011・0012・0013・0017 D7・0018・0021・0023・0026・0030) を踏まえた、既定の動きの案と、ADR-0032 の写像の表の草案。

---

## 1. p0-model-map.md §3 の振り分け表の各行の既定の動きの案

### 1-1. `tagged-all`

- **案**: 既定は**捨てて報告**。補足 YAML で `trunk_ports` を列挙するか、NetBox 側で `mode: tagged` に書き直してもらう
- **理由**: 実機の `switchport trunk allowed vlan all` や Junos の `vlan-members all` は「その機器が知っている全 VLAN」の意味で、設定状態に依存する。VLAN Group のスコープと機器の site で絞るのは Site スコープの VLAN Group に限った特殊ケースで、そのスコープの検出自体に推定が入る。ADR-0011 D11 の「名前や設定から推定しない」と衝突する
- **条件つき展開の代替案**: 機器の `site` と一致する VLANGroup (`scope_type: dcim.site`、`scope_id` が機器の site) のうち `vid_ranges` に入る VLAN に限って展開し、**必ず報告**。Pass B で運用に耐えるか試す
- **リスク**: 既定で展開すると別サイトの VLAN が core / spine のトランクに混ざり、anycast gateway の一致検査 (ADR-0026 D6) が全く違う L2VNI でノイズのように走る

### 1-2. サブ IF のタグ番号

- **案**: `untagged_vlan` があればその `vid` を使い、無ければ**捨てて報告** (名前 `eth0.100` の `100` を推定しない)
- **理由**: Junos・IOS-XE・Linux のどれでも「サブ IF が運ぶタグは 1 つの VID」という構造で、NetBox の `virtual` IF に `untagged_vlan` を書く運用は現実の慣行。ADR-0012 D3 は `subinterfaces[].vlan_id` は「リンク上のタグ番号で VLAN への参照ではない」としているので、`untagged_vlan.vid` を値として使うのは参照の変換ではなく値の取り出しで、推定ではない。名前からは Cisco の `encapsulation dot1Q N` が名前と一致しないケースがあるので採らない
- **リスク**: NetBox でサブ IF に `untagged_vlan` を「タグ剥がし」の意味で書いている現場では意味が逆になる。報告に「`untagged_vlan` をサブ IF のタグ番号として解釈した」と明示し、補足で上書きできるようにする

### 1-3. SVI (`{vlan: ...}` の導き方)

- **案**: 既定は**捨てて報告** (`attaches_to` 無しの L3 IF として出す)。補足 YAML で SVI の対応を受ける。`untagged_vlan` や Prefix の `vlan` からの導出は既定でしない
- **理由**: Prefix の `vlan` を使うのは明確に**推定** — (1) 1 つの Prefix が複数の VLAN で使い回される構成がある (2) Prefix に `vlan` が書かれていないことが普通にある (3) secondary サブネットが別 Prefix として登録されると結果が変わる。名前 `Vlan100` → `vlan-100` は ADR-0011 D11 違反
- **代替案 (推定併用)**: `virtual` IF で `lag` も `parent` も持たず `untagged_vlan` が付いて IP がある IF のうち、`untagged_vlan.vid` に一致する `vid` の VLAN がその機器のスコープ内に**ちょうど 1 つ**ある場合は `{vlan:}` に写し報告。Pass B で有用か確かめる
- **リスク**: SVI の補足を忘れると `derive.vlan_endpoints` が VM の IP まで届かない。アダプター UI で SVI 補足を強く勧める

### 1-4. `type: bridge`、`type: channel`、LAG の入れ子

- **`type: bridge`**: 既定は**捨てて報告**。補足 YAML で vSwitch として展開 (ADR-0030)。IF の bridge 関係 1 つで `layer2.bridges` か vSwitch かを判定できない
- **`type: channel` (4.7 ブレークアウト)**: 既定は**捨てて報告**。mlndl のブレークアウトは先送りなので受け皿が無い
- **LAG の入れ子**: 既定は**止める**。実機で物理スイッチの構成ではほぼ使わない。mlndl の `lags[].members` は L1 IF の id だけで変換先が無い。捨てて警告だと NetBox 側のモデリングエラーを黙って受け入れることになる

---

## 2. §4 の危険な写像 7 つの既定の動き

| # | 写像 | 既定 | 補足 |
|---|---|---|---|
| 1 | `tagged-all` を全 VLAN に展開 | **捨てて報告** | 1-1 と同じ |
| 2 | FHRP の `protocol` | `vrrp2`/`vrrp3` → `vrrp`、`hsrp` → `hsrp`、その他 (`glbp`/`carp`/`clusterxl`/`other`) は**捨てて報告** | anycast gateway は FHRP に無く補足 YAML で |
| 3 | IF の `vrf` と IP の `vrf` の食い違い | **止める** (error) | 実機では IF の VRF が正で IP は VRF の中のアドレス。食い違いは NetBox の入力ミスの可能性が高く、どちらを採るかで L3 の意味が変わる |
| 4 | VLAN のスコープを捨てて `vlan-<vid>` にする | **スコープを id に入れる**。`vlan-<group_slug>-<vid>` または `vlan-<site_slug>-<vid>` | §3-1 と ADR-0026 D3 の未決に対する提案 |
| 5 | L2VPN `vxlan` を EVPN なしで扱う | **そのまま写す** | EVPN は control_plane の AF (`l2vpn_evpn`) で表し、L2VNI のエントリに書かない (ADR-0022)。報告に区別を出す |
| 6 | `ip-ip` / `ipsec-tunnel` | `ip-ip` → `ipip`。`ipsec-tunnel` は条件つきで `ipsec_vti`、そうでなければ**捨てて報告** | 条件は §8-1 |
| 7 | L2VPN の VLAN を L2VNI の `vlans` に | **条件つき**: `type: vxlan`/`vxlan-evpn` + `identifier` 必須。それ以外 (`vpls`・`mpls-evpn`・`epl`・`evpl`) は**捨てて報告** | `identifier` の重複は止める (VNI 一意性 error) |

---

## 3. mlndl の検査に当たる NetBox のデータ

### 3-1. VLAN のスコープの id への入れ方 (ADR-0026 D3 と合わせて)

- **アダプターの規約**:
  ```
  id = vlan-<scope_tag>-<vid>
  scope_tag (優先順位):
    1. VLANGroup があれば VLANGroup.slug
    2. Group が無く Site スコープなら site.slug
    3. どちらも無ければ "global"
  衝突は -2, -3, ... (ADR-0002 D6)
  ```
- **理由**: ADR-0026 D3 は「同じ番号を別のドメインに使うときの id の付け方はこの ADR では決めない」と残していて、NetBox の `(group, vid)` の一意性に合わせれば衝突は自然に避けられる。VLANGroup の scope が Location / Rack / Cluster のときも slug で区別できる
- **ADR 配置**: ADR-0032 (informative) に「アダプターの既定の規約」として書く。ADR-0026 本文は変えない

### 3-2. secondary IP

- **案**: 1 つの Interface に IPv4 が複数付いていたら、`role` が未設定または `primary` を示唆するものを `ip` に、ほかは**捨てて報告**。IPv4 1 + IPv6 1 は 1 エントリにまとめる。`role: anycast` / `secondary` / `vip` は専用処理 (§10-5)
- **理由**: ADR-0011 D5 は `ip` を単数と定め、`ip_secondary` は将来の加算候補。実機の `ip address 10.0.0.1 ... secondary` は普通の構成なので必ず報告する
- **リスク**: VRRP backup の anycast IP が secondary で書かれることがある。FHRPGroup との照合で VRRP の VIP に見つかれば `gateway_redundancy` に回す

### 3-3. VC のメンバーの同じ名前の IF

- **案**: 衝突したら IF の `name` を `fpc<vc_position>:<original_name>` (Junos 風) に書き換える。IF の id は NetBox の Interface の pk から機械的に作る
- **理由**: 実機の VC (Junos VC・Cisco VSS・Arista stack) は集約後の装置から見た IF 名が自動で区別される (`ge-0/0/0`・`ge-1/0/0`)。NetBox のメンバー Device に `Mgmt0`・`Loopback0` が書かれていると 1 台にまとめた瞬間に `(node, name)` が重複する
- **リスク**: `name` は実機の設定の名前そのままにしたい原則 (ADR-0011 D3) とぶつかる。報告に「VC のため名前を変更した」と出し、`device_type` 別の rename 規則を補足 YAML で受けられるようにする
- **管理 IP**: VC の管理 IP は master の `primary_ip` だけ。メンバーの `Mgmt0` は捨てて報告。残りのメンバーの管理 IP は通常 out-of-band で、トポロジーの図に出す必要が低い

---

## 4. VC を 1 台のノードにまとめる規則

| 要素 | 規則 |
|---|---|
| ノードの id | VC `name` の slug (無ければ master の `name` の slug、master 未設定なら最初のメンバーの slug)。衝突は `-N` |
| ノードの `name` | VC の `name`、無ければ master の `name` |
| `labels.site` | master の site。メンバーが違う site なら**止める** |
| `device_type` | master の Platform から作る。メンバーで食い違いがあれば**止める** |
| IF の id | `vc-<vc_position>-<member_device_slug>-<interface_slug>` の形。または NetBox Interface pk から機械的に |
| IF の `name` | 衝突時は `fpc<vc_position>:<original_name>` (§3-3) |
| IF の `node` | 集約ノードの id |
| 管理 IP | master の `primary_ip` だけ |
| `source_refs` | 1 対多: `{netbox: {device_ids: [12, 13, 14], vc_id: 4}}` のような構造 |
- **理由**: ADR-0023 で「スタック / VSS / Virtual Chassis は 1 つの L1 ノード + 1 つの LAG」と決まっている。集約装置の名前空間 (`fpc<N>:`) が実態と合う
- **リスク**: `vc_position` が未設定のケースは**止める**

---

## 5. ケーブルの経路

### 5-1. パッチパネル越しの端の求め方

- NetBox の `/api/dcim/interfaces/{id}/trace/` または `connected_endpoints` を使い、両端の Device の L1 IF を取る。パッチパネルは L1 リンクの端にしない (ADR-0005 D3-2)
- 4.5 の `PortMapping` で複雑な経路も `trace` が解決する。取り出した JSON に `trace` を畳み込んでおく (p0 §7)

### 5-2. 経由した盤を `description` に書く形

- 例: `description: via PP-A1/1 (front) -> PP-A1/1 (rear) -> PP-B2/3 (rear) -> PP-B2/3 (front)`
- 書式はアダプターが決めるが、ツールはパースしない (ADR-0017 D4)

### 5-3. `mark_connected`

- 相手の分からない L1 リンクを作ると「未知のポートに接続」になる。L1 リンクを作らず、IF だけ作って**報告**

### 5-4. 経路が不完全・分岐

- **不完全**: `connected_endpoints` が空。L1Link を作らず報告
- **分岐**: 4.5 の `PortMapping` の `position` で 1:1 対応。`trace` が解決する。1:1 でない分岐は**止める**

### 5-5. `link_speed` の規則

- **案**:
  - 両端同じなら ADR-0021 の書式で正規形に (例: `10000000` Kbps → `10G`)
  - **食い違いは両端の最小値**を採り、報告に出す
  - 片側だけに `speed` があればそれを使う
  - どちらにも無ければ **書かない**
- **理由**: 物理的な回線速度は低いほうで律速される (オートネゴ・SFP の対応速度・QSFP breakout)。両端の最大値を採ると実際に出ない速度を書くことになる
- **リスク**: 片側が 0 Kbps (default) のケースは「無し」とみなす。両端 100G の間の 10G メディアコンバータは NetBox に出て来ないので `link_speed` では表せない。これは mlndl の粒度の問題

---

## 6. 回線 — ADR-0017 D7 への追加

**案**: 現行 2 行 (Device 終端 → L1Link、ProviderNetwork 終端 → 箱) に次の行を足す:

| NetBox | mlndl |
|---|---|
| Region / SiteGroup / Location に終端する Circuit | **Region / SiteGroup / Location ごとに箱** (`role: provider-network`、`name` はその name)。拠点から箱への `L1Link` |

- **理由**: NetBox 4.2 で CircuitTermination の `termination` が汎用化。自社の Region / Location に終端していても対向機器がトポロジー外にあることが多いので、Provider Network と同じく「向こうは見えない箱」として扱うのが自然
- **リスク**: Region が自社の広い領域を指しているとき、自社内と見えない網の境界があいまいになる。報告に「Region / Location 終端なので箱にした」と明示。補足 YAML で「ProviderNetwork に読み替え」「Site に展開」の指定を受けられるように
- **ADR-0017 への追加の文案**:
  > Circuit の終端が Site 以外の Site-like な場所 (Region / SiteGroup / Location) のときは、ProviderNetwork と同じく箱 (`role: provider-network`) にする。箱の `name` はその Region / Location の name。箱は自社内の見えない網として扱う

---

## 7. VM

### 7-1. device が空の VM

- **案**: クラスタに属する VM は**クラスタの代表ホストに `attaches_to` を書かずに VM の L1 ノードだけ作り報告**。クラスタにも属さない VM は**捨てて報告**
- **理由**: ADR-0030 D10 の「VM の配置はある時点の配置」。その時点のホストが分からないなら書かないのが推定を避ける原則と整合。`attaches_to` は任意なので VM ノードだけでも valid

### 7-2. VMInterface をどこまで書くか

- **案**: VMInterface は VM の L1 IF (vNIC) として**書く**。IP があれば L3 IF も書く。vSwitch と仮想の線は書かない
- **理由**: vSwitch が NetBox に無いので線を引く先がない。書かずに捨てると VM の IP 情報がゼロになり ndl-viz に何も出ない。L1 IF + L3 IF (`attaches_to` 無し) は ADR-0011 D11 で valid
- **リスク**: VMInterface に `untagged_vlan`/`tagged_vlans` が付くと VLAN のポートに入り、derive.vlan_endpoints が届かない。既定は「VMInterface の VLAN は書かない」とし、vSwitch 補足を書いたときにだけ VLAN のポートに入れる

---

## 8. トンネル

### 8-1. `ipsec-tunnel` → `ipsec_vti` の条件

- **案**: すべて満たすとき写す (そうでなければ**捨てて報告**):
  1. `TunnelTermination.termination` が Interface で `type: virtual`
  2. その Interface に IP が付いている
  3. `outside_ip` が別の (同じ機器の物理 / loopback の) L1 IF の IP として存在
  4. 両端が条件 1-3 を満たす (片側だけなら条件 5)
  5. 片側だけ上記を満たし反対側が `outside_ip` のみならトポロジー外として `destination_ip` で書く
- **理由**: VTI (route-based IPsec) は VTI IF に IP が付きルーティングがその IF を next-hop に使う構造。NetBox にこれを明示するフィールドは無いが `virtual` IF の IP は強い指標。policy-based は tunnel IF が無く IF の IP も無い。`ipsec-transport` は mlndl に対応が無く写せない

### 8-2. hub/spoke

- **案**: TunnelTermination の `role` が `hub`/`spoke` のトンネルは**捨てて報告**
- **理由**: mlndl の tunnel_interfaces は 1 対 1。hub-spoke (mGRE/DMVPN) を spoke ごとの 1 対 1 に展開すると設計意図と違う N 本のトンネルを作ることになる。ADR-0011 D2 で mGRE/DMVPN は書かないと決まっている

### 8-3. 終端がダミー機器のとき

- **案**: 対象の範囲 (A4) に含まれる Device は L1 ノードとして作る。範囲外の Device はトポロジー外として扱い `destination_ip` に `outside_ip` を書く
- **理由**: ADR-0017 D5-1 と同じ考え。対向がトポロジー外なら `destination_ip`、内なら `destination_interface`
- **リスク**: 範囲の境界で扱いが変わる。報告に明示

---

## 9. 制御プレーン

- **案**: 最初の版 (実装 1・2) では**出さない**。実装 3 でプラグインから出す
- **理由**:
  - NetBox のコアに制御プレーンのモデルが無く、プラグイン依存
  - mlndl の control_plane は「1 エントリ = 1 セッション」で `netbox-bgp` の片側 1 エントリとは構造が違う
  - `netbox-bgp` は BFD も address_family も持たず、`[ipv4_unicast, l2vpn_evpn]` のような Multi-session AF を表せない (mlndl の表現力より狭い)
- **出すならどのプラグイン**: 推奨は `DanSheps/netbox-routing` (BGP/OSPF/IS-IS/BFD プロファイル)。NetBox Labs 公式かは Pass A で確かめる
- **片側 1 エントリを 1 セッションにまとめる規則** (`netbox-bgp` の場合):
  - `local_address`/`remote_address` のペアで対応を探し、2 つを 1 エントリに
  - `local_as`/`remote_as` の整合を確認。食い違えば**止める**
  - 片側しかなければトポロジー外として `to: {address, local_as}` で書く
  - `update_source` は `local_address` を持つ L3 IF に解決。見つからなければ**捨てて報告**
  - AF は推定できないので `[ipv4_unicast]` だけ書くが、これは**推定**なので報告に明示

---

## 10. 補足が要る 6 つの最低限の情報

形は dsl-designer が考えるので中身だけ。

### 10-1. SVI
- `interface` (L3 IF の id または NetBox の Interface pk)
- `vlan` (mlndl の VLAN の id、またはスコープ付きの `(group_slug, vid)`)

### 10-2. サブ IF のタグ番号
- `interface` (NetBox の Interface の pk)
- `vlan_id` (リンク上の 802.1Q タグの番号。VLAN への参照ではない)
- `untagged_vlan` と食い違うときは補足を優先し報告

### 10-3. VTEP
- `sources` (L3 IF の id のリスト、1 つ以上)
- `address` (sources が複数のとき必須)
- `overlay_domain` (Multi-Site のとき)

### 10-4. ES
- `id` (es-X)
- `members` (2 つ以上、`{lag:}` または `{interface:}`、機器はすべて別)
- `redundancy_mode` (任意、`all_active` / `single_active`)

### 10-5. anycast gateway
- `svi` (SVI の L3 IF の id)
- `mode: anycast_gateway`
- または NetBox のカスタムフィールド `anycast: true` を規約として読む (FHRPGroup の choices を増やせないので)

### 10-6. vSwitch
- `host` (ホストの L1 ノードの id)
- `vsw_id` (vSwitch の L1 ノードの id)
- `name` (任意)
- `uplinks` (vmnic の L1 IF id または LAG id のリスト)
- `vnic_ports` (`{vnic: <L1 IF id>, port: <vSwitch のポート id>}` のリスト)
- vmk を書くなら `vmk` のエントリも

---

## ADR-0032 の写像の表の草案

| # | NetBox (API 名) | mlndl | 既定の動き | 注意 |
|---|---|---|---|---|
| 1 | Site | `labels.site` (値は Site の `name`) | 写す | slug ではなく name。Region/SiteGroup/Location の配置は Pass A で |
| 2 | Rack | `labels.rack` | 写す | 値は Rack の `name` |
| 3 | Tenant | `labels.tenant` | 写す | 値は slug 推奨 |
| 4 | Device | `layer1.nodes` | 写す | id は ADR-0002 D6 の正規化 |
| 5 | DeviceRole (`slug`) | `role` | 写す | 推奨語彙にあれば slug、無ければ自由値。4.3 の `parent` 階層は捨てて報告 |
| 6 | Platform / DeviceType | `device_type` | Platform があれば slug、無ければ DeviceType の slug | 両方無ければ省略 |
| 7 | VirtualChassis | 1 L1 ノード + 1 LAG | master を代表に集約 (§4) | §3-3 の衝突処理 |
| 8 | Device の `primary_ip4`/`primary_ip6` | ループバック L3 IF (または Mgmt の L3 IF) | 写す | NetBox の `assigned_object` から IF を取る |
| 9 | Interface (物理メディア) | `layer1.interfaces` | 写す | `speed` は `link_speed` の元 (§5-5) |
| 10 | Cable + FrontPort / RearPort | `layer1.links` | パッチパネルを畳んで 1 本。経由は `description` | §5。分岐・不完全・`mark_connected` の処理 |
| 11 | Interface `type: lag` + メンバー `lag` | `layer1.lags` | 写す | LAG の入れ子は**止める**。`lacp.mode` は NetBox に無いので書かない |
| 12 | MLAG / vPC / ESI | `layer1.ethernet_segments` | NetBox に無し。**補足 YAML から作る (§10-4)** | タグ/カスタムフィールドの規約は Pass A で |
| 13 | VLAN (`vid`, `group`, `site`) | `layer2.vlans` | id は `vlan-<group_slug>-<vid>` または `vlan-<site_slug>-<vid>` (§3-1) | スコープが Location/Rack/Cluster のときも slug |
| 14 | IF `mode: access` + `untagged_vlan` | VLAN の `access_ports` | 写す | — |
| 15 | IF `mode: tagged` + `tagged_vlans` | VLAN の `trunk_ports` | 写す | `untagged_vlan` 併用なら `native: true` |
| 16 | IF `mode: tagged-all` | — | **捨てて報告** (§1-1) | 条件つき展開は Pass B |
| 17 | IF `type: virtual` + `parent` | `layer2.subinterfaces` + L3 IF (`{subinterface:}`) | タグ番号は `untagged_vlan.vid`、無ければ**捨てて報告** (§1-2) | 補足 YAML (§10-2) |
| 18 | IF `type: virtual` + parent 無し + IP あり | L3 IF (`attaches_to` 無しまたは `{vlan:}`) | 既定は `attaches_to` 無し。補足で SVI 化 (§1-3, §10-1) | 名前や Prefix.vlan から推定しない |
| 19 | IF `type: bridge` | — | **捨てて報告** (§1-4) | 補足で vSwitch 化 (§10-6) |
| 20 | IF `type: channel` (4.7) | — | **捨てて報告** (§1-4) | ブレークアウトは先送り |
| 21 | IF + TunnelTermination | `layer3.tunnel_interfaces` | §8 | hub/spoke は捨てる |
| 22 | IF `mgmt_only: true` | `link_role: management` | **既定で写さない** (推定) | 補足か報告だけ |
| 23 | IF `mtu` | — | **写さない** (ADR-0020) | トンネル IF の `mtu` は写す |
| 24 | IPAddress + Interface の `vrf` | `layer3.interfaces` | 1 IPv4 + 1 IPv6 を 1 エントリに。secondary は捨てて報告 (§3-2) | IF と IP の `vrf` 食い違いは**止める** |
| 25 | VRF (`rd`, RT) | `layer3.vrfs` | 写す | `rd` が空なら省略 |
| 26 | RouteTarget | `vrfs.route_targets` | 写す | `ASN:NN` / `IP:NN` を検査 |
| 27 | FHRPGroup + Assignment | `gateway_redundancy` | `vrrp2`/`vrrp3` → `vrrp`、`hsrp` → `hsrp`、他は**捨てて報告** (§2) | anycast は補足 (§10-5) |
| 28 | IPAddress `role: anycast` | — | 既定は**捨てて報告** | 補足で anycast gateway に |
| 29 | L2VPN `type: vxlan`/`vxlan-evpn` + Termination | `layer2.vxlans` (L2VNI) | `identifier` を VNI に、`vlans` は Termination の VLAN から | EVPN かは control_plane 側で |
| 30 | L2VPN その他 (`vpls`/`mpls-evpn`/`epl`/`evpl` 等) | — | **捨てて報告** | mlndl の L2VNI ではない |
| 31 | L3VNI | — | NetBox に明示が無い。**補足 YAML** | VRF ↔ L3VNI バインディングも補足 |
| 32 | VTEP | `layer2.vteps` | NetBox に無し。**補足 YAML (§10-3)** | — |
| 33 | overlay_domain | `layer2.overlay_domains` | NetBox に無し。**補足 YAML** | Multi-Site が無いなら任意 |
| 34 | Tunnel + TunnelTermination | `layer3.tunnel_interfaces` | `gre`/`ip-ip`→`ipip`/`wireguard` はそのまま。`ipsec-tunnel` は条件つき `ipsec_vti` (§8-1) | hub/spoke 捨てる (§8-2) |
| 35 | Circuit (Device 終端) | `L1Link` | 回線 ID・事業者は `description` | ADR-0017 D7 |
| 36 | Circuit (ProviderNetwork 終端) | 箱 (`role: provider-network`) + `L1Link` | 箱の `name` は ProviderNetwork の name | ADR-0017 D7 |
| 37 | Circuit (Region/SiteGroup/Location 終端) | 箱 (`role: provider-network`) + `L1Link` | 箱の `name` はその場所の name | **§6 (ADR-0017 D7 に追加する)** |
| 38 | VirtualMachine | L1 ノード (`implementation: vm`, `attaches_to: <host>`, `labels.cluster`) | `device` があればそれ、空ならクラスタ代表 (§7-1)、両方空なら捨てて報告 | — |
| 39 | VMInterface | L1 IF + (IP があれば) L3 IF | 書く。vSwitch と仮想の線は書かない (§7-2) | VLAN は補足で vSwitch 書いたとき連動 |
| 40 | vSwitch | ADR-0030 の vSwitch ノード | NetBox に無し。**補足 YAML (§10-6)** | — |
| 41 | BGP/OSPF/IS-IS/BFD | `control_plane` | **最初の版では出さない** (§9) | 推奨プラグインは `DanSheps/netbox-routing` |
| 42 | ASN / Site の `asns` | `local_as` | §9 | プラグイン依存 |
| 43 | WirelessLink / MACAddress / VLAN Translation / Q-in-Q | — | **範囲外・捨てて報告** | MAC は ADR-0022、Q-in-Q は先送り |
| 44 | ConfigContext / CustomField / Tag | 補足 YAML の入れ物 (A7) | Pass A で規約 | — |
| 45 | VirtualDeviceContext | — | 範囲外 (粒度とずれる) | Pass A で明示 |
| 46 | Module / ModuleBay / DeviceBay | IF の `name` の元 | IF 名は template の結果を使う | 子機器概念は mlndl に無い |
| 47 | Interface `speed` (Kbps) | `link_speed` | 両端の min、ADR-0021 の正規形 (§5-5) | 食い違いは報告 |

---

## spec-architect / dsl-designer / linguist への引き継ぎ

- **言語の変更が要りそうなもの**:
  - `ip_secondary` を 1.x で加算候補 (ADR-0011 D5 既知): NetBox で secondary IP は普通。捨てて報告だと情報が失われる (S3 既知)
  - `labels.site` の値が Site の `name` か `slug` か: ADR-0017 D1 は「サイトの名前そのまま」なので `name` だが、空白や日本語を含むとクエリや URL エンコードで困る可能性。評価が要る
  - Tunnel の `ipsec-transport`/`l2tp`/`openvpn`/`pptp` を mlndl に追加するか (S7 既知): 当面は捨てて報告でよい
- **ADR-0017 への改訂案**: §6 の Region/SiteGroup/Location 終端の 1 行追加 (加算で済む)
- **ADR-0026 D3 で未決の id 規約**: §3-1 のアダプターの既定規約を ADR-0032 に書く (言語側は変えない)
- **バリデータに追加したい検査 (spec-architect)**:
  - IF の `vrf` と IP の `vrf` 食い違い: NetBox 由来かは別として、現行の mlndl で検査がない。追加の価値がある
  - `Ref` の非対称: L3 IF は `vrf: default` を書かなくても valid だが、IF の `vrf` と IP の `vrf` が暗黙に食い違うパターンは言語の中でも起きうる

ADR-0032 は informative の表なので言語の変更は最小。重要な言語側の論点は `ip_secondary` の 1.x 加算と、ADR-0017 D7 への 1 行追加の 2 つに絞られる。
