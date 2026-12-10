## Pass B 報告 — 命名・意味論 (mlndl-linguist)

NetBox アダプターの ADR 草案 2 本 (`docs/decisions/drafts/0031-netbox-adapter-contract.md`・`docs/decisions/drafts/0032-netbox-mapping.md`) を、命名と意味論の観点で横断評価しました。Pass A の S1〜S11 の決定 (`docs/decisions/evaluations/netbox-adapter/passa/summary.md` §3) を覆す事実は見つかりませんでした。ここでは、推奨どおりの決定を前提にしたうえで、**細部の言い回し・語の選び方・表記揺れ・内部一貫性**に残る問題を、具体的な直し文とともに返します。

---

## 1. 報告の 4 語 (`fatal` / `dropped` / `out_of_scope` / `inferred`) の定義

### 1.1 4 語の定義が重なる / 漏れる箇所

Pass A の linguist 報告 5d と ADR-0031 D6 の推奨 A は 4 語を並べたが、**4 語の線引きを本文の定義文で明示していない**。試し書き・Pass B で出てきそうな事象で、どの語に入るかが読み手に決まらないものを挙げる。

| 事象 (Pass A から) | 現草案の暗黙の分類 | 問題 |
|---|---|---|
| **VC のメンバー間で同じ名前の IF を `<name>-fpc<N>` に書き換えた** (0032 D6) | どの語にも属さない (報告だけ) | 書き換えは「捨てた」でも「スコープ外」でも「推定で埋めた」でもない。情報を**変形した**ことを知らせる第 5 の語がない |
| **`untagged_vlan.vid` をサブ IF のタグ番号として読んだ** (0032 D7) | 「報告に明示し補足で上書きできる形に」とある (0032 D7) | 「公式フィールドの値の読みなので推定ではない」(0032 D7・0031 D6 の推奨 A) と言いつつ、推奨の `inferred` は既定で出さず `--infer` で有効化と書いた (0031 D6) ので、この行は `inferred` でも `dropped` でもなく、どの集合にも入らない |
| **IP の `role: anycast` + 同じ IP が複数 IF → `anycast_gateway` に写した** (0032 D8) | 同上。「推定ではない」 | 同上 |
| **VLAN id に `-<scope-slug>` を付けた** (0032 D5) | 「報告で `source_refs` を残すことで追跡する」(0032 Consequences) | 衝突の追加は「書き換え」であり、既定で出さないと id の揺れを追えない |
| **secondary IP を捨てた** (0031 D11-1) | `dropped` | OK |
| **範囲外の Cable を捨てた** (0031 D4) | `out_of_scope` | OK |
| **FHRP の `glbp` / `carp` / `clusterxl` を捨てた** (0031 D5) | `dropped` | OK (= mlndl の語彙にない) |
| **MAC・ESI 値を黙って捨てた** (0031 D5) | **語なし**。報告に出さない | OK (ADR-0022 の明示のスコープ外) |

**問題の中核**: `inferred` は「既定で出さず `--infer` で有効化」としたので、**実際には 3 語 (`fatal` / `dropped` / `out_of_scope`) しか常時は出ない**。そのうえで、S6・S7・S8 のような「変形しながら写した」事象を**どの語にも入れない**まま「報告に明示」と書くと、`[netbox-adapter]` プレフィックスは付くが severity の集合には載らない浮遊の行ができる。Pass B 以降の実装者が「どの severity に入れるか」で迷う。

### 1.2 直し案 — 第 5 の語 `transformed` を足すか、`inferred` の定義を 2 分する

4 基準で比較する。

| 案 | 直感性 | 多義性のなさ | 業界慣用 | 内部一貫性 | 総合 |
|---|---|---|---|---|---|
| **A: `transformed` を 5 語目に** (書き換え・読み替え。既定で出す) | A | A (mlndl の `derive.py` と語が違う) | B (OpenTelemetry Resource processor の `transform` と語は被るが意味は近い) | A | **推奨** |
| B: `inferred` の定義を広げる (「推定」でなく「NetBox にない結論を導出した」) | B | C (「推定ではない」と D7・D8 で書いたのと矛盾) | B | C | 却下 |
| C: `rewritten` | B | A | C (mlndl の中で用例なし) | B | 候補 |
| D: `coerced` | C (日本語話者に遠い) | A | B (型変換の語彙) | C | 却下 |

**推奨は A**。理由は 3 つ。
1. S6 (VC の `fpc` rename)・S5 (VLAN id への scope-slug) は「情報を減らしていない。別の表現に置き換えた」。`dropped` に入れると情報が落ちた印象になり、`inferred` に入れると「NetBox のデータの読み方を推測した」印象になる。どちらも違う
2. S7 (`untagged_vlan.vid` → サブ IF のタグ) と S8 (`role: anycast` → `anycast_gateway`) は、NetBox 側の 1 フィールドを mlndl の別フィールドに**写し替えた**。これも「変形」と最もよく合う
3. mlndl の `derive.py` は「書かれた情報から求める計算」で、アダプターの「NetBox の表現から mlndl の表現への変形」とは**層が違う**。語が被らない方が安全

**ADR-0031 D6 の推奨 A の表に加筆する文案**:

