## 評価対象

ADR-0031 (NetBox アダプターの契約)・ADR-0032 (写像、informative) の Pass B 評価を DSL の構造と直交性の観点で行う。
Pass A の割れた論点 S1〜S11 は 2026-12-09 に利用者が推奨どおりに決まっており、この決定は尊重する。覆す必要がある事実は見つからなかった。

---

## 1. 補足 YAML (S1) の合成の意味の詰め

### 現状の草案で読み取れること

- ADR-0031 D8 の決定「B を本線、SVI バインディングとサブ IF のタグだけ A の形」。
- 合成は「同じ id のエントリを複数の情報源が作ったときは全置換」(D8 の「合成の規則」の 2 と「部分上書きか置換か」)。

### 既存 IaC 言語との比較

- **Kustomize の strategic merge patch**: Kubernetes のリソースを `{apiVersion, kind, metadata.name}` で特定し、同じオブジェクトは「最小の key 集合で特定して、フィールド単位で merge する」。リストは `patchStrategy: merge` + `mergeKey` の宣言で、デフォルトは置換。
- **JSON Merge Patch (RFC 7386)**: 値が `null` のときにだけキーの削除を表す。それ以外は上書き (配列は丸ごと置換)。
- **Terraform の `override.tf`**: ファイル名の suffix で「上書き」であることを表し、resource 単位で block ごとに merge。宣言のない resource は生成しない。
- **nrx (既存の NetBox → NDF コンバーター) の `platform_map.yaml`**: スカラーの対応表のみで、構造的な補足は持たない。

いずれも「特定子 + 合成規則」の 2 点を決めているが、特定子をオブジェクトの種類 (K8s)・ファイル名 (Terraform)・リソース型 + name (nrx) と、何で特定するかが違う。**MLNDL の決定「id で特定」は Terraform と Kustomize の中間で、id が決定的生成 (ADR-0002 D6) であるおかげで特定子が 1 つに収斂する**ので、既存 IaC よりシンプルに書ける。これは正しい選び方。

### 詰めるべき不足 (ADR-0031 D8 を Pass C で以下に補強することを推奨)

| 問 | 推奨 | 理由 |
|---|---|---|
| 全置換の単位は? | **エントリの id 単位** (区画全体ではない) | 区画単位にすると「補足に書かない区画は NetBox 由来のまま、書いた区画は丸ごと置換」になり、`layer2.vlans` のような大きい一覧を一部置き換える現場で破綻する。Kustomize の strategic merge と同じ発想。D8 の推奨 C で選んだ「mlndl と同じ区画名」と整合する唯一の読み方 |
| 補足で消す手段の要否 | **1.0 では入れない**。必要なら NetBox 側で消すか、`skip` CF (D9 で言及済み) で捨てる | JSON Merge Patch の `null` 削除を入れると「削除の null」と「値を書かない (= 現状維持)」が区別できず、D8 の全置換の読み手にも混乱を招く。1.x の加算で `remove:` キーを足す余地は残る |
| 補足が NetBox 由来でない新しい id を足すとき | **足せる** (VTEP・ES・vSwitch はこの用途が本線) | ADR-0031 D8 の案 B の主用途がこれなので、明示的に認めることを本文に書く。報告は `source` が補足ファイルの行番号 |
| 補足が NetBox 由来の id を指すとき | **全置換** (D8 の推奨どおり)。ただし「指す側」(例: SVI バインディングの `interface:`) と「作る側」の区別が要る | S1 の例外である「SVI バインディングとサブ IF のタグ」は専用の形 (案 A の `{model, pk}`) で「NetBox の対象を指して値を足す」役割。これは mlndl のエントリの id を直接作らない。Pass C で「専用の形は指すだけ、mlndl のエントリの新規作成・全置換は区画名側」と線を引く |
| 競合を error にする条件 | 2 つあれば十分 (D8 の 2・3 で書いてある) | (1) 同じ mlndl id を NetBox 由来と補足の両方が作る (2) 同じ NetBox PK に補足が 2 つ付く。この 2 つは「指す側」と「作る側」の両方で同じ原則 |
| 専用の形 (SVI バインディング・サブ IF のタグ) の書き方 | **mlndl と同じキー名で「指す側」だけを部分的に書く**。`{model, pk}` を避ける折衷が可能 | 下記の推奨参照 |

