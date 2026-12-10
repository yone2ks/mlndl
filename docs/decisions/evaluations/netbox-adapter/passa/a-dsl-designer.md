
# DSL 設計者の Pass A 草案 (NetBox 連携)

## 立場の明確化

- 「mlndl は EVE-NG を知らない」(CLAUDE.md §エコシステム内の役割) と同じ厳しさで「mlndl は NetBox を知らない」を守る。アダプターがいくつ増えても、`meta` の未知のキー (ADR-0027 D7) 以外は中間フォーマットに流れ込まない形にする
- 「推定で埋めない」は表示側 (ndl-viz) と同じ方針。アダプターでも、決められない情報を名前から当てて書き込むのはやめ、別の情報源 (補足 YAML / CF / タグ) を要求する

---

## A7 — NetBox にない情報の与え方 (最大の論点)

対象: SVI ↔ VLAN の結び付き、サブ IF のタグ、VTEP、Ethernet Segment、anycast gateway、vSwitch と仮想の線。

### 案の比較

| 軸 | (a) NetBox の CF / タグ | (b) 補足の YAML をアダプターが重ねる | (c) 出力 YAML を人が書き足す | (d) 名前から推定し報告 |
|---|---|---|---|---|
| 単一の情報源 | NetBox に集まる。◎ | NetBox + 補足で 2 つに分かれる。△ | 1 ファイルに閉じる。◎ | NetBox のみ。◎ |
| 再生成で消えないか | ◎ | ◎ | ×。再生成のたびに手で直す | ◎ (出力は毎回同じ) |
| NetBox 側の権限 | NetBox 管理者に CF スキーマを足してもらう必要 (△) | 不要 (◎) | 不要 (◎) | 不要 (◎) |
| 直交性 (NetBox の素直な形から浮かないか) | ○。`cf_vlan_id` 等が増える | ◎。mlndl の構造でそのまま書ける | ◎ | ×。名前の慣習を言語に持ち込む (ADR-0011 D11 と衝突) |
| 試験のしやすさ | △。NetBox が要る | ◎。純粋関数のテストで閉じる | × | ○ |
| 実装の複雑さ | ◎ | ○。重ねる規則と衝突の規則を決める必要 | ◎ | △。名前の規則の寿命が短い |

### 推奨: **(b) を主、(a) を補助。(c)(d) は不採用**

- 構造が要る情報 (SVI ↔ VLAN、サブ IF のタグ、VTEP の `sources`、ES の `members`、vSwitch と仮想の線、FHRP 群) は **補足 YAML (b)**
- NetBox のオブジェクトごとに 1 つのスカラーで足りる軽い情報 (例: `role` を上書き、`labels` の値、補足 YAML の中の `id` の割り当て指示) は **CF / タグ (a)** も許す
- (c) は「NetBox を管理の唯一の源にしない」運用になり、mlndl → NetBox の揺れ戻しを呼ぶ。(d) は ADR-0011 D11 の判断を壊す

### 補足 YAML の形 (具体案)

**mlndl の YAML 断片をそのまま重ねるのではなく、専用スキーマにする**:

```yaml
# netbox-adapter.supplement.yaml (アダプターのリポジトリで定義する入力)
version: "1"                     # 補足スキーマ自身のバージョン
source:                          # 対象の NetBox。取り出した IR と突き合わせるため
  url: https://netbox.example.com
  version: "4.7.6"

# NetBox の参照 → mlndl のフィールド (NetBox 側に置き場所がないもの)
svi_bindings:                    # B9 (SVI ↔ VLAN)
  - interface: {model: dcim.interface, pk: 12345}    # NetBox の Interface を PK で引く
    vlan:      {model: ipam.vlan, pk: 678}           # どの VLAN に属する SVI か
subinterface_tags:               # B8 (サブ IF のタグ番号)
  - interface: {model: dcim.interface, pk: 12399}
    vlan_id: 200
fhrp_anycast:                    # B11 (anycast gateway)
  - interface: {model: dcim.interface, pk: 12345}
    mode: anycast_gateway

# mlndl のエンティティを新しく作る補足 (NetBox にモデルがない)
vteps:                           # C1
  - id: vtep-leaf1-leaf2
    sources: [{model: dcim.interface, pk: 12401}, {model: dcim.interface, pk: 12402}]
    address: 10.0.100.12/32
ethernet_segments:               # C4 (B6)
  - id: es-server1
    members:
      - {lag: {model: dcim.interface, pk: 12501}}    # NetBox の LAG Interface の PK
      - {lag: {model: dcim.interface, pk: 12502}}
vswitches:                       # C2 (ADR-0030)
  - id: vsw-esxi01-prod
    host: {model: dcim.device, pk: 44}               # ホストの Device
    uplinks: [{model: dcim.interface, pk: 12044}]    # vmnic
    ports:                                           # VM の vNIC との線
      - {vm_interface: {model: virtualization.vminterface, pk: 9001}}

overrides:                       # エンティティごとの個別上書き (role / labels 等。エスケープ弁)
  - target: {model: dcim.device, pk: 44}
    role: hypervisor             # NetBox の DeviceRole と違う値を使いたいとき
```

