# Phase 0 — NetBox のモデルと MLNDL の対応表

[計画](README.md) の Phase 0 (事実集め) の結果。2026-12-09。

- 調べ方: `ecosystem-reviewer` (NetBox のモデルの棚卸し) と `network-tech-reviewer` (写像の技術的な検証) を並列に動かし、
  2 つの報告を照らし合わせた。mlndl 側についての主張は `src/mlndl/schema/` で確かめた
- 対象: NetBox **4.7.6** (2026-11-24 の最新の安定版)。モデルのコードは GitHub の `main` を読んだ。リリースノートで確かめたものだけ「入った版」を書いた
- NetBox のコードの一部は要約を通して読んだ。設計の根拠にする断定 (制約・`clean` の規則) は、Pass A で原文を確かめる
- **ここに結論はない**。「写せる / 条件つき / 写せない」はデータ面の見込みで、どう扱うかは Pass A で決める

## 1. 要点

1. **L1 の骨格は写せる見込みが高い**。Device・Site・Cable (パッチパネル越しの経路を含む)・LAG・Circuit・Provider Network・VM とホスト。
   パッチパネルは Interface の `connected_endpoints` / `trace` で端の機器どうしの 1 本にたどれる (ADR-0005 D3-2 と合う)
2. **推定なしでは決まらないもの**が 6 つある。NetBox のコアに置き場所がない:
   SVI と VLAN の結び付き、サブ IF のタグ番号、VTEP、Ethernet Segment (MLAG / vPC)、anycast gateway、vSwitch と仮想の線。
   名前から推定すると ADR-0011 D11 と衝突する。計画の論点 A7 (NetBox にない情報の与え方) が中心の論点になる
3. **NetBox では普通のデータが mlndl の検査に当たる**。同じ機器に別のスコープの同じ VID、secondary IP、VC を 1 台にまとめたときの同じ名前の IF
4. **API は NetBox のマイナーごとに破壊的に変わる** (4.5 の Front / Rear Port、4.0 と 4.5 の GraphQL のフィルター)。対象の版を決めないと取り出しの層は書けない
5. **CablePath (経路) は NetBox の中で計算されている**。オフラインの JSON を入力にするなら、取り出すときに経路を畳み込んでおく必要がある
6. **demo data には FHRP・L2VPN・Tunnel・tagged VLAN が 0 件**。Pass B の試し書きでは合成のデータを足す
7. 制御プレーンはコアにない。プラグインは `netbox-bgp` (BGP のセッションだけ、BFD も AF もない) と `DanSheps/netbox-routing` (BGP / OSPF / IS-IS / BFD プロファイル。個人のリポジトリで公式ではない。Pass A で確認)。
   VXLAN / EVPN / vSwitch のプラグインは見つからなかった。MLAG は `pv2b/netbox-plugin-mclag` がある (4.2 向け、リリースなし。Pass A で訂正)

## 2. 対応表 (計画 §3 の B・C)