### 専用の形について具体的な推奨 (Pass C の素案)

Pass A で dsl-designer が提案した専用の形は `{interface: {model: dcim.interface, pk: 12345}, vlan: {model: ipam.vlan, pk: 678}}`。これは `{model, pk}` を補足 YAML の 2 箇所 (作る側と指す側) で混ぜる案だった。D8 の推奨 C で「本線は mlndl と同じ区画名」と決めた後では、**`{model, pk}` は作る側には要らない** (本線 B で id を書けば済む)。残る必要は「NetBox の Interface を指して足す」だけ。

したがって次の形を推奨する:

```yaml
# netbox-supplement.yaml
layer2:
  vteps: [...]            # 作る側は mlndl と同じ区画名 (B)
  overlay_domains: [...]
layer1:
  ethernet_segments: [...]
  nodes: [...]            # vSwitch を足す
netbox:                   # 専用の形 (A の生き残り) はここに集める
  svi_bindings:
    - interface: {dcim.interface: 12345}   # or 生成される mlndl id を直接: {mlndl_id: leaf1-vlan100}
      vlan: vlan-100                        # mlndl 側は id で引く
  subinterface_tags:
    - interface: {dcim.interface: 12399}
      vlan_id: 200
```

推奨の根拠は 3 点:

1. **専用の形を 1 つの区画 `netbox:` に集める** — トップに `supplement:` を置かない (linguist 4) は守る。`netbox:` は「NetBox 固有の中継」であることが名前で読め、ADR-0031 D11-3 の `meta.netbox.*` と同じ名前空間ルール (`netbox`) で頭を揃えられる
2. **`{model: dcim.interface, pk: 12345}` を `{dcim.interface: 12345}` に畳む** — mlndl の `attaches_to` の 1 キー形式 (`{interface: leaf1-swp1}` のキー名が種類を示す。ADR-0001 D8) と同じ発想。学習コストを最小化
3. **mlndl 側を指すときは mlndl id で引く** — `vlan: vlan-100` と書けるのは、id が決定的に生成される (ADR-0002 D6) ため。「NetBox の pk で 2 回指すより、mlndl の id で指す方が人間にも読みやすい」。補足を書く人は、生成される mlndl の id を事前に知ることになる。これを許すと Terraform の `terraform_remote_state` のように「別の工程の出力を名前で参照する」感覚で書ける

### 直交性チェック

- D8 の推奨 C は「本線 B + 例外 A」で 2 つの形が並ぶ。直交性の懸念は linguist も Consequences で指摘済み。上の推奨 (`netbox:` 区画に集める) で「どちらに書くか」の判断を「エントリの id を作りたいか / 既存を指したいか」の 1 つに絞れる
- `meta.netbox.source_refs` (ADR-0031 D7 B) と補足 YAML の `netbox:` 区画は、「言語に流れ込むデータ」と「変換の入力」で向きが逆。同じ `netbox` の名前空間を使っても、`meta` の下か独立ファイルかで区別できる。Pass C でこの 2 つの関係を 1 段落書くことを推奨

---

## 2. IR と純粋関数・冪等性 (ADR-0031 D3・D10)

### バージョンの付け方

ADR-0031 D3 で `mlndl-netbox-ir/1` と決まっている。これで足りているが、Pass C で以下 2 点を補強することを推奨:

- **IR のバージョンは mlndl の `ndl_version` と独立** (D3 で明記済み)。これは Kubernetes の `apiVersion` と `kubectl` のバージョンが独立なのと同じで、良い選び方
- **破壊的な変更は `mlndl-netbox-ir/2`、加算は `mlndl-netbox-ir/1` のまま** を 1 行書き加える。ADR-0027 の「1.x で加算、2.0 で破壊」と同じ流儀をアダプターにも持ち込むことを示す

### 出力の並び順の規則 (ADR-0031 D10)

表としては網羅されているが、直交性の観点で 1 点詰めが要る:

- **`-N` のソートキーの規範が「NetBox の PK の昇順」** (D10 の最下行) は、冪等性に効くが、**NetBox のデータが育つと id が変わる**。例: 同じ vid の VLAN が今は 1 つ (`vlan-100`)、将来もう 1 つ足されて `vlan-100` と `vlan-100-east` になる (ADR-0032 D5 の推奨 C)。Pass A の Consequences でも「id の揺れ」を懸念点として挙げている
- この**揺れを完全には止められない** (スコープで分けない以上、後から衝突が起きる)。ただし補足 YAML と `meta.netbox.source_refs` で**揺れを追跡できる**ことを Pass C で明記することを推奨:
  - 補足 YAML の `netbox.svi_bindings[].interface` は `{dcim.interface: 12345}` で引けるので、mlndl 側の id が変わっても参照が壊れない
  - `meta.netbox.source_refs` に 1 対多で `{mlndl_id: [{model, pk}]}` を残すことで、PK からの逆引きが効く
  - エクスポーターの出力は `source_refs` が参考 (D1-2) なので、ndl-viz はこれを頼りに「NetBox でこの IF を見る」リンクを作れる

### 衝突のとき (S5 の `vlan-<vid>` → `vlan-<vid>-<scope>` の揺れ) をどう扱うか

Pass C で ADR-0032 D5 に補足を推奨:

> NetBox のデータが育って衝突が発生し、今まで `vlan-100` だった id が `vlan-100-east` と `vlan-100-west` に分かれるとき、片方は id が変わる。アダプターはこの変化を `fatal` にせず、報告の `inferred` に近い別のコード (例: `id-collision-split`) で知らせる。補足 YAML が旧 id `vlan-100` を指していたら、どちらに結び付けるべきか決まらないので `fatal` で止める。

### S6 (VC の `-fpc<N>`) の id 安定性

ADR-0032 D6 で「`<name>-fpc<vc_position>` の形で書き換える。報告に『VC で名前を変更した』と出す」と決まっている。これも「NetBox の `vc_position` が変わると id が変わる」という揺れを含む。**実務では `vc_position` は運用で変えないので、ここは許容してよい**。Pass C で「`vc_position` が運用で変わる機器は NetBox 側で `vc_position` を固定する」を推奨の運用として書き添えることで、揺れを許容の範囲に閉じ込められる。

### 純粋関数の境界 (ADR-0031 D3)

`transform(ir, supplement) -> (MLNDLTopology, Report)` が純粋関数なのは直交性の観点で正しい。IR と補足の 2 入力で、出力が決定的になる。Pass C で 1 点だけ明文化を推奨:

- **設定 (CF 名、`fatal` にする閾値、Device の除外) はどこに入るか**。dsl-designer が「アダプターの設定ファイル」と書き、D9 で確定したが、ADR-0031 D3 の純粋関数のシグネチャにこの設定が入らない。実装の詳細として `transform(ir, supplement, config) -> ...` に広げるか、`supplement` に `settings:` を置くか、Pass B / C で決める

---

## 3. SVI の warning の衝突 (summary.md §5 の候補)

### validator の実装の確認

`src/mlndl/validator.py` の 1648 行で:

```
if iface.attaches_to is None and "vlan" in iface.name.lower():
    # warning: "name '{name}' は SVI に見えますが VLAN に紐づいていません"
```

