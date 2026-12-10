## mlndl-linguist — NetBox 連携 Pass A (命名・意味論)

技術的妥当性は network-tech-reviewer / dsl-designer / ecosystem-reviewer に委ね、ここでは名前と意味だけを評価します。
評価は4基準 (直感性 / 多義性のなさ / 業界慣用 / 内部一貫性) で、相対比較で行います。

---

### 1. `meta.source_refs` の名前と中身

#### 1a. 外側のキーの名前

評価対象: `meta.source_refs`

代替候補:
1. `meta.source_refs` (現行案)
2. `meta.source` (単数、ネストした map)
3. `meta.origin` (「出所」の名詞)
4. `meta.provenance` (由来・来歴)
5. `meta.refs` (prefix なし)
6. `meta.external_refs` (RFC 8345 の `external-ref` に近い)

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `source_refs` | A | A | B (NetBox / neteye 以外にも読み替えやすい) | A (`routing_neighbors` のように複数形の関係語) | **採用** |
| `source` | B (ネストで単数は読みにくい) | C (別文脈の「送信元」と衝突。L3 の `tunnel_interfaces[].source`、BGP の `update_source`) | C | C | 却下 |
| `origin` | B | C (BGP の origin attribute と衝突) | C | C | 却下 |
| `provenance` | C (日本語話者には遠い) | A | B (W3C PROV / OpenTelemetry で定着) | B | 候補 |
| `refs` | C (何への参照かが読めない) | C (`Ref("...")` と重なる) | C | C | 却下 |
| `external_refs` | B | A | B (RFC 8345 `external-id` / `ietf-network-topology-state` の `external-ref`) | B | 候補 |

**推奨**: **`source_refs` のまま**。理由:
- `source`（単数）は mlndl の中で `tunnel_interfaces[].source` / `update_source` / 日英の「送信元」と重なり多義性が高い。`source_refs` と複数形+`_refs` で「外部の出所への参照の一覧」と読める
- `origin` は BGP の origin attribute で強く予約された語なので mlndl ではなるべく避けたい
- `provenance` は語として正確だが、日本語話者・初学者には遠い。ADR-0002 D7 の推奨プレフィックスにも馴染まない
- 名前は ADR-0002 D6.2 で既に予約済みで、1.0 の前に改名するほどの利点が他案にない

残る懸念: ソース側が複数になることが多いので (NetBox + neteye からハイブリッド投入) 複数形は正しいが、「1つのソースから複数のキー」という向きの複数形と誤読される。語義は "references to source(s)" で、内部構造でそのどちらも許す設計にしておけばよい。

#### 1b. 内側のキー: NetBox の「オブジェクトの型」の表し方

評価対象: `source_refs` の中で「NetBox の Interface #42」を書くときのキー

代替候補:
1. `netbox:dcim.interface` (Django app_label.model_name、NetBox の `object_type` / `content_type` の形式)
2. `netbox:interface` (model_name だけ)
3. `netbox:Interface` (API のクラス名)
4. `netbox:dcim.Interface` (app_label.ModelName)
5. NetBox の REST の URL (`https://netbox.example.com/api/dcim/interfaces/42/`) をそのまま値に

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `dcim.interface` | A | A (NetBox が内部で使う正規形) | A (NetBox 4.x の `object_type` / `content_type` そのもの) | B (ドットが mlndl の id 規則には入らないが、キー名なので OK) | **採用** |
| `interface` | A (読みやすい) | C (`virtualization.vminterface` と衝突) | B | C | 却下 |
| `Interface` | C (大文字は mlndl 全般の規約に反する) | B | B | C | 却下 |
| `dcim.Interface` | B | A | B (REST は小文字、GraphQL は CamelCase で揺れがある) | C | 候補 |
| URL 直書き | C (Hostname が入って非決定的) | B | B | C | 却下 |

**推奨**: **`netbox:dcim.interface` (全小文字、ドット区切り)**。`object_type` / `content_type` の規約そのもの。GraphQL / REST を跨いで同じ値になる (詳細は ecosystem-reviewer に委ねる)。ソース名を prefix に付けるのは、将来 neteye / NetBox Labs / NAUTOBOT を加算しても衝突しないため。

#### 1c. 内側の構造 (PK と 1対多)

NetBox のオブジェクトを指すときの「PK を書くキー」と「1 対多」の書き方を評価:

```yaml
# 案 A: object_type をキーに、値は PK のリスト
meta:
  source_refs:
    netbox:
      dcim.interface: [42, 43]   # VC で 1 mlndl ノード → 2 NetBox Interface
      dcim.device: [7]

# 案 B: 1 エントリ = (type, id) の対のリスト
meta:
  source_refs:
    - {system: netbox, type: dcim.interface, id: 42}
    - {system: netbox, type: dcim.interface, id: 43}

# 案 C: mlndl 側の id → ソースの参照、という向き (トポロジー全体で 1 つの表)
meta:
  source_refs:
    leaf1:
      netbox: [{type: dcim.device, id: 7}, {type: dcim.device, id: 8}]   # VC のメンバー
    leaf1-swp1:
      netbox: [{type: dcim.interface, id: 42}]
```

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| A (object_type がキー) | B | B | B (NetBox API のエンドポイント構造に近い) | C (mlndl 側のどの id に紐づくかが読めない) | 却下 |
| B (エントリのリスト) | A (平坦) | A | A (OpenTelemetry Resource / SPDX の external-refs と同じ形) | B | **採用** |
| C (mlndl の id → ソース) | A | A | B | A (mlndl の id を軸にする点が mlndl らしい) | **採用** (別の場所に書く) |

**推奨**: 構造は **案 C (mlndl の id → ソースの参照の一覧) を meta.source_refs の中身にする**、ただし表現は案 B 風のリストをネストさせる形。理由:

- mlndl は「id が参照の軸」(ADR-0002 D4) なので、`source_refs: {<mlndl id>: [<参照>,...]}` が内部の直交性に合う
- VC (B3) と「NetBox の 1 Interface → mlndl の 2 エントリ (L1 IF + L3 IF)」(B10) の両方の 1 対多を素直に書ける
- キーの名前の原案:
  ```yaml
  source_refs:
    leaf1:
      - {system: netbox, type: dcim.device, id: 7}    # VC メンバー1
      - {system: netbox, type: dcim.device, id: 8}    # VC メンバー2
    leaf1-swp1:
      - {system: netbox, type: dcim.interface, id: 42}
    leaf1-swp1-l3:
      - {system: netbox, type: dcim.interface, id: 42}   # 同じ Interface を別の mlndl id が参照
  ```
- キー名の推奨: `system` / `type` / `id`。
  - `system`: 業界では `source` / `provider` / `backend` も候補だが、`source` は 1a で理由があって避ける、`provider` は NetBox の Provider と衝突 (B14)、`backend` は意味が広すぎる。**`system`** が中立で、OpenTelemetry Resource の `service.name` にも近い感覚
  - `type`: 短く、object_type / content_type と一致
  - `id`: NetBox の PK は整数だが、将来 UUID (neteye) も入るので型は `int | str`

残る懸念: `source_refs` の値に mlndl の id をキーとして持つと、本来の id のリストから id が消えたときに残ることがある。実装側で orphan の警告を出す必要がある (dsl-designer の守備範囲)。

---

### 2. アダプターが mlndl の id を作る規則の語彙

評価対象: アダプターの id 生成で、style-guide.ja.md のどの形に落とすかと、どの語を接尾語に使うか。

#### 2a. VLAN のスコープを id に入れる

NetBox は `(VLAN Group, VID)` で一意だが、Group のない VLAN は VID が衝突しうる。mlndl の id は `vlan-<N>` 推奨 (ADR-0002 D7)。

候補:
1. `vlan-100` (スコープなし。衝突時のみ `-N`)
2. `vlan-100-tokyo` (末尾に site 名)
3. `vlan-100-dmz` (末尾に VLAN Group 名)
4. `vlan-tokyo-100` (スコープを先頭に。VID を末尾に)
5. `vlan-100-g2` (グループを `-g<番号>` に抽象化)

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `vlan-100` | A | C (同じ id 文字列が別の VLAN を指す恐れ) | B | B | 候補 (衝突なしのとき) |
| `vlan-100-tokyo` | A | A | B | A (`labels.site` の値と同じ語を使える) | **採用** (site スコープのとき) |
| `vlan-100-dmz` | A | A | B | A | **採用** (Group スコープのとき) |
| `vlan-tokyo-100` | B (末尾が数で、可読性は上) | A | C | C (`vlan-<N>` の形から離れる) | 却下 |
| `vlan-100-g2` | C (g2 が何か読めない) | A | C | C | 却下 |

**推奨**:
- **Group のない VLAN は `vlan-<vid>`** (style-guide のまま)
- **VLAN Group がある、またはスコープで分かれる場合は `vlan-<vid>-<scope-slug>`**。`<scope-slug>` は VLAN Group の slug > Site の slug > `-N` の順に決める
- どちらを使ったかは 5 の報告で必ず残す

ADR-0026 D3 の「id の付け方」とは別軸 (ADR-0026 は L2VNI に載る VLAN の番号違いを機器ごとに並べる話) で、本件はスコープ衝突の解消の話。2 つの ADR の文言で「VLAN の id」が別の論点を指すので、用語集で区別を書く。

#### 2b. Virtual Chassis をまとめたノードの id