| # | NetBox (API 名) | mlndl | 見込み | 決まらないこと・注意 |
|---|---|---|---|---|
| B1 | Device (`name` は任意、`role`・`site` 必須・`location`・`rack`・`tenant`・`virtual_chassis`)、Site / Region / SiteGroup / Location / Rack / Tenant | `layer1.nodes`、`labels` | 写せる | 機器名は**任意**で、一意性は「name + site + tenant」。id にするには site を混ぜた正規化と `-N` が要る (ADR-0002 D6)。`labels.site` に Site の name と slug のどちらを使うか |
| B2 | DeviceRole (`slug`、4.3 から `parent` で階層)、Platform (任意)、DeviceType (必須) | `role`、`device_type` | 条件つき | `device_type` の抽象キーに近いのは Platform だが、未設定の機器が多い (demo data で 3 件)。DeviceRole の slug の一意性は文書とコードで食い違う (要原文) |
| B3 | VirtualChassis (`master`・`members`)、Device の `vc_position` / `vc_priority` | 1 つの L1 ノード (ADR-0023) | 条件つき | IF は各メンバーの Device のもの。`master` が未設定の VC のノード id、メンバーごとの管理 IP、メンバーどうしで同じ名前の IF (`Mgmt0` など) |
| B4 | Cable (`a_terminations` / `b_terminations`)、FrontPort / RearPort (4.5 から PortMapping)、Interface の `link_peers` / `connected_endpoints` / `trace` | `layer1.links` | 条件つき (見込みは高い) | 経路が分岐・不完全なら `connected_endpoints` は空。経由した盤を `description` にどう書くか。ケーブルには速度がなく、`link_speed` は両端の IF の `speed` (Kbps) から取る (食い違いの扱い) |
| B5 | Interface `type: lag`、メンバー側の `lag` | `layer1.lags` | 写せる | LACP の mode・`min_links` は NetBox にない (書かない = 「書いていない」で足りる。ADR-0028)。**LAG の入れ子**は NetBox で許されるが mlndl に書けない |
| B6 | なし | `layer1.ethernet_segments` | 写せない | MLAG / vPC / ESI のモデルもプラグインもない |
| B7 | VLAN (`vid`・`group`・`site`・`tenant`・`qinq_role`)、VLANGroup (`scope_type` / `scope_id`、`vid_ranges`)、Interface の `mode` (`access` / `tagged` / `tagged-all` / `q-in-q`)・`untagged_vlan`・`tagged_vlans` | `layer2.vlans` の `access_ports` / `trunk_ports` | 条件つき | 一意なのは `(group, vid)` だけ。**group のない VLAN は同じ vid がいくつあってもよい**。`tagged-all` は VLAN を列挙しない。`tagged` の `untagged_vlan` は `native: true` に写せる |
| B8 | Interface `type: virtual` + `parent` | `layer2.subinterfaces` + L3 IF | 条件つき | **タグ番号のフィールドがない**。`untagged_vlan` (Junos 風の入れ方) か名前 (`eth0.100`) しかない。4.7 の `type: channel` はブレークアウトで、802.1Q のサブ IF ではない |
| B9 | なし。手がかりは `virtual` IF の `untagged_vlan`、名前 (`Vlan100`)、IP が属する Prefix の `vlan` | L3 IF の `attaches_to: {vlan:}` | 条件つき (推定が避けにくい) | IF と VLAN を結ぶ公式の関係はない。Prefix の `vlan` が唯一の公式の関係だが、IF ではなくサブネットに付く |
| B10 | IPAddress (`vrf`・`role`・`assigned_object`)、Interface の `vrf`、VRF (`rd` は任意で一意、`import_targets` / `export_targets`)、RouteTarget | `layer3.interfaces`、`vrfs` | 写せる (IP が複数なら条件つき) | 1 つの IF に IP が複数付く。IPv4 1 つ + IPv6 1 つは 1 エントリに入る。**secondary を別の L3 IF のエントリにすると同じ `(node, name)` で error** (§5)。IF の `vrf` と IP の `vrf` の食い違い |
| B11 | FHRPGroup (`protocol`・`group_id`・`auth_*`・VIP)、FHRPGroupAssignment (`priority`) | `gateway_redundancy` | 条件つき | `protocol` は `vrrp2` / `vrrp3` / `hsrp` / `glbp` / `carp` / `clusterxl` / `other`。**anycast がない** (手がかりは IP の `role: anycast` だけ)。`preempt` は NetBox にない |
| B12 | L2VPN (`type`・`identifier`・RT)、L2VPNTermination (VLAN / Interface / VMInterface) | `layer2.vxlans` | 条件つき | VNI を `identifier` に入れる運用が一般的かは未確認。L2 用と L3 用 (L3VNI) を区別するフィールドがない。VRF と L3VNI の結び付きもない。`vxlan` と `vxlan-evpn` の区別は mlndl に書く所がない |
| B13 | Tunnel (`encapsulation`・`ipsec_profile`)、TunnelTermination (`role`: peer / hub / spoke、`termination`、`outside_ip`) | `layer3.tunnel_interfaces` | 条件つき | トンネルの IP は終端の Interface (`virtual`) に付く。`outside_ip` は IPAddress で、mlndl の `source` (L3 IF の id) にはその IP を持つ IF を引く。`ip-ip` → `ipip`、`ipsec-tunnel` → `ipsec_vti` は条件つき (VTI かどうかは NetBox で区別できない)。`ipsec-transport` / `l2tp` / `openvpn` / `pptp` は mlndl にない。hub / spoke は 1 対 1 でないので書けない (ADR-0018)。終端は Device か VM だけで、トポロジー外の相手 (`destination_ip`) の写し方 |
| B14 | Circuit (`cid`・`commit_rate`)、CircuitTermination (4.2 から `termination` が汎用: Site / Location / Region / SiteGroup / ProviderNetwork)、Provider / ProviderNetwork | ADR-0017 D7 | 写せる | 経路は ProviderNetwork で終わる (コードの読み)。終端が Region / Location などのときの扱いは ADR-0017 にない。Provider Network の箱の L1 IF は NetBox にないので作る |
| B15 | VirtualMachine (`device` は 3.3 から、`cluster` は 4.6 から任意)、VMInterface (`cable`・`type`・`lag` を持たない)、Cluster | `implementation: vm`、`attaches_to`、`labels.cluster` | 写せる (ノードと `attaches_to` まで) | `device` が空の VM はホストが分からない。VM の IF と物理ポートを結ぶ情報はない (C2)。vmk を見分けるフィールドもない |
| C1 | なし (近いのは L2VPN とループバックの IP) | `layer2.vteps`、`overlay_domains` | 写せない | 共有の VTEP アドレス (MLAG) を誰が共有するかも読めない |
| C2 | なし | vSwitch の機器と仮想の線 (ADR-0030) | 写せない | NetBox の `type: bridge` の IF を vSwitch に読み替える案は、IF → 機器の種類の組み替えになる |
| C3 | コアになし。プラグイン (§8) | `control_plane` | 条件つき (プラグイン次第) | プラグインは片側 1 エントリ (mlndl は 1 セッション 1 エントリ)。NetBox のマイナーごとに版が変わる |
| C4 | なし | ES | 写せない | B6 と同じ |

