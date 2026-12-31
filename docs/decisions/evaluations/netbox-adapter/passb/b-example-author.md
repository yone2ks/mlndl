## 作成したファイル

すべて `docs/decisions/evaluations/netbox-adapter/passb/` の下。

**b1 (VLAN の衝突 — S5)**
- `b1/b1.netbox.json` — 2 サイト・2 VLAN Group の同 vid 衝突、Group なし、衝突なし
- `b1/b1.yaml` — S5 の id の付き方の初期状態
- `b1/b1-grown.netbox.json` — 3 サイト目が同じ vid を足したケース
- `b1/b1-grown.yaml` — id の揺れ (`vlan-500` → `vlan-500-east-dc`) と非対称な衝突群 (`vlan-900` / `vlan-900-north-dc`)

**b2 (Virtual Chassis — S6)**
- `b2/b2-separate.{netbox.json,yaml}` — IF 名が衝突しない (ge-0/0/0 と ge-1/0/0)、VC.name あり
- `b2/b2-collide.{netbox.json,yaml}` — 両メンバーに mgmt0 / Mgmt0 (大小違い含む)、`<name>-fpc<vc_position>` で rename
- `b2/b2-no-vc-name.{netbox.json,yaml}` — VC.name 空で master.name にフォールバック

**b3 (サブ IF — S7)**
- `b3/b3.netbox.json` — untagged あり / なし、LAG の上、タグ剝がし紛らわしい 4 ケース
- `b3/b3.yaml` — 捨てて報告ケースと採用ケース

**b4 (anycast gateway — S8)**
- `b4/b4.netbox.json` — 陽性・陰性 1 (単独)・陰性 2 (role なし)・紛らわしい (loopback anycast)
- `b4/b4.yaml` — 判定 4 ケースの写り方

**b5 (SVI 補足 — S1・L4)**
- `b5/b5.netbox.json`・`b5/b5-core-only.yaml`・`b5/b5-supplement.yaml`・`b5/b5-supplemented.yaml`
- 補足なしで「SVI の紐づけ忘れ」warning が出る予想を明記

**b6 (補足 YAML の具体例 — S1)**
- `b6/b6.netbox.json`・`b6/b6-netbox.yaml`・`b6/b6-supplement.yaml`・`b6/b6-merged.yaml`
- VTEP・ES・vSwitch・SVI binding・サブ IF タグ・NetBox 由来エントリの全置換を 1 つにまとめた

**b7 (device なし VM — S10)**
- `b7/b7.netbox.json`・`b7/b7.yaml` — (a) attaches_to なしでノードだけ、(b) 捨てる、(c) 正常の 3 ケース

**README**
- `passb/README.md` — 一覧とねらい、論点ごとの書きにくかった点、Pass A から変わった発見、Pass C に渡すこと

(注: 同じディレクトリに `b-linguist.md` など他エージェントの Pass B 報告が並列で書かれていた。私のファイルとは触れ合わない構成にしてある)

## トポロジー概要

- b1: VLAN 7 件を 2 サイト・2 Group に。L2 のみ
- b1-grown: VLAN 9 件 (b1 + 3 件追加) を 3 サイトに
- b2-separate: VC 1 台 (メンバー 2 台 を畳んだ 1 L1 ノード)・IF 5 件・衝突なし
- b2-collide: 同上。IF 6 件・衝突ありで rename 発動
- b2-no-vc-name: VC 1 台 (VC.name 空)・IF 2 件・master.name フォールバック
- b3: ルータ 1 台・LAG 1 本・サブ IF 4 件 (うち 1 件は捨てる)
- b4: leaf 2 台・SVI 5 件 + lo 2 件 (anycast 判定 4 ケース)
- b5: leaf 2 台・SVI 2 件 (補足有無で 2 版)
- b6: spine 1 / leaf 2 (MLAG) / ESXi 1 / VM 1 / vSwitch 1 / L2VNI + L3VNI + VTEP + ES
- b7: ESXi 1 + VM 3 (正常 / device 空 / orphan)

## YAML 抜粋 (重要箇所)

