# NetBox アダプター Pass C — 試し書き

Pass C の決定 (Pass B [summary.md](../passb/summary.md) §2 の 1〜25 と §4 の P1〜P6、Pass A §3 の S1〜S11) と、
2026-12-09 に利用者が足した 5 つの追加決定だけを入力に、草案 (`drafts/0031`・`drafts/0032`) を見ずに書いた。

書く目的:
- 実装のテストの期待値になる見本をそろえる (NetBox JSON → 補足 → mlndl YAML → 報告)
- 規約で決まらなかった所を具体例に突き付けて洗い出す

validate は書き手は回さない。あとで `python -m mlndl validate --strict` で確かめる。

## ファイル一覧

| 見本 | ねらい | ファイル | 想定 |
|---|---|---|---|
| **p1** | 1 サイトの小さな EVPN DC の通し。VLAN Group 衝突・FHRP (VRRP v4/v6)・anycast gateway・サブ IF・回線 を 1 つずつ | `p1/p1.netbox.json`・`p1-supplement.yaml`・`p1.yaml`・`p1.report.yaml` | `p1.yaml` valid、報告は transformed 中心 (fatal・dropped なし) |
| **p2** | VC の畳み方: 1 ノードに畳む + 同名 IF の `-member<N>` 改名 + スタックのケーブルを L1 リンクにしない / MLAG のペアを VC に入れた VC を `vc_unfold` で畳まない | `p2/p2.netbox.json`・`p2-supplement.yaml`・`p2.yaml`・`p2.report.yaml` | `p2.yaml` valid、報告は transformed のみ |
| **p3** | 止める (fatal) 見本 3 つ | `p3/p3-a.*`・`p3/p3-b.*`・`p3/p3-c.*` | **`p3-*.yaml` は出ない**。`p3-*.report.yaml` に fatal 1 件 (+ 追跡用の inferred) |
| p3-a | L2VPN.identifier の重複 | `p3-a.netbox.json`・`p3-a.report.yaml` | fatal `l2vpn.identifier-duplicate` |
| p3-b | 補足が旧 id を指して決まらない (NetBox が育って id が変わった) | `p3-b.netbox.json`・`p3-b-supplement.yaml`・`p3-b.report.yaml` | fatal `supplement.unknown-id` |
| p3-c | VC の master が未設定で master から取る値 (device_type・site) が決まらない | `p3-c.netbox.json`・`p3-c.report.yaml` | fatal `vc.master-missing` |
| **p4** | anycast の判定の境界 5 ケース + 陽性 1 ケース | `p4/p4.netbox.json`・`p4.yaml`・`p4.report.yaml` | `p4.yaml` valid、報告は transformed 1 件 + dropped 5 件 |

各 YAML の先頭に valid / fatal 等の想定と、アダプターの報告の主な項目を書いた。
NetBox のデータはすべて架空 (実在の会社・回線 ID・DC 名・個人名は書かない)。

## 書式の約束 (Pass C の 2026-12-09 追加決定)

- **補足ファイル** は先頭に `supplement_version: "mlndl-netbox-supplement/1"`。`ndl_version` は書かない
  (mlndl の YAML ではない。下流の mlndl が読むとエラーになる)
- **補足の netbox: 区画**:
  - `svi_bindings: [{target: {model: dcim.interface, pk: N}, vlan: vlan-<id>}]`
  - `subinterface_vlan_ids: [{target: {model: dcim.interface, pk: N}, vlan_id: <num>}]`
  - `vc_unfold: [<VC の name 文字列>]` (name は一意ではないので同名の VC がすべて畳まれない)