### 計画になかったもの

| NetBox | mlndl との関係 |
|---|---|
| Interface `speed` (Kbps) / `duplex` | `link_speed` の元。ADR-0021 の書式に直す |
| Interface `mark_connected` | ケーブルなしで「接続済み」。相手の分からないリンク |
| Interface `mgmt_only` | `link_role: management` の手がかり (推定になる) |
| Interface `mtu` | L1 リンクの MTU はなくした (ADR-0020)。インターフェース単位の MTU は先送り (deferred.md) |
| VirtualDeviceContext | 1 台の中の複数の論理機器。「機器 1 台」の粒度とずれる |
| Module / ModuleBay / DeviceBay | IF 名がテンプレートから作られる。子機器は `attaches_to` と別の概念 |
| Cable `profile` (4.5)、CableBundle (4.6) | ブレークアウトの位置の対応。ブレークアウトは先送り (deferred.md) |
| Prefix (`vrf`・`vlan`・`scope`) | B9 の唯一の公式の関係。VLAN の端点の検査 (ADR-0013 D7) の元にもなりうる |
| ASN、Site の `asns` | `local_as` の元。プラグインも `ipam.ASN` を参照する |
| Interface の `bridge` | 「同じ bridge に属する」関係。`layer2.bridges` か vSwitch の元になりうる |
| WirelessLink、MACAddress、VLAN Translation、Q-in-Q | 範囲外 (MAC は ADR-0022、Q-in-Q は先送り) |
| ConfigContext / CustomField / Tag | A7 の入れ物の候補。REST の `custom_fields` で取れる |

## 3. IF 種別の振り分け (ADR-0005 D3-1 末尾の表を作り直す案)

今の表は `layer1.port_channels` と「name が `vlan-N` なら SVI」を前提にしていて古い。
NetBox の Interface の `type` / `parent` / `lag` / `bridge` / `mode` / VLAN と、IP の有無で場合分けする。名前からは推定しない (ADR-0011 D11)。