**マージ規則**:

1. 変換は 2 段。まず IR + 補足から mlndl のエンティティを組み立て、最後に mlndl のスキーマで検査する
2. 補足は **「NetBox から見た補足」の語彙** で書く (NetBox のオブジェクトを `{model, pk}` で引く)。mlndl の YAML 断片ではない — 理由: mlndl のフィールドを直接重ねる形にすると、「どのフィールドが NetBox 由来でどれが手書きか」が YAML から読めなくなる。deep merge の規則 (リストの要素の挿入・置換・削除) も複雑化する
3. 衝突 (同じ `id` を NetBox 由来と補足の両方が作る、同じ NetBox PK に 2 つの補足) は **error で止める**。黙って片方を優先しない (ADR-0002 D6.5 と同じ原則)
4. 補足が参照する NetBox の PK が IR にないときも error (範囲外に補足が付いているのは誤り)

**CF / タグの規約** (a の使い方。(b) の一部を NetBox 側に寄せたい利用者のため):

- プレフィックス `mlndl_` を決め打ちし、mlndl コアの `labels` のキーとは別名前空間にする
- 読むのは少数のスカラー: `cf_mlndl_role` (role 上書き)、`cf_mlndl_label_<key>` (labels の値)、`tag:mlndl-anycast-gw`、`tag:mlndl-skip` (捨てる)
- VTEP・ES のような構造が要るものは CF では表せない — (b) に寄せる
- 同じ情報が CF と補足 YAML の両方にあるときは **補足 YAML を優先し、警告を出す** (単一の情報源を復元する手段を残す)

### 未解決

- 補足 YAML の `{model, pk}` を複数ファイルに分割できるようにするか (大規模サイトで 1 ファイルが重い) — 分割機能は 1.0 では入れない方向でよさそう
- 補足 YAML の `id` 指定が ADR-0002 D1 に違反したときのエラーの出し方 (補足の行番号を添えられるか)
- NetBox 側の `custom_object_type` (NetBox Labs の実験機能) を将来 (a) の構造的な代替にできるか — Pass B で見送り

---

## A3 — 入力の形 (IR と純粋関数)

### 案の比較

| 案 | 中身 |
|---|---|
| (I) NetBox REST の応答の JSON を並べたもの | `{"dcim.device": [...], "dcim.interface": [...], "dcim.cable": [...]}`。NetBox のフィールドがそのまま |
| (II) アダプター独自の正規化した IR | 事前計算 (経路の畳み込み、ID 正規化、`ipam.ipaddress` の IF 付け替え) 済み。NetBox のバージョン差は IR へ落とす時点で吸収 |

### 推奨: **(II) 独自の正規化した IR**

### IR の形 (案)

```json
{
  "schema": "mlndl-netbox-ir/1",
  "source": {"url": "https://netbox.example.com", "version": "4.7.6", "fetched_at": "2026-12-09T10:00:00Z"},
  "objects": {
    "dcim.device":    [{"pk": 1, "name": "leaf1", "site": 2, "role": 3, "virtual_chassis": null, ...}],
    "dcim.interface": [{"pk": 12345, "device": 1, "name": "swp1", "type": "25gbase-x-sfp28",
                        "lag": null, "parent": null, "bridge": null, "mode": "tagged",
                        "untagged_vlan": 100, "tagged_vlans": [200, 300], "mac_address": null,
                        "mgmt_only": false, "mark_connected": false, "cable": 5001}],
    "ipam.vlan":      [...],
    "ipam.ipaddress": [{"pk": 7001, "address": "10.1.0.1/31", "vrf": null, "assigned_object_type": "dcim.interface", "assigned_object_id": 12345}],
    ...
  },
  "derived": {
    "cable_endpoints": {"5001": [{"model":"dcim.interface","pk":12345}, {"model":"dcim.interface","pk":12346}]},  // CablePath の畳み込み結果
    "trace_intermediaries": {"5001": [{"model":"dcim.frontport","pk":44}, ...]},                                   // 経由した盤 (description に入れる元)
    "ips_by_interface": {"12345": [7001, 7002]},
    "fhrp_assignments_by_interface": {"12345": [{"group": 55, "priority": 100}]},
    "vc_members": {"2": [{"device": 11, "position": 1}, {"device": 12, "position": 2}]},
    "l2vpn_terminations": [...]
  }
}
```

