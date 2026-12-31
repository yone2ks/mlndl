# ADR-0030 Pass C — mlndl-spec-architect (整合の最終確認と Amends の案)

エージェントの報告を残す。統合での判断は `../passc/README.md` と ADR の本文に書く。

## 1. 既存の ADR との整合 (確かめた事実)

- **ADR-0001**: キーの表 (0001-attaches-to.md:156-176) は変えない。`L1_ATTACH_KEYS = {"node", "interface"}` のまま。D5 (:127) は同じ層の attach の例に「vswitch が hypervisor に attach」を挙げていて、この ADR はその実装
- **ADR-0003 D4 / D6**: `CANONICAL_ROLES` は `src/mlndl/constants.py:8-18` の 9 語の `frozenset`。D6 は「新しい語彙は role-vocabulary.md への Pull Request で、ADR は動かさない」(docs/role-vocabulary.md:139-143)。ただし `vswitch` は「推奨しない語彙」(:67-74) にあり、そこから外すのは ADR の決定なので、この ADR が Amend する
- **ADR-0004 D-1**: `role: hypervisor` の文字列照合。`vswitch` は当たらない
- **ADR-0005**: D1 (a) (0005:59) を直す。D3-1 の表 (:218-230) は ADR-0011 D8 の注で上書き済みで、`layer1.interfaces` / `links` の説明に「物理」は残っていない。D3-2 に vSwitch の行はない。ADR-0010 D1 (:71-73) が「`layerN` は OSI の層番号ではない」とすでに注記していて、D1 (a) の改訂と整合する
- **ADR-0011 D9**: vmk の形で満たす。vSwitch に L3 IF を置かない限り影響なし
- **ADR-0013 D7**: `derive.vlan_endpoints` を直さずに VM の IP まで届く
- **ADR-0014**: NSX の TEP は vmk の L3 IF を `sources` に書くだけ
- **ADR-0018**: vSwitch は bridge にしないので規範は変わらない
- **ADR-0022 問い 5**: vSwitch のポートの id は関係を表すので書く。チーミングの方式・MAC・PCI slot は書かない
- **ADR-0023**: vSwitch の LAG は `node: <vSwitch>` で 1 台。vSwitch の LAG を ES に入れなければ ES の検査に当たらない
- **ADR-0026 D4**: vSwitch が別の機器なので、1 台のホストに同じ番号の別の L2 を書いても通る (a3)。案 N を採る実体の根拠
- **ADR-0027**: 1.0 の前なので新しい error を入れてよい。推奨語彙は informative で 1.x の加算

## 2. Amends の案

**ADR-0005 D1 の表 (0005:57-61)**
- 今: `| (a) | **物理構成図** | ノード (箱) と物理ケーブル (線) で構成される下位レイヤー | ... |`
- 直し: `| (a) | **物理構成図** | ノード (箱) とポートを結ぶ線 (`layer1.links`)。箱と線が物理か仮想かは問わない (ADR-0030 D1) | ... |`
- 本文の「物理構成図・論理構成図・物理と論理の連携」(:437) には「語は残し、(a) の定義だけ改めた」と注を添える

**ADR-0003**: 「Amended by: ADR-0030 (推奨語彙に `vswitch` を加え、推奨しない語彙から `vswitch` / `dvswitch` を外した)」を足す。`constants.py` の変更は Consequences に

**docs/role-vocabulary.md**
- 推奨語彙の表 (:16-26) に `vswitch` の行 (ホストの中で VM・vmk・コンテナのフレームを転送する実体。vSS / vDS のホストごとのインスタンス / Linux bridge / OVS の bridge。`implementation` と `device_type` は書かない)
- 推奨しない語彙 (:67-74) は `dvswitch` だけにし、代わりに「`vswitch` を使う。vDS のホストごとのインスタンスも `role: vswitch`」

**CLAUDE.md**
- §1 の表の `interface` の行: 「この IF は別の L1 IF の上に載る (L3 IF が物理ポートの上、または L1 IF が別の L1 IF の上 (vSwitch のアップリンク・SR-IOV の VF))」
- §5 の推奨語彙の行に `| vswitch`
- §9 を ADR-0030 の要約 (短い YAML の例 + 箇条書き 4 つ) に置き換える
- バリデーション項目の表に「L1 IF の線と載り方」の行 ((1)〜(5)、error)
- ADR の表に ADR-0030 の行

**docs/decisions/deferred.md**
- L1: dvSwitch のまとまり (管理面の 1 つの vDS を参照したい利用例が出たとき。ES と同じ「機器ごとのものを束ねる」一覧として)
- L2: 「vSwitch のアップリンクの一部しか VLAN にない」warning (LAG を組まないアップリンクの誤りを拾いたくなったとき)
- L1: ADR-0019 の行を「再開は ADR-0030 の実装の後。糖衣が L1 IF の `attaches_to` を扱える形で」に直す
- L1: DPU / SmartNIC (内部スイッチを図に出す必要が出たとき。vSwitch と同じ形で書けるかを確かめてから)
- NSX の分散ルーター (DLR / T0 / T1) と分散 FW (L3 IF の node は基盤の機器 (ADR-0011 D9) との両立を決めるとき)

**drafts/0007**: Status を「Superseded by 0030 (Pass C で確定。以下は議論メモとして残す)」に

**docs/decisions/README.md**: drafts/0007 の行を Superseded に、drafts/0030 の行を Pass C に、本文の段落を書き直す

## 3. ADR 本文の構成

Pass A の D1〜D7 の骨組みを残し、次を変える。

- D2: 2 条件の形にし、反例を 1 行で添える (linguist に (ii) の文言を確かめてもらう)
- D3: 「アップリンク」と `link_role: uplink` は別物と注記
- D4: vNIC・vmk・SR-IOV の VF・macvtap・veth を独立した例に。NSX の TEP を追記
- D5: 1 段の関数 + 使う側で組む。名前は実装で決める
- D6: 検査を 5 つに。(2)(4) は「1 段だけたどる」と明記。(3) は「改」
- D7: 書かないものを広げる (MTU・PCI slot・vNIC の MAC・NSX の Transport Zone・LAG を組まないアップリンクの読まれ方)。仮想の線の `link_speed` は「書かない」を推奨
- Consequences: スキーマの変更なし、検査 5 つ、導出 1 つ、推奨語彙 10 語。invalid の fixture 5 本。`experimental_vswitch_A_chain.yaml` を消すか invalid に
- 未決: 「推奨語彙を 10 にする手続きが ADR-0003 D6 の『Pull Request で、ADR は動かさない』と合うか」だけを残す

## 4. ADR-0027 に照らした規範と参考

| 項目 | 区分 |
|---|---|
| `role: vswitch` を推奨語彙に | 参考 (informative。ADR-0003 D4) |
| vSwitch・アップリンク・仮想の線の YAML の書き方 | 規範 |
| 検査 (1)〜(5) の結果 | 規範 (1.0 の前なので新しい error を足せる) |
| derive の関数の名前と戻り値 | 参考 |
| エクスポーターの L1 IF の `attaches_to` のキー | 足したら規範 (1.x で足してもよい) |
| ADR-0005 D1 (a) の文 | スコープの定義として規範 |
| `CANONICAL_ROLES` に `vswitch` | 参考 (集合の中身は informative) |
