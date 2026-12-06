# ADR-0030 Pass B のまとめ

5 つのエージェントの Pass B (横断の評価) と試し書き (b1〜b8) を並べ、一致した所・分かれた所・報告の中の誤り・ユーザーに決めてもらう所を整理する。各報告は同じディレクトリの `b-*.md`。

5 つとも **「直して採る」**。案 N (vSwitch をホストごとの L1 の機器にし、アップリンクは vmnic の上に載る L1 IF) の骨組みを退ける意見はなかった。

## 試し書き

どれも今の mlndl で `--strict` を通る (D6 はまだ実装していない)。D6 の 4 つの検査を書き捨てのスクリプトで試し、どれに当たるかを確かめた。

| ファイル | 内容 | D6 の試作 |
|---|---|---|
| `b1-kvm-ovs-containers.yaml` | KVM のホスト 1 台、OVS の bridge 2 つ、VM 2 台、veth のコンテナ 1 つ、ホストの管理 IP | 当たらない |
| `b2-active-standby-no-lag.yaml` | ESXi 2 台、vSS で LAG を組まない active/standby、vmk0 と vmk1 (別の VLAN) | 当たらない |
| `b3-sriov-and-vswitch.yaml` | 同じホストで VM-A は vSwitch 経由、VM-B は同じ PF の VF 2 つ経由 | 当たらない |
| `b4-hyperv-set.yaml` | Hyper-V の SET (LACP なし)、管理 OS の vNIC 2 つ | 当たらない |
| `b5-d6-1-two-links.yaml` | vmnic が 2 本の線の端 | (1) だけに当たる |
| `b6-d6-2-uplink-other-host.yaml` | esxi-01 の vSwitch のアップリンクが esxi-02 の vmnic に載る | (2) だけに当たる |
| `b7-d6-3-two-vswitches-one-vmnic.yaml` | 2 つの vSwitch が同じ vmnic に載る | (3) だけに当たる |
| `b8-d6-4-vnic-cross-host.yaml` | esxi-01 の VM が esxi-02 の vSwitch と線で結ばれる | (4) だけに当たる |

既存の valid の fixture 17 本、examples 7 本、Pass A の a1〜a3 は D6 のどれにも当たらない。当たる既存のファイルは次の 2 つだけ。

- `a4-uplink-by-link.yaml`: (1)。意図どおり
- `tests/fixtures/experimental_vswitch_A_chain.yaml`: (3)。drafts/0007 で退けた「vNIC を vmnic に `attaches_to` で載せる」アプローチ A の見本。テストからは参照されていない。実装のときに消すか invalid に移す

## 一致した所

1. **`implementation` は書かない** (linguist・dsl-designer・spec-architect・example-author。network-tech-reviewer は触れていない)。既存の 3 値は「どんな技術で実現された箱か」の排他的な軸で、vSwitch はどれにも入らない。`software` は広すぎる。`virtual` は `vm` を含む。`vswitch` を値にすると `role` と二重になる。リファレンスに「書かない箱は vm / physical / container のどれでもない」と注記する
2. **仮想の線の `link_speed` は文書で「書かない」を勧め、検査は足さない** (linguist・dsl-designer・spec-architect・example-author)。network-tech-reviewer は warning を推した。しかし仮想の線かどうかは `attaches_to` から導くので、`attaches_to` を書かない VM (EVE-NG のラボの多く) では見分けられない。文書の注記にとどめる
3. **D6 (2)(4) の「ホスト」は `attaches_to` の 1 段先**と明記する (spec-architect・dsl-designer)。連鎖の意味は約束しない
4. **ADR-0019 (機器の中に L1 IF を書く糖衣) はこの ADR の後**。先に再開すると、糖衣が L1 IF の `attaches_to` を想定しないままになる (spec-architect・dsl-designer)。example-author は「1.0 の前に再開する価値がある。ただし D2〜D4 を決めてから」で、順序は同じ
5. **D2 の境界の文言を判定できる形にする** (linguist・spec-architect・network-tech-reviewer)。草案の「ほかの機器とは別に設定される転送の実体」は読み方で割れる。案は「1 台に複数置け、それぞれがアップリンクを専有する」の 2 段。Cumulus の VLAN-aware bridge は (i) で外れ、Linux の br0 / br1・OVS の bridge は機器になる
6. **Amends を広げる** (spec-architect): CLAUDE.md §1 の `attaches_to` の表 (`{interface:}` は「物理ポート」に限らない)、§9 の全体、`docs/reference/layer1.ja.md`、`docs/concepts.ja.md`、`docs/exporter-cytoscape.md`。ADR-0005 D1 の表と CLAUDE.md §9 の書き換え案を ADR に書く
7. **D4 に例を足す**:
   - ホストの管理 IP (vmk・Linux の mgmt0・Hyper-V の vEthernet) は同じ形 (ホストの L1 IF + 仮想の線 + vSwitch のポート) (example-author)
   - SR-IOV の書き方を独立した例に (example-author)
   - NSX の TEP は vmk で、ADR-0014 の VTEP の `sources` にその L3 IF を書く (network-tech-reviewer)
