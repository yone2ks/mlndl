# ADR-0030: vSwitch を L1 の機器として書く (L1 は物理に限らない)

- **Status**: Accepted (2026-12-05 に Pass C で決め、2026-12-06 に実装した。D10 は実装のときに足した)
- **Date**: 2026-12-05 (実装 2026-12-06)
- **Deciders**: mlndl-spec-architect, mlndl-linguist, mlndl-dsl-designer, network-tech-reviewer, mlndl-example-author、ユーザー (「L1 は物理」の制約を外して考えること、vSwitch を機器にする案 N で書くこと、「物理構成図」の語は残して定義だけ直すこと、VM の配置はある時点の配置 (スナップショット) と読むこと)
- **Pass**: C ([Pass B のまとめ](evaluations/adr0030/passb/summary.md) を入力に設計し直した。[Pass A のまとめ](evaluations/adr0030/passa-summary.md)・[Pass A の草案](evaluations/adr0030/passa-draft-0030.md)、[Pass C](evaluations/adr0030/passc/))
- **Supersedes**: [drafts/0007](drafts/0007-vnic-vswitch-bridges.md) (vNIC と vSwitch。`layer2.bridges` に `type` / `nodes` / `uplinks` を足す構想)
- **Amends**: [ADR-0005](0005-mlndl-expressive-scope.md) D1 (a) (「物理構成図」の定義)、[ADR-0003](0003-role-vocabulary.md) (推奨語彙に `vswitch`、推奨しない語彙から `vswitch` を外す)、
  CLAUDE.md §1 (`attaches_to` の表)・§5 (推奨語彙)・§9 (仮想化環境の L1)、`docs/reference/layer1.ja.md`、`docs/concepts.ja.md`、`docs/role-vocabulary.md`、`docs/exporter-cytoscape.md`
- **関連**: ADR-0001 (D4 単一値、D5 の「vswitch が hypervisor に attach する」、D8)、ADR-0004 (`implementation`)、ADR-0006 (L1 リンクは 2 点を結ぶ)、ADR-0011 D9、ADR-0013 D7 (VLAN の端点)、ADR-0014 (VTEP)、
  ADR-0018 (bridge)、ADR-0019 (保留。機器の中に L1 IF を書く糖衣)、ADR-0020 (MTU)、ADR-0022 (粒度)、ADR-0023 (機器ごとの LAG と ES)、ADR-0026 D4 (同じ機器で同じ vlan_id)、ADR-0027 (互換の約束)

## Context

仮想化 DC の見本 (ESXi 3 台・ToR 2 台、VRRP の組の FW 2 台が同じホストに載る) を書いて、次のことが書けないと分かった。

- VM の vNIC がホストのどの vmnic・どの ToR から外へ出るか。vNIC は L1 IF として書き、VLAN の `access_ports` に直接入れるだけで、L1 リンクを持たない
- そのため VLAN の端点 (ADR-0013 D7: VLAN のポート → L1 リンクの相手 → L3 IF) が VM の IP まで届かない
- ESXi の vmk0 は、port group の代わりに「ホストの LAG の上のタグ付きのサブ IF」として書くしかなかった

drafts/0007 (2026-06) は vSwitch を `layer2.bridges` に `type` / `nodes` / `uplinks` を足して書く構想だった。その後の決定と次の点で合わなくなっている。

- `bridges.nodes` を MLAG の `lag.nodes` との類比で正当化していた。ADR-0023 で LAG は機器 1 台になり、`lag.nodes` はなくなった
- `type: vswitch | dvswitch | linux-bridge | ovs` は「方式名は構文に入れない」(ADR-0005 D4 補則 問い 4) とぶつかる
- ADR-0018 の bridge の `ports` は「転送する側 (箱) のポートだけ」。vSwitch に使う側の vNIC を書くと、`ports` の意味が逆になる。
  試し書きでは、vNIC を bridge と VLAN の両方に書くと今の warning (`--strict` で error) に当たり、bridge にだけ書くと VLAN の端点と `vlan_member` の辺が消えた

drafts/0007 と CLAUDE.md §9 は「vSwitch は物理の箱ではないので L1 に属さない」としてきた。しかし今の言語はすでに L1 を物理に限っていない。

- VM は `implementation: vm` の L1 ノードとして書く (ADR-0004)
- valid の fixture 8 本 (EVE-NG のラボ) は、VM どうしを `layer1.links` で 50 本以上結んでいる。EVE-NG の中では Linux bridge で実現される仮想の線である
- `role: provider-network` の箱 (ADR-0017) は L1 ノードだが、物理の 1 台ではない
- ADR-0005 と ADR-0010 D1 は「`layerN` は RFC 8345 の層の番号で、OSI の層番号ではない」とする
- ADR-0001 D5 は、同じ層の中の `attaches_to` の例に「vswitch が hypervisor に attach する」をすでに挙げている

