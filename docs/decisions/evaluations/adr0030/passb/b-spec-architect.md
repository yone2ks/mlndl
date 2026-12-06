# ADR-0030 Pass B — mlndl-spec-architect

エージェントの報告をそのまま残す。誤りと確かめた結果は `summary.md` に書く。

## 1. 既存の ADR との整合

ぶつからない点:

- `attaches_to` の形は今のスキーマで書ける (`L1_ATTACH_KEYS = {"node", "interface"}`、layer1.py:87)。ADR-0001 D8 を変えずに済む。
- ADR-0001 D5 は同じ層の中の attach を許し、「vswitch が hypervisor に attach する」を例に挙げている (0001-attaches-to.md:127)。この ADR はその実装で、D5 は直さなくてよい。
- ADR-0004 D-1 (`container × hypervisor`) は role の文字列で照合する (layer1.py:139-146)。`role: vswitch` は当たらない。
- ADR-0011 D9 は a1 の vmk0 (a1:272) で満たす。vSwitch に L3 IF を置かない限り影響はない。
- ADR-0013 D7 の 1 ホップで VM の IP まで届く (a1 で確認済み)。
- ADR-0023 とぶつからない。vSwitch の LAG は `node: <vSwitch>` で 1 台。ES は ToR に閉じる。
- ADR-0026 D4 は a3 で、vSwitch が別の機器なので通る。案 N を採る根拠と一致する。
- ADR-0027: 1.0 の前なので新しい error を入れてよい。valid の fixture と examples で `attaches_to` を持つ L1 IF は `experimental_vswitch_A_chain.yaml` だけ。D6 を入れても valid の fixture は壊れない。

調整の要る点:

- CLAUDE.md §1 の `attaches_to` の表は `{interface:}` を「この論理 IF はこの物理ポート (L1 IF) で実現」とする。この ADR は「L1 IF の上に別の機器の L1 IF が載る」を初めて本格的に使う。表を直す。
- `docs/reference/layer1.ja.md` の例を直す。
- ADR-0005 D1 (a) を直すと、D1 の表 (RFC 8345 の列)、D3-1 / D3-2 の分類表、CLAUDE.md §9、`docs/concepts.ja.md`、`docs/reference/layer1.ja.md` の「L1 = 物理」に波及する。D1 の表の書き換え案と CLAUDE.md §9 の書き換え案を ADR の中に示すべき。

## 2. Amends の漏れ

- CLAUDE.md §1 の `attaches_to` の表
- CLAUDE.md §9 の全体 (冒頭の 3 文を書き換え)
- `docs/reference/layer1.ja.md`・`docs/concepts.ja.md` (影響を受けるコンポーネントにはあるが、Amends に書く方が追いやすい)
- `docs/exporter-cytoscape.md` (L1 IF の `attaches_to` の規範キー)
- ADR-0019 (保留): D7 に「ADR-0019 を再開するときは D3・D4 と揃える」と書く

## 3. D6 の検査と仮想化以外の構成

4 つとも参照の形だけで決まる。仮想化以外の構成:

- EVE-NG のラボ (`examples/eveng-evpn-lab-extended.yaml:39-79`): VM・コンテナ・windows-host がすべて `attaches_to: eve-ng`。両端が同じホストに載るので (4) を満たす。
- provider-network の箱: `attaches_to` を持たないので (4) は効かない。
- ブレークアウト (`valid_twinport_transceiver.yaml`): L1 IF に `attaches_to` がない。どれにも当たらない。
- パッチパネル: 書かない慣行 (ADR-0005 D3-2)。
- containerlab: 両端が同じホストのコンテナなら (4) を満たす。ホストを書かなければ (4) は効かない。

留保: (4) の「H か、H に載る機器」は `attaches_to` を 1 段だけたどる前提。Pass C で明記する。

## 4. 未決への意見

1. 「物理構成図」: 「基盤構成図」は underlay と紛れるので不採用。語を残して定義だけ直すのが現実的。ただし ADR-0005 で「物理」「論理」の軸が繰り返し使われるので、使っている所の一覧を ADR に添える。linguist の判断を仰ぐ。
2. `implementation`: 書かない (`None`) で十分。`virtual` は ADR-0004 で廃止した。`software` は広すぎる。足すなら ADR-0004 の後継の議論で。
3. 推奨語彙の `vswitch`: 足すなら informative の加算 (1.0 の後でもできる)。この ADR では決めず deferred にしてよい。
4. D2 の境界: ADR-0005 D4 補則の問いにつなげて、「(a) それ自身に設定・管理があり、(b) vmnic を専有し、複数併存できる」の 2 条件に絞る。
5. D5 の関数: 「L1 IF の `attaches_to` を 1 段たどる」小さい関数と、「vSwitch のポート → 同じ VLAN の trunk → LAG → vmnic → L1 リンクの相手」を組む関数の 2 層が derive.py の作りに合う。使う側の要件を決めてから命名する。
6. D6 (3) の例外: bonding の active-backup のメンバーを `attaches_to` で書く場合がありうるが、ADR-0023 の `lag.members` が正しい書き方。例外は「同じ機器の IF」だけで足り、`node` の一致で決まる。ほかの穴は見当たらない。
7. ADR-0019: この ADR を Pass C まで進めてから再開する。先に再開すると糖衣が L1 IF の `attaches_to` を想定しないままになる。
8. 仮想の線の `link_speed`: 言語で止めず、`docs/reference/layer1.ja.md` に「書かない」を informative に書く。

## 5. Pass C の前に

削る・狭める:
- D6 (4) は `attaches_to` を 1 段だけたどると明記
- D7 の NSX の DLR は「vSwitch に L3 IF を置かない (ADR-0011 D9)」と理由を添える

足す:
- Amends に CLAUDE.md §1、`docs/reference/layer1.ja.md`、`docs/concepts.ja.md`、`docs/exporter-cytoscape.md`
- ADR-0005 D1 の表と CLAUDE.md §9 の書き換え案
- D2 の境界を ADR-0005 D4 補則の問いで整理
- D6 のメッセージの方向
- D5 の導出の責務 (参照の形だけで動き、用途側で組む)
- invalid の fixture 4 本の列挙
- ADR-0019 の再開の順序を deferred.md に

## 推奨

**直して採る**。骨組みは既決と整合し、D6 は既存の valid を壊さない。Amends、D2 の文言、ADR-0005 D1 の改訂範囲を足してから Pass C へ。
