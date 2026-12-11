# ADR-0032: NetBox → mlndl の写像 (informative)

- **Status**: Accepted (informative。2026-12-09 に Pass C で決めた。NetBox のモデルの増減に合わせ、`mlndl-netbox` の実装とともに直す)
- **Date**: 2026-12-09
- **Deciders**: mlndl-spec-architect, mlndl-linguist, mlndl-dsl-designer, network-tech-reviewer, mlndl-example-author, ecosystem-reviewer、ユーザー (Pass A の S5〜S11 と Pass B の P3〜P5 を推奨どおりに決めた)
- **Pass**: C。[Pass A のまとめ](evaluations/netbox-adapter/passa/summary.md) と [Pass B のまとめ](evaluations/netbox-adapter/passb/summary.md) を入力に書き直した。[Pass C の報告と統合の記録](evaluations/netbox-adapter/passc/)
- **Supersedes**: Pass A の草案 ([evaluations/netbox-adapter/passa/draft-0032.md](evaluations/netbox-adapter/passa/draft-0032.md))
- **Amends**: [ADR-0005](0005-mlndl-expressive-scope.md) D3-1 の末尾の NetBox の IF 種別の表を、この ADR の D3 に置き換える (informative の差し替えで、言語は変えない)
- **関連**: [ADR-0031](0031-netbox-adapter-contract.md) (アダプターの契約。報告の 5 語・補足 YAML・`meta.netbox`)、ADR-0002 D6 (アダプターの id の作り方)、ADR-0005 D3-2 (パッチパネル)、ADR-0011 D3・D11 (L3 IF の名前と分類)、ADR-0012 (サブ IF)、ADR-0017 (サイト・事業者網)、ADR-0020 (L1 リンクの `mtu`)、ADR-0021 (`link_speed`)、ADR-0022 (粒度)、ADR-0023 (LAG と ES)、ADR-0026 (L2VNI と VLAN)、ADR-0030 (vSwitch)

## 位置づけ

[ADR-0031](0031-netbox-adapter-contract.md) は、アダプターが何を約束するかを決める規範の ADR。この ADR はその下で、**NetBox 4.7 のどのモデルとフィールドを mlndl の何に写すか**を並べる。言語 (スキーマ・validator) は変えない。

表の「既定の動き」には ADR-0031 D5 の報告の語を使う。

- **写す**: そのまま写す (報告しない)
- **`transformed`**: 書き換えて写す (既定で報告に出す)
- **`dropped`**: 捨てて報告する (既定で報告に出す)
- **`out_of_scope`**: 範囲外として外す (件数だけを要約に出す)
- **`fatal`**: 止める
- **補足**: NetBox のコアにない。補足 YAML (ADR-0031 D7) で書く

NetBox の事実は、Pass C で原文を確かめた ([c-ecosystem-reviewer.md](evaluations/netbox-adapter/passc/c-ecosystem-reviewer.md))。確かめられなかったものは「未確認」と書いた。

## D1. NetBox と mlndl で意味のずれる語

NetBox の語と mlndl の語を混ぜると、別の概念に取り違える。アダプターの実装でも、この ADR を読むときにも、次の表で区別する。