- **報告ファイル**:
  - `schema: mlndl-netbox-report/1`
  - `items: [{severity, code, source, target, message}]`
  - `severity`: `fatal` / `dropped` / `out_of_scope` / `transformed` (既定で出す) / `inferred` (既定で出さない)
  - `code`: `<領域>.<事象>` の形。使った code の一覧:
    - `vlan.id-suffixed` (衝突で id に接尾辞)
    - `svi.bind-from-supplement` (補足で SVI の attaches_to を埋めた)
    - `svi.anycast-promoted` (5 条件を満たして anycast_gateway に写した)
    - `svi.anycast-on-loopback` / `svi.anycast-mixed-roles` /
      `svi.anycast-vrf-mismatch` / `svi.anycast-same-device` /
      `svi.anycast-prefix-mismatch` (境界ケースの捨てる理由)
    - `fhrp.vrrp-version-collapsed` (vrrp2 / vrrp3 → vrrp)
    - `fhrp.assignment-split` (FHRPGroup を v4 / v6 の 2 エントリに)
    - `subif.tag-from-untagged` (untagged_vlan.vid を subif の vlan_id に)
    - `circuit.provider-node-created` / `circuit.description-aggregated`
    - `vc.collapsed` / `vc.unfolded` / `vc.member-rename` /
      `vc.stacking-cable-dropped` / `vc.member-cable-kept` / `vc.master-missing`
    - `l2vpn.identifier-duplicate` / `l2vpn.vteps-from-supplement`
    - `supplement.unknown-id`
- **NetBox の数値の単位** (今回確認済):
  - `dcim.interface.speed` = **Kbps** (25000000 = 25 Gbps)
  - `circuits.circuittermination.port_speed` = **Kbps** (1000000 = 1 Gbps)
  - mlndl の `link_speed` は `<数値><K|M|G|T>` の書式 (ADR-0021)。正規形になるよう単位を選ぶ

## 書いてみて規約で決まらなかった所

Pass B §7 で Pass C に引き継いだ項目のうち、2026-12-09 の追加決定で解決したもの (補足の形 P5、報告の形 S4、
VC の改名 P3) と、それでも残っている所を分けて並べる。

### A. 解決した (追加決定で埋まった)

- **svi_bindings / subinterface_vlan_ids の行の形**: `{target: {model, pk}, vlan: <id>}` / `{target: {model, pk}, vlan_id: <num>}` に統一
- **vc_unfold の形**: VC の name の文字列 list (一意ではないので name 指定で全件対象)
- **報告の schema / item の形**: `mlndl-netbox-report/1` + `{severity, code, source, target, message}`
- **code の付け方**: `<領域>.<事象>` を採った。領域の例: `vlan` / `svi` / `fhrp` / `subif` / `circuit` / `vc` / `l2vpn` / `supplement`
- **Interface.speed / port_speed の単位**: Kbps で確定

### B. 書いていて迷った (Pass C でも規約が追いついていない)

1. **ノードの id のサフィックスの衝突**: VLAN は `vlan-<vid>-<group-slug>` などの規則があるが、
   VC の master.name が複数の VC で衝突したとき (VC.name は一意ではないので plausible) や、
   device.name が複数ある (ふつうはない) ときの規約がない。p2 では VC.name = "acc-01" の 1 つだけにして
   避けたが、「master.name まで衝突したら `-2` を付ける」の文字列が未定義。

2. **svi_bindings と subinterface_vlan_ids の行の中身の広げ方**: p1-supplement.yaml は
   `{target: {model: dcim.interface, pk: 220}, vlan: vlan-100-wdc-prod}` の最小の形だけ。
   「tagged trunk のメンバーとして VLAN を足す」(同じ SVI に複数の VLAN 参照) や
   「subinterface_vlan_ids で tagged VLAN も指定」の拡張は決まっていない。
   今の形は 1 target につき 1 値まで。将来増やすなら `vlans: [vlan-a, vlan-b]` の形に変える必要があり、
   加算で済まない (2.0 が要る)。

3. **FHRPGroup の `role: vrrp` の IP を IF 側の IP と間違えて書いた NetBox データ**:
   p4 の (c) で見たように `role: vrrp` の IP が IF に assigned_object されているとき、アダプターは
   FHRPGroupAssignment が別にあれば VRRP VIP として、なければ「ふつうの SVI の ip」として扱うのか、
   捨てて報告するのかが未定。p4 では「ふつうの SVI の ip として出す + description に経緯」と書いたが、
   現場の意図 (VIP として設定したつもり) と食い違う。

4. **circuit の description にまとめる項目の順と区切り**: Circuit.cid・CircuitTermination.xconnect_id・pp_info・
   Circuit.description を 1 行にまとめた (`"...; CID ...; XC ...; PP ..."`)。順序と区切り文字 (`;` か `/` か)
   の推奨を `docs/style-guide.ja.md` に書き加える価値がありそう。アダプターがパースしないので強制はしないが、
   見た目の揃いが悪い。

