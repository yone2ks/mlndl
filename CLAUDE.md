# mlndl プロジェクト

**設計の根拠**: `docs/decisions/` の ADR を参照（言語の設計決定とその経緯）

**利用者向けの文書**: `docs/README.ja.md`（考え方 `docs/concepts.ja.md`、言語リファレンス `docs/reference/`）。構文や検査を変えたら、この CLAUDE.md の要約とあわせて `docs/reference/` も直すこと

## エージェント運用ルール

**設計判断・仕様議論・ADR 作成・MLNDL の設計に関する質問には、必ず以下の 5 エージェントを並列起動してから統合回答を作ること。**

| エージェント | 役割 |
|---|---|
| `mlndl-spec-architect` | 仕様統合・ADR 判断 |
| `mlndl-linguist` | 命名・意味論評価 |
| `mlndl-dsl-designer` | DSL 構造・直交性 |
| `network-tech-reviewer` | ネットワーク技術的妥当性 |
| `mlndl-example-author` | YAML 試し書きによる実証 |

対象外（単独で回答してよい）: コーディング・ファイル操作・単純な質問・動作確認。

---

## このパッケージの位置づけ

MLNDL 原案 (NAIST, 2011) で提案した**マルチレイヤ NDL（MLNDL）** の現代的再実装。

- 原案での実装: C++ の処理系と、対話型の検索ツール
- 本パッケージ: Python / pydantic v2 で再実装した独立 pip パッケージ

### エコシステム内の役割

```
【ソース層】
  neteye / NetBox / 手書き YAML
       ↓（アダプター経由。NetBox は別リポジトリの mlndl-netbox。ADR-0031）
【mlndl】← このパッケージ（スキーマ・パーサー・バリデーター・エクスポーター）
       ↓
【利用層】
  ndl-viz（可視化）/ eve-lab-builder（EVE-NG デプロイ）
```

mlndl は EVE-NG を知らない。ndl-viz も NetBox も知らない。純粋な中間フォーマットライブラリ。アダプターは別リポジトリに置き、ソースのシステムの事情はそちらに閉じる。

---

## 重要な設計決定（議論で確定済み）

### 1. `attaches_to` — Supporting Relationship の統一フィールド

> **→ 詳細: [ADR-0001](docs/decisions/0001-attaches-to.md)**

RFC8345 の "supporting" 関係（下位層が上位層の物理基盤となる関係）を **`attaches_to` に統一**。

| レベル | 書き方 | 意味 | RFC8345 対応 |
|--------|--------|------|-------------|
| ノード | `attaches_to: eve-server`（文字列） | この VM はこのホスト上で動く | supporting-node |
| ノード | `attaches_to: {node: eve-server}` | 同上（オブジェクト形式）— プログラム生成時はこちらを推奨 | supporting-node |
| インターフェース | `attaches_to: {interface: leaf1-swp51}` | この論理 IF はこの物理ポート (L1 IF) で実現 | supporting-termination-point |
| L1 IF | `attaches_to: {interface: esxi-01-vmnic0}` | この L1 IF は別の L1 IF の上で実現（vSwitch のアップリンク、SR-IOV の VF。ADR-0030） | supporting-termination-point |
| LAG | `attaches_to: {lag: lag-border1-po1}` | routed LAG / LAG 上のサブ IF | supporting-termination-point |
| VLAN | `attaches_to: {vlan: vlan-100}` | SVI | supporting-termination-point |
| サブ IF | `attaches_to: {subinterface: subif-br1-eth0-10}` | サブ IF に載る L3 IF | supporting-termination-point |
| リンク（LAG） | `lag.members: [...]` | members が意味的に自然なのでそのまま | supporting-link |

pydantic での型定義: `attaches_to: str | AttachesTo`（文字列ならノードID糖衣構文、オブジェクトは `{node:}` / `{interface:}` / `{lag:}` / `{vlan:}` / `{subinterface:}` のいずれか 1 キー）

**キー名が参照先の種類を示す**（ADR-0001 D8、ラウンド4 Pass C）。`{interface:}` は L1 IF 専用。どのキーを書けるかはエンティティごとにスキーマで制限する:
L1 ノード / L1 IF は `node` / `interface`、`layer2.subinterfaces` は `interface` / `lag`、`layer3.interfaces` は `interface` / `lag` / `vlan` / `subinterface`。
旧形式 `{interface: <LAG / VLAN / サブ IF の id>}` は読み替えず、正しいキーを示す error（ADR-0025）。

BGP 等のセッション（`control_plane.routing_neighbors`）は `attaches_to` を持たない。通り道は `update_source` の L3 IF の `attaches_to` から導く
（ADR-0010 D7。`{link:}` キーは ADR-0010 で削除し、書くと移動先を示すエラーになる）。

旧形式（使わない）:
- `{layer: layer1, interface: swp51}` — `layer` フィールドは廃止（グローバル一意 ID なので不要）
- `supporting_interface`、`routing_adjacencies[].supporting`、`{link:}`（ADR-0010）

### 2. `implementation` フィールド

> **→ 詳細: [ADR-0004](docs/decisions/0004-implementation-role-matrix.md)**

`type: virtual` は廃止。Layer1 は物理トポロジーを表すレイヤーなので `virtual` は概念的に矛盾。

```yaml
implementation: vm          # 仮想マシン
implementation: physical    # 物理機器
implementation: container   # コンテナ
```

### 3. `ndl_version` — 必須フィールドと互換の約束

> **→ 詳細: [ADR-0027](docs/decisions/0027-compatibility-promise.md)**

- `ndl_version` は必須。引用符で囲んだ `"<メジャー>.<マイナー>"` の文字列。**この YAML を読むのに要る、最も古い mlndl のバージョン**を表す（書いたときのバージョンではない）
- 検査は `src/mlndl/version.py` の `check_ndl_version`。parser が pydantic に渡す前に呼ぶ（モデルの `check_version` は保険）。書かない・数で書いた・書式違反・メジャーが古いと `ValueError`、
  mlndl の `LANGUAGE_VERSION` より新しいと `UnsupportedVersionError`（`ValueError` のサブクラス）。新しいバージョンの YAML は、未知のキーの error より先にこの 1 本で止める
- パッケージの `メジャー.マイナー` は `LANGUAGE_VERSION` と同じにする（1.0 のリリースから）。エクスポーターの出力のルートに `meta: {ndl_version, mlndl_version}`
- **1.x で許す**: 任意のキー・値・コレクションを足す、型・値域を広げる、必須を任意に、検査を緩める、warning を足す（マイナーだけ。パッチではキーも warning も足さない）
- **2.0 が要る**: 改名・削除、必須にする、既定値・意味を変える、型を狭める、検査を強める。新しい error は 1.x で足したキー・値に付くものだけ。
  文書（ADR の本文・この CLAUDE.md の表・`validation.ja.md`）に error と書いてあったのに実装が見逃した誤りを直すのはバグの修正
- 規範: YAML、検査の結果と severity、公開の API（`__all__`）、CLI、エクスポーターの規範キー（`docs/exporter-cytoscape.md` の「規範」の列）。参考: 区画の中のモデルの属性と型、`derive.py`、メッセージの文面、`schema.json`
- 1.0 を出す前の破壊的な変更はこの約束の対象外（名前と型の直しは ADR-0028 で決める）

### 4. セキュリティ

- `yaml.SafeLoader` で読む（`safe_load` と同じ。`yaml.load()` に任意のローダーを渡さない）。同じマッピングでのキーの重複は error（PyYAML は黙って後勝ちにするので、ローダーで検出する）
- 入力サイズ上限: `MAX_TOPOLOGY_BYTES = 1 * 1024 * 1024`（1MB）

### 5. `layer1.nodes.role` 語彙

> **→ 詳細: [ADR-0003](docs/decisions/0003-role-vocabulary.md)** (Pass C2 — ラウンド1.5 再設計後)

`role` は **注釈側構成子** (ADR-0005 D4 で 4 軸全 No と判定)。mlndl コアは値域チェックを行わない。

```yaml
role: spine        # 自由文字列。構文制約なし。未指定でも valid
```

**推奨語彙 (informative)**: `docs/role-vocabulary.md` を参照。以下の 10 語が推奨値として定義されており、ndl-viz の既定スタイルが適用される:

```
spine | leaf | core | border | server | firewall | load-balancer | hypervisor | management | vswitch
```

推奨値以外の `role` 値 (例: `tap-aggregator`, `dpu-offload`) も valid。mlndl は warning を出さない。

**唯一の例外**: `implementation: container` + `role: hypervisor` の組み合わせは **error** (ADR-0004 D-1、normative token)。

ID 命名規則も参照: [ADR-0002](docs/decisions/0002-id-naming-convention.md)

---

### 6. `lag` は機器 1 台、複数の機器の冗長は `ethernet_segments`

> **→ 詳細: [ADR-0023](docs/decisions/0023-per-device-lag-and-ethernet-segments.md) / 粒度: [ADR-0022](docs/decisions/0022-diagram-granularity.md)**