### S5 の非対称な衝突群 (b1-grown.yaml)
```yaml
# b1 の vlan-500 は Site スコープのおかげで衝突解決できる
- {id: vlan-500-east-dc,  vlan_id: 500, name: server}
- {id: vlan-500-north-dc, vlan_id: 500, name: server-n}

# b1 の vlan-900 は Site スコープがないので、衝突しても -N なしに固定 (PK 昇順の 1 つ目)
# 新しい方 (PK 31) は Site スコープを使う。非対称な id
- {id: vlan-900,          vlan_id: 900, name: transit, description: "no site; PK 30 keeps the bare form"}
- {id: vlan-900-north-dc, vlan_id: 900, name: transit-n}
```

### S6 の rename 規約と大小違い (b2-collide.yaml)
```yaml
interfaces:
  - {id: acc-02-mgmt0-fpc0,   node: acc-02, name: mgmt0-fpc0}
  - {id: acc-02-mgmt0-fpc0-2, node: acc-02, name: Mgmt0-fpc0}
```
(メンバー内で大小違いの別 IF が別々にある。rename で解決できるが NetBox モデリング誤りとして fatal 候補でもある)

### S8 (d) VTEP 共有アドレスの切り分け (b4.yaml コメントと b6.yaml 本体)
```yaml
# b6-merged.yaml:
vteps:
  - {id: vtep-east-leaf-01-02,
     sources: [east-leaf-01-lo, east-leaf-02-lo],
     address: 10.0.100.1/32,
     description: "anycast shared address between east-leaf-01/02"}
```

### S1 の全置換と専用形の並立 (b6-supplement.yaml)
```yaml
netbox:
  svi_bindings:
    - {interface: {model: dcim.interface, pk: 211}, vlan: vlan-100}
# ↓ 同時に区画名側で全置換
layer3:
  interfaces:
    - {id: east-leaf-01-vlan100, ..., attaches_to: {vlan: vlan-100},
       gateway_redundancy: [{mode: anycast_gateway}]}
```

## 書きにくかった点 (仕様 feedback — 論点ごと)

### S1 (補足 YAML の形)
- **「全置換」と「専用形 svi_bindings」の重なり**: b6 で SVI の attaches_to を layer3.interfaces の全置換で埋めた。同じ結果が svi_bindings でも書ける (= 二重指定可能)。優先順位が ADR-0031 D8 に明記されていない。推奨: 「区画名側の全置換が勝ち、svi_bindings は結び付きだけ足す軽い用途」として ADR-0031 D8 Consequences に 1 行追加
- **ファイル名の規約**: ADR-0031 D8 は `netbox-supplement.yaml` と固定ぎみ。ソースを複数持つ現場で分けたくなるときの規則が未定

### S5 (VLAN id の衝突回避)
- **D5 の優先順位 3「-N」の書式が未定**: `vlan-900-2` か `vlan-900-dup2` か。ADR-0031 D10 は PK 昇順とだけ
- **衝突群の非対称 (b1-grown の vid 900)**: 片方が Site スコープなし・もう片方がありで、同じ衝突群に bare 形と `-site-slug` 形が同居する。ADR-0032 D5 本文で明示されていない — Pass C 加筆候補
- **id の揺れ**: 既存の `vlan-500` が新しいサイト追加で `vlan-500-east-dc` に変化。ndl-viz のレイアウト保存など下流への影響の運用規約が未定

### S6 (Virtual Chassis)
- **rename の発動条件**: ADR-0032 D6 本文で全機器で発動するが、Juniper では必要・Cisco VSS では不要など実機で違う。補足 YAML で機器ごとに受けるとした D6 末尾の形が未定
- **大小違いの同名 IF (mgmt0 / Mgmt0)**: str 比較で別名として扱えるが、意図した運用かは怪しい。NetBox モデリング誤りとして fatal で止めるか rename で通すかの境界が未定
- **master.name フォールバックの運用**: ノード id に `-master` が残り、master 入れ替えで id が動く。「VC.name を付ける推奨」の警告を出すべきか — informative 加筆候補

