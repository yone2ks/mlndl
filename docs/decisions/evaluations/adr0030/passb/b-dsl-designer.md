# ADR-0030 Pass B — mlndl-dsl-designer

エージェントの報告をそのまま残す。誤りと確かめた結果は `summary.md` に書く。

## 既存の IaC との比較

- **Terraform**: `aws_network_interface` の `attachment { instance = ... }` (どこに付くか) と `security_group_ids` (所属) を別のキーで書く。案 N は「ノードの `attaches_to` / L1 IF の `attaches_to.interface` / L1 リンク」を 3 つのキーに分けていて、同じ発想。
- **Kubernetes の `Pod.spec.nodeName`**: Pod はノード 1 台に属する。vSwitch を「ホストに属する独立なリソース」とした案 N はこれに近い。違いは vSwitch が自分のポートを持つこと。所属のキー (`attaches_to`) だけで「どの vmnic に出るか」を決めない設計は妥当。

## 直交性

3 つの軸 (ノードの `attaches_to`、L1 IF の `attaches_to`、L1 リンク) の食い違いと、D6 での塞ぎ:

1. VM の `attaches_to` と線の相手の vSwitch のホストが別 → D6 (4)
2. ホストをまたぐアップリンク → D6 (2)
3. 1 つの vmnic に 2 つの vSwitch のアップリンク → D6 (3)
4. vmnic が物理リンクと仮想の線の両方の端 → D6 (1)

残る穴:

- (a) **vNIC を線でも `attaches_to` でも書く**: vNIC が `attaches_to: {interface: <vmnic>}` を持ち、vSwitch のポートと線でも結ばれる。D6 のどれにも当たらない。D6 に 5 つ目「`attaches_to: {interface:}` を持つ L1 IF は L1 リンクの端にならない」を足すとよい (SR-IOV の VF は線なしで vmnic の上に載る前提と合う)。
- (b) **`attaches_to` の連鎖**: VM を `attaches_to: <vSwitch>` と書ける。D6 (2)(4) の「自分の機器の `attaches_to` の先」が 1 段か根までかが曖昧。「1 段先」と明記し、vSwitch の上に VM を載せるのは推奨しないと文書に書く。

## 参照モデル

- アップリンクが `{interface:}` なのは ADR-0001 D8 (キー名が参照先の種類を示す) と整合。`L1_ATTACH_KEYS = {node, interface}` (layer1.py:87) を変えずに済む。
- D5 の導出の提案:
  - 名前 `l1_interface_supports(topology) -> dict[str, str]`。L1 IF の id → `attaches_to.interface` の先の id を 1 段だけ返す
  - LAG / ES は展開しない。`port_legs` (derive.py:102) と `ethernet_segments` (:77) を呼び出し側で合成する
  - `_l3_basis` (derive.py:622) の畳み込みと同じ流儀

## 型と制約の境界

- D6 はどれもエンティティをまたぐ検査で、型では書けない。validator に置く。(1) は `_check_segment_ports` (validator.py:375) と同じ階層。
- D7 の「書かないもの」は文書だけでよい。
- vSwitch の `implementation` は今の型 (`Literal[...] | None`) のままで困らない。「指定なし」と「該当なし」の区別は言語の問題だが、1.x で値を足せる (ADR-0027)。今は None のまま。`software` は意味が広く、下流のツールが vSwitch を展開しない判断は `role: vswitch` で足りる。

## D6 (3) の例外

草案の「同じ機器の IF が複数載るのは許す」はゆるい。vSwitch の 2 つのアップリンクを同じ vmnic に載せても通る。実機では成り立たない。提案:

> 同じ L1 IF T の上に載る複数の L1 IF は、すべて同じノード N に属し、かつ N の `attaches_to` が T の属するノードを指すとき (SR-IOV の PF / VF) に限り許す。それ以外は 1 つまで。

## エクスポーター

ノードの要素に `uplinks` を規範キーとして足す (vSwitch 以外でも、L1 IF の `attaches_to: {interface:}` があれば出す)。

```json
"uplinks": [
  {"id": "vsw-esxi01-prod-up0", "name": "uplink0",
   "attaches_to": {"interface": "esxi-01-vmnic0", "interface_name": "vmnic0", "node": "esxi-01"}}
]
```

- 値は YAML と同じキーに、解決した `interface_name` / `node` を添える (`vlan_member` の `endpoints` と同じ流儀)
- 辺は出さない (L1 IF を Cytoscape のノードにする変更が大きい)
- 1.x の加算 (ADR-0027)

## 行数と ADR-0019

287 → 351 行 (22% 増)。内訳は vSwitch ノード 3、vSwitch のポート 8、アップリンク 6、vSwitch の LAG 3、仮想の線 11、vmk の L1 IF 3。ADR-0019 の糖衣が戻っても `node` を省ける程度で、線は別の節に残る。0019 を先に再開する必要はない。

## 未決 8

- 仮想の線の `link_speed` は書く実利が乏しく、将来の速度の比較で偽の値になりうる
- スキーマは触らず、`docs/reference/layer1.ja.md` と D7 に「書かないのを推奨」と注記。検査は足さない (`attaches_to` を持たない VM が多く、偽陽性が増える)

## 推奨

**直して採る**。D6 (3) を絞る、D6 に 5 つ目を足す。導出は 1 段だけ。エクスポーターは `uplinks`。`implementation` と `link_speed` は文書の注記だけ。ADR-0019 は 0030 の後でよい。

## 申し送り

- dvSwitch のまとまりは 1.x で「機器ごとのものを束ねる」一覧を足せる。急がない
- NSX のホストスイッチと vDS が同じ vmnic に載る機種が出たら D6 (3) の緩和が要る (緩和は 1.x で許される)
- 「`attaches_to` は 1 段で、連鎖の意味は約束しない」を文書に残す
- LAG を組まないホストで、vSwitch の 2 つのアップリンクのうち片方しか VLAN にない場合の warning を deferred に