この ADR は「L1 は物理」という制約を外し、そのうえで vSwitch をどう書くかを決める。

### 用語

| 語 | この ADR での意味 |
|---|---|
| vSwitch | ホストの中で VM・vmk・コンテナのフレームを転送する実体。vSS、vDS のホストごとのインスタンス (host proxy switch)、Hyper-V の Virtual Switch と SET、Linux bridge、OVS の bridge |
| ホスト | 機器の `attaches_to` の 1 段先の機器。VM・vSwitch が載る機器 |
| vmnic | ホストの OS から見える NIC (PF)。物理ケーブルの端。NPAR で 1 枚の NIC が複数の PF に分かれるなら、PF ごとに 1 つ |
| vNIC | VM の仮想 NIC (コンテナの veth の VM 側も同じ扱い) |
| vSwitch のポート | vSwitch の L1 IF のうち、vNIC や vmk と線で結ぶもの |
| アップリンク | vSwitch の L1 IF のうち、vmnic の上に載るもの。`link_role: uplink` (L1 リンクの注釈) とは別 |
| 仮想の線 | 両端が同じホスト H (H 自身か、H に載る機器) の L1 IF である L1 リンク |

## Decision

### D1. L1 は「箱・ポート・2 点を結ぶ線」の層で、物理に限らない

L1 は、箱 (`layer1.nodes`)・ポート (`layer1.interfaces`)・2 点を結ぶ線 (`layer1.links`) の粒度で構成を書く層である。
それぞれが物理か仮想かは問わない。箱の実現は `implementation` と `attaches_to` (どのホストの上で動くか) が示し、線が仮想かどうかは両端の機器から導く。

- ADR-0005 D1 の表の (a) を次のように直す。「物理構成図」の語は残す (ユーザーの判断)

  | | 側面 | 定義 |
  |---|---|---|
  | 今 | **物理構成図** | ノード (箱) と物理ケーブル (線) で構成される下位レイヤー |
  | 直した後 | **物理構成図** | ノード (箱) とポートを結ぶ線 (`layer1.links`)。箱と線が物理か仮想かは問わない (ハイパーバイザ・VM・vSwitch・コンテナの veth も同じ形で書く。ADR-0030) |

- `layer1` / `L1Link` / `L1 IF` の名前は変えない (層の番号で、OSI の L1 ではない)
- 線に物理・仮想の別を書くフィールド (`link.type` など) は足さない

### D2. vSwitch は L1 の機器にする

**次の 2 つがどちらも成り立つ転送の実体は、物理でも仮想でも L1 の機器として書く。** どちらかが成り立たなければ、それを持つ機器の機能として VLAN のポートと `layer2.bridges` で書く。

1. 同じ種類の転送の実体を、1 台のホストに複数作れる (`ip link add type bridge`、`ovs-vsctl add-br`、`New-VMSwitch`、vSS の vSwitch0 / vSwitch1)
2. ホストの L1 IF (vmnic・vNIC・vmk・veth) が、どれか 1 つの実体に専属で属する。所属が機器全体の設定で決まるもの (スイッチの各ポートの `switchport access vlan`、1 本の bridge の `bridge-ports`) は当たらない

アップリンクの有無は問わない。振り分けは次のとおり。

| 機器にする | 機器の機能として書く |
|---|---|
| vSS・vDS のホストごとのインスタンス、Hyper-V の Virtual Switch (External / Internal / Private) と SET、Linux bridge (`br0`・`docker0`・`cni0`・`virbr0`)、OVS の bridge (patch port だけで外に出ない integration bridge も) | Cumulus の VLAN-aware bridge、Arista などのスイッチの VLAN、Junos の `bridge-domain` と `virtual-switch` のルーティングインスタンス |

- vDS も、フレームを転送するのはホストごとのインスタンスである。ホストをまたいで 1 つの L2 がつながっているわけではない
- VyOS など Linux のルーターの中の bridge は 1・2 を満たすので機器として書ける。SVI で足りるなら書かなくてよい

書き方:

```yaml
layer1:
  nodes:
    - {id: esxi-01, role: hypervisor, implementation: physical}
    - {id: vsw-esxi01-prod, name: vDS-Prod, role: vswitch, attaches_to: esxi-01}   # ホストごとに 1 つ
    - {id: vfw-a1, role: firewall, implementation: vm, attaches_to: esxi-01}
```