5. **provider-network の L1 IF の name**: wan-sites.yaml は `net-ntt-ipvpn-tokyo` の name を `tokyo` (拠点名)
   にしている。アダプターはどう付けるか規約がない。p1 では `wdc` (サイト slug) にした。他の候補: CircuitTermination
   の `term_side` (`A` / `Z`)、Circuit.cid、`{拠点 slug}-{term_side}`。拠点が 1 サイトで複数の回線を持つと
   name の衝突が起きる (ふつうに起こる)。

6. **スタッキングの Cable の扱い**: p2 で畳んだ VC 内の Cable (dcim.cable pk 1) を L1 リンクにしない方針は
   書いたが、「畳んだ VC 内の Cable をどう見分けるか」は NetBox の cable 情報だけからはっきりとは決まらない
   (Cable に `type: stacking` のような区別がない)。「両端の IF の device が同じ VC のメンバーなら stacking」と
   いう判定で書いたが、それだけで良いかは未確認 (StackWise ではスタックポートは特別だが、Juniper VC は普通の IF
   を VCP に流用することがある)。

7. **p3-b (補足が旧 id を指して決まらない) の救済経路**: 報告に `meta.netbox.source_refs を見て直す` と書いたが、
   アダプターが「古い id → 新しい候補の id」を自動で提示するかどうかは未定。p3-b.report.yaml では
   候補 2 つを `inferred` で添えたが、`inferred` は既定で出さないので、`--verbose` でないと見えない。
   fatal の付録として既定で出す仕組みが要るかもしれない (報告 schema の加算)。

8. **L3VNI (vni-50001 など) をどこから出すか**: NetBox のコアに L3VNI の情報はないので、補足で書く他ない。
   p1 では `layer2.vxlans` に新規 id で足した。今後 netbox-routing プラグイン (非公式、Pass A ecosystem 確認済)
   を標準の入力にするなら、L3VNI の値を NetBox 側から取れるようになる — そのときの入力と補足の優先順位の規約が未定。

9. **meta.netbox.source_refs に何を入れるか**: p1 では「衝突で id が変わった」「複数の NetBox エントリを合成した」
   「アダプターが合成した (provider-network)」エントリを入れた。入れる基準の規約がない。すべての mlndl id に
   対して入れる (完全なトレーサビリティ) か、変わったものだけに入れる (情報の圧縮) か。前者は YAML が巨大に、
   後者は「書いてないエントリは NetBox と素直に対応」の読み方になる。

10. **IPv6 の VIP (link-local) の prefix の扱い**: NetBox では IPAddress.address が `fe80::1/64` の形で
    prefix が付く。mlndl の `vip` はプレフィックスなし。アダプターはプレフィックスを剥がして `"fe80::1"` にする
    規約が未書き (p1 でそう書いた)。IPv4 VIP も同じ (NetBox は `192.0.2.254/24`、mlndl は `192.0.2.254`)。

11. **FHRPGroup の protocol のマップ表**: `vrrp2` / `vrrp3` → `vrrp` は Pass B で決まったが、他の値
    (`glbp` / `hsrp` / `hsrpv1` / `hsrpv2` / `carp`) のマップが並んでいない。p1 では使っていないが、
    `hsrp` は mlndl が直接受けるのでそのまま、GLBP と CARP は mlndl になく捨てて報告、の表が要る。

12. **anycast_gateway に写すときの IPAddress の `vrf: null` (NetBox で VRF 未指定) の扱い**: 
    p4 の判定で「同じ vrf」は null 同士も一致とするか・片方 null は違いとするか・両方 null なら default VRF と見て
    一致とするか、が未定。p4 では全エントリに vrf を明示して避けたが、現場では null (= default VRF) が多い。

## B の 1〜12 の行き先 (main が統合のときに決めた)