候補:
1. `master` の `name` を slug 化 (NetBox が master を指すとき)
2. VC の `name` を slug 化 (NetBox の VirtualChassis の `name` がある)
3. `vc-<master>` の接頭辞付き
4. メンバーの名前の先頭共通部分

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `master.name` | A | B (master 未設定で止まる) | A | A | **採用** |
| VC の `name` | B | B | B | A | 候補 |
| `vc-<master>` | C (`vc` が VC か VPC か読めない) | C | B | C (ノードには prefix を付けない慣用) | 却下 |
| 共通部分 | C | C | C | C | 却下 |

**推奨**: **master の `name` を slug 化し、master がなければ VirtualChassis の `name` を slug 化、どちらもなければ error で止める** (ADR-0002 D6.5 の「サイレント変換禁止」に沿う)。`vc-` 接頭辞は使わない (L1 ノードは prefix なしが規約)。

#### 2c. NetBox の 1 Interface → mlndl の L1 IF + L3 IF

評価対象: L3 側の id の接尾辞

候補:
1. `<l1-id>-l3` (style-guide の例そのまま)
2. `<l1-id>-ip`
3. `<l1-id>-addr`
4. `<l1-id>-l3-<n>` (secondary ある場合)

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `-l3` | A | A | B | A (style-guide.ja.md の推奨そのまま) | **採用** |
| `-ip` | B | C (`ip` フィールド名と重なる) | B | C | 却下 |
| `-addr` | B | B | C | C | 却下 |
| `-l3-<n>` | B | A | C | B (secondary は S3 の加算提案の対象で、今は id で対応するしかない) | 候補 |

**推奨**: **`<l1-id>-l3`**。style-guide.ja.md と一致、`l3` は NetBox にもない mlndl 固有の層概念で衝突がない。secondary は言語側 (ADR-0011 D5 の `ip_secondary`) が加算で入るのを待つのが素直。入るまでは `<l1-id>-l3-2`, `-l3-3` で足し、入ったら 1 本の L3 IF に戻せるようアダプターが報告に残す。

#### 2d. Provider Network の箱の IF

候補:
1. `net-<provider-network-slug>-<site-slug>` (ADR-0017 の例と同じ)
2. `<provider-network-slug>-<site-slug>`
3. `<provider-network-slug>-port-<n>`

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `net-...` | B (`net-` が box の slug に見えるかやや曖昧) | A | B (ADR-0017 で例示済み) | A | **採用** |
| 無印 | A | C (機器の id と IF の id の境目が読めない) | C | C | 却下 |
| `-port-<n>` | B | B | B | B | 候補 |

**推奨**: ADR-0017 の例の **`net-<box-slug>-<site-slug>`** を踏襲する。ADR-0032 (写像) の文中で例を明示しておく (そうしないとアダプターの実装で揺れる)。

---

### 3. NetBox に補足を入れるときの名前

#### 3a. 名前空間 (接頭辞) の付け方

評価対象: NetBox の Custom Field / Tag の名前の接頭辞

候補:
1. `mlndl_` (snake_case)
2. `mlndl-` (ハイフン)
3. `mlndl.` (ドット)
4. なし (`vtep_address` などそのまま)

NetBox の Custom Field の name の制約: **英小文字 + 数字 + 下線のみ** (`^[a-z0-9_]+$`)、Tag の slug は **`[-a-zA-Z0-9_]+`**。

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `mlndl_` | A | A | A (Kubernetes の label prefix、Prometheus の `__` と同じ発想) | A | **採用** (Custom Field) |
| `mlndl-` | A | A | B | C (NetBox の CF の制約で使えない) | 却下 (CF)。Tag では使える |
| `mlndl.` | B | A | B (Java / Python のパッケージ区切り) | C (CF で使えない) | 却下 |
| なし | C | C (NetBox のほかのプラグインの CF と衝突) | C | C | 却下 |

**推奨**: **Custom Field は `mlndl_<key>` (下線区切り)、Tag は `mlndl-<key>` (ハイフン区切り)**。

> **NetBox の規約と mlndl の id 文法のずれ**: NetBox Custom Field の name は下線のみ、mlndl の id はハイフンのみ。両方で同じ概念を書くときは **「NetBox 側は下線、mlndl 側はハイフン」を変換テーブル**で揃える。既に ADR-0002 D6.4 に「アンダースコア `_` → ハイフン `-`」の正規化がある。Custom Field の value を mlndl の id (`vtep-leaf1-leaf2` など) として受け取る分には、ハイフンが value に入るのは NetBox の制約の対象外なので問題ない。**制約が効くのは「キー名」だけ**、を ADR-0031 / 0032 の文中で明示する。

#### 3b. 具体的な Custom Field / Tag の名前

対象 (p0-model-map の §1 の 6 つの決まらないもの):