> **5 語の定義** (アダプターの報告はこの 5 語のうち 1 つを `[netbox-adapter] <severity>` の形で持つ):
> - **`fatal`**: 変換を止めた。出力 YAML を作らない (NetBox のモデリング誤り、決定的 id の付け方の違反、補足の衝突)
> - **`dropped`**: 情報不足または mlndl の語彙にない表現なので、対応するエントリを作らずに落とした。範囲の指定とは無関係 (FHRP の `glbp` / `carp`、secondary IP、Interface `type: bridge`、hub/spoke トンネル)
> - **`out_of_scope`**: A4 の範囲の指定で意図的に外した (範囲外の Cable の対向、範囲外の VLAN)
> - **`transformed`**: NetBox の表現と mlndl の表現が 1 対 1 でないので、変換のあいだで**書き換えた**。既定で出す。書き換えが実装の都合でない理由を文に書く (VC メンバーの同名 IF を `<name>-fpc<N>` に、VLAN id に `-<scope-slug>` を足した、`untagged_vlan.vid` をサブ IF のタグ番号として読んだ、`role: anycast` + 複数 IF を `anycast_gateway` に写した)
> - **`inferred`**: NetBox にない情報を**推定で埋めた**。既定では出さず `--infer <種類>` で明示的に有効化したときだけ出す (将来の拡張。1.0 の時点ではどれも該当しない)

この定義にすれば、S7・S8 の「推定ではない」の主張 (0032 D7・D8) と `--infer` の制限 (0031 D6) が両立する。

### 1.3 「推定ではない」の言い回しの統一

ADR-0032 D7・D8 は「推定ではなく公式フィールドの値の読み」と書くが、D7 と D8 で言い回しが揺れている。

| 現状 | 問題 |
|---|---|
| D7: 「`ADR-0011 D11` は L3 IF の分類での名前推定の禁止であり、サブ IF のタグ番号を `untagged_vlan.vid` から取るのはこの範囲ではない (推定ではなく、NetBox の公式のフィールドの値を使う変換)」 | 「推定ではなく」の後の説明が「公式のフィールドの値を使う変換」 |
| D8: 「NetBox の公式フィールドの値の読みであって推定ではない」 | 「値の読み」。D7 は「値を使う変換」 |

**直し**: どちらも「**公式フィールドの値の変換 (`transformed`) であり、`inferred` ではない**」にそろえる。1.2 の 5 語の定義とも整合する。

---

## 2. 補足 YAML のファイル名と専用スキーマのキー名

### 2.1 ファイル名 `netbox-supplement.yaml`

4 基準:

| 案 | 直感性 | 多義性 | 業界慣用 | 一貫性 | 総合 |
|---|---|---|---|---|---|
| `netbox-supplement.yaml` (現行) | A | A | B | A | **採用 (維持)** |
| `netbox-overlay.yaml` | A | C (`overlay_domains` と衝突。ADR-0029) | B (Kustomize) | C | 却下 |
| `netbox-overrides.yaml` | B | C (ADR-0024 でなくした `overrides` と衝突) | B | C | 却下 |
| `mlndl-netbox.supplement.yaml` | B | A | C (ドットを拡張子以外に使うツールは少ない) | C | 却下 |

維持でよい。ただし、**ファイル名の末尾のドット前のセグメントが「そのファイルの役割」を示す**書き方は、`netbox-output.yaml` (アダプターの出力) と並べたときに自然 (linguist 4 の懸念)。将来 `neteye-supplement.yaml` も並ぶ。ADR-0031 D8 の本文にこの並びの意図を 1 行足すとよい。

### 2.2 専用スキーマ (S1 の C 案で採った 2 つの形) のトップキー名

ADR-0031 D8 は本文で例を示していない。試し書きでは `a2-supplement-c.yaml` の中身を見るが、ADR には不明。**本文に例を付けるときのキー名を決める**:

| 対象 | 候補 | 直感性 | 多義性 | 業界慣用 | 一貫性 | 推奨 |
|---|---|---|---|---|---|---|
| SVI の結び付き | `svi_bindings` | A | B (「binding」は VRF binding・BGP policy binding で広く使う) | B | A | **候補 1** |
| 同上 | `svi_vlans` | A | A | B | A (`vlans` と語が揃う) | **候補 2** |
| 同上 | `vlan_attachments` | B | B | B | C (`attaches_to` と似て紛れる) | 却下 |
| サブ IF のタグ | `subinterface_tags` | A | B (「tag」は ADR-0002 で予約語) | B | C (`tag` の予約語と衝突) | 却下 |
| 同上 | `subinterface_vlan_ids` | A | A | A (mlndl の `vlan_id` と同じ語) | A | **推奨** |
| 同上 | `subif_tags` | B | C (ADR-0002 の予約語衝突。`subif-` は推奨プレフィックスだが `subif` 単独は書かない) | C | C | 却下 |

**推奨**:
- SVI: `svi_vlans` (キー名が mlndl のフィールド名 `vlans` と語を揃える。「SVI がどの VLAN に紐づくか」が主題なので素直)
- サブ IF: `subinterface_vlan_ids` (ADR-0002 の `tag` 予約語を避け、mlndl の `vlan_id` と同じ語)

**ADR-0031 D8 の本文に加える例**:

```yaml
# netbox-supplement.yaml
# mlndl と同じ区画名で書く (B の形)
layer2:
  vteps:
    - id: vtep-leaf1-leaf2
      sources: [leaf1-lo, leaf2-lo]
      address: 10.0.100.12/32
layer1:
  ethernet_segments:
    - id: es-server1
      members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]

# mlndl のエンティティに情報を足すだけのもの (A の形。2 キーだけ)
svi_vlans:
  - netbox:
      model: dcim.interface
      pk: 1234
    vlan: vlan-100               # mlndl の VLAN id

subinterface_vlan_ids:
  - netbox:
      model: dcim.interface
      pk: 1235
    vlan_id: 200                 # リンク上のタグ番号 (layer2.vlans への参照ではない)
```

