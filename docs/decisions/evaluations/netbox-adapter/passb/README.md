# NetBox アダプター Pass B — 試し書き

Pass A の決定 (summary.md §3、S1〜S11) を前提に、実データに近い NetBox の JSON と変換後の mlndl YAML を書いた。
書いた結果の「書きにくかった点」「決めないと書けない点」「決定が実データで困る点」を論点ごとにここに残す。

- validate は書き手は回さない。統合のときに `python -m mlndl validate --strict` で確かめた (結果は [summary.md](summary.md) §1)。b3・b4 の IPv4 の誤記 (第 3 オクテットが 300 / 400) は統合のときに 30 / 40 に直した
- 各 YAML の先頭に valid / error / warning の想定と、アダプターの報告 (fatal / dropped / out_of_scope / inferred) をコメントで書いた
- NetBox のデータは架空。実在の会社・人・回線 ID・DC 名は書かない (Memory: public-repo-no-personal-info)
- Pass A と同じ書き方: `.netbox.json` は REST の応答を簡略にした「取り出した後」の形で、`connected_endpoints` の経路は畳んである

## ファイル一覧

| 見本 | ねらい (論点) | ファイル |
|---|---|---|
| **b1** | VLAN の衝突: 2 サイト・2 VLAN Group の同 vid 衝突、Group なし、衝突なし (S5) | `b1/b1.netbox.json`・`b1/b1.yaml` |
| b1-grown | 3 サイト目が同じ vid を足したときの id の揺れ (S5、Consequences の 1 行目) | `b1/b1-grown.netbox.json`・`b1/b1-grown.yaml` |
| **b2** | Virtual Chassis の畳み方 (S6) | `b2/b2-separate.{netbox.json, yaml}`・`b2/b2-collide.{netbox.json, yaml}`・`b2/b2-no-vc-name.{netbox.json, yaml}` |
| **b3** | サブ IF のタグ番号 (S7)。untagged あり / なし、LAG の上、タグ剥がし紛らわしいケース | `b3/b3.netbox.json`・`b3/b3.yaml` |
| **b4** | anycast gateway の判定 4 ケース (S8)。陽性・陰性 1・陰性 2・紛らわしい (loopback anycast) | `b4/b4.netbox.json`・`b4/b4.yaml` |
| **b5** | SVI の補足あり / なし (S1、L4 への入力) | `b5/b5.netbox.json`・`b5/b5-core-only.yaml`・`b5/b5-supplement.yaml`・`b5/b5-supplemented.yaml` |
| **b6** | 補足 YAML の具体例 (S1)。VTEP・ES・vSwitch・SVI binding・L3VNI を 1 つにまとめて重ねる | `b6/b6.netbox.json`・`b6/b6-netbox.yaml`・`b6/b6-supplement.yaml`・`b6/b6-merged.yaml` |
| **b7** | device なしの VM、cluster もない VM (S10) | `b7/b7.netbox.json`・`b7/b7.yaml` |

## 書きにくかった点・決めないと書けない点 (論点対応)

### S1 — 補足 YAML の形 (b5・b6)

- **専用形 (`netbox.svi_bindings` / `netbox.subinterface_tags`) と mlndl 区画名の混在がうまく書けた**。b5-supplement.yaml は SVI 結び付きだけを専用形で書き、b6-supplement.yaml は専用形 + 区画名で書ける。案 C は実際に書きやすい
- **が、SVI エントリを「全置換」で区画名側に書くと、専用形の svi_bindings と二重指定になる**。b6 では SVI の attaches_to を補足側の layer3.interfaces の全置換で埋めてあるので、svi_bindings は冗長 (結果は同じ)。どちらを「優先」とするかの規約が要る。推奨は「区画名側の全置換が勝ち、svi_bindings は『結び付きだけ足す』の軽い用途」
- **ファイル名 (`netbox-supplement.yaml`) の慣例と、1 つのディレクトリに複数の NetBox ソース (NetBox 本番・NetBox 検証) がある場合の規則が未定**。ADR-0031 D8 ではファイル名 1 つに固定ぎみに書かれているが、現実にはソースごとに分けたくなる

### S5 — VLAN id の衝突回避 (b1・b1-grown)

