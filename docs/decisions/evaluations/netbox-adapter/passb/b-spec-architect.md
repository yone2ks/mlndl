# ADR-0031 / ADR-0032 Pass B 評価 (mlndl-spec-architect)

2026-12-09 のユーザー決定 (S1〜S11) と既存 ADR を突き合わせて評価した。全体として、2 本の草案は Pass A の統合として整合しており、**大筋はそのまま採用**でよい。細部の誤記・補強すべき点・1 件の未決事項を以下に記す。

---

## 1. 各 D の採否とレビュー

### ADR-0031 (契約、規範)

| # | 判定 | コメント |
|---|---|---|
| D1 置き場所 | **採る** | 別リポジトリ `mlndl-netbox`。CLAUDE.md「エコシステム内の役割」、ADR-0017 D7 と一致。Pass A で 6/6 合意 |
| D2 向き | **採る** | 片方向。ADR-0017 D7 のとおり |
| D3 入力 (IR + 補足) | **採る** | REST (pynetbox) 既定で GraphQL を当面外す判断も妥当。**ただし「対象の NetBox のバージョンの範囲」が決まっていない点を明記したい** — Phase 0 §7 と README §6-2 の未決だが、0031 本文は「マイナー差を取り出し層が吸収」と書くだけで、どのマイナーまでサポートするかは Pass B 以降に送るとしか読めない。Pass C で「対象は 4.5 以降・テスト対象は 4.7。それ以外は『試験していない』と書く (nrx 慣行)」の 1 行を Consequences に入れてほしい |
| D4 範囲の選び方 | **採る** | OR の和集合 + transitive。範囲外ケーブルは `dropped`。ADR-0010 の「トポロジー外」との住み分けも明記されており整合 |
| D5 失敗の 3 区分 | **採る** | 「黙って捨てる」の根拠を ADR-0022 と ADR-0030 D7 の 2 つに限定する線引きが良い |
| D6 報告の語 | **採る** | S4 決定どおり `fatal`/`dropped`/`out_of_scope`/`inferred`。`[netbox-adapter]` プレフィックスも妥当 |
| D7 `source_refs` | **採る** | S3 決定どおり `meta.netbox.source_refs` の extra。ADR-0027 D7 と整合。試し書き a1 の検査結果が根拠 |
| D8 補足 YAML の形 | **採る** | S1 決定どおり「mlndl と同じ区画名が本線、SVI バインディングとサブ IF タグだけ `{model, pk}` の形」。全置換も Pass A で合意済み |
| D9 CF / Tag 名 | **採る** | S2 決定どおり。CF 名の文法 (`^[a-z0-9_]+$`) と mlndl id 文法 (ハイフン) のズレを明記している点も良い |
| D10 冪等性 | **直して採る** | 衝突の `-N` 採番を「NetBox の PK の昇順」に固定している点は、他のソースとの混在時に成立しない。「アダプター固有の規約」であることを明示 (言語全体の冪等性規約には昇格させない) |
| D11-1 secondary IP | **採る** | 1.0 では捨てて報告、1.x で別 ADR (ADR-0033 候補) |
| D11-2 SVI 間 IP 重複 | **採る** | 別 ADR (ADR-0034 候補)。severity・VRF をまたいだ扱い・SVI 以外の L3 IF の重複も同時に設計する必要があり、分離すべき |
| D11-3 `meta` 名前空間 | **直して採る** | ADR-0027 D7 の微修正提案は妥当だが、「ハイフンありなしを問わず」ではなく「下流のツールやアダプターは自分の名前を直下に置き、名前にハイフンを含んでもよい」の方が後方互換が自明。加筆案は §3 (c) を参照 |
| D11-4 Region/Location 終端 | **採る** | ADR-0017 D7 への加算行。ADR-0032 D2 #38 と対になる |
| D11-5 ADR-0005 D3-1 の表の差し替え | **採る** | ADR-0032 D3 へ差し替え。informative の直し |
| D11-6 名前推定の禁止 | **直して採る** | **参照 ADR の誤り**: 「ADR-0011 D11 の名前推定の禁止」とあるが、ADR-0011 D11 は厳密には「L3 IF の **分類** は `attaches_to` のキーで決まる、`name` では決めない」。より基礎的な「名前で参照しない」は **ADR-0011 D3** (「`name` は機器上の名前で、参照解決には使わない」)。参照は **「ADR-0011 D3 および D11」** とするのが正確。**ADR-0032 D1 冒頭の「原則の再掲 (ADR-0011 D11)」も同じ修正が必要** |
| D11-7 IF と IP の VRF 食い違い | **採る** | 「mlndl の L3 IF の `vrf` は 1 つ」を根拠に validator 追加不要と結論するのは正しい |