| NetBox の Interface | mlndl | 推定なしで決まらないこと |
|---|---|---|
| 物理メディア、IP なし | L1 IF | — |
| 物理メディア、IP あり | L1 IF + L3 IF (`attaches_to: {interface:}`) | IF と IP の VRF の食い違い、IP が複数 |
| 物理メディア、`mode: access` + `untagged_vlan` | L1 IF + VLAN の `access_ports: [{interface:}]` | — |
| 物理メディア、`mode: tagged` | L1 IF + 各 VLAN の `trunk_ports`。`untagged_vlan` は `native: true` | — |
| 物理メディア、`mode: tagged-all` | **決まらない** | 全 VLAN に展開するとスコープ外の VLAN まで載る (§4) |
| 物理メディア、`lag` あり | その LAG の `members` | メンバー側に付いた VLAN / IP は捨てる (§5) |
| `type: lag` | `layer1.lags` (+ IP があれば L3 IF `{lag:}`、VLAN があれば `{lag:}` のポート) | 入れ子の LAG は書けない |
| `type: virtual`、`parent` あり | `layer2.subinterfaces` (基盤は `parent` の種類で `{interface:}` / `{lag:}`) + L3 IF `{subinterface:}` | **タグ番号** (`untagged_vlan` があればその `vid`、なければ決まらない) |
| `type: virtual`、`parent` なし、IP あり | L3 IF。`attaches_to` なし (= `unattached`。ループバックとはみなさない) か `{vlan:}` (SVI) | **SVI かどうか** (B9) |
| `type: virtual`、TunnelTermination あり | `layer3.tunnel_interfaces` | B13 |
| `type: bridge` | 決まらない (`layer2.bridges` か vSwitch か) | C2 |
| `type: channel` (4.7) | 決まらない (ブレークアウトは先送り) | — |
| 無線・セルラー・スタック用の型 | 捨てて報告 | — |
| FHRPGroupAssignment あり | その L3 IF の `gateway_redundancy` | anycast gateway (B11) |
| VC のメンバーの IF | VC の L1 ノードの IF | 同じ名前の IF の重複 |

決まらない場合の扱いの候補 (Pass A に渡す): (A) 捨てて報告する、(B) NetBox のカスタムフィールド・タグの規約、(C) 補足の YAML、
(D) 名前から推定して報告に残す (ADR-0011 D11 の改訂が要る)。

## 4. 写すと意味が変わる写像

| # | 写像 | 何が起きるか |
|---|---|---|
| 1 | `tagged-all` を全 VLAN の trunk に展開 | VLAN Group のスコープを見ないと、別のサイトの VLAN まで載る。NetBox は `tagged-all` に `tagged_vlans` を付けられない (4.2.5) ので、二重には書かれない |
| 2 | FHRP の `protocol` | `vrrp2` と `vrrp3` はどちらも `vrrp` (版の区別は落ちる)。`glbp` / `carp` / `clusterxl` / `other` は mlndl に値がない。anycast gateway は作れない |
| 3 | IF の `vrf` と IP の `vrf` の食い違い | どちらを採るかで L3 IF の意味が変わる |
| 4 | VLAN のスコープを捨てて `vlan-<vid>` にする | 別のスコープの同じ vid が衝突する。`-N` で分けると、どれがどれかが読めない id になる (ADR-0026 D3 の id の付け方と合わせる) |
| 5 | L2VPN `vxlan` (EVPN なし) | mlndl では EVPN かどうかをセッションの AF で表す。BUM の方式は範囲外で、区別は報告にしか残らない |
| 6 | Tunnel の `ip-ip` / `ipsec-tunnel` | 綴りの変換 (`ipip`)。`ipsec-tunnel` を `ipsec_vti` にしてよいか (policy-based の IPsec もこの値になりうる) |
| 7 | L2VPN の VLAN の termination をそのまま L2VNI の `vlans` に | NetBox の L2VPN を管理上のまとまりとして使う運用もあり、ADR-0026 の「1 つのブロードキャストドメイン」と同じ意味とは限らない |

## 5. NetBox では普通でも mlndl の検査に当たるデータ

| データ | 当たる検査 |
|---|---|
| 同じ機器に、別の VLAN Group の同じ vid の VLAN | 同一ノードの `vlan_id` の重複 (error) |
| secondary IP を別の L3 IF のエントリに分ける | 同一 `(node, name)` の L3 IF の重複 (error)。L3 IF の `ip` は単数 (ADR-0011 D5。`ip_secondary` は加算の候補) |
| VC を 1 台にまとめたとき、メンバーごとの `Mgmt0`・`Loopback0` | 同一 `(node, name)` の L3 IF の重複 (error) |
| LAG とメンバーの両方に VLAN | LAG とメンバーの併記 (error。ADR-0013)。NetBox は止めない |
| 同じ `identifier` の L2VPN が 2 つ | VNI の一意性 (error)。NetBox は `identifier` を一意にしない |
| /32 でないループバック | 検査には当たらないが、VLAN の端点の検査 (ADR-0013 D7) の判定がずれうる |
| 名前が mlndl の id の文法に合わない・長い | アダプターの正規化 (ADR-0002 D6)。正規化しても合わなければ止める |

## 6. 言語 (mlndl) の側の不足の疑い

結論は出さない。Pass A でアダプターの規約で済むか、言語の変更が要るかを判断する。

