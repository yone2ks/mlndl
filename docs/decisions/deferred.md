# 先送りした項目

ADR で「今は決めない」とした項目を、**何が起きたら始めるか** (きっかけ) と一緒にまとめた一覧。

以前は先送りを「Phase 2 で」「Phase 3+ で」と書いていた。Phase 1 (L1) と Phase 2 (L2 / L3 / 制御プレーン) の実装が終わり、
「Phase 3+」は時期の決まらない先送り全般を指す札になっていたので、2026-11-07 に Phase の札をやめた ([ADR-0005](0005-mlndl-expressive-scope.md) D5 の改訂)。
ADR の本文に残る「Phase 2 で」「Phase 3+ で」は、この一覧の該当する行に読み替える。

- 範囲外と決めたもの (スタティックルート・ACL・NAT・BGP ポリシーなど。ADR-0005 D3-2・ADR-0010・ADR-0011) は載せない。範囲外は「書く場所を作らない」という決定であり、先送りではない
- 始めるときは、該当する ADR の Pass から進める (下書きがあるものは Pass B から)
- 項目を片付けたら、この一覧から消し、ADR の一覧 ([README.md](README.md)) に結果を残す

## 言語全体・ツール

| 項目 | 先送りした場所 | 始めるきっかけ |
|---|---|---|
| `broadcast_domain` / `blast_radius` の問い合わせ。参照の逆引き、VLAN の多段の到達もここで扱う | ADR-0005 D5、ADR-0013、ADR-0015 | 利用側のツール (ndl-viz など) が、トポロジーをたどる問い合わせを必要としたとき |
| 検査を外から足す仕組み (ValidationPlugin)。運用慣行の検査や `role` の書き間違いの検出 | ADR-0004 D-4、ADR-0003 | 利用側のツールが、mlndl のコアに入れない検査を足したくなったとき |
| RFC 8345 のエクスポーター | ADR-0001 D7 | RFC 8345 の形で受け取るツールとつなぐとき |
| 元のシステムの主キーを規範のキーにする (今は `meta.netbox.source_refs` を `meta` の未知のキーとして書く) | ADR-0002、[ADR-0031](0031-netbox-adapter-contract.md) D6 | 1.x の運用で形が固まり、複数のアダプター (NetBox・neteye) と下流のツールが同じ形を読む必要が出たとき |
| NetBox のプラグイン (`netbox-bgp`・`netbox-routing`・MC-LAG) を入力にする | [ADR-0031](0031-netbox-adapter-contract.md) D10 | `mlndl-netbox` の最初の版を出したあと、制御プレーンを NetBox から作りたい要望が出たとき |
| NetBox の Device の `status` での既定の絞り込みと、role での除外 (在庫・台帳用の登録・ブレードのシャーシを範囲から外す) | [ADR-0031](0031-netbox-adapter-contract.md) D3・D7 の追記 (2026-12-12) | 名前のない Device や在庫の機器が範囲に混ざり、`device_names` やタグでは手間がかかる現場が出たとき。アダプターの設定の加算で足せる |
| mlndl から NetBox への書き戻し | [ADR-0031](0031-netbox-adapter-contract.md) D1 (片方向) | 書き戻しの要望が出たとき。D1 を覆すので別の ADR が要る |
| エクスポーターで VM の出口の経路や、逆向き (どの IF が載っているか) の `attached_interfaces` を出す | ADR-0030 D9 | ndl-viz で VM の出口を表示するとき |

## L1