### 理由

- **変換関数は純粋関数にできる** — `transform(ir: IR, supplement: Supplement) -> (MLNDLTopology, Report)`。NetBox なしで単体テストできる (fixture 化が容易)
- **CablePath は NetBox 側で計算されている** (Phase 0 §1-5)。畳み込みは取り出し層の責務。`trace_intermediaries` を `derived` に保持して盤を `description` に入れる (ADR-0005 D3-2)
- **NetBox のマイナー差 (4.5 の PortMapping、4.6 の `cluster` 任意化) は取り出し層で吸収**。IR の `schema: "mlndl-netbox-ir/1"` に版を付けて、変換層は IR のバージョンだけを読む
- `objects` は NetBox のフィールドそのまま。`derived` に事前計算を分けることで「NetBox の追加モデルは `objects` に、新しい事前計算は `derived` に」の分担が読める

### 未解決

- `derived` の計算をどこまで取り出し層でやるか (純粋化の境界)。IP ↔ IF の逆引きまでは取り出し層でよいが、`fhrp_anycast` の判定は補足 YAML を見るので変換層に残す
- IR のバージョニング (`mlndl-netbox-ir/1`) をどこの ADR で決めるか — アダプターのリポジトリの README でよい (mlndl の規範ではない)

---

## A5 — 失敗の扱いと報告

### 線引きの原則

| 区分 | 線 | 例 |
|---|---|---|
| **止める (error)** | id が決まらない / 参照先が範囲内にあるべきなのに欠落 / mlndl のスキーマで error になる値 / 補足 YAML の衝突 | ID 正規化後も ADR-0002 D1 に合わない名前 (D6.5)。範囲内の Device を指す Cable の対向が見つからない。補足 YAML の衝突 |
| **捨てて報告 (warning)** | NetBox で表現できているが mlndl の語彙に写せない (mlndl の規範のスコープ内の情報が落ちる) | FHRP の `glbp` / `carp` / `clusterxl`、入れ子 LAG、`tagged-all` + スコープが決まらない、Tunnel の `ipsec-transport` / `l2tp`、VDC |
| **黙って捨てる** | ADR で明示的にスコープ外 (ADR-0022) | MAC、ESI の値、LACP system-id、domain_id、DF |

**原則 1**: 「黙って捨てる」のリストは ADR-0022 と ADR-0030 D7 の二つにしか根拠を持たせない。曖昧な場合は warning に倒す (「黙って捨てる」は後から戻せない)

**原則 2**: ADR-0002 D6 の決定的 id が付けられない場合は、error で止まる (ADR-0002 D6.5 の「サイレント変換禁止」と同じ)

**原則 3**: 範囲の縁 (A4) で起きる欠落 — 範囲外の Device を指す Cable は、トポロジー外の相手として書く構文が L1 リンクにないので、**捨てて warning**。BGP の「範囲外は `{address, local_as}` で書く」(ADR-0010) は Cable にはない

### 報告の形

mlndl の `ValidationResult` と同じ構造にする (ただし別の `AdapterReport` 型にする — mlndl の `ValidationResult` は変換後のトポロジーの検査、アダプターの報告は変換そのものの記録で、意味が異なる)。severity と出力形式を揃えると CI で同じパイプラインに流せる。