**判定条件は「`attaches_to` が None」かつ「`name` に `vlan` を含む」の 2 つ**。これは ADR-0011 D11 (名前からの推定の禁止) と**整合しない矛盾**を validator の中に抱えている (名前を見て warning を出している)。ADR の履歴を見ると、ADR-0011 D3 の時点で入ったが、ADR-0011 D11 (2026-11-xx の追記) でポリシーが変わった後、この warning はそのままになっている。

### 既存 IaC 言語との比較

- **Kubernetes の validator**: 名前に意味を持たせない (`metadata.name` は自由文字列、validator は見ない)。似たような「SVI らしさを名前で判定する」は入れない
- **Terraform**: `data` ブロックと `resource` ブロックで、resource の `name` は参照の名札で、意味を持たせない

MLNDL は ADR-0011 D11 で同じ立場 (名前で分類しない) を取ったはずで、この warning はその立場に反する。

### 推奨: 候補 (3) 「warning の要否を見直す」= **削除**

ADR-0027 D2 の表で「検査を緩める (error を warning に、warning を info に、検査をやめる)」は **1.x で許す**。この warning を削除することは 1.x の緩和に当たる。1.0 の前なら破壊的な変更の対象外なので (ADR-0027 の対象外)、Pass C で ADR-0032 とは別に、validator 変更の ADR (または ADR-0011 D11 の明確化) として処理することを推奨。

理由 3 点:

1. **ADR-0011 D11 との整合**: 「名前から推定しない」の立場に validator も揃える
2. **NetBox アダプターの既定の出力と衝突しない**: ADR-0032 D3 で「`type: virtual` + parent なし + IP あり」= 既定は `attaches_to` なし、と決まっている。この既定で出した YAML が `--strict` で落ちるのは、アダプターの既定の出力を強制的に補足頼みにする動機を作ってしまう (補足を書く前の中間確認ができない)
3. **代替の合図は報告でできる**: アダプターの報告に `inferred` または専用の `svi-binding-missing` コードを出せば、ユーザーは「SVI を書きたいなら補足を」を知らされる。validator が二重に言う必要はない

候補 (1)「補足のない SVI はこの warning で知らせる」は、validator を mlndl の役割 (トポロジーの整合) からアダプターの役割 (入力の不足の指摘) に広げることになる。ADR-0027 D1 で validator は規範なので、1.x で削除するのはできるが、「アダプターの SVI の既定の挙動」のために残すのは直交性を崩す。

候補 (2)「アダプターが L3 IF の `name` を変える」は ADR-0011 D3 (`name` は機器上の名前そのまま) に正面から反する。

### ADR-0027 の確認

ADR-0027 D2 で「warning を消す」= 「検査を緩める」= 1.x で許される。D3 の「新しい error は 1.x で足したキー・値だけ」とは逆向きの操作 (error / warning を消す) なので、1.x で可。1.0 の前なら何をしてもよい (D1 の対象外)。

---

## 4. ADR-0031 D11-3 と ADR-0027 D7 の整合

### ADR-0027 D7 の現在の文言

> 下流のツールは、自分の名前 (`ndl-viz` など) をキーにして設定を置く (`meta.ndl-viz.layout` など)。mlndl が `meta` に足すキーは下線区切りの名前 (今は `name` / `network_types` など) にし、ハイフンを含む名前は下流のツールに空けておく

**「下流のツール」にアダプターが含まれるかが読み取れない**。ADR-0031 D11-3 は「下流のツールやアダプターは自分の名前 (ハイフンありなしを問わず) を `meta` の直下に置き、その下に自由に書く」と広げる提案。

### 直交性の観点での整合

ADR-0027 D7 の文言の中心は「mlndl が足すキーと、それ以外が足すキーを衝突させない」こと。衝突回避の仕組みは 2 つある:

- **mlndl 側の名前は下線、下流側はハイフンを含む**: 衝突回避が「区切り文字」で効く
- **下流側は固有の名前を直下に置く**: 衝突回避が「名前空間」で効く