| mlndl 概念 | Custom Field の候補 | Tag の候補 | 推奨 |
|---|---|---|---|
| VTEP のアドレスと sources | Device の CF `mlndl_vtep_address`、Interface の CF `mlndl_vtep_source: true` (boolean) | Interface に `mlndl-vtep-source` | **CF 方式**。Interface が複数ノードで共有される運用のときは Device 単位の CF が自然 |
| Ethernet Segment (ES) の脚 | Interface / LAG の CF `mlndl_es_id` (string)。同じ値を持つ脚が同じ ES | Interface / LAG に `mlndl-es-<id>` のタグ | **CF 方式**。タグはキー・値を 1 つの文字列に押し込むので grep はしやすいが、`mlndl-es-server1` は NetBox のタグの一覧でソートすると `mlndl-es-*` が束になり、どの脚を指すかの読みが悪い |
| anycast gateway | IPAddress の `role: anycast` が既にある + FHRPGroup の `protocol: other` + CF `mlndl_gateway_mode: anycast_gateway` | Interface に `mlndl-anycast-gateway` | **CF 方式**。`role: anycast` (NetBox 標準) との併用 |
| SVI の VLAN | Interface の CF `mlndl_svi_vlan` (VLAN への参照) | — | **CF 方式**。NetBox の Prefix の `vlan` から推定する案があるが、推定を避けるなら CF が正しい |
| サブ IF のタグ | Interface の CF `mlndl_vlan_tag` (integer 1..4094) | — | **CF 方式**。`untagged_vlan` の `vid` を使う運用と両立させる (CF があればそれ優先) |
| vSwitch | Device として書く (ADR-0030 の `role: vswitch`) + Tag `mlndl-vswitch` でアダプターから拾いやすく | — | **「vSwitch は NetBox の Device として書く」規約** を推奨。NetBox にはホストの中のソフトウェアスイッチを表すモデルがないので、Device に `role: vswitch` + `platform: vmware-vds` などで識別 |

**注意**: NetBox の Custom Field の **オブジェクトタイプの選び方** (CF をどの model に付けるか) で、同じ `mlndl_vtep_address` が Device にも Interface にも付けられる。アダプターが「どの model の CF を見るか」を明示する必要がある。ADR-0032 の規約表で model を列として明示する (この点は dsl-designer / ecosystem-reviewer と揃えて)。

#### 3c. ネストしたデータを Custom Field で書くとき

NetBox の CF には JSON タイプがあるが、人が書くときは誤りやすい。推奨は **フラットなスカラの CF を複数**。たとえば VTEP は 1 つの CF `mlndl_vtep_address` (text) で済ませ、`sources` は Interface 側の CF で逆向きに書く。

---

### 4. 補足の YAML を使う場合のファイル名・トップのキー名

評価対象: アダプター A7 の案 (b)「補足の YAML を重ねる」のファイル名とトップキー

候補:
1. `overlay.yaml` (ファイル名) / `overlay:` (キー)
2. `supplement.yaml` / `supplement:`
3. `netbox-supplement.yaml` / トップは mlndl と同じ区画名で、アダプターが merge
4. `mlndl-overrides.yaml` / `overrides:`
5. `annotations.yaml` / `annotations:`

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `overlay` | B | **C** (`overlay_domains` と衝突。EVPN の「overlay」と重なる重大な多義性) | B | C | 却下 |
| `supplement` | A | A | B | B | 候補 |
| mlndl と同じ区画名 | A | A | A (Kustomize / Helm の overlay と同じ発想だが名前は違う) | A (mlndl の構造にそのまま重なる) | **採用** |
| `overrides` | B | **C** (ADR-0024 でなくした `layer1.nodes[].overrides` と衝突) | B | C | 却下 |
| `annotations` | A | B (Kubernetes の annotation と語が重なるが意味は近い) | B | B | 候補 |

**推奨**: ファイル名は **`netbox-supplement.yaml`** (アダプター固有であることを ファイル名で明示)、中身は **mlndl の YAML と同じ区画名** (`layer2.vteps`, `layer1.ethernet_segments` など) で書く。これは Kustomize の overlay / strategic-merge の発想と同じで、特別なキー名を覚えなくて済む。

```yaml
# netbox-supplement.yaml
ndl_version: "1.0"   # mlndl のバージョンと揃える
layer2:
  vteps:
    - id: vtep-leaf1-leaf2
      sources: [leaf1-lo, leaf2-lo]
      address: 10.0.100.12/32
layer1:
  ethernet_segments:
    - id: es-server1
      members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]
```

重要: トップに **`overlay:` / `supplement:` のキーは置かない**。`overlay_domains` との多義性が強すぎる。「補足の YAML は mlndl の YAML と同じ形で書く」 + 「ファイル名で用途を示す」の 2 点で済ませる。

残る懸念: `netbox-supplement.yaml` と `netbox-output.yaml` を同じリポジトリに置くときの慣用 (ディレクトリ名) は、ADR-0032 の文中で軽く触れる程度でよい。

---

### 5. アダプターの報告の語

評価対象: アダプターが変換の結果を報告する語。mlndl の `error / warning / info` と混同しないか。

候補セット (候補を 1 つずつ比較):