| 語 | NetBox での意味 | mlndl での意味 | 写し方 |
|---|---|---|---|
| `role` | DeviceRole (slug を持ち、4.3 から `parent` で階層になる)、IPAddress の `role` (`loopback` / `secondary` / `anycast` / `vip` / `vrrp` / `hsrp` / `glbp` / `carp`)、Prefix と VLAN の Role、TunnelTermination の `role` (`peer` / `hub` / `spoke`) | `layer1.nodes[].role` の自由文字列 (ADR-0003) | DeviceRole の slug だけを `role` に写す。ほかの `role` は写す条件の判定に使う (D7・D8) |
| `label` | Interface の物理のラベル (シールの表記) | なし (`name` は機器上の名前) | `name` に写さない。写さない (`out_of_scope`) |
| `bridge` | Interface の `type: bridge` と、ほかの Interface を指す `bridge` フィールド | `layer2.bridges` (事業者網の箱の中の転送) か、vSwitch (ADR-0030) | 自動では決めない。`dropped` にし、補足で bridge か vSwitch として書く |
| `virtual` | Interface の `type: virtual` (サブ IF・ループバック・SVI・トンネルの端の総称) | ADR-0004 で `type: virtual` はなくした | 1 つの語には写らない。D3 で振り分ける |
| `location` | Site の中の階層の箱 (Location) | なし | `labels.location` は作らない。VLAN の id の接尾辞 (D4) と回線の終端 (D2 #42) に使う |
| `tag` | NetBox のタグ | 802.1Q のタグは `vlan_id` (ADR-0002 で bare の `tag` は予約) | NetBox のタグは範囲の選び方 (ADR-0031 D3) と設定で指定した `labels` の軸 (D9) にだけ使う |
| `prefix` | IPAM の Prefix | なし (`ip` は IF のアドレス) | 写さない。SVI と VLAN の結び付きを Prefix の `vlan` から推し量らない (ADR-0011 D11) |
| `termination` | ケーブル・回線・L2VPN・トンネルの端の総称 (指す先の型がそれぞれ違う) | 用途ごとに別 (`endpoints`・`ports`・`vteps` など) | 指す先の型ごとに D2 の行で写す |

NetBox の `vid` と mlndl の `vlan_id` は、名前は違うが同じ「タグの番号」を指す。`tenant` / `site` / `cluster` / `circuit` は両方で同じ意味なので、表に入れていない。

## D2. 写像の表

### D2-1. Device と、その周り

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 1 | Device (`name`・`role`・`site`・`tenant`・`platform`・`device_type`) | `layer1.nodes` | 写す | id は ADR-0002 D6 の正規化と `-N`。Device の `name` がないときは `fatal` (ADR-0002 D6 の 5)。補足の `netbox.device_names` で名前を与えれば写す (ADR-0031 D7) |
| 2 | DeviceRole | `role` | 写す | slug を使う。4.3 から slug の一意は `(parent, slug)` で、親の違う同じ slug がありうる。推奨語彙 (`docs/role-vocabulary.md`) になくても自由文字列として写す (ADR-0003) |
| 3 | Platform / DeviceType | `device_type` | 写す | Platform があればその slug、なければ DeviceType の slug。設定で上書きできる (ADR-0031 D8) |
| 4 | Site・Tenant・Cluster | `labels.site`・`labels.tenant`・`labels.cluster` | 写す | D9 |
| 5 | VirtualChassis | 1 つの L1 ノード | `transformed` (改名があれば) | D5 |
| 6 | Device の `primary_ip4` / `primary_ip6` | なし | 写さない | 指す IP は、その IP が付いた Interface の L3 IF として写る。どれが代表のアドレスかは言語で決めない (ADR-0011 D11) |
| 7 | Config Context・機器ごとの下流のツールの値 | なし | `out_of_scope` | 機器の `overrides` はなくした (ADR-0024)。下流のツールが要るなら NetBox を直接読む |

### D2-2. Interface と L1 の線

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 8 | Interface (物理) | `layer1.interfaces` | 写す | `name` は機器上の名前そのまま (ADR-0011 D3)。振り分けは D3 |
| 9 | Interface `type: lag` と、メンバーの `lag` | `layer1.lags` | 写す | `lacp` と `min_links` は NetBox にないので書かない。LAG の入れ子は `fatal` (mlndl の `members` は L1 IF だけ。NetBox が入れ子を禁じるかは未確認) |
| 10 | MLAG / vPC / ESI-LAG | `layer1.ethernet_segments` | 補足 | NetBox のコアにモデルがない。MC-LAG のプラグインは読まない (ADR-0031 D10) |
| 11 | Cable と FrontPort / RearPort | `layer1.links` | 写す (経路を畳む) | D10 |
| 12 | Interface の `speed`、CircuitTermination の `port_speed` | `link_speed` | 写す | 単位はどちらも Kbps (確認済み)。D10 |
| 13 | Interface の `mtu` | なし | `out_of_scope` | L1 リンクの `mtu` はなくした (ADR-0020)。IF ごとの MTU は先送り |
| 14 | Interface の `mgmt_only` | なし | `out_of_scope` | NetBox の中の制限の印で、リンクの役割とは別。`link_role: management` は補足で書く |
| 15 | Interface の `mark_connected` (ケーブルなしで接続済み) | なし | `dropped` | 相手が分からないので L1 リンクを作らない |
| 16 | Interface の `bridge` フィールド、`type: bridge` | なし | `dropped` | D1。補足で bridge か vSwitch として書く |
| 17 | Interface `type: channel` (ブレークアウト) | なし | `dropped` | ブレークアウトは先送り (ADR-0031 の範囲外) |
| 18 | 無線・セルラー・スタックの Interface、WirelessLink、MACAddress、VLAN Translation | なし | `out_of_scope` | MAC は書かない (ADR-0022) |
| 19 | VirtualDeviceContext、Module / ModuleBay / DeviceBay | なし | `out_of_scope` | IF の `name` は NetBox がテンプレートから作った結果をそのまま使う |

### D2-3. VLAN と L2

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 20 | VLAN (`vid`・`name`・`group`・`site`) | `layer2.vlans` | 写す | id は D4。VLAN の `tenant`・`role`・`qinq_svlan` は `out_of_scope` |
| 21 | VLANGroup (`scope_type` / `scope_id`・`slug`) | なし (VLAN の id の接尾辞に使う) | 写す | slug の一意は `(scope_type, scope_id, slug)` で、slug だけでは重なりうる (D4) |
| 22 | Interface `mode: access` + `untagged_vlan` | VLAN の `access_ports: [{interface:}]` (LAG なら `{lag:}`) | 写す | |
| 23 | Interface `mode: tagged` + `tagged_vlans` | VLAN の `trunk_ports`、`untagged_vlan` は `native: true` | 写す | |
| 24 | Interface `mode: tagged-all` | なし | `dropped` | 展開する VLAN が決まらない。`tagged_vlans` との併記は REST が拒む (4.2.5 から) |
| 25 | LAG のメンバーに付いた VLAN と IP | なし | `dropped` | NetBox は書けるが、mlndl では LAG を指す (ADR-0013) |
| 26 | L2VPN `type: vxlan` / `vxlan-evpn` と L2VPNTermination | `layer2.vxlans` の L2VNI | 写す | D8 |
| 27 | VTEP・L3VNI・オーバーレイのドメイン | `layer2.vteps`・L3VNI・`overlay_domains` | 補足 | NetBox にモデルがない |

### D2-4. IP と L3

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 28 | IPAddress と Interface の `vrf` | `layer3.interfaces` | 写す | 1 つの IF の IPv4 を 1 つ・IPv6 を 1 つ、1 エントリに書く。Interface と IP の `vrf` が食い違えば `fatal` (ADR-0031 D11 L8) |
| 29 | 同じ IF の 2 つ目以降の IP (secondary) | なし | `dropped` | `ip` は単数 (ADR-0011 D5)。ADR-0033 の候補 |
| 30 | VRF (`rd`・`import_targets`・`export_targets`) | `layer3.vrfs` | 写す | `rd` が空なら書かない |
| 31 | FHRPGroup と FHRPGroupAssignment | `gateway_redundancy` | 条件つき | D7 |
| 32 | IPAddress `role: anycast` | `gateway_redundancy` の `anycast_gateway` | 条件つき | D7 |
| 33 | Tunnel と TunnelTermination | `layer3.tunnel_interfaces` | 条件つき | D8 |
| 34 | ASN、Site の `asns`、BGP などのプラグイン | なし | `out_of_scope` | 最初の版は制御プレーンを出さない (ADR-0031 D10) |

### D2-5. 回線と仮想マシン

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 35 | Circuit (両端が自社の機器) | `layer1.links` | 写す | 回線 ID (`cid`)・事業者・`commit_rate` は `description` に書く (ADR-0017 D4) |
| 36 | Circuit (Provider Network で終わる) | 箱 (`role: provider-network`、`name` は Provider Network の名前) + 拠点から箱への `L1Link` | 写す | ADR-0017 D7 |
| 37 | Circuit (Region / SiteGroup / Location で終わる) | 箱 (`role: provider-network`、`name` はその Region などの名前) + 拠点から箱への `L1Link` | `transformed` | 終端が事業者網そのものでないことを報告する。ADR-0017 D7 に行を足した |
| 38 | VirtualMachine | L1 ノード (`implementation: vm`) | 条件つき | D11 |
| 39 | VMInterface | VM の L1 IF (と、IP があれば L3 IF) | 写す | D11 |

## D3. IF の分類

ADR-0005 D3-1 の末尾の表は、この表に置き換える。古い表は `layer1.port_channels` と「`name` が `vlan-N` なら SVI」を前提にしていて、ADR-0023 と ADR-0011 D11 に合わない。

**原則**: Interface の `type` を先に見る。`parent` の有無だけでサブ IF と決めない (`type: channel` も `parent` を持つ)。`name` から推し量らない (ADR-0011 D3・D11)。

| NetBox の Interface | mlndl | 備考 |
|---|---|---|
| 物理、IP なし | L1 IF | |
| 物理、IP あり | L1 IF + L3 IF (`attaches_to: {interface:}`) | |
| 物理、`mode: access` / `tagged` | L1 IF + VLAN のポート | D2 #22・#23 |
| 物理、`mode: tagged-all` | L1 IF。VLAN のポートは `dropped` | D2 #24 |
| 物理、`lag` あり | その LAG の `members` | メンバーの VLAN と IP は `dropped` |
| `type: lag` | `layer1.lags`。IP があれば L3 IF (`{lag:}`)、VLAN のポートは `{lag:}` | |
| `type: virtual`、`parent` が物理の IF | `layer2.subinterfaces` (`attaches_to: {interface:}`) + L3 IF (`{subinterface:}`) | タグの番号は D6 |
| `type: virtual`、`parent` が LAG | `layer2.subinterfaces` (`attaches_to: {lag:}`) + L3 IF (`{subinterface:}`) | `parent` の `type` で `{interface:}` か `{lag:}` かを決める |
| `type: virtual`、`parent` なし、IP あり | L3 IF (`attaches_to` なし) | SVI にするのは補足の `svi_bindings` か、区画名で書いた L3 IF で `{vlan:}` を指したときだけ |
| `type: virtual`、トンネルの端 | `layer3.tunnel_interfaces` | D8 |
| `type: bridge`、`bridge` フィールドあり | なし (`dropped`) | D1 |
| `type: channel` | なし (`dropped`) | ブレークアウトは先送り |
| 無線・セルラー・スタック | なし (`out_of_scope`) | |
| FHRPGroupAssignment の付いた IF | その L3 IF の `gateway_redundancy` | D7 |
| VC のメンバーの IF | 畳んだ L1 ノードの IF | 同じ名前になるときだけ改名 (D5) |

## D4. VLAN の id

- **既定**: `vlan-<vid>` (ADR-0002 D7 の推奨の形)
- **同じ `vid` の VLAN が範囲の中に 2 つ以上あるとき**だけ、末尾に接尾辞を付ける
  - VLAN Group に属する VLAN: `vlan-<vid>-<scope の slug>-<Group の slug>` (例 `vlan-100-east-dc-core`)
  - Group に属さず、Site を持つ VLAN: `vlan-<vid>-<Site の slug>` (例 `vlan-700-east-dc`)
  - Group も Site もない VLAN: `vlan-<vid>` のまま
  - scope の slug: Site・SiteGroup・Region・Location は slug を使う。Rack と Cluster は slug を持たない (確認済み) ので、`name` を ADR-0002 D6 の 4 で正規化して使う
- **それでも重なれば**、NetBox の PK の昇順で 2 つ目から `-2`・`-3` … を付ける (ADR-0002 D6 の 3)
- **非対称を許す**: Group も Site もない VLAN と、接尾辞の付く VLAN が同じ `vid` を持つとき、前者は `vlan-<vid>` のまま残る (Pass B の試し書き b1-grown の `vlan-900` と `vlan-900-north-dc`)。衝突した群の見た目を揃えるより、今ある id を変えないほうを取る
- `global` のような特別な語は接尾辞に使わない (Pass A S5)
- 接尾辞を付けたら `transformed` で報告する
- **NetBox のデータが増えると id が変わる**: 別のサイトに同じ `vid` が足されると、`vlan-500` が `vlan-500-east-dc` に変わる (b1-grown)。補足が古い id を指せば `fatal` で止まる (ADR-0031 D9)。最初から VLAN Group を揃えておけば、id は揺れにくい

## D5. Virtual Chassis

### ノードの id と値の取り方

- **ノードの id**: VirtualChassis の `name` を ADR-0002 D6 の 4 で正規化する。`name` は必須だが一意ではない (確認済み)。重なれば `-N`
- master (VirtualChassis の `master`) がないときは、master から取る値 (`labels.site`・`device_type` など) を決めるところで `fatal` にする
- メンバーで Site や DeviceType が食い違えば `fatal` (NetBox のモデリングの誤りの疑い)
- 畳んだ L1 ノードの `meta.netbox.source_refs` には、メンバーの Device をすべて並べる (ADR-0031 D6)

### 同じ名前の IF の改名 (Pass B P3)

- VC を 1 台に畳むと、メンバーごとの `Mgmt0`・`Loopback0`・`Vlan100` のような IF が同じ名前になる
- **同じ名前になった IF だけ**を `<name>-member<vc_position>` に改名し、`transformed` で報告する
- 接尾辞は機種の語 (`fpc`・`vc` など) を使わず中立にした。`fpc` は Junos の語で、StackWise・VSF・Arista のスタックの機器には出てこない
- 物理の IF は、NetBox の段階で名前にメンバーの番号が入っている (`ge-0/0/0`・`GigabitEthernet1/0/1`・`1/1/1`) ので重ならない。改名はほぼ擬似の IF だけに起きる
- ADR-0011 D3 では、改名した名前は「畳んだあとの 1 台から見た名前」として読む (ADR-0011 D3 に注記を足した)。元の Device と Interface は `meta.netbox.source_refs` から追える

### スタックのケーブル

- Junos の Virtual Chassis・StackWise・VSF では、メンバーどうしをスタックのケーブルでつなぎ、NetBox にそのケーブルを書く現場がある
- メンバーどうしを結ぶケーブルは L1 リンクにしない (畳んだあとは 1 台の中の線になる)。`out_of_scope` にする
- メンバーどうしの直結を見て「MLAG のペアを VC に入れた」と判断することはしない。正しいスタックを止めてしまう (Pass B の network-tech-reviewer F3 の誤り。Pass B P4)

### MLAG のペアを VC に入れた現場 (Pass B P4)

- Nexus vPC・Arista MLAG・Aruba VSX・Cumulus の MLAG の 2 台を、NetBox の VirtualChassis に入れている現場がある。実機は 2 台で、1 台に畳むと誤る
- アダプターは自動では見分けない。補足の `netbox.vc_unfold` に書いた VC は畳まず、メンバーごとに L1 ノードを作る (ADR-0031 D7)
- 畳んだ結果が ES の検査 (ADR-0023 D7「同じ機器の脚が 2 つ」) で止まったら、アダプターの報告に「VC に MLAG のペアを入れていないか。畳まないなら `netbox.vc_unfold` に VC の名前を書く」と案内する
- HPE Comware の IRF は実機でも 1 台として動くので、畳んでよい

## D6. サブ IF のタグの番号

- NetBox のコアには、サブ IF のタグの番号のフィールドがない。NetBox の開発者は、子の IF に `mode: access` と `untagged_vlan` を付ける書き方を勧めている (NetBox の Issue #20361)
- **読む条件** (すべて): Interface の `type` が `virtual`、`parent` がある、`mode` が `access` / `tagged` / `tagged-all` のどれか、`untagged_vlan` がある
- 条件に合えば、`untagged_vlan` の `vid` を `layer2.subinterfaces[].vlan_id` に写し、`transformed` で報告する。`vlan_id` はリンクの上のタグの番号で、VLAN への参照ではない (ADR-0012)。公式のフィールドの値を読むので、推定ではない
- `mode: q-in-q` のサブ IF は `dropped` にする (Q-in-Q は先送り)
- 番号が取れないとき、または意図と違うとき (外側のタグを親に書く運用など) は、補足の `netbox.subinterface_vlan_ids` で与える。補足が `untagged_vlan` に勝ち、`transformed` で報告する
- 名前 (`eth0.100` の `100`) からは読まない (ADR-0011 D11)。番号が決まらなければ、そのサブ IF は `dropped`
- `mode: tagged` と `tagged_vlans` 1 つで書く形は、慣行として見つからなかった (Pass C)。1.0 では読まない

## D7. anycast gateway と FHRP

### `role: anycast` を anycast gateway に写す 5 つの条件

次を**すべて**満たすとき、`gateway_redundancy: [{mode: anycast_gateway}]` に写し、`transformed` で報告する。

1. 同じアドレスの IPAddress が 2 つ以上あり、**どれも `role: anycast`**。`vip`・`vrrp`・`hsrp` などが混じれば写さない
2. どの IP の IF も、SVI (補足で `{vlan:}` に結んだもの) か、`attaches_to` のある L3 IF。**`attaches_to` のない L3 IF (ループバックなど) を含まない**
3. どの IF も同じ VRF (VRF が違えば、同じ IP でも別のもの)。NetBox の `vrf` が空の IF は global の表 (mlndl の default VRF) にあるとみなし、空どうしは同じとする
4. どの IF も別の L1 ノードにある (同じ機器の 2 つの IF に同じ IP は、NetBox のモデリングの誤りの疑い)
5. プレフィックス長が揃う (揃わなければ `fatal`。anycast の一致の検査 (ADR-0026 D6) とずれる)

`anycast_mac` は書かない (ADR-0022)。

### 写さなかったとき

- 条件 2 で外れたもの (ループバックの anycast) は、**VTEP の共有アドレスの候補**として報告する (`dropped`。案内に、補足の `layer2.vteps` に書く方法を出す)。EVPN の BGW や vPC の共有の VTEP、anycast RP、anycast DNS がこれに当たる。アダプターが VTEP を作ることはしない (推定になる)
- ほかの条件で外れたものは `dropped` にし、外れた条件を報告に書く

### FHRP

- FHRPGroup の `protocol`: `vrrp2` / `vrrp3` → `vrrp`、`hsrp` → `hsrp`。VRRP の版の違いは落とし、`transformed` で報告する。`glbp`・`carp`・`clusterxl`・`other` は mlndl にないので `dropped`
- `group_id` は FHRPGroup の `group_id`、`priority` は FHRPGroupAssignment の `priority` から取る。NetBox の `priority` は 0〜255 で、mlndl の VRRP は 1〜254。範囲の外なら `priority` を書かず `dropped` で報告する
- VIP は FHRPGroup に付いた IPAddress。NetBox の IPAddress はプレフィックス長を持つ (`fe80::1/64`) が、mlndl の `vip` はアドレスだけなので、プレフィックス長を外して書く。IPv4 の VIP と IPv6 の VIP は、mlndl では別のエントリに分け、`transformed` で報告する。IPv6 の VIP は mlndl ではリンクローカルでなければならない (RFC 5798)。リンクローカルでなければそのエントリを `dropped` にする
- 認証 (`auth_type` / `auth_key`) は書かない (`out_of_scope`。ADR-0022)

## D8. トンネルと L2VPN

### トンネル

- TunnelTermination の終端は Interface か VMInterface
- `encapsulation`: `gre` → `gre`、`ip-ip` → `ipip` (`transformed`)、`wireguard` → `wireguard`
- `ipsec-tunnel` → `ipsec_vti` は、次をすべて満たすときだけ写す。満たさなければ `dropped` にし、「policy-based の IPsec の疑い」と報告する
  1. 終端が `type: virtual` の Interface で、IP が付いている
  2. `outside_ip` が、同じ機器の別の IF の IP として NetBox にある
  3. 両端が 1 と 2 を満たす。片側だけが満たし、相手側に `outside_ip` しかなければ、相手はトポロジーの外として `destination_ip` に `outside_ip` を書く
- GRE over IPsec (`encapsulation: gre` に IPsec のプロファイル) は `gre` として写す。暗号の設定は書かない (ADR-0022)
- `ipsec-transport` などの mlndl にない種類は `dropped`
- TunnelTermination の `role` が `hub` / `spoke` のトンネルは `dropped`。mlndl のトンネル IF は 1 対 1 で、hub-and-spoke を 1 対 1 に開くと設計にない本数のトンネルができる

### L2VPN

- `type` が `vxlan` / `vxlan-evpn` の L2VPN を L2VNI に写す。`identifier` を `vni` にする
- 参加する VLAN は L2VPNTermination の VLAN から取る。VTEP は NetBox にないので補足で書く (D2 #27)
- NetBox は `identifier` に一意の制約を付けない。範囲の中に同じ `identifier` の L2VPN が 2 つ以上あれば `fatal`。mlndl の VNI の重複の error より前に、NetBox の側の原因として示す
- ほかの `type` (`vpls`・`evpn` 系・`epl` など) は `dropped`

## D9. サイトとラベル

- **`labels.site`**: Site の **slug** を書く (Pass A S11)。Site の slug と name はどちらも全体で一意 (確認済み)
- slug では表示名 (`Tokyo DC`) が消える。アダプターは `meta.netbox.sites: {<slug>: <name>}` を出す (ADR-0031 D6)
- NetBox の slug は大文字や `_` を含みうる (Django の SlugField は英数字・`-`・`_` を許す)。`labels` の値は自由文字列で検査されないが、下流のツールが id の一部に使っても揃うよう、ADR-0002 D6 の 4 で正規化してから書く
- 同じトポロジーで slug と手書きの名前を混ぜると、同じサイトが別の枠に分かれる (ADR-0017 D1 に足した)

| 軸 | 値 | 備考 |
|---|---|---|
| `labels.site` | Site の slug | 事業者網の箱には付けない (ADR-0017 D1) |
| `labels.tenant` | Tenant の slug | |
| `labels.cluster` | Cluster の `name` を ADR-0002 D6 の 4 で正規化 | Cluster は slug を持たない (確認済み)。D11 |
| ほかの軸 (`az`・`env`・`rack` など) | タグかカスタムフィールドの値 | 既定では写さない。設定で「このタグを `labels.az` に」と指定したときだけ (ADR-0031 D8) |

`labels.location` は作らない。

## D10. ケーブルと速度

### ケーブルの端

- Interface の `connected_endpoints` (経路の終端) か `trace` で、両端の機器の L1 IF を求める。パッチパネルは L1 リンクの端にしない (ADR-0005 D3-2)
- 通った盤は `description` に残す (`via PP-A1/1 -> PP-B2/3` のように)。書式はアダプターが決め、下流のツールは読み取らない (ADR-0017 D4)
- 経路が分かれる、または途切れる (`connected_endpoints` が空) ときは、L1 リンクを作らず `dropped`
- `link_peers` だけがパッチパネルで止まる IF は、`connected_endpoints` を使う

### `link_speed`

- 両端の Interface の `speed` (Kbps) の小さいほうを使う。片側だけにあればそれを使う。どちらにもなければ書かない
- ADR-0021 の `<数値><単位>` の正規形 (数値が 1 以上 1000 未満になる単位) で書く。たとえば 10000000 Kbps は `10G`
- 両端の速度が食い違えば `transformed` で報告する
- 回線の L1 リンクで、IF の `speed` がなく CircuitTermination の `port_speed` (Kbps) があれば、それを使い `transformed` で報告する。契約の帯域 (`commit_rate`) は `description` に書き、`link_speed` には使わない (ADR-0017 D4)

## D11. 仮想マシン

| NetBox | mlndl | 既定の動き |
|---|---|---|
| VM に `device` がある | L1 ノード (`implementation: vm`、`attaches_to: <device の L1 ノード>`、`labels.cluster`) | 写す |
| VM に `device` がなく `cluster` がある | L1 ノード (`implementation: vm`、`attaches_to` なし、`labels.cluster`) | `transformed` (載るホストが決まっていないことを報告) |
| VM に `device` も `cluster` もない | なし | `dropped` |

- `device` がなくても情報を残す (Pass A S10)。`attaches_to` は任意で、VM の配置はある時点の配置 (ADR-0030 D10)
- VMInterface は VM の L1 IF にし、IP があれば L3 IF (`attaches_to: {interface:}`) を足す
- vSwitch と、vNIC から vSwitch のポートへの線は、補足で書いたときだけできる (ADR-0030)。VMInterface の VLAN (`untagged_vlan` / `tagged_vlans`) は、VLAN のポートにする先 (vSwitch のポート) がないので写さない (`out_of_scope`)
- vmk のようなホストの管理 IF を見分けるフィールドは NetBox にない。ホストの L1 IF として書くには補足が要る

## Consequences

- 危うい変換を条件で止める。ループバックの anycast を gateway にしない (D7)、MLAG のペアを 1 台に畳まない指定ができる (D5)、L2VPN の `identifier` の重複を NetBox の側で止める (D8)、IPv4 と IPv6 の VIP を分ける (D7)
- NetBox にない情報 (SVI の結び付き・サブ IF のタグ・VTEP・ES・vSwitch) は補足で書く。補足を書かなければ、それらは出ない。アダプターの出力は補足なしでも mlndl として valid で、`--strict` でも落ちない (SVI の紐づけ忘れは info。ADR-0031 D11 L1)
- NetBox のデータが増えると VLAN の id が変わる (D4)。下流のツールが長く追いかけるなら `meta.netbox.source_refs` を使う
- `labels.site` が slug になるので、ndl-viz のサイトの枠の見出しが読みにくくなる。`meta.netbox.sites` で補える
- 同じ名前だけを改名する (D5) ので、`mgmt0` と `Mgmt0` のような大小の違いは改名されず、別の IF として残る。NetBox の名前の揺れに気付きにくい

### 未確認のまま残るもの

実装 (`mlndl-netbox`) で、fixture と実データで確かめる。

- LAG の入れ子を NetBox が禁じるか
- CircuitTermination に `trace` があるか、`connected_endpoints` が回線を越えたときに何を返すか。**Interface の `trace` は回線を越えて相手の Interface まで届く**ことを 2026-12-12 にデモ (NetBox 4.7.7) で確かめた。応答は区間の並びで、1 つの区間は `[近い端の一覧, ケーブル, 遠い端の一覧]`。盤のポートと回線の終端は区間のあいだに出る。CircuitTermination の `trace` は使っていない
- Cable の `a_terminations` の JSON のキー
- `/api/status/` に認証が要るか、`plugins` で入れたプラグインを見分けられるか。**認証は要る** (2026-12-12 にデモで確かめた。トークンがないと 403)。プラグインの見分けは未確認
- VNI を L2VPN の `identifier` に入れる運用がふつうか
- Platform の `parent`、RackGroup の slug

## Alternatives Considered

### VLAN の id を常に `vlan-<vid>-<scope>` にする

採らない。衝突のない現場で長い id になる。衝突したときだけ接尾辞を付ける (Pass A S5)。

### 名前で決める (`label` を `name` に、名前から SVI やタグを推し量る)

採らない。ADR-0011 D3 の「`name` は機器上の名前そのまま」と D11 の「名前では分類を決めない」に反する。

### `role: anycast` だけで anycast gateway にする

採らない。ループバックの anycast (共有の VTEP・anycast RP・anycast DNS) を gateway にしてしまう。5 つの条件で絞る (D7)。

### MLAG のペアを VC に入れた現場を、メンバーどうしの直結で見分ける

採らない。スタックのケーブルを NetBox に書く正しい VC を止めてしまう。補足の `vc_unfold` で指定する (D5)。

### VC で同じ名前の IF を `-fpc<N>` にする

採らない。`fpc` は Junos の語で、ほかの機種に出てこない。中立な `-member<N>` にした (Pass B P3)。

### 全フィールドの写像を規範にする

採らない。NetBox のモデルはマイナーの版ごとに増減する。規範は ADR-0031 の契約にとどめ、写像は informative として実装とともに直す。

## References

- [ADR-0031](0031-netbox-adapter-contract.md) (契約)
- Phase 0 の棚卸し: [p0-model-map.md](evaluations/netbox-adapter/p0-model-map.md)
- Pass A のまとめ: [passa/summary.md](evaluations/netbox-adapter/passa/summary.md)、Pass B のまとめ: [passb/summary.md](evaluations/netbox-adapter/passb/summary.md)
- Pass C の報告: [passc/](evaluations/netbox-adapter/passc/) (NetBox の事実は [c-ecosystem-reviewer.md](evaluations/netbox-adapter/passc/c-ecosystem-reviewer.md))
- 試し書き: Pass B の b1 (VLAN の id)、b2 (VC)、b3 (サブ IF)、b4 (anycast・FHRP)、b7 (VM)。Pass C の p1〜p4