| 項目 | 先送りした場所 | 始めるきっかけ |
|---|---|---|
| `parent` (包含) と、箱ノード (VPC・pod・サイトなど) の置き場所。ADR-0005 D1 の「物理層は任意」への改定もここで決める | ADR-0009 D1、drafts/0008 | クラウド (VPC など) を書く必要が出たとき、またはサイト・pod などの箱に属性 (`cidr` など) を持たせたくなったとき。2026-11-07 の検討の結論は drafts/0008 の末尾 |
| クラウドの表現 (`location` / `provider`、subnet の扱い、VPC ピアリングなど) | drafts/0008 | 同上 |
| 障害軸の構造化 (`fault_domains:` など) | ADR-0009、`docs/label-vocabulary.md` | `blast_radius` の問い合わせを作るとき |
| `labels` を L1 ノード以外 (リンク・LAG・VLAN・VRF など) にも持たせる | drafts/0008 | ノード以外に分類を付けたい例が出たとき |
| `attaches_to` を複数にする (multi-homing) | ADR-0001 D4、ADR-0030 (vSwitch はホストごとの機器にし、複数にしなかった) | 1 つの実体が 2 つの基盤に同時に載る例が出たとき |
| インターフェース単位の MTU (L3 IF または L1 IF。何の MTU か・名前・両端の食い違いの検査)。L1 リンクの `mtu` は ADR-0020 でなくした | ADR-0020 D4、ADR-0011、ADR-0018 | OSPF の MTU 不一致・事業者網の MTU・RoCE などを検査したくなったとき |
| `link_speed` を数値 (bps) に直す関数と、エクスポーターの数値の出力 | ADR-0021 D4 | 速度を比べる検査や、速度で線の太さを変える表示が要るようになったとき |
| LAG のメンバーの速度がそろっているかの検査 | ADR-0021 | 上の数値への変換を足すとき |
| `link_speed` の `P` 以上の単位 | ADR-0021 D1 | 1 本のリンクが 1000T を超える速度が出たとき |
| ブレークアウト (100G → 4×25G の親子関係) | ADR-0005 D3-2、[ADR-0031](0031-netbox-adapter-contract.md) (NetBox の `type: channel` は捨てて報告) | ブレークアウトのあるトポロジーを書く必要が出たとき |
| 1 台の中の複数の論理機器 (NetBox の VirtualDeviceContext など) | [ADR-0031](0031-netbox-adapter-contract.md) の範囲外 | 「機器 1 台」の粒度を見直す必要が出たとき |
| 物理配置 (ラックの U 位置・キャビネット) | ADR-0005 D3-2 | ラックの中の位置まで要るとき。サイトとラックの所属は `labels` で書ける (ADR-0017) |
| 機器の中に L1 IF を書く糖衣 (ADR-0019) | 保留 (2026-11-05)。下書きは main にない | 利用者が再開を求めたとき。L1 IF の `attaches_to` (ADR-0030 のアップリンク・VF) を扱える形で |

## L2

