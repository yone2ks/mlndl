# ADR-0032「NetBox → mlndl の写像 (informative)」の全文

ファイルは書いていません。以下の Markdown をそのまま `docs/decisions/0032-netbox-mapping.md` に置けます。行数は約 350 行。

---

```markdown
# ADR-0032: NetBox → mlndl の写像 (informative)

- Status: Accepted (informative、2026-12-09 Pass C)
- Deciders: 利用者 (mlndl の作者)
- Pass: C (Pass A の決定 S1〜S11 と Pass B の P1〜P6 に基づく)
- Amends: [ADR-0005](0005-mlndl-expressive-scope.md) D3-1 末尾の IF 種別の表をこの ADR の **D3** で置き換える (informative の差し替え、言語の変更ではない)
- 関連:
  - 契約 (アダプターの振る舞い・報告の語・補足 YAML の形): [ADR-0031](0031-netbox-adapter-contract.md)
  - L3 IF の分類: [ADR-0011](0011-layer3-data-plane.md) D3・D11
  - L1 リンクの端の求め方 (パッチパネルを書かない): [ADR-0005](0005-mlndl-expressive-scope.md) D3-2
  - サイト・事業者網: [ADR-0017](0017-sites-and-wan.md)
  - L1 リンクの `mtu` と `link_speed` の書式: [ADR-0020](0020-remove-l1-link-mtu.md)・[ADR-0021](0021-link-speed-format.md)
  - 粒度 (MAC・ESI の値は書かない): [ADR-0022](0022-diagram-granularity.md)
  - LAG と Ethernet Segment: [ADR-0023](0023-per-device-lag-and-ethernet-segments.md)
  - L2VNI と VLAN: [ADR-0026](0026-l2vni-vlans.md)
  - vSwitch: [ADR-0030](0030-vswitch-as-node.md)
- 評価: `docs/decisions/evaluations/netbox-adapter/`
  (Phase 0: `p0-model-map.md`、Pass A: `passa/summary.md` + `a-*.md`、Pass B: `passb/summary.md` + `b-*.md` + `b1`〜`b7`)

## 位置づけ

ADR-0031 が「アダプターが何を約束するか」を決める規範。この ADR はその下で、**NetBox 4.7 のどのモデル / フィールドを mlndl の何に写すか**を一覧化する。言語 (スキーマ・validator) の変更はしない。表に書く「既定の動き」は ADR-0031 D6 の 5 つの語で分類する:

- **fatal** = 止める (アダプターの出力を作らない)
- **dropped** = 捨てて報告 (出力には出さない、報告には出す)
- **out_of_scope** = 黙って捨てる (報告にも出さない)
- **transformed** = 情報を落とさず書き換えた (既定で報告に出す、Pass B P2)
- **inferred** = 推定で埋めた (既定で報告に**出さない**、強く求めたら出す。Pass B P2)

事実のうち、原文 (NetBox 4.7 のソース) で確かめられなかったものは「未確認」と明示する。未確認のまま判断した所は、ADR-0031 D14 の互換表の更新のときに直す。

---

## D1. NetBox と mlndl で意味のずれる語

NetBox の語彙を mlndl の語彙と混ぜると、読んだ人が別の概念に取り違える。アダプターの実装者・ADR の読み手は、この表の列を見て区別する。

| 語 | NetBox での意味 | mlndl での意味 | 変換の約束 |
|---|---|---|---|
| `role` | DeviceRole (`slug` あり、4.3 から `parent` 階層)、IPAddress の 8 値 (`loopback`/`secondary`/`anycast`/`vip`/`vrrp`/`hsrp`/`glbp`/`carp`)、`ipam.Role` (Prefix・VLAN の機能分類への FK)、TunnelTermination (`peer`/`hub`/`spoke`) | `layer1.nodes.role` の自由文字列 (ADR-0003) | DeviceRole の slug を `role` に写す。他の `role` は mlndl の `role` には写さず、各写像の条件の読み (D7・D8) に使う |
| `label` | Interface の物理ラベル (ラベルシールの表記) | — (mlndl にはない。`name` は機器上の名前) | **`name` に写さない**。`description` に足すか、写さず報告 (Pass B §2 の 4) |
| `bridge` | Interface の `type: bridge` と、別の Interface の `bridge` フィールド (橋渡し先の指定、物理 IF にも付く) | `layer2.bridges` (L2 透過の最小表現) か、ADR-0030 の vSwitch | **自動で判定しない**。NetBox の `type: bridge` / `bridge` フィールドが付いた IF は dropped とし、ndl-viz に出したければ補足 YAML で vSwitch か bridge に展開する |
| `virtual` | Interface の `type: virtual` (サブ IF・ループバック・SVI・トンネル端点の総称) | `implementation: vm` の反対の「物理機器」の欠落 (ADR-0004 で `type: virtual` は廃止) | NetBox の `type: virtual` は mlndl の 1 語には写らない。D3 で `parent` の有無と IP の有無で振り分ける |
| `location` | Site の下の階層の箱 (Location) | mlndl には箱がない | VLAN Group の scope や Circuit の終端に出るときは D4・D10 の規約に従う。labels には出さない (`labels.location` は作らない) |
| `tag` | NetBox のタグ (`extras.Tag`) | 802.1Q のタグは `vlan_id` (ADR-0002 の予約語で bare `tag` は禁止) | NetBox のタグはアダプター設定の範囲フィルター (ADR-0031 D4) にしか使わない。mlndl の `labels` には既定で写さない |
| `prefix` | IPAM の Prefix (CIDR とその属性) | — (`ip` は IF のアドレス) | 既定で写さない。SVI と VLAN の結び付きの推定の元 (Prefix の `vlan`) にも使わない (ADR-0011 D11) |
| `termination` | Cable・Circuit・L2VPN・Tunnel の端の総称 (GFK で対象の型が違う) | 用途ごとに別 (`endpoints`・`ports`・`sources` など) | 対象の型ごとに D2 の該当行に写す |
| `vlan_id` | NetBox にはこの名前のフィールドはない (`vid` が番号) | リンク上の 802.1Q タグの番号 (ADR-0012) | NetBox の `vid` と mlndl の `vlan_id` は同じ「タグ番号」を指す |

`tenant` / `site` / `cluster` / `circuit` は両方で同じ意味なので、この表には入れない (passb §2 の 25)。

根拠: p0 §3 の IF 種別・§2 の表、passb/summary §2 の 4・25、b-ecosystem-reviewer §3、b-network-tech-reviewer 「業界実装との対応」。

---

## D2. 写像の表 (NetBox 4.7 のモデルとフィールド → mlndl)

列の見方:

- **既定の動き**: この ADR の 5 語 (D1 の冒頭)
- **報告の語**: 既定で出す / 出さないの別 (fatal は必ず出す、transformed は既定で出す、dropped も既定で出す、inferred は既定で出さない、out_of_scope は何も残さない)

表中で**未確認**と書いたものは Pass C の時点で原文を確かめきれていない事実。アダプターの実装のときに再度確認する。

### D2-1. Device と関連 (DCIM の骨格)

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 1 | Device (`name`・`role`・`site`・`tenant`・`virtual_chassis`・`platform`・`device_type`) | `layer1.nodes` | 写す | `name` は任意なので id は ADR-0002 D6 の正規化 (site を交えた一意化と `-N`)。VC は D5 で畳む |
| 2 | DeviceRole (`slug`、4.3 から `parent`) | `role` (推奨語彙は `docs/role-vocabulary.md`) | 写す | `(parent, slug)` で一意なので slug 単独では衝突しうる (b-ecosystem-reviewer §1-3 の note)。推奨語彙にあればそのまま、なければ自由文字列 (ADR-0003) |
| 3 | Platform / DeviceType | `device_type` | 写す | Platform があればその slug、なければ DeviceType の slug。両方なければ省略 |
| 4 | Site / Region / SiteGroup / Location / Rack | `labels.site` ほか | 写す | D9 で詳述。Rack と Cluster の slug の有無は**未確認** (b-ecosystem-reviewer の未確認リスト) |
| 5 | Tenant | `labels.tenant` | 写す | 値は slug (D9) |
| 6 | VirtualChassis (`master`・`members`) | 1 つの L1 ノード + LAG (ADR-0023) | 写す (集約) | D5 で詳述 |
| 7 | Device の `primary_ip4` / `primary_ip6` | その IP が付いた L3 IF | 写す (IPAddress.assigned_object が指す IF の L3 IF にそのまま載る) | 「ループバック / Mgmt」は例示にする (F5。network-tech-reviewer F5)。1 つに決まる |
| 8 | Device / Module の `overrides` 相当 (下流ツールの設定) | — | out_of_scope | ADR-0024 で `overrides` をなくしたので mlndl に写さない。下流ツールが NetBox を読むなら NetBox の Config Context を直接読む |

### D2-2. Interface と L1 の線

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 9 | Interface (物理メディア) | `layer1.interfaces` | 写す | `name` は機器上の名前 (ADR-0011 D3)。`label` は写さない (D1) |
| 10 | Interface `type: lag` + メンバーの `lag` | `layer1.lags` | 写す | `lacp.mode` / `min_links` は NetBox にないので書かない。LAG の入れ子は**fatal** (mlndl の `lags[].members` は L1 IF の id だけ) |
| 11 | MLAG / vPC / ESI (NetBox のコアにモデルなし。`pv2b/netbox-plugin-mclag` は 4.2 向け・リリースなしで標準の入力にしない) | `layer1.ethernet_segments` | dropped (アダプターは作らない) | ADR-0031 D8 の補足 YAML (`ethernet_segments` を区画名で書く) で足す |
| 12 | Cable + FrontPort / RearPort | `layer1.links` | 写す (経路を畳む) | D10 で詳述。パッチパネルは L1 リンクの端にしない (ADR-0005 D3-2) |
| 13 | Interface `speed` (Kbps)、CircuitTermination の `port_speed` (単位**未確認**) | `link_speed` | 写す | D10 で詳述 |
| 14 | Interface `mtu` | — | out_of_scope | ADR-0020 (L1 リンクの `mtu` はなくした)。インターフェース単位の MTU は deferred |
| 15 | Interface `mgmt_only: true` | `link_role: management` | dropped (推定) | 補足 YAML で書くか、推定を望む利用者は inferred で受ける |
| 16 | Interface `mark_connected` (ケーブルなしで接続済み扱い) | — | dropped | L1 リンクを作らず報告 |
| 17 | Interface の `bridge` フィールド (他の IF を指す) | — | dropped (vSwitch か bridge かが決まらない) | 補足 YAML で `layer2.bridges` か vSwitch に展開 |
| 18 | Interface `type: bridge` | — | dropped | 同上 |
| 19 | Interface `type: channel` (4.7 のブレークアウト) | — | dropped | ブレークアウトは deferred |
| 20 | Interface `type: virtual` + `parent` | `layer2.subinterfaces` (+ L3 IF `{subinterface:}`) | 条件つき | D3・D6 |
| 21 | Interface `type: virtual` + `parent` なし + IP あり | L3 IF (`attaches_to` なしか `{vlan:}`) | 条件つき | D3。SVI 判定は補足 YAML (`svi_bindings`) |
| 22 | WirelessLink・MACAddress・VLAN Translation・Q-in-Q (Interface 側) | — | out_of_scope | 範囲外 (MAC は ADR-0022、Q-in-Q の `stag_vlan_id` / `ctag_vlan_id` は deferred) |

### D2-3. VLAN と L2

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 23 | VLAN (`vid`・`group`・`site`・`tenant`・`role`・`qinq_svlan`) | `layer2.vlans` | 写す | id は D4 の規約。`tenant`・`role`・`qinq_svlan` は既定で写さない (dropped、報告は既定で出さない) |
| 24 | VLANGroup (`scope_type` / `scope_id`・`slug`) | — (値を D4 の id に使うだけ) | 写す (値を使う) | `(scope_type, scope_id, slug)` でしか一意でないので slug 単独では衝突しうる (b-ecosystem-reviewer §1-4) |
| 25 | IF `mode: access` + `untagged_vlan` | VLAN の `access_ports: [{interface:}]` | 写す | — |
| 26 | IF `mode: tagged` + `tagged_vlans` | VLAN の `trunk_ports`、`untagged_vlan` があれば `native: true` | 写す | — |
| 27 | IF `mode: tagged-all` | — | dropped | VLAN Group のスコープを見ないと展開先が決まらない (p0 §4 の 1)。条件つき展開は 1.0 の後の加算候補 |
| 28 | IF `bridge` フィールド | — | dropped (D1・D2 #17) | — |

### D2-4. IP と L3

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 29 | IPAddress + Interface の `vrf` | `layer3.interfaces` | 写す | 1 つの IF に IPv4 1 + IPv6 1 を 1 エントリに。IF と IP の `vrf` 食い違いは**fatal** (アダプターが NetBox 側の 2 フィールドを読んで検出。mlndl の IF は `vrf` 単数なのでモデル内では起きない。passa/summary L8) |
| 30 | secondary IP (同じ IF に IPv4 複数) | — | dropped | ADR-0011 D5 の単数 `ip` にそぐわない。`ip_secondary` の 1.x 加算は別 ADR (ADR-0033 の候補) |
| 31 | VRF (`rd`・`import_targets`・`export_targets`) | `layer3.vrfs` | 写す | `rd` は任意 (空なら省略) |
| 32 | RouteTarget | `vrfs.route_targets` | 写す | `ASN:NN` / `IP:NN` の書式は mlndl の validator が検査 |
| 33 | FHRPGroup + FHRPGroupAssignment | `gateway_redundancy` | 条件つき | D7。IPv4 / IPv6 は 2 エントリに展開 |
| 34 | IPAddress `role: anycast` (同じ IP が複数 IF) | `gateway_redundancy` の `anycast_gateway` か、VTEP 共有アドレスの報告 | 条件つき | D7 |

### D2-5. オーバーレイ・トンネル・回線・VM

| # | NetBox | mlndl | 既定の動き | 備考 |
|---|---|---|---|---|
| 35 | L2VPN `type: vxlan` / `vxlan-evpn` + L2VPNTermination | `layer2.vxlans` (L2VNI) | 写す | `identifier` を VNI に。同じ `identifier` の L2VPN が範囲内に 2 件以上あれば**fatal** (NetBox は一意制約なし、mlndl は VNI 一意。D8) |
| 36 | L2VPN その他 (`vpls`・`mpls-evpn`・`epl`・`evpl`・`vpws` など) | — | dropped | mlndl の L2VNI ではない。範囲は ADR-0022 の粒度に従う |
| 37 | L3VNI・VTEP・overlay_domain | — | dropped (NetBox にモデルがない) | 補足 YAML (`layer2.vteps` / `overlay_domains` を区画名で書く、または VRF の `l3vni:`) |
| 38 | Tunnel + TunnelTermination (`gre`・`ip-ip`・`ipsec-tunnel`・`wireguard`) | `layer3.tunnel_interfaces` | 条件つき | D8 |
| 39 | Tunnel の TunnelTermination `role: hub` / `spoke` | — | dropped | mlndl のトンネルは 1 対 1 (ADR-0011 D2) |
| 40 | Circuit (Device 終端) | `layer1.links` | 写す | 回線 ID (`cid`) ・commit_rate・事業者名は `description` に (ADR-0017)。`xconnect_id`・`pp_info` も `description` の材料 |
| 41 | Circuit (ProviderNetwork 終端) | 箱 (`role: provider-network`) + L1Link | 写す | 箱の `name` は ProviderNetwork の `name` |
| 42 | Circuit (Region / SiteGroup / Location 終端、4.2 以降) | 箱 (`role: provider-network`) + L1Link | 写す | **ADR-0017 D7 への加算**。箱の `name` はその Region / Location の `name`。passa network-tech-reviewer §6、passa/summary L5 |
| 43 | VirtualMachine (`device` 任意・`cluster` 任意) | L1 ノード (`implementation: vm`・任意で `attaches_to: <host>`・`labels.cluster`) | 条件つき | D11 |
| 44 | VMInterface | VM の L1 IF (+ IP があれば L3 IF) | 写す | vSwitch とそこへの線は補足 YAML でだけ。VMInterface の VLAN は書かない (補足で vSwitch を書いたときだけ VLAN のポートに入れる) |
| 45 | Cluster | `labels.cluster` | 写す | 値は slug (D9) |
| 46 | ASN・Site の `asns` | `local_as` の元 | dropped (control plane は最初の版で出さない) | 1.x 加算で BGP プラグインを扱うようになってから使う |
| 47 | BGPSession などのプラグイン (`netbox-community/netbox-bgp`・`DanSheps/netbox-routing`) | `control_plane` | dropped (最初の版では出さない) | 両プラグインとも非公式か個人のリポジトリ (passb §1 ecosystem の確認)。実装 3 で対応 |
| 48 | VirtualDeviceContext | — | out_of_scope | 「機器 1 台」の粒度とずれる |
| 49 | Module / ModuleBay / DeviceBay | — | out_of_scope (IF 名の元) | IF の `name` はテンプレートの結果を使う。子機器の概念は mlndl にない |
| 50 | ConfigContext / CustomField / Tag | 補足 YAML の入れ物 (ADR-0031 D8・D9) | 条件つき | CF 名はアダプターの設定で渡す (ADR-0031 D9、S2) |

根拠: 表全体は p0 §2・§3・§4 の棚卸し、passa/a-network-tech-reviewer §10 の表、passb/summary §2 の 1〜16、b-ecosystem-reviewer §3、b-network-tech-reviewer F1〜F8 の指摘。

---

## D3. IF の分類 (ADR-0005 D3-1 末尾の表の差し替え)

**ADR-0005 D3-1 の末尾の IF 種別の表はこの表に置き換える**。古い表は `layer1.port_channels` と「`name` が `vlan-N` なら SVI」を前提にしていた (ADR-0023 と ADR-0011 D11 に反する)。

**原則**: NetBox の Interface の `type` を**先に見る**。`parent` の有無でサブ IF と判定しない (`type: channel` も `parent` を持つ)。`name` では推定しない (ADR-0011 D3・D11)。

| NetBox の Interface | mlndl | 備考 |
|---|---|---|
| 物理メディア、IP なし | L1 IF | — |
| 物理メディア、IP あり | L1 IF + L3 IF (`attaches_to: {interface:}`) | IF と IP の `vrf` 食い違いは fatal (D2 #29) |
| 物理メディア、`mode: access` + `untagged_vlan` | L1 IF + VLAN の `access_ports: [{interface:}]` | — |
| 物理メディア、`mode: tagged` + `tagged_vlans` | L1 IF + 各 VLAN の `trunk_ports`、`untagged_vlan` は `native: true` | — |
| 物理メディア、`mode: tagged-all` | **dropped** | 展開先が決まらない (D2 #27) |
| 物理メディア、`lag` あり | その LAG の `members` | メンバーに付いた VLAN / IP は dropped (NetBox は入れられるが ADR-0013 に反する) |
| `type: lag` | `layer1.lags` (+ IP があれば L3 IF `{lag:}`、VLAN のポートは `{lag:}`) | 入れ子の LAG は fatal |
| `type: virtual`、`parent` あり (物理 IF) | `layer2.subinterfaces` (`attaches_to: {interface:}`) + L3 IF `{subinterface:}` | タグ番号は D6 |
| `type: virtual`、`parent` あり (LAG) | `layer2.subinterfaces` (`attaches_to: {lag:}`) + L3 IF `{subinterface:}` | parent の `type` で `{interface:}` / `{lag:}` を決める (passb/summary §2 の 7、b-example-author) |
| `type: virtual`、`parent` なし、IP あり | L3 IF (既定は `attaches_to` なし。補足で `{vlan:}` に) | SVI かは**補足 YAML (`netbox.svi_bindings`) でだけ**決める (ADR-0011 D11、ADR-0031 D8) |
| `type: virtual`、TunnelTermination あり | `layer3.tunnel_interfaces` | D8 |
| `type: bridge` | **dropped** | vSwitch か bridge かが決まらない (補足で展開) |
| `type: channel` (4.7) | **dropped** | ブレークアウトは deferred |
| `bridge` フィールドが付いた IF | **dropped** | vSwitch / bridge の補足で展開。D1 |
| 無線・セルラー・スタック (`type` が `ieee802.11*`・`gsm`・`stacking` 等) | **dropped** | 範囲外 |
| FHRPGroupAssignment が付いた IF | その L3 IF の `gateway_redundancy` | D7 |
| VC のメンバーの IF | 畳んだ VC の L1 ノードの IF (D5) | 同名のときだけ `-member<N>` (P3) |

根拠: p0 §3 の表を Pass B の指摘で直したもの。passb/summary §2 の 7 (type を先に、parent が LAG なら `{lag:}`)、passb §2 の 4 (bridge フィールド)、b-ecosystem-reviewer §3 の D1 誤りの訂正。

---

## D4. VLAN の id

**規約**: 既定は `vlan-<vid>`。衝突が起きたときだけ末尾にスコープを付ける。

### 優先順位

1. **衝突なしまたは Group 指定なし**: `vlan-<vid>` (ADR-0002 D7 の推奨プレフィックスのまま)。
2. **Group 指定あり、または `vlan-<vid>` が衝突**: `vlan-<vid>-<scope-slug>-<group-slug>` の形で scope を入れる。
   - scope-slug = Group の `scope_type` に応じた slug (site / sitegroup / location / rack / clustergroup / cluster の slug。slug を持たないものは `name` を ADR-0002 D6 の規則で正規化、未確認なものは Rack と Cluster)。
   - group-slug = Group の `slug`。Group がなく VLAN の `site` だけがあるときは scope-slug だけ付ける (b-ecosystem-reviewer §1-4、passb/summary §2 の 3)。
3. **それでも衝突**: 末尾に `-N` を付ける。`-2` から始め、NetBox の PK の昇順で `-3`・`-4`…。1 つ目は接尾辞なしで残す (ADR-0031 D10 の規約)。

### 非対称 (Pass B で見えた)

スコープなしの VLAN と Group 付きの VLAN が同じ `vid` で衝突したときは、**スコープなしの方が `vlan-<vid>` のまま残り、片方だけに接尾辞が付く**非対称を許す (b1-grown の vid 900 の実例)。「衝突群の中で id の統一感を保つ」より「既存の id を変えない」を優先するため。

### データが育つと id が変わる (Consequences)

NetBox のデータに後から同じ `vid` の VLAN が加わると、以前は `vlan-500` だった id が `vlan-500-east-dc` に変わる (b1-grown の実例)。ndl-viz のレイアウト保存や eve-lab-builder の NAT 設定が id を覚えていると影響が出る。対策:

- 下流ツールは `meta.netbox.source_refs` の `{model: ipam.vlan, pk: ...}` で追跡する (ADR-0031 D7)。
- VLAN Group が付く慣行の NetBox では最初から Group を揃えておくと id が揺れない。
- `--strict` でアダプターを回しても id の揺れは error にならない (仕様の範囲内)。

根拠: Pass A S5 の決定 C、passa/summary §2 の S5、b-ecosystem-reviewer §1-4、試し書き b1・b1-grown、passb/summary §2 の 3・16。

---

## D5. Virtual Chassis

### ノードの id と値の取り方

- **ノード id**: `VC.name` の slug 化。NetBox 4.7 では `VirtualChassis.name` は必須なので常に取れる (b-ecosystem-reviewer §1-3)。
- **止める条件**: `master` が未設定 (任意) のとき、master から取る値 (`primary_ip`・`labels.site`・`device_type`) を決める段で**fatal**。理由を「VC の master が未設定で、取り元が決まらない」と明示する (報告は fatal の `message`)。
- **VC.name の一意性**は**未確認**。衝突したら ADR-0002 D6 の `-N` 規則で救う。
- **メンバーで `labels.site` や `device_type` が食い違う**: fatal (master の値を正にするが、master 以外が別物のときは NetBox のモデリング誤りの疑い)。
- **`vc_position` 未設定**: NetBox が `Device.clean()` で拒否するので実データでは起きない。アダプターでは防御的に fatal とだけ書く。

### IF の改名 (P3)

- VC を 1 ノードに畳むと、メンバーごとの `Mgmt0` / `Loopback0` / `null0` / `Vlan*` が `(node, name)` で重複する (ADR-0011 D5 の L3 IF の重複、`layer1.interfaces` の重複)。
- **同名の IF にだけ** 改名を発動する。接尾辞は **`<name>-member<vc_position>`** (P3)。中立な語を使うのは `fpc` が Junos 語で、StackWise・VSF・Arista では機器上に出ないため。
- 物理 IF (`ge-0/0/0`・`GigabitEthernet1/0/1`・`1/1/1`) は NetBox の段階でメンバー番号が名前に入っていて衝突しない (b-network-tech-reviewer §3 の表)。改名は実質的に擬似 IF にだけ発動する。
- ADR-0011 D3 の「`name` は機器上の名前そのまま」の例外として明示。報告は `transformed` (既定で出す、P2)。
- 補足 YAML で `netbox.vc_rename` を使って device_type 別に別の規則に差し替える口は 1.0 の後の加算候補。

### VC のスタックのケーブル

- Junos Virtual Chassis・Cisco StackWise・Aruba VSF の VCP (Virtual Chassis Port) をメンバー間のケーブルとして NetBox に書く現場がある (b-network-tech-reviewer §3 の訂正、passb/summary §3)。
- **スタックのケーブルは L1 リンクにしない** (出さず dropped)。畳んだあとは「ノード内のループ」になって意味がないため。
- Pass A の網tech-reviewer F3 は「メンバー間に直結があれば MLAG 疑いで止める」を提案したが、Junos VC 等の現場で正当なスタックケーブルが止められる (誤検知) ので、**自動検出はしない** (P4)。

### MLAG のペアを VC に入れた現場 (P4)

- Nexus vPC・Arista MLAG・Aruba VSX・Cumulus CLAG の 2 台ペアを NetBox の VirtualChassis に書く現場は少なくない。
- アダプターは自動で判定しない。利用者が補足 YAML で:
  ```yaml
  netbox:
    vc_unfold: [<VC の name>, ...]
  ```
  を書いた VC は畳まず、メンバーを別々のノードとして出す。
- ES の検査 (ADR-0023 D7、同じ機器の脚が 2 つ) で止まったときは、アダプターの報告に「VC に MLAG のペアを入れていないか確認。畳まないなら `netbox.vc_unfold` に VC 名を書いてください」の案内を出す。
- IRF (HPE Comware) は実機でも 1 装置扱いなので畳んでよい (b-network-tech-reviewer §4)。

根拠: Pass A S6-1・S6-2 の決定、Pass B P3・P4、passb/summary §2 の 2、b-ecosystem-reviewer §1-3、b-network-tech-reviewer §3・§4、試し書き b2。

---

## D6. サブ IF のタグ番号

### 読む条件

- NetBox の `untagged_vlan` は `mode` がない IF には書けない (`Interface.clean()` で error、`save()` で消える。b-ecosystem-reviewer §1-1)。
- **読む条件** (すべて満たす): Interface の `type` が `virtual`・`parent` あり・`mode` が `access` / `tagged` / `tagged-all` のいずれか・`untagged_vlan` あり。
- `untagged_vlan.vid` を mlndl の `layer2.subinterfaces[].vlan_id` に写す (リンク上の 802.1Q タグの番号。ADR-0012 の `vlan_id` は VLAN への参照ではないので、値の取り出しであり推定ではない)。
- 報告の語は **transformed** (`untagged_vlan` をタグ番号として解釈した旨を出す、P2)。

### q-in-q は捨てる

- `mode: q-in-q` のサブ IF は **dropped**。mlndl の `stag_vlan_id` / `ctag_vlan_id` は deferred (ADR-0002 の予約語だけある)。報告に「Q-in-Q は未対応」と出す (b-network-tech-reviewer F6)。

### 補足で上書き

- タグ剥がしの意味で `untagged_vlan` を書いている現場 (親 IF が外のタグ、サブ IF が内のタグ一枚になる運用) など、自動解釈と意図が逆のときは、補足 YAML の `netbox.subinterface_vlan_ids` で上書きする (P5):
  ```yaml
  netbox:
    subinterface_vlan_ids:
      - {target: {model: dcim.interface, pk: 2345}, vlan_id: 200}
  ```
- 対象は `{model: dcim.interface, pk: ...}` の形 (`meta.netbox.source_refs` と同じ形。P5)。
- 補足と `untagged_vlan` が食い違うときは**補足が勝つ**。報告に **transformed** (補足で上書きした旨) を出す。
- 名前 (`eth0.100` の `100`) からは推定しない (ADR-0011 D11)。

### `mode: tagged` + `tagged_vlans` 1 件の形

- NetBox の語彙により忠実なのはこちら (b-ecosystem-reviewer §1-1 の加算提案)。使う現場の実態は**未確認**。1.0 では `untagged_vlan` の形だけ読む。将来の 1.x で加算候補。

根拠: Pass A S7 の決定、Pass B の決定でこの形に、passb/summary §2 の 1、b-ecosystem-reviewer §1-1、b-network-tech-reviewer §9・F6、試し書き b3。

---

## D7. anycast gateway と FHRP

### anycast gateway (IP の `role: anycast`) の 5 条件

次の**すべて**を満たすとき `gateway_redundancy: [{mode: anycast_gateway}]` に写す。1 つでも欠けると写さず、下記の「写さなかったときの扱い」へ進む。

1. 同じアドレス (ホスト部) の IPAddress の行が 2 つ以上あり、**すべての行が `role: anycast`** (`vip` / `vrrp` / `hsrp` / `glbp` / `carp` / `secondary` / `loopback` が混じれば写さない。b-ecosystem-reviewer §1-2 の穴 2)。
2. どの行の IF も SVI (補足 YAML で `{vlan:}` に結んだもの) か routed の L3 IF (`{interface:}` / `{lag:}` / `{subinterface:}`) で、**`attaches_to` のない L3 IF (ループバック) を含まない** (穴 1、network-tech F2)。
3. すべての IF の `vrf` が同じ (別 VRF で同じ IP は VRF の分離で正常。穴 1)。
4. すべての IF が別の L1 ノードに属する (同一ノードの 2 IF で同じ IP は NetBox 側のモデリング誤り。network-tech F2 の 3)。
5. プレフィックス長が揃う (食い違えば **fatal**。NetBox は許すが mlndl の照合が CIDR 単位で、anycast の一致検査 ADR-0026 D6 がずれる。穴 3)。

写す先は mlndl の `gateway_redundancy` の `{mode: anycast_gateway}` 1 エントリで、ip は 5 を満たすので全 SVI で一致する (ADR-0022 の `anycast_mac` は書かない)。報告の語は **transformed** (`role: anycast` を anycast gateway に写した旨)。

### 写さなかったときの扱い

- **ループバック (条件 2 で外れた)** は dropped ではなく「**VTEP の共有アドレスの候補**」として報告 (transformed)。アダプターが `layer2.vteps` を自分で作ることはしない (推定になる)。補足 YAML の `layer2.vteps` に書いて橋渡しにする。
  - 典型例: EVPN BGW や Nexus vPC の共有 VTEP アドレス、anycast RP、anycast DNS。
- **他の条件で外れた**: dropped (報告に理由を出す)。

### FHRP (FHRPGroup + FHRPGroupAssignment)

- **IPv4 の VIP と IPv6 の VIP** は FHRPGroup では 1 レコードに両方入るが、mlndl では別エントリに**展開する**。IPv6 の VIP はリンクローカル (CLAUDE.md §MLNDL フォーマット概要の例に合う)。報告は **transformed**。
- `FHRPGroup.group_id` を mlndl の `group_id` に、`FHRPGroupAssignment.priority` を mlndl の `priority` に写す。
- `protocol`: `vrrp2` / `vrrp3` → mlndl の `vrrp` (版の区別は粒度に合わず落とす。transformed で版を報告)。`hsrp` → `hsrp`。`glbp` / `carp` / `clusterxl` / `other` は mlndl に対応がないので **dropped**。
- 認証 (`authentication_type` / `authentication_key`) と `preempt` (mlndl にあり NetBox にない) は **out_of_scope** (ADR-0022 の粒度に合わず)。

根拠: Pass A S8 の決定、Pass B の決定で 5 条件に、passb/summary §2 の 8・9、b-ecosystem-reviewer §1-2、b-network-tech-reviewer F1・F2、試し書き b4。

---

## D8. トンネル

### `ipsec-tunnel` → `ipsec_vti` の条件

次の**すべて**を満たすとき写す (そうでなければ **dropped**、報告に「policy-based IPsec の疑い」と出す。network-tech §5):

1. TunnelTermination の `termination` が Interface で、かつ `type: virtual`。
2. その Interface に IP が付いている。
3. `outside_ip` が、同じ機器の別の (物理または loopback の) L1 IF の IP として存在する。
4. 両端 (両方の TunnelTermination) が 1〜3 を満たす。
5. 片側だけが 1〜3 を満たし、反対側は `outside_ip` のみなら、トポロジー外として `destination_ip` に `outside_ip` を書く (ADR-0017 D5-1 と同じ)。

### 他の `encapsulation`

- `ip-ip` → mlndl の `ipip` (綴り変換、transformed)。
- `gre` → `gre` (そのまま)。GRE over IPsec (`encapsulation: gre` + `ipsec_profile` あり) は `gre` として写し、`ipsec_profile` は dropped (ADR-0022 の粒度に合わず暗号は書かない。network-tech §5)。
- `wireguard` → `wireguard` (そのまま)。
- `ipsec-transport` / `l2tp` / `openvpn` / `pptp` は mlndl にない。**dropped**。1.x 加算は別 ADR の候補。

### hub / spoke

- TunnelTermination の `role: hub` / `spoke` のトンネルは **dropped**。mlndl の `tunnel_interfaces` は 1 対 1 で、hub-spoke (mGRE/DMVPN) を 1 対 1 に展開すると設計意図と違う N 本のトンネルを作る (ADR-0011 D2)。

### L2VPN.identifier の重複 (D2 #35 の補足)

- NetBox は `L2VPN.identifier` に一意制約を付けない (b-network-tech F4、ecosystem の確認)。範囲内に同じ `identifier` の L2VPN が 2 件以上あれば **fatal** で止める。mlndl の VNI の一意性 (error) より前にアダプターが NetBox 側の原因として報告する方が、切り分けが明確になるため。

根拠: Pass A S8 (トンネル 5 条件)、Pass B F4・F6、passb/summary §2 の 10・11、b-network-tech-reviewer §5・F4、試し書き (合成データでは扱わなかった、Pass C の実装時に足す)。

---

## D9. サイトとラベル

### `labels.site` は slug (S11・ADR-0017 D1 の加筆)

- アダプターは NetBox の **`Site.slug`** を `labels.site` の値に書く。手書きのトポロジーは id 文法に合わせた短い名前を勧める。
- 同じトポロジーで slug と手書きの名前を混ぜると、同じサイトが別の枠に分かれる (ndl-viz のサイト枠)。これは利用者の責任で避ける。
- **slug では表示名 (`Tokyo DC`) が失われる**。ndl-viz が `labels.site` を枠の見出しにするので、slug は読みにくい。対策: `meta.netbox.sites: {<slug>: <name>}` を出して ndl-viz の表示に名前を補わせる (ADR-0031 D7 の `meta.netbox.*` の枠内。言語の変更は要らない。b-ecosystem-reviewer §1-5)。
- Django の `SlugField` は既定で `[-a-zA-Z0-9_]` を許すので (**未確認**: 原文は見ていない)、slug に大文字やアンダースコアが入りうる。mlndl の id 文法 (`^[a-z][a-z0-9]*(-[a-z0-9]+)*$`) に合わないときは、ADR-0002 D6 の正規化 (小文字化と `_` → `-`) を通してから `labels.site` に入れる。labels の**値**は自由文字列なので検査には当たらないが、下流ツールが id の一部に使うなら揃う。

### 他の軸

| 軸 | 値の元 | 備考 |
|---|---|---|
| `labels.tenant` | Tenant の `slug` | 既定で写す。slug なしなら ADR-0002 D6 で正規化 |
| `labels.cluster` | Cluster の `slug` | device が空の VM で主に使う (D11) |
| `labels.az` / `labels.env` / `labels.rack` 等 | Tag の `slug` または Custom Field の値 | 既定で写さない。アダプター設定で「このタグを `labels.az` に写す」を明示的に書いたときだけ写す (S2 の「CF 名はアダプター設定で」と同じ発想) |

- `labels.location` は作らない (D1 の note、location は mlndl の `labels` の推奨軸にない)。
- `labels` のキーが ADR-0002 D1 の ID 正規表現に合わないときは mlndl 側が warning を出す (CLAUDE.md §10)。アダプターは NetBox の slug をそのまま値にするが、キーは `labels.*` の推奨軸に揃えて書く。

根拠: Pass A S11・passa/summary §2 の S11、passb/summary §2 の 22、b-ecosystem-reviewer §1-5・§2 の 23、ADR-0017 D1 の加筆。

---

## D10. ケーブルと速度

### ケーブルの端

- NetBox の `Interface.connected_endpoints` または `/api/dcim/interfaces/{id}/trace/` で両端の Device の L1 IF をたどる (p0 §7)。パッチパネルは L1 リンクの端にしない (**ADR-0005 D3-2**)。経路に出た FrontPort / RearPort は dropped とし、通った盤の記録を `description` に残す:
  ```yaml
  description: "via PP-A1/1 (front) -> PP-A1/1 (rear) -> PP-B2/3 (rear) -> PP-B2/3 (front)"
  ```
  書式はアダプターが決めるが、下流ツールはパースしない (ADR-0017 D4 の思想と同じ)。
- 経路が**分岐** (`is_split`) か**不完全** (`connected_endpoints` が空) のときは L1 リンクを作らず報告 (dropped)。4.5 の PortMapping で解決する分岐 (1:1) は追う。1:1 でない分岐は dropped。
- `mark_connected: true` でケーブルがないときは L1 リンクを作らず報告 (dropped)。

### `link_speed`

- 両端の `Interface.speed` (Kbps) の **min** を採る (network-tech §5-5。低い方で律速)。
- 片側だけに `speed` があればそれを使う。どちらにもなければ **書かない** (`link_speed` を省く)。
- 書くときの書式は ADR-0021 の `<数値><単位>` (単位 K / M / G / T、10 進ビット毎秒)。正規形 (数値が 1〜1000 未満) にしてから書く。
- 両端の速度が食い違うときは報告に出す (transformed)。

### 回線 (Circuit) の速度

- CircuitTermination に `port_speed` / `upstream_speed` がある (単位は Kbps と思われるが**未確認**。passb §2 の 6、ecosystem の未確認)。
- 単位が確かめられてから `link_speed` の元にする。1.0 では**値そのままを `description` に残す** (transformed) にとどめ、`link_speed` には使わない安全側で始める。1.x で単位が確定したら、両端の min を `link_speed` に書く加算を入れる。

### Ethernet メディアコンバータ

- 両端 100G の間に 10G のメディアコンバータが物理に挟まるケースは NetBox に出てこない (b-network-tech §8)。`link_speed` が実速度とずれるが、これは mlndl の粒度の問題で、アダプターの責任ではない。

根拠: Pass A の network-tech §5、passb/summary §2 の 6、b-ecosystem-reviewer §3 の CircuitTermination の訂正、b-network-tech-reviewer §8、ADR-0005 D3-2、ADR-0017 D4、ADR-0021。

---

## D11. VirtualMachine

### `device` の有無での振り分け (S10)

| NetBox | mlndl | 既定 |
|---|---|---|
| VM に `device` あり | L1 ノード (`implementation: vm`・`attaches_to: <device>`・`labels.cluster`) + VMInterface | 写す |
| VM に `device` なし、`cluster` あり | L1 ノード (`implementation: vm`・`attaches_to` なし・`labels.cluster`) + VMInterface (線は引かない) | 写す (transformed で「ホスト未定」) |
| VM に `device` なし、`cluster` なし | — | **dropped** |

- ADR-0030 D10 の「VM の配置はある時点の配置」と `attaches_to` が任意であることから、情報を残す方を採る (S10)。
- vNIC (VMInterface) は書く。IP があれば L3 IF も書く (`attaches_to` なし)。vSwitch と仮想の線は補足 YAML (ADR-0030 の vSwitch 構成) で書いたときだけ引く。
- vNIC が孤立している状態は mlndl の validator に当たらない (b7 の実データで確認。passb/summary §1)。
- VMInterface の `untagged_vlan` / `tagged_vlans` は既定で写さない (vSwitch がないので VLAN のポートに入れる先がない)。補足で vSwitch を書いたときだけ VLAN のポートに入れる (ADR-0030)。

### Cluster

- `labels.cluster` の値は Cluster の `slug` (D9)。
- Cluster だけ埋めて `device` が空の状態が長期化する運用 (vMotion で動き続ける VM で元のホストに戻らない等) は、報告に「`device` を埋める運用を推奨」と出す。1.0 では報告にとどめる。

根拠: Pass A S10、Pass B の決定でこの形に、passb/summary §2 の 16、b-network-tech-reviewer §7、試し書き b7。

---

## Alternatives

### A1. 全フィールドを規範化する

- 却下。この ADR は informative で、NetBox のモデルの増減に合わせて育てる位置づけ。アダプターのテストで実例を追い、Pass C 後は mlndl-netbox のリポジトリで保守する (ADR-0031 Consequences)。

### A2. `label` を `name` に、`primary_ip` を推定で決める (passa の初期案)

- 却下。ADR-0011 D3 の「`name` は機器上の名前そのまま」と D11 の「名前で推定しない」に反する。`label` は物理ラベル、`primary_ip` は `assigned_object` が指す IF の L3 IF に一意に決まる (b-ecosystem-reviewer §3)。

### A3. anycast gateway を `role: anycast` だけで判定する (Pass A の初期案)

- 却下。ループバック (anycast DNS・vPC/EVPN BGW の共有 VTEP・anycast RP) に誤変換する。5 条件 (D7) で絞る (b-network-tech F2)。

### A4. MLAG のペアを VC に入れた現場をメンバー間直結で自動検出する

- 却下 (P4)。Junos VC・StackWise・VSF の VCP (正当なスタックケーブル) で誤検知する。補足 YAML の `netbox.vc_unfold` で明示に委ねる (b-network-tech §3 の訂正)。

### A5. VLAN id は常に `vlan-<vid>-<scope>` の形にする (network-tech 案 B)

- 却下。衝突がない現場で読みにくい id になる。衝突時のみ接尾辞 (C 案、S5 の決定)。既存 id を変えない非対称を許す (D4)。

### A6. 補足 YAML を全部 `{model, pk}` の専用形で書く (Pass A の dsl-designer 案 A)

- 却下。mlndl と同じ区画名で書く方が自然で、SVI バインディングとサブ IF のタグだけ専用形で済む (C 案、S1・P5)。

### A7. 対象 NetBox の版を広く約束する

- 却下。NetBox はマイナーごとに破壊的な変更がある (4.5 の PortMapping、4.0 と 4.5 の GraphQL)。nrx の先例に倣って「試験した版だけを約束」(P6)。

---

## Consequences

### 利点

- mlndl の言語の変更はゼロ (P1 の SVI 紐づけ忘れの info 化は ADR-0011 への別 PR として独立)。
- 危険な誤変換 (anycast loopback を gateway に、MLAG を VC に畳む、L2VPN.identifier 衝突、FHRP の IPv4/IPv6 の片方欠落) を D5・D7・D8 の条件で止める。
- 補足 YAML が「NetBox にない 6 つの情報」(SVI バインディング・サブ IF のタグ・VTEP・ES・anycast gateway・vSwitch) をすべて収める形で、アダプターは「読み」と「混ぜ」だけで済む。
- 報告の 5 語 (fatal / dropped / out_of_scope / transformed / inferred) で、利用者が何が起きたかを分けて見られる。

### 不利な点・付き合いながら使う点

- NetBox のデータが育つと VLAN id が変わる (D4 の `vlan-500` → `vlan-500-east-dc`)。下流ツールは id を覚えるのではなく `meta.netbox.source_refs` の `(model, pk)` で追いかける。
- `labels.site` が slug になるので、ndl-viz の枠の見出しが読みにくくなる (`east-dc` より `Tokyo DC` の方が分かりやすい)。`meta.netbox.sites: {<slug>: <name>}` で下流ツールが補う。
- 補足 YAML を書かないと SVI・VTEP・ES・vSwitch・anycast gateway が出ない。Pass B で「書きにくさ」は少なかったが (passb/README §書きにくかった点)、始めは手間に感じる。
- 「同名の IF だけ `-member<N>`」のため、物理 IF 名が機器の設定とそのまま一致しない現場 (大小違いの `mgmt0` / `Mgmt0` など) は NetBox のモデリング誤りの可能性があり、利用者が気付きにくい (b2-collide の気付き)。報告に `transformed` が出たときは NetBox 側の名前を見直す合図。

### 未確認のまま残るもの (アダプターの実装までに確かめる)

- Rack と Cluster が `slug` を持つか (D4)。
- VirtualChassis.name の一意性 (D5)。
- サブ IF に `mode: tagged` + `tagged_vlans` 1 件を使う現場の実態 (D6 の加算候補)。
- CircuitTermination の `port_speed` の単位 (D10、Kbps と思われるが未確認)。
- GraphQL の 4.3 以降のフィルターの差と深さの制限 (D2 #50 の取り出し層)。
- Django の `SlugField` が許す文字集合の原文 (D9)。

これらは `mlndl-netbox` のリポジトリを作ったとき (ADR-0031 Consequences) に、CI のフィクスチャと実データで埋める。

### 言語側に送る続きの判断 (別 ADR の候補)

- **ADR-0033 候補**: `ip_secondary` の 1.x 加算 (D2 #30 で dropped にしている secondary IP を 1.x で加算的に受けられるようにするか)。
- **ADR-0034 候補**: SVI 間の IP 重複の検査 (b4 の陰性 2 で何も出ない。passb §2 の 20、同じ VRF・同じ VLAN・冗長なしは error、同じ VRF で別 VLAN は warning、別 VRF は検査しない、の判断材料)。

いずれも 1.0 を遅らせず、1.x で加算する方向。
```

