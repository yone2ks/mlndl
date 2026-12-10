# ADR-0031: NetBox アダプターの契約と言語側に返すもの

- **Status**: Superseded (Pass A の草案。確定版は Pass C で書き直した ADR-0031・ADR-0032)
- **Date**: 2026-12-09
- **Deciders**: mlndl-spec-architect, mlndl-linguist, mlndl-dsl-designer, network-tech-reviewer, ecosystem-reviewer, mlndl-example-author (割れた D6・D7・D8・D9・D11-1 の論点は 2026-12-09 に利用者が推奨どおりに決めた。[まとめ §3](../passa/summary.md) の S1〜S4・S9)
- **Pass**: A (6 エージェントの評価を 1 回取り、Phase 0 の棚卸しの結果と試し書き a1〜a3 の検査の結果を踏まえた)
- **関連**: ADR-0002 (D6 の決定的 id・D6.2 の `source_refs`)、ADR-0005 (D3-1 末尾の表)、ADR-0017 (D1 サイト・D4 description・D7 アダプター)、ADR-0022 (粒度)、ADR-0023 (ES)、ADR-0026 D3 (VLAN id)、ADR-0027 (D7 `meta` の未知のキー)、ADR-0030 (vSwitch)
- **関連**: [計画](../README.md)・[Phase 0](../p0-model-map.md)・[Pass A のまとめ](../passa/summary.md)・[6 エージェントの報告](../passa/)・[Pass B のまとめ](../passb/summary.md)

## Context

NetBox からの連携は、ADR-0017 D7・ADR-0002 D6・CLAUDE.md §エコシステム内の役割でそれぞれ前提にしてきたが、1 つの契約にまとまっていない。Phase 0 で NetBox 4.7.6 のモデルを棚卸しし、推定なしでは決まらない 6 つ (SVI・サブ IF のタグ・VTEP・ES・anycast gateway・vSwitch) が最大の論点で、mlndl 側に返すべき候補も見えた (p0 §6)。1.0 の前に決めるべきは「アダプターと mlndl の境界」と「1.0 の前に入れる言語の変更の有無」の 2 つであり、写像の表 (informative) は ADR-0032 に分ける。

アダプターは別のリポジトリ・別の pip パッケージになるが (D1)、mlndl の 1.x の加算で何を迎え入れるか (`meta` の名前空間・`source_refs`・`ip_secondary`・SVI 間の IP 重複の検査など) はこの ADR で決める。言語の規範にするか、`meta` の extra で許すだけにするか、別の ADR に送るかを 1 つずつ扱う。

## Decision

### D1. 置き場所 — 別リポジトリ・別パッケージ

アダプターは別のリポジトリに置き、pip パッケージ名は **`mlndl-netbox`**。Python モジュールは `mlndl_netbox` (下線)、CLI は `mlndl-netbox`。mlndl の `src/` に NetBox 固有のコードは入れない。NetBox のプラグイン版を後から足すときも同じ Python API を呼ぶ形にして、入出力の契約は 1 本に保つ。

### D2. 向き — 片方向 (NetBox → mlndl)

ADR-0017 D7 のとおり片方向。両方向にすると mlndl → NetBox の意味論を決める必要があり (情報量が双方向で非対称)、1.0 では扱わない。

### D3. 入力の形 — IR + 補足を純粋関数で変換

取り出し層と変換層を分ける。変換の本体は純粋関数 (`transform(ir, supplement) -> (MLNDLTopology, Report)`) にし、NetBox なしで単体テストできるようにする。

- **IR (Intermediate Representation)**: 取り出し層が NetBox の REST / GraphQL の応答を `objects` (モデル名ごとの一覧) と `derived` (CablePath の畳み込み・IP ↔ IF の逆引き・VC メンバーの集約・FHRP 割り当ての逆引き) に落としたもの。NetBox のマイナー差 (4.5 の PortMapping、4.6 の `cluster` 任意化) は取り出し層で吸収
- **IR の版は IR 側で管理** (`schema: mlndl-netbox-ir/1`)。mlndl の `ndl_version` とは独立
- **取り出しは REST (pynetbox) を既定**にする。GraphQL は `connected_endpoints` の記述が文書にないので当面使わない (Phase 0 §7 と ecosystem の 1-10)
- **ProviderNetwork で終わる Cable の終点は IF ではなく ProviderNetwork**。IR の契約に明記する (ecosystem 1-5)

