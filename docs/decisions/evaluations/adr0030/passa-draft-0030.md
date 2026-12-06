# ADR-0030: vSwitch を L1 の機器として書く (L1 は物理に限らない)

> Pass A の時点の草案 (2026-12-05)。Pass C で書き直した本文は [ADR-0030](../../0030-vswitch-as-node.md)。Pass B の評価はこの版を対象にした。

- **Status**: Draft
- **Date**: 2026-12-05
- **Deciders**: mlndl-spec-architect, mlndl-linguist, mlndl-dsl-designer, network-tech-reviewer, mlndl-example-author、ユーザー (「L1 は物理」の制約を外して考えること、vSwitch を機器にする案 N で書き始めること)
- **Pass**: A (5 エージェントの評価を 3 回取った。[Pass A のまとめ](passa-summary.md))。Pass B 済み ([Pass B のまとめ](passb/summary.md))
- **Supersedes**: [drafts/0007](../../drafts/0007-vnic-vswitch-bridges.md) (vNIC と vSwitch。`layer2.bridges` に `type` / `nodes` / `uplinks` を足す構想)
- **Amends**: ADR-0005 D1 (a) (「物理構成図」の定義)、ADR-0003 (`vswitch` / `dvswitch` を推奨語彙から外した理由)、CLAUDE.md §9
- **関連**: ADR-0001 (D4 multi-homing、D5 の「vswitch が hypervisor に attach する」、D8)、ADR-0004 (`implementation`)、ADR-0013 D7 (VLAN の端点)、
  ADR-0018 (bridge)、ADR-0019 (保留。機器の中に L1 IF を書く糖衣)、ADR-0022 (粒度)、ADR-0023 (機器ごとの LAG と ES)、ADR-0026 D4 (同じ機器で同じ vlan_id)、ADR-0027 (互換の約束)

## Context

仮想化 DC の見本 (`tests/fixtures/valid_virtualized_dc.yaml`) を書いて、次のことが書けないと分かった。

- VM の vNIC がホストのどの vmnic・どの ToR から外へ出るか。vNIC は L1 IF として書き、VLAN の `access_ports` に直接入れるだけで、L1 リンクを持たない
- そのため VLAN の端点 (ADR-0013 D7: VLAN のポート → L1 リンクの相手 → L3 IF) が VM の IP まで届かない
- ESXi の vmk0 は、port group の代わりに「ホストの LAG の上のタグ付きのサブ IF」として書くしかなかった

drafts/0007 (2026-06) は vSwitch を `layer2.bridges` に `type` / `nodes` / `uplinks` を足して書く構想だった。
その後の決定と次の点で合わなくなっている。

- `bridges.nodes` を MLAG の `lag.nodes` との類比で正当化していた。ADR-0023 で LAG は機器 1 台になり、`lag.nodes` はなくなった
- `type: vswitch | dvswitch | linux-bridge | ovs` は「方式名は構文に入れない」(ADR-0005 D4 補則 問い 4) とぶつかる
- ADR-0018 の bridge の `ports` は「転送する側 (箱) のポートだけ」で、使う側 (拠点のルーター) は書かない。vSwitch に使う側の vNIC を書くと、`ports` の意味が逆になる。
  試し書きでは、vNIC を bridge と VLAN の両方に書くと今の warning (`--strict` で error) に当たり、bridge にだけ書くと VLAN の端点と `vlan_member` の辺が消えた

drafts/0007 と CLAUDE.md §9 は「vSwitch は物理の箱ではないので L1 に属さない」としてきた。しかし今の言語はすでに L1 を物理に限っていない。

- VM は `implementation: vm` の L1 ノードとして書く (ADR-0004)
- valid の fixture 8 本 (EVE-NG のラボ) は、VM どうしを `layer1.links` で 50 本以上結んでいる。EVE-NG の中では Linux bridge で実現される仮想の線である
- `role: provider-network` の箱 (ADR-0017) は L1 ノードだが、物理の 1 台ではない
- ADR-0005 は「`layerN` は RFC 8345 の層の番号で、OSI の層番号ではない」とする
- ADR-0001 D5 は、同じ層の中の `attaches_to` の例に「vswitch が hypervisor に attach する」をすでに挙げている

この ADR は「L1 は物理」という制約を外し、そのうえで vSwitch をどう書くかを決める。

### 用語