- `attaches_to` はそのホストの L1 ノード (ADR-0001 の supporting-node。VM と同じ)
- `role: vswitch` は注釈で、validator は読まない (ADR-0003 D1)。推奨語彙に足す (D8)
- `implementation` は書かない。今の 3 値 (`vm` / `physical` / `container`) は「どんな技術で実現された箱か」の排他的な軸で、vSwitch はどれにも入らない。`software` は広すぎ、`virtual` は `vm` を含み、`vswitch` を値にすると `role` と二重になる。リファレンスに「`implementation` を書かない箱は、この 3 つのどれでもない」と注記する
- `device_type` は書かない (下流のツールが機器として展開するものではない)
- ノードの id には推奨プレフィックスがない (ADR-0002 D7)。見本では `vsw-<ホスト>-<名前>` とする

### D3. アップリンクは vmnic の上に載る vSwitch の L1 IF

```yaml
  interfaces:
    - {id: esxi-01-vmnic0, node: esxi-01, name: vmnic0}                     # 物理 NIC はホストのもの
    - {id: vsw-esxi01-prod-uplink0, node: vsw-esxi01-prod, name: uplink0,
       attaches_to: {interface: esxi-01-vmnic0}}                            # アップリンク: vmnic の上に載る
  links:
    - {id: link-tor1-esxi01, endpoints: [tor1-swp1, esxi-01-vmnic0]}        # 物理ケーブルは 1 本のまま
  lags:
    - {id: lag-vsw-esxi01-prod-uplink, node: vsw-esxi01-prod,
       members: [vsw-esxi01-prod-uplink0, vsw-esxi01-prod-uplink1], lacp: {mode: active}}   # vDS の LAG は vSwitch の LAG
```

- vmnic と vSwitch のアップリンクを L1 リンクで結ばない。結ぶと vmnic が物理リンクと仮想の線の 2 本の端になる (D6 の 1 で error)
- `attaches_to` は 1 つしか指さないので、「1 つのアップリンクは 1 つの vmnic の上」が型で決まる。「1 つの vmnic には 1 つのアップリンク」は D6 の 3 で検査する
- L1 IF の `attaches_to: {interface:}` は今のスキーマにある。スキーマは変えない
- ToR 側の LAG と ES は今までどおり ToR に書く。ES の脚は ToR の LAG で、vSwitch の LAG は ES に入れない
- LAG を組まないアップリンク (active/standby、originating port、LBT、SET) は、アップリンクを VLAN のポートに別々に書く。この書き方では両方が転送しているように読める。どれが転送するかは書かない (D7)

### D4. vNIC・vmk・VF・macvtap の書き方

**VM の vNIC とホストの vmk は、vSwitch のポートと仮想の線で結ぶ。**

```yaml
  interfaces:
    - {id: port-vfw-a1-port1, node: vsw-esxi01-prod, name: vfw-a1.port1}        # vSwitch のポート (id は D10)
    - {id: vfw-a1-port1, node: vfw-a1, name: port1}                             # VM の vNIC
    - {id: vsw-esxi01-prod-vmk0, node: vsw-esxi01-prod, name: vmk0}
    - {id: esxi-01-vmk0, node: esxi-01, name: vmk0}                             # ホストの vmk
  links:
    - {id: link-vfw-a1-port1, endpoints: [vfw-a1-port1, port-vfw-a1-port1]}
    - {id: link-esxi01-vmk0, endpoints: [esxi-01-vmk0, vsw-esxi01-prod-vmk0]}
layer2:
  vlans:
    - id: vlan-100
      vlan_id: 100
      trunk_ports: [{ethernet_segment: es-esxi01}, {lag: lag-vsw-esxi01-prod-uplink}]
      access_ports: [{interface: port-vfw-a1-port1}]
layer3:
  interfaces:
    - {id: esxi-01-vmk0-l3, node: esxi-01, name: vmk0, attaches_to: {interface: esxi-01-vmk0}, ip: 10.10.0.11/24}
```

- VLAN のポートには vSwitch のポートとアップリンク (の LAG) を書く。vNIC は VLAN のポートに書かない。ホストは VLAN のポートを持たない
- タグを付ける場所は access / trunk の組み合わせで書ける。VST は vSwitch のポートが access でアップリンクが trunk、VGT はポートも trunk。方式名は書かない
- **ホストの管理 IP は、どのハイパーバイザでも同じ形**: ホストの L1 IF (ESXi の vmk、Linux の mgmt0、Hyper-V の管理 OS の vNIC) を vSwitch のポートと線で結び、その L1 IF にホストの L3 IF を載せる。
  Linux では `br0` 自体に IP を振ることが多いが、bridge は機器で IP を持たないので、この形に展開して書く
- vmk の L3 IF を `{vlan:}` (SVI) にはしない。1 台のホストに同じ番号の別の L2 (別の vSwitch) があると、ホストの SVI が同じ番号を 2 つ使い、ADR-0026 D4 の error になる
- vmk が複数 (管理・vMotion・ストレージ) なら、vmk ごとに同じ形を並べる。vmk が別の vSwitch にあってもよい

