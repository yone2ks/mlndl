# ADR-0030 Pass C — mlndl-linguist (利用者向けの文と validator のメッセージの案)

エージェントの報告を残す。統合で直したことは `README.md` に書く (検査 (3) の文を「改」に合わせる、見本の `role` など)。

## 1. D2 の境界の文 (ADR の本文)

> 自分のポートを独立に持ち、同じ親 (ホスト、または別の機器) の上に複数置ける転送の実体は、L1 の機器として書く。ここでの「独立に持つ」は、ある L1 IF がちょうど 1 つのこの実体に属し、別の実体と共有されないことを指す。アップリンクの有無は問わない (VM どうしだけを結ぶ内部用の vSwitch や、`docker0` のような NAT 用の bridge も、この基準で機器として書く)。
>
> これに対し、物理スイッチの中で 1 つだけ動く VLAN-aware bridge (Cumulus / Arista EOS など) や、ルーターの中でルーティングエンジンが 1 つしかない転送の実体は、「同じ親の上に複数置けるか」を満たさない。これらは機器を分けずに、機器の機能として書く (VLAN のポートと `layer2.bridges`)。

「アップリンクを専有する」を外し、「ポートを独立に持つ」に置き換えた。検査 (3) (ポートが重ならない) が間接的に裏打ちする。
残る懸念: Linux のネットワーク名前空間 (netns) を L1 の機器にするかはこの ADR では決めない。

## 2. docs/reference/layer1.ja.md

- 2a. 冒頭 (L3 の「物理の構成: …」) を「構成の箱と線: 機器・L1 IF・リンク・LAG・Ethernet Segment。箱と線が物理か仮想かは問いません (…ADR-0030)」に
- 2b. `interfaces` の `attaches_to` の行 (L64): 「この IF を実現する基盤。vSwitch のアップリンクが載る vmnic、SR-IOV の VF が載る PF など。…」
- 2c. 新しい節「仮想のスイッチ (vSwitch)」: 書き方の段落、短い YAML の例、VLAN のポートの書き方、LAG を組まないアップリンクは両方が転送しているように読めること (ADR-0022)
- 2d. `link_speed` の下に「仮想の線に `link_speed` は書かないでください (ADR-0030)」
- 2e. 「attaches_to の規則」の節に検査 (1)〜(5) を利用者向けの文で

## 3. docs/concepts.ja.md

- L10 の表の 1 行目: 「構成の箱と線 | 機器 (箱) と、箱とポートを結ぶ線。箱と線が物理か仮想かは問わない (ハイパーバイザ・VM・vSwitch・コンテナの veth も同じ形で書く) | `layer1`」
- L41: 「`layer1`: 機器・L1 IF・リンク・LAG・Ethernet Segment。箱と線の構成 (物理のものと、ハイパーバイザの上の仮想のものを同じ形で書く)」

## 4. docs/role-vocabulary.md

- 推奨語彙の表 (L17) に `vswitch` の行。「以下の 9 語」を「10 語」に
- 推奨しない語彙 (L68〜77) の `vswitch, dvswitch` の行を `dvswitch` だけにし、理由「vDS も転送はホストごとのインスタンス。1 つの箱に書くとホストどうしが L2 で直結しているように読める」、代わり「`vswitch` を使う」

## 5. ADR-0005 D1 の (a) の行

`| (a) | **物理構成図** | ノード (箱) とポートを結ぶ線。箱と線が物理か仮想かは問わない (ハイパーバイザ・VM・vSwitch・コンテナの veth も同じ形で書く。ADR-0030) | … |`

## 6. CLAUDE.md

- §1 の表の L1 IF の行: `attaches_to: {interface: esxi-01-vmnic0}` | この L1 IF はこの L1 IF で実現 (vSwitch のアップリンク、SR-IOV の VF など)
- §9 を ADR-0030 の要約 (箇条書き: ホスト・VM・vSwitch・アップリンク・vNIC と vmk と veth・vmk の IP・VF と macvtap、検査の要約、推奨語彙、`link_speed`、先送り) に置き換える

## 7. validator のメッセージ (validator.py の既存の文体に揃えた)

- (1) path `layer1.links[<2 本目>]`: 「'<iface>' はすでに layer1.links[<1 本目>] の端です。1 つの L1 IF は L1 リンク 1 本の端にしかなれません。別のポートを足すか、片方のリンクを消してください (ADR-0030 D6)」
- (2) path `layer1.interfaces[<i>].attaches_to.interface`: 「'<iface>' は機器 '<own>' のものですが、attaches_to の先 '<target>' は機器 '<other>' のものです。載る先の L1 IF は、自分の機器のもの、または自分の機器が attaches_to で載るホスト '<host>' のものである必要があります (ADR-0030 D6)」
- (3) path 同上: 「'<target>' の上に、別の機器の L1 IF が 2 つ以上載っています (…)。…vSwitch の書き分けが重なっていないか確かめてください (ADR-0030 D6)」
- (4) path `layer1.links[<i>]`: 「L1 リンクの片端 '<a>' の機器 '<node-a>' はホスト '<H>' に載りますが、もう片端 '<b>' の機器 '<node-b>' は '<H>' でも '<H>' に載る機器でもありません。…(ADR-0030 D6)」
- (5) path `layer1.links[<i>]`: 「'<iface>' は attaches_to で別の機器 '<other>' の L1 IF '<target>' の上に載っています。別の機器の L1 IF の上に載る L1 IF は L1 リンクの端にしません。…(同じ機器の L1 IF の上に載る場合 — SR-IOV の VF など — は線を持てます) (ADR-0030 D6)」

## 8. docs/reference/validation.ja.md

layer1 の表 (L48〜61) に (1)〜(5) の 5 行 (error) を足す。