```yaml
# report.yaml (アダプターが出す)
schema: "mlndl-netbox-report/1"
source: {url: "https://netbox.example.com", version: "4.7.6"}
errors:
  - code: id-not-derivable
    severity: error
    source: {model: dcim.device, pk: 99}
    message: "Device の name 'サーバー#01' は ADR-0002 D1 の文字セットに合わず、正規化しても id を決められません。NetBox の name を直すか、supplement.yaml の overrides で id を指定してください"
warnings:
  - code: fhrp-protocol-unsupported
    severity: warning
    source: {model: ipam.fhrpgroup, pk: 55, protocol: glbp}
    target: null                          # mlndl に作らなかった
    message: "FHRP の protocol=glbp は mlndl の gateway_redundancy に値がありません。捨てました"
  - code: tagged-all-without-scope
    severity: warning
    source: {model: dcim.interface, pk: 12399}
    message: "Interface の mode=tagged-all で VLAN Group のスコープが決まりません。VLAN への展開を捨てました。tagged に直すか、supplement.yaml で展開先を書いてください"
notes:
  - code: patch-panel-folded
    severity: info
    source: {model: dcim.cable, pk: 5001}
    target: {entity: link, id: link-leaf1-core1}
    message: "FrontPort/RearPort 2 枚を経由。経由した盤を description に書きました"
```

- `source` は NetBox のオブジェクト、`target` は mlndl の id — どちらで原因を追えるようにする
- mlndl の `path` に相当するのは `source` と `target` の組
- `code` は機械読み可能。warning の個別抑止は 1.x 以降で加算

### 未解決

- `source` が複数ある場合 (VC の 1 対多、Cable の両端) の表現 — 現時点では `sources: [...]` に拡張してよい
- アダプターの報告から mlndl の `ValidationResult` への「追認」の仕組み — 1.0 では分けたままにし、同じ CLI で両方を流すだけで十分

---

## A6 — `meta.source_refs` の扱い

### 案の比較

| 案 | 中身 | 1.0 の前に入れる? |
|---|---|---|
| (a) 言語の規範キーに昇格 | `meta.source_refs: {mlndl_id: [{model, pk}]}` を型として定義し、ADR-0002 D6.2 の「先送り」を解消 | 1.0 の前に入れる |
| (b) `meta` の下の別名前空間 (加算) | `meta.netbox.source_refs: ...` を 1.x で加算。言語は型を定義しない | 1.0 の後の 1.x で加算 |
| (c) アダプターの別ファイル | mlndl の YAML には書かず、別ファイル (`sidecar.yaml`) で mlndl の id ↔ NetBox PK を持つ | 1.0 では未決 |

### 推奨: **(b)** — 1.0 の前に規範として入れない。`meta.netbox.source_refs` として 1.x で加算

### 理由

1. **`meta` は ADR-0027 D7 で「未知のキーを受け付ける」唯一の区画**。下流のツールが `meta.ndl-viz.*` を置くのと同じ流儀で、アダプターが `meta.netbox.*` を置ける。言語の規範にしなくても現状の `Meta(extra="allow")` で書ける (`src/mlndl/schema/topology.py` は既に `extra="allow"`)
2. **ソースが NetBox だけとは限らない**。将来 neteye / NetBox Labs の Diode / 手書き YAML + アダプターの合成 が出てきたとき、規範の `source_refs` の型を変える (= 2.0 が要る) のは高くつく。`meta.<adapter-name>.source_refs` にしておけば、アダプターごとに独立に進化できる
3. **1 対多の形は 1.0 の前に固めるには早い** — VC の 1 対多 (Device 複数 → L1 ノード 1 つ)、NetBox の 1 Interface → mlndl の L1 IF と L3 IF の 1 対多。mlndl の値を `list[{model, pk}]` にすれば両方に対応できるが、「同じ NetBox の PK を 2 つの mlndl id から指す」は今の p0-model-map §6 S6 でも疑いの印のまま。Pass B で実データで触って形を確かめた方がよい
4. **1.0 の前に入れるべきもの (ADR-0027 の「1.0 の前に必須になるもの」) に相当しない** — 加算なら 1.x でいつでも足せる。改名・意味の変更が要らない型なので、1.0 を遅らせる理由がない

### 型の案 (1.x で加算するとき)