**SR-IOV の VF と macvtap は vSwitch を通らない。** VF / macvtap のデバイスをホストの L1 IF にして PF / 親の vmnic の上に載せ、VM の vNIC と線で結ぶ。

```yaml
  interfaces:
    - {id: esxi-01-vmnic1, node: esxi-01, name: vmnic1}                                          # PF
    - {id: esxi-01-vmnic1-vf0, node: esxi-01, name: vmnic1-vf0, attaches_to: {interface: esxi-01-vmnic1}}   # VF (ホストの IF)
    - {id: vm-b-eth0, node: vm-b, name: eth0}
  links:
    - {id: link-vm-b-eth0, endpoints: [vm-b-eth0, esxi-01-vmnic1-vf0]}
  # VLAN のポートには VF を書く
```

- VF はホストの IF で PF と同じ機器なので、D6 の 3 と 5 に当たらない。1 つの PF に VF を何個載せてもよい
- macvtap は bridge / vepa / passthru のどのモードでも同じ形。モードは書かない
- コンテナの veth と Linux bridge も vNIC と同じ形 (bridge を機器に、veth の両端を線の両端に)
- **NSX の TEP** は vmk なので vmk0 と同じ形で書き、その L3 IF を `layer2.vteps` の `sources` に書く (ADR-0014)。Geneve と VXLAN は同じ構文で書く (方式名を構文に入れない)。NSX のオーバーレイのセグメントの書き方はこの ADR では決めない

### D5. 導くもの

- **VLAN の端点**: 今の `derive.vlan_endpoints` のまま、vSwitch のポート → 線の相手の vNIC → L3 IF で VM の IP まで届く。ADR-0013 D7 の検査 (IP が SVI のサブネットに入るか) が VM にも効く
- **L1 IF の載る先**: L1 IF の `attaches_to: {interface:}` を 1 段だけたどる関数を `derive.py` に足す (案: `l1_interface_supports(topology) -> dict[str, str]`)。LAG・ES は展開せず、使う側で `port_legs` などと組む。D6 の検査とエクスポーターもこれを使う
- **VM が外へ出る経路**: vNIC → 線の相手 → (vSwitch のポートなら) 同じ機器のアップリンク (LAG ならメンバー) → `attaches_to` の vmnic → 物理リンクの相手、をたどる関数を足す (案: `vm_egress_paths`)。
  - `role` は読まない。線の相手の IF 自身が別の L1 IF に載っていれば (VF / macvtap) それが出口。載っていなければ、相手の機器の IF のうち別の機器の IF に載るもの (アップリンク) が出口
  - VLAN では絞らない (使う側で VLAN のポートと交差させる)
- 関数の名前と戻り値は参考 (ADR-0027。derive は 1.0 で公開しない)。実装で決める

### D6. 新しい検査 (error)

役割 (`role: vswitch`) は注釈なので、検査は参照の形だけで決める。「ホスト」は機器の `attaches_to` の 1 段先で、連鎖はたどらない。

| # | 検査 | 何を止めるか | メッセージの位置 |
|---|---|---|---|
| 1 | 1 つの L1 IF は、L1 リンク 1 本の端にしかならない | 物理ポートに線が 2 本。vmnic を物理リンクと仮想の線の両方の端にする書き方 | 2 本目の `layer1.links[<id>]` |
| 2 | L1 IF の `attaches_to: {interface:}` の先の IF の機器は、自分の機器か、自分の機器のホスト | esxi-01 に載る vSwitch のアップリンクが esxi-02 の vmnic に載る | `layer1.interfaces[<id>].attaches_to` |
| 3 | 1 つの L1 IF の上に載る IF のうち、載る先と別の機器のものは 1 つまで。載る先と同じ機器の IF (VF・macvtap) は数えない | 2 つの vSwitch が同じ vmnic をアップリンクにする。同じ vSwitch のアップリンク 2 つが同じ vmnic に載る | 2 つ目以降の `layer1.interfaces[<id>].attaches_to` |
| 4 | L1 リンクの片端の機器がホスト H に載るなら、もう片端の機器は H か、H に載る機器 | VM の vNIC が、別のホストの vSwitch のポートや、物理スイッチのポートと直接線で結ばれる | `layer1.links[<id>]` |
| 5 | 別の機器の L1 IF の上に載る L1 IF は、L1 リンクの端にならない | vSwitch のアップリンクを vSwitch のポートとしても使う。VM の vNIC を vmnic に載せたうえで vSwitch とも線で結ぶ | `layer1.links[<id>]` |