後者だけで十分なので、ADR-0031 D11-3 の提案は妥当。ハイフンありなしの区別を外しても、「mlndl 側は `meta` の直下に `name` / `network_types` だけ (または将来足すものも下線区切り)」「下流は `meta.<name>` の下に全部」で名前が衝突しなくなる。

### ADR-0027 D7 を加筆するときの推奨の文言

Pass C で ADR-0027 D7 の該当段落を次に書き換えることを推奨:

> 下流のツールやアダプターは、自分の名前 (ハイフンありなしを問わず) を `meta` の直下に置き、その下に自由に書く (例: `meta.ndl-viz.layout`、`meta.netbox.source_refs`、`meta.eve-lab-builder.cpu_overrides`)。mlndl が `meta` に直接足すキーは下線区切りの名前 (今は `name` / `network_types` など) にし、ツール / アダプターの名前空間の下にはならない。衝突回避は「mlndl は `meta` の直下、ツール / アダプターは `meta.<name>` の下」で行う。

これは ADR-0027 D2 の「任意のキー・コレクションを足す」= 1.x で許される加算に当たる。1.0 の前なら破壊的な変更の対象外。

### 注意点

- `meta.netbox.*` と `meta.netbox-adapter.*` を両方許すと「どちらに書くか」が揺れる。ADR-0031 D11-3 で `meta.netbox` を 1 つの名前空間に決める (`meta.netbox-adapter` にしない) と書いてある通り。これは **プラグイン `netbox-bgp` などとも区別できる**ので、妥当な選び方

---

## 5. アダプターの都合が言語 (mlndl) に漏れている所

ADR-0031・ADR-0032 を 1 行ずつ読み直し、「mlndl は NetBox を知らない」の境界が崩れている所を探した。

### 発見した漏れ: **なし** (3 件の候補はいずれも許容範囲)

| 候補 | 判定 | 根拠 |
|---|---|---|
| ADR-0032 D5 の VLAN id の `vlan-<vid>-<scope-slug>` の規約 | **漏れていない** | ADR-0002 D7 の推奨プレフィックスの規約 (informative) を具体化しただけで、mlndl の文法に何も足さない。NetBox 以外のアダプターが同じ衝突に遭ったら、同じ規約を使えば済む |
| ADR-0032 D6 の `<name>-fpc<vc_position>` | **漏れていない** | ADR-0011 D3 (`name` は機器上の名前そのまま) の「例外」として明示されているが、これは Junos / Cisco VSS の実機の慣用でもある (NetBox の慣用ではない)。NetBox 以外のソースから VC を畳むときも同じ規約が使える |
| ADR-0032 D7 の `untagged_vlan.vid` をサブ IF のタグに使う | **漏れていない** | ADR-0012 D3 (vlan_id は参照ではない) の下で、NetBox 側の値を mlndl 側のタグに写すだけ。mlndl は `vlan_id` を受け取るだけで、どこから来た数かは知らない |

### 懸念があったが結論「漏れていない」の 1 件

ADR-0031 D11-7 (IF と IP の `vrf` 食い違い検査は mlndl に足さない) は、**ADR-0031 の判断として明示的に「mlndl のモデル内では起きえない」と訂正している**ので、むしろ境界を守っている例。Pass A の network-tech-reviewer の指摘を訂正したのは正しい。

### Pass C で明示することを推奨

ADR-0031 の冒頭に「mlndl の仕様に足す変更は D11 で判断し、他は全部アダプター側で閉じる。アダプター側 (ADR-0032) で決めている規約が別のソース (neteye・Diode・手書き+アダプター) にも使えることを確かめた」を 1 段落書くことで、境界が崩れていないことを後から読んで追える。

---

## 直交性チェック

### 良い直交性

