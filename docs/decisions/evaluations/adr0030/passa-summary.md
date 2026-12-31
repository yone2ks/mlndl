# ADR-0030 Pass A のまとめ — vSwitch をどう書くか

5 つのエージェントの評価を 3 回取った。各回の報告は会話の中で受け取り、ここにまとめた (エージェントごとの報告のファイルは残していない)。
試し書きは同じディレクトリの `a1`〜`a4`。どれも `python -m mlndl validate --strict` で確かめた。

## きっかけ

仮想化 DC の見本 (ESXi 3 台・ToR 2 台、VRRP の組の FW 2 台が同じホストに載る) を書いたところ、次の 3 つが書けなかった。

- VM の vNIC がホストのどの vmnic・どの ToR から外へ出るか
- VLAN の端点 (ADR-0013 D7) が VM の IP まで届くこと
- ESXi の vmk0 を、サブ IF に見立てる回り道をせずに書くこと

## 1 回目: 「L1 は物理」を前提に、vSwitch を L2 のどこに書くか

比べた案は次の 4 つ。

| 案 | 内容 |
|---|---|
| B | 今のまま。vNIC を VLAN のポートに直接書く |
| S | ホストごとに `layer2.bridges` を 1 つ |
| D | dvSwitch を複数ホストにまたがる bridge 1 つ |
| L | vNIC と vSwitch を L1 リンクで結ぶ |

5 つとも一致した点:

- D は技術的に誤り。vDS が 1 つなのは管理面だけで、転送はホストごとに閉じる (network-tech-reviewer)
- `type: vswitch | dvswitch | ...` は入れない。「方式名は構文に入れない」(ADR-0005 D4 補則) とぶつかる
- `nodes` は入れない。根拠にしていた `lag.nodes` は ADR-0023 でなくなった
- チーミングの方式・port group の名前・VST / EST / VGT は書かない (ADR-0022)

試し書きで分かったこと:

- vNIC を bridge と VLAN の両方に書くと、「事業者網の箱のポートは bridge にだけ書く」の warning (`--strict` で error) が 4 件出た
- vNIC を bridge にだけ書くと、VLAN の端点と `vlan_member` の辺が消えた
- ADR-0018 の bridge の `ports` は「転送する側のポートだけ」。vSwitch で書きたい vNIC は使う側で、`ports` の意味が逆になる

この回の推奨は案 Y (`layer2.virtual_switches` を新設) だった。

## 2 回目: L1 との整合 (ユーザーの指摘)

ユーザーから「`implementation` を入れて VM を L1 に書いているのに、vSwitch だけ『L1 は物理』で L2 に追い出すのは整合しているのか」と問われた。

確かめた事実:

- valid の fixture 8 本 (EVE-NG のラボ) が VM どうしを L1 リンクで 50 本以上結んでいる
- `role: provider-network` の箱は L1 ノードだが、物理の 1 台ではない
- ADR-0005 と `docs/concepts.ja.md` に「`layerN` は OSI の層番号ではない」とある

5 つとも、案 L' を推した。案 L' は、ホストを「スイッチの箱」とみなし、vSwitch のポートをホストの L1 IF にして、vNIC と線で結ぶ案。新しい構文は要らない。
一方で、次の課題が残った。

- 1 台のホストで同じ VLAN 番号を 2 つの vSwitch が使うと ADR-0026 D4 に当たる
- vSwitch を 1 つの id で指せない
- vNIC ごとに行が増える
- VM の `attaches_to` と線の相手が食い違いうる
- vmk0 の書き方が揺れる

## 3 回目: 「L1 は物理」の制約を外して、案を決め打ちせずに

ユーザーの指示で、「L1 は箱・ポート・線の層で、物理か仮想かは問わない」を前提に、案 L' を前提にせず検討し直した。新しく案 N を加えた。案 N は、vSwitch をホストに載る独立した L1 の機器にする案。