MLAG / vPC / MC-LAG / ESI-LAG でも、実機の LAG は機器ごとにある。`layer1.lags` は常に**機器 1 台の LAG**（`type` はなくした。`name` は機器上の名前）。
複数の機器の LAG（か L1 IF）を相手から 1 本に見せる関係は **`layer1.ethernet_segments`**（RFC 7432 の Ethernet Segment。推奨プレフィックス `es-`）で束ねる。方式名は書かない。

```yaml
lags:
  - {id: lag-leaf1-peer,    node: leaf1, name: peerlink, members: [leaf1-swp49, leaf1-swp50]}   # ピアリンクは普通の LAG
  - {id: lag-leaf2-peer,    node: leaf2, name: peerlink, members: [leaf2-swp49, leaf2-swp50]}
  - {id: lag-leaf1-server1, node: leaf1, name: bond1, members: [leaf1-swp1], lacp: {mode: active}}
  - {id: lag-leaf2-server1, node: leaf2, name: bond1, members: [leaf2-swp1], lacp: {mode: active}}
ethernet_segments:
  - id: es-server1                                                  # MLAG / vPC / ESI-LAG (all-active)
    members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]   # 2 つ以上、機器はすべて別
  - id: es-fw1                                                      # ESI の single-active。CE は LAG を組まない
    members: [{interface: leaf3-xe-0-0-4}, {interface: leaf4-xe-0-0-4}]   # 脚は {lag:} か {interface:}
    redundancy_mode: single_active                                  # 任意。既定値なし (書かなければ「書いていない」)
```

- スタック / VSS / Virtual Chassis / IRF は 1 つの L1 ノード + 1 つの LAG。ES は書かない
- **ピアリンクは構文に書かない**（2 台をつなぐ普通の LAG。`link_role: peer-link` は注釈で、検査に使わない。ADR-0020 と同じ理由）
- **書かない**（ADR-0022 の粒度）: ESI の値・LACP system-id・domain_id・vPC 番号 / clag-id・どの脚が転送するか（DF）
- `{ethernet_segment:}` を受けるのは VLAN のポートと bridge のポートだけ。L3 IF・サブ IF は機器ごとの LAG を `{lag:}` で指す（`attaches_to` のキーは増やさない）
- MLAG か EVPN multihoming かは構文で区別しない。上位ツールが `device_type` から導く

廃止フィールド（書くと移動先を示す error）: `type: lacp` / `type: mlag`、`nodes`、`peer_link`、`peer_link_interface`、`domain_id`、`system_mac`、`client_lag`。
さらに古い `port_channels`、`mlag`（トップレベルキー）も使わない

### 7. 名前と型の規則（1.0 の前に直した）

> **→ 詳細: [ADR-0028](docs/decisions/0028-names-and-types.md)**

- **名前**: id を持つエントリの一覧は複数形（`lags` / `vxlans`。旧 `lag` / `vxlan` は移動先を示す error）、1 つを指す参照キーは単数形（`{lag:}`・`l3vni:`）。
  例外は `gateway_redundancy`（id を持たないリスト）。列挙の値は下線区切り（IS-IS の `level_1` / `level_2` / `level_all`。旧 `level-*` は error）
- **空のリスト**: 要素なしでは成り立たないリストは型で 1 つ以上・必須（LAG の `members`、bridge の `ports`、L2VNI の `vteps`、BGP のセッションの `address_families`。ES の `members` は 2 つ以上）。
  `address_families` の既定値を `[ipv4_unicast]` にしない。空を許すのは、空に意味があるもの（VLAN のポート、`gateway_redundancy`）と、エントリを先に宣言するもの（インスタンスの `nodes`、各層の一覧）
- **LAG の束ね方**: `lacp` は `{mode}` だけ（`active` / `passive` / `static`。書くなら `mode` は必須）。旧 `on`（YAML が `true` と読む）は `static` を示す error。`min_links` は LAG の直下（LACP と独立に効く。旧 `lacp.min_links` は error）
- **既定値**: LACP と BFD のタイマーには言語として既定値を定めない（書かなければ「書いていない」）。`False` の既定値（`native` / `route_reflector_client` / セッションの `bfd`）と「`vrf` を書かない = default VRF」は 1.0 で固めた
- **値域**: `local_as` 1〜4294967295、`vni` 1〜16777215、BFD の `min_tx` / `min_rx` 1 以上（ms）・`multiplier` 1〜255、`min_links` 1 以上、トンネルの `mtu` 68〜65535。予約の値は error にしない
- **メッセージ**: 型に `Field(min_length=...)` を書いて `schema.json` に `minItems` を出し、文は `mode="before"` のバリデーターで案内の文にする。旧名の検査は `L1Layer` / `L2Layer` の `model_validator(mode="before")`（`extra="forbid"` の error と重ならない）

### 8. device_type は抽象キー

EVE-NG 固有情報（template/cpu/ram）は mlndl に書かない。

```yaml
# mlndl YAML 内
- id: spine1
  device_type: cumulus_linux   # 抽象キー

# eve-lab-builder/config/device_mapping.yaml で変換
cumulus_linux:
  template: cumulus-vx
  cpu: 2
  ram: 2048
```

機器ごとに変える値（1 台だけ RAM を増やす・別のイメージを試す）も、下流のツールの設定で機器の id を引いて書く。mlndl の機器の `overrides` はなくした（[ADR-0024](docs/decisions/0024-remove-node-overrides.md)。書くと error）。ツール向けの汎用の欄は 1.x では足さない

### 9. 仮想化環境の L1 表現 — vSwitch はホストごとの L1 の機器

> **→ 詳細: [ADR-0030](docs/decisions/0030-vswitch-as-node.md)**（ADR-0005 D1 の「物理構成図」の定義を直した。drafts/0007 を置き換え）

L1 は「箱・ポート・2 点を結ぶ線」の層で、物理に限らない。「物理構成図」の語は残し、定義だけ直した。

```yaml
- {id: esxi-01, role: hypervisor, implementation: physical}
- {id: vsw-esxi01-prod, role: vswitch, attaches_to: esxi-01}             # implementation / device_type は書かない
- {id: vfw-a1, role: firewall, implementation: vm, attaches_to: esxi-01}
# interfaces
- {id: esxi-01-vmnic0, node: esxi-01, name: vmnic0}                      # 物理 NIC はホストのもの。ToR とケーブルで結ぶ
- {id: vsw-esxi01-prod-uplink0, node: vsw-esxi01-prod, name: uplink0, attaches_to: {interface: esxi-01-vmnic0}}   # vmnic とは線で結ばない
- {id: port-vfw-a1-port1, node: vsw-esxi01-prod, name: vfw-a1.port1}     # vSwitch のポート。id にホスト名を入れない (D10)
- {id: vfw-a1-port1, node: vfw-a1, name: port1}                          # vNIC。ポートと仮想の線 (L1 リンク) で結ぶ
```

- **機器にするもの**（D2）: ホストの上に同じ種類を複数作れ、L1 IF が専属で属する転送の実体（vSS / vDS のホストのインスタンス、Hyper-V の vSwitch・SET、Linux bridge、OVS の bridge。アップリンクのない内部用も）。物理スイッチの VLAN-aware bridge は機器にしない
- vDS は 1 つの箱にしない（転送はホストごと。`dvswitch` は推奨しない語彙のまま）。vDS の LAG は vSwitch の LAG
- **vNIC・vmk・veth** は vSwitch のポートと線で結ぶ。ホストの管理 IP はホストの L1 IF（vmk0 / mgmt0）を線で結び、その L1 IF に L3 IF を載せる（`{vlan:}` にしない）
- **SR-IOV の VF・macvtap** はホストの L1 IF にして PF に `{interface:}` で載せ、vNIC と線で結ぶ（vSwitch を通らない）
- **VLAN のポート**は vSwitch のポートとアップリンク（の LAG）・VF。vNIC とホストは書かない
- **検査**（D6、error）: (1) L1 IF は L1 リンク 1 本の端だけ (2) 載る先は自分の機器かホストの L1 IF (3) 1 つの L1 IF の上に別の機器の IF は 1 つまで（同じ機器の VF はいくつでも） (4) ホストに載る機器の線は同じホストの中だけ (5) 別の機器の IF に載る L1 IF は線の端にならない
- **導出**（D5）: `derive.l1_node_hosts` / `l1_interface_supports` / `vm_egress_paths`（VM が vSwitch・アップリンク・vmnic・ToR のどこから出るか）。VLAN の端点は VM の IP まで届く
- **エクスポーター**（D9）: ノードの規範キー `attached_interfaces`（アップリンク・VF・macvtap と載る先）
- **書かない**（D7）: 仮想の線の `link_speed`、MAC・MTU、LACP 以外のチーミング方式、どのアップリンクが転送するか、port group の名前（VLAN の `name`）、DRS / HA の配置の決まり
- **VM の配置はある時点の配置**（D10）: vMotion を追いかけない。手で書くなら設計どおり、ツールで作るならその時点。VM 向けのポートの id は `port-<vNIC の id>` にしてホスト名を入れない（移すときに直すのは `attaches_to` とポートの `node` だけ）。クラスタはホストに `labels: {cluster: ...}`