#### 5a. 「変換できずに止まった」

候補: `fatal` / `aborted` / `stopped` / `halted` / `error`

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `fatal` | A | A | A (logging、systemd) | A | **採用** |
| `aborted` | B | A | B | B | 候補 |
| `stopped` | C | B | C | C | 却下 |
| `error` | A | **C** (mlndl の severity `error` と同じ語で、読み手が区別できない) | A | C | 却下 |

**推奨**: **`fatal`** (変換を止めたもの)。これなら mlndl の `error` (バリデーションの severity) と語が重ならない。

#### 5b. 「変換できなかったので捨てた (が変換は続行した)」

候補: `dropped` / `skipped` / `ignored` / `discarded`

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `dropped` | A | A | A (ネットワークの「廃棄」と意味が重なるがここでも廃棄で正しい) | A | **採用** |
| `skipped` | A | B (「見送った」と「捨てた」の区別がつかない) | A | B | 候補 |
| `ignored` | B | C (「無視」は能動の意味になるが、理由があって捨てているので弱すぎる) | B | C | 却下 |
| `discarded` | B | A | B | B | 候補 |

**推奨**: **`dropped`**。報告の文は「<対象> を dropped (理由: ...)」の形にする。

#### 5b'. 「スコープ外なので捨てた」(5b との区別)

候補: `out_of_scope` / `excluded` / `filtered` / `skipped`

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `out_of_scope` | A | A | B | A | **採用** |
| `excluded` | A | A | B | A | 候補 |
| `filtered` | B | C (NetBox の `?filter=` と重なる) | B | B | 却下 |
| `skipped` | B | C | B | B | 却下 |

**推奨**: **`out_of_scope`** (`dropped` と別のステータスとして出す)。`dropped` = 「本来書けるはずなのに情報不足などで捨てた」、`out_of_scope` = 「A4 の範囲の指定で意図的に外した」。

#### 5c. 「推定で埋めた」

候補: `inferred` / `assumed` / `guessed` / `derived`

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `inferred` | A | A | A | B (`derive.py` の "derive" とも読み手の中で近い) | **採用** |
| `assumed` | B | B | B | B | 候補 |
| `guessed` | C (弱すぎる) | A | B | B | 却下 |
| `derived` | B | **C** (`derive.py` の導出 = 書かれた情報からの計算、と語が被る。推定は別物) | B | C | 却下 |

**推奨**: **`inferred`**。p0-model-map にも「推定なしで決まらない」の語が既にあり日本語話者の感覚と合う。「ndl-viz の方針 (推定で埋めない)」を守ることをアダプターでも強調するため、**デフォルトで `inferred` は出さない**、`--infer <種類>` フラグで明示的に有効化する、という運用を ADR-0031 に書くとよい。

#### 5d. ステータスの集合と mlndl severity との並び

| mlndl severity | アダプターの報告の語 | 用途 |
|---|---|---|
| (出力自体が止まる) | `fatal` | 変換を止めた。ADR-0002 D6.5 と ID の文法違反など |
| `error` | — | mlndl の validator が出す severity。アダプターは直接この語を再利用しない |
| `warning` | — | 同上 |
| `info` | — | 同上 |
| (アダプター独自) | `dropped` | 情報不足などで変換から落とした |
| (アダプター独自) | `out_of_scope` | A4 の範囲指定で外した |
| (アダプター独自) | `inferred` | NetBox にない情報を推定で埋めた (既定では出さない) |

**推奨**: アダプターの報告は mlndl の `error/warning/info` の語を**再利用しない**。重なると「NetBox 側のエラーか mlndl の validator のエラーか」を読み手が区別できない。アダプターの report は上の 4 つ (`fatal` / `dropped` / `out_of_scope` / `inferred`) を独自の集合として持ち、各エントリに `(mlndl_id, source_ref, reason)` を添える。

残る懸念: NetBox 側でも `error` の語は広く使われる (NetBox の API エラー、custom field validation エラーなど)。報告の各行の前に **`[netbox-adapter]`** のプレフィックスを付けると読み手の混乱が減る。

---

### 6. パッケージ名・CLI 名

評価対象: アダプターのリポジトリ名・pip パッケージ名・CLI コマンド名

候補:
1. `mlndl-netbox` (pip) / `mlndl-netbox` (CLI)
2. `netbox2mlndl` (pip) / `netbox2mlndl` (CLI)
3. `mlndl-adapter-netbox` (pip) / `mlndl-adapter netbox` (CLI)
4. `mlndl.adapters.netbox` (module path、extras `mlndl[netbox]` 前提)
5. `netbox-to-mlndl` (pip) / `netbox-to-mlndl` (CLI)

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| `mlndl-netbox` | A | A | A (Terraform provider の `terraform-provider-<name>` 慣用と同じ発想) | A | **採用** |
| `netbox2mlndl` | A | A | B (`<src>2<dst>` は shell 文化だが短い) | B | 候補 |
| `mlndl-adapter-netbox` | A | A | B (冗長) | A | 候補 |
| `mlndl.adapters.netbox` | B (extras は A1 で (a) を採ると使わない) | A | B | B | 却下 (A1 (a) 前提なら) |
| `netbox-to-mlndl` | A | A | B | B | 候補 |