---

## 書いたときに迷った所 (短く)

1. **D の番号**: 指示の 11 項目 (D1〜D11) の割り振りは、Pass A/B の summary の D 番号とずれていた (summary では D1 = 語の衝突、D2 = 写像の表、D3 = IF 分類、D4 = VLAN id、D5 = VC、D6 = サブ IF、D7 = anycast/FHRP、D8 = トンネル、D9 = サイト、D10 = ケーブル、D11 = VM)。指示文を**唯一の正**として採用した。Pass B summary §6 の「D5 = VLAN id・D6 = VC」の並びと一致する。

2. **D2 の写像の表の粒度**: 50 行近くになったので小見出し (D2-1 Device・D2-2 Interface・D2-3 VLAN・D2-4 L3・D2-5 その他) で区切った。a-network-tech-reviewer の表 (47 行) と passa/summary §2 の表 (B1〜C4 + 計画になかったもの) を統合した。

3. **「写す」と「条件つき」の線引き**: 「条件つき」は条件次第で写す / 捨てるが分かれるもの (anycast gateway・トンネル・サブ IF)。単に `vrf` が必要とか `rd` が任意とかは「写す」に入れた。

4. **ADR-0031 への参照**: 補足 YAML の形 (`svi_bindings` / `subinterface_vlan_ids` / `vc_unfold` / `vc_rename`)・`meta.netbox.source_refs` の形・報告の 5 語の定義は ADR-0031 D6〜D10 の責務と判断し、この ADR では引用にとどめた。