---

### 10. `labels` — 多軸分類（注釈側構成子）

> **→ 詳細: [ADR-0009](docs/decisions/0009-membership-orthogonality.md) / 推奨軸名: [docs/label-vocabulary.md](docs/label-vocabulary.md)**

ノードが**同時に複数の直交した軸に所属する**ことを表す key-value マップ。**実装済み**（`layer1.nodes` だけ）。

```yaml
- id: leaf1
  role: leaf
  attaches_to: esxi-01       # Realization  — どこで動くか（物理基盤）
  parent: pod-tokyo          # Containment  — どこに属するか（論理階層・未実装。docs/decisions/deferred.md）
  labels:                    # Classification — どんな属性か（多軸）
    az: ap-northeast-1a
    tenant: acme
    env: prod
```

**三構成子の直交性**（ADR-0009 D1）:

| 構成子 | 意味論 | 多重性 | 値 | 判定基準 |
|--------|--------|--------|-----|---------|
| `attaches_to` | Realization（RFC8345 supporting） | 単一 | ID 参照 | これを外すと**動作が止まる** |
| `parent` | Containment（論理階層） | 単一、連鎖でネスト | ID 参照 | 外しても動くが**分類から外れる** |
| `labels` | Classification（多軸分類） | 多重（map） | **自由文字列・非参照** | 参照ではない属性 |

**`labels` の性質**:

- キーもバリューも**自由文字列**。コアは値域・キー域チェックを一切しない（`role` と同じ注釈側）
- 値の型は `str` のみ。`labels: {vlan: 100}` は error
- 未指定（`None`）でも valid
- **値は参照ではない** — `labels: {pod: pod-tokyo}` は `pod-tokyo` というノードを指していない。
  属性を持つ箱に所属させたい場合は `parent:` を使う
- キーは ADR-0002 D1 の ID 正規表現への準拠を推奨（表記揺れ防止）。違反は **warning**
  （`validate_all()` / CLI で表示。`validate()` の戻り値には含まれない）

**予約語**（ADR-0002 追記）: bare `label` / `tag` はフィールド名として使用禁止。
MPLS は `mpls_label` / `label_stack`、802.1Q は `vlan_id`（実装済み）、Q-in-Q は `stag_vlan_id` / `ctag_vlan_id`。

**未解決**: `labels` は障害軸（`az`/`pod`/`rack`）と管理軸（`tenant`/`env`）をフラットに混在させるため、
将来の `blast_radius` クエリが軸の性質を区別できない。当面は `docs/label-vocabulary.md` の分類を
informative な指針とし、必要が明確になった時点で構造化構成子に昇格させる（加算的変更）。

### 11. サイト・事業者網・回線情報（構文は足さない）

> **→ 詳細: [ADR-0017](docs/decisions/0017-sites-and-wan.md)**

- **サイト**は `labels: {site: tokyo}`（値はサイトの名前そのまま。`site-tokyo` としない）。規約で、書かなくても valid。サイト間のリンクは両端の `site` の違いから取り出す。NetBox のアダプターを通すと値は Site の slug（`tokyo-dc`）になる。同じトポロジーで slug と手書きの名前を混ぜない（同じサイトが別の枠に分かれる。ADR-0017 D1 の追記）
- **2 点間の回線**（専用線・L2 専用線・ダークファイバ・波長）は `L1Link`。**事業者網への接続**（IP-VPN・広域イーサ・インターネット・閉域接続）は
  `role: provider-network` の箱ノード + 拠点から箱への `L1Link`。サービスの種類は `role` で分けず箱の `name` に書く。箱は L3 IF を持たない（規約。検査しない）
- **回線 ID・契約帯域・事業者名**は `description` に書く。書式は決めず、ツールはパースしない。`labels` には書かない。`link_role` に `wan` などの推奨値は足さない
- **パッチパネル・中継盤**は書かない（ADR-0005 D3-2。2026-11-30）。`L1Link` は端の機器の L1 IF どうしの 1 本で書き、経由する盤は `description` に書く。
  盤の前面 / 背面の対応・盤の位置・配線の経路は DCIM（NetBox のケーブルと `trace()` など）が管理する。パネルを機器として書くと、L1 IF の対向を 1 ホップたどる導出（VLAN の端点・セッションの通り道・ES の脚の検査）がパネルで止まる
- **事業者の機器**（PE・クラウドのルーター）との BGP は、相手をトポロジー外 `{address, local_as}` で書く
- **広域イーサ越しに自社の機器どうしが張る BGP** は、当面は片側をトポロジー外として書く（両端 `node` は ADR-0010 D7 で error）。
  3 拠点以上の広域イーサの OSPF / IS-IS は範囲外。構文は次の ADR で決める
- **→ ADR-0018 で決着**: 箱の中の L2 の転送は `layer2.bridges`（`ports` は箱のポートだけ）に書き、両端 `node` で書く。トンネルの上のセッションは `update_source` / OSPF の `interface` にトンネル IF を書く


### 12. オーバーレイのドメイン — EVPN Multi-Site のトンネルの範囲

> **→ 詳細: [ADR-0029](docs/decisions/0029-overlay-domains.md)**

- オーバーレイのドメイン = 中でフルメッシュに VXLAN のトンネルを張る VTEP の集合。1 つの VTEP は 1 つのドメイン。DCI も 1 つのドメイン
- 構文は `layer2.overlay_domains: [{id, name?, description?}]`（推奨プレフィックス `od-`）と VTEP の `overlay_domain:`。ドメインは VTEP を並べない（VTEP が単数で指す）
- 任意。どの VTEP にも書かなければ全 VTEP が 1 つの暗黙のドメイン（今までどおりのフルメッシュ）。書くなら全 VTEP に（混在は error）
- トンネルの対 = 同じ L2VNI に参加し、同じドメインに属する VTEP どうし。L3VNI は同じ VRF の L2VNI の和集合。L2VNI / L3VNI のスキーマは変えない
- BGW は書かない。2 つ以上のドメインに VTEP を持つ機器として導く。BGW はサイトの中向けの VTEP と Multi-Site の VIP を別のエントリで書く（ADR-0014 D6）
- `labels.site` とは別の軸（stretched fabric では 2 拠点が 1 ドメイン）。`role: border-gateway` は informative で validator は読まない
- 範囲外: 1 本のループバックで 2 つのドメイン、hub-and-spoke の DCI、VNI stitching、RT の付け替え、BUM の方式、多対多

### 13. NetBox からの連携 — 別リポジトリのアダプター

> **→ 詳細: [ADR-0031](docs/decisions/0031-netbox-adapter-contract.md)（契約・規範）/ [ADR-0032](docs/decisions/0032-netbox-mapping.md)（写像・informative）**

- アダプターは別の pip パッケージ `mlndl-netbox`（別リポジトリ）。NetBox → mlndl の片方向。mlndl のソースに NetBox を持ち込まない
- `transform(IR, 補足, 設定) -> (トポロジー, 報告)` の純粋関数。IR は `mlndl-netbox-ir/1`（REST で取り出し、ケーブルの経路は取り出しで畳む）
- 報告は mlndl の severity と別の 5 語: `fatal`（止める）/ `dropped`（捨てて報告）/ `out_of_scope`（範囲外。件数だけ）/ `transformed`（書き換えた。既定で出す）/ `inferred`（推定。1.0 では使わない）
- NetBox の出どころは `meta.netbox.source_refs`（`{<mlndl の id>: [{model, pk}]}`）と `meta.netbox.sites`（slug → 表示名）。`meta` の未知のキーなので言語は変えない
- 補足 YAML: mlndl と同じ区画名で書く口（id ごとの全置換。VTEP・ES・vSwitch など）と `netbox:` 区画（`svi_bindings`・`subinterface_vlan_ids`・`vc_unfold`・`device_names`。名前のない Device に名前を与える。NetBox の名前は上書きしない）
- 写像の主な規則: VLAN の id は `vlan-<vid>`、衝突したときだけ Group / Site の slug を末尾に付ける。VC は 1 台に畳み、同じ名前の IF だけ `<name>-member<vc_position>`。名前から SVI やタグを推し量らない
- 言語の変更は 1 件（SVI の紐づけ忘れを info に）。secondary IP は ADR-0033、L3 IF の IP の重複の検査は ADR-0034 の候補（`deferred.md`）

---

## MLNDL フォーマット概要

各キーの正確な定義は `docs/reference/` にある。ここは設計の判断に使う要約。