| 語 | この ADR での意味 |
|---|---|
| vSwitch | ハイパーバイザのホストの中で VM・vmk・コンテナのフレームを転送する実体。vSS、vDS のホストごとのインスタンス (host proxy switch)、Hyper-V の Virtual Switch、Linux bridge、OVS の bridge |
| vmnic | ホストの物理 NIC。ToR との物理ケーブルの端 |
| vNIC | VM の仮想 NIC (コンテナの veth の VM 側も同じ扱い) |
| vSwitch のポート | vSwitch の L1 IF のうち、vNIC や vmk と線で結ぶもの |
| アップリンク | vSwitch の L1 IF のうち、vmnic の上に載るもの |
| 仮想の線 | 両端の少なくとも一方が、ホストの上で動く機器 (VM・コンテナ・vSwitch) の L1 IF である L1 リンク |

## Decision

### D1. L1 は「箱・ポート・2 点を結ぶ線」の層で、物理に限らない

L1 は、箱 (`layer1.nodes`)・ポート (`layer1.interfaces`)・2 点を結ぶ線 (`layer1.links`) の粒度で構成を書く層である。
それぞれが物理か仮想かは問わない。箱の実現は `implementation` と `attaches_to` (どのホストの上で動くか) が示し、線が仮想かどうかは両端の機器から導く。

- ADR-0005 D1 (a) の「物理構成図: ノード (箱) と物理ケーブル (線)」を「ノード (箱) とポートを結ぶ線。箱と線が物理か仮想かは問わない」に直す
- `layer1` / `L1Link` / `L1 IF` の名前は変えない (層の番号で、OSI の L1 ではない)
- 線に物理・仮想の別を書くフィールド (`link.type` など) は足さない。drafts/0007 の決定のまま

### D2. vSwitch は L1 の機器にする

**自分のポートを持ち、ほかの機器とは別に設定される転送の実体は、物理でも仮想でも L1 の機器として書く。** vSwitch はこれに当たる。

- 1 台のホストに vSwitch を複数置ける (vSS の vSwitch0 / vSwitch1、Linux の br0 / br1、OVS の bridge)。vmnic は 1 つの vSwitch に専有される
- vDS も、フレームを転送するのはホストごとのインスタンスである。ホストをまたいで 1 つの L2 がつながっているわけではない
- 物理スイッチの中の転送 (Cumulus の VLAN-aware bridge など) は機器の機能で、機器を分けて書かない。今までどおり VLAN のポートと `layer2.bridges` で書く

書き方:

```yaml
layer1:
  nodes:
    - {id: esxi-01, role: hypervisor, implementation: physical}
    - {id: vsw-esxi01-prod, name: vDS-Prod, role: vswitch, attaches_to: esxi-01}   # ホストごとに 1 つ
    - {id: vfw-a1, role: firewall, implementation: vm, attaches_to: esxi-01}
```

- `attaches_to` はそのホストの L1 ノード (ADR-0001 の supporting-node。VM と同じ)
- `role: vswitch` は注釈で、validator は読まない (ADR-0003 D1)。`docs/role-vocabulary.md` の「推奨しない語彙」から `vswitch` を外す。推奨語彙に足すかは Pass B で決める
- `implementation` は書かない。vSwitch は `vm` / `physical` / `container` のどれでもない。値を足すかは Pass B で決める (未決 2)
- `device_type` は書かない (下流のツールが機器として展開するものではない)
- 推奨プレフィックスは足さない (ノードの id には推奨プレフィックスがない。ADR-0002 D7)。見本では `vsw-<ホスト>-<名前>` とする

### D3. アップリンクは vmnic の上に載る vSwitch の L1 IF

```yaml
  interfaces:
    - {id: esxi-01-vmnic0, node: esxi-01, name: vmnic0}                     # 物理 NIC はホストのもの
    - {id: vsw-esxi01-prod-up0, node: vsw-esxi01-prod, name: uplink0,
       attaches_to: {interface: esxi-01-vmnic0}}                            # アップリンク: vmnic の上に載る
  links:
    - {id: link-tor1-esxi01, endpoints: [tor1-swp1, esxi-01-vmnic0]}        # 物理ケーブルは 1 本のまま
  lags:
    - {id: lag-vsw-esxi01-prod-up, node: vsw-esxi01-prod, members: [vsw-esxi01-prod-up0, vsw-esxi01-prod-up1],
       lacp: {mode: active}}                                                # vDS の LAG は vSwitch の LAG
```