### ADR-0032 (写像、informative)

| # | 判定 | コメント |
|---|---|---|
| D1 用語の衝突 | **採る** | `bridge`/`role`/`virtual`/`label` の 4 語 + 周辺語。**ただし「原則の再掲 (ADR-0011 D11)」の参照は D3 / D11 に** (D11-6 と同じ論点) |
| D2 写像の表 | **採る** | 48 行は Pass A で照合済み。#9 (primary_ip4/6) で「ループバック L3 IF (または Mgmt の L3 IF)」と書くのは正確だが、ADR-0011 D11 の分類の語 (`unattached` / `l1_interface`) と対応づけるとなお良い |
| D3 IF 種別の表 | **採る** | Phase 0 §3 の案そのまま。ADR-0005 D3-1 末尾の表を置き換える |
| D4 `ipsec-tunnel` の条件 | **採る** | 5 条件は実用的。ADR-0011 D6 の 4 種 (`gre`/`ipip`/`ipsec_vti`/`wireguard`) に写すときの実装レシピになる |
| D5 VLAN id の衝突回避 | **採る** | S5 決定どおり C。ADR-0026 D3 の空白を埋める「アダプターの既定の規約」として informative で置く形が、ADR-0026 本文を触らずに済み整合的 |
| D6 VC の畳み方 | **採る** | S6 決定どおり。詳細は §2 で ADR 加筆案を示す |
| D7 サブ IF のタグ | **採る** | S7 決定どおり。ADR-0012 D3 (`vlan_id` は VLAN への参照ではない) との整合を明記しており論点の処理が丁寧 |
| D8 anycast gateway | **採る** | S8 決定どおり |
| D9 `labels.site` は slug | **採る** | S11 決定どおり。詳細は §2 で ADR 加筆案を示す |
| D10 速度と経路 | **採る** | 速度は両端の min、`mark_connected` は捨てて報告、分岐は止める |
| D11 VM の扱い | **採る** | S10 決定どおり |

---

## 2. S6-2 と S11 の ADR 加筆案

### S6-2 — ADR-0011 D3 の VC 例外

ADR-0011 D3 は「`name` は機器上の名前で、参照解決には使わない」。VC で畳んだ結果のリネームは、`name` が「集約後の 1 台から見た機器上の名前」であるという解釈で原則の範囲内に収まる。ADR-0011 D3 を改訂せずに整合させるため、**ADR-0011 D3 の末尾に注記を 1 行加える**のが最小の修正。

> **注記 (ADR-0032 D6)**: NetBox の VirtualChassis のように、別の Device に属する IF を 1 つの L1 ノードに畳むときは、集約後の 1 台から見た名前への改名が要る (例: 各メンバーの `Mgmt0` → `Mgmt0-fpc0` / `Mgmt0-fpc1`)。改名した場合はアダプター側の報告 (`inferred` に準じる扱い) で明示する。この改名は、`name` が「集約後の機器上の名前」であるという D3 の範囲内で、D3 の規則は変わらない。

この加筆は「仕様の変更ではなく運用の整理」なので、ADR-0027 の加算に当たらない (D3 の意味は変わらない)。

### S11 — ADR-0017 D1 の slug 許容

ADR-0017 D1 は「値はサイトの名前をそのまま書く」。S11 の決定は、この D1 の「名前そのまま」を狭い解釈で緩める加算で、ADR-0027 D2 の「受け付ける値を広げる」範囲に収まる。

**ADR-0017 D1 の値の例の節を次のとおり加筆** (2 文目を足す):

> **値はサイトの名前をそのまま書く** (`tokyo`、`osaka`、`dc1`)。`site-tokyo` のようにキーと同じ語を前に付けない。
> **アダプターからの変換では、NetBox の Site の `slug` の値をそのまま書いてよい** (`tokyo`・`east-dc` など、ADR-0002 D1 の id 文法と重なる)。NetBox の `name` が空白・多バイト文字を含むときの id 文法との食い違いを避けるため (ADR-0032 D9)。手書き YAML では `name` と `slug` のどちらでも valid で、ツールが優先順位を決めない。