**推奨**:
- **pip パッケージ名: `mlndl-netbox`** (別リポジトリ、別パッケージを前提とする A1 (a) に沿う)
- **CLI 名: `mlndl-netbox`** (同じ名前)。サブコマンド `mlndl-netbox export --site tokyo` のような形
- **Python モジュールパス: `mlndl_netbox`** (下線)。pip 名はハイフン、モジュールは下線、Python の慣用

変換の向きが「NetBox → mlndl」なので `netbox2mlndl` も語順としては正しいが、Terraform / Pulumi / backstage などのエコシステム連携の命名は **`<core>-<source>`** が広く定着している (Terraform の `terraform-provider-aws` など)。`mlndl-netbox` を推奨する。

将来 neteye も加わるときに `mlndl-neteye` と並べられる。片方だけ `netbox2mlndl` と命名の形が揺れると困る。

残る懸念: NetBox の公式プラグイン名は `netbox-<name>` (例: `netbox-bgp`)。「NetBox のプラグイン」と「NetBox を読むアダプター」で、同じ `netbox-` 接頭辞を付けると区別しづらい。`mlndl-netbox` のほうが NetBox のプラグイン一覧に紛れ込まない。

---

### 7. NetBox の語と mlndl の語の対応 (多義性の警告)

ADR-0032 で絶対に明示すべき語の衝突を一覧にします。

| 語 | NetBox での意味 | mlndl での意味 | 衝突の重大度 | 扱い |
|---|---|---|---|---|
| **`bridge`** | Interface の type の 1 つ (`type: bridge`)。物理の bridge IF と、別の bridge に属する IF を結ぶフィールド (`Interface.bridge`) | `layer2.bridges` (番号を持たない L2 セグメント、事業者網の中の転送、ADR-0018) | **高** | ADR-0032 の冒頭で明示。NetBox の `type: bridge` を mlndl の `layer2.bridges` にそのまま写すのは誤り。p0-model-map C2 のとおり「vSwitch か `layer2.bridges` か決まらない」 |
| **`role`** | 3 つの別の意味: DeviceRole (`spine` / `leaf` / `server` ...)、IP の role (`loopback` / `anycast` / `vip` / `secondary` ...)、VLAN の role (タグ用途) | `layer1.nodes[].role` (DeviceRole と対応)、`gateway_redundancy[].mode: anycast_gateway` (IP の role と対応)、`link_role` (また別) | **高** | ADR-0032 の用語集に 3 つ別の行で書く。写像:(a) NetBox DeviceRole → mlndl `role` (role-vocabulary.md 参照)、(b) NetBox IP role → mlndl `gateway_redundancy[].mode` などに展開、(c) NetBox VLAN role → mlndl にない (捨てて報告) |
| **`virtual`** | Interface の type `virtual` (サブ IF / SVI / ループバック)、VirtualMachine、VirtualChassis、VirtualDeviceContext | `implementation: vm` (仮想マシン)、過去の `type: virtual` (ADR-0004 で廃止) | **高** | NetBox の Interface `type: virtual` は mlndl の `implementation: vm` ではない (Interface の分類)。写像は p0-model-map §3 の表に従う |
| **`label`** / **`labels`** | Interface などの `label` (API の `label` は人間向けの表示名)、CustomField の `label`、Tag の表示名 | ADR-0002 で予約語化 (`label` はフィールド名として禁止)、`labels` (ノードの多軸分類の map) | **高** | NetBox の Interface の `label` を mlndl の `name` に写す (人間向けの表示名として一致)。`labels` (複数形) の方は mlndl 固有。NetBox の Tag は mlndl の `labels` に写せる (正規化しないと NetBox の Tag の slug と mlndl の labels のキー・値の両方が入れ替わる) が、厳密には「Tag は分類」で「Custom Field は属性」なので、タグを `labels` に、Custom Field を補足 YAML に、と分ける |
| **`tag`** | NetBox の Tag (`tags: [{name, slug, color}]`) | ADR-0002 で予約語 (`tag` をフィールド名として禁止、`vlan_id` / `mpls_label` に明示的に分けた) | 中 | NetBox の Tag を `labels` に写すことは可能だが、Tag の名前が mlndl の id 文法に合わない場合は正規化。衝突は NetBox の Tag `vlan100` と mlndl の `labels: {vlan: 100}` のような取り違えに注意 |
| **`site`** | Site モデル (`name`, `slug`, `region`, `group`, `tenant`...) | `labels.site` (値はサイトの名前) | 低 | NetBox の Site の `name` を mlndl の `labels.site` の値に。NetBox の Site.slug ではなく `name` を使う運用が ADR-0017 D1 で明確 |
| **`parent`** | Interface の `parent` (サブ IF の基盤)、DeviceRole 4.3 の `parent` (階層)、Location の `parent` | `parent:` (Containment、未実装) | 中 | Interface.parent は mlndl の `attaches_to: {interface:}` など、基盤を指す別のフィールドに写す。DeviceRole.parent / Location.parent は mlndl の `parent:` が実装されていないので捨てる |
| **`vrf`** | VRF モデル | `layer3.vrfs`、`layer3.interfaces[].vrf`、トンネルの `vrf` / `transport_vrf` | 低 | 概念は一致。IF と IP で VRF が食い違う問題 (p0-model-map §5) は命名の問題ではない |
| **`interface` / `Interface`** | Interface モデル (DCIM、物理と仮想を 1 モデルで) | mlndl は L1 IF (`layer1.interfaces`) / L3 IF (`layer3.interfaces`) / サブ IF (`layer2.subinterfaces`) / トンネル IF (`layer3.tunnel_interfaces`) に分ける | **高** | ADR-0032 に写像表で明示 (p0-model-map §3 の案を踏襲) |
| **`link_peers` / `connected_endpoints`** | NetBox の Cable path を辿った結果 | mlndl の `L1Link` | 低 | 語が違うので衝突はない。ADR-0032 の用語集に対応を書く |
| **`cluster`** | Cluster (仮想化のクラスタ) | `labels.cluster` (ホストの値、ADR-0030 D10 と label-vocabulary) | 低 | 一致。NetBox の Cluster.name を `labels.cluster` の値に |
| **`platform`** | Platform (OS / バージョン) | `device_type` (抽象キー) | 中 | どちらを `device_type` に写すかは Phase 0 で未決。ADR-0032 で明示 |
| **`identifier`** | L2VPN.identifier (VNI などを入れる慣用) | mlndl にはない語。mlndl は `vni` を直接書く | 低 | NetBox の `identifier` から mlndl の `vni` に転記するときの推定の是非は network-tech の守備範囲 |
| **`termination`** | Cable / L2VPN / Tunnel の終端 | mlndl にはない (トンネルは `source` / `destination_interface`、L2VPN は `vteps` / `sources`、ケーブルは `endpoints`) | 低 | 語を使わない形で写像の説明 |

