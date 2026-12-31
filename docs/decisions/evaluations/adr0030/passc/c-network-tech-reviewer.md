# ADR-0030 Pass C — network-tech-reviewer (技術の最終確認)

エージェントの報告を残す。統合で直したことは `README.md` に書く (NSX の例を TEP の部分だけにする、など)。

## 1. D2 の境界

アップリンクの有無ではなく、「ホスト OS が独立に作れる転送の単位を複数持てるか」を基準にする。

- (i) ホスト OS の設定 (`ip link add type bridge` / `ovs-vsctl add-br` / `New-VMSwitch` / vDS のホストのインスタンス) で、同じ種類の転送の実体をそのホストに複数作れる。1 つしか持てない構造 (Junos の既定の `bridge`、Cumulus の VLAN-aware bridge) は当たらない
- (ii) ホストの L1 IF (vmnic・vNIC・veth・管理 vNIC) が、その転送の実体ごとに専属で属する。所属が機器全体の設定で決まる (Arista の `switchport access vlan 100`、Cumulus の 1 本の bridge の `bridge-ports`) 場合は当たらない

振り分け:
- **機器にする**: vSS / vDS のホストのインスタンス、Hyper-V の Virtual Switch (External / Internal / Private とも)、SET、Linux bridge (`br0` / `docker0` / `cni0` / `virbr0`)、OVS の bridge (`br-int` / `br-ex`。patch port だけで外に出ない integration bridge も)
- **機能にする**: Cumulus の VLAN-aware bridge、Arista の VLAN、Junos の `bridge-domain` と `virtual-switch` のルーティングインスタンス (1 つのプロセスの中で VRF のように切るだけ)
- **割れうる例**: VyOS / Linux ルーターの中の bridge は (i)(ii) を満たすので機器として書いてよい。SVI で足りるなら書かずに済む

根拠: Linux の bridge は FDB と STP を bridge のデバイスごとに持つ。OVS の bridge は datapath ごとに独立。vDS はホストごとの host proxy switch が転送する。

## 2. 検査 (1)〜(5)

- (1) ブレークアウトは別々の L1 IF なので当たらない。passive optical tap / 光スプリッタはタップの機器を L1 ノードとして間に挟むのが正しい。D6 に「範囲外」と 1 行添えれば足りる
- (2) 偽陽性・偽陰性なし
- (3) (改) VF 2 つは通る、vSwitch 2 つと同じ vSwitch のアップリンク 2 つは error。NPAR は別の vmnic に見えるので区別は要らない
- (4) 片端が `attaches_to` を持たないと働かない (EVE-NG で、書かれた VM と `attaches_to` のない機器を結ぶラボ)。この見逃しは許容範囲
- (5) Linux の VLAN の子 IF や bond を L1 IF に書く人、macvtap (どのモードでも)、SET の管理 OS の vNIC は、どれも同じ機器か線を持たないので当たらない。偽陽性なし

## 3. ADR に載せる例

- ESXi の vmk0: a1 のとおり。VST / VGT は vmk の vSwitch 側のポートの access / trunk から読める
- KVM の管理 IP: 実機では `br0` 自体に IP を振ることが多い。mlndl では bridge は機器で IP を持たないので、ホストの `mgmt0` を bridge のポートと線で結び、L3 IF を `mgmt0` に載せる。D4 に 2 行の注記を勧める
- Hyper-V の管理 OS の vNIC: ホストの L1 IF を SET のポートと線で結ぶ
- NSX の TEP (vmk10): ホストの L1 IF・仮想の線・L3 IF を vmk0 と同じ形で書き、L3 IF を `layer2.vteps` の `sources` に書く。報告では L2VNI と VLAN の例まで書いたが、方式名を構文に入れない方針で VXLAN と Geneve を同じ構文で書ける
- macvtap: bridge / vepa / passthru のどれでも書き方は同じ。モード名は書かない

## 4. D7 (書かないもの) の最終の一覧

- インターフェース・配線: vNIC / アップリンク / vmnic の MTU (ADR-0020 で先送り)、MAC・UUID・PCI slot・NUMA、仮想の線の `link_speed`
- チーミング・LAG: LACP 以外の方式 (originating port ID / IP hash / LBT / explicit failover)、failback・notify switches・beacon probing、LACP の priority と rate、どのアップリンクが転送するか
- L2 の学習とセキュリティ: MAC 学習・aging、STP・BPDU Guard、promiscuous / MAC address changes / forged transmits、NIOC・Traffic Shaping
- 管理面: dvSwitch のまとまり (deferred へ)、port group の名前 (VLAN の `name` / `description`)、vMotion の範囲、クラスタの所属
- NSX: Transport Zone、segment profile、分散ルーターと分散 FW (範囲外)。NSX Edge は普通の VM として書ける
- ハードウェアのオフロード: DPU / SmartNIC の eSwitch (範囲外)、VF の数・spoof check、VMQ / RSS / RDMA
- LAG を組まないアップリンクを VLAN に複数書くと、両方が転送しているように読める

## 推奨

このまま採れる。D2 を (i)(ii) に、D4 に NSX の TEP と Linux の `br0` の注記、D7 を上の一覧に。(1)〜(5) は 1.0 の前に error で入れてよい。