- vmnic と vSwitch のアップリンクを L1 リンクで結ばない。結ぶと vmnic が物理リンクと仮想の線の 2 本の端になる (D6 (1) で error)
- `attaches_to` は 1 つしか指さないので、「1 つのアップリンクは 1 つの vmnic の上」が型で決まる。「1 つの vmnic には 1 つの vSwitch」は D6 (3) で検査する
- L1 IF の `attaches_to: {interface:}` は今のスキーマにあり、文書でも「vNIC が載る物理 NIC など」としている。スキーマは変えない
- ToR 側の LAG と ES は今までどおり ToR の機器に書く。ES の脚は ToR の LAG で、vSwitch の LAG は ES に入れない

### D4. vNIC と vmk は vSwitch のポートと仮想の線で結ぶ

```yaml
  interfaces:
    - {id: vsw-esxi01-prod-vfw-a1-p1, node: vsw-esxi01-prod, name: vfw-a1.port1}   # vSwitch のポート
    - {id: vfw-a1-port1, node: vfw-a1, name: port1}                                  # VM の vNIC
    - {id: esxi-01-vmk0, node: esxi-01, name: vmk0}                                  # ホストの vmk
  links:
    - {id: link-vfw-a1-p1, endpoints: [vfw-a1-port1, vsw-esxi01-prod-vfw-a1-p1]}
    - {id: link-esxi01-vmk0, endpoints: [esxi-01-vmk0, vsw-esxi01-prod-vmk0]}
layer2:
  vlans:
    - id: vlan-100
      vlan_id: 100
      trunk_ports: [{ethernet_segment: es-esxi01}, {lag: lag-vsw-esxi01-prod-up}]
      access_ports: [{interface: vsw-esxi01-prod-vfw-a1-p1}]
layer3:
  interfaces:
    - {id: esxi-01-vmk0-l3, node: esxi-01, name: vmk0, attaches_to: {interface: esxi-01-vmk0}, ip: 10.10.0.11/24}
```

- VLAN のポートには vSwitch のポートとアップリンク (の LAG) を書く。vNIC は VLAN のポートに書かない。ホストは VLAN のポートを持たない
- タグを付ける場所は access / trunk の組み合わせで書ける。VST はポートが access でアップリンクが trunk、VGT はポートも trunk。方式名 (VST / EST / VGT) は書かない (ADR-0022)
- vmk の IP はホストの L3 IF。ホストの vmk の L1 IF を vSwitch のポートと線で結ぶ (VM と同じ形)。ADR-0011 D9 (L3 IF の `node` は基盤の機器) を満たす。
  今の見本の「ホストの LAG の上のサブ IF」は使わない
- SR-IOV の VF は vSwitch を通らない。VF をホストの L1 IF にして `attaches_to: {interface: <vmnic>}` で PF の上に載せ、vNIC と線で結ぶ
- コンテナの veth と Linux bridge も同じ形 (bridge を機器に、veth の両端を線の両端に)

### D5. 導くもの

- **VLAN の端点**: 今の `derive.vlan_endpoints` のまま、vSwitch のポート → 線の相手の vNIC → L3 IF で VM の IP まで届く (試し書き a1 で確認)。ADR-0013 D7 の検査 (IP が SVI のサブネットに入るか) が VM にも効く
- **VM が出るアップリンク**: vSwitch のポート → 同じ機器で同じ VLAN の trunk のポート → LAG のメンバー → `attaches_to` の vmnic → L1 リンクの相手。
  L1 IF の `attaches_to` を 1 段たどる関数を `derive.py` に足す (関数の名前と戻り値は Pass B で決める)
- **エクスポーター**: L1 IF の `attaches_to` を出す (今は L3 IF の `attaches_to` だけを出している)。規範キーを足すのは 1.x でもできる加算 (ADR-0027)
- **ndl-viz**: vSwitch をホストの下に置き、VM を vSwitch の下に置く。アップリンクから vmnic への関係を描く。ndl-viz 側の作業で、この ADR の範囲ではない

### D6. 新しい検査 (error)

役割 (`role: vswitch`) は注釈なので、検査は参照の形だけで決める。