```yaml
ndl_version: "1.0"    # 必須

meta:
  name: dc-spine-leaf-lab
  network_types: [l1-physical, l2-network, l3-unicast]

layer1:
  nodes:
    - id: spine1
      name: Spine-1
      implementation: vm
      attaches_to: eve-server    # 文字列 = ノードID（糖衣構文）
      role: spine                # 自由文字列 (推奨値: docs/role-vocabulary.md 参照)
      device_type: cumulus_linux
      labels:                    # 任意: 多軸分類（ADR-0009）。キー・値とも自由文字列
        site: tokyo              # サイト（ADR-0017）。図のサイトの枠になる
        az: ap-northeast-1a
        tenant: acme
      # overrides はなくした（ADR-0024）。CPU / RAM 等は下流のツールの設定で機器の id を引いて書く

  interfaces:
    - id: spine1-swp1
      node: spine1
      name: swp1

  links:
    - id: link-spine1-leaf1
      endpoints: [spine1-swp1, leaf1-swp51]   # 順序非依存（ADR-0006: 物理リンクは無向）
      link_speed: 10G            # <数値><K|M|G|T>（10 進のビット毎秒。bps は付けない。ADR-0021）
      link_role: underlay        # 自由文字列。推奨: underlay/access/trunk/peer-link/management/uplink

  lags:                            # ADR-0023。常に機器 1 台の LAG（type はない）。旧名 lag は error（ADR-0028）
    - id: lag-leaf1-bond0
      node: leaf1
      name: bond0                  # 機器上の名前（参照ではない）
      members: [leaf1-swp1, leaf1-swp2]   # 1 つ以上
      lacp: {mode: active}         # active / passive / static（LACP を使わない）。書かなければ「書いていない」（ADR-0028 D4）
      min_links: 1                 # LAG の直下（LACP と独立）。既定値なし
    - {id: lag-leaf1-server1, node: leaf1, name: bond3, members: [leaf1-swp3]}
    - {id: lag-leaf2-server1, node: leaf2, name: bond3, members: [leaf2-swp3]}

  ethernet_segments:               # ADR-0023。複数の機器の脚を相手から 1 本に見せる（MLAG / vPC / MC-LAG / ESI-LAG）
    - id: es-server1               # 推奨プレフィックス es-
      members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]   # {lag:} か {interface:}。2 つ以上、機器はすべて別
      # redundancy_mode: single_active   # 任意（all_active / single_active）。既定値なし
      # ピアリンク・domain_id・system MAC・ESI の値・vPC 番号は書かない（ADR-0022）

layer2:
  vlans:
    - id: vlan-100              # ADR-0002: vlan-<N> 形式
      vlan_id: 100
      trunk_ports:               # {interface:} / {lag:} / {ethernet_segment:}（ADR-0013・ADR-0023）。機器上の名前ではない
        - {ethernet_segment: es-server1}   # 1 行で脚の全機器に効く
        - {lag: lag-leaf1-bond0}           # LAG はメンバーでなく LAG を指す
        - {interface: leaf1-swp4}          # node は書かない（参照先から導出。ADR-0005 D6）
      access_ports:
        - {interface: server1-eth0}

  bridges:                       # ADR-0018。番号を持たない L2 セグメント（事業者網の箱の中の転送）
    - id: bridge-wideether       # 推奨プレフィックス bridge-。回線 ID は id に埋めず name / description に
      name: WE-220
      ports:                     # 転送する側（箱）のポートだけ。{interface:} か {lag:}。拠点のルーターのポートは書かない
        - {interface: net-wideether-tokyo}
        - {interface: net-wideether-osaka}
      # 方式名（E-LINE / VPLS 等）は書かない。bridge を書かない箱は L2 で透過しない

  # overlay_domains:             # ADR-0029。任意。EVPN Multi-Site のトンネルの範囲（中でフルメッシュに張る VTEP の集合）
  #   - {id: od-east}             # 推奨プレフィックス od-。VTEP が overlay_domain: で指す。書くなら全 VTEP に

  vteps:                         # ADR-0014。VXLAN のトンネル端点。方式名（anycast 等）は構文に出さない
    - id: vtep-leaf1-leaf2       # 推奨プレフィックス vtep-
      sources: [leaf1-lo, leaf2-lo]   # この VTEP を終端するノードの L3 IF（ループバック）。node は書かない
      address: 10.0.100.12/32    # VTEP のアドレス（IPv6 は address_v6）。複数ノードで共有するときは必須
    - id: vtep-border1
      sources: [border1-lo]      # sources が 1 つなら address は省略でき、その L3 IF の ip になる

  vxlans:                        # 旧名 vxlan は error（ADR-0028）
    - id: vni-10100             # ADR-0002: vni-<N> 形式
      type: l2vni                # l2vni / l3vni を明示
      vni: 10100
      vlans: [vlan-100]          # この VNI に載る VLAN。機器によって番号が違えば番号ごとの VLAN を並べる（ADR-0026）
      vteps: [vtep-leaf1-leaf2, vtep-border1]   # 参加ノードは VTEP から導出（旧 vtep_source / members は移動先を示す error。ADR-0025）
    - id: vni-10900
      type: l3vni                # Symmetric IRB 用 L3VNI（必須）
      vni: 10900
      vrf: vrf-tenant-a
      irb_mode: symmetric

  subinterfaces:                 # ADR-0012。L3 の routed サブ IF（router-on-a-stick 等）
    - id: subif-border1-swp5-200 # 推奨プレフィックス subif-
      attaches_to: {interface: border1-swp5}   # 基盤: {interface: <L1 IF>} か {lag: <LAG>}
      vlan_id: 200               # このリンク上の 802.1Q タグ番号（layer2.vlans への参照ではない）
      name: swp5.200             # 機器上の名前
      # node は持たない（基盤から導出。ADR-0005 D6）。ip / vrf は layer3.interfaces 側に書く

layer3:
  vrfs:
    - id: vrf-tenant-a
      rd: "65001:100"
      l3vni: vni-10900           # VRF ↔ L3VNI バインディング
      route_targets:
        import: ["65001:100"]
        export: ["65001:100"]

  interfaces:
    - id: leaf1-swp51-l3
      node: leaf1                # 必須（ノードごとに別の IP を持つ。ADR-0005 D6）
      name: swp51                # 機器上の名前（参照ではない。ADR-0011 D3）
      ip: 10.1.0.1/31            # IPv4 専用（ADR-0011 D5）
      ipv6: 2001:db8:1::1/127    # IPv6 は別フィールド。いずれも単数
      vrf: vrf-default
      attaches_to:               # 唯一の参照手段。キーが参照先の種類を示す（ADR-0001 D8）
        interface: leaf1-swp51  # {interface:} は L1 IF 専用

    - id: leaf1-vlan-100         # SVI: attaches_to: {vlan: <VLAN id>}（短縮形 interface: vlan-N は廃止）
      node: leaf1
      name: Vlan100
      attaches_to: {vlan: vlan-100}
      ip: 192.168.100.1/24      # anycast 構成では全 leaf で同一 IP（validator が照合する）
      vrf: vrf-tenant-a
      gateway_redundancy:        # ADR-0011 D4（旧 fhrp）。mode で分岐する Tagged Union
        - {mode: anycast_gateway}       # anycast_mac は書かない（MAC は構成図の粒度ではない。ADR-0022）
        # VRRP の場合（IPv4 と IPv6 は別エントリ。IPv6 の VIP はリンクローカル）:
        # - {mode: vrrp, group_id: 100, vip: 192.168.100.254, priority: 110}
        # - {mode: vrrp, group_id: 100, vip: "fe80::1", priority: 110}

    - id: border1-po1            # routed LAG
      node: border1
      name: Port-channel1
      attaches_to: {lag: lag-border1-po1}
      ip: 10.250.0.1/31

    - id: border1-swp5-200       # サブ IF に載る L3
      node: border1
      name: swp5.200
      attaches_to: {subinterface: subif-border1-swp5-200}
      ip: 10.200.0.1/30
      vrf: vrf-default

    - id: leaf1-lo               # ループバックは attaches_to を持たない
      node: leaf1
      name: lo
      ip: 10.0.0.1/32
    - {id: leaf2-lo, node: leaf2, name: lo, ip: 10.0.0.2/32}
    - {id: border1-lo, node: border1, name: lo, ip: 10.0.0.21/32}   # vtep-border1 のアドレスになる

  tunnel_interfaces:             # ADR-0011 D6。source / destination を自分で持つ（tunnel_links はない）
    - id: tunnel-border1-dc2
      node: border1
      type: gre                  # gre / ipip / ipsec_vti / wireguard
      source: border1-wan        # layer3.interfaces[].id（同じ node のもの）
      destination_interface: dc2-border1-wan   # トポロジー外なら destination_ip（どちらか一方）
      ip: 172.31.0.1/30
      vrf: vrf-tenant-a          # トンネル IF が属する VRF（overlay 側）
      transport_vrf: vrf-default # 外側パケットが流れる VRF
      mtu: 1476

control_plane:                   # ADR-0010。書かなくてもよい（データプレーンだけの記述も valid）
  bgp:                           # 1 エントリ = 1 つの VRF の BGP インスタンス（全ノード分）
    - id: bgp-default            # vrf 省略 = default VRF
      nodes:
        - {node: spine1, local_as: 65000}
        - {node: leaf1,  local_as: 65001}
    - id: bgp-tenant-a           # VRF-lite 等はテナントの VRF ごとのインスタンスに
      vrf: vrf-tenant-a
      nodes: [{node: border1, local_as: 65021}]

  bfd:                           # タイマー。BFD を張るかはセッションの bfd で決める
    - {id: bfd-global, min_tx: 300, min_rx: 300, multiplier: 3, nodes: [spine1, leaf1]}   # ms。タイマーは任意で既定値なし（ADR-0028）

  routing_neighbors:             # 1 エントリ = 1 セッション（BGP / OSPF / IS-IS）
    - id: bgp-peer-spine1-leaf1  # ADR-0002: bgp-peer-* 形式
      type: bgp
      instance: bgp-default      # BGP のエントリが 1 つなら省略できる
      from: {node: spine1, update_source: spine1-swp1-l3}   # update_source は必須（L3 IF の id）
      to:   {node: leaf1,  update_source: leaf1-swp51-l3}
      address_families: [ipv4_unicast]   # 必須、1 つ以上（ADR-0028）。1 本で複数運べる（[ipv4_unicast, l2vpn_evpn]）
      bfd: true
      # attaches_to は書かない。通り道は update_source の L3 IF から導く（直結の /31 → link-spine1-leaf1）
    - id: bgp-peer-spine1-leaf1-overlay   # 同じ組の 2 本目は用途の語を末尾に
      type: bgp
      from: {node: spine1, update_source: spine1-lo}   # ループバックどうし = multihop
      to:   {node: leaf1,  update_source: leaf1-lo}
      address_families: [l2vpn_evpn]
    - id: bgp-peer-border1-isp
      type: bgp
      instance: bgp-default
      from: {node: border1, update_source: border1-lo}
      to: {address: 203.0.113.1, local_as: 64500}       # トポロジー外の相手は address + local_as
      address_families: [ipv4_unicast]
    - id: bgp-peer-border1-dc2-gre
      type: bgp
      from: {node: border1, update_source: tunnel-border1-dc2}   # トンネル IF も書ける（ADR-0018 D3。OSPF の interface も同じ）
      to:   {node: dc2-border1, update_source: tunnel-dc2-border1}
      address_families: [ipv4_unicast]
      # 通り道は対になるトンネル {tunnel: [from, to]}。箱をはさむ両端が同じ bridge に届けば {bridge: <id>}（ADR-0018 D2）
    # unnumbered: update_source が ip も ipv6 も持たない L3 IF を指す（ADR-0010 D4）
    # RR: クライアント側の端点に route_reflector_client: true（iBGP のみ）
    # eBGP / iBGP は両端の local_as から導く。underlay / overlay は書かず AF と VRF から導く（ADR-0010 D6）
```