- 重ねて出さない: 2 に当たった IF は 3 で数えない。端や載る先の id が未定義なら出さない (参照の検査が出す)。1 と 5 は同じ IF に当たりうるが、直し方が違うので両方出す
- メッセージは既存の文体 (何が誤りか + 直し方 + ADR の番号) で、[passc/c-linguist.md](evaluations/adr0030/passc/c-linguist.md) の 7 の案を元にする
- 今の valid の fixture 17 本・examples 7 本はどれにも当たらない (2026-12-05 に試作の検査で確かめた)。当たるのは `tests/fixtures/experimental_vswitch_A_chain.yaml` (drafts/0007 で退けた、vNIC を vmnic に載せる旧案の見本。テストから参照されていない) だけで、実装のときに消した
- 1.0 の前なので error で入れる (ADR-0027)。1 は物理のポートの性質として以前から誤りだったものを見つけるようにするもの
- `attaches_to` を持たない VM (EVE-NG のラボの多く) には 4 は効かない。片端だけが `attaches_to` を持つラボの線も 4 で止まらない (見逃しを許す)
- 光のタップやスプリッタで 1 つのポートから 2 か所に信号を分ける構成は範囲外。書くならタップを L1 ノードとして間に挟む (ADR-0006)

### D7. 書かないもの

ADR-0022 の粒度 (構成図を読む人が関係を読むか、装置に設定するためだけの値か) に従い、次は書かない。

| 分類 | 書かないもの | 代わりに |
|---|---|---|
| インターフェース | vNIC・アップリンク・vmnic の MTU | インターフェース単位の MTU は先送り (ADR-0020) |
| | MAC・UUID・PCI slot・NUMA | — |
| | 仮想の線の `link_speed` (VMXNET3 / virtio の 10G 表示は実際の帯域と関係ない) | 文書で「書かない」と勧める。検査しない (`attaches_to` を書かない VM では仮想の線か見分けられない) |
| | 仮想の線の `link_role` の推奨値 (`virtual` など) | 線が仮想かは両端の機器から導ける。推奨値は足さない |
| チーミング | LACP 以外の方式 (originating port / IP hash / LBT / explicit failover / SET)、failback・notify switches・beacon probing、どのアップリンクが転送するか | LACP なら vSwitch の LAG の `lacp` |
| L2 の学習とセキュリティ | MAC 学習・STP の有無、promiscuous / forged transmits、NIOC・traffic shaping | — |
| 管理面 | dvSwitch のまとまり (管理面で 1 つの vDS) | `name` を揃えるか `labels`。束ねる構文は先送り |
| | port group の名前 | VLAN の `name` / `description` |
| | vMotion の範囲、DRS / HA の配置の決まり (anti-affinity など) | トポロジーはある時点の配置を書く (D10)。クラスタは `labels.cluster` |
| NSX | Transport Zone、segment profile、分散ルーター (DLR / T0 / T1) と分散 FW | 範囲外。NSX Edge は普通の VM として書ける |
| オフロード | DPU / SmartNIC の内部スイッチ、VF の数・spoof check、VMQ / RSS / RDMA | 範囲外 |

Linux のネットワーク名前空間 (netns) を L1 の機器にするかも、この ADR では決めない。

### D8. 推奨語彙と文書

- `vswitch` を推奨語彙 (`CANONICAL_ROLES`、informative) に足し、10 語にする。ndl-viz の既定のスタイルが当たる
- `docs/role-vocabulary.md` の「推奨しない語彙」から `vswitch` を外す。`dvswitch` は残し、理由を「vDS も転送はホストごとのインスタンス。1 つの箱に書くとホストどうしが L2 で直結しているように読める」、代わりを「`vswitch` を使う」とする
- ADR-0003 D6 は「新しい語彙は role-vocabulary.md への Pull Request で足し、ADR は動かさない」とする。`vswitch` は ADR の決定で「推奨しない語彙」に入れていたので、外すのもこの ADR で決める
- CLAUDE.md §1 の `attaches_to` の表の L1 IF の行を「この L1 IF は別の L1 IF の上に載る (vSwitch のアップリンク、SR-IOV の VF など)」に直す。§9 はこの ADR の要約に置き換える
- 利用者向けの文 (`docs/reference/layer1.ja.md` の vSwitch の節と `attaches_to` の規則、`docs/concepts.ja.md`、`docs/reference/validation.ja.md`) は [passc/c-linguist.md](evaluations/adr0030/passc/c-linguist.md) の案を元にする

### D9. エクスポーター (Cytoscape)

ノードの `data` に規範キー **`attached_interfaces`** を足す。その機器の L1 IF のうち `attaches_to: {interface:}` を持つもの (vSwitch のアップリンク、VF、macvtap)。

