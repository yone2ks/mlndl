# ADR-0030 Pass C — 試し書き

Pass A の草案 (`drafts/0030-vswitch-as-node.md`) は見ず、CLAUDE.md の
「MLNDL フォーマット概要」と、下に挙げた Pass B の判断・試し書き (`../passb/b1`〜`b4`) だけを
入力に、ゼロから書いた。

## 前提 (Pass B 判断から蒸し返さない)

- vSwitch はホストごとの L1 の機器。`role: vswitch`、`implementation` と `device_type` は書かない、
  `attaches_to: <ホスト>`
- アップリンクは vSwitch の L1 IF で `attaches_to: {interface: <vmnic>}`。vmnic と線で結ばない。
  vDS の LAG は vSwitch の LAG。ToR 側の LAG・ES は ToR に書く
- VM の vNIC とホストの vmk (Linux の mgmt0、Hyper-V の管理 OS の vNIC も同じ) は、
  vSwitch のポート (vSwitch の L1 IF) と L1 リンクで結ぶ
- VLAN のポートは vSwitch のポートとアップリンク (の LAG)。vNIC は書かない
- vmk の IP はホストの L3 IF で、ホストの vmk の L1 IF に `attaches_to: {interface:}` で載せる
- SR-IOV の VF と macvtap: ホストの L1 IF を PF / 親の vmnic に `attaches_to: {interface:}` で載せ、
  VM の vNIC と線で結ぶ
- 仮想の線 (ホストの中の線) には `link_speed` を書かない
- 新しい検査 (error、まだ実装していない):
  1. 1 つの L1 IF は、L1 リンク 1 本の端にしかならない
  2. L1 IF の `attaches_to: {interface:}` の先の IF の機器は、自分の機器か、自分の機器の
     `attaches_to` の先
  3. 1 つの L1 IF の上に載る IF のうち、載る先と別の機器のものは 1 つまで (同じ機器の IF は数えない)
  4. L1 リンクの片端の機器が `attaches_to` でホスト H に載るなら、もう片端の機器は H か、H に載る機器
  5. 別の機器の L1 IF の上に載る L1 IF は、L1 リンクの端にならない

## ファイル一覧

| ファイル | 想定結果 | 確かめること |
|---|---|---|
| [p1-virtualized-dc.yaml](p1-virtualized-dc.yaml) | valid | 仮想化 DC の見本。ESXi 3 台、ToR 2 台 (MLAG: ToR ごとの LAG + `ethernet_segments`)、border 1 台。各ホストに vDS のインスタンス (vSwitch) 1 つ、LACP の LAG でアップリンク 2 本。VRRP の組の FW の VM 2 台が同じ esxi-01 に (ホスト障害の単一点を構文から読める)、アプリの VM を esxi-02 / esxi-03 に。VLAN 3 つ (vlan-10 管理 vmk、vlan-100 FW の外側で ToR の VRRP、vlan-110 FW の内側 + アプリで FW の VRRP)。ToR に SVI と VRRP、border と ToR の eBGP。各ホストの vmk0。のちに `tests/fixtures/valid_virtualized_dc.yaml` を置き換える候補 |
| [p2-kvm-sriov-macvtap.yaml](p2-kvm-sriov-macvtap.yaml) | valid | KVM のホスト 1 台。Linux bridge 2 つ (br-ext はアップリンクあり、br-internal はアップリンクなしの内部用)、VM 3 台 (vm-a は bridge 経由、vm-b は SR-IOV の VF 経由 + 内部 bridge、vm-c は macvtap 経由 + 内部 bridge)、ホストの管理 IP、ToR 1 台。SR-IOV の VF と macvtap はホストの L1 IF として PF / 親 vmnic の上に載せ、VM の vNIC と線で結ぶ |
| [p3-1-two-links.yaml](p3-1-two-links.yaml) | error (ADR-0030 を実装すると) | 検査 (1) の誤り: `esxi-01-vmnic0` が物理と仮想の L1 リンク 2 本の端になっている。正しくは vSwitch のアップリンクは `attaches_to: {interface: vmnic}` で載せ、仮想の線は書かない |
| [p3-2-attaches-to-other-host.yaml](p3-2-attaches-to-other-host.yaml) | error (ADR-0030 を実装すると) | 検査 (2) の誤り: `esxi-01` の上の vSwitch のアップリンクが、別のホスト `esxi-02` の vmnic を指している |
| [p3-3-two-stacks-same-base.yaml](p3-3-two-stacks-same-base.yaml) | error (ADR-0030 を実装すると) | 検査 (3) の誤り: 1 枚の vmnic の上に、別の機器 (2 つの vSwitch) のアップリンクが同時に載っている。SR-IOV の VF 複数は同じ機器なので数えない例外は保つ |
| [p3-4-link-ends-at-wrong-host.yaml](p3-4-link-ends-at-wrong-host.yaml) | error (ADR-0030 を実装すると) | 検査 (4) の誤り: `esxi-01` の上の VM の vNIC が、別のホスト `esxi-02` の vSwitch のポートと線で結ばれている |
| [p3-5-stacked-and-linked.yaml](p3-5-stacked-and-linked.yaml) | error (ADR-0030 を実装すると) | 検査 (5) の誤り: VM の vNIC を vmnic1 に `attaches_to` で載せ、そのうえで vSwitch のポートとも線で結んでいる。検査 (1)〜(4) には当たらない (統合で書き直した。下を参照) |