注: `svi_vlans` / `subinterface_vlan_ids` を複数形の名詞句にしたのは、ADR-0028 の「id を持つエントリの一覧は複数形」の流儀に沿わせるため (この 2 つは id を持たないが、同じ流儀でそろえる方が読み手の負担が少ない)。

### 2.3 `netbox:` の型キー名

A の形で NetBox のオブジェクトを指す `{model, pk}` の `model` の値は、linguist 1b で `netbox:dcim.interface` (全小文字、ドット区切り、`object_type` / `content_type` の規約) を推奨した。ADR-0031 D8・D9 の本文にはこの規約が書いていない。**0031 D8 の末尾に 1 行**:

> 補足 YAML の A の形で NetBox のオブジェクトを指すときの `model` の値は、NetBox の `object_type` / `content_type` の規約 (`<app_label>.<model_name>`、全小文字。例: `dcim.interface`・`virtualization.vminterface`) に合わせる。`pk` は NetBox の PK (整数)。

---

## 3. `meta.netbox.*` の名前空間

### 3.1 ADR-0027 D7 との整合

ADR-0027 D7 は「下流のツールはハイフンを含む自分の名前」(`meta.ndl-viz.*`) としていた。ADR-0031 D11-3 は「ハイフンありなしを問わず自分の名前を直下に置く」に広げる提案をした。

**残る問題**: `meta.netbox.*` は**システム名**で、`meta.ndl-viz.*` は**ツール名**。同じ `meta` の下に、**ソース**と**下流ツール**が混ざる。ADR-0031 D7・D11-3 では両者の線引きを明示しない。

4 基準:

| 案 | 直感性 | 多義性 | 業界慣用 | 一貫性 | 総合 |
|---|---|---|---|---|---|
| **A (推奨)**: `meta.netbox.*` (ソース名 = NetBox そのもの) | A | A | A | A | **採用** |
| B: `meta.mlndl-netbox.*` (パッケージ名) | B | A | B (`meta.ndl-viz.*` に揃う) | B | 候補 |
| C: `meta.source.netbox.*` (ソースをさらに括る) | B | A | C (OpenTelemetry Resource `host.*` のような 2 層は珍しい) | B | 却下 |
| D: `meta.sources.netbox.*` (`sources` は VTEP の属性と衝突) | C | C | C | C | 却下 |

**推奨は A の `meta.netbox.*`**。理由:
1. 読み手がたどる軸は「どのソースから来たか」で、ソース名 (`netbox`) が最も直感的
2. アダプターのパッケージ名 (`mlndl-netbox`) は「書いた道具」だが、`source_refs` の `system` は「元のデータの出所」。パッケージ名を使うと将来 NetBox の別のアダプターが来たとき (`nautobot-mlndl`) に、同じ NetBox の後継システム (Nautobot) を別名で指すことになる
3. 試し書き a1-source-refs-option2 で既に valid が確認されている

**ADR-0031 D11-3 に加える文**:

> ADR-0027 D7 の文言に次の規則を足す。**`meta` の直下のキーは、下流のツールのときは「ツールの名前」、ソースのときは「ソースのシステムの名前」を使う**。どちらを採ったかは、`meta` の 1 階下にそのキーが置かれるので読める。アダプターが書く `meta.netbox.*` は「NetBox から読んだ」ことを示し、アダプターのパッケージ名 (`mlndl-netbox`) は使わない。将来 Nautobot からのアダプターが書くときも `meta.nautobot.*` と並べられる。

### 3.2 `meta.netbox.source_refs` の構造

ADR-0031 D7 は「`meta.netbox.source_refs: ...`」とだけ書き、中身の形は未定。linguist 1c で案 B (エントリのリスト) と案 C (mlndl の id → 参照の一覧) を推し、推奨は C (mlndl の id を軸にする) だった。

**残る問題**: 案 B と案 C のどちらを採ったかが ADR-0031 D7 からは読めない。試し書き `a1-source-refs-option2.yaml` を見て判定するしかない。

**ADR-0031 D7 の推奨 B の説明に 1 ブロック足す**:

```yaml
meta:
  netbox:
    source_refs:                                    # mlndl の id → 元の参照の一覧
      leaf1:
        - {system: netbox, type: dcim.device, id: 7}
        - {system: netbox, type: dcim.device, id: 8}   # VC の 2 つ目のメンバー
      leaf1-swp1:
        - {system: netbox, type: dcim.interface, id: 42}
      leaf1-swp1-l3:
        - {system: netbox, type: dcim.interface, id: 42}   # 同じ Interface を別の mlndl id が参照
```

キー名の根拠: `system` / `type` / `id` は linguist 1c の 4 基準で決めた。本文に参照の指示 (「`docs/decisions/evaluations/netbox-adapter/passa/a-linguist.md` 1c 参照」) を足すか、ADR 本文に書くかは Pass C で判断。

---

## 4. `-<scope-slug>` と `-fpc<N>` の接尾辞と ADR-0002

### 4.1 `vlan-100-dc1` が `vlan-<N>` 推奨形の読み方に合うか

ADR-0002 D1 の正規表現: `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`。
- `vlan-100-dc1` のセグメントは `vlan` / `100` / `dc1` で、どれも `[a-z0-9]+` にマッチ。**文法上は適合**
- ADR-0002 D7 は `vlan-<N>` を推奨形とする。validator の `_warn_prefix` は推奨プレフィックス (`vlan-`) の有無だけを見て、プレフィックスの後の形は検査しない (`src/mlndl/validator.py` 1640 行周辺)。`vlan-100-dc1` は `vlan-` で始まるので warning は出ない

