# layer1

構成の箱と線: 機器・L1 IF・リンク・LAG・Ethernet Segment。箱と線が物理か仮想かは問いません。ハイパーバイザ・VM・vSwitch・コンテナの veth も同じ形で書きます ([ADR-0030](../decisions/0030-vswitch-as-node.md))。[リファレンスの目次](README.ja.md)

```yaml
layer1:
  nodes:
    - {id: spine1, role: spine, implementation: vm, device_type: cumulus_linux}
    - {id: leaf1,  role: leaf,  implementation: vm, attaches_to: esxi-01, labels: {site: tokyo}}
  interfaces:
    - {id: spine1-swp1, node: spine1, name: swp1}
    - {id: leaf1-swp51, node: leaf1,  name: swp51}
  links:
    - {id: link-spine1-leaf1, endpoints: [spine1-swp1, leaf1-swp51], link_speed: 10G}
  lags:
    - {id: lag-leaf1-bond0, node: leaf1, name: bond0, members: [leaf1-swp1, leaf1-swp2], lacp: {mode: active}}
  ethernet_segments:
    - {id: es-server1, members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]}
```

| キー | 型 | 説明 |
|---|---|---|
| `nodes` | [[機器](#nodes)] | |
| `interfaces` | [[L1 IF](#interfaces)] | |
| `links` | [[リンク](#links)] | |
| `lags` | [[LAG](#lags)] | 機器 1 台の LAG |
| `ethernet_segments` | [[Ethernet Segment](#ethernet_segments)] | 複数の機器の脚を相手から 1 本に見せる関係 (MLAG / vPC / MC-LAG / ESI-LAG) |

id を持つエントリの一覧は複数形です。以前の `lag` は `lags` に改名しました。書くと移動先を示す error です ([ADR-0028](../decisions/0028-names-and-types.md) D1)。
1 つを指す参照キーは単数のままです (`attaches_to: {lag: <id>}`、VLAN のポートの `{lag:}`)。

## nodes

機器。物理機器・VM・コンテナ・vSwitch を問わず、ネットワークの「箱」を表します。事業者網 (`role: provider-network`) もここに書きます。

| キー | 型 | 必須 | 参照先 | 説明 |
|---|---|---|---|---|
| `id` | id | ○ | | |
| `name` | 文字列 | | | 表示名 |
| `implementation` | `vm` / `physical` / `container` | | | 実装の形。Layer 1 なので `virtual` はない ([ADR-0004](../decisions/0004-implementation-role-matrix.md)) |
| `role` | 文字列 | | | 役割。自由な文字列で、推奨値は [role-vocabulary.md](../role-vocabulary.md)。`implementation: container` と `role: hypervisor` の組だけは error |
| `device_type` | 文字列 | | | 機種を表す抽象的なキー (`cumulus_linux` など)。EVE-NG のテンプレートや CPU 数は書かない。上位のツールが変換する |
| `attaches_to` | 文字列 / `{node:}` / `{interface:}` | | `layer1.nodes` / `layer1.interfaces` | この機器が動く基盤。VM ならホスト。文字列で書くと `{node:}` と同じ ([README.md](README.ja.md#attaches_to-実現)) |
| `labels` | 文字列 → 文字列 | | | 多軸の分類 ([ADR-0009](../decisions/0009-membership-orthogonality.md))。値は参照ではない。サイトは `labels: {site: tokyo}` ([ADR-0017](../decisions/0017-sites-and-wan.md)) |
| `description` | 文字列 | | | |

`overrides` はなくしました。書くと error です。EVE-NG の CPU・RAM・イメージなど、下流のツールが機器ごとに変える値は、そのツールの設定で機器の `id` を引いて書きます ([ADR-0024](../decisions/0024-remove-node-overrides.md))。

### 事業者網の箱

IP-VPN・広域イーサ・インターネットなどの事業者網は、`role: provider-network` の機器として書き、拠点からの回線を箱への `links` で書きます。
サービスの種類は `role` で分けず `name` に書きます。箱は L3 IF を持ちません (規約。検査はしない)。箱の中で L2 を転送するなら [`layer2.bridges`](layer2.ja.md#bridges) に書きます。
詳しくは [ADR-0017](../decisions/0017-sites-and-wan.md)。

## interfaces

L1 IF。物理ポート、VM の vNIC、vSwitch のポートとアップリンク、コンテナの veth など。IP は持たず、IP は [L3 IF](layer3.ja.md#interfaces) に書きます。

| キー | 型 | 必須 | 参照先 | 説明 |
|---|---|---|---|---|
| `id` | id | ○ | | `<機器の id>-<ポート>` が慣例 (`leaf1-swp51`) |
| `node` | id | ○ | `layer1.nodes` | この IF を持つ機器 |
| `name` | 文字列 | | | 機器上の名前 (`swp51`、`Ethernet1/1`) |
| `attaches_to` | `{node:}` / `{interface:}` | | `layer1.nodes` / `layer1.interfaces` | この IF を実現する基盤。vSwitch のアップリンクが載る vmnic、SR-IOV の VF や macvtap が載る PF など ([vSwitch](#仮想のスイッチ-vswitch)) |
| `description` | 文字列 | | | |

## 仮想のスイッチ (vSwitch)

vSwitch・Linux bridge・OVS の bridge・Hyper-V の Virtual Switch は、**ホストごとの L1 の機器**として書きます ([ADR-0030](../decisions/0030-vswitch-as-node.md))。

```yaml
layer1:
  nodes:
    - {id: esxi-01, role: hypervisor, implementation: physical}
    - {id: vsw-esxi01-prod, role: vswitch, attaches_to: esxi-01}        # implementation は書かない
    - {id: vfw-a1, role: firewall, implementation: vm, attaches_to: esxi-01}
  interfaces:
    - {id: esxi-01-vmnic0, node: esxi-01, name: vmnic0}                  # 物理 NIC はホストのもの
    - {id: vsw-esxi01-prod-uplink0, node: vsw-esxi01-prod, name: uplink0,
       attaches_to: {interface: esxi-01-vmnic0}}                         # アップリンクは vmnic の上に載る
    - {id: port-vfw-a1-port1, node: vsw-esxi01-prod, name: vfw-a1.port1} # vSwitch のポート
    - {id: vfw-a1-port1, node: vfw-a1, name: port1}                      # VM の vNIC
  links:
    - {id: link-tor1-esxi01, endpoints: [tor1-swp1, esxi-01-vmnic0], link_speed: 25G}   # 物理ケーブル
    - {id: link-vfw-a1-p1, endpoints: [vfw-a1-port1, port-vfw-a1-port1]}               # 仮想の線
```

- **何を機器にするか**: ホストの上に同じ種類のものを複数作れ、L1 IF がそのどれか 1 つに専属で属する転送の実体です。vSS / vDS のホストのインスタンス、Hyper-V の Virtual Switch と SET、Linux bridge (`br0` / `docker0` / `virbr0`)、OVS の bridge が当たります。アップリンクのない内部用の vSwitch も機器です。
  物理スイッチの中の VLAN-aware bridge や VLAN は機器にせず、[VLAN](layer2.ja.md#vlans) と [bridge](layer2.ja.md#bridges) で書きます
- **vSwitch**: `role: vswitch` (推奨語彙。注釈で、validator は読みません) と `attaches_to: <ホスト>` を書きます。`implementation` と `device_type` は書きません。vDS は 1 つの箱にせず、ホストごとに 1 つ書きます (転送はホストごとに閉じ、ホストどうしは ToR を通るため)
- **アップリンク**: vSwitch の L1 IF にし、`attaches_to: {interface: <vmnic>}` で vmnic の上に載せます。vmnic とは線で結びません。物理ケーブルの端は vmnic のままです。vDS の LAG は vSwitch の [LAG](#lags) で、メンバーはアップリンクです
- **VM の vNIC・ホストの vmk・コンテナの veth**: vSwitch のポートと仮想の線 (L1 リンク) で結びます。ホストの管理 IP は、ホストの L1 IF (vmk0 / mgmt0) をポートと線で結び、その L1 IF に [L3 IF](layer3.ja.md#interfaces) を載せます。Linux で `br0` 自体に IP を振る構成も、この形に展開して書きます
- **SR-IOV の VF と macvtap**: vSwitch を通りません。ホストの L1 IF にして PF / 親の NIC の上に `{interface:}` で載せ、VM の vNIC と線で結びます。1 つの PF にいくつ載せてもかまいません
- **VLAN のポート**: vSwitch のポートとアップリンク (の LAG)、VF に書きます。vNIC とホストは VLAN のポートを持ちません。タグを付ける場所は access / trunk の組み合わせで書けます (VST は vSwitch のポートが access でアップリンクが trunk、VGT はポートも trunk)
- **LAG を組まないアップリンク**: VLAN に複数並べると、両方が転送しているように読めます。どれが転送するか (active / standby) は書きません ([ADR-0022](../decisions/0022-diagram-granularity.md))
- **VM の配置**: VM の `attaches_to` と vNIC の線の相手は、ある時点の配置を書いたものです。vMotion を追いかけません。VM 向けのポートの id は、vNIC の id に `port-` を付けたものにしてホスト名を入れないと、VM を移すときに直すのは VM の `attaches_to` とポートの `node` だけになります (規約。ADR-0030 D10)。クラスタはホストに `labels: {cluster: <名前>}` で書きます

### 載る関係と線の規則

L1 IF の `attaches_to: {interface:}` と L1 リンクには、次の規則があります。どれも error です ([ADR-0030](../decisions/0030-vswitch-as-node.md) D6)。

1. 1 つの L1 IF は、L1 リンク 1 本の端にしかなれない
2. L1 IF が載る先は、自分の機器の L1 IF か、自分の機器が `attaches_to` で載るホストの L1 IF (vSwitch のアップリンクは自分のホストの vmnic に載せる)
3. 1 つの L1 IF の上に載る、別の機器の L1 IF は 1 つまで (1 つの vmnic を 2 つの vSwitch や 2 つのアップリンクで使わない)。同じ機器の L1 IF (VF など) はいくつでも載せられる
4. ホストに載る機器の線は、同じホストの中だけ (相手は同じホストに載る機器か、ホスト自身)
5. 別の機器の L1 IF の上に載る L1 IF は、L1 リンクの端にならない (載る関係と線のどちらか一方で書く)

ブレークアウトのポートは別々の L1 IF なので、1. には当たりません。光のタップは、タップの機器を間に挟んで書きます。

## links

2 つの L1 IF をつなぐリンク (ケーブル・回線)。2 点間の専用線やダークファイバもここに書きます。VM の vNIC と vSwitch のポートを結ぶ仮想の線もリンクです ([vSwitch](#仮想のスイッチ-vswitch))。

| キー | 型 | 必須 | 参照先 | 説明 |
|---|---|---|---|---|
| `id` | id | ○ | | 推奨プレフィックス `link-` |
| `endpoints` | [id] | ○ | `layer1.interfaces` | ちょうど 2 つ。順序に意味はない (リンクは無向。[ADR-0006](../decisions/0006-endpoints.md)) |
| `link_speed` | 速度 | | | ポートの速度。`10G`、`2.5G`、`1.6T` など ([速度](types.ja.md#速度))。契約帯域ではない (契約帯域は `description`) |
| `link_role` | 文字列 | | | 自由な文字列。推奨値は `underlay` / `access` / `trunk` / `peer-link` / `management` / `uplink` |
| `description` | 文字列 | | | 回線 ID・契約帯域・事業者名など ([ADR-0017](../decisions/0017-sites-and-wan.md) D4) |

MTU はリンクには書きません。MTU はインターフェースの設定で、リンク (ケーブル) の性質ではないためです ([ADR-0020](../decisions/0020-remove-l1-link-mtu.md))。

VM の vNIC と vSwitch のポートを結ぶ仮想の線には、`link_speed` を書かないでください。VMXNET3 や virtio が示す 10G などの速度は、実際の帯域とは関係ありません ([ADR-0030](../decisions/0030-vswitch-as-node.md) D7。検査はしません)。

### パッチパネルを経由するリンク

パッチパネル・中継盤 (MDF / IDF・ラックの間のクロスコネクトなど) は書きません ([ADR-0005](../decisions/0005-mlndl-expressive-scope.md) D3-2)。
パネルを何枚経由しても、リンクは端の機器の L1 IF どうしの 1 本で書き、経由する盤は `description` に書きます。

```yaml
links:
  - id: link-leaf1-server1
    endpoints: [leaf1-swp1, server1-eth0]
    description: "pp-a 12 → pp-b 12"   # 書式は決めない。ツールはパースしない
```

盤の前面と背面のポートの対応、盤の位置、配線の経路は、DCIM (NetBox のケーブルと `trace()` など) で管理します。
MLNDL には、DCIM がたどった両端を書きます。

パネルを機器 (`role: patch-panel`) として書き、リンクを分けることもできますが、勧めません。
書くなら、盤の前面と背面は別の L1 IF にします。1 つの L1 IF を 2 本のリンクの端にすると error です ([ADR-0030](../decisions/0030-vswitch-as-node.md) D6 (1))。
VLAN の端点・セッションの通り道・Ethernet Segment の脚の検査は L1 IF の対向を 1 ホップたどるので、たどった先がパネルになります。
パネルをはさんだ直結の BGP は通り道の食い違いで error になり、VLAN の端点はパネルで止まって照合されません。

## lags

LAG。機器 1 台の上の port-channel / bond / ae です ([ADR-0023](../decisions/0023-per-device-lag-and-ethernet-segments.md) D1)。
MLAG / vPC / MC-LAG / ESI-LAG でも、実機の LAG は機器ごとにあるので、機器ごとに 1 つずつ書きます。
それらを相手から 1 本に見せる関係は [`ethernet_segments`](#ethernet_segments) に書きます。
スタック / VSS / Virtual Chassis / IRF は 1 台の論理機器なので、筐体をまたぐ LAG もここに 1 つ書き、`ethernet_segments` は書きません。

| キー | 型 | 必須 | 参照先 | 説明 |
|---|---|---|---|---|
| `id` | id | ○ | | 推奨プレフィックス `lag-` |
| `node` | id | ○ | `layer1.nodes` | LAG を持つ機器 (1 台) |
| `name` | 文字列 | | | 機器上の名前 (`Port-Channel10`、`bond0`、`ae0`) |
| `members` | [id] | ○ | `layer1.interfaces` | メンバーの L1 IF。1 つ以上 (メンバー 1 つの LAG は ES の脚で使う) |
| `lacp` | [束ね方](#束ね方-lacp) | | | 書かなければ「束ね方を書いていない」 |
| `min_links` | 整数 | | | 最低何本のメンバーが上がっていれば LAG が上がるか。1 以上。LACP を使うかと関係なく効く。既定値はない |
| `description` | 文字列 | | | |

ピアリンク (MLAG / vPC で 2 台をつなぐ LAG) も、機器ごとの普通の LAG として書きます。役割は L1 リンクの `link_role: peer-link` で示せますが、注釈なので検査には使いません ([ADR-0023](../decisions/0023-per-device-lag-and-ethernet-segments.md) D6)。

以前の `type: lacp` / `type: mlag`、`nodes`、`peer_link`、`peer_link_interface`、`domain_id`、`system_mac`、`client_lag` は書けません。書くと移動先を示す error になります。
ドメインの番号や MAC は構成図の粒度ではないので書きません ([ADR-0022](../decisions/0022-diagram-granularity.md))。

### 束ね方 (lacp)

| キー | 型 | 必須 | 説明 |
|---|---|---|---|
| `mode` | `active` / `passive` / `static` | ○ | `active` / `passive` は LACP で束ねる。`static` は LACP を使わずに束ねる (Cisco / Arista の `channel-group N mode on`、Junos の LACP を書かない AE など) |

```yaml
lags:
  - {id: lag-leaf1-bond1, node: leaf1, members: [leaf1-swp1, leaf1-swp2], lacp: {mode: active}, min_links: 2}
  - {id: lag-leaf1-bond2, node: leaf1, members: [leaf1-swp3], lacp: {mode: static}}
  - {id: lag-leaf1-bond3, node: leaf1, members: [leaf1-swp4]}             # 束ね方は書いていない
```

| 書き方 | 意味 |
|---|---|
| `lacp` を書かない | 束ね方を書いていない (LACP を使うか使わないか分からない) |
| `lacp: {mode: active}` / `{mode: passive}` | LACP で束ねる |
| `lacp: {mode: static}` | LACP を使わずに束ねる |
| `lacp: {}` | error。`mode` を書く |
| `min_links: 2` (LAG の直下) | 最低 2 本のメンバーが上がっていれば LAG が上がる。`lacp` と独立 |

`lacp.mode` と `min_links` に既定値はありません。どの値になるかは機器の既定値です ([ADR-0028](../decisions/0028-names-and-types.md) D4)。
以前の `mode: on` は `static` に改名しました。引用符なしの `on` は YAML が真偽値の `true` と読むためです。`on` と真偽値、`lacp` の下の `min_links` は、書くと移動先を示す error になります。


## ethernet_segments

複数の機器の脚 (LAG か L1 IF) を、相手 (ホスト / CE) から 1 本に見せる関係です ([ADR-0023](../decisions/0023-per-device-lag-and-ethernet-segments.md))。
名前は RFC 7432 の Ethernet Segment から取りました。MLAG / vPC / MC-LAG / EVPN multihoming (ESI-LAG) をこの 1 つの形で書き、方式名は書きません。どの方式かは上位のツールが `device_type` から判断します。

| キー | 型 | 必須 | 参照先 | 説明 |
|---|---|---|---|---|
| `id` | id | ○ | | 推奨プレフィックス `es-` |
| `name` | 文字列 | | | 表示名 |
| `members` | [`{lag:}` / `{interface:}`] | ○ | `layer1.lags` / `layer1.interfaces` | 脚。2 つ以上で、機器はすべて別 |
| `redundancy_mode` | `all_active` / `single_active` | | | 脚がそろって転送するか、同時に転送するのは 1 本か。既定値はなく、書かなければ「書いていない」 |
| `description` | 文字列 | | | |

```yaml
lags:
  - {id: lag-leaf1-peer,    node: leaf1, name: peerlink, members: [leaf1-swp49, leaf1-swp50]}   # ピアリンクは普通の LAG
  - {id: lag-leaf2-peer,    node: leaf2, name: peerlink, members: [leaf2-swp49, leaf2-swp50]}
  - {id: lag-leaf1-server1, node: leaf1, name: bond1, members: [leaf1-swp1]}
  - {id: lag-leaf2-server1, node: leaf2, name: bond1, members: [leaf2-swp1]}
ethernet_segments:
  # MLAG / vPC / ESI-LAG (all-active)。clag-id・vPC 番号・ESI の値・system MAC は書かない
  - id: es-server1
    members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]
  # ESI の single-active。CE が LAG を組まず、物理 IF に直接 ESI を設定する構成は {interface:} で書く
  - id: es-fw1
    members: [{interface: leaf3-xe-0-0-4}, {interface: leaf4-xe-0-0-4}]
    redundancy_mode: single_active
```

- 脚が LAG なら `{lag:}`、LAG を作らず物理 IF に直接設定するなら `{interface:}` で指します。LAG のメンバーの IF を書くと、LAG を指すよう warning が出ます
- 同じ機器の脚を 2 つ書く、1 つの脚を 2 つの ES に入れる、LAG とそのメンバーを併記する、脚どうしが L1 リンクでつながっている (ピアリンクを脚にした疑い) は error です
- VLAN のポートと bridge のポートは `{ethernet_segment: <id>}` で ES を指せます ([layer2](layer2.ja.md#vlans))。脚の全機器に効きます
- L3 IF とサブ IF は ES を指せません。機器ごとに IP や設定が違うので、機器ごとの LAG を `{lag:}` で指します
- どの脚が転送するか (single-active の DF) は書きません。DF 選出で決まり、VLAN ごとに変わるためです

### 方式との対応

| 構成 | 書き方 |
|---|---|
| Cumulus clag / Arista MLAG / Cisco vPC / Juniper MC-LAG | 機器ごとの LAG を 2 つ、ES の `members` に `{lag:}` で並べる。ピアリンクは普通の LAG |
| Cisco vPC Fabric Peering (物理のピアリンクなし) | 同上で、ピアリンクの LAG がないだけ |
| EVPN multihoming (ESI-LAG、all-active) | 機器ごとの LAG を 2 つ以上。ES ごとに機器の組み合わせが違ってよい |
| EVPN multihoming (single-active) | `{interface:}` か `{lag:}` で脚を並べ、`redundancy_mode: single_active` |
| スタック / VSS / Virtual Chassis / IRF | 1 台の L1 ノードと 1 つの LAG。ES は書かない |