| エージェント | 推した案 | 理由の要点 |
|---|---|---|
| spec-architect | N (アップリンクは (a)) | 「独立に設定・管理される転送の実体は機器」で境界が引ける。課題がほぼ消える |
| dsl-designer | N (アップリンクは (b)) | ホストの上で動く関係 (`attaches_to`) と vSwitch への接続 (線) が別の軸になる。(a) は vmnic に線が 2 本、(c) は SR-IOV が書けない |
| network-tech-reviewer | N (アップリンクは (b)) | vmnic は 1 つの vSwitch に専有され、1 台に vSwitch を複数置ける。vDS もホストごとのインスタンス。Linux / ラボ / マルチテナントでは同じ VLAN 番号を別の L2 で使うのが普通 |
| example-author | N (アップリンクは (a)) | 試し書きで、同じ VLAN を 2 つの vSwitch で使う形が書けた。vmk0 が VM と同じ形に揃う |
| linguist | L' | 物理スイッチの中の Linux bridge は機器にしないのに、ハイパーバイザの中のものは機器にするのは一貫しない |

linguist の反論には、network-tech-reviewer の答えを採った。物理スイッチの中の転送が「機器の機能」に見えるのは「1 台に VLAN-aware bridge 1 つ」の場合だけで、これは今の VLAN と bridge で書ける。vSwitch は 1 台に複数置けて、それぞれがアップリンクを専有する。

アップリンクの変種は (b) (vSwitch のアップリンクの L1 IF が `attaches_to: {interface: <vmnic>}`) を採った。
試し書きで、(a) (vmnic とアップリンクを線で結ぶ) では vmnic が 2 本の線の端になるのに、今の検査が何も言わないと分かった (a4)。
物理のポートに線が 2 本あるのは誤りなので、検査を足す (草案の D6 (1))。足すと (a) は書けない。

## 報告の中の誤り (まとめで直したもの)

- 「bridge / vSwitch に `labels` を付ける」: `labels` は L1 ノードにしかない (network-tech-reviewer、1 回目)。vSwitch を機器にすれば `labels` を付けられる
- 「スキーマも検査も変えずに vSwitch を bridge に書ける」: 上の warning に当たる (spec-architect、1 回目)
- 「案 L' では VLAN の端点が VM に届かない」: 届く。ポート → 線の相手 → L3 IF の 1 ホップ (network-tech-reviewer、2 回目)
- 「ホストの仮想ポート (vmnic)」: vmnic は物理 NIC (linguist、2 回目)
- 「L1 IF に `attaches_to` を書けるようにする必要がある」: 今のスキーマで書ける (dsl-designer、3 回目)
- 「同じ VLAN 番号を 2 つの vSwitch で使う」試し書き (example-author、3 回目): 2 つの vSwitch のアップリンクが同じ ToR につながり、VLAN のエントリも 1 つだった。これは 1 つのブロードキャストドメインなので、案 L' でも書ける。
  案 L' で書けないのは、同じ番号の別の L2 (別の VLAN のエントリ) が 1 台のホストに 2 つあるとき。a2 / a3 で確かめ直した

## 試し書き

| ファイル | 内容 | `--strict` |
|---|---|---|
| `a1-vswitch-node.yaml` | 仮想化 DC の見本を案 N (変種 (b)) で書き直したもの。287 行 → 351 行 | 通る。vlan-100 の端点として vfw-a1 の IP、vlan-10 の端点として vmk0 の IP が導ける |
| `a2-same-vlan-host-as-switch.yaml` | 1 台のホストに内部用と DMZ 用の vSwitch。どちらも VLAN 10 で、別の L2。案 L' で書く | error (ADR-0026 D4: ホストで VLAN ID 10 が重複) |
| `a3-same-vlan-vswitch-node.yaml` | a2 と同じ構成を案 N で書く | 通る |
| `a4-uplink-by-link.yaml` | a3 のアップリンクを変種 (a) で書く | 通る。ただし vmnic が 2 本の線の端になる (今の検査では見つからない) |

## Pass B に送ること

草案 `drafts/0030-vswitch-as-node.md` の「未決」8 つ。特に次の 3 つ。

- 「物理構成図」の語
- vSwitch の `implementation`
- 機器にする境界の文言 (Linux のホストやルーターに bridge が複数ある例)