- **Group 指定ありでスコープ単独 (衝突なし) のケースが b1 にも NetBox JSON に入っていない**。現実にはよくある形 (1 サイト 1 Group) なので、ADR-0032 D5 の優先順位 1 の例としてもう 1 行入れるべきだった — 追加するか、Pass C の文書で明示するか
- **b1-grown で元の `vlan-500` が `vlan-500-east-dc` に id 変化**。これは ADR-0032 Consequences の想定どおり。source_refs で追跡可能だが、下流ツール (ndl-viz / eve-lab-builder) が id を覚えているとき (ラベル設定・レイアウト保存) の影響が未定。ADR-0032 Consequences の 1 行目を具体化する例として残せる
- **vid 900 の非対称 (`vlan-900` / `vlan-900-north-dc`)**: 片方が Site スコープなし、もう片方が Site スコープあり、の衝突群で、PK 昇順の 1 つ目を bare 形に残す規則 (ADR-0031 D10) は、群全体の整合をわずかに崩す (新しい方だけ -site-slug が付く)。「衝突群の中の統一性」より「既存 id を変えない」を優先する規則だが、ここは ADR-0032 の D5 に明記されていない (優先順位 3 の「-N」だけ書いてある)。Pass C で加筆が要る
- **D5 の優先順位 3「-N」の具体的な書式が未定**: `vlan-900-2` (PK 2 番目) か、`vlan-900-dup2` か。ADR-0031 D10 は「PK の昇順で固定」とだけあって文字列の形は未定

### S6 — Virtual Chassis (b2)

- **b2-collide の rename 規約が「ADR-0011 D3 の例外」になる**。mlndl の `name` は「機器上の名前そのまま」の原則だが、VC で畳むと衝突が起きるので変えざるを得ない。ADR-0032 D6 本文の Consequences で明記はされているが、実装時に「どの機器で rename を発動させるか (Juniper の VC なら必要、Cisco VSS は不要、など)」は実機の挙動に依存して決まらない。補足 YAML で rename 規則を機器ごとに受けるようにする、という D6 の末尾の 1 行がどの形になるか未定
- **b2-collide で mgmt0 と Mgmt0 の大小違いを 2 エントリ書いたが、意味的に valid か?** mlndl の `(node, name)` の重複は str 比較で区別されるので valid (のはず)。だが NetBox で意図的に大小違いの mgmt を作る運用は少ない。実データで出会ったら「NetBox のモデリング誤り」を疑って fatal で止めた方が親切かもしれない — ADR-0032 で明記なし
- **b2-no-vc-name: ノード id に `-master` が残る**。master.name は普通は VC 全体の名前として使わない運用 (master を変えると全体の名前が変わる) なので、実データで出会うと「NetBox でちゃんと VC.name を付けて」と報告した方がよい。ADR-0032 D6 の「VC.name → master.name → 止める」の優先順位 2 は「情報を残す」という思想だが、「警告を出す」方向にも振れそう — informative の加筆が要る

### S7 — サブ IF のタグ (b3)

- **「タグ剝がし」の意味で `untagged_vlan` を書いている現場 (b3 の d) のアダプター報告の書き方**: 補足で上書きできることは ADR-0032 D7 に書いてあるが、補足の形が ADR-0031 D8 の「サブ IF のタグは専用形 (netbox.subinterface_tags)」になる。b5-supplement.yaml で `subinterface_tags: []` を空で書いただけで、具体例が Pass B に 1 つもない — Pass C で足すべき
- **LAG の上のサブ IF (b3 c)** は ADR-0032 D3 の「`type: virtual` + parent あり」が物理と LAG を区別しないので attaches_to のキーだけで分ける。D3 の表の改訂で「parent の type を見てキーを決める (`dcim.interface` → `{interface:}`, `type: lag` の `dcim.interface` → `{lag:}`)」のロジックを明記した方がよい

### S8 — anycast gateway (b4)

- **陰性 2 (role なし、2 IF で同じ IP)**: mlndl の validator が何も出さない (SVI 間の IP 重複を検査しない)。これは L4 (SVI 間の IP 重複の検査) の別 ADR 候補の実データ根拠。severity をどうするか・SVI だけか L3 IF 全般か、の設計判断が別に要る
- **陰性 1 (role: anycast だが単独)** を「そのまま出す + 報告 (dropped)」とするか、「捨てて書かない」とするかの選択: 書いた。理由は IP が 1 つあるならそれは機器の実際の設定なので、SVI としての anycast 性を外しても、IF の IP は残す方が情報が失われない
- **(d) loopback の anycast IP** を VTEP の共有アドレスに使う現場は実在する (EVPN BGW など)。アダプターは IF の `type` と role から判定する。VTEP かどうかは NetBox の L2VPN モデル + L2VPNTermination から別経路で決まり、anycast の IP と VTEP.sources の関係はアダプターが導出する。この導出の規約は ADR-0032 D8 にも ADR-0014 にも書かれていない — informative の加筆が要る (アダプター側が決めることだが Phase 0 §6 の 1 つとしても残っていた)