### S7 (サブ IF のタグ)
- **タグ剝がし現場の補足の具体例が無い**: b5-supplement.yaml に `subinterface_tags: []` を書いたが具体例が Pass B に 1 つもない。Pass C で足すべき
- **D3 の表に parent の type 分岐を明記**: `type: virtual` + parent ありで、parent が物理 IF か LAG かで attaches_to のキーが変わるロジックが表から読み取りにくい

### S8 (anycast gateway)
- **陰性 2 (role なし、同 IP 2 IF) で何も出ない**: L4 の「SVI 間の IP 重複検査」の別 ADR 候補の実データ根拠。severity・対象範囲 (SVI だけか L3 IF 全般か) の設計が別に要る
- **loopback anycast → VTEP sources の判定規約が未定**: ADR-0014 にも ADR-0032 D8 にもない。アダプターの導出として明記が要る

### S10 (device なし VM)
- **vm-floating の vNIC・L3 IF を書くかが ADR で明示されていない**: 書いた (情報を残す) が、ノード・IF が孤立する扱いが mlndl の validator でどう出るか未検証

### 横断
- **meta.netbox.source_refs のキー順の規範**: ADR-0031 D10 の並び順の規範に meta のキーが含まれていない。冪等性 (A8) の対象にすべきか
- **report (fatal / dropped / out_of_scope / inferred) を YAML コメントで書いたが、別ファイル (`<name>.report.yaml`) に出す方が実装にそのまま使える**。ADR-0031 D6 の形 (`schema: mlndl-netbox-report/1`) との対応を Pass C で統一

## 技術的疑問 (network-tech-reviewer へ引き継ぎ)

1. **VC の大小違い同名 IF (b2-collide の mgmt0 / Mgmt0)** は実在する構成か・NetBox モデリング誤りか。Juniper の me0 / em0 のエイリアスのような実機の慣習が背景にあるか
2. **S8 (d) loopback anycast IP を VTEP sources に使う** は EVPN BGW・Cumulus VXLAN active-active で実在。アダプターが IF の lo + anycast role + 複数 PK + L2VPN termination の存在、で VTEP.sources に導くのが安全か
3. **b4 の陰性 2 (role なし・同 IP 2 IF)**: これを anycast gateway として暗黙に扱う現場が実在するか (ベンダーの慣習が様々)。「推定しない」の方針は妥当か再確認
4. **b3 (c) LAG の上のサブ IF** で、サブ IF のメンバー物理 IF の片方だけが down のとき mlndl の記述 (LAG 1 本・サブ IF 1 本) で意図した意味 (LAG の仮想 IF の上に subinterface が載る) が実機 (Juniper の ae0.300 など) と一致するか
5. **b7 vm-floating の L1 IF・L3 IF を書いて L1 リンクを書かない**: 現仕様で L1 IF の孤立は warning もないはず。意図したモデル (「vNIC はあるがどこにつながるか分からない」) を mlndl の構文で 1 対 1 で表せているか

## 提案 (spec-architect への最終決定依頼)

これらは私の判断ではなく論点として spec-architect に戻す。

1. **ADR-0031 D8 Consequences に「全置換 > 専用形」の優先順位を 1 行追加** (b6 の実例を根拠に)
2. **ADR-0032 D5 本文に「衝突群の非対称 (bare 形と scope 形の同居)」のルールを 1 行追加** (b1-grown の vid 900 を根拠に)
3. **ADR-0031 D10 に「衝突 -N」の具体的書式 (`-N` は整数、PK 2 番目以降から `-2`, `-3`) を明記**
4. **ADR-0014 か ADR-0032 D8 に「loopback anycast IP → VTEP sources 導出」のアダプター規約を追加** (b4 (d) を根拠に)
5. **ADR-0032 D6 に「VC.name を付ける推奨」の warning を informative で加筆** (b2-no-vc-name を根拠に。警告は mlndl の validator ではなくアダプター報告側)
6. **ADR-0032 D7 に `subinterface_tags` の具体例を 1 つ追加** (タグ剝がし意味の上書き)
7. **ADR-0031 D10 の並び順に `meta.*` のキー順を明記** (`meta.netbox.source_refs` の map の key は id 昇順、など)

いずれも 1.0 を遅らせない加算・informative の加筆。Pass C で ADR-0031 / ADR-0032 本文の直しに反映する候補。
