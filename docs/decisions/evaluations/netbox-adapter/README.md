# NetBox からの連携 — 検討の体制と計画

NetBox のデータから MLNDL の YAML を作る (アダプター) までの、検討の体制と進め方。
2026-12-09 に作った。結論はまだない。決まったことは ADR に書き、この文書は進み具合の記録として残す。

## 1. 出発点 (すでに決まっていること)

連携はこれまでの ADR で何度も前提にしてきた。新しく決めるのは、ばらばらにある決定を 1 つの契約にまとめることと、まだ決めていない穴を埋めること。

| 決まっていること | 場所 | 連携への意味 |
|---|---|---|
| アダプター経由で NetBox → mlndl。mlndl は中間フォーマットのライブラリで、ソースのツールを知らない | CLAUDE.md「エコシステム内の役割」 | アダプターを mlndl のコアに入れるかは要判断 (論点 A1) |
| NetBox からの変換は片方向で足り、アダプターは別のリポジトリ | ADR-0017 D7 | A1 の既定の答え。覆すなら理由が要る |
| 決定的な id の生成・slug の正規化・衝突は `-N`・変換できなければ止まる (黙って変換しない) | ADR-0002 D6 | そのまま守る |
| 元のシステムの主キー `meta.source_refs` は先送り。きっかけは「NetBox などからのアダプターを書くとき」 | deferred.md、ADR-0002 D6.2 | **このきっかけに当たる**。言語の変更 (ADR) が要る |
| NetBox の Interface `type` → mlndl の層の表 | ADR-0005 D3-1 末尾 | **古い** (`layer1.port_channels`、bridge は「Phase 2」)。ADR-0023・0028・0018・0030 に合わせて作り直す |
| DeviceRole slug → `role` の対応表 | `docs/role-vocabulary.md` | `vswitch` / `provider-network` を足すか確かめる |
| Circuit / Provider Network / Site の変換 | ADR-0017 D7 | そのまま使う |
| パッチパネルは書かず、`L1Link` は端の機器どうしの 1 本。盤は `description` | ADR-0005 D3-2 (2026-11-30) | NetBox のケーブルの経路 (front / rear port) をたどって端を求める |
| スタック / VSS / Virtual Chassis は 1 つの L1 ノード + 1 つの LAG | ADR-0023 | NetBox の Virtual Chassis は複数の Device。まとめ方を決める (論点 B3) |
| MAC・ESI の値・domain_id などは書かない | ADR-0022 | NetBox にあっても捨てる |
| `device_type` は抽象キー。EVE-NG の値は書かない | CLAUDE.md §8、ADR-0024 | NetBox の Platform / DeviceType のどちらから作るかを決める |
| 表示側は書かれた情報だけを出し、推定で埋めない | ndl-viz の方針 | アダプターも NetBox にないものを推定で埋めない。足りないものは報告する |

## 2. 体制

CLAUDE.md の運用ルールの 5 エージェントに、NetBox との整合を専門に見る `ecosystem-reviewer` を加えた 6 つで進める。
設計の判断・ADR の作成・Pass B の評価の場面では、6 つを並列に起動して、結果を統合する。

| エージェント | この検討での担当 | 主な成果物 |
|---|---|---|
| `mlndl-spec-architect` | 全体の統合と最終判断。既存 ADR との整合、言語側の変更 (`source_refs` など) を 1.0 の前に入れるかの判断、ADR の番号と分け方 | ADR の本文、各 Pass の summary |
| `ecosystem-reviewer` | **NetBox のデータモデルの棚卸し** (4.x のモデル・REST / GraphQL・プラグイン)。写像の実現性、NetBox の慣行との乖離 | Phase 0 の対応表 |
| `network-tech-reviewer` | 写像がネットワークとして正しいか (IF の mode と VLAN、VC と LAG、FHRP、L2VPN と VXLAN、VRF と RT、ケーブルの経路) | 写像ごとの正誤と、NetBox で表せない構成の一覧 |
| `mlndl-dsl-designer` | アダプターの契約 (入力・出力・失敗の扱い・補足の情報の与え方) の直交性、`source_refs` の型 | 契約の案、型の案 |
| `mlndl-linguist` | 新しい語 (`source_refs` のキー、アダプターの設定のキー、報告の語) の名付け。NetBox の語との対応 | 命名の評価 |
| `mlndl-example-author` | NetBox のデータ (demo data など) から、人の手で変換した YAML を書き、書きにくい点を返す。アダプターのテストの期待値になる | 試し書きの YAML、fixture |