**結論**: `vlan-100-dc1` は ADR-0002 D1 / D7 と**衝突しない**。ただし、読み手が `vlan-<N>` のパターンを強く期待するとき、「スコープ入りの `vlan-100-dc1`」と「同じ VID が 2 つあって `-2` が付いた `vlan-100-2`」の両方が併存すると、`vlan-100-<X>` の X が何を表すかの読み分けが要る。

**残る懸念**: ADR-0031 D10 (冪等性) の「衝突の `-N` の採番」(PK 昇順) と、ADR-0032 D5 の「衝突または `(group, vid)` でスコープ指定があるとき = `vlan-<vid>-<scope-slug>`」が、**同じ構文の場所に 2 種類の意味 (`-N` vs `-<scope-slug>`) を割り当てている**。実装者が「`vlan-100-2` と `vlan-100-tokyo` のどちらが優先されるか」を迷う。

**直し案**: ADR-0032 D5 の「`<scope-slug>` の優先順位」のリストに、**4 つ目として「スコープがないまま衝突したときは `-N` (PK 昇順)。これはスコープ付きの `-<scope-slug>` とは別の採番。同じトポロジー内で両者が混ざらない**」を足す。
- スコープあり (Group または Site) → すべて `-<scope-slug>`
- スコープなしで衝突 → すべて `-N`
の二項対立にする。同じ VLAN でスコープありとなしが混在する NetBox は稀だが、報告に `transformed` で出せば読み分けできる。

### 4.2 `-fpc<N>` の Juniper 固有語

4 基準:

| 案 | 直感性 | 多義性 | 業界慣用 | 一貫性 | 総合 |
|---|---|---|---|---|---|
| `<name>-fpc<N>` (現行) | B (Juniper 使いには一発、他ベンダー使いには不明) | B (`fpc` は Flexible PIC Concentrator = Juniper のシャーシのスロット番号) | C (Cisco VSS は `<N>/<interface>`、Arista は `Ethernet<module>/<port>`、Nexus は `Ethernet<module>/<port>`) | C | 却下 |
| `<name>-member<N>` | A | A | A (業界中立。NetBox の `vc_position` も「メンバーの位置」) | A | **推奨** |
| `<name>-vc<N>` | A | B (VC が略語で意味が狭い) | B | A | 候補 |
| `<name>-<device-slug>` (メンバー Device の slug) | A | A | B | A | **候補 (推奨 2)** |
| `<name>-pos<N>` | B | A | C | B | 却下 |

**推奨は `<name>-member<N>`**。理由:
1. NetBox の `vc_position` フィールドは数値で、意味は「VC の中の位置」。Juniper の `fpc` は「物理の chassis スロット番号」で、`vc_position` と意味が完全には一致しない (Junos でも VC の中の論理スロットと物理シャーシの slot は別概念)
2. `member<N>` はベンダー中立で、読み手が機器の種類に依存せず意味を取れる
3. ADR-0011 D3「name は機器上の名前そのまま」の例外であることを明示するなら、Junos 風の `fpc<N>` を入れると「Juniper の機器では機器上の名前に近い」と読める。他ベンダーの機器 (Cumulus の VC、Cisco VSS、Arista MLAG stack) で `fpc` と書くと**機器上に存在しない語**を id に埋め込むことになり、D3 の例外として悪い

**ADR-0032 D6 の表の直し案**:

| 要素 | 現行 | 直し |
|---|---|---|
| 衝突時の IF の `name` | `<name>-fpc<vc_position>` | `<name>-member<vc_position>` (NetBox の `vc_position` が数値で、ベンダー中立)。機器が Junos の VC と判っていれば `device_type` の設定で `-fpc<N>` に書き換えられるようにする (D9 の CF 名と同じ発想) |

### 4.3 secondary IP の `<l1-id>-l3-2` と VC の `-member<N>` のサフィックスの衝突

**懸念**: 両方とも L1 IF の名前の後ろに `-<語><N>` を付ける。将来 `ip_secondary` が入ったとき、`<l1-id>-l3-2` の `-2` と、VC 衝突の `-member2` がどちらも同じ L3 IF の id に並ぶと `leaf1-ge-0-0-member2-l3-2` のような長い id になる。ADR-0002 D1 の 63 文字制限に当たりうる。

ただし現時点 (S9 で secondary は捨てる) では衝突は発生しない。ADR-0033 (`ip_secondary`) で考慮事項に 1 行加えるだけでよい。

---

## 5. ADR-0032 D1 の語の衝突の表 — 漏れと誤り

ADR-0032 D1 の表には `bridge` / `role` / `virtual` / `label` / `interface` / `parent` / `platform` / `identifier` の 8 語がある。linguist Pass A 7 の表には 15 語あり、7 語が落ちている。**落ちている語を、落とすか拾うかを 4 基準で判定する**:

| 語 | NetBox での意味 | mlndl での意味 | 衝突の重大度 | 推奨 |
|---|---|---|---|---|
| **`tenant`** | Tenant モデル (管理・課金の単位) | `labels.tenant` (推奨軸名、label-vocabulary.md) | 低 (概念が一致) | **追加 (低)**: NetBox の Tenant.name / slug のどちらを `labels.tenant` の値にするかは未決 (S11 の slug の判断と並ぶ)。D9 の文言を拡張して「name か slug かのアダプターの判断は `tenant` にも及ぶ」と注記 |
| **`site`** | Site モデル (name / slug / region / group) | `labels.site` (S11 で slug に決定) | 低 | **追加 (低)**: 意味は一致、S11 で slug に決定済み。表の 1 行として「D9 で slug と決めた」を明示する方が読みやすい |
| **`location`** | Site の中の建物・部屋 (Location モデル、階層構造) | mlndl には**なし**。`labels.location` も推奨軸にない | 中 | **追加 (中)**: ネットワーク技術者に「Location」は NetBox の特定の階層を指す。mlndl で「物理の場所」の語を使うときに混同されうる。D2 #38 で CircuitTermination の Region / SiteGroup / Location 終端を `role: provider-network` の箱として扱うので、**NetBox の Location が mlndl の「箱 (`role: provider-network`)」か「捨てる」かの線引き**を D1 で明示する必要 |
| **`cluster`** | Cluster (仮想化のクラスタ) | `labels.cluster` (label-vocabulary.md、ADR-0030 D10) | 低 | **追加 (低)**: 意味は一致。Cluster.name の空白・日本語の正規化 (S11 と同じ問題) を明示 |
| **`tag`** / **`tags`** | Tag (`tags: [{name, slug, color}]`。Taggit ベース) | ADR-0002 で予約語 (フィールド名として禁止) | **中** | **追加 (中)**: 現行表の `label` / `labels` の行に「Tag は `labels` に写せる」と入っているが、`tag` 単独の行がないので検索で引けない。Tag と Label の違い (NetBox の `label` は Interface の人間向け表示名、Tag は分類) を 1 行で |
| **`prefix`** | Prefix (IP の網アドレスと VRF / VLAN / scope) | mlndl には**なし**。L3 IF の `ip` に書く CIDR とは別概念 | 中 | **追加 (中)**: NetBox の Prefix.vlan が B9 の SVI 推定の唯一の手がかり (p0 §2 B9)。mlndl に Prefix に相当する概念がないことを明示 (「アダプターは Prefix を SVI 推定に使わない」の宣言は 0032 D1 の原則の再掲と重ねる) |
| **`termination`** | Cable / L2VPN / Tunnel / Circuit のすべてに `termination` の語を使う (API ではオブジェクト名に `Termination` が付く) | mlndl にはこの語は**ない** (トンネルは `source` / `destination_interface`、VTEP は `sources`、L1Link は `endpoints`、Circuit は箱と L1Link) | 中 | **追加 (中)**: NetBox の `termination` が広義 (端点) で、mlndl は役割ごとに別の語を使う。1 行で「mlndl は使わない」を |
| **`circuit`** | Circuit (回線モデル。`cid` / `commit_rate` / 事業者) | mlndl には**なし** (`L1Link` に `description` で書く。ADR-0017) | 低 | **追加 (低)**: 読み手が「Circuit」と検索するときに引ける行として |
| **`vlan_id`** (NetBox の `vid` / Prefix の `vlan` 参照) | NetBox の `vid` は VLAN の番号。Prefix の `vlan` は VLAN オブジェクトへの参照 | mlndl の `vlan_id` は、サブ IF では「リンク上のタグ番号」で VLAN への参照ではない (ADR-0012 D3)、layer2.vlans では `vid` と同じ番号 | **中** | **追加 (中)**: NetBox の Prefix.`vlan` が VLAN オブジェクトへの FK なのに対し、mlndl の subinterface の `vlan_id` はただの数、という違いを D7 の論点と併せて明示 |

**現状の表の誤り (指摘)**:

- `role` の行: 「VLAN role → mlndl にない (捨てて報告)」は正しいが、**NetBox の DeviceRole 4.3 の `parent` の階層も捨てる**ことは `role` の行にはなく、`parent` の行にある。読み手は「DeviceRole の parent が捨てられる」を 2 ヶ所で引くことになる。**`role` の行の「扱い」に「4.3 の DeviceRole.parent 階層は捨てて報告 (D2 #6 参照)」を 1 行足す**
- `interface / Interface` の行: 「1 対多の写像」で終わっていて、どこを見れば写像があるかの参照がない。**「D3 の表」を明記する**
- `platform` の行: 「D4 の表」とあるが、D4 の表はトンネルの `ipsec-tunnel` の条件で、Platform と関係がない。**正しくは「D2 #7」。直す**
- `label` / `labels` の行: NetBox の `label` を mlndl の `name` に写すとあるが、ADR-0032 D2 #10 Interface の行で `label` は言及していない。**D2 #10 の行に「NetBox の Interface の `label` は mlndl の `name` に写す」を明示**

### 5.1 ADR-0032 D1 の表の直し案

現 8 語 + 追加 9 語 = 17 語の中から、Pass B で**強調する価値がある語**だけを残す (全部足すと表が長くなる)。4 基準の「衝突の重大度」が「中」以上を本文に、「低」は「補足 (混同のおそれは低いが、読み手の検索のため)」として表の下にまとめる、の 2 段構成を推奨:

**本文の表 (衝突の重大度 中以上)**:
- 現行 8 語 (`bridge` / `role` / `virtual` / `label` / `interface` / `parent` / `platform` / `identifier`) + `location` / `tag` / `prefix` / `termination` / `vlan_id`
- `platform` の「D4 の表」→「D2 #7」の誤りを直す
- `role` に「DeviceRole.parent 階層は捨てて報告 (D2 #6)」を足す
- `interface / Interface` に「D3 の表」を明記

**表の下の補足行 (衝突の重大度 低)**:
- `tenant` / `site` / `cluster` / `circuit` の 4 語を 1 段落で「NetBox の名前 / slug のどちらを `labels.<軸>` の値にするかは D9 の規則 (slug) を適用する。概念は一致」

---

## 6. 表記揺れと迷う言い回し

試し書き a1〜a3 と 2 本の ADR を通読して見つけた表記揺れ。

### 6.1 補足 YAML / supplement / overlay

| 場所 | 表記 | 問題 |
|---|---|---|
| 0031 D8 見出し | 「補足の与え方 — 補足 YAML が主」 | 「補足」の語を主に |
| 0031 D8 案 A | 「NetBox のオブジェクトを `{model, pk}` で引く専用スキーマ」 | A の形を「専用スキーマ」と呼んだ |
| 0031 D8 案 B | 「ファイル名 `netbox-supplement.yaml`」 | 英語で `supplement` |
| 0031 D8 結論 | 「トップに `overlay:` / `supplement:` のキーは置かない」 | 2 語を**キー名として**退けている |
| 0032 Consequences | 「補足で vSwitch 化 (ADR-0030)」 | 「補足」= 補足 YAML? 補足の CF? 読めない |

**直し**:
1. 本文の語を「**補足 YAML**」(日本語) と「**補足 YAML / CF / Tag を合わせた『補足』**」の 2 つに分ける
2. ファイル名 `netbox-supplement.yaml` はそのまま (OK)
3. キー名として `supplement:` / `overlay:` を退けた話は本文の後注として残す
4. 「補足で vSwitch 化」のような曖昧な書き方を「**補足 YAML で vSwitch の L1 ノードを足す**」のように具体に

### 6.2 写像 / 対応付け

| 場所 | 表記 |
|---|---|
| ADR-0032 タイトル | 「NetBox → mlndl の写像」 |
| 0032 Context | 「アダプターの実装で参照するための『NetBox → mlndl の写像の表』」 |
| 0032 D2 見出し | 「写像の表 (NetBox 4.7 → mlndl)」 |
| 0032 Consequences | 「ADR-0005 D3-1 末尾の表が今の構文に合う」 |
| 0032 Alternatives | 「D7 代替 (`untagged_vlan.vid` を使わず常に捨てる)」 |

**ほぼ「写像」で統一されている**。例外は `docs/decisions/evaluations/netbox-adapter/README.md` §3 B のタイトル「NetBox のモデル → mlndl の写像 (層ごと)」と「対応表」の両方が同居。ADR 本文は維持、README の「対応表」は「写像の表」に揃えると検索しやすい。

### 6.3 捨てて報告 / dropped / drop

| 場所 | 表記 |
|---|---|
| 0031 D5 表の「捨てて報告」 | 日本語 |
| 0031 D6 「`dropped` は情報不足」 | 英語の報告の語として |
| 0032 D2 の「**捨てて報告**」 | 日本語 |
| 0031 D11-7 「アダプターが読むときに検査する」 | `fatal` に入る (本来は「止める」の意味) |

**4 語とのマッピング**: 日本語の動詞と英語の `fatal` / `dropped` / `out_of_scope` / `transformed` (2 推奨) のどれに入るかを、ADR-0031 D5 の表の右列に加える:

| 区分 (日本語の動詞) | 対応する英語の報告の語 |
|---|---|
| **止める** (出力しない) | `fatal` |
| **捨てて報告** | `dropped` |
| **(範囲外で) 捨てて報告** | `out_of_scope` |
| **黙って捨てる** | (報告に出さない) |
| **変形して報告** (この区分を新設するなら) | `transformed` (1.2 の推奨 A) |

### 6.4 その他の揺れ

- 「**正規化**」vs「**slug 化**」: 0032 D6 と D9 では `slug 化`、ADR-0002 D6.4 では「slug 正規化」。本文を見るときは ADR-0002 の規約が働くので、ADR-0032 でも「ADR-0002 D6.4 の slug 正規化」と参照する形に (D6 の「IF の id: `<vc-node-id>-<normalized-if-name>` (NetBox の IF 名を ADR-0002 D6 で正規化)」の表現を踏襲)
- 「**id の揺れ**」(0032 Consequences) vs 「**衝突で `-N`**」(0031 D10): id の揺れを追う手段として `source_refs` を使うと書いたのに、D10 の「NetBox の PK の昇順で固定」で揺れが起きない保証もあるので、「**NetBox のデータが育った結果、同じ論理対象の id が変わる揺れ**」を具体化する

---

## 7. ADR-0017 D1「サイトの名前そのまま」を slug と読む加筆 (S11) の文言

### 7.1 現状の加筆案 (ADR-0032 D9)

> ADR-0017 D1 の「サイトの名前そのまま」の趣旨は、「`site-tokyo` のような冗長な接頭辞を付けない」ことにあり、Site の名前そのもの (name か slug か) は決まっていない。NetBox の文脈では slug が ASCII の制約下で付けられていて、id 文法とも整合する。ADR-0017 D1 を加筆する (CLAUDE.md の §11 と ADR-0017 D1 の文言に「アダプターからの変換では slug を使ってよい」の注記を足す)。

### 7.2 問題点

1. 「**趣旨は〜ことにあり**」で既存 ADR の意図を事後的に書き換えている印象になる。ADR-0017 D1 は「値はサイトの名前をそのまま書く」(`tokyo`) と明確に言っており、**例の値 `tokyo` は slug の形**ではあるが、本文は `name か slug か` を論じていない。「趣旨」の語で遡及的に解釈を限定するのは誤読を招く
2. 「**アダプターからの変換では slug を使ってよい**」の「よい」は**許可**の意味だが、実装ではアダプターの既定になる。「使ってよい」と「使う」の差が実装者に迷いを生む
3. **手書きのケースの扱いが見えない**。CLAUDE.md §11 にも ADR-0017 D1 にも手書きが前提。アダプター経由のときだけ slug と言うと、同じトポロジーを手書きと NetBox 由来で書いたとき `tokyo` vs `tokyo-dc1` のような差異が出る

### 7.3 直し案

**ADR-0017 D1 への加筆文 (ADR-0032 D9 からの提案)**:

> **D1 加筆 (2026-12-09)**: 値は**サイトを一意に指す識別子を、冗長な接頭辞 (`site-`) なしで**書く。識別子の選び方は書き手に任せる:
> - **手書き**: 読み手に伝わる短い名前 (`tokyo`・`osaka`・`dc1`)。ADR-0002 の id 文法に合わせると、NetBox などからの連携の値と揃いやすい
> - **アダプター経由**: NetBox の Site の **slug** を使う (`east-dc`)。NetBox の `name` には空白・非 ASCII が入りうるため、id 文法に適合する slug を既定にする
>
> 値は参照ではない (ADR-0009 D2) ので、手書きの `tokyo` と NetBox 由来の `tokyo` が同じ値になれば図のサイトの枠として同じ扱いになる。識別子が揃うかは書き手の責任。NetBox の slug と手書きの名前を同じトポロジーで混ぜると、同じサイトが別の枠に分かれるので避ける。

**直しの意図**:
- 「趣旨は〜」で既存の意図を書き換えず、「D1 加筆」として**新しい規約を足す**形にする
- 「使ってよい」(許可) ではなく「NetBox の slug を使う」(既定)、「書き手に任せる」(選択) に二分し、曖昧さを減らす
- 手書きの値と NetBox 由来の値が同じトポロジーで混じらない運用の注意を加える

**CLAUDE.md §11 への加筆**: 同じ趣旨の 1 行:

> サイトは `labels: {site: tokyo}` (値はサイトの名前そのまま。`site-tokyo` としない)。規約で、書かなくても valid。**NetBox アダプター経由では Site の slug が入る (ADR-0032 D9)**。サイト間のリンクは両端の `site` の違いから取り出す

---

## 8. SVI「紐づけ忘れ」warning (ADR-0011 D11「name で分類しない」との整合)

### 8.1 現状

mlndl の validator (`src/mlndl/validator.py` 1647-1655 行):
```python
if iface.attaches_to is None and "vlan" in iface.name.lower():
    errors.append(ValidationError(
        f"layer3.interfaces[{i}].attaches_to",
        f"name '{iface.name}' は SVI に見えますが VLAN に紐づいていません。"
        f"attaches_to: {{vlan: <VLAN id>}} を指定してください (ADR-0011 D3)",
        "warning",
    ))
```

ADR-0011 D11: **「L3 IF の分類は `attaches_to` のキーで決まり `name` では決めない」**。`attaches_to` が `None` の L3 IF は `unattached` に分類され、ループバックとみなさない。

### 8.2 意味論の矛盾の分析

- **分類と助言は別**: D11 は L3 IF の**分類** (` l1_interface` / `lag` / `vlan` / `subinterface` / `unattached`) について「`name` で決めない」と言っている。`attaches_to` が `None` の L3 IF は、validator の分類上は `unattached` のまま。warning の文言は「SVI に見えます」と**書き手の意図**を推測し、「紐づけ忘れ」と**書き手に問いかける**。ここは形式的には分類ではなく助言
- **しかし、助言の根拠は name の推定**: 「name '`Vlan100`' は SVI に見えます」の判定は `"vlan" in iface.name.lower()` で、**名前の文字列に `vlan` が含まれるかだけ**を見る。これは D11 が禁止する「name での分類」と**同じ操作**。severity が `warning` で分類結果を変えないだけで、**根拠の立て方は D11 と矛盾する**
- **実害**: ADR-0032 D2 #19 (「`type: virtual` + parent なし + IP あり」= 既定は `attaches_to` 無し) と Pass A 試し書き a2-core-only の結果 (summary.md §5) で確認済み。アダプターが「SVI かどうかを補足で明示する」設計 (D2 #19・D8) にしても、**mlndl の validator が「SVI に見える」と warning を出す**ので、`--strict` で落ちる

### 8.3 Pass A summary §5 で候補 (1)〜(3) が挙げられていた

- (1) 補足のない SVI はこの warning で知らせる (補足が要ることの合図として使う。`--strict` は通らない)
- (2) アダプターが L3 IF の `name` を変える (ADR-0011 D3 の「name は機器上の名前そのまま」に反する)
- (3) この warning の要否を見直す (ADR-0011 D11 の「name で推定しない」との整合)

### 8.4 命名・意味論の評価

(1)〜(3) の中で、D11 と整合するのは (3) のみ。(1) は warning の意味を「書き手への助言」から「アダプターへの合図」に読み替えるが、**mlndl 本体の validator が NetBox アダプターの事情を知るのは層の分離を壊す** (CLAUDE.md 「mlndl は EVE-NG を知らない。ndl-viz も知らない。純粋な中間フォーマットライブラリ」の原則と衝突)。(2) は ADR-0011 D3 の `name` の原則に反する。

**(3) の採り方**:

| 案 | 直感性 | 多義性 | 業界慣用 | 一貫性 | 総合 |
|---|---|---|---|---|---|
| A: この warning を**削除する** | A | A | B | **A** (D11 と完全に整合) | **推奨** |
| B: warning の文言を「紐づけ忘れ**かもしれません**。意図した書き方なら無視してよいです」に弱める | B | B | B | B | 候補 |
| C: warning を `info` に格下げ | B | A | B | B (`info` は `validate()` の戻り値に含まれず `--strict` でも昇格しない) | **候補 (強)** |
| D: 現状のまま、`--strict` でアダプターの SVI だけ特例を作る | C | C | C | C (層の分離を壊す) | 却下 |

**推奨は A か C**。
- **A の根拠**: D11 は「L3 IF の分類は `attaches_to` のキーで決まり `name` では決めない」と言い切った。この warning は D11 の例外として残っている。validator から消しても、「SVI を書くには `attaches_to: {vlan:}` が要る」は ADR-0011 D3 の例で十分に伝わる
- **C の根拠**: 手書きのユーザーに対する初学者向けの助けとして残す価値がゼロではない。`info` にすれば `--strict` で落ちない (`validate_all()` の `notes` に入る)。アダプターからの出力 (NetBox 由来・補足なし・SVI は捨てて報告) でも `--strict` が通る

**Pass B での意思決定の提案**: この warning の削除 / 格下げは、**ADR-0011 への小さな加筆**として独立に扱うべきで、ADR-0031 や ADR-0032 で決める論点ではない。ADR-0031 D11-6 「ADR-0011 D11 の名前推定の禁止はアダプターにも及ぶ」を**mlndl 本体にも及ぶ**に拡張すれば、この warning の格下げまたは削除が自然な帰結になる。

**ADR-0031 D11-6 の加筆案**:

> ADR-0011 D11「name で推定しない」の原則は、アダプターの変換と、**mlndl 本体の validator の警告**にも及ぶ。validator の警告 `"name '{name}' は SVI に見えますが VLAN に紐づいていません"` (`src/mlndl/validator.py` の `SVI のつもりで VLAN に紐づけ忘れた書き方を拾う` の判定) は、**`name` の文字列 `vlan` を根拠にする**ため D11 と整合しない。`info` に格下げするか削除する。別 ADR で扱う (ADR-0035 の候補とする)。

---

## まとめ (推奨の優先度)

Pass C での反映を推奨する順に:

1. **(高) ADR-0032 D1 の表の直し**: `platform` の「D4 の表」→「D2 #7」の誤り、`role` に「DeviceRole.parent」の 1 行、`interface / Interface` に「D3 の表」の参照。追加 5 語 (`location` / `tag` / `prefix` / `termination` / `vlan_id`) と補足 4 語 (`tenant` / `site` / `cluster` / `circuit`)
2. **(高) ADR-0031 D6 の報告の語を 4 → 5 語に** (`transformed` を足す。既定で出す)。D7・D8 の「推定ではない」の言い回しを「公式フィールドの値の変換 (`transformed`) であり、`inferred` ではない」に揃える
3. **(中) ADR-0032 D6 の `-fpc<N>` を `-member<N>` に**。Juniper 固有語を避け、NetBox の `vc_position` の意味 (VC のメンバーの位置) と素直に対応
4. **(中) ADR-0032 D9 の ADR-0017 D1 加筆の文言を直す**。「趣旨は〜」の遡及解釈を避け、「D1 加筆」として手書きとアダプター経由を 2 分する
5. **(中) ADR-0031 D11-6 を拡張して、SVI 紐づけ忘れ warning の削除 / 格下げを別 ADR (ADR-0035 候補) に送る**。ADR-0011 D11 との整合
6. **(中) 補足 YAML の 2 つの形の例を ADR-0031 D8 本文に書く**。`svi_vlans` / `subinterface_vlan_ids` のキー名を推奨。`{model, pk}` の `model` は `<app_label>.<model_name>` の規約を明記
7. **(低) ADR-0031 D7 の `meta.netbox.source_refs` の構造例を本文に書く**。linguist 1c の案 C (mlndl の id を軸) を推奨
8. **(低) ADR-0031 D11-3 の `meta` 名前空間の文言に「ソース名 / ツール名の線引き」を 1 文**
9. **(低) ADR-0032 D5 の「スコープあり」と「スコープなしで衝突」の二項対立化**。`vlan-100-tokyo` と `vlan-100-2` が同じトポロジーに混ざらない保証
10. **(低) 表記揺れの統一** (6.1〜6.4)。「補足」の語の 2 層の線引き、「対応表」→「写像の表」、日本語の動詞と英語の報告の語のマッピング

決定 S1〜S11 を覆す事実は見つかりませんでした。上記はすべて推奨どおりの決定を前提にした細部の直しです。

参照したファイル (リポジトリ相対):
- `docs/decisions/drafts/0031-netbox-adapter-contract.md`
- `docs/decisions/drafts/0032-netbox-mapping.md`
- `docs/decisions/evaluations/netbox-adapter/passa/summary.md`
- `docs/decisions/evaluations/netbox-adapter/passa/a-linguist.md`
- `docs/decisions/evaluations/netbox-adapter/p0-model-map.md`
- `docs/decisions/evaluations/netbox-adapter/README.md`
- `docs/decisions/0002-id-naming-convention.md` (D1・D6・D7)
- `docs/decisions/0011-layer3-data-plane.md` (D3・D11)
- `docs/decisions/0017-sites-and-wan.md` (D1)
- `docs/style-guide.ja.md`
- `docs/label-vocabulary.md`
- `src/mlndl/validator.py` (SVI 紐づけ忘れ warning の該当箇所 1647-1655 行)