### D4. 範囲の選び方と範囲の縁

範囲は「site 名の集合」「tag の集合」「tenant 名の集合」「Device id の集合」の **OR の和集合** で指定する。範囲内の Device が指す VLAN / IP / VRF / Cable の対向は transitive に含める。

- **範囲外の機器につながる Cable**: L1 リンクにトポロジー外の相手を書く構文がないので、**捨てて `dropped` 報告** (D5)
- **範囲外の BGP セッションの相手**: ADR-0010 の「トポロジー外は `{address, local_as}` で書く」でそのまま表せる (別扱い不要)

### D5. 失敗の 3 区分

| 区分 | 線 | 代表例 |
|---|---|---|
| **止める** (出力しない) | 決定的 id が付けられない / 範囲内なのに参照先が欠落 / 補足の衝突 / NetBox のモデリング誤りで mlndl の意味が決まらない | ADR-0002 D6.5 の文法違反、範囲内 Device を指す Cable の対向欠落、LAG の入れ子、IF の `vrf` と IP の `vrf` の食い違い、master 未設定の VC |
| **捨てて報告** | NetBox で表せていても mlndl の語彙に写せない / NetBox にしかない情報 | FHRP の `glbp` / `carp` / `clusterxl`、Tunnel の `ipsec-transport` / `l2tp` / `openvpn` / `pptp`、`tagged-all`、hub/spoke トンネル、device なし VM、Interface `type: bridge` / `channel`、VDC、secondary IP (D11-1 で言語側を扱う) |
| **黙って捨てる** | ADR で明示的にスコープ外 | MAC・ESI の値・LACP system-id・domain_id・DF (ADR-0022)、port group の名前・チーミング方式 (ADR-0030 D7) |

「黙って捨てる」のリストは ADR-0022 と ADR-0030 D7 の 2 つにしか根拠を持たせない。曖昧なものは「捨てて報告」に倒す (後から戻せない)。

### D6. 報告の語と形

**割れた論点**: 報告の severity の語を mlndl の `error / warning / info` にそろえるか、別の語にするか。

| 案 | 立場 | 中身 |
|---|---|---|
| **A** (**推奨**) | mlndl-linguist | `fatal` / `dropped` / `out_of_scope` / `inferred` の 4 つ。mlndl の `error / warning / info` と語を重ねない。`dropped` は情報不足、`out_of_scope` は範囲の指定で外した、`inferred` は推定で埋めた (既定で出さず `--infer` で有効化) |
| B | mlndl-dsl-designer | `errors` / `warnings` / `notes` にして mlndl の `ValidationResult` の構造にそろえる。CI で同じパイプラインに流せる |
| C | 妥協 | 内側は A の 4 つ、外側のまとめは `errors` / `warnings` にする (アダプター全体の exit code を決める) |

**推奨は A**。理由は 2 つ。(1) NetBox のデータ由来の問題と mlndl の validator が後で出す error は原因の層が違う。同じ語を使うと「どちらで止まったか」が読み手に伝わらない。(2) `dropped` と `out_of_scope` の区別が mlndl の severity には入らない (「変換から落ちた」を 1 つの warning に押し込むと、A4 の範囲調整の帰結と NetBox の表現力の不足が混ざる)。

形は `source: {model, pk}` / `target: {entity, id}` / `code` / `message` を持つ YAML (`schema: mlndl-netbox-report/1`)。報告の各行の前に `[netbox-adapter]` を付ける (NetBox 自身の `error` の語との衝突を避ける)。

### D7. `source_refs` の扱い

**割れた論点**: 元の NetBox の主キーを mlndl にどう残すか (ADR-0002 D6.2 で名前だけ予約済み)。