| # | 疑い | 関係 |
|---|---|---|
| S1 | SVI・サブ IF のタグ番号・ループバックを、NetBox から推定なしで作れない | ADR-0011 D11、ADR-0012 |
| S2 | VTEP・ES・anycast gateway・vSwitch は NetBox にない | 論点 A7 |
| S3 | secondary IP | ADR-0011 D5 の `ip_secondary` |
| S4 | LAG の入れ子 | ADR-0023 |
| S5 | VLAN のスコープ (Region / Site / Location / Rack / Cluster) を `labels.site` と id だけで表す | ADR-0026 D3、deferred.md の VLAN の id |
| S6 | `meta.source_refs`。VC は 1 つのノードに複数の Device (1 対多) | 論点 A6、ADR-0002 D6.2 |
| S7 | Tunnel の種類 (`ipsec-transport`・`l2tp`・`openvpn`) | ADR-0011 D6 |
| S8 | CircuitTermination の終端が Provider Network 以外 (Region / Location) | ADR-0017 |

## 7. 取り出しと版

| 手段 | 事実 |
|---|---|
| REST | 既定 50 件 / ページ (`MAX_PAGE_SIZE` 既定 1000)。4.6 から `start=<PK>` の cursor 型。`fields=` / `omit=`。`/api/dcim/interfaces/{id}/trace/` は (端点, ケーブル, 端点) の列 |
| GraphQL | 読み取り専用。ケーブルの終端はユニオン型。4.0 と 4.5 でフィルターの書式が破壊的に変わった。4.6.1 から深さの制限。`connected_endpoints` を扱うかは文書にない |
| pynetbox | 4.7 には 7.9.0。`strict_filters` でフィルター名を検査できる。オフラインの書き出しはない |
| netbox-branching | 編集用のブランチ。取り出しには使えない |

Pass A に渡すこと: 変換の本体を NetBox なしで試験できるようにするには、取り出した JSON に `connected_endpoints` (経路) を畳み込む。
対象の版をどこまで広げるか (4.7 だけ / 4.5 以降) で取り出しの層の分岐が決まる。

## 8. プラグイン

| プラグイン | モデル | 状況 | mlndl との関係 |
|---|---|---|---|
| `netbox-community/netbox-bgp` | BGPSession (片側 1 エントリ。`local_address` / `remote_address` は IPAddress、AS は `ipam.ASN`)、Peer Group、ポリシー類 | v0.20.2 が 4.7 用。NetBox のマイナーごとに 1 版 | BFD も address family もない。セッションの両端を 1 つにまとめる必要 |
| `DanSheps/netbox-routing` | BGP (Router・AF・Peer)、OSPF (Instance / Area / Interface)、IS-IS、BFD プロファイル、Static Route | v0.5.1 が 4.6 / 4.7 用 | `control_plane` に最も近い。個人のリポジトリで公式ではない (Pass A で確認) |
| `pv2b/netbox-plugin-mclag` | Multi-Chassis Domain、MC-LAG | 4.2 向けと記載、リリースなし (Pass A で見つけた) | ES の元になりうるが、保守が細く標準の入力にはできない |
| VXLAN / EVPN / vSwitch 向け | — | 見つからなかった | — |

## 9. demo data

- `netbox-community/netbox-demo-data` に 4.7 用の PostgreSQL のダンプがある。JSON のダンプは 3.6 で終わった。使うには NetBox を立ち上げて API で取り出す
- 4.7 のダンプの件数 (概算): Site 約 24、Device 約 72、VC 4、Cable 約 108、Circuit 約 29、VLAN 63、VLANGroup 7、VRF 6、IPAddress 約 180、VM 180
- **0 件**: FHRP、L2VPN、Tunnel、tagged VLAN、MAC、VDC
- 試し書きに使えるのは L1 (機器・ケーブル・パッチパネル・回線・VC)、VLAN、IP、VRF、VM。L2 / L3 の残りは合成のデータを足す

## 10. 2 つの報告の照合