---

## ディレクトリ構造

```
mlndl/
├── src/
│   └── mlndl/
│       ├── __init__.py
│       ├── schema/
│       │   ├── layer1.py       # L1Node, L1Interface, L1Link, Lag, EthernetSegment
│       │   ├── layer2.py       # VLAN, Bridge, OverlayDomain, Vtep, VxLAN (l2vni/l3vni), Subinterface
│       │   ├── layer3.py       # VRF, L3Interface, GatewayRedundancy, TunnelInterface
│       │   ├── control_plane.py # BGP / OSPF / IS-IS のインスタンス、BFD、routing_neighbors（ADR-0010）
│       │   ├── refs.py         # Ref（参照先の宣言。ADR-0015）
│       │   └── topology.py     # MLNDLTopology（ルートモデル。index() / resolve()）
│       ├── index.py            # IdIndex（id → エンティティの索引）
│       ├── derive.py           # 参照をたどって求める関係（VM の載るホスト・L1 IF の載る先・VM の出口の経路 ADR-0030、L2VNI の機器ごとの VLAN ADR-0026、オーバーレイのドメインとトンネルの対・BGW ADR-0029、Ethernet Segment の脚 ADR-0023、VLAN の端点 ADR-0013 D7、BGP セッションの両端・AS・通り道 ADR-0010、bridge / トンネル・OSPF / IS-IS の通り道 ADR-0018）
│       ├── parser.py           # yaml.safe_load + 1MB 制限 + ndl_version の検査（pydantic の前）
│       ├── version.py          # LANGUAGE_VERSION / __version__ / UnsupportedVersionError（ADR-0027）
│       ├── validator.py        # 整合性チェック
│       └── exporter/
│           ├── yaml.py
│           ├── cytoscape.py    # ndl-viz 向け Cytoscape.js JSON
│           └── rfc8345.py      # 未実装（ADR-0001 D7 の予定）
├── tests/
│   └── fixtures/
│       ├── valid_l1_simple.yaml
│       └── invalid_missing_node.yaml
├── pyproject.toml
└── CLAUDE.md                   # このファイル
```

---

## バリデーション項目（validator.py）

**構文を足すとき**（ADR-0015）: 別のエンティティの id を指すフィールドには `Annotated[..., Ref("<コレクションのパス>")]` を付ける。
参照の存在の検査はこれだけで付き、validator を直す必要はない。参照ではない文字列フィールドは `tests/test_refs.py` の
`NOT_REFERENCES` に足す（どちらもしないとテストが落ちる）。ネットワークとしての意味の検査が要るかは ADR で判断し、validator に手で書く。

Severity は ADR-0002 D8 に従う。`validate()` は **error のみ**を返す（後方互換）。
warning / info も含めて受け取るには `validate_all(topology, strict=False)` → `ValidationResult(errors, warnings, notes)`。
`strict=True`（CLI は `python -m mlndl validate --strict`）で warning を error に昇格する。