人 (利用者) が決めること: 論点 A1 (アダプターの置き場所)、対象の NetBox のバージョン、試験に使う NetBox を用意できるか (§6)。

## 3. 論点

### A. アダプターの位置づけと契約 (先に決める)

| # | 論点 | 選択肢 | 既定の案 |
|---|---|---|---|
| A1 | どこに置くか | (a) 別のリポジトリ・別の pip パッケージ (b) mlndl の中に `mlndl[netbox]` の extras (c) NetBox のプラグイン (NetBox の中から書き出す) | (a)。ADR-0017 D7 と「mlndl はソースを知らない」に沿う。(c) は後から (a) を呼ぶ形で足せる |
| A2 | 向き | NetBox → mlndl だけ / 両方向 | 片方向 (ADR-0017 D7) |
| A3 | 入力 | REST (pynetbox) / GraphQL / 取り出した JSON のファイル | 変換の本体は取り出した JSON を入力にした純粋な関数、取り出しは別の層。CI で NetBox なしにテストできる |
| A4 | 範囲の選び方 | サイト・タグ・テナント・機器の一覧 | 範囲の外の機器につながるケーブル・セッションの扱いも決める (トポロジー外の相手にするか、捨てて報告するか) |
| A5 | 失敗の扱い | 変換できないものを error で止める / 捨てて報告する | ADR-0002 D6.5 (id) は止める。それ以外は種類ごとに決め、捨てたものは必ず報告に出す |
| A6 | 元の主キー | `meta.source_refs` を言語に足す / アダプターの別ファイルに持つ | 言語の変更なので ADR。`meta` は未知のキーを受け付ける (ADR-0027) ので、規範にするかを決める |
| A7 | NetBox にない情報の与え方 | (a) NetBox のカスタムフィールド・タグの規約 (b) 補足の YAML を重ねる (c) 出力した YAML を人が書き足す | VTEP・ES・セッションなどに要る (論点 C)。推定で埋めない方針と両立する形を選ぶ |
| A8 | 冪等性と差分 | 同じ入力から同じ YAML (バイト単位) | ADR-0002 D6.1。キーと一覧の順序も決める |

### B. NetBox のモデル → mlndl の写像 (層ごと)

Phase 0 で NetBox 4.x の実際のモデルを確かめてから埋める。今わかっている論点:

| # | NetBox | mlndl | 論点 |
|---|---|---|---|
| B1 | Device / Site / Region / Rack / Tenant | `layer1.nodes`、`labels` (`site` / `rack` / `tenant`) | `labels.site` は名前に近い値 (ADR-0017)。推奨の軸名 (`docs/label-vocabulary.md`) にそろえる |
| B2 | DeviceRole / Platform / DeviceType | `role` / `device_type` | `device_type` の元をどれにするか |
| B3 | Virtual Chassis | 1 つの L1 ノード (ADR-0023) | 複数の Device を 1 つにまとめる。IF の id・`source_refs` が 1 対多になる |
| B4 | Interface (物理) / Cable / Front・Rear Port | `layer1.interfaces` / `links` | ケーブルの経路をたどって端の機器どうしの 1 本にする。経由した盤を `description` に書くか |
| B5 | Interface `type: lag` と `lag` フィールド | `layer1.lags` | `lacp` の mode は NetBox にない (書かない = 「書いていない」で足りる) |
| B6 | MLAG / vPC | `layer1.ethernet_segments` | NetBox のコアにモデルがない。A7 で与えるか、書かない |
| B7 | VLAN / VLAN Group / IF の `mode` と tagged / untagged | `layer2.vlans` の `access_ports` / `trunk_ports` | 同じ番号の VLAN が複数のスコープにある (ADR-0026 D3 の id の付け方)。`tagged-all` の扱い。LAG のメンバーではなく LAG を指す |
| B8 | Interface `type: virtual` (parent あり) | `layer2.subinterfaces` + L3 IF | タグの番号の元 |
| B9 | SVI (`Vlan100` などの virtual IF) | L3 IF `attaches_to: {vlan:}` | NetBox で IF と VLAN の結び付きをどこから取るか。`name` から推定しない (ADR-0011 D11) |
| B10 | IP Address (IF に割り当て) / VRF / Route Target | `layer3.interfaces` / `vrfs` | NetBox は IP を IF に直接付ける。mlndl は L1 IF と L3 IF を分ける。1 つの IF に IP が複数のとき |
| B11 | FHRP Group | `gateway_redundancy` | anycast gateway は FHRP のプロトコルにない |
| B12 | L2VPN (VXLAN / EVPN) と Termination | `layer2.vxlans` (L2VNI の `vlans`) | VTEP は NetBox のコアにない (C1) |
| B13 | VPN の Tunnel / Termination | `layer3.tunnel_interfaces` | 種類の対応 (gre / ipip / ipsec_vti / wireguard) |
| B14 | Circuit / Provider Network | ADR-0017 D7 | そのまま |
| B15 | Virtual Machine / Cluster / VM Interface | `implementation: vm`、`attaches_to: <ホスト>`、ADR-0030 | NetBox には vSwitch と仮想の線がない。VM の IF をどこに結ぶか (C2) |

