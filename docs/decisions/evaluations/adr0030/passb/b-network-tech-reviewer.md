# ADR-0030 Pass B — network-tech-reviewer

エージェントの報告をそのまま残す。誤りと確かめた結果は `summary.md` に書く。

## 1. 実際の構成が書けるか

- **vSS / vDS (LACP の LAG あり)**: 書ける。a1 で確認した形 (アップリンクを LAG にまとめる)。
- **vSS / vDS (LACP の LAG なし、active/standby・originating virtual port ID・LBT)**: `trunk_ports` に 2 つのアップリンク IF を別々に 1 行ずつ並べる形になる。これは技術的に誤って読める。vSS の active/standby は同時に 1 本だけ forward、ESXi の LBT は MAC ごとに 1 本に貼りつく。トポロジー上は 2 本のポートが同じ VLAN の trunk として両方 up に見える。チーミング方式を書かない (D7) ので区別が出ない。ADR-0022 の粒度 (DF は書かない) と同じ扱いとするか、D7 に明記する必要がある。
- **Hyper-V の Virtual Switch**: 1 台のホストに Virtual Switch が複数、vmnic はひとつの Switch に専有、管理 OS の vNIC (host vNIC) も VM と同じ形で書ける。
- **Hyper-V SET**: SET は LACP を張れず、2〜8 本の vmnic を独立に結ぶ。SET 自体を vSwitch ノードにし、アップリンクを 2 本の vmnic に `attaches_to` させれば書ける。LAG にできないので、上の「LAG なし複数アップリンク」と同じ。
- **KVM の Linux bridge / OVS**: 1 ホストに bridge が複数置ける。D2 に当てはまる。patch port / veth pair で bridge どうしをつなぐ場合も、両端を 2 つの bridge ノードの L1 IF にして線で結べる。
- **macvtap**: VM の vNIC が親の vmnic に直接 bind (vSwitch を通らない)。VM の vNIC を `attaches_to: {interface: <vmnic>}` にして載せれば書ける。ただし VLAN のポートにどこを書くかが曖昧 (vmnic か vNIC か)。D4 に macvtap・passthrough を追記した方がよい。
- **SR-IOV の VF**: D4 で書ける。ただし D6 (3) の例外が必要 (未決 6)。
- **NPAR**: 1 枚の物理 NIC をファームウェアで複数 PF に分割。PF ごとに vmnic を並べれば実機の見え方と一致し、妥当。用語表に「vmnic = ホスト OS から見える NIC (PF)」と明記するとよい。
- **DPU / SmartNIC**: DPU 上の eSwitch はホストから見ると別の制御ドメイン。DPU をもう 1 つの L1 ノード (`attaches_to: esxi-01`) にし、その中に vSwitch ノードを置くことになる。範囲外にするか、未決 4 に加えるべき。
- **NSX (Geneve の TEP が vmk)**: TEP は vmk なので a1 と同じ形で書ける。TEP は VTEP なので ADR-0014 の `layer2.vteps.sources` に vmk の L3 IF を入れる。TEP = VTEP の対応を D4 か D7 に一言足すと混乱が減る。
- **コンテナ (veth + Linux bridge、CNI)**: 書ける。ただしコンテナ 100 台で veth 200・線 100 本は行数の面で辛い (未決 7)。
- **nested 仮想化**: `attaches_to` の連鎖で書ける。スキーマは連鎖を制限していない。

## 2. vmk の書き方

- vmk ごとに「ホストの L1 IF + 仮想の線 + vSwitch のポート + L3 IF」を並べればよい。vmk を別の vSwitch に置く構成、vmk ごとに VLAN が違う構成も書ける。
- ただし vmk は「vSwitch 側でタグを剥がす SVI 相当」とも読める。ADR-0011 の L3 IF は `{vlan:}` で SVI にできるので、vmk の L3 IF は `attaches_to: {vlan: vlan-10}` の方が意味に忠実かもしれない。「vmk の L3 IF は vmk の L1 IF と SVI のどちらに載せるか」を未決に挙げるべき。

## 3. D6 の検査の偽陽性

- **(1) 1 IF 1 リンク**: ブレークアウトは IF が別々なので問題ない。パッチパネルは今は機器として書かない。passive optical tap のように 1 つのポートから信号を 2 か所に分ける構成では止まる (ラボ・監視系で稀にある。ADR-0006 の「2 点を結ぶ」の枠内)。
- **(3) 1 vmnic 1 vSwitch**: Hyper-V の `AllowManagementOS`、NPAR、OVS DPDK、passthrough は当たらない。SR-IOV で 1 枚の PF の上に別の VM の VF が複数載ると「別機器の IF が複数」になり (3) に当たる。例外の文言を「載る機器がすべて vm / container / 未指定で各機器 1 本」に広げるか、「(3) は PF と vSwitch の 1 対 1 を保証する規則で、PF 上の VF は数えない」とする (`attaches_to` の先の IF と同じ機器かどうかで分ける) のが単純。
- **(4) 仮想の線は同じホストの中**: 同じホストの中で vSwitch を通さない vNIC どうしの線は現実にない。ホストをまたぐ仮想の線を見せるラボで、`attaches_to` を持たない物理 ToR と `attaches_to: eve-server` の VM を線で結ぶ fixture があれば (4) で止まる。入れる前に tests/fixtures と eve-lab-builder の fixture を全数検査する必要がある。

## 4. 未決への意見

- **未決 4 (境界)**: Linux ホストの bridge が複数 (`br0`・`br1`・`docker0`・`cni0`) はすべて機器でよい (FDB も別)。ルーターの中の bridge (Cumulus の VLAN-aware bridge、Juniper の bridge-domain) は機能。「別の設定単位で管理される」ものを機器、「同じプロセスの中で VLAN や VRF で切る」ものを機能、と線引きできる。
- **未決 6**: 上のとおり。「PF 上の VF は (3) で数えない」を推奨。
- **未決 8**: VMXNET3 や virtio-net の 10G 表示はハイパーバイザが見せる値で実帯域と関係ない。仮想の線の `link_speed` は書かないのを推奨 (warning)。

## 5. D7 の漏れ・混入

- 漏れ: vNIC・アップリンクの MTU (ADR-0020 で先送り)、チーミングの failback / notify switches、vNIC の MAC・UUID・PCI slot (ADR-0022 問い 5)、NSX の Transport Zone・segment profile。
- NSX の分散ルーターは転送の実体でもあるので、「将来の ADR で」の但し書きがあると明確。
- 混入はなし。

## 補足

D3 の「ToR 側の LAG と ES は ToR に書く。vSwitch の LAG は ES に入れない」は、BUM の配送・DF の選挙が ES 側だけで起きる実機の挙動と一致する。

## 推奨

**直して採る**。D6 (3) の SR-IOV の例外、LAG なしの複数アップリンクの読まれ方 (D7)、D6 (4) の既存 fixture の確認、vmk の L3 IF の載せ先、DPU / macvtap / NSX の TEP の追記を Pass C で決める。