| 案 | 立場 | 置き場所と型 | 1.0 の前に入れるか |
|---|---|---|---|
| A | mlndl-linguist・mlndl-example-author | `meta.source_refs: {<mlndl id>: [{system, type, id}, ...]}` を**言語の規範キー**に昇格。エクスポーターも出す | 1.0 の前 |
| **B** (**推奨**) | mlndl-dsl-designer・ecosystem-reviewer | `meta.netbox.source_refs: ...` として `meta` の extra で許すだけ。言語の規範にはしない。`Meta(extra="allow")` は実装済みなので型は定義しない | 1.0 の後の 1.x 加算は不要 (すでに書ける) |
| C | 両者の中間 | 1.0 では B、1.x で運用が固まったら A に昇格 (昇格は加算なのでいつでもできる) | 2.x でも遅くない |

**推奨は B (= C の前半)**。理由は 3 つ。(1) ソースが NetBox だけとは限らない (neteye・Diode・手書き+アダプター)。規範の `source_refs` の型を後で変えるのは 2.0 を要する (ADR-0027)。(2) 1 対多の形 (VC の Device 複数 → L1 ノード 1 つ、NetBox の 1 Interface → L1 IF と L3 IF の 2 エントリ) は実データで形が固まっていない。Pass B で確かめる方が安全。(3) ADR-0027 D7 で `meta` はすでに未知のキーを受け付ける区画で、下流のツール名前空間の運用 (`meta.ndl-viz.*`) と同じ流儀で `meta.netbox.*` が置ける。

付記: 試し書き a1-source-refs-option1 (エントリ側) は strict で `Extra inputs are not permitted` が 4 件出て想定どおり落ちた。option2 (meta に集める) は valid。これは **B** の運用が今でも成立することの実証。

### D8. 補足の与え方 — 補足 YAML が主、CF / Tag は補助

**割れた論点**: 補足 YAML のトップ構造を「NetBox のオブジェクトを `{model, pk}` で引く専用スキーマ」にするか、「mlndl と同じ区画名で mlndl の id を引いて重ねる形」にするか。

| 案 | 立場 | ファイルの形 |
|---|---|---|
| A (専用スキーマ) | mlndl-dsl-designer | `svi_bindings` / `subinterface_tags` / `vteps` / `ethernet_segments` / `vswitches` / `overrides` のキーを持つ専用スキーマ。NetBox のオブジェクトは `{model, pk}` で引く。mlndl のエンティティは id で引く |
| **B** (mlndl と同じ区画名、**推奨**) | mlndl-linguist・ecosystem-reviewer・mlndl-example-author | ファイル名 `netbox-supplement.yaml`。中身は `layer2.vteps` / `layer1.ethernet_segments` / `layer1.nodes` (vSwitch) など mlndl と同じ区画名で書く。mlndl の id を指す |
| C | 中間 | B を本線にし、SVI バインディングとサブ IF のタグ (= mlndl のエンティティに「足す情報」) だけは A の形にする (区画名で書けない) |

**推奨は C (B を本線、2 つだけ別名)**。理由は、ユーザーが覚える構造を最小化できる (B の利点) 一方で、SVI の `attaches_to: {vlan:}` の後付けとサブ IF の `vlan_id` の後付けは「mlndl のエンティティの一部を足す」なので、mlndl のエンティティを全部書き直す B では冗長になり、A の `{interface: {pk: 12345}, vlan: ...}` の形が収まる。vSwitch・VTEP・ES・anycast gateway は B の mlndl と同じ区画名で書く (Kustomize の overlay と同じ発想)。

**合成の規則**:
1. 変換は 2 段。IR と補足から mlndl のエンティティを組み立て、最後に mlndl のスキーマで検査する
2. 同じ `id` を複数の情報源 (NetBox 由来・補足) が作るときは **error で止める** (ADR-0002 D6.5 の「サイレント変換禁止」と同じ)
3. 同じ NetBox の PK に補足が 2 つ付くときも **error**
4. 補足が参照する NetBox の PK が IR にないとき (範囲外に補足が付いている) も **error**

**部分上書きか置換か** (example-author 論点 5): 補足で同じ id のエントリを書いたときは **全置換** (NetBox 由来の該当エントリを捨てて補足の値に差し替える)。結合 (例: `access_ports` を足す) にすると ADR-0013 の重複検査に当たり、意味の違いが読み手に見えないため採らない。