```json
"attached_interfaces": [
  {"id": "vsw-esxi01-prod-uplink0", "name": "uplink0",
   "attaches_to": {"interface": "esxi-01-vmnic0", "interface_name": "vmnic0", "node": "esxi-01"}}
]
```

- `uplinks` は VF / macvtap に合わないので中立の名前にした
- 解決した `interface_name` / `node` を添える (`vlan_member` の `endpoints` と同じ流儀)。参照先が未定義なら省く
- 辺は出さない (Cytoscape のノード = L1 ノード、を崩さない)。逆向き (どの IF が載っているか) と VM の出口の経路は出さない
- `docs/exporter-cytoscape.md` のノードの表に規範の行を足す。エッジの `link` に「仮想の線の `link_speed` は書かない」を informative で足す
- ndl-viz の表示 (vSwitch をホストの下、VM を vSwitch の下に置く、アップリンクから vmnic への関係を描く) は ndl-viz 側の作業

### D10. VM の配置はある時点の配置 (スナップショット)

VM の `attaches_to` (どのホストで動くか) と、vNIC が線でつながる vSwitch は、**ある時点の配置**を書いたものと読む。
vMotion・DRS・HA で VM がホストを移るのは運用の中で分単位に起きることで、構成図をそれに追いかけさせない。

- **手で書くなら設計どおりの配置を、ツールで作るならその時点の配置を書く**。どちらも「ある配置を 1 つ書いたもの」で、言語は区別しない。
  「今どこで動いているか」を保証する欄でも、「設計上の置き場 (home host)」を表す欄でもない。どちらの意味で書いたかは `meta.description` などに書く
- 配置が変わったら、YAML は作り直すか書き直す。言語は「移った」ことを表さない (履歴・差分は範囲外)
- **書き直す量を減らす規約** (informative。検査しない): VM の vNIC を受ける vSwitch のポートの id は、vNIC の id に `port-` を付けたものにし、ホスト名を入れない
  (`port-vfw-a1-port1`)。VM を別のホストに移すと、直すのは VM の `attaches_to` (1 行) とポートの `node` (vNIC の数だけ) になり、線と VLAN のポートの参照は動かない。
  ホストに固定のもの (アップリンク、vmk のポート) の id はホスト名を入れてよい
- **クラスタ**は `labels: {cluster: <名前>}` をホストに書く (ADR-0009 の分類。推奨の軸は `docs/label-vocabulary.md`)。VM には書かない (VM のクラスタはホストから導ける)。
  クラスタを L1 ノードにして VM をそこに載せる書き方はしない (Alternatives)
- 同じクラスタのホストの間で VM が動けるには、どのホストの vSwitch にも VM の VLAN が通っている必要がある。これを確かめる warning は先送りにする (範囲外)

## 範囲外 (deferred.md に足す)

| 項目 | 始めるきっかけ |
|---|---|
| dvSwitch のまとまり (ホストごとの vSwitch を 1 つの vDS として束ねる一覧。ES と同じ「機器ごとのものを束ねる」形) | 管理面の 1 つの vDS を参照したい利用例が出たとき |
| 「vSwitch のアップリンクの一部しか VLAN にない」の warning | LAG を組まないアップリンクの書き漏れを拾いたくなったとき |
| ADR-0019 (機器の中に L1 IF を書く糖衣) の再開は、この ADR の実装の後 (既存の行を直す) | 利用者が再開を求めたとき。糖衣が L1 IF の `attaches_to` を扱える形で |
| DPU / SmartNIC の内部スイッチ | 内部スイッチを図に出す必要が出たとき。vSwitch と同じ形で書けるかを確かめてから |
| NSX の分散ルーターと分散 FW、オーバーレイのセグメント | L3 の機能を持つ転送の実体を書く必要が出たとき (ADR-0011 D9 との両立を決める) |
| netns を L1 の機器にするか | コンテナのネットワークを netns の単位で書く必要が出たとき |
| エクスポーターで VM の出口の経路や逆向きの `attached_interfaces` を出す | ndl-viz で VM の出口を表示するとき |
| 「同じ `labels.cluster` のホストの vSwitch のどれかに、VM の VLAN が通っていない」の warning (vMotion で移ると切れる) | クラスタを書いた見本・利用例が出て、label のキーを validator が読むことを決めるとき (`cluster` は今は推奨の軸で、validator は label を読まない) |

## Consequences