| 点 | 照合の結果 |
|---|---|
| トンネルの IP の置き場所 | network-tech は未確認。ecosystem がコードで「終端の Interface に付く」と確認 |
| VLAN の `tenant` | network-tech は未確認。ecosystem がフィールドの一覧で確認 |
| `tagged-all` に `tagged_vlans` も書かれて二重になる | network-tech の懸念は起きない (NetBox が 4.2.5 から拒否する) |
| secondary IP を 1 つの IF から複数の L3 IF のエントリにする案 (ecosystem) | mlndl の `(node, name)` の重複の検査に当たる。そのままでは使えない |
| `attaches_to` のない L3 IF | network-tech は「ループバック扱い」と書いたが誤り。ADR-0011 D11 は `unattached` をループバックとみなさない |
| VM の `attaches_to` の根拠 | network-tech は ADR-0004 と書いたが ADR-0001 |
| `native`・`rd`・トンネルの `type`・`preempt` | mlndl のスキーマで確かめた。VLAN のポートの `native` はある、`rd` は任意、トンネルは 4 種、`preempt` は mlndl にあり NetBox にない |
| MLAG の共有 VTEP のアドレスを NetBox が重複として警告する (network-tech) | 未確認。ecosystem は IP の `role: anycast` で同じ IP を複数の IF に付けられるとだけ確認 |

## 11. 未確認のまま残ったもの

Pass A で原文を確かめる。

1. `InterfaceValidationMixin` の規則 (`parent` / `bridge` を持てる IF の型)
2. L2VPNTermination・TunnelTermination の対象の型の制限 (コードに制限がなく、フォームで制限している可能性)
3. DeviceRole の slug の一意性 (文書とコードの食い違い)。Platform の階層の有無
4. VC のメンバーの IF にケーブルを付けるときの制限
5. `connected_endpoints` が CircuitTermination を越えたときに REST で返すもの
6. VNI を L2VPN の `identifier` に入れる運用が一般的か
7. ~~`DanSheps/netbox-routing` が NetBox Labs の公式か~~ → 個人のリポジトリ (Pass A で確認)
8. demo data の LAG・`mode`・`untagged_vlan`・サブ IF・VM の `device` の件数
9. VXLAN / EVPN のプラグインがないこと (検索の結果。MLAG は Pass A で 1 つ見つかった)
10. 取り出しに使えそうな他の機能 (Export Template、Data Source、netbox-diode)

## 12. Pass A に渡す論点

計画の §3 に、Phase 0 で見えた次を足して Pass A を始める。

- **A7 (NetBox にない情報の与え方) が最大の論点**。対象は §1 の 6 つ。カスタムフィールド・タグの規約か、補足の YAML か、捨てて報告か
- **A3 の入力の形**: 取り出した JSON に経路を畳み込む。対象の NetBox の版の範囲
- **A6 の `source_refs`**: VC の 1 対多、L1 IF と L3 IF に分かれる 1 対多 (NetBox の 1 つの Interface → mlndl の 2 つのエントリ)
- **VLAN の id の付け方**: スコープを id にどう入れるか (§4 の 4、S5)
- **捨てるもの・止めるものの線引き** (A5): §3〜§5 の各行
- ADR-0005 D3-1 末尾の表は §3 の案で置き換える (informative の直し)
- 試し書き (Pass B) 用に、demo data に足す合成のデータ (FHRP・L2VPN・Tunnel・tagged VLAN・サブ IF・SVI)

## 出典

NetBox (`raw/` は `https://raw.githubusercontent.com/netbox-community/netbox/main/`):

- リリース: https://github.com/netbox-community/netbox/releases 、`raw/docs/release-notes/version-3.3.md`・`version-3.7.md`・`version-4.0.md` 〜 `version-4.7.md`
- モデル: `raw/netbox/dcim/models/devices.py`・`device_components.py`・`cables.py`、`raw/netbox/ipam/models/vlans.py`・`ip.py`・`fhrp.py`・`vrfs.py`、
  `raw/netbox/vpn/models/l2vpn.py`・`tunnels.py`、`raw/netbox/virtualization/models/virtualmachines.py`
- 選択肢: `raw/netbox/dcim/choices.py`、`raw/netbox/ipam/choices.py`、`raw/netbox/vpn/choices.py`
- API: `raw/netbox/dcim/api/serializers_/`、`raw/netbox/dcim/api/views.py`、`raw/docs/integrations/rest-api.md`・`graphql-api.md`
- 文書: https://netboxlabs.com/docs/netbox/models/ の dcim / ipam / vpn / circuits / virtualization の各ページ
- プラグイン: https://github.com/netbox-community/netbox-bgp 、https://github.com/DanSheps/netbox-routing 、https://github.com/netboxlabs/netbox-branching
- pynetbox: https://github.com/netbox-community/pynetbox
- demo data: https://github.com/netbox-community/netbox-demo-data