| # | 行き先 |
|---|---|
| 1 | 決めた。VLAN 以外の id の衝突も ADR-0002 D6 の 3 (`-2`・`-3` …、PK の昇順) に従う (ADR-0031 D9、VC は ADR-0032 D5) |
| 2 | 設計どおり。SVI が結ぶ VLAN は 1 つ、サブ IF のタグも 1 つ。trunk の VLAN は Interface の `mode` から読む。広げるなら補足の版 (`mlndl-netbox-supplement/2`) で、mlndl の言語のバージョンとは別 |
| 3 | 実装 (`mlndl-netbox`) で決める。FHRPGroup のない `role: vrrp` の IP は、ADR-0032 D7 のどの規則にも当たらない |
| 4 | 実装で決める。`description` の書式は決めない (ADR-0017 D4) |
| 5 | 実装で決める。事業者網の箱のポートの名前は言語で決めていない |
| 6 | ADR-0032 D5 のとおり「両端が同じ VC のメンバー」で判定する。普通の IF をスタックに流用していても、メンバーどうしを結ぶなら同じ扱い |
| 7 | 決めた。候補は `fatal` の `message` に並べる (ADR-0031 D9)。p3-b の候補の行は `inferred` から `transformed` (`vlan.id-suffixed`) に直した |
| 8 | 決めた。L3VNI は補足で書く。プラグインは最初の版では読まない (ADR-0031 D10) |
| 9 | 決めた。NetBox から作ったエントリはすべて載せる (ADR-0031 D6 に足した)。p1 の `source_refs` は抜粋 |
| 10 | 決めた。プレフィックス長を外して `vip` に書く (ADR-0032 D7 に足した) |
| 11 | 決めた。NetBox の `protocol` は `vrrp2`・`vrrp3`・`hsrp`・`glbp`・`carp`・`clusterxl`・`other`。`hsrp` → `hsrp`、ほかは ADR-0032 D7 のとおり |
| 12 | 決めた。NetBox の `vrf` が空なら default VRF とみなし、空どうしは同じ (ADR-0032 D7 の条件 3 に足した) |

## 統合の記録 (main が書いた)

Pass C の 6 つの報告を ADR-0031・ADR-0032 に統合した。各エージェントの役割は次のとおり。

| 報告 | 担当 | 使った所 |
|---|---|---|
| [c-spec-architect.md](c-spec-architect.md) | ADR-0031 の全文の案 | ADR-0031 の骨組み (D1〜D12) |
| [c-network-tech-reviewer.md](c-network-tech-reviewer.md) | ADR-0032 の全文の案 | ADR-0032 の骨組み (D1〜D11) と写像の表 |
| [c-ecosystem-reviewer.md](c-ecosystem-reviewer.md) | NetBox 4.7 の事実の確認 | 両 ADR の事実 (未確認だったものを確認済みに) |
| [c-linguist.md](c-linguist.md) | 既存の文書に入れる文 | ADR-0005・0011・0017・0027、CLAUDE.md、docs の直し |
| [c-dsl-designer.md](c-dsl-designer.md) | 補足 YAML と報告の形 | ADR-0031 D5・D7 |
| example-author (このファイルの上の節) | 試し書き p1〜p4 | 規約で決まらない所の確認 (下の B の 1〜12 の行き先) |

### 統合のときに直した報告の誤り

報告の本文はそのまま残し、ADR では直した形を使った。

- **c-spec-architect (ADR-0031 の案)**
  - D11 L3 で secondary IP を `transformed` で報告するとした。情報を落とすので `dropped` に直した
  - D5 の `inferred` の例に「名前の VLAN 番号から SVI を推定する」を挙げた。ADR-0011 D11 に反する。1.0 のアダプターには `inferred` を付ける規則がないと書き直した
  - D5 の `fatal` に「VC.name と master がどちらも取れない」を挙げた。VC の name は必須で、いつも取れる。「master がなく、master から取る値が決まらない」に直した
  - D3 で範囲の外の機器との BGP セッションを論じた。最初の版は制御プレーンを出さない (D10) ので、プラグインを読む版で決めると直した
  - D6 の `source_refs` の例に BGP プラグインのモデルを入れた。最初の版はプラグインを読まないので、L2VPN の例に替えた
  - D9 で、補足が古い id を指したとき「新しい id が 1 つに決まれば `transformed` で続ける」とした。アダプターは前回の出力を持たず、どの新しい id に当たるかを決めるのは推定になる。生成したトポロジーにない id を指したら `fatal` で止め、候補を案内に並べる形にした (Pass B のまとめ §2 の 16 と合う)
  - D2 の REST の cursor を「NetBox 4.6 以降」とした。原文の文書に入った版の記載がない (c-ecosystem-reviewer §3)。「使える版では使ってよい」にした
  - References で `source_refs` を RFC 8345 の supporting-node の拡張とした。出典の記録で、supporting 関係とは別のものなので外した
  - D2 の関数の戻り値がトポロジーだけだった。報告も返すので `(MLNDLTopology, Report)` に直した
  - 「`dropped` と `out_of_scope` の分け目」を書いていなかった。c-network-tech-reviewer は `out_of_scope` を「黙って捨てる」と定義していて食い違った。「mlndl に書く場所があるのに写せなかった = `dropped`、mlndl がもともと書かない = `out_of_scope` (件数だけ要約)」に揃えた