5. **`vc_rename`**: P3 が `-member<N>` を既定にしたので、1.0 ではこの口は外した方が整合すると判断したが、D5 末尾で「補足 YAML で `netbox.vc_rename` を使って device_type 別に別の規則に差し替える口は 1.0 の後の加算候補」と加算候補として残した (passb §2 の S6 の rename 規則の扱い)。Pass B の example-author §2-6 の「どの機器で rename を発動させるか」の未決への対応。

6. **Alternative の `-fpc<N>`**: P3 で `-member<N>` に決まったので「fpc は Junos 語で、vc は数字の置き場所、member は中立」の背景を A4 (Alternatives) には書かず D5 の本文に入れた。Alternatives は P4・P5・D4・D7・D5・D6・P6 の覆された案に絞った。

7. **「未確認」の明示**: Pass B の b-ecosystem-reviewer が「未確認として残るもの」を 8 件挙げた。Consequences に「未確認のまま残るもの」の節を作り、該当する D の本文にも短く**未確認**と注記した。アダプター実装で埋める位置づけ。

8. **絶対パス・個人名**: 公開リポジトリの原則どおり、評価資料の参照はすべてリポジトリからの相対パス (例: `docs/decisions/evaluations/netbox-adapter/passb/summary.md`) にした。氏名・論文名・絶対パスは書いていない。
