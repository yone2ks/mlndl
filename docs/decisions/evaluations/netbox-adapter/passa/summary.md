# NetBox アダプター Pass A — まとめ

6 つのエージェントの報告と、example-author の試し書き a1〜a3 を統合した。2026-12-09。

- 各担当の報告: `a-spec-architect` (このまとめで代用)・`a-linguist.md`・`a-dsl-designer.md`・`a-network-tech-reviewer.md`・`a-ecosystem-reviewer.md`・`a-example-author.md`
- 試し書き: `README.md`・`a1/`・`a2/`・`a3/`
- 検査の結果は後述。すべて `python -m mlndl validate --strict` で確かめた
- Pass A の草案は [draft-0031.md](draft-0031.md) と [draft-0032.md](draft-0032.md) (Pass C で確定版の [ADR-0031](../../../0031-netbox-adapter-contract.md)・[ADR-0032](../../../0032-netbox-mapping.md) に置き換えた)

## 1. 各担当の要点

### mlndl-dsl-designer
- 補足 YAML の形: **NetBox のオブジェクトを `{model, pk}` で引く専用スキーマ** (`svi_bindings` / `subinterface_tags` / `vteps` / `ethernet_segments` / `vswitches` / `overrides`)
- IR の形を規範化 (`mlndl-netbox-ir/1`)。CablePath の畳み込み・IP ↔ IF の逆引き・VC の集約を取り出し層で事前計算
- `source_refs` は `meta.netbox.source_refs` として 1.x 加算 (規範にしない)
- 失敗の 3 区分と報告は mlndl の `ValidationResult` と同じ severity 名 (`errors` / `warnings` / `notes`)
- 冪等性の並び順を細かく決める

### network-tech-reviewer
- 写像の表 47 行を提案。ADR-0032 の土台
- 判断の既定: `tagged-all` 捨てて報告、サブ IF のタグは `untagged_vlan.vid` を使う、SVI は捨てて補足、anycast は補足、FHRP の `vrrp2`/`vrrp3` → `vrrp`
- VC の規約 (master 中心、`fpc<N>:<name>` の rename)
- IP の VRF と IF の VRF 食い違いを**止める**。ただし「mlndl の validator に検査を足したい」は誤り (mlndl のモデルで IF の VRF は 1 つなので mlndl 内では起きない)
- `link_speed` は両端の min、トンネルの `ipsec_vti` は 5 条件
- ADR-0017 D7 に Region / Location 終端の 1 行を足す提案