あわせて `CLAUDE.md §11` と `docs/label-vocabulary.md` の該当箇所にも同じ 1 文を足す。

---

## 3. 未決の論点

### (a) SVI の紐づけ忘れ warning との衝突 (summary §5 の候補 1〜3)

**推奨: 候補 (1)「補足のない SVI はこの warning で知らせる」を Pass C の本線とし、候補 (3) を別 ADR 候補へ送る**。

理由:
- **(1) の採用**: 既存 warning は手書き YAML で実在の紐づけ忘れを拾う役目 (validator.py:1648 は ADR-0011 D3 を根拠)。削除/格下げは軽い判断ではない。アダプター出力でこの warning が出るのは「補足が必要」という設計上の合図で、Pass A 推奨の S1 (補足 YAML 本線) と自然に噛み合う
- **(2) の却下**: 「アダプターが `name` を VLAN らしくない語に書き換える」は ADR-0011 D3 の正面からの違反。ADR-0032 D1「原則の再掲」でアダプターに及ぶと書く方針とも矛盾
- **(3) の扱い (warning の要否見直し)**: ADR-0027 D2 では「warning を info に下げる・検査をやめる」は 1.x の加算 (緩和) として許される。しかし:
  - 削除/格下げすると手書き YAML で実在の誤りを拾えなくなる (今日この warning が担っている検査が validator に他にない)
  - ADR-0011 D11 は「分類に name を使わない」であり「検査の合図として name を見る」までは禁じていない。D3 も同じ (参照解決に使わない、が本旨)
  - 議論すべきは「warning の文言の見直し」か「warning に code を付けて選択的に抑えられる仕組み (ADR-0027 D4 の 1.x 加算)」で、どちらも別 ADR

**ADR-0031 への加筆案**: D11 に次の D11-8 を足す。

> **D11-8. SVI の紐づけ忘れ warning との共存 (アダプター運用の指針)**
> ADR-0032 D3 により SVI の補足がない場合、`type: virtual` + parent なし + IP あり の IF は `attaches_to` なしの L3 IF として出力する。IF の `name` が `Vlan` を含むときは、validator の「SVI の紐づけ忘れ」warning が出る (CLAUDE.md の「バリデーション項目」表。ADR-0011 D3)。この warning はアダプター出力で「補足 YAML を書くべき」の合図である。**アダプター利用の CI では `--strict` を既定にしない**。warning に code を付けて選択的に抑える仕組みの 1.x 加算 (ADR-0027 D4) は、別 ADR で扱う。

docs 側の反映: `docs/reference/validation.ja.md` の該当行 (93 行目) に「アダプター出力では補足 YAML の未整備の合図として出る」を informative で添える。

### (b) ADR-0031 D11-2 (SVI 間 IP 重複) の扱い

**採る。別 ADR (ADR-0034 候補) に送る判断は妥当**。試し書き a2-core-only.yaml で浮かび上がった「2 台の leaf の SVI に同じ IP + `gateway_redundancy` なし」の検査が validator にないのは事実。別 ADR で扱うべき設計判断:

1. severity (error か warning か) — anycast gateway の意図的な共有を潰さないなら warning が妥当
2. VRF の分離時の扱い
3. SVI 以外の routed L3 IF の重複も扱うか
4. ADR-0026 D5 の「anycast gateway 群で `ip` 一致」との役割分担
5. **ADR-0027 D3 との整合** — 「1.x で新しい error を足せるのは 1.x で足したキーに付くものだけ」。SVI 間 IP 重複は既存の `ip` フィールドに対する検査なので、**1.x では warning までが上限**となる見込み

**ADR-0031 D11-2 本文に 1 行を加筆**:

> また、新しい error を足せるのは 1.x で足したキー・値に付くものだけ (ADR-0027 D3)。SVI 間 IP 重複は既存の `ip` フィールドに対する検査なので、1.x では warning までが上限となる見込み。別 ADR で severity を含めて設計する。

### (c) 1.0 の前に入れる言語の変更は本当にゼロか

**結論: ほぼゼロ。ただし次の 4 件は「1.0 の前に文書を直す」(スキーマ・validator は変えない) 変更として明記する**。