### C. NetBox だけでは作れないもの

| # | mlndl | 状況 | 扱いの候補 |
|---|---|---|---|
| C1 | `layer2.vteps`・`overlay_domains` | NetBox のコアにない | A7 で与える / 書かない |
| C2 | vSwitch の機器と仮想の線 (ADR-0030) | NetBox にない | VM はノードと `attaches_to` だけにし、線は書かない (VLAN の端点は届かない) / A7 で与える |
| C3 | `control_plane` (BGP・OSPF・IS-IS・BFD) | NetBox のコアにない。プラグイン (netbox-bgp など) がある | 最初の版では出さない。プラグインは後の段階 |
| C4 | ES (B6) | 同上 | 同上 |

## 4. 進め方

ADR の 2 パス方式 (Pass A → B → C) に合わせる。成果物はこのディレクトリの下に置く。

| 段階 | 内容 | 担当 | 成果物 | 終わりの条件 |
|---|---|---|---|---|
| **Phase 0** 棚卸し | NetBox 4.x のモデルと mlndl のエンティティの対応表 (§3 B・C を埋める)。ADR-0005 の IF 種別の表の古い所を洗う | ecosystem-reviewer、network-tech-reviewer | `p0-model-map.md` | §3 B の全行に「写せる / 条件つき / 写せない」が付く |
| **Pass A** 草案 | 2 本の ADR の草案。(1) アダプターの契約と言語側の変更 (A1〜A8、`source_refs`)。(2) NetBox → mlndl の写像 (informative。B・C) | 6 エージェント並列 → spec-architect が統合 | `drafts/0031-…`、`drafts/0032-…` | 論点ごとに案と理由がある |
| **Pass B** 試し書きと評価 | NetBox のデータを人の手で変換した YAML を書き、`python -m mlndl validate` を通す。草案を横断で評価 | example-author が試し書き、6 エージェントで評価 | `passb/` (YAML と各担当の評価、`summary.md`) | 書けないもの・言語の不足の一覧 |
| **Pass C** 確定 | 草案を見ずに評価だけから書き直し、ADR を確定。言語の変更があれば mlndl に実装 | 6 エージェント並列 → spec-architect | `0031-…`、`0032-…` (Accepted)、mlndl の変更 | CLAUDE.md・`docs/reference/`・`deferred.md` を直した |
| **実装 1** L1 | Device・Site・Interface・Cable・LAG・VC・Circuit | アダプターのリポジトリ | 変換 + テスト (Pass B の YAML を期待値に) | demo data のサイト 1 つが valid な YAML になる |
| **実装 2** L2 / L3 | VLAN・IF の mode・サブ IF・SVI・IP・VRF・FHRP・トンネル・L2VPN | 同上 | 同上 | ndl-viz で表示できる |
| **実装 3** 補足と制御プレーン | A7 の補足 (VTEP・ES)、プラグインからのセッション | 同上 | 同上 | 範囲は Pass C で決める |

Phase 0 は ADR の議論の前の事実集めなので、6 エージェントでなく 2 つで足りる。
Pass A から先は、CLAUDE.md の運用ルールのとおり 6 エージェントを並列に起動する。

## 5. 言語 (mlndl) の側に波及しうるもの