**ADR-0032 の文中で特に強調すべき点**:

1. **`bridge`, `role`, `virtual`, `label` の 4 語は「同じ語で違う意味」**。写像表の冒頭に警告を置く
2. **mlndl の `interfaces` は 1 対多の写像**。NetBox 1 Interface → mlndl の複数エントリ (p0-model-map §3)。`source_refs` が 1 対多になる主因
3. **`role`** は NetBox 内でも 3 つの意味がある。アダプターの設定でそれぞれ独立に扱う

---

### ADR-0031 / 0032 の用語集 (草案)

ADR-0031 (アダプターの契約と言語側の変更) と ADR-0032 (写像、informative) の冒頭に置く用語集の草案:

| 語 | mlndl での意味 | NetBox での対応する語 (ある場合) | 備考 |
|---|---|---|---|
| **mlndl の id** | トポロジー全体でグローバル一意の機械可読キー (ADR-0002 D1) | NetBox のオブジェクトの PK + object_type の組 | アダプターは NetBox の slug / name / PK から決定的に生成 (ADR-0002 D6) |
| **`source_refs`** | `meta.source_refs`。mlndl の id → 元のシステムの参照 (system / type / id) の一覧 | — | ADR-0002 D6.2 で名前だけ予約されていた語。本 ADR で型と検査を決める |
| **アダプター** | NetBox などから mlndl の YAML を作るソフトウェア | — | 本検討では別のリポジトリ (A1 (a))、別の pip パッケージ `mlndl-netbox` |
| **補足 (supplement)** | NetBox にない情報を mlndl に足すための入力 (Custom Field / Tag / 補足 YAML) | NetBox の Custom Field / Tag | A7 の案。既定では推定で埋めない |
| **`fatal` / `dropped` / `out_of_scope` / `inferred`** | アダプターの報告のステータス | — | mlndl の `error / warning / info` と**別の集合**。語を再利用しない |
| **DeviceRole (NetBox) / `role` (mlndl)** | mlndl: 機器の種類 (spine / leaf / ...、role-vocabulary.md) | NetBox: DeviceRole (slug / name) | 写像表: role-vocabulary.md に NetBox 対応表あり |
| **Platform (NetBox) / `device_type` (mlndl)** | mlndl: 抽象キー (`cumulus_linux` など、CLAUDE.md §8) | NetBox: Platform (slug) か DeviceType | どちらを採るかは ADR-0032 で確定 |
| **Site (NetBox) / `labels.site` (mlndl)** | mlndl: サイトの名前 (ADR-0017、label-vocabulary.md) | NetBox: Site.name (slug ではない) | ADR-0017 D1 に沿う |
| **Interface (NetBox) / `layer1.interfaces` ほか (mlndl)** | mlndl: L1 IF / L3 IF / サブ IF / トンネル IF の 4 種類に分かれる | NetBox: 1 モデル (`type` で場合分け) | 1 対多の写像。p0-model-map §3 |
| **Cable / connected_endpoints (NetBox) / `layer1.links` (mlndl)** | mlndl: 端の機器どうしの 1 本 (ADR-0005 D3-2) | NetBox: 複数の Cable + FrontPort/RearPort で経路、`trace` API | パッチパネルは mlndl には書かない |
| **LAG member Interface (NetBox) / `layer1.lags[].members` (mlndl)** | mlndl: 機器 1 台の LAG (ADR-0023) | NetBox: Interface.lag | — |
| **MLAG / vPC / ESI-LAG / `layer1.ethernet_segments` (mlndl)** | mlndl: 複数の機器の脚を束ねる関係 (ADR-0023) | NetBox: **モデルなし** | A7 の補足 (`mlndl_es_id` CF など) |
| **VirtualChassis (NetBox) / `layer1.nodes` 1 件 (mlndl)** | mlndl: スタックは 1 L1 ノード + 1 LAG (ADR-0023) | NetBox: 複数の Device + VirtualChassis | `source_refs` の 1 対多 |
| **FHRPGroup (NetBox) / `gateway_redundancy` (mlndl)** | mlndl: IF の冗長 (ADR-0011 D4) | NetBox: FHRPGroup + FHRPGroupAssignment | `protocol` の値の写像、anycast は NetBox にない |
| **L2VPN (NetBox) / `layer2.vxlans` + `layer2.vteps` (mlndl)** | mlndl: L2VNI / L3VNI (ADR-0014、ADR-0026) | NetBox: L2VPN + L2VPNTermination | VTEP は NetBox にないので A7 |
| **Tunnel (NetBox) / `layer3.tunnel_interfaces` (mlndl)** | mlndl: 4 種 (gre / ipip / ipsec_vti / wireguard) | NetBox: Tunnel + TunnelTermination | `encapsulation` の値の写像 |
| **Circuit / ProviderNetwork (NetBox) / `role: provider-network` の箱 (mlndl)** | mlndl: 事業者網の箱 (ADR-0017) | NetBox: Circuit + ProviderNetwork | ADR-0017 D7 のとおり |
| **VM (NetBox) / `implementation: vm` (mlndl)** | mlndl: 仮想マシン (ADR-0004) | NetBox: VirtualMachine | ホストは `attaches_to`。vSwitch は Device として書く (NetBox 側の規約) |
| **Tag (NetBox) / `labels` (mlndl)** | mlndl: 多軸分類 (ADR-0009) | NetBox: Tag | 正規化が要る (NetBox の tag.name は自由文字列、mlndl の labels のキーは id 文法推奨) |
| **Custom Field (NetBox) / 補足 YAML または `labels` (mlndl)** | mlndl: 補足として読む | NetBox: Custom Field (キーは `^[a-z0-9_]+$`) | 本 ADR で `mlndl_` 接頭辞を規約 |