**良い影響:**
- 「L1 は物理」と言いながら VM と仮想の線を L1 に書いていた食い違いがなくなる。vSwitch だけを L1 から追い出す理由が消える
- VM がどの vSwitch・どの vmnic・どの ToR から出るかを参照でたどれる。ホスト障害とアップリンク障害の影響範囲が読める
- 1 台のホストで、別々の L2 に同じ VLAN 番号を使える。vSwitch が別の機器なので ADR-0026 D4 に当たらない (試し書き a2 は error、a3 は通る)
- 「VM がどのホストで動くか」(`attaches_to`) と「vNIC がどの vSwitch につながるか」(線) が別の関係として書ける
- vmk・Linux の mgmt0・Hyper-V の管理 OS の vNIC の書き方が VM と揃い、vmk をサブ IF で書く回り道がなくなる
- ESXi・Hyper-V・KVM / OVS・SR-IOV・macvtap・コンテナが同じ骨組みで書ける (試し書き b1〜b4、passc の p1・p2)
- スキーマを変えない。足すのは検査 5 つ、導出 2 つ、エクスポーターの規範キー 1 つ

**悪い影響 / トレードオフ:**
- 行数が増える。vNIC 1 つにつき vSwitch のポート 1 つと線 1 本、vmk 1 つにつき 4 行。見本は 287 行 → 351 行 (a1)。LAG を組まないアップリンクは VLAN ごとに並ぶ (b2)。ADR-0019 の糖衣で軽くできるかを後で確かめる
- vSwitch のポートの id と名前は書く人が付ける (実機では自動で番号が振られる)
- LAG を組まないアップリンクは、両方が転送しているように読める
- vSwitch を `role` で見分けるのは注釈で、validator は vSwitch を特別に扱えない (vSwitch に L3 IF を置いても止められない)
- VM の配置はある時点のもので、vMotion の後は YAML が実際と食い違う。D10 の規約で直す量は減るが、追いかけるのは書く人かツールの仕事

**影響を受けるコンポーネント:**
- スキーマ: 変更なし
- derive: D5 の 2 つの関数
- バリデーター: D6 の 5 つ
- エクスポーター: `attached_interfaces`
- 定数: `src/mlndl/constants.py` の `CANONICAL_ROLES` に `vswitch`
- fixture: `valid_virtualized_dc.yaml` (passc の p1 から)・`valid_vswitch_kvm_sriov.yaml` (p2 から。PF を ToR につないだ)、`invalid_vswitch_*.yaml` 5 本 (p3-1〜p3-5。D6 の 1〜5 にそれぞれ 1 つだけ当たる)。テストは `tests/test_vswitch.py`。`experimental_vswitch_A_chain.yaml` を消した
- 文書: Amends に挙げたもの、`docs/reference/validation.ja.md`、`docs/decisions/deferred.md`、drafts/0007 を Superseded に、`docs/decisions/README.md`

**ADR-0027 に照らした区分:** YAML の書き方 (D2〜D4) と検査の結果 (D6)、エクスポーターの `attached_interfaces` は規範。derive の関数の名前と戻り値、推奨語彙の中身は参考。

## Alternatives Considered

| 案 | 却下の理由 |
|---|---|
| B (今のまま。vNIC を VLAN のポートに直接書く) | VM がどこから出るかも、VLAN の端点も書けない |
| X (`layer2.bridges` に `uplinks` を足す) | bridge の `ports` は 1 つ以上必須なのに vSwitch では書くものがない。vNIC を入れると ADR-0018 の `ports` の意味が逆になる。1 台に vSwitch が 2 つあるとき、どの vNIC がどちらかを書けない |
| Y (`layer2.virtual_switches` を新設) | vNIC が VLAN のポートと vSwitch の両方に出る二重表現で、bridge と 9 割重なる。「L1 は物理」を前提にした案で、前提を外すと置く理由がない |
| D (dvSwitch を複数ホストにまたがる 1 つにする) | 転送はホストごとに閉じ、ホストどうしの通信は ToR を通る。1 つに書くとホストどうしが L2 で直結しているように読める。技術的に誤り |
| L' (ホストを「スイッチの箱」とする) | 1 台のホストで別々の L2 に同じ VLAN 番号を使うと ADR-0026 D4 の error になる (a2)。vSwitch を 1 つの id で指せない。Pass A の 2 回目で 5 つのエージェントが推したが、「L1 は物理」の制約を外した 3 回目で N に替わった |
| N の変種 (a) (vmnic とアップリンクを線で結ぶ) | vmnic が 2 本の線の端になり (a4)、D6 の 1 で書けない |
| N の変種 (c) (vmnic を vSwitch のポートにする) | 物理ケーブルの端が vSwitch のものになり、物理 NIC がホストに属さなくなる。SR-IOV の VF (PF の上に載る) が書けない |
| vNIC を vmnic に `attaches_to` で載せる (drafts/0007 のアプローチ A) | vSwitch を書けない。VM が 2 台あると D6 の 3 に当たる |
| vmk の L3 IF を `{vlan:}` (SVI) にする | 1 台のホストに同じ番号の別の L2 があると ADR-0026 D4 の error に戻る (Pass B で確かめた) |
| `attaches_to: [esxi-01, esxi-02]` (複数にする) | ADR-0001 D4 の単一値を壊す |
| `interface.type` / `link.type` を足す | 物理か仮想かは機器の `implementation` と `attaches_to` から導ける |
| vSwitch に `implementation` の値を足す (`software` / `virtual` / `vswitch`) | D2 の理由 |
| D2 の基準を「アップリンクを専有する」にする (Pass B の案) | アップリンクのない内部用の vSwitch や `docker0` が外れる |
| D6 の 3 を「別の機器の IF は 1 つの機器のものだけ」にする (Pass A の草案) | 同じ vSwitch のアップリンク 2 つを同じ vmnic に載せても通ってしまう |
| エクスポーターのキーを `uplinks` にする (Pass B の案) | VF / macvtap も出るので名前が合わない |
| vNIC を VLAN のポートに直接書く (vMotion で直す行を 1 行にする) | 案 B と同じ。VM がどこから出るかと VLAN の端点が導けない |
| クラスタを L1 ノードにし、VM の `attaches_to` をクラスタにする (vMotion で直す行が 0 行) | 冗長の組の 2 台が同じホストに載っていること (隠れた単一障害点) と、ホスト 1 台が落ちたときの影響が読めなくなる。クラスタはホストではなく、VM を載せて動かす実体ではない |
| VM の配置の決まり (anti-affinity / DRS のルール) を書く | 装置に設定する値の側で、構成図の粒度ではない (ADR-0022) |
| `attaches_to` を「設計上の置き場 (home host)」と定める | 手で書く見本とツールで作る YAML とで意味が分かれ、ツールで作ると守れない。どちらも「ある配置」とすれば同じに扱える |