### S10 — device なしの VM (b7)

- **vm-floating の vNIC と L3 IF を書くか**: ADR-0032 D11 は「L1 ノードだけ作り attaches_to は書かず報告」とだけあり、vNIC や IP の扱いが明記されていない。書いた判断: 書く (情報を残す)。L1 リンクは書けないので vNIC は孤立する。これが mlndl の validator でどう扱われるかは Pass B で確認する (予想: 何も出ない)
- **vm-floating の labels.cluster** を残したが、ADR-0009 の labels は Classification で、これだけでは Realization にならない (ホストが決まっていない)。「将来 vMotion で元の配置に戻ったら NetBox が埋まる → 次の変換で埋まる」という運用を想定している。ADR-0030 D10「VM の配置はある時点の配置」とも整合するが、「cluster だけ埋めて device が空」が長期化する運用ならその旨の報告が要る

### S11 — labels.site は slug (全ファイル)

- **実データで slug に落とす場面は多く、Pass B で書きにくさは感じなかった**。ADR-0017 D1 の加筆 (CLAUDE.md §11 の注記) が入れば問題ない

## Pass A から変わった発見 (Pass B で新しく見えたもの)

1. **id の揺れ (b1-grown)**: Pass A の試し書きには衝突がなかったので気付かなかったが、S5 の規約で既存 id が動く。NetBox のデータが育つ + 下流ツールが id を覚えている (ndl-viz のレイアウト・eve-lab-builder の NAT 設定) 組み合わせで実運用に影響する可能性。ADR-0032 D5 Consequences に実例として加筆する価値あり
2. **S7 の非対称な衝突群 (vid 900 の bare / -north-dc)**: Pass A の S5 の文には書いていない具体的な扱い。ADR-0031 D10 の「PK 昇順」規則と衝突群の統一性のトレードオフ。Pass C で ADR-0032 D5 本文に 1 行加筆
3. **S1 の全置換 vs 専用形の重なり (b6)**: SVI の attaches_to を区画名側で書けるので、専用形の svi_bindings の存在理由が「軽い用途」に縮む。ADR-0031 D8 の優先順位 (全置換が勝つ) を明記するか、専用形を無くすか (= A 案だけに戻す) が別の論点
4. **b2-collide の大小違い同名 IF**: NetBox モデリング誤りとして fatal で止めるか、名前の衝突を解決して通すかの境界が未定
5. **b4 (d) VTEP 共有アドレスの判定**: IP の role: anycast + IF が lo + 複数機器 → VTEP.sources に使う、のアダプター導出。ADR-0014 にも ADR-0032 D8 にも規約がない

## 言語側に返すものの候補 (summary.md §4 の L1〜L10 との対応)

| 候補 | 根拠 (Pass B) | Pass C での扱い |
|---|---|---|
| L4 (SVI 間の IP 重複の検査) | b4 (c) 陰性 2 で現行の validator が何も出さない。b5-core-only は warning 2 件 + strict で error (別の検査) | 別 ADR に送る方向に変化なし。Pass B の b4 を実例根拠として加える |
| ADR-0032 D5 の文に「衝突群の非対称」の規則 | b1-grown の vid 900 | ADR-0032 D5 に 1 行追記 (informative) |
| ADR-0032 D7 の「タグ剝がし」補足の具体例 | b3 (d) に触れたが実例がない | Pass B の後に Pass C で `subinterface_tags` の具体例を 1 つ足す |
| b2-no-vc-name の「master.name にフォールバック」の警告 | ADR-0032 D6 の優先順位 2 を使った実例 | informative で「VC.name を付けることを推奨」と加筆 |
| b6 の「全置換 vs 専用形」の優先順位 | ADR-0031 D8 の案 C の未決 | ADR-0031 D8 Consequences に 1 行追加 (全置換側が勝つ) |

## Pass C に渡すこと

1. S5 の優先順位 3「-N」の具体的な書式 (`vlan-900-2` / `vlan-900-dup2` / 他) の決定
2. S6 の rename 規則の「どの機器で発動させるか」の規約 (補足 YAML で受けるか・デフォルトで全機器発動か)
3. S7 の「タグ剝がし」の補足 `subinterface_tags` の具体例 1 つ
4. S8 (d) VTEP 共有アドレスのアダプター導出規約 (ADR-0014 への加筆案)
5. S10 の vm-floating の vNIC・L3 IF の扱いの明示
6. S1 の全置換と専用形の優先順位の明文化
7. b1-grown の id 揺れを ADR-0032 D5 の Consequences に実例追加