| # | 検査 | 何を止めるか |
|---|---|---|
| (1) | 1 つの L1 IF は、L1 リンク 1 本の端にしかならない | 物理ポートに線が 2 本。vmnic を物理リンクと仮想の線の両方の端にする書き方 (試し書き a4) |
| (2) | L1 IF の `attaches_to: {interface:}` の先の IF の機器は、自分の機器か、自分の機器の `attaches_to` の先 | ホスト esxi-01 に載る vSwitch のアップリンクが、esxi-02 の vmnic に載る |
| (3) | 1 つの L1 IF の上に載る (`attaches_to: {interface:}` で指す) 別の機器の L1 IF は、1 つの機器のものだけ | 2 つの vSwitch が同じ vmnic をアップリンクにする。同じ機器の IF が複数載るのは許す (SR-IOV の VF) |
| (4) | L1 リンクの片端の機器が `attaches_to` でホスト H に載るなら、もう片端の機器は H か、H に載る機器 | VM の vNIC が、別のホストの vSwitch のポートや、物理スイッチのポートと直接線で結ばれる |

- 今の valid の fixture と examples はどれも (1)〜(4) に当たらない (2026-12-05 に確かめた。EVE-NG のラボの VM どうしの線は、両端が同じ `eve-server` に載るか、どちらも `attaches_to` を持たない)
- 1.0 の前なので error で入れる (ADR-0027 の「1.0 を出す前の変更」)。(1) は物理のポートの性質として以前から誤りだったものを見つけるようにするもの
- `attaches_to` を持たない VM (EVE-NG のラボの多く) には (4) は効かない

### D7. 書かないもの

- **dvSwitch のまとまり**: 管理面で 1 つの vDS をホストごとの vSwitch の機器の束として書く構文。要るなら ES と同じく「機器ごとのものを束ねる」一覧を 1.x で足す (deferred.md に移す)。それまでは `name` を揃えるか `labels` で書く
- **port group の名前**: VLAN の `name` か `description`
- **チーミングの方式** (originating port / IP hash / LBT / explicit failover): LACP なら vSwitch の LAG の `lacp`。ほかは書かない (ADR-0022)
- **MAC 学習・STP の有無、セキュリティポリシー**: 書かない
- **vMotion**: トポロジーはある時点の配置を書く。移動の範囲は書かない
- **NSX の分散ルーター (DLR / T0 / T1)**: L3 の機能を持つので vSwitch とは別に扱う。範囲外

## Consequences

**良い影響:**
- 「L1 は物理」と言いながら VM と仮想の線を L1 に書いていた食い違いがなくなる。vSwitch だけを L1 から追い出す理由が消える
- VM がどの vSwitch・どの vmnic・どの ToR から出るかを参照でたどれる。ホスト障害とアップリンク障害の影響範囲が読める
- 1 台のホストで、別々の L2 に同じ VLAN 番号を使える。vSwitch が別の機器なので ADR-0026 D4 に当たらない (試し書き a2 は error、a3 は通る)
- 「VM がどのホストで動くか」(`attaches_to`) と「vNIC がどの vSwitch につながるか」(線) が別の関係として書ける
- vmk と VM の書き方が揃い、vmk をサブ IF で書く回り道がなくなる
- スキーマを変えない。足すのは検査 4 つと導出 1 つ

**悪い影響 / トレードオフ:**
- 行数が増える。vNIC 1 つにつき vSwitch のポート 1 つと線 1 本。見本は 287 行 → 351 行 (a1)。ADR-0019 (保留中の糖衣) で軽くできるかを確かめる
- vSwitch のポートの id と名前は書く人が付ける (実機では自動で番号が振られる)
- 「機器か、機器の機能か」の境界 (D2) は文章の基準で、validator では決めない。Linux のルーターに bridge が複数あるときなど、判断が割れうる
- vSwitch を `role` で見分けるのは注釈で、validator は vSwitch を特別に扱えない (vSwitch がセッションの端点になっても止められない)

**影響を受けるコンポーネント:**
- スキーマ: 変更なし
- バリデーター: D6 の 4 つ
- derive: D5 のアップリンクの導出
- エクスポーター: L1 IF の `attaches_to` を出す
- サンプル: `valid_virtualized_dc.yaml` を D2〜D4 の形で書き直す。(1)〜(4) の invalid の fixture
- 文書: ADR-0005 D1 (a)、ADR-0003 と `docs/role-vocabulary.md` の `vswitch`、CLAUDE.md §9、`docs/concepts.ja.md`、`docs/reference/layer1.ja.md`、`docs/validation.ja.md`、deferred.md (dvSwitch のまとまり)、drafts/0007 を Superseded に