| カテゴリ | チェック内容 | Severity |
|---------|------------|---------|
| 参照整合性 | スキーマで `Ref` を宣言したフィールドが、参照先に実在する id を指しているか（汎用の検査。ADR-0015）。別の種類の id を指したら何であるかを添える | error |
| 制御プレーン | `instance` の省略は同じ type のエントリが 1 つのときだけ。端の機器がインスタンスの `nodes` にあるか。`update_source`（OSPF / IS-IS は `interface`）の機器が端の機器と一致するか。`update_source` の VRF がインスタンスの VRF と一致するか。両端から導いた通り道が食い違わないか。トランスポートのアドレスファミリーが一致するか。同じ両端のセッションの重複。`route_reflector_client` は iBGP だけ。同一ノード・同一 VRF で AS は 1 つ、同一 VRF に BGP エントリは 1 つ。`bfd: true` の両端がタイマーの `nodes` にあるか。端点の形・両端ともトポロジー外は型で弾く（ADR-0010 D10）。通り道は同じリンク / LAG、同じ bridge に届く（1 ホップ）、対になるトンネル IF のどれか。食い違いのメッセージは両端の通り道と直し方 (a)(b)(c) を示す（ADR-0018 D2・D3・D6） | error |
| 制御プレーンの通り道（OSPF / IS-IS） | BGP と同じ規則で両端の `interface` から導いた通り道が食い違わないか（ADR-0018 D4。ADR-0025 D2 で error に繰り上げ）。IS-IS のメッセージにはトンネルで直す案を出さない。端の機器の誤りがあるセッションには重ねて出さない | error |
| bridge | `ports` は `{interface:}` / `{lag:}` / `{ethernet_segment:}`（型）。参照先がそのキーの種類で定義されているか。同じポートを 2 つの bridge に・同じ bridge に 2 回・LAG とそのメンバー / ES とその脚を併記（error）。ポートが 1 つ、ポートの対向も同じ bridge のポート（ルーターのポートを書いた疑い）、VLAN のポートにもある、LAG のメンバーだけ・ES の脚の一部だけ（warning）（ADR-0018 D1・ADR-0023） | error / warning |
| 制御プレーンの注意 | default 以外の VRF のセッションに `l2vpn_evpn` / `vpnv4` / `vpnv6` | warning |
| 旧構造 | `protocols`、`layer3.routing_adjacencies`、`protocols.bgp[].role`、`neighbors[].remote_as` / `type`、`attaches_to: {link:}` に移動先を示すエラー。読み替えはしない（ADR-0010 D12）。L1 リンクの `mtu` はなくした理由を示すエラー（ADR-0020）。機器の `overrides` は理由と移動先を示すエラー（ADR-0024）。`lag` の `type` / `nodes` / `peer_link` / `peer_link_interface` / `domain_id` / `system_mac` / `client_lag`、ES の `esi` / `system_mac` / `domain_id` / `peer_link(s)`、`anycast_mac`、L3 IF・サブ IF の `attaches_to: {ethernet_segment:}` に移動先か理由を示すエラー（ADR-0022・ADR-0023 D9） | error |
| VNI ユニーク性 | L2VNI と L3VNI がグローバルに重複していないか | error |
| VRF ↔ L3VNI | l3vni が vxlan に定義済みか。`VRF.l3vni` と `L3VxLAN.vrf` が双方向で一致するか | error |
| VTEP | `sources` が L3 IF に存在するか。同じ L3 IF を 2 つの VTEP / 1 つの VTEP に 2 回書いていないか。1 つの VTEP に同じノードの L3 IF を 2 つ書いていないか。共有（`sources` が複数）なら `address` 必須（型）。アドレスが決まらない / VTEP 間で重複していないか。L2VNI の `vteps` が定義済みか（ADR-0014） | error |
| VTEP の注意 | `sources` が 1 つで `address` が L3 IF の ip と食い違う。ES の脚の機器の一部が、どの VTEP も終端していない（ADR-0023 D7） | warning |
| オーバーレイのドメイン | `overlay_domain` を書いた VTEP と書かない VTEP の混在、L2VNI の VTEP が 2 つ以上のドメインにまたがるのにそのドメインに VTEP を持つ機器（BGW）がない（error。未定義のドメインがあれば後者は出さない）。どの VTEP も属さないドメイン（warning）。VTEP が 1 つのドメイン・ドメインが 1 つ・セッションとドメインの照合は検査しない（ADR-0029 D5） | error / warning |
| ノード所属 | L3 IF の `node` が、`attaches_to` の参照先（L1 IF / LAG / サブ IF）のノード（群）に含まれるか（ADR-0011 D9） | error |
| VLAN のポート | `{interface:}` / `{lag:}` / `{ethernet_segment:}` のどれか 1 つ（型）。同じ VLAN に LAG とそのメンバー、ES とその脚を併記していないか（error）。同じ VLAN に同じ端点を 2 回書いていないか（error）。LAG のメンバーだけなら `{lag:}`、ES の脚の一部だけなら `{ethernet_segment:}` を促す（warning）（ADR-0013・ADR-0023 D7） | error / warning |
| 参照キー | `attaches_to` のキーがそのエンティティに書けるものか（型。ADR-0001 D8）。参照先がそのキーの種類で定義されているか。キーの取り違え（`{lag: vlan-100}` 等）には正しいキーを示す | error |
| ID の文法 | すべてのエンティティの `id` が `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` に従い、63 文字以内か（ADR-0002 D1）。違反理由をまとめて示す | error |
| ID の一意性 | すべての `id` がトポロジー全体で一意か。同じ一覧の中の重複も、別の一覧との重複も error（ADR-0002 D5） | error |
| サブ IF | `vlan_id` が 1..4094 か。同じ基盤の上でタグが重複していないか。`attaches_to` が `{interface:}` か `{lag:}` か。タグと `layer2.vlans` の照合は**しない**（ADR-0012 D3） | error |
| L3 IF 重複 | 同一 `(node, name)` の L3Interface が重複していないか | error |
| IP アドレス | `ip` は IPv4、`ipv6` は IPv6 の CIDR（型で検証。`ip` に IPv6 を書くと移動先を示すエラー） | error |
| ゲートウェイ冗長 | IPv4 VIP が IF のサブネット内か（IF に `ip` がなければ warning）。同一 IF・同一 mode・同一 AF で `group_id` が重複していないか。IPv6 VIP はリンクローカルか（RFC 5798）。anycast gateway 群で `ip` / `ipv6` が一致するか（VLAN が L2VNI に入っていればその L2VNI の SVI 全体、入っていなければ VLAN ごと。ADR-0026 D6）。同じ単位に anycast gateway と vrrp などが混在（warning） | error / warning |
| トンネル | `source` が同じ node の L3 IF か。`destination_interface` が別 node の L3 IF か。`destination_ip` / `destination_interface` がちょうど一方か。外側のアドレスファミリーが source と destination で一致するか。VRF 参照。対向がトポロジー内なのに逆向きのトンネルがなければ info | error / info |
| 廃止キー | `vlan` / `fhrp` / `gateway_redundancy[].protocol` に移動先を示すエラー（ADR-0011 D10） | error |
| 旧形式 | L3 IF の `interface`（→ `name`）、短縮形 `interface: vlan-N`、VLAN のポートの `node`、L2VNI の `vtep_source` / `members`・`vlan`（単数。→ `vlans`、ADR-0026）、`layer1.lag` / `layer2.vxlan`（→ 複数形）、IS-IS の `level-*`（→ `level_*`）、`lacp.mode: on` と真偽値（→ `static`）、`lacp.min_links`（→ LAG の直下）（ADR-0028）に移動先を示すエラー（スキーマ）。`{interface: <LAG / VLAN / サブ IF>}` など、その場所に書ける別のキーの id を指したら正しいキーを示すエラー（validator）。読み替えはしない（ADR-0025 D1） | error |
| L2VNI の VLAN | `vlans` は 1 つ以上・同じ id を 2 回書かない（型）。1 つの VLAN が 2 つの L2VNI に、1 台の機器に同じ L2VNI の VLAN が 2 つ（機器はポート ∪ SVI）、ES の脚の機器で同じ L2VNI の VLAN の番号が違う、同じ L2VNI の SVI の `vrf` が食い違う（error）。同じ L2VNI に同じ `vlan_id` の VLAN が 2 つ、参加ノード（VTEP から導出）に `vlans` のどの VLAN のポートも SVI もない（warning。2 つ以上のオーバーレイのドメインに VTEP を持つ機器には出さない。ADR-0029 D6）。重ねて出さない規則あり（ADR-0026 D5） | error / warning |
| VLAN の端点 | ポート → L1 リンクの対向 → 対向の L3 IF を id でたどって求めた端点（1 ホップ。`derive.vlan_endpoints`）の IP が、その VLAN の SVI のサブネットに入っているか。SVI がなければ検査しない（ADR-0013 D7） | info |
| Ethernet Segment | `members` が 2 つ以上・`{lag:}` か `{interface:}`（型）。同じ機器の脚が 2 つ、1 つの脚（と脚の LAG のメンバー）が 2 つの ES に、LAG とそのメンバーの併記、脚どうしが L1 リンクでつながる（ピアリンクの疑い。`link_role` は見ない）（error）。脚に LAG のメンバーの IF（warning）（ADR-0023 D7） | error / warning |
| 空のリスト | LAG の `members`・bridge の `ports`・L2VNI の `vteps`・BGP のセッションの `address_families` を書いていて 1 つ以上か。ES の `members` は 2 つ以上（型。文は案内の文）。`lacp` を書くなら `mode` がある（ADR-0028 D3・D4） | error |
| 数の範囲 | `local_as`・`vni`・BFD のタイマー・`min_links`・トンネルの `mtu` が範囲内か（型。ADR-0028 D5） | error |
| Route Target | `ASN:NN` または `IP:NN` フォーマットか | error |
| VLAN ID | `vlan_id` が 1..4094 か（スキーマ）。同一ノード上で別の VLAN エントリが同じ `vlan_id` を使っていないか（別ノードでの番号再利用は許容。ES に載せた VLAN は脚の全機器で数える。VLAN を指す SVI の機器も数える。ADR-0026 D4） | error |
| 載る関係と線 | 1 つの L1 IF が L1 リンク 2 本の端。L1 IF の `attaches_to: {interface:}` の先が自分の機器でもホストでもない。1 つの L1 IF の上に別の機器の L1 IF が 2 つ（同じ機器の IF は数えない）。ホストに載る機器の線の相手が同じホストの機器でもホストでもない。別の機器の IF に載る L1 IF が線の端（ADR-0030 D6） | error |
| 推奨プレフィックス | `link-` / `lag-` / `es-` / `vlan-` / `vni-` / `vrf-` / `tunnel-` / `subif-` / `vtep-` / `od-` / `bridge-` / `bfd-` / `bgp-peer-` / `ospf-adj-` / `isis-adj-`（ADR-0002 D7。`control_plane.routing_neighbors`） | warning |
| SVI の紐づけ忘れ | `name` が VLAN らしき名前（`Vlan100` 等）なのに `attaches_to` が未指定。`name` では分類を決めないので `--strict` で止めない（ADR-0011 D11、ADR-0031 D11 で warning から下げた） | info |
| labels キー | ADR-0002 D1 の ID 正規表現に従っているか（ADR-0009 D3）。値は検査しない | warning |
| link_speed | `<数値><単位>`（単位は K / M / G / T） の書式か（`10g` / `10Gbps` / `10000` 等は直し方を示す error）。正規形（数値が 1 以上 1000 未満になる単位）でなければ warning。表記は書き換えない（ADR-0021） | error / warning |
| ルーター ID | ~~bgp/ospf の router_id が layer3.interfaces に定義済みか~~ | **実装しない** — RFC 6286 は BGP Identifier と IF の IP の一致を要求しない。ADR-0016 の一意性チェックに置き換え予定（ADR-0010 D9 で委譲。router_id は control_plane.bgp[].nodes[] に置く） |

---

## 実装の状況と先送りした項目

- 実装済み: L1（機器・L1 IF・リンク・LAG・Ethernet Segment・vSwitch）、L2（VLAN・bridge の最小の形・VTEP・VXLAN・サブ IF）、L3（VRF・L3 IF・ゲートウェイ冗長・トンネル IF）、
  制御プレーン（BGP・OSPF・IS-IS・BFD・セッション）、パーサー、バリデーター、エクスポーター（YAML・Cytoscape）