8. **D7 に足す** (network-tech-reviewer・example-author):
   - 書かない値の追加: vNIC・アップリンクの MTU (ADR-0020 で先送り)、vNIC の MAC・PCI slot、チーミングの failback などの細かい設定、NSX の Transport Zone
   - LAG を組まないアップリンクを 2 つ VLAN に書くと、両方が転送しているように読める。active/standby・LBT・SET はどれも同じ形になり、方式は書かない
9. **用語**: 「アップリンク」(vSwitch の L1 IF) と `link_role: uplink` (L1 リンクの注釈) は別物と D3 に注を書く。「仮想の線」の定義は「両端が同じホスト H (H 自身か H に載る機器) の L1 IF」に絞り、D6 (4) と地続きにする (linguist)

## 報告の中の誤り (確かめて直したもの)

- **「SR-IOV の VF が複数載ると D6 (3) に当たる」** (network-tech-reviewer)、**「VF の例外は `attaches_to` が PF の機器を指す別のノードのとき」** (dsl-designer): 草案 D4 の VF は **ホストの L1 IF** で、PF と同じ機器。D6 (3) が数える「別の機器の IF」に入らない。b3 で確かめた。ただし草案の D6 (3) の文「同じ機器の IF が複数載るのは許す (SR-IOV の VF)」は、「載る側どうしが同じ機器」とも「載る先と同じ機器」とも読め、2 つのエージェントが読み違えた。文言を直す (下の「分かれた所 3」)
- **D6 に 5 つ目「`attaches_to: {interface:}` を持つ L1 IF は L1 リンクの端にならない」** (dsl-designer): そのまま入れると、VF と vNIC を結ぶ線 (b3 の `link-vm-b-vf0` / `vf1`) が error になる。「SR-IOV の VF は線なしで vmnic の上に載る」という前提が草案と違う
- **vmk の L3 IF を `attaches_to: {vlan:}` (SVI) にする方が意味に忠実** (network-tech-reviewer): a3 (1 台のホストに同じ番号の別の L2) に vmk を SVI で 2 つ足すと、ADR-0026 D4 の error (「ホストで VLAN ID 10 が重複」) に戻った。SVI はその機器の番号を使うので、案 L' と同じ問題がホストに戻る。草案の形 (vmk の L1 IF + 仮想の線) のままにする
- **D6 (4) で既存の fixture が崩れるおそれ** (network-tech-reviewer): 全数を確かめ、崩れないことを確かめた (上の表)。EVE-NG のラボは両端が同じホストに載るか、どちらも `attaches_to` を持たない (spec-architect も同じ結論)
- **「`vsw-` は `pod-` / `vpc-` / `tenant-` と並ぶ箱のプレフィックス」** (linguist): ADR-0002 D7 にノードのプレフィックスはない。草案どおり見本の慣習にとどめる

## 分かれた所

### 1. 「物理構成図」の語 (未決 1)

- **語を残し、定義だけ直す** (spec-architect): 書き換えが少ない。「物理」と「論理」の軸は ADR-0005 で繰り返し使われる
- **「配線構成図」に変える** (linguist): 「物理」と書いて「物理に限らない」と注釈するのは初見の読者を迷わせる。「基盤構成図」は `attaches_to` の訳語「基盤」とぶつかる
- 規範の文書で語を使うのは ADR-0005 (5 か所)・ADR-0010 (1)・CLAUDE.md (1) の 7 か所 (linguist の grep)。`docs/concepts.ja.md`・`docs/reference/layer1.ja.md` は「物理の構成」と書いていて、こちらも直すことになる

**ユーザーに決めてもらう**。

### 2. `role: vswitch` を推奨語彙に足すか (未決 3)

- 足す (linguist・example-author): VMware・Hyper-V・Linux・OVS で通じる。試し書き 8 本で全部 `role: vswitch` を書いた。ndl-viz の既定のスタイルが当たる
- 決めずに先送り (spec-architect): informative の加算で、1.0 の後でもできる
- `dvswitch` は足さない (linguist)。vDS のホストごとのインスタンスも `role: vswitch`