| 変更 | 対象 | 判定 |
|---|---|---|
| ADR-0005 D3-1 末尾の表を ADR-0032 D3 に差し替え | ADR-0005 本文 | informative の直し。表はすでに `layer1.port_channels` 等の古い構文を指しており、ADR-0011/0012/0023/0026/0028/0030 で改訂済みの状態を反映するバグ直し |
| ADR-0017 D7 への Region/SiteGroup/Location 終端の行追加 | ADR-0017 本文 | 加算 (1.x でも可)。1.0 の前に入れた方が CLAUDE.md §11 も同時に揃う |
| ADR-0017 D1 と CLAUDE.md §11 への `labels.site` = slug の注記 | ADR-0017 D1 / CLAUDE.md | 加算 (「受け付ける値を広げる」、ADR-0027 D2)。1.0 の前に入れた方が `--strict` の約束 (ADR-0027 D4) と整合する |
| ADR-0027 D7 の `meta` 名前空間の微修正 | ADR-0027 本文 | **要注意**。ADR-0027 は Accepted で 1.0 の約束を書いた ADR。文言の明確化 (`meta.netbox` は従前から valid だったが文言が狭く読める) として扱い、Amends 履歴に 1 行加える |

**スキーマ・validator・エクスポーターのコード変更はゼロ**。これは Pass A の方針どおりで、1.0 の遅延を招かない整理になっている。

---

## 4. Pass C で直す既存の文書 (Amends 一覧)