### ecosystem-reviewer
- Phase 0 §11 の未確認を 7 件確認 (InterfaceValidationMixin・L2VPNTermination・DeviceRole slug・VC のケーブル・`connected_endpoints` が CircuitTermination 越え・L2VPN.identifier・DanSheps 公式性)
- **DanSheps/netbox-routing は個人のリポジトリで公式ではない**
- **`pv2b/netbox-plugin-mclag` が存在**。4.2 向け、リリースなし、標準の入力にしない → p0 §1-7 の「MLAG のプラグインは見つからなかった」は訂正が要る
- 既存ツール (nrx・netbox-topology-views・nb_inventory) との対応。nrx の `platform_map.yaml` が mlndl の `device_type` + 下流ツール設定と同じ構造
- A7 は「補足 YAML 主、CF は名前をアダプターの設定で渡す」が整合的。既存 NetBox 利用者の間に CF 名の慣行はない (Issue #18796)
- `source_refs` は規範にしない方が整合的
- IPAddress の `role: anycast` は NetBox のデータで入力に使ってよい (推定ではない)
- DeviceRole slug は `(parent, slug)` で一意なので、親の違う同名が衝突しうる

### mlndl-linguist
- `meta.source_refs` は現名のまま。中身は `{<mlndl id>: [{system, type, id}, ...]}` を規範として入れたい
- VLAN id の衝突回避: `vlan-<vid>-<scope-slug>` (末尾にスコープ、スコープなしは `vlan-<vid>`)
- VC のノード id: master の `name` を slug 化、master なしは error
- 補足 YAML のファイル名 `netbox-supplement.yaml`、中身は mlndl と同じ区画名で書く (トップに `supplement:` / `overlay:` などのキーは置かない)
- 補足の CF 名: `mlndl_` 接頭辞で固定 (`mlndl_vtep_address` など)、Tag は `mlndl-` 接頭辞
- 報告の語は mlndl と**別**の集合: `fatal` / `dropped` / `out_of_scope` / `inferred`
- pip パッケージ名は `mlndl-netbox`、Python モジュールは `mlndl_netbox`、CLI は `mlndl-netbox`
- 用語衝突の 4 語 (`bridge` / `role` / `virtual` / `label`) を ADR-0032 の冒頭で明示

### mlndl-example-author
- 試し書き 3 セット (a1 / a2 / a3) を書いた。NetBox のコアだけで書ける a1 と、EVPN の a2 (NetBox コアだけ版・CF 版・補足 YAML 版の 3 通り)、書けない / 捨てる a3
- 言語の不足の疑い 5 件 (SVI 間の IP 重複・secondary IP・VLAN id の衝突・SVI と VLAN の結び付き・補足の部分上書きか置換か) を新論点と既存論点の具体化として挙げる
- `source_refs` は案 2 (`meta.source_refs`) を規範にしたい (ADR-0027 の `meta` の extra で書ける)
- `labels.site` は slug を採った (`east-dc`)。name は空白・日本語で id 文法に合わない懸念

### mlndl-spec-architect
整合管理。上記 5 つの統合と、言語側に返すものの判断 (ADR-0031 D11)。

## 2. 一致した点

- **A1 (置き場所)**: 別リポジトリ・別パッケージ `mlndl-netbox` (6 エージェント一致)
- **A2 (向き)**: 片方向 (NetBox → mlndl) (一致)
- **A3 (入力)**: IR + 補足を純粋関数で変換 (dsl-designer・ecosystem・network-tech が同趣旨)
- **A4 (範囲)**: site / tag / tenant / device の OR、範囲外 Cable は捨てて報告 (一致)
- **A5 (失敗の区分)**: 3 区分 (止める / 捨てて報告 / 黙って捨てる) (5 エージェント一致)
- **A7 (補足の与え方)**: (b) 補足 YAML が主、(a) CF は補助 (5 エージェント一致)
- **A8 (冪等性)**: バイト単位で決定的、並び順を決める (dsl-designer の案に他が賛成)
- **ADR-0005 D3-1 末尾の表の差し替え**: Phase 0 §3 の案で置き換える (informative、言語の変更ではない)
- **ADR-0011 D11 の名前推定の禁止はアダプターにも及ぶ**
- **ADR-0017 D7 への Region / SiteGroup / Location 終端の 1 行追加** (network-tech の提案に他が合意)
- **用語衝突の 4 語**: `bridge` / `role` / `virtual` / `label` を ADR-0032 で明示 (linguist 7 を全員が肯定)
- **DanSheps/netbox-routing は非公式**、`pv2b/netbox-plugin-mclag` は 4.2 向け・リリースなしで標準の入力にしない (ecosystem の確認を採用し、Phase 0 §1-7 を訂正)
- **プラグイン (netbox-bgp など) は最初の版では出さない**。実装 3 で扱う

## 3. 割れた論点と決定

**2026-12-09、利用者が 11 の論点をすべて推奨どおりに決めた**。Pass B はこの決定を前提に試し書きで確かめ、決定を覆す事実が出たときだけ論点に戻す。

| # | 論点 | 案 | 各担当の立場 | 決定 (推奨どおり) |
|---|---|---|---|---|
| S1 | 補足 YAML の形 (A7) | A: `{model, pk}` の専用スキーマ / B: mlndl と同じ区画名 / C: 混在 | dsl-designer: A / linguist・ecosystem・example-author: B / example-author 論点 5: 部分上書きか置換か | **C**: mlndl と同じ区画名 (B) を本線、SVI バインディングとサブ IF のタグだけは A の形 (ADR-0031 D8)。合成は**全置換**。トップに `supplement:` のキーは置かない |
| S2 | 補足の CF 名 (A7) | A: `mlndl_` 固定 / B: アダプターの設定で渡す | linguist: A / ecosystem・dsl-designer: B | **B**: 名前はアダプターの設定で渡す。既存 NetBox 利用者に CF 名の慣行はないので規約を押し付けない (ADR-0031 D9) |
| S3 | `source_refs` (A6) | A: 言語の規範キーに昇格 / B: `meta.netbox.source_refs` を extra で許すだけ | linguist・example-author: A / dsl-designer・ecosystem: B | **B**: 規範にしない。`meta` は ADR-0027 D7 ですでに extra を許し、試し書き a1-source-refs-option2 が valid (ADR-0031 D7)。1.x で運用が固まったら昇格は可能 |
| S4 | 報告の語 | A: `fatal` / `dropped` / `out_of_scope` / `inferred` / B: `errors` / `warnings` / `notes` | linguist: A / dsl-designer: B | **A**: mlndl の severity と重ならない集合にする。NetBox 由来の問題と mlndl の validator の error を切り分けるため (ADR-0031 D6) |
| S5 | VLAN id の衝突回避 | A: `vlan-<vid>-<scope>` / B: `vlan-<scope>-<vid>` + `global` / C: 混在 | linguist・example-author: A / network-tech: B | **C**: 衝突なしは `vlan-<vid>` (ADR-0002 D7 の推奨形)、衝突または Group 指定時は末尾にスコープ (ADR-0032 D5)。`global` は入れない |
| S6-1 | VC ノード id の元 | A: master.name / B: VC.name / C: 最初のメンバー | linguist: A / network-tech: C / example-author: 中間 | **B → A**: VC.name → master.name の優先順。両方なければ止める (ADR-0032 D6) |
| S6-2 | VC のメンバーで同名の IF | A: `fpc<N>:<name>` / B: `<name>-fpc<N>` / C: 捨てる | network-tech: A / example-author: B | **B**: `<name>-fpc<vc_position>`。報告に「VC で名前を変更した」と出す。ADR-0011 D3 の例外として明示 (ADR-0032 D6) |
| S7 | サブ IF のタグを `untagged_vlan.vid` から取るか | A: 取ってよい (値の取り出し) / B: 保留 (推定になる) | network-tech: A / 他: B | **A**: 取ってよい。報告に明示し補足で上書きできる形にする (ADR-0032 D7)。推定ではなく公式フィールドの値の読み |
| S8 | anycast gateway の手がかり | A: IP の `role: anycast` を入力に使う / B: 既定は捨てて補足だけ | ecosystem: A / network-tech: B | **A**: NetBox の `role: anycast` は NetBox のデータ (推定ではない)。「`role: anycast` + 同じ IP が複数 IF」で `mode: anycast_gateway` に写す (ADR-0032 D8) |
| S9 | secondary IP | A: 捨てて報告 / B: `<l1-id>-l3-<N>` で別エントリ | network-tech: A / linguist: B | **A**: 1.0 では常に捨てて報告 (B は現仕様の重複検査で error)。`ip_secondary` の 1.x 加算は別 ADR (ADR-0033 の候補) に送る (ADR-0031 D11-1) |
| S10 | device が空の VM | A: attaches_to なしでノードだけ作り報告 / B: 捨てる | network-tech: A / example-author: B | **A**: ADR-0030 D10 の「VM の配置はある時点の配置」と `attaches_to` が任意であることから、情報を残す方を採る (ADR-0032 D11) |
| S11 | `labels.site` は name か slug か | A: name (ADR-0017 D1) / B: slug | linguist: A / example-author: B / network-tech: name と書いたが空白・日本語で保留 | **B**: slug。ADR-0017 D1 の「サイトの名前そのまま」の趣旨は「冗長な接頭辞を付けない」ことにあり、name か slug かは未決。NetBox の文脈で slug は id 文法と整合 (ADR-0032 D9)。ADR-0017 D1 と CLAUDE.md §11 を加筆する (加算的な緩和) |

## 4. 言語側に返すものと、送り先

ADR-0031 D11 で判断した。

| # | 項目 | 判断 |
|---|---|---|
| L1 | `meta.netbox.*` の extra | **ADR-0031 D7 で採用**。言語の変更は不要 (すでに `Meta(extra="allow")`) |
| L2 | ADR-0027 D7 の `meta` 名前空間の文言 | **ADR-0031 D11-3 で微修正提案**。「ハイフンありなしを問わず自分の名前を直下に置く」に緩和。実装は ADR-0027 の加筆として |
| L3 | `ip_secondary` の 1.x 加算 | **別 ADR に送る** (ADR-0033 の候補)。1.0 では捨てて報告 (ADR-0031 D11-1) |
| L4 | SVI 間の IP 重複の検査 | **別 ADR に送る** (ADR-0034 の候補)。severity・VRF をまたいだ扱い・ふつうの L3 IF の重複を同時に扱うかの設計判断が別に要る (ADR-0031 D11-2) |
| L5 | ADR-0017 D7 への Region / SiteGroup / Location 終端の行 | **ADR-0032 D2 #38 で足す**。ADR-0017 本文を直す (加算) |
| L6 | ADR-0005 D3-1 末尾の表の差し替え | **ADR-0032 D3 で差し替え**。ADR-0005 本文を直す (informative の直し) |
| L7 | ADR-0017 D1 と CLAUDE.md §11 の `labels.site` の注記 | **ADR-0032 D9 で加筆提案**。別 PR で直す (加算的な緩和) |
| L8 | IF と IP の `vrf` 食い違いの検査 | **mlndl の validator に足さない**。mlndl のモデル内では IF の vrf が 1 つで、NetBox の 2 フィールド間の食い違いはアダプターが読むときに検査する (ADR-0031 D11-7、network-tech の指摘を訂正) |
| L9 | overlay の部分上書き / 置換 (example-author 新論点 5) | **ADR-0031 D8 で決定**。全置換 |
| L10 | docs/style-guide.ja.md に VLAN id の衝突回避の規約 | **ADR-0032 D5 を根拠に informative で書き足す** |

## 5. 試し書きの検査の結果

Pass A の統合の前に `python -m mlndl validate --strict` で確かめた結果:

| ファイル | 想定 | 実際 |
|---|---|---|
| `a1/a1.yaml` | valid | **OK** |
| `a1/a1-source-refs-option1.yaml` (エントリ側) | error (スキーマが受け付けない) | **想定どおり**: `Extra inputs are not permitted` 4 件 |
| `a1/a1-source-refs-option2.yaml` (meta に集める) | valid (meta は未知のキーを受け付ける) | **OK** → ADR-0031 D7 B の推奨の根拠 |
| `a2/a2-core-only.yaml` | わざと不完全 | **strict なし**で warning 2 件、**strict**で error 2 件。すべて「SVI の紐づけ忘れ」の warning (L3 IF の name が `vlan100` なのに attaches_to がない)。**SVI の IP が 2 台で同じで gateway_redundancy がない状態は何も出ない** (SVI 間の IP の重複は検査していない) → ADR-0031 D11-2 (別 ADR に送る) の根拠 |
| `a2/a2-supplement-b.yaml` (CF 版) | valid | **OK** |
| `a2/a2-supplement-c.yaml` (補足 YAML を重ねた最終) | valid | **OK** |
| `a3/a3-dropped.yaml` | valid | **OK** |

**浮かび上がった点**:
- `source_refs` を規範にしなくても、option2 (`meta.source_refs`) は現仕様で valid。ADR-0031 D7 B の判断を支える
- a2-core-only で「SVI を既定で attaches_to なしで出す」と、mlndl 自身の name を見る warning が出て `--strict` で落ちる。これは ADR-0032 D3 の「`type: virtual` + parent なし + IP あり」= 既定は `attaches_to` 無しの判断と、現仕様の「SVI の紐づけ忘れ」warning (`name` が VLAN らしい名前なのに `attaches_to` 未指定) が衝突することを示す。扱いの候補は (1) 補足のない SVI はこの warning で知らせる (補足が要ることの合図として使う。`--strict` は通らない)、(2) アダプターが L3 IF の `name` を変える (ADR-0011 D3 の「name は機器上の名前そのまま」に反する)、(3) この warning の要否を見直す (ADR-0011 D11 の「name で推定しない」との整合)。Pass B で決める
- SVI 間の IP 重複は検査がない (別 ADR 候補)
- 補足 YAML (c) と CF (b) で最終の YAML が同じになることを example-author が確認した

## 6. Phase 0 の訂正

- **p0 §1-7**: 「MLAG のプラグインは見つからなかった」→ `pv2b/netbox-plugin-mclag` が存在 (NetBox 4.2 向け、リリースなし、24 star)。標準の入力にはしないが、存在は書く
- **p0 §8**: 「`DanSheps/netbox-routing` が NetBox Labs の公式かは未確認」→ **個人のリポジトリで公式ではない**。README は「NetBox 4.7+」、`COMPATABILITY.md` で 0.5.x が 4.6.x / 4.7.x
- **p0 §11 の 1〜5・6・7・10**: ecosystem-reviewer が原文を確認した結果を §1 の表に書き足す (このまとめの §1 ecosystem の「Phase 0 §11 の未確認を 7 件確認」)

## 7. Pass B に渡すこと

1. **S5 (VLAN id の衝突回避)**: ADR-0032 D5 で決めた C (`vlan-<vid>` + 衝突時のみ末尾スコープ) を実データで試す。衝突の発生頻度と id の揺れ (NetBox のデータが育つと id が変わる) を確かめる
2. **S6 (VC の畳み方)**: VC.name / master.name / `<name>-fpc<N>` の規約を demo data の VC 4 件で試し、衝突の実例を集める
3. **S7 (サブ IF のタグを `untagged_vlan.vid` から取る)**: 「タグ剥がし」の意味で使う現場のデータを合成して試し、報告の明示でカバーできるか確かめる
4. **S8 (anycast gateway)**: `role: anycast` + 同じ IP が複数 IF、の判定が demo data で意図通りに拾えるかを確かめる
5. **L4 (SVI 間の IP 重複の検査)**: a2-core-only で見えた「何も出ない」を別 ADR の設計に入れる。severity と対象 (SVI だけか L3 IF 全般か) の判断を始める
6. **L3 (`ip_secondary` の 1.x 加算)**: ベンダー機器の設定で secondary IP の出現頻度を確かめ、別 ADR の優先度を決める
7. **a2-core-only の「SVI の紐づけ忘れ」warning との衝突**: §5 の候補 (1)〜(3) から選ぶ
8. **CablePath の畳み込みの実装**: 取り出し層で `connected_endpoints` / `trace` を使うコードを書き、Pass B の試し書きの期待値にする
9. **DeviceRole slug の `(parent, slug)` 一意性**: `docs/role-vocabulary.md` の対応表に注記を足すか、ecosystem の指摘を踏まえる
10. **FHRP・L2VPN・Tunnel・tagged VLAN・サブ IF・SVI の合成データ**: demo data に 0 件のもの (p0 §9) を Pass B で足す

Pass B は 6 エージェントの並列で、横断の評価と試し書きの両方を回す。言語側に返す別 ADR (L3・L4) を Pass B の後に切り出すかは、Pass B の結果を見て判断する。