**トップに `overlay:` / `supplement:` のキーは置かない** (linguist 4 の結論)。`overlay_domains` と語が重なる。ファイル名で用途を示す。

### D9. 補足の CF / Tag の名前

**割れた論点**: NetBox の Custom Field・Tag の名前を言語の規約で固定するか、アダプターの設定で渡すか。

| 案 | 立場 | 中身 |
|---|---|---|
| A | mlndl-linguist | **固定の規約**。`mlndl_` 接頭辞 (CF)・`mlndl-` 接頭辞 (Tag)。名前は `mlndl_vtep_address`・`mlndl_es_id`・`mlndl_svi_vlan`・`mlndl_vlan_tag`・`mlndl_gateway_mode` を規約として定める |
| **B** (**推奨**) | ecosystem-reviewer・mlndl-dsl-designer | **名前はアダプターの設定で渡す**。既定値を言語に入れない。CF で読むのは軽いスカラーだけ (`role` の上書き・`labels` の値・`skip` フラグ)。構造が要るものは D8 の補足 YAML に寄せる |

**推奨は B**。理由は、既存の NetBox 利用者ごとに CF の名前の慣行が割れていて (ecosystem の 2 の表、Issue #18796 の維持者の見解)、mlndl が規約を押し付けても既存データに付いていない。nrx の `platform_map.yaml` と同じく、アダプターの設定ファイルで `cf_role_override: mlndl_role` のように渡す形にする。

**NetBox 側の CF / Tag の文法の食い違いの明示** (linguist 3a): NetBox CF の name は `^[a-z0-9_]+$` (下線のみ)、mlndl の id は `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` (ハイフンのみ)。アダプターの設定で CF 名を受けるときは下線、受けた**値**を mlndl の id として扱うときはハイフンでそのまま使える (CF の value は NetBox の文字セット制約の対象外)。

### D10. 冪等性 (A8)

ADR-0002 D6.1 の「同じ入力から同じ YAML (バイト単位)」を守るため、出力の並び順を規範にする。

| 対象 | 並び |
|---|---|
| トップレベル | `ndl_version` → `meta` → `layer1` → `layer2` → `layer3` → `control_plane` |
| `layer1` のコレクション | `nodes` → `interfaces` → `links` → `lags` → `ethernet_segments` |
| `layer2` のコレクション | `vlans` → `bridges` → `overlay_domains` → `vteps` → `vxlans` → `subinterfaces` |
| エンティティの並び | `id` 昇順 (ASCII の自然順)。例外: `layer1.interfaces` は `(node, name)` の組で昇順 |
| エンティティの中のキー | `id` → `name` → `node` / `endpoints` / `members` / `attaches_to` などの構造的なキー → `labels` → `description` |
| `endpoints` (ADR-0006 の無向リスト) | 常に id 昇順 |
| `address_families` | `ipv4_unicast` → `ipv6_unicast` → `vpnv4` → `vpnv6` → `l2vpn_evpn` の定義順 |
| 衝突の `-N` の採番 | NetBox の PK の昇順で固定 (PK の小さいほうが接尾辞なし、次が `-2`)。取り出しの順序で番号が変わらないようにする |

### D11. 言語側に返すもの (1.0 の前に入れるかの判断)

この ADR で 1 つずつ判断する。

#### D11-1. `ip_secondary` の 1.x 加算

**割れた論点**: NetBox の secondary IP (`role: secondary`、`ip address ... secondary` 相当) を mlndl にどう残すか。

| 案 | 立場 | 中身 |
|---|---|---|
| A | network-tech-reviewer | 1.0 の範囲では常に **捨てて報告** (D5 の `dropped`)。ADR-0011 D5 の `ip_secondary` 加算は 1.x で検討 |
| B | mlndl-linguist | `<l1-id>-l3-2` の形で**別の L3 IF エントリ**にする。ただし現仕様では同一 `(node, name)` の重複検査に当たり error になる |
| **C** (**推奨**) | 中間 | 1.0 では常に捨てて報告 (= A)。1.x の加算で `layer3.interfaces[].ip_secondary: list[IPv4Interface]` を入れる議論は **別 ADR** (ADR-0033 として分けて、Pass B の試し書きで必要性を確かめる) |

**推奨は C**。理由は、B は現仕様 (ADR-0011 D5 の `ip` 単数制約と同一 `(node, name)` の重複検査) で error になるので、変換が止まる。NetBox 以外のベンダー機器の設定にも secondary IP は出るので、アダプター固有ではなく言語側の論点。1.0 を遅らせず、別 ADR で扱う。

#### D11-2. SVI 間の IP 重複の検査

**判断**: 試し書き a2-core-only.yaml で、2 台の leaf の SVI に同じ IP を書き `gateway_redundancy` を書かないと何も出ないことが分かった (anycast gateway を書いた SVI の群では `ip` の一致を検査するが、`gateway_redundancy` を書かない SVI どうしの IP の重複は検査していない)。

**推奨**: この検査の追加は **別 ADR** に送る (ADR-0034 の候補)。この ADR では扱わない。理由は、検査の severity (error か warning か)・VRF をまたいだときの扱い・SVI でないふつうの L3 IF の重複を同時に扱うか、の設計判断が別に要る。ADR-0027 の 1.x の緩和では「新しい error を 1.x で足せるのは、1.x で足したキー・値に付くものだけ」なので、1.0 の前に入れるか 2.0 まで待つかを別 ADR で決める。

#### D11-3. `meta` の名前空間の規約

**判断**: ADR-0027 D7 は「下流のツールはハイフンを含む自分の名前」と書く (例: `meta.ndl-viz.*`)。アダプターは `meta.netbox.*` (ハイフンなし) で揺れている (ecosystem・example-author の案)。

**推奨**: ADR-0027 D7 の文言を微修正する。**「下流のツールやアダプターは自分の名前 (ハイフンありなしを問わず) を `meta` の直下に置き、その下に自由に書く」** に広げる。この ADR で修正の提案を書くにとどめ、Pass C で ADR-0027 に加筆する。`meta.netbox.*` を 1 つの名前空間に決める (`meta.netbox-adapter.*` にしない — プラグインの `netbox-bgp` などとの区別もできる)。

#### D11-4. ADR-0017 D7 への追加 (Region / SiteGroup / Location 終端)

network-tech §6 の指摘を採り、ADR-0017 D7 の写像の表に 1 行を足す (Pass A の提案):

> Circuit の終端が Site 以外の Site-like な場所 (Region / SiteGroup / Location) のときは、ProviderNetwork と同じく箱 (`role: provider-network`) にする。箱の `name` はその Region / Location の name。箱は自社内の見えない網として扱う

**推奨**: ADR-0032 に書き、Pass C で ADR-0017 D7 の表にも 1 行足す (informative の加筆)。言語の変更は不要。

#### D11-5. ADR-0005 D3-1 末尾の IF 種別の表の差し替え

Phase 0 §3 の案 (NetBox の `type` / `parent` / `lag` / `bridge` / `mode` と IP の有無で場合分け) で置き換える。ADR-0032 に書く (informative の直し、言語の変更ではない)。

#### D11-6. ADR-0011 D11 の名前推定の禁止はアダプターにも及ぶ

`name: "Vlan100"` などから SVI と判定しない。SVI は補足 YAML か CF で明示する。ADR-0032 の冒頭に書く。

#### D11-7. network-tech §10 の「IF と IP の `vrf` 食い違い検査」について

network-tech が「現行の mlndl で検査がない」と書いたが、**mlndl の L3 IF は IF の `vrf` が 1 つだけで、IP と IF が別 VRF になる状態は mlndl のモデル内では起きえない**。NetBox の「IF に `vrf` を書き、IP にも別の `vrf` を書く」は NetBox の 2 つのフィールドの食い違いなので、**アダプターが読むときに検査する**こと (D5 の「止める」) で足りる。mlndl の validator の追加は不要。network-tech の指摘を訂正して ADR-0032 に書く。

## Consequences

**良い影響:**
- 「mlndl は NetBox を知らない」の境界が明文化され、将来の neteye / Diode などの別アダプターも同じ契約で書ける
- 補足 YAML の形 (D8 の推奨 C) と CF / Tag の名前 (D9 の推奨 B) の両方で、言語の規範を増やさない。1.0 を遅らせない
- 失敗の 3 区分 (D5) と報告の 4 語 (D6) で、NetBox 側の誤りと mlndl の validator の error を読み手が切り分けられる
- `source_refs` を規範にしない選択 (D7 B) で、ソースが増えても 2.0 が要らない

**悪い影響 / トレードオフ:**
- D8 で補足 YAML の 2 つの形 (B と A の混在 = C) を許すと、「どちらに書けばよいか」の学習コストがある。推奨は mlndl と同じ区画名を本線 (B) にして、SVI バインディングとサブ IF のタグだけ A の形
- D6 の 4 語 (`fatal` / `dropped` / `out_of_scope` / `inferred`) は mlndl の `ValidationResult` と重ならないので CI のパイプラインが 2 本になる
- D7 B (`meta.netbox.*` の extra で許すだけ) は型の検査がない。アダプター側で IR のバージョニングとテストで守る
- 1.0 の前に言語の変更は入れない (D11-1 と D11-2 は別 ADR に送る) ので、Pass B で実データに触って例外が見つかれば、個別に ADR を増やすことになる

**影響を受けるコンポーネント:**
- スキーマ: 変更なし
- バリデーター: 変更なし (D11-7 の訂正は validator に何も足さない)
- エクスポーター: 変更なし (D7 B のため)。D10 の並び順はエクスポーターの規範キーの一覧と整合する必要があり、Pass B で確かめる
- サンプル: 変更なし (試し書きは `docs/decisions/evaluations/netbox-adapter/passa/` の下にだけある)
- 文書: `CLAUDE.md` の「ADR 一覧」に ADR-0031 と ADR-0032 を追加。ADR-0027 D7 の文言を加筆 (D11-3)。`docs/decisions/deferred.md` の `source_refs` の行を「アダプターの `meta.<name>.source_refs` で扱う」に直す。`docs/style-guide.ja.md` に VLAN id の衝突回避の規約 (ADR-0032 D5 で決める)、Pass B の試し書きで必要性を確かめてから書く

## Alternatives Considered

- **A1 (a) 別リポジトリ** (**採用**): 「mlndl はソースを知らない」と一致。nrx・graphite の慣行とも一致
- **A1 (b) `mlndl[netbox]` の extras**: 却下。mlndl の `src/` に NetBox 固有のコードが入り境界が崩れる
- **A1 (c) NetBox のプラグイン**: 却下しないが後回し。マイナーごとの版出し (netbox-bgp のように 4.7.x まで毎マイナー) の負担が大きい。後から (a) を呼ぶ形で足せる
- **A3 REST 応答そのままを入力**: 却下。NetBox のマイナー差を変換層が吸収することになり、テストの対象が増える
- **A6 言語の規範キー `source_refs` を 1.0 で入れる**: 却下。型を後で変えると 2.0 が要る。`meta.<name>.source_refs` の extra で足りる
- **A7 (c) 出力 YAML を人が書き足す**: 却下。再生成で消えるので冪等性 (D10) と両立しない
- **A7 (d) 名前から推定して報告**: 却下。ADR-0011 D11 と衝突

## References

- CLAUDE.md: 「エコシステム内の役割」「重要な設計決定」の §8 (`device_type`)・§9 (vSwitch)
- Phase 0: `docs/decisions/evaluations/netbox-adapter/p0-model-map.md`
- Pass A の 6 報告: `docs/decisions/evaluations/netbox-adapter/passa/a-*.md`
- 試し書き: 同ディレクトリの `a1/`・`a2/`・`a3/`
- nrx (先行例): https://github.com/netreplica/nrx
- NetBox Issue #18796 (MLAG の文書化): https://github.com/netbox-community/netbox/issues/18796
- ADR-0002・ADR-0017・ADR-0022・ADR-0023・ADR-0026 D3・ADR-0027 D7・ADR-0030