```yaml
meta:
  name: dc-spine-leaf-lab
  network_types: [l1-physical, l2-network]
  netbox:                                  # アダプター名前空間 (未知のキー OK)
    source: {url: "https://netbox.example.com", version: "4.7.6"}
    source_refs:                           # mlndl の id → NetBox のオブジェクト (list なので 1 対多)
      leaf1-swp1:      [{model: "dcim.interface", pk: 12345}]
      leaf1-swp51:     [{model: "dcim.interface", pk: 12346}]
      leaf1-swp51-l3:  [{model: "dcim.interface", pk: 12346}]  # 1 Interface → 2 エントリ
      leaf-stack-1:    [{model: "dcim.device", pk: 11}, {model: "dcim.device", pk: 12}]  # VC
```

### 未解決

- 下流のツール (ndl-viz) が `meta.netbox.source_refs` を使う運用が固まったら、1.x の加算で mlndl の規範キーに昇格させるか (2.x でも遅くない)
- `meta.<adapter-name>` の `<adapter-name>` の値の規約 — ADR-0027 D7 は「下流のツールはハイフンを含む自分の名前」としているので `netbox` (ハイフンなし) はアダプターもハイフンなしでよいが、`netbox-adapter` を使うなら ADR-0027 の文言を直す。細かい議論は ADR-0031 に送る

---

## A8 — 冪等性

ADR-0002 D6.1 の「同じ入力から同じ YAML (バイト単位)」を守るため、DSL 側で決めておくこと:

### 並び順の規約 (出力の YAML)

| 対象 | 並び |
|---|---|
| トップレベルのキー | `ndl_version` → `meta` → `layer1` → `layer2` → `layer3` → `control_plane` (CLAUDE.md のサンプルと同じ) |
| 各区画のコレクション | `layer1`: `nodes` → `interfaces` → `links` → `lags` → `ethernet_segments`。`layer2`: `vlans` → `bridges` → `overlay_domains` → `vteps` → `vxlans` → `subinterfaces` |
| エンティティの並び | `id` 昇順 (ASCII の自然順)。例外: `layer1.interfaces` は `(node, name)` の組で昇順 (読みやすさ重視) |
| 各エンティティの中のキーの並び | `id` → `name` → 構造的なキー (`node` / `endpoints` / `members` / `attaches_to` など) → `labels` → `description` |
| `endpoints` (ADR-0006 の無向リスト) | 常に id 昇順で書く |
| `address_families` | 定義順 (`ipv4_unicast` → `ipv6_unicast` → `vpnv4` → `vpnv6` → `l2vpn_evpn` の順) |
| 補足 YAML からの補完が出力に流れ込むとき | NetBox 由来の値と区別せず、同じ並び順の規則に従う |

### ID の決め方の追補 (ADR-0002 D6 の運用)

- アダプターは `<model>:<pk>:<field>` のような NetBox 内部の値を id に混ぜない (ADR-0002 D4 で id は変更非推奨なので、NetBox の PK が変わると id が変わってしまう)
- 衝突のときの `-N` は、ソートキーを「NetBox の PK の昇順」に固定する (A/B の両方で同じ名前のとき、PK の小さい方が `-2` にならないのは不安定)。p0-model-map の S6 と関連
- VC は `master` の Device の name から id を作る。`master` 未設定は error で止める (推定で先頭を master にしない)

### 未解決

- `labels` のキーの並び (辞書順) を規範にするか — 1.0 の前の `docs/exporter-cytoscape.md` に合わせる方向 (出力の規範キーの一覧と並び順の規則)
- CLAUDE.md のサンプルと `docs/reference/` の並び順が食い違わないかの棚卸し — Pass B の試し書きの中で example-author に確かめてもらう

---

## A1 / A2 / A4 (DSL 観点の指摘のみ)

### A1 別リポジトリ (既定どおり)

- 「mlndl はソースを知らない」の境界を守る点で正しい。mlndl の `src/` に NetBox 固有のコードが入らない
- 言語側で要るのは「`meta` が未知のキーを受け付ける境界」の明文化 (ADR-0027 D7 で既に書かれている)
- NetBox のプラグイン (c 案: NetBox 内から書き出す) を後から足すときも、同じアダプターの Python API を呼ぶ形にすれば、入出力の契約は 1 本に保てる

### A2 片方向

- 両方向にすると mlndl → NetBox の意味論を決める必要がある (mlndl の情報量は NetBox より狭い場所もあれば広い場所もある。例: mlndl の VTEP は NetBox にモデルがない、逆に mlndl は MAC を書かない)。1.0 では片方向で割り切る

### A4 範囲の選び方