- **c-network-tech-reviewer (ADR-0032 の案)**
  - 報告の語を「ADR-0031 D6」、互換の表を「ADR-0031 D14」で指した。ADR-0031 では報告の語は D5 で、D14 はない
  - `out_of_scope` を「黙って捨てる (報告にも出さない)」とした。上のとおり件数だけを要約に出す形に揃えた
  - Interface の `mgmt_only` を `dropped` (推定) とし、`inferred` で受けるとした。1.0 では `inferred` を使わない。`mgmt_only` は NetBox の中の制限の印で、リンクの役割とは別なので `out_of_scope` にした
  - VLAN の `tenant`・`role` を「`dropped`、報告は既定で出さない」とした。`dropped` は既定で出す語なので `out_of_scope` にした
  - MLAG・VTEP を `dropped` とした。NetBox のコアにないものは捨てるのではなく、補足で書くもの。「補足」の列に分けた
  - CircuitTermination の `port_speed` の単位、VC の name の一意性、Rack と Cluster の slug、Django の SlugField の文字を「未確認」とした。c-ecosystem-reviewer が確かめた (Kbps、一意でない、slug を持たない) ので直した。`port_speed` は 1.0 から `link_speed` の元に使う
  - VLAN の id の規則を「Group 指定あり、または衝突」で接尾辞とした。Pass B の試し書き b1 の結果 (衝突したときだけ接尾辞、Group があれば scope + Group の slug、Site だけなら Site の slug) に合わせた
  - 「Pass A の網tech-reviewer F3」は Pass B の network-tech-reviewer F3 の誤り
  - Consequences で「言語の変更はゼロ」とした。SVI の紐づけ忘れを info にする 1 件がある
  - FHRP の `priority` の範囲を書いていなかった。NetBox は 0〜255、mlndl の VRRP は 1〜254 なので、外れたら書かずに報告する行を足した。IPv6 の VIP がリンクローカルでないときの扱いも足した
- **c-linguist (既存の文書の文)**
  - ADR-0032 の D の番号を「D5 = VLAN の id、D6 = VC」としていた。確定版は D4 = VLAN の id、D5 = VC、D6 = サブ IF
  - style-guide の文案で「`-<スコープ>` と `-N` は混ぜない」とした。Pass B の決定は「スコープを付けて、それでも重なれば `-N`」で、両方が付くことがある。非対称も許す。文案を使わずに書き直した
  - ADR-0011 D3 の注記を「例外…これは例外ではなく」と書き、自分で打ち消していた。「改名はアダプターのすることで、言語の規則は変えない。畳んだあとの 1 台から見た名前として読む」にした
  - validator のメッセージの書き換えを提案した。実装のメッセージ (Pass B のあと直したもの) をそのまま使った
  - deferred.md の `source_refs` の形を `{system, type, id}` とした。ADR-0031 D6 の `{model, pk}` に合わせた
- **c-dsl-designer**
  - スコープのない VLAN の衝突を `fatal` の例にした。`-N` の規則で決まるので止めない
  - `port_speed` を `inferred` の例にした。単位が Kbps と確かめられたので `transformed`
  - 「IR で 3〜5 倍サイズが減る (Pass A の実測)」とした。Pass A に実測はない。ADR には入れなかった
  - `svi_bindings` の対象のキーを `interface:` とした。c-spec-architect の `target:` に揃えた (`meta.netbox.source_refs` と同じ `{model, pk}` を受ける)

### 検査の結果

- `python -m pytest`: 650 passed (SVI の紐づけ忘れの試験の改名と、`tests/fixtures/valid_netbox_meta.yaml` の試験を含む)
- p1・p2・p4 の YAML は `python -m mlndl validate --strict` で通る。p1〜p4 の JSON と YAML はすべて読める。p3 は `fatal` で YAML を出さない見本
- `tests/fixtures/valid_netbox_meta.yaml` は `python -m mlndl validate --strict` で INFO 1 件 (VLAN に結んでいない SVI) だけを出して通る