| 項目 | 先送りした場所 | 始めるきっかけ |
|---|---|---|
| dvSwitch のまとまり (ホストごとの vSwitch を 1 つの vDS として束ねる一覧。ES と同じ「機器ごとのものを束ねる」形) | ADR-0030 | 管理面の 1 つの vDS を参照したい利用例が出たとき |
| 「vSwitch のアップリンクの一部しか VLAN にない」の warning | ADR-0030 | LAG を組まないアップリンクの書き漏れを拾いたくなったとき |
| 「同じ `labels.cluster` のホストの vSwitch のどれかに、VM の VLAN が通っていない」の warning (vMotion で移ると切れる) | ADR-0030 D10 | クラスタを書いた利用例が出て、label のキーを validator が読むことを決めるとき (今は validator は label を読まない) |
| DPU / SmartNIC の内部スイッチ | ADR-0030 D7 | 内部スイッチを図に出す必要が出たとき。vSwitch と同じ形で書けるかを確かめてから |
| NSX の分散ルーターと分散 FW、オーバーレイのセグメント | ADR-0030 D7 | L3 の機能を持つ転送の実体を書く必要が出たとき (ADR-0011 D9 との両立を決める) |
| ネットワーク名前空間 (netns) を L1 の機器にするか | ADR-0030 D7 | コンテナのネットワークを netns の単位で書く必要が出たとき |
| EVPN の advertise フラグ (`advertise-default-gw` / `advertise-svi-ip` / `advertise-pip`) | ADR-0005 D3-1 (「含む」と予告済み) | ADR-0005 の再設計 (drafts/0005v2) を始めるとき、または MLAG + Symmetric IRB の例で必要になったとき |
| Ethernet Segment の脚にサブ IF (`{subinterface:}`。論理 IF に直接 ESI を付ける構成) | ADR-0023 D3 | その構成を書く必要が出たとき。`members` はキー付きの形なので加算的に足せる |
| 機器ごとに書く L3 IF・サブ IF が、Ethernet Segment の脚の一部の機器にしかない (warning) | ADR-0023 D7 | routed の MLAG の片側だけに L3 IF を書く誤りを拾いたくなったとき |
| BUM の配送方式 (HER / PIM) | ADR-0005 D3-2 | 今は HER を暗黙に前提している。マルチキャストのアンダーレイを書くとき |
| L2 トンネル (EoGRE / L2TPv3 / OTV) | ADR-0005 D3-2 | その構成を書く必要が出たとき |
| Q-in-Q (`stag_vlan_id` / `ctag_vlan_id`) | ADR-0002 (名前だけ予約) | その構成を書く必要が出たとき |
| ファブリックごとの VNI の番号の使い回し (RFC 8365 §5.1.1 の、その場所だけの VNI) と、Multi-Site の BGW での VNI の付け替え (VNI stitching)。今は VNI の番号はトポロジー全体で一意。オーバーレイのドメイン (ADR-0029) ごとに L2VNI のエントリを分ける形が候補 | ADR-0026 範囲外、ADR-0029 範囲外 | 別々に管理するファブリックを 1 つのトポロジーに書き、同じ VNI の番号が別のドメインを指すとき |
| VLAN-aware bundle (1 つの MAC-VRF に VNI の違う VLAN を入れる)。L2VNI の `vlans` は流用せず別のキー (例: `layer2.mac_vrfs`) にする | ADR-0026 D3・範囲外 | サービスの種類 (VLAN-based / VLAN-aware bundle) を書き分ける必要が出たとき |
| Asymmetric IRB の検査 (全 leaf に全 L2VNI の SVI があるか) | ADR-0026 範囲外 | L3VNI の `irb_mode: asymmetric` の構成を検査したくなったとき |
| L2VNI の Route Target (今は VNI から自動で導く前提で書かない)。Multi-Site の BGW での RT の付け替えも含む | ADR-0026 範囲外、ADR-0029 範囲外 | RT を手で決める構成 (DCI など) を書く必要が出たとき |
| 1 本のループバックで 2 つのオーバーレイのドメインを終端する VTEP (同じ L3 IF を 2 つの VTEP に書くことになり、ADR-0014 の検査に当たる) | ADR-0029 範囲外 | そういう機種・構成を書く必要が出たとき |
| データプレーンがフルメッシュでない DCI (hub-and-spoke など)。オーバーレイのドメインは「中でフルメッシュ」と定めた | ADR-0029 範囲外 | データプレーンまで階層の DCI を書く必要が出たとき |
| BUM の配送方式をオーバーレイのドメインごとに変えること | ADR-0029 範囲外 | 方式の違うドメインを書く必要が出たとき |
| L3VNI の明示の `vteps` (L2VNI を持たない VRF の L3VNI は、オーバーレイのドメインが空になる) | ADR-0029 範囲外 | L2VNI のない L3VNI の範囲を書く必要が出たとき |
| BGW が L2 の中継だけで tenant の VRF を持たない構成の書き分け (今は同じ VRF の L2VNI から L3VNI に入ると導く) | ADR-0029 範囲外 | そういう構成を書き分ける必要が出たとき |
| 1 つの VTEP が 2 つのオーバーレイのドメインに属する (多対多) | ADR-0029 範囲外 | 実装の例が出たとき |

## L3・制御プレーン

| 項目 | 先送りした場所 | 始めるきっかけ |
|---|---|---|
| ルーター ID と管理インターフェース | drafts/0016 (Pass A) | Pass B から再開する。ルーター ID の一意性の検査はこれを待っている |
| マルチアクセスの隣接 (3 拠点以上の広域イーサの OSPF / IS-IS、DR / DIS) | ADR-0010 D8、ADR-0017 D5-2、ADR-0018 | ADR-0018 の bridge の上に足す形で、次の ADR として始める |
| multihop のセッションが通る underlay の経路 (`carried_by` など) | ADR-0010 | `blast_radius` の問い合わせで、セッションがどのリンクに依存するかが要るとき |
| PIM / MPLS-LDP / Segment Routing | ADR-0005 D3-2 | その構成を書く必要が出たとき |
| QoS (RoCE などの AI 用途) | ADR-0005 D3-2 | 運用設定として範囲外。AI 向けのファブリックで要るときに範囲を見直す |
| L3 IF の secondary IP (`ip_secondary` など。ADR-0033 の候補) | [ADR-0031](0031-netbox-adapter-contract.md) D11 L3 (1.0 では NetBox の secondary IP を捨てて報告する) | キャンパス・PE・ファイアウォールのように secondary IP の多い構成を書く必要が出たとき。任意のフィールドとして 1.x で足せる |
| L3 IF の IP の重複の検査 (ADR-0034 の候補) | [ADR-0031](0031-netbox-adapter-contract.md) D11 L4 | 冗長の記述なしに同じ IP の SVI が複数ある誤りを拾いたくなったとき。severity・VRF をまたぐ扱い・SVI だけか L3 IF 全般かを決める。既存の `ip` に 1.x で足せるのは warning まで (ADR-0027 D3) |