## Alternatives Considered

- **案 N** *(採用案)*: vSwitch をホストごとの L1 の機器にし、アップリンクは vmnic の上に載る L1 IF (変種 (b))
- **案 B (今のまま)**: vNIC を VLAN のポートに直接書く。足すものはないが、VM がどこから出るかも、VLAN の端点も書けない。SR-IOV のように vSwitch を通らない vNIC の書き方としてだけ残す案もあったが、D4 の VF の形で書ける
- **案 X (`layer2.bridges` に `uplinks` を足す)**: bridge の `ports` は 1 つ以上必須なのに vSwitch では書くものがない。vNIC を入れると ADR-0018 の `ports` の意味が逆になる。1 台に vSwitch が 2 つあるとき、どの vNIC がどちらかを書けない
- **案 Y (`layer2.virtual_switches` を新設)**: vNIC が VLAN のポートと vSwitch の両方に出る二重表現になり、bridge と 9 割重なる。「L1 は物理」を前提にした案で、前提を外すと置く理由がない
- **案 D (dvSwitch を複数ホストにまたがる 1 つにする)**: 転送はホストごとに閉じ、ホストどうしの通信は ToR を通る。1 つに書くと、ホストどうしが L2 で直結しているように読める。技術的に誤り
- **案 L' (ホストを「スイッチの箱」とする)**: vSwitch のポートをホストの L1 IF にし、vNIC と線で結ぶ。スキーマも検査も足さずに書け、VLAN の端点も届く。
  しかし 1 台のホストで別々の L2 に同じ VLAN 番号を使うと ADR-0026 D4 の error になる (a2)。vSwitch を 1 つの id で指せない。`attaches_to` のホストと線の相手のホストが「たまたま一致する」だけになる。1 回目の評価で 5 エージェントが推したが、「L1 は物理」の制約を外した 3 回目の評価で N に替わった
- **案 N の変種 (a) (vmnic とアップリンクを線で結ぶ)**: 今の導出のままでアップリンクまでたどれる。しかし vmnic が 2 本の線の端になり (a4)、D6 (1) を入れると書けない。「1 つの vmnic に 1 つの vSwitch」も止められない
- **案 N の変種 (c) (vmnic を vSwitch の機器のポートにする)**: 物理ケーブルの端が vSwitch のものになり、物理 NIC がホストに属さなくなる。SR-IOV の VF (PF の上に載る) が書けない
- **`attaches_to: [esxi-01, esxi-02]` (複数にする)**: ADR-0001 D4 の単一値を壊す。drafts/0007 のとおり退ける
- **`interface.type` / `link.type` を足す**: 物理か仮想かは機器の `implementation` と `attaches_to` から導ける。drafts/0007 のとおり足さない

## 未決 (Pass B で決める)

1. ADR-0005 D1 (a) の「物理構成図」という語を残して定義文だけ直すか、「基盤構成図」などに変えるか (`docs/` 全体の書き換えになる)
2. vSwitch の `implementation`: 書かない (この草案) か、値を足すか (`software` などは意味が広すぎるという意見がある)
3. `vswitch` を推奨語彙 (ndl-viz の既定のスタイルが当たる語) に足すか
4. D2 の境界の文言。Linux のホストに bridge が複数ある、ルーターの中に bridge がある、などの例で判断が割れないか
5. D5 のアップリンクの導出の関数の形 (名前、ES・LAG をどこまでたどるか)
6. D6 (3) の例外 (同じ機器の IF が複数載るのを許す) が SR-IOV 以外で穴にならないか
7. 行数の増え方。ADR-0019 の糖衣を先に再開するか
8. 仮想の線にも `link_speed` を書けてしまう。書かないのを推奨とするか

## References

- 関連 ADR: ADR-0001、0003、0004、0005、0011、0013、0018、0019、0022、0023、0026、0027
- drafts/0007 (vNIC と vSwitch。この草案で置き換える)
- 試し書き: `evaluations/adr0030/a1-vswitch-node.yaml` (見本の書き直し)、`a2-same-vlan-host-as-switch.yaml` (案 L' で error)、
  `a3-same-vlan-vswitch-node.yaml` (案 N で通る)、`a4-uplink-by-link.yaml` (変種 (a) の問題)
- RFC 8345 (supporting-node / supporting-termination-point)