1. **id の 3 階層**: mlndl の id (ADR-0002) / NetBox の `{model, pk}` / 補足の書き手の指す記号 — この 3 つが Pass A・B で明確に分かれている。`meta.netbox.source_refs` で結ばれる
2. **補足 YAML の 2 つの形**: 本線 B (mlndl と同じ区画名) / 例外 A (SVI バインディング・サブ IF のタグ) — 役割が「新規に作る」/「既存を指して値を足す」で分かれており、推奨 1 の `netbox:` 区画の整理でさらに明確になる
3. **失敗の 3 区分 + 報告の 4 語** — mlndl の `error/warning/info` と「重ならない語」にしているので、CI のパイプラインで区別できる
4. **冪等性の並び順**: ADR-0031 D10 の表で詳細に決まっており、Pass B の試し書きで検証できる

### 気になる直交性の弱さ

1. **D8 の「全置換」と、VLAN の `trunk_ports` のような「NetBox 由来と補足が同じ id を作る」の判定**: 例えば `layer2.vlans[id=vlan-100]` 全体を置換すると、NetBox から拾った `access_ports` も消える。推奨 1 の「エントリの id 単位の全置換」で意味は決まるが、Pass B の試し書きで「VLAN のポートだけを足したい」ケースが現れるかもしれない。Pass C で `netbox.add_to_trunk_ports:` のような「補強系」を加えるべきかを検討する余地を残す (1.0 では入れない)
2. **`meta.netbox.*` と補足 YAML の `netbox:` 区画の双方が存在**: 向きが違う (出力に残すもの / 変換の入力) ので直交しているが、名前が同じで読み手が混乱する可能性。Pass C で「`meta.netbox` は出力、`netbox-supplement.yaml` の `netbox:` は入力」の 1 段落で区別を明示することを推奨

---

## 参照モデル評価

- **ID 参照は 1 本に絞られている**: 本線 B は mlndl の id、例外 A は `{model, pk}`。これは RFC 7386 (JSON Merge Patch) のような「path で指す」方式より、MLNDL らしい「id で指す」で統一できていて良い
- **ID 参照 vs インライン定義のバランス**: 補足 YAML で `vteps` などを新規に作れる (B) のは「宣言的」。`{model, pk}` は「NetBox の DB の参照」で、これはインライン定義ではなく参照の別軸。Pass B の試し書きで両方の切り口が自然に使い分けられるかを確かめる
- **スコープ**: 全 id はトポロジー全体で一意 (ADR-0002 D5)。NetBox の PK はソース (ソースの URL + バージョン) でスコープが決まる。`meta.netbox.source_refs` で両者を結ぶ設計は一貫している

---

## 型と制約の境界

### pydantic 型で表す

- `Meta(extra="allow")` は実装済み (`src/mlndl/schema/topology.py:14-17`)。ADR-0031 D7 B の「`meta.netbox.source_refs` を言語の規範にしない」を型で支える。1.0 の前に型を足さない選択は、ADR-0027 D7 に沿っていて正しい
- 補足 YAML の型は mlndl のリポジトリでは持たない (アダプターのリポジトリで版管理する `mlndl-netbox-supplement/1`)。これも境界として正しい

### model_validator で表す

- 補足 YAML の衝突検査 (同じ id を複数の情報源が作る) はアダプター側の `transform` 関数で行う。mlndl の `model_validator` は呼ばれない。この境界も正しい

### ドキュメント制約だけに留める

- id の付け方の規約 (ADR-0032 D5・D6) は informative (mlndl の validator は id の文法だけを見る)
- 報告の 4 語 (`fatal/dropped/out_of_scope/inferred`) はアダプターの契約の規範で、mlndl の `error/warning/info` とは別の体系

---

## 推奨