## Pass C の結果

Pass C では、5 つのエージェントが [Pass B のまとめ](evaluations/adr0030/passb/summary.md) とユーザーの判断を前提に、文書の文・技術の確認・実装の形・試し書き・Amends を分担した ([passc/](evaluations/adr0030/passc/))。統合で次のように決めた。

| 論点 | 意見 | 決定 |
|---|---|---|
| D2 の基準 | 「ポートを独立に持ち、同じ親の上に複数置ける」(linguist) / 「同じ種類を複数作れ、L1 IF が専属で属する」(network) / 「設定・管理があり、vmnic を専有し複数併存できる」(spec) | network の 2 条件。アップリンクの有無を問わず、内部用の vSwitch と `docker0` も機器になる。linguist の案と中身は同じ |
| エクスポーターのキー | `attached_interfaces` (dsl) | 採る |
| 推奨語彙を 10 にする手続き | ADR-0003 D6 の「Pull Request で」と合うか (spec が未決に残す案) | この ADR で決める。「推奨しない語彙」に入れたのが ADR の決定なので、外すのも ADR で |
| VM の出口の導出 | `role: vswitch` で vSwitch 経由かを決める (dsl) | `role` は読まず、線の相手の IF が別の L1 IF に載るかで決める |
| NSX の例 | L2VNI と VLAN まで書く (network) | TEP の部分だけ。オーバーレイのセグメントは範囲外 |
| 光のタップ・netns | 範囲外と書く (network・linguist) | D6・D7 に書く |
| 検査 1 と 5 が同じ書き方に当たる (example-author) | 重ねて出さない案 | 両方出す (直し方が違う)。試し書き p3-5 は 5 だけに当たる形に書き直した |
| 試し書き | p1 (仮想化 DC、255 行)・p2 (KVM と SR-IOV と macvtap)・p3-1〜p3-5 | 今の mlndl で `--strict` を通る。D6 の試作で p1・p2 はどれにも当たらず、p3-* はそれぞれ狙った 1 つだけに当たる。p2 では VF と macvtap の VM まで VLAN の端点が届く |

## References

- 関連 ADR: ADR-0001、0002、0003、0004、0005、0006、0010、0011、0013、0014、0018、0019、0020、0022、0023、0026、0027
- drafts/0007 (vNIC と vSwitch。この ADR で置き換える)
- 評価: [Pass A のまとめ](evaluations/adr0030/passa-summary.md)、[Pass B のまとめ](evaluations/adr0030/passb/summary.md)、[Pass C](evaluations/adr0030/passc/)
- 試し書き: a1 (見本の書き直し)、a2 (案 L' で error)、a3 (案 N で通る)、a4 (変種 (a) の問題)、b1〜b4 (KVM と OVS・LAG なし・SR-IOV・SET)、b5〜b8 (D6 の誤り)、passc の p1〜p3
- RFC 8345 (supporting-node / supporting-termination-point)