| 既存文書 | 直し | 根拠 |
|---|---|---|
| **ADR-0005 D3-1 末尾の IF 種別の表** | ADR-0032 D3 に差し替え (本文には「ADR-0032 D3 に置き換えた」の注記、履歴として元の表を残す) | ADR-0031 D11-5 |
| **ADR-0005 の Amends/実装同期メモ** | 「ADR-0032 — D3-1 末尾の IF 種別の表を ADR-0032 D3 に差し替えた」の 1 行 | 同上 |
| **ADR-0017 D7 の表** | Circuit (Region / SiteGroup / Location 終端) の 1 行を追加 (ADR-0032 D2 #38 と同内容) | ADR-0031 D11-4 |
| **ADR-0017 D1** | 「`labels.site` の値は NetBox からの変換では Site の slug を書いてよい」の 1 文を加筆 | 本評価 §2 |
| **ADR-0027 D7** | 「下流のツールやアダプターは自分の名前 (ハイフンの有無を問わない) を `meta` の直下に置く」に文言を微修正。Amends 履歴に 1 行 | ADR-0031 D11-3 (本評価 §3 (c)) |
| **ADR-0011 D3** (または D11 の末尾) | VC での IF 名の改名を認める注記 (本評価 §2) | S6-2 |
| **CLAUDE.md §11 (labels.site)** | ADR-0017 D1 の加筆と同じ 1 文 | ADR-0032 D9 |
| **CLAUDE.md「エコシステム内の役割」** | アダプターの推奨パッケージ名 (`mlndl-netbox`) を 1 行 | ADR-0031 D1 |
| **CLAUDE.md「ADR 一覧」** | ADR-0031 と ADR-0032 を追加 | ADR-0031 Consequences |
| **CLAUDE.md「バリデーション項目」の「SVI の紐づけ忘れ」の行** | 「アダプター出力では補足 YAML の未整備の合図として出る」の informative 注記 | 本評価 §3 (a) |
| **docs/reference/validation.ja.md** の SVI 紐づけ忘れ (93 行目) | 同上 | 同上 |
| **docs/decisions/deferred.md** の `source_refs` の行 | 「アダプターの `meta.<name>.source_refs` で extra として扱う。規範への昇格は Pass B の運用を見て 1.x で判断」に書き換え | ADR-0031 D7 |
| **docs/decisions/deferred.md** | ADR-0033 候補 (ip_secondary)・ADR-0034 候補 (SVI 間 IP 重複) の行を追加 | ADR-0031 D11-1 / D11-2 |
| **docs/style-guide.ja.md** | VLAN id の衝突回避の規約 (ADR-0032 D5 のまとめ) を informative で書き足す。Pass B の試し書きで必要性を確かめた後に | ADR-0032 D5 |
| **docs/role-vocabulary.md** | NetBox DeviceRole の対応表に、`(parent, slug)` 一意性の注記 | ADR-0032 D2 #6 |
| **docs/label-vocabulary.md** | `site` の値の例に slug の但し書き | ADR-0032 D9 |
| **docs/decisions/README.md** | ADR-0031 と ADR-0032 を一覧に追加 | — |

---

## 5. 2 本の構成 (0031 規範 / 0032 informative) の分け方

**結論: 分け方は妥当**。ただし次の 2 点を Pass C で整える:

1. **ADR-0031 D11 で「扱わない決定」と「ADR-0032 で informative として扱うもの」の関係を明示**: D11-4 (Region/Location)・D11-5 (ADR-0005 D3-1 の表)・D11-6 (名前推定) は「ADR-0032 で informative として扱う」が、読み手は 0031 だけ読むと「どこで決まるか」が分かりにくい。Pass C で、各項目の末尾に「ADR-0032 D2 #38 / D3 / D1 で書く」と明記する

2. **アダプター実装の細部 (D1 CLI 名、D5 3 区分、D10 並び順) が mlndl 本体の ADR に入っている**: 現時点では mlndl リポジトリしか存在せず、計画段階の合意を残す場所として ADR-0031 で扱うのは実務上妥当。**Pass C で「アダプターの実装詳細はアダプターリポジトリの作成時に `mlndl-netbox` 側に移す」の 1 行を Consequences に入れる** と、将来の移行が明示的になる

**0031 と 0032 の相互参照は正確**: 0031 が 0032 を指す参照 (D8 / D11-4 / D11-5) と、0032 が 0031 を指す参照 (関連、D2 #38 など) に食い違いはない。

---

## 6. 他エージェントに確認すべき点 (責務を越えないため)

- **mlndl-linguist**: ADR-0031 D11-3 の `meta` 名前空間の微修正の文言 (ADR-0027 本文の変更案文の言語的妥当性)
- **mlndl-dsl-designer**: ADR-0031 D11 に D11-8 を足す案が、ADR-0011 D3 と D11 の構造を崩さないか
- **network-tech-reviewer**: 対象の NetBox バージョンの範囲 (4.5 以降 / 4.7 のみテスト) を 0031 Consequences に明記する提案の技術的妥当性
- **mlndl-example-author**: a2-core-only.yaml を Pass B の fixture にして、SVI 紐づけ忘れ warning が出ることをテストに固定する提案の実装可能性

---

## 7. 推奨 (まとめ)

- **ADR-0031 と ADR-0032 は Pass B を通過**とする。Pass C で以下を修正して Accepted に進める:
  1. ADR-0031 D11-6 と ADR-0032 D1 の「原則の再掲」の参照を **ADR-0011 D3 および D11** に修正
  2. ADR-0031 D11 に **D11-8** を追加し、SVI 紐づけ忘れ warning との共存の指針を明記 (本評価 §3 (a))
  3. ADR-0031 D11-2 本文に ADR-0027 D3 との整合の 1 行を加筆 (本評価 §3 (b))
  4. ADR-0031 D11-3 の `meta` 名前空間の微修正の文言を本評価 §3 (c) のとおりに
  5. ADR-0031 Consequences に対象 NetBox バージョンの範囲 (nrx 慣行) を 1 行
  6. ADR-0031 Consequences に「アダプター実装の細部は `mlndl-netbox` リポジトリの作成時に移す」の 1 行
  7. ADR-0017 D1 と ADR-0011 D3 への加筆案は本評価 §2 のとおり (別 PR で可)
- **1.0 の前のスキーマ・validator・エクスポーター変更はゼロ** が守られている
- **構成の分け方 (0031 規範 / 0032 informative)** は維持
- **Pass B の試し書き** は、SVI 紐づけ忘れ warning が出た状態 (a2-core-only) を fixture 固定し、D11-8 の指針の実証とする

---

関連ファイル (リポジトリからの相対パス):
- `docs/decisions/drafts/0031-netbox-adapter-contract.md`
- `docs/decisions/drafts/0032-netbox-mapping.md`
- `docs/decisions/evaluations/netbox-adapter/README.md`
- `docs/decisions/evaluations/netbox-adapter/p0-model-map.md`
- `docs/decisions/evaluations/netbox-adapter/passa/summary.md`
- `docs/decisions/0011-layer3-data-plane.md` (D3 / D11)
- `docs/decisions/0017-sites-and-wan.md` (D1 / D7)
- `docs/decisions/0027-compatibility-promise.md` (D2 / D3 / D7)
- `docs/decisions/0005-mlndl-expressive-scope.md` (D3-1 末尾の表)
- `src/mlndl/validator.py` (1648 行目付近、SVI 紐づけ忘れ warning)
- `docs/reference/validation.ja.md` (93 行目、同 warning の docs 側)
- `CLAUDE.md` (§11、バリデーション項目の表)