推奨: **足す** (推奨は 10 語になる)。「推奨しない語彙」からは `vswitch` / `dvswitch` を外し、`dvswitch` は「`vswitch` を使う」と案内する。

### 3. D6 (3) の文言 (未決 6)

| 案 | 内容 | b3 (VF 2 つ) | b7 (vSwitch 2 つ) | 同じ vSwitch のアップリンク 2 つを 1 つの vmnic に |
|---|---|---|---|---|
| 草案 | 別の機器の IF は 1 つの機器のものだけ | 通る | error | 通る (dsl-designer の指摘する穴) |
| 改 | 載る先の IF と**別の機器**の IF は、1 つの IF の上に 1 つまで。載る先と同じ機器の IF (VF) は数えない | 通る | error | error |

既存のサンプルで「改」と草案の結果は同じだった (試作で確かめた)。**推奨: 改**。例外の文がなくなり、SR-IOV を特別扱いしない。

### 4. macvtap の書き方

network-tech-reviewer は「VM の vNIC を `attaches_to: {interface: <vmnic>}` で載せる」とした。この形は `experimental_vswitch_A_chain.yaml` と同じで、VM が 2 台あると D6 (3) に当たる。
macvtap のデバイスはホストのものなので、**SR-IOV の VF と同じ形 (ホストの L1 IF を vmnic に載せ、vNIC と線で結ぶ)** で書ける。D4 に VF と並べて書くのを推奨する。

### 5. 載る IF に線も引けること (dsl-designer の穴 (a))

VM の vNIC が vmnic に `attaches_to` で載り、同時に vSwitch のポートとも線で結ばれる、という食い違いは D6 で止まらない。

- (a) 5 つ目の検査「**別の機器の** IF の上に載る L1 IF は、L1 リンクの端にならない」を足す。VF (同じ機器) と vSwitch のアップリンク (線を持たない) は通る。試作では既存のサンプルのどれにも当たらなかった
- (b) 足さない。改めた D6 (3) で多くは止まる

Pass C で決める。推奨は (a)。

### 6. D5 の導出とエクスポーターの形

- 導出: dsl-designer は `l1_interface_supports(topology) -> dict[str, str]` (1 段だけ。LAG・ES は呼び出し側で `port_legs` などと組む)。spec-architect は「1 段の小さい関数 + VM の出口までを組む関数」の 2 層。両立する。名前は Pass C で決める
- エクスポーター: dsl-designer はノードの要素に規範キー `uplinks` (`{id, name, attaches_to: {interface, interface_name, node}}`) を足す案。vSwitch 以外でも `attaches_to: {interface:}` を持つ L1 IF なら出すので、`uplinks` という名前が VF に合うかを Pass C で見る

### 7. LAG を組まないアップリンク

- network-tech-reviewer: 2 本とも転送しているように読める。D7 に明記する
- example-author: VLAN の `trunk_ports` に同じ組が VLAN ごとに並ぶ (b2 は 2 つの VLAN に 8 つずつ)
- dsl-designer: 「vSwitch のアップリンクの一部しか VLAN にない」の warning を deferred に

推奨: この ADR では D7 に書くだけにする。warning は deferred に。

## ユーザーに決めてもらうこと

1. 「物理構成図」の語: 残して定義を直すか、「配線構成図」に変えるか
2. `vswitch` を推奨語彙に足すか (推奨: 足す)

ほかは推奨どおりで Pass C の草案を書ける。D2 の文言 (一致した所 5) は Pass C で linguist・network-tech-reviewer に確かめてもらう。
特に、アップリンクを持たない vSwitch (VM どうしだけの内部用の vSwitch、`docker0` のような NAT の bridge) が 2 段の基準の (ii) で外れないかを確かめてもらう。

## ユーザーの判断 (2026-12-05)

| 項目 | 判断 |
|---|---|
| 「物理構成図」の語 | 残す。ADR-0005 D1 (a) の定義の文だけを「箱とポートを結ぶ線。箱と線が物理か仮想かは問わない」に直す |
| `vswitch` を推奨語彙に足すか | ユーザーは触れなかったので、推奨どおり足す (10 語に)。`dvswitch` は足さず、`vswitch` に案内する。Pass C の草案で変えられる |

ほかは各項目の推奨どおりで Pass C に進む。D6 (3) は「改」、macvtap は VF と同じ形、5 つ目の検査は (a) を足す、LAG を組まないアップリンクは D7 に書くだけ。