---

### まとめ

- **`meta.source_refs`** は現名のまま。中身は `{mlndl_id: [{system, type, id}, ...]}` を推奨
- **id 生成の語彙**は style-guide.ja.md と ADR-0002 D7 に沿う。VLAN のスコープだけ、衝突のときに `-<scope-slug>` を足す規約を ADR-0032 で明示
- **NetBox 側の補足の名前**は Custom Field に `mlndl_` (下線)、Tag に `mlndl-` (ハイフン)。「NetBox は下線、mlndl はハイフン」の変換を規約として書く
- **補足 YAML** はファイル名 `netbox-supplement.yaml`、中身は mlndl と同じ区画名 (`overlay:` 等のキーを置かない)
- **アダプターの報告の語**は `fatal / dropped / out_of_scope / inferred` の 4 つ。mlndl の `error / warning / info` と重ならない集合にする
- **パッケージ / CLI 名**は `mlndl-netbox` (pip) / `mlndl_netbox` (Python module)
- **語の衝突**で特に ADR-0032 の冒頭で警告すべきは `bridge` / `role` / `virtual` / `label` の 4 つ。写像表の前に「同じ語で違う意味」の警告を置く

関連ファイル (絶対パス):
- CLAUDE.md
- docs/decisions/evaluations/netbox-adapter/README.md
- docs/decisions/evaluations/netbox-adapter/p0-model-map.md
- docs/decisions/0002-id-naming-convention.md
- docs/decisions/0028-names-and-types.md
- docs/style-guide.ja.md
- docs/label-vocabulary.md
- docs/role-vocabulary.md