- 範囲の外の機器につながるケーブルは「捨てて warning」(A5 の原則 3 を参照)
- 範囲外の BGP の相手は、ADR-0010 の「トポロジー外は `{address, local_as}`」で書ける — 範囲外の機器の相手も、session の相手としては書ける
- 範囲の指定は「site 名の集合」「tag の集合」「tenant 名の集合」「Device の id の集合」の **OR の和集合** でよい。範囲内の Device が指す VLAN / IP / VRF / Cable の対向は自動で含める (transitive)。Pass B で範囲外の縁の挙動を確かめる

---

## ADR-0031 の Decision に入れるべき項目

1. **置き場所**: アダプターは別のリポジトリ・別の pip パッケージ。mlndl は NetBox を知らない
2. **向き**: NetBox → mlndl の片方向
3. **入力の形**: 取り出し層が IR (`mlndl-netbox-ir/1`) に落とし、変換層は IR + 補足 YAML を純粋関数で mlndl のトポロジーに変換する
4. **IR の責務**: CablePath の畳み込み、IP ↔ IF の逆引き、VC メンバーの集約、FHRP 割り当ての IF への逆引きは取り出し層で事前計算する
5. **補足情報**: 専用スキーマの YAML (`netbox-adapter.supplement.yaml`)。NetBox のオブジェクトを `{model, pk}` で引く語彙で書く。NetBox の CF/タグは軽い情報 (role の上書き・labels の値・skip) に限って読む
6. **補足の衝突**: 同じ `id` を複数の情報源が作る、同じ NetBox PK に複数の補足が付く場合は error で止める (ADR-0002 D6.5 の原則)
7. **失敗の 3 区分**: 止める (error) / 捨てて報告する (warning) / 黙って捨てる (スコープ外 — ADR-0022・ADR-0030 D7 に根拠を持つものだけ)
8. **報告の形**: 機械読み可能な YAML (`mlndl-netbox-report/1`)。severity は mlndl の `ValidationResult` と揃え、`code` / `source: {model, pk}` / `target: {entity, id}` / `message` を持つ
9. **冪等性**: 出力の YAML の並び順の規範 (トップレベル・コレクション・エンティティ・キー)、`endpoints` の無向リストの表記の規約、`-N` のソートキー
10. **`source_refs` の扱い**: 言語の規範には **入れない**。`meta.netbox.source_refs: {mlndl_id: [{model, pk}]}` として 1.x で加算。言語側の変更は要らない (`Meta` は既に `extra="allow"`)
11. **言語側の変更**: Pass A の時点で 1.0 の前に要るものは **なし**。Pass B で実データに触って例外が見つかれば、個別に ADR で決める (ADR-0027 D7 の `meta` の名前空間の規約を直すかどうかも Pass B 待ち)
12. **範囲の縁**: 範囲外の機器につながるケーブルは捨てて warning。範囲外の BGP の相手は ADR-0010 の「トポロジー外の相手」構文で書く
13. **ADR-0005 D3-1 末尾の表の差し替え**: Phase 0 §3 の案で置き換える (informative の直しのみで、言語の変更ではない)
14. **ADR-0011 D11 の名前推定の禁止はアダプターにも及ぶ**: `name: "Vlan100"` などから SVI と判定しない。SVI は補足 YAML か CF で明示する

---

## Phase 2 以降への申し送り (DSL 観点)

- 1.x で `meta.netbox.source_refs` の加算が固まったら、1.x の加算で mlndl の規範キーに昇格させるかを ecosystem-reviewer と検討する (2.x でも遅くない)
- `netbox-bgp` / `DanSheps/netbox-routing` のプラグインから制御プレーンを読む段階 (実装 3) で、プラグインごとの IR への追加項目が増える。IR のバージョニングを使う (`mlndl-netbox-ir/1.1`)
- 補足 YAML のスキーマ (`mlndl-netbox-supplement/1`) もアダプターのリポジトリで版管理する。mlndl 本体の `ndl_version` とは独立
- 1.x で `labels` のキーの軸を構造化構成子に昇格させる議論 (CLAUDE.md §10 の未解決) が進んだら、NetBox の Tag と CF の対応を見直す
- アダプターの冪等性のテストは「同じ IR + 同じ補足 → バイト単位で同じ YAML」を CI で守る。mlndl の 1.x のマイナー更新で並び順の規範が変わったら、アダプター側の期待値も直す