1. **ADR-0031 D8 を Pass C で補強**: (a) 全置換の単位を「エントリの id 単位」と明記 (b) 専用の形 (SVI バインディング・サブ IF のタグ) を `netbox:` 区画に集約し、`{model, pk}` を `{dcim.interface: 12345}` に畳む (c) mlndl 側を指すときは mlndl id で引ける折衷を許す
2. **ADR-0031 D10 を Pass C で補強**: NetBox のデータが育って id が揺れる場合の扱い (スコープ発生時の `fatal` / 補足の旧 id への `fatal`) を 1 段落書く
3. **SVI 警告の衝突**: 候補 (3) を推奨。validator の 1648 行 (`"vlan" in iface.name.lower()`) を削除する ADR を切り出す。ADR-0011 D11 との整合を取る 1.x の緩和 (ADR-0027 D2)。別 ADR (SVI 周辺の棚卸し) か、ADR-0031・0032 の付記で済ますかは spec-architect の判断に委ねる
4. **ADR-0031 D11-3 を Pass C で確定**: ADR-0027 D7 の文言を上記の推奨どおりに書き換える。加算 (ADR-0027 D2) で 1.x で許される
5. **境界の明示**: ADR-0031 の冒頭または Consequences に「mlndl は NetBox を知らない。D11 で判断した言語側の変更以外は全部アダプター側で閉じ、ADR-0032 の規約は別のソースにも使える」を 1 段落書く

Phase 1 (L1 のみ) は終わっており、ADR-0031・0032 は NetBox アダプターという新しい層の契約を決めるもの。1.0 のリリースを遅らせないために、言語側の加算 (`ip_secondary` の ADR-0033 候補・SVI 間 IP 重複の ADR-0034 候補) を別 ADR に送り、ADR-0031 は「言語の変更は要らない」で閉じる判断は妥当。

---

## Phase 2 以降への申し送り

1. **1.x で `meta.netbox.source_refs` の加算が固まったら、規範キーに昇格を検討** (2.x でも遅くない。ADR-0027 D2 の加算で済む)。ndl-viz がこれを頼りに NetBox リンクを生成する運用が広まってからで十分
2. **プラグイン (netbox-bgp / DanSheps/netbox-routing) から `control_plane` を読む実装 3** では、IR のバージョン (`mlndl-netbox-ir/1.1`) で加算する。mlndl 側の `ndl_version` は動かさない
3. **補足 YAML スキーマ (`mlndl-netbox-supplement/1`) は アダプターのリポジトリで版管理**。mlndl の `ndl_version` と独立。Pass B で試し書きの期待値に使う
4. **neteye / NetBox Labs の Diode が加わるとき**、同じ契約の形 (`mlndl-neteye-ir/1`、`neteye-supplement.yaml`、`meta.neteye.source_refs`) で書けることを ADR-0031 の冒頭で確認。「アダプターの契約」が ADR-0031 の規範として他のアダプターにも使われる
5. **`ip_secondary` の 1.x 加算 (ADR-0033 候補)**: NetBox 以外のベンダー機器の設定にも secondary IP は出るので、言語側の論点として Pass B で優先度を決める
6. **SVI 間の IP 重複の検査 (ADR-0034 候補)**: severity (error / warning)・VRF をまたいだ扱い・ふつうの L3 IF の重複を同時に扱うか、の設計判断が別に要る。Pass B で a2-core-only.yaml の挙動を基に始める

---

## 参照ファイル (相対パス)

- `docs/decisions/drafts/0031-netbox-adapter-contract.md`
- `docs/decisions/drafts/0032-netbox-mapping.md`
- `docs/decisions/evaluations/netbox-adapter/README.md`
- `docs/decisions/evaluations/netbox-adapter/p0-model-map.md`
- `docs/decisions/evaluations/netbox-adapter/passa/summary.md`
- `docs/decisions/evaluations/netbox-adapter/passa/a-dsl-designer.md`
- `docs/decisions/evaluations/netbox-adapter/passa/a-linguist.md`
- `docs/decisions/evaluations/netbox-adapter/passa/a-example-author.md`
- `docs/decisions/0027-compatibility-promise.md` (D7 の文言を改訂する対象)
- `src/mlndl/schema/topology.py` (`Meta(extra="allow")` が実装済み)
- `src/mlndl/validator.py` (1648 行 — SVI 警告の判定)