## 今の mlndl で確かめる方法

- **p1 と p2** は、今の mlndl の validator にそのまま食わせて valid になるつもりで書いた
  (ADR-0030 の新しいフィールドを使っていないので)。`python -m mlndl validate --strict` で
  warning も出ないはず
- **p3-1〜p3-5** は、今の mlndl には検査 (1)〜(5) がないので黙って通る。ADR-0030 を実装すると
  error になる

## Pass C の判断に残した点 (レポートに回す)

1. 検査 (1) と検査 (5) の重複: p3-5 の構成は検査 (1) でも検査 (5) でも捕まる。どちらで止めるか、
   重ねて出さないか
2. VM の vNIC を L3 IF の `attaches_to: {interface:}` だけで十分と言えるか (vSwitch のポート
   との L1 リンクは常に 1 対 1 なので、VLAN のポートをたどって VM の IP を導ける)
3. SR-IOV の VF を VLAN の access_ports に書いたとき、VF の上に載る L3 IF の node (VM) と
   VLAN のポートの node (ホスト) がずれる。VLAN の端点の導き方 (ADR-0013 D7) を p2 で確かめる
4. 内部用の bridge (アップリンクなし) に 1 ポートだけが載っているときの扱い。
   今の mlndl は bridge の警告 (ポート 1 つ) を出すが、ここでは bridge ではなく vSwitch として
   書いたので検査されない

## 統合で確かめたこと・直したこと (2026-12-05)

- 確かめた結果: 7 本とも今の mlndl で `--strict` を通る。ADR-0030 D6 の 5 つの検査を書き捨てのスクリプトで試すと、p1 と p2 はどれにも当たらず、p3-1〜p3-5 はそれぞれ狙った検査 1 つだけに当たる
- p3-5 を書き直した。最初の版 (アップリンクを vmnic に載せ、さらに vmnic と線でも結ぶ) は検査 (1) と (5) の両方に当たっていた。この形は Pass A の変種 (a) と同じで、検査 (1) で止まる。検査 (5) でしか止まらない誤り (vNIC を vmnic に載せたうえで vSwitch とも結ぶ) に替えた。(1) と (5) が両方当たる書き方は、直し方が違うので両方出す (ADR-0030 D6)
- VLAN の端点 (`derive.vlan_endpoints`): p1 は vmk0 の 3 つ・FW の 2 つ・アプリの 2 つの IP に届く。p2 は VF 経由の vm-b と macvtap 経由の vm-c の IP にも届く。VF を VLAN のポートに書くと、ポートの機器 (ホスト) と L3 IF の機器 (VM) が違うが、端点は 1 ホップの線の相手の L3 IF なので問題ない (「判断に残した点」3)
- p1 は 255 行で、今の `tests/fixtures/valid_virtualized_dc.yaml` (287 行、vSwitch を書かない) より短い。vmk をサブ IF で書く回り道がなくなったため

「判断に残した点」への答え:

1. 検査 (1) と (5) の重複: 上のとおり。両方出す
2. VM の vNIC と vSwitch のポートの線は省けない。省くと VLAN の端点が VM に届かない (ADR-0030 の Context)
3. 上のとおり。問題ない
4. アップリンクのない内部用の vSwitch は機器として書く (ADR-0030 D2)。ポートが 1 つの vSwitch を warning にする検査は足さない

報告のほかの点:

- vSwitch の LAG の `node` は vSwitch (ADR-0030 D3)。今の fixture の `lag-esxi01-uplink` (ホストの LAG) は、fixture を置き換えるときに直る
- vSwitch の id: ADR は `vsw-<ホスト>-<名前>` とだけ決め、ホストの id のハイフンを残すかは決めない (id の文法と一意性だけが規範。ADR-0002)
- 仮想の線の `link_role`: 推奨値 (`virtual` など) は足さない。線が仮想かは両端の機器から導ける (ADR-0030 D7)