アダプターは別のリポジトリでも、次は mlndl の ADR と実装が要る。1.0 の前に入れるかを Pass C で決める (1.0 の後は加算なら 1.x で足せる。ADR-0027)。

- `meta.source_refs` (A6)。規範のキーにするなら型と検査
- ADR-0005 D3-1 の IF 種別の表を今の構文に合わせる (informative の直しで、言語の変更ではない)
- `docs/role-vocabulary.md` の NetBox の対応表に `vswitch`・`provider-network` を足すか
- Pass B で見つかる言語の不足 (例: B9 の SVI、B3 の VC の IF の名前)

## 6. 先に確かめたいこと (利用者に)

1. アダプターの置き場所 (A1)。既定の案は別のリポジトリ
2. 対象の NetBox のバージョン (4.x のどれか) と、使っているプラグイン (netbox-bgp など) → **Pass B の P6 で決めた**: 試験は 4.7、4.5・4.6 は動けばよい、それより前は起動時に止める。プラグインは未回答
3. 試験に使える NetBox があるか。なければ公開の demo data を手元の NetBox (docker) に入れて使う

## 7. 進み具合

| 日付 | 段階 | メモ |
|---|---|---|
| 2026-12-09 | 計画 | この文書を作った |
| 2026-12-09 | Phase 0 | [p0-model-map.md](p0-model-map.md)。対象は NetBox 4.7.6。推定なしで決まらないもの 6 つ (SVI・サブ IF のタグ・VTEP・ES・anycast gateway・vSwitch) で A7 が中心の論点に。demo data は FHRP・L2VPN・Tunnel が 0 件 |
| 2026-12-09 | Pass A | 6 エージェント。草案 [draft-0031](passa/draft-0031.md)・[draft-0032](passa/draft-0032.md) (Pass C の後に `drafts/` から移した)、[まとめ](passa/summary.md)。割れた論点 11 は利用者の判断待ち |
| 2026-12-09 | Pass A の決定 | 割れた論点 11 (S1〜S11) を利用者が推奨どおりに決めた。草案 2 本とまとめに記した |
| 2026-12-09 | Pass B | 6 エージェントと試し書き b1〜b7 ([まとめ](passb/summary.md))。S1〜S11 を覆す事実はなし。NetBox の事実で草案を直す所 (サブ IF の `mode`・VC の name は必須・VLAN Group の slug は全体で一意でない・`label` は `name` に写さない)、anycast gateway の判定を狭める条件。割れた論点 P1〜P6 は利用者の判断待ち |
| 2026-12-09 | Pass B の決定 | P1〜P6 を利用者が推奨どおりに決めた。SVI の紐づけ忘れは info に (1.0 の前の validator の変更)、報告の語に `transformed`、VC の改名は `-member<N>`、MLAG を入れた VC は補足で畳まない指定、補足の専用の形は `netbox:` 区画、NetBox は 4.7 を試験 (計画書 §6 の 2 に答えた) |
| 2026-12-09 | Pass C | 6 エージェント ([passc](passc/README.md))。[ADR-0031](../../0031-netbox-adapter-contract.md) (契約) と [ADR-0032](../../0032-netbox-mapping.md) (写像) を Accepted で確定。SVI の紐づけ忘れを info にした (validator と試験)。ADR-0005・0011・0017・0027、CLAUDE.md、`docs/reference/validation.ja.md`、`deferred.md`、style-guide・語彙の文書を直した。NetBox の事実 (速度は Kbps、VC の name は一意でない、Rack と Cluster は slug を持たない など) を原文で確かめた。次は実装 1 (`mlndl-netbox` のリポジトリ) |
| 2026-12-10 | 実装 1 | 別リポジトリ [yone2ks/mlndl-netbox](https://github.com/yone2ks/mlndl-netbox) を作った (L1: Device・Interface・LAG・ケーブル・VC・回線、報告、補足、`extract` / `build`)。試験は IR の見本で行う |
| 2026-12-12 | 実装 1 の確認 | 公開のデモ (NetBox 4.7.7) の構内 4 サイトで取り出しから変換までを通した。trace の応答の形と `/api/status/` に認証が要ることを確かめ、盤 (IF がなく前面 / 背面のポートだけを持つ機器) を書かないようにした。名前のない Device で止まったので、ADR-0031 D7 に `device_names` を足した ([device-names](device-names/README.md))。補足を添えて `mlndl validate --strict` を通り、完了条件を満たした |