- かつての Phase 1（L1）と Phase 2（L2 / L3 / 制御プレーン）は終わった。「Phase 3+」の札は 2026-11-07 にやめた（ADR-0005 D5 の改訂）
- 先送りした項目（`parent`・クラウド・問い合わせ・RFC 8345 エクスポーター・ルーター ID・マルチアクセスなど）は、始めるきっかけと一緒に
  [docs/decisions/deferred.md](docs/decisions/deferred.md) にまとめた。ADR の本文に残る「Phase 2 で」「Phase 3+ で」はその一覧の行に読み替える
- 最初のリリースは 1.0。今の整理が終わってから出す。それまでは 1.0 の範囲内で破壊的な変更を許し、リリース後は破壊的な変更にメジャーバージョンの更新を必須とする（ADR-0010 の移行の改訂）

---

## 言語設計決定 (ADR)

ラウンド1/1.5 の基礎概念は **2パス方式** (Pass A ドラフト → Pass B 横断評価 → Pass C ゼロから再設計) で確定。詳細は `docs/decisions/` を参照。

| ADR | タイトル | Pass | 主要決定事項 |
|-----|---------|------|------------|
| [ADR-0001](docs/decisions/0001-attaches-to.md) | `attaches_to` の使い分け | C（D8 をラウンド4 Pass C で追加） | `layer` フィールド廃止。1 キー形式。キー名が参照先の種類を示す（`{interface:}` は L1 IF 専用、`{lag:}` / `{vlan:}` / `{subinterface:}` を追加） |
| [ADR-0002](docs/decisions/0002-id-naming-convention.md) | ID 命名規則 | C | `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`、`vlan-100`・`vni-10100`・`bgp-peer-*` 形式 |
| [ADR-0003](docs/decisions/0003-role-vocabulary.md) | `role` 語彙 | **C2** | `role` は注釈側構成子。open-form (自由文字列)。推奨 9 語彙は `docs/role-vocabulary.md`。`hypervisor` は normative token |
| [ADR-0004](docs/decisions/0004-implementation-role-matrix.md) | `implementation × role` | C | コアは `container × hypervisor = error` のみ。他は上位ツールに委譲 |
| [ADR-0005](docs/decisions/0005-mlndl-expressive-scope.md) | mlndl の表現スコープ定義 | C（ADR-0011・ラウンド4 Pass C で部分改訂） | 三側面 (物理構成図/論理構成図/物理-論理連携)。D4 判定フレームワーク。D4 補則「表現の指針」（スコープを決める 3 つの問い + D3-2 の明示表、書き方を決める問い 4「方式名は構文に入れない」）。D6 `node` の持ち方（ノードごとの設定値を持つものだけ必須） |
| [ADR-0006](docs/decisions/0006-endpoints.md) | L1 リンク端点表現 | C | `from`/`to` 廃止 → `endpoints: [a, b]`（無向リスト）。Cytoscape/RFC8345 出力のみ source/target にマップ |
| [ADR-0009](docs/decisions/0009-membership-orthogonality.md) | メンバーシップ構成子の直交性 | C 相当 | `attaches_to`（Realization）/ `parent`（Containment）/ `labels`（Classification）の 3 軸に分離。`scope`・`pod`・`tags` 等 20 語以上を却下 |
| [ADR-0008](docs/decisions/drafts/0008-cloud-networks-scope-location.md) | クラウドネットワークの表現 | C (Draft) | 箱もノード（`role: vpc`）。`location` 軸。所属は `parent` + `labels` |
| [ADR-0010](docs/decisions/0010-control-plane-separation.md) | control plane と data plane の分離 | **C**（2026-11-01 実装） | `protocols` → `control_plane`、`layer3.routing_adjacencies` → `control_plane.routing_neighbors`（1 エントリ = 1 セッション）。BGP エントリは VRF ごとのインスタンス、underlay / overlay は構文に入れず AF と VRF から導く。セッションは `instance` で所属を指し、トポロジー内の端点は `update_source` 必須、トポロジー外の相手は `address` + `local_as`。セッションに `attaches_to` は書かず通り道は `update_source` から導く（ADR-0001 の `{link:}` キーは削除）。RR は端点の `route_reflector_client`。エクスポーターは機器の `bgp_sessions` とセッションの辺 |
| [ADR-0011](docs/decisions/0011-layer3-data-plane.md) | layer3 データプレーン | **C**（D11 を追記） | 表現の指針（スタティックルート等はスコープ外）。L3 IF は `name`（機器上の名前）+ `attaches_to`（`{interface}` / `{lag}` / `{vlan}` / `{subinterface}`）。SVI 短縮形は廃止。`gateway_redundancy`（anycast は全ノード一致を検証）。`ip` / `ipv6`。トンネル。旧形式は移動先を示す error（D10 を ADR-0025 で改訂）。D11: L3 IF の分類は `attaches_to` のキーで決まり `name` では決めない（`l1_interface` / `lag` / `vlan` / `subinterface` / `unattached`。`unattached` はループバックとみなさない）。ノードの代表アドレスは言語として定義しない。エクスポーター出力の語彙は `docs/exporter-cytoscape.md` |
| [ADR-0012](docs/decisions/0012-subinterfaces.md) | 802.1Q サブインターフェース | **C** | `layer2.subinterfaces`。`node` を持たない。`vlan_id` はリンク上のタグ番号（VLAN への参照ではなく照合もしない）。基盤は `{interface:}` か `{lag:}` |
| [ADR-0013](docs/decisions/0013-vlan-ports-on-lag.md) | VLAN のポート | **C**（D7 を追記） | `trunk_ports` / `access_ports` は `{interface:}` か `{lag:}`。`node` は書かない。MLAG は 1 エントリで両ノード。LAG とメンバーの併記は error、メンバーだけは warning。D7: VLAN の端点（ポートの対向の IF と IP）を参照をたどって導く。1 ホップ、`name` では引かない。tagged trunk のタグ一致は推定 |
| [ADR-0014](docs/decisions/0014-vteps.md) | VXLAN のトンネル端点 (VTEP) | A（実装済み。ADR-0025 で Accepted） | `layer2.vteps`（`sources` = 終端するノードの L3 IF、`address` / `address_v6`）。VNI は `vteps` で参照。方式中立（anycast / vPC / BGW を構文に出さない）。アドレス省略は `sources` が 1 つのときだけ。旧 `vtep_source` / `members` は移動先を示す error（ADR-0025） |
| [ADR-0015](docs/decisions/0015-declarative-references.md) | 参照先をスキーマに宣言する | A（実装済み。ADR-0025 で Accepted） | 参照先が 1 つに決まる参照は `Annotated[str, Ref("layer2.vlans")]` と型に書き、汎用の検査が全参照を検査する。キーで選ぶ参照（attaches_to 等）と意味の検査は別。`topology.resolve(id)` で id から実体を引く |
| [ADR-0017](docs/decisions/0017-sites-and-wan.md) | サイト・事業者網・回線情報の書き分け | **C** | スキーマ・validator は変えない。サイトは `labels.site`（値は `tokyo`）。2 点間の回線は `L1Link`、事業者網は `role: provider-network` の箱 + 箱への `L1Link`（契約の形で分ける）。回線 ID 等は `description`（書式なし、パースしない）。`link_role` に WAN の推奨値は足さない。事業者の機器はトポロジー外の相手。広域イーサ越しの自社機器どうしのセッションは次の ADR（D5-2） |
| [ADR-0018](docs/decisions/0018-sessions-across-bridges-and-tunnels.md) | 事業者網やトンネルを越えるセッションの通り道 | **C**（2026-11-03 実装） | `layer2.bridges` を最小の形（`id` / `name` / `ports` / `description`）で先取り。`ports` は転送する側（箱）のポートだけ、`{interface:}` / `{lag:}`、方式名は書かない、書かなければ透過しない。両端が同じ bridge に届けば通り道は `{bridge:}`（1 ホップ）。`update_source` / OSPF の `interface` はトンネル IF も指せ（`Ref` の複数コレクション）、対になれば `{tunnel: [from, to]}`。OSPF / IS-IS も通り道を導き、食い違いは error（ADR-0025 で warning から繰り上げ）。マルチアクセスは次の ADR |
| [ADR-0020](docs/decisions/0020-remove-l1-link-mtu.md) | L1 リンクの `mtu` をなくす | **C**（2026-11-07 実装） | MTU はケーブルではなくインターフェースの設定なので `layer1.links[].mtu` をなくし、書いたら理由を示す error。`link_role: underlay` の綴りで決まっていた VXLAN の underlay の MTU 検査もやめた。トンネル IF の `mtu` は残す。インターフェース単位の MTU は先送り |
| [ADR-0021](docs/decisions/0021-link-speed-format.md) | `link_speed` の書式 | **C**（2026-11-07 実装） | `<数値><単位>`（単位は K / M / G / T）（10 進のビット毎秒、大文字だけ、bps は付けない、小数の桁は制限なし）。`P` 以上は必要になったら足す。書式違反は直し方を示す error、単位なしは推測しない。正規形（数値が 1 以上 1000 未満になる単位）でなければ warning で、表記は書き換えない。数値への変換は比較が要るまで足さない |
| [ADR-0022](docs/decisions/0022-diagram-granularity.md) | 記載の粒度 | **C**（2026-11-08 実装） | ADR-0005 D4 補則に問い 5「構成図を読む人が値から関係を読むか、装置に設定するためだけの値か」を追加。MAC 全般・LACP system-id・ESI の値・ドメインの番号・vPC 番号 / clag-id・DF は書かない。VLAN ID・VNI・IP・AS・RT・VRRP の group_id / priority・冗長のモードは書く。`anycast_mac` をなくし、anycast の検査は ip / ipv6 だけ |
| [ADR-0023](docs/decisions/0023-per-device-lag-and-ethernet-segments.md) | 機器ごとの LAG と `ethernet_segments` | **C**（2026-11-08 実装） | `layer1.lag` は機器 1 台（`type` なし、`name` を追加）。MLAG / vPC / MC-LAG / ESI-LAG は `layer1.ethernet_segments`（`members` は `{lag:}` / `{interface:}`、`redundancy_mode` は任意で既定値なし）。ピアリンクは普通の LAG で構文に書かない。`{ethernet_segment:}` は VLAN / bridge のポートだけが受け、L3 IF・サブ IF は機器ごとの `{lag:}`。旧 `type: mlag` 等は移動先を示す error。エクスポーターは `lag_type` をなくし `ethernet_segment` を出す |
| [ADR-0024](docs/decisions/0024-remove-node-overrides.md) | 機器の `overrides` をなくす | **C**（2026-11-09 実装） | `layer1.nodes[].overrides`（`dict[str, Any]`）をなくし、書いたら理由と移動先を示す error。下流のツールの値（CPU / RAM / イメージ等）は下流のツールの設定で機器の id を引いて持つ。ツール向けの汎用の欄は 1.x では足さない（補足は `description`、分類は `labels`、それ以外は ADR で専用のフィールド）。要るなら名前空間付きの `map[str, str]` を検討し `dict[str, Any]` には戻さない |
| [ADR-0025](docs/decisions/0025-end-grace-for-old-forms.md) | 1.0 の前に旧形式の猶予 (warning) をやめる | **C**（2026-11-09 実装） | 「1.x の間は読み替えて warning」とした旧形式（L3 IF の `interface`、短縮形 `interface: vlan-N`、`{interface: <LAG 等>}`、VLAN のポートの `node`、`vtep_source` / `members`）を移動先を示す error に。OSPF / IS-IS の通り道の食い違いを error に繰り上げ。エクスポーターの旧キー（L3 IF の `interface` / `kind` / `vlan` / `subinterface` + `vlan_id` / `lag`、推定の `lo_ip` / `lo_ipv6`）を外す。ADR-0014・0015 を Accepted に。1.0 の後も「読み替えて warning」は既定にしない |
| [ADR-0026](docs/decisions/0026-l2vni-vlans.md) | L2VNI に、機器によって番号の違う VLAN を載せる | **C**（2026-11-15 実装） | L2VNI の `vlan`（単数）を `vlans`（リスト）に。旧 `vlan` は移動先を示す error。L2VNI に入る VLAN ではブロードキャストドメインは L2VNI、VLAN のエントリは「番号とポート」。参照は L2VNI → VLAN の片方向（案 C の VLAN → L2VNI は却下）。参加機器は VTEP から、その機器の VLAN はポート ∪ SVI から導く（`derive.vlan_port_nodes` / `vlan_svi_nodes` / `l2vni_node_vlans`）。端点・`vlan_member` エッジはポートだけ。1 台で 2 VLAN・1 VLAN が 2 VNI・ES の脚で番号違い・SVI の VRF 違いは error。anycast の一致は VNI 単位。エクスポーターは L2VNI に `vlans` と `node_vlans: [{node, vlan}]` |
| [ADR-0027](docs/decisions/0027-compatibility-promise.md) | 互換の約束 | **C**（2026-11-19 実装） | 1.0 の後に 1.x で許す変更（加算・緩和・warning）と 2.0 が要る変更（改名・必須化・既定値・意味・検査の強化）。新しい error は 1.x で足したキー・値だけ。`--strict` はそのバージョンの warning を error にすることだけを約束（CI はマイナーを固定）。`ndl_version` は必須の文字列で「読むのに要る最も古いバージョン」。新しい YAML は `UnsupportedVersionError` 1 本で止める。パッケージの `メジャー.マイナー` = `LANGUAGE_VERSION`。エクスポーターの規範キーと出力の `meta`。`meta` だけが未知のキーを受け付ける。糖衣構文と旧形式の error は 2.0 まで残す |
| [ADR-0028](docs/decisions/0028-names-and-types.md) | 1.0 の前の名前と型の直し | **C**（2026-11-20 実装） | id を持つエントリの一覧は複数形（`lags` / `vxlans`）、参照キーは単数形、列挙の値は下線区切り（IS-IS の `level_*`）。要素なしでは成り立たないリストは型で 1 つ以上・必須（`vteps` / `address_families` / LAG の `members` / bridge の `ports`）。LACP と BFD のタイマーは既定値なし。`lacp.mode` の `on` → `static`、`min_links` は LAG の直下。`local_as`・`vni`・BFD・`min_links`・トンネルの `mtu` に値域。旧名・旧値は移動先を示す error |
| [ADR-0029](docs/decisions/0029-overlay-domains.md) | オーバーレイのドメイン — EVPN Multi-Site のトンネルの範囲 | **C**（2026-11-26 実装） | `layer2.overlay_domains` と VTEP の `overlay_domain:`（任意。書かなければ暗黙の 1 つのドメイン、書くなら全 VTEP に）。ドメイン = 中でフルメッシュに張る VTEP の集合、1 VTEP = 1 ドメイン、DCI も 1 つのドメイン。トンネルの対は同じ L2VNI・同じドメインの VTEP どうし、L3VNI は同じ VRF の L2VNI の和集合。BGW は 2 つのドメインに VTEP を持つ機器として導き、ADR-0026 D5 の 10 の warning を出さない。ドメインをまたぐ L2VNI に BGW がなければ error。`role: border-gateway` は informative |
| [ADR-0030](docs/decisions/0030-vswitch-as-node.md) | vSwitch を L1 の機器として書く (L1 は物理に限らない) | **C**（2026-12-06 実装） | L1 は「箱・ポート・2 点を結ぶ線」の層（ADR-0005 D1 の「物理構成図」の定義を直す）。vSwitch はホストごとの L1 ノード（`role: vswitch`、`attaches_to: <ホスト>`、`implementation` なし）。アップリンクは vmnic に `{interface:}` で載る vSwitch の L1 IF。vNIC・vmk は vSwitch のポートと線で結ぶ。VF / macvtap はホストの L1 IF。検査 5 つ（D6）、導出（`vm_egress_paths` など）、エクスポーターの `attached_interfaces`。VM の配置はある時点の配置で、ポートの id にホスト名を入れない規約（D10）。drafts/0007 を置き換え。推奨語彙に `vswitch` |
| [ADR-0031](docs/decisions/0031-netbox-adapter-contract.md) | NetBox アダプターの契約 | **C**（2026-12-09） | 別リポジトリ `mlndl-netbox`、片方向。`transform(IR, 補足, 設定)` の純粋関数、IR は `mlndl-netbox-ir/1`。報告の 5 語（`fatal` / `dropped` / `out_of_scope` / `transformed` / `inferred`）。`meta.netbox.source_refs` と `meta.netbox.sites`。補足 YAML は区画名の全置換と `netbox:` 区画。冪等性と id の変わり方。NetBox 4.7 を試験、4.5 より前は止める。プラグインは読まない。言語の変更は SVI の紐づけ忘れを info にする 1 件 |
| [ADR-0032](docs/decisions/0032-netbox-mapping.md) | NetBox → mlndl の写像 | **C**（informative） | 語のずれ、写像の表、IF の分類（ADR-0005 D3-1 の表を置き換え）、VLAN の id（衝突時だけ接尾辞）、VC の畳み方（`-member<N>`、`vc_unfold`）、サブ IF のタグ（`untagged_vlan`）、anycast gateway の 5 条件と FHRP、トンネルと L2VPN、サイト（slug）、ケーブルと速度（Kbps）、VM |
| (§6 設計決定) | `lag` 統合設計 | — | `port_channels` + `mlag` → `lag`。ADR-0023 で機器 1 台の LAG と `ethernet_segments` に分け直した |

---

## 参考

- MLNDL 原案 (NAIST, 2011) の論文: 手元の場所は CLAUDE.local.md
- RFC 8345（supporting 関係の元概念）
- RFC 8944（L2 拡張）、RFC 8346（L3 拡張）
