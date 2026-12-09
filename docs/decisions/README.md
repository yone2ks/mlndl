# Architecture Decision Records (ADR)

MLNDL の言語設計に関する設計決定を記録するディレクトリ。

先送りした項目と、それぞれを始めるきっかけは [deferred.md](deferred.md) にまとめている。

最初のリリースは 1.0 とし、今進めている整理が終わってから出す。それまでは 1.0 の範囲内で破壊的な変更を許し、
1.0 をリリースした後は破壊的な変更にメジャーバージョンの更新を必須とする (2026-11-07。[ADR-0010](0010-control-plane-separation.md) の移行の改訂)。

## 運用ルール

### 2パス方式

各ラウンドの設計決定は **Pass A → Pass B → Pass C** の3フェーズで行う:

| フェーズ | 内容 | 成果物 |
|---------|------|--------|
| **Pass A** (初回策定) | 既存設計を踏まえたドラフト作成 | `drafts/NNNN-xxx.md` (Status: Draft) |
| **Pass B** (横断評価) | ドラフト群の横断 critique・アンカー検出 | `evaluations/roundN-evaluation.md` |
| **Pass C** (再設計) | Pass A を棚上げ、評価メモのみを入力に再設計 | `NNNN-xxx.md` (Status: Accepted) |

### ADR の Status

- `Draft` — Pass A のドラフト (`drafts/` に置く)
- `Accepted` — Pass C で確定した最終版 (このディレクトリ直下)
- `Superseded by ADR-XXXX` — 後継 ADR によって置き換えられた
- `Reopened by drafts/NNNNvN-<slug>.md` — 新しい上位 ADR の結果を受けて再評価中。ファイルは原本のまま保持し、再設計ドラフトは `drafts/NNNNvN-<slug>.md` に置く。最終的に本ファイルを書き換えて `Accepted` に戻す (他 ADR からのリンクを保全するためファイル名は変更しない)

### ファイル命名

| 種別 | パス | 例 |
|------|------|----|
| テンプレート | `0000-template.md` | — |
| Pass A ドラフト | `drafts/NNNN-<slug>.md` | `drafts/0001-attaches-to.md` |
| Pass B 評価 | `evaluations/roundN-evaluation.md` | `evaluations/round1-evaluation.md` |
| Pass C 最終版 | `NNNN-<slug>.md` | `0001-attaches-to.md` |

Pass A のドラフトは Pass C 完了後も削除しない（変更履歴として保存）。

---

## ADR 一覧

### ラウンド1: 基礎概念 (2026-05-27)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0001](0001-attaches-to.md) | `attaches_to` の使い分け基準 | **Accepted** | C |
| [0002](0002-id-naming-convention.md) | ID 命名規則 | **Accepted** | C |
| [0003](0003-role-vocabulary.md) | `role` 語彙の確定 | **Accepted** | C2 |
| [0004](0004-implementation-role-matrix.md) | `implementation` × `role` の妥当組み合わせ | **Accepted** | C |
| drafts/0001 | 同上 Pass A ドラフト | Draft (archived) | A |
| drafts/0002 | 同上 Pass A ドラフト | Draft (archived) | A |
| drafts/0003 | 同上 Pass A ドラフト | Draft (archived) | A |
| drafts/0004 | 同上 Pass A ドラフト | Draft (archived) | A |

### ラウンド1.5: スコープ再定義と ADR-0003 再設計 (2026-05-29〜)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0005](0005-mlndl-expressive-scope.md) | mlndl の表現スコープ定義 (2026-10-04 に ADR-0011 で部分改訂) | **Accepted** | C |
| drafts/0005 | 同上 Pass A ドラフト | Draft (archived) | A |
| drafts/0003v2 | `role` 語彙 再設計 (ADR-0003 Reopen) | Draft (archived) | A2 |
| evaluations/round1.5 | ラウンド1.5 横断評価メモ | — | — |

### ラウンド2: リンク端点とメンバーシップ (2026-09-13〜)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0006](0006-endpoints.md) | L1 リンク端点表現 (`endpoints`) | **Accepted** | C |
| [drafts/0007](drafts/0007-vnic-vswitch-bridges.md) | vNIC / vSwitch / bridges | Superseded by [ADR-0030](0030-vswitch-as-node.md) | A |
| [drafts/0008](drafts/0008-cloud-networks-scope-location.md) | クラウドネットワークの表現 (`parent` / `labels` / `location`) | Draft | C |
| [0009](0009-membership-orthogonality.md) | メンバーシップ構成子の直交性 (`attaches_to` / `parent` / `labels`) | **Accepted** | C 相当 |

**ADR-0009 の経緯**: 「箱への所属」の命名を 6 ラウンド × 5 エージェント並列で検討した。
20 語以上が既存ネットワーク用語・プロジェクト内用語と衝突して収束せず、最終的に
**難航の原因が語彙不足ではなく構造の誤り** (階層ネストと多軸分類を 1 構成子で表そうとしていた)
と判明し、2 構成子への分離で決着した。却下語の全リストは ADR-0009 の Alternatives Considered を参照。

### ラウンド3: 制御プレーンの分離 (2026-09-18〜2026-11-01)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0010](0010-control-plane-separation.md) | control plane と data plane の分離 (`control_plane` / `routing_neighbors`) (2026-11-01 実装) | **Accepted** | C |
| [drafts/0010](drafts/0010-control-plane-separation.md) | 同上 Pass A ドラフト (r1〜r4) | Superseded by 0010 | A r4 |
| [evaluations/round3](evaluations/round3-evaluation.md) | ラウンド3 横断評価メモ (Pass B) と Pass C の結果 | — | — |
| [evaluations/adr0010](evaluations/adr0010/README.md) | ADR-0010 実証 YAML | — | — |

「BGP は Layer 的にどこに入るか」という問いから、`layer1/2/3` が OSI 層番号ではなく RFC 8345 のデータプレーン層であること、
BGP 隣接が `layer3.routing_adjacencies` と `protocols.bgp` に二重に書けて fixture が矛盾を含んだまま valid になっていることが判明した。
2026-09-20 に BGP エントリの単位 (D8) を決めないまま中断し、layer3 までを先に確定させた (ラウンド4)。
2026-11-01 に ndl-viz の表示 (1 組に最大 6 本の線) をきっかけに再開し、「線 1 本 = セッション 1 本」を推定なしで描ける形として、
VRF ごとの BGP インスタンス、1 エントリ 1 セッション、セッションの通り道は `update_source` から導く (ADR-0001 の `{link:}` キーは削除)、
underlay / overlay は構文に入れず AF と VRF から導く、に決めた。

### ラウンド4: layer3 データプレーンの確定 (2026-09-20〜2026-10-15)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0011](0011-layer3-data-plane.md) | layer3 データプレーン | **Accepted** | C |
| [0012](0012-subinterfaces.md) | 802.1Q サブインターフェース | **Accepted** | C |
| [0013](0013-vlan-ports-on-lag.md) | VLAN のポート (trunk_ports / access_ports) | **Accepted** | C |
| [drafts/0011](drafts/0011-layer3-data-plane.md) | layer3 データプレーンの確定 | Superseded by 0011 | A r2 |
| [evaluations/adr0011](evaluations/adr0011/README.md) | ADR-0011 実測資料 (試し書き / 矛盾の実例 / 案比較) | — | — |
| [drafts/0012](drafts/0012-subinterfaces.md) | 802.1Q サブインターフェース | Superseded by 0012 | A |
| [evaluations/adr0012](evaluations/adr0012/README.md) | ADR-0012 設計比較 YAML | — | — |
| [drafts/0013](drafts/0013-vlan-ports-on-lag.md) | VLAN の trunk_ports / access_ports から LAG を指す | Superseded by 0013 | A |
| [evaluations/adr0013](evaluations/adr0013/README.md) | ADR-0013 設計比較 YAML | — | — |
| [evaluations/round4](evaluations/round4-evaluation.md) | ラウンド4 横断評価メモ (ADR-0011〜0013 の Pass B) | — | — |
| evaluations/round4/passc/ | Pass C の案比較 YAML (参照キー・`name`・`node`) | — | — |

ADR-0010 を保留した上で、先に L1〜L3 のデータプレーンを確定させる作業。
表現原理 (関係の成立に必要な情報は書き、個別経路は書かない)、スタティックルートのスコープ外化、
SVI 表現の一本化、`fhrp` → `gateway_redundancy`、デュアルスタック (`ip` / `ipv6`)、トンネルを扱う。
Pass C (2026-10-15) で、参照先の種類を `attaches_to` のキーで示す形 (ADR-0001 D8)、`L3Interface.name`、VLAN のポートとサブ IF に `node` を書かない形 (ADR-0005 D6)、表現の「指針」(ADR-0005 D4 補則) を決めた。旧形式は ndl_version 1.x の間だけ warning 付きで受け付けることにしていた (ADR-0025 で error に改めた)。

### ラウンド5: VXLAN の表現 (2026-10-20〜)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0014](0014-vteps.md) | VXLAN のトンネル端点 (VTEP) (2026-10-20 実装。ADR-0025 で Accepted) | **Accepted** | A |
| [evaluations/adr0014](evaluations/adr0014/README.md) | ADR-0014 設計比較 YAML (1 回目の 4 案と、方式中立モデルの 7 構成) | — | — |
| [0015](0015-declarative-references.md) | 参照先をスキーマに宣言する (Ref) (2026-10-21 実装。ADR-0025 で Accepted) | **Accepted** | A |
| [evaluations/declarative-refs](evaluations/declarative-refs/comparison.md) | ADR-0015 試し書き (構文を足す作業の比較) | — | — |

ADR-0011 の「書けないまま残るもの」を優先順に扱う。ADR-0014 で、構文は関係の形で決め、方式名は構文に入れない
という原則を ADR-0005 D4 補則に加えた。
ADR-0015 では、参照先をスキーマに `Ref` で宣言し、参照の存在の検査を汎用化した (ライブラリの実装方針)。

### ラウンド6: サイトと WAN (2026-11-03)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0017](0017-sites-and-wan.md) | サイト・事業者網・回線情報の書き分け (スキーマ・validator は変更なし) | **Accepted** | C |
| [drafts/0017](drafts/0017-sites-and-wan.md) | 同上 Pass A ドラフト (改訂 1) | Superseded by 0017 | A |
| [evaluations/adr0017](evaluations/adr0017/evaluation.md) | 横断評価メモ (Pass B) と Pass C の結果。試し書き S1〜S6b、`passc/` P1〜P4 | — | — |
| evaluations/adr-site-boundary/ | サイトの書き方の比較 (T1〜T3 × 4 案) | — | — |
| evaluations/adr-wan-circuits/ | WAN 回線の書き方の比較 (S1〜S5 × 4 案、`description-only/`) | — | — |

ndl-viz が `link_role: wan` のリンクを除いた連結成分を「サイト」と推定して描いていたことから始まった。
サイトは `labels.site`、2 点間の回線は `L1Link`、事業者網は `role: provider-network` の箱ノード、回線 ID などは `description` に書き、構文は足さない。
広域イーサ越しに自社の機器どうしが張るセッション (事業者網が L2 を透過する場合) は書き切れず、次の ADR で扱う (ADR-0017 D5-2)。

### ラウンド7: 事業者網やトンネルを越えるセッション (2026-11-03)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0018](0018-sessions-across-bridges-and-tunnels.md) | 事業者網やトンネルを越えるセッションの通り道 (2026-11-03 実装) | **Accepted** | C |
| [drafts/0018](drafts/0018-sessions-across-bridges-and-tunnels.md) | 同上 Pass A ドラフト (改訂 1) | Superseded by 0018 | A |
| [evaluations/adr0018](evaluations/adr0018/evaluation.md) | 横断評価メモ (Pass B) と Pass C の結果。試し書き `passa/` Q1〜Q4、`passb/` B1〜B5、`passc/` P1〜P5c | — | — |

ADR-0017 D5-2 の 5 つの問いを受けた。事業者網の中の L2 の転送は `layer2.bridges` (drafts/0007 の先取り。`ports` は箱のポートだけ) に書き、
両端が同じ bridge に届けば通り道は `{bridge:}`。`update_source` と OSPF の `interface` はトンネル IF も指せ、対になるトンネルなら通り道は `{tunnel: [from, to]}`。
OSPF / IS-IS にも通り道を導く (食い違いは 1.x の間 warning、2.0 で error としたが、ADR-0025 で error に繰り上げた)。マルチアクセスの隣接は次の ADR。

### L1 の整理 (2026-11-07)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0020](0020-remove-l1-link-mtu.md) | L1 リンクの `mtu` をなくす (2026-11-07 実装) | **Accepted** | C |
| [evaluations/adr0020](evaluations/adr0020/) | 試し書き (現状 / 削除 / IF に移す) | — | — |
| [0021](0021-link-speed-format.md) | `link_speed` の書式 (2026-11-07 実装) | **Accepted** | C |
| [evaluations/adr0021](evaluations/adr0021/) | 試し書き (単位付き / bps 付き / 整数 / 両受け / K を含む WAN) | — | — |

1.0 のリリース後には直せない、既にあるフィールドの意味から整理した。MTU はケーブルではなくインターフェースの設定なので、L1 リンクから消し、
`link_role` の綴りで決まっていた VXLAN の underlay の MTU 検査もやめた。トンネル IF の `mtu` は残し、インターフェース単位の MTU は先送りした。
`link_speed` は `10G` / `2.5G` / `1.544M` / `64K` / `1.6T` のように `<数値><K|M|G|T>` で書く (10 進のビット毎秒)。書式違反は error、
`1000G` のように同じ値の別の書き方は `1T` を促す warning (表記は書き換えない)。

### L1 の整理: 複数の機器にまたがる冗長 (2026-11-07〜2026-11-08)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0022](0022-diagram-granularity.md) | 記載の粒度 — 構成図に書くものと、装置の設定に任せるもの (2026-11-08 実装) | **Accepted** | C |
| [0023](0023-per-device-lag-and-ethernet-segments.md) | 機器ごとの LAG と `ethernet_segments` (2026-11-08 実装) | **Accepted** | C |
| [evaluations/adr0023](evaluations/adr0023/) | 最終形の記述例 (12 パターン) | — | — |

MLAG と ESI-LAG を最初から 1 つの設計で扱う前提で、L1 の LAG を整理した。最初の案 (MLAG の bond を `type: multi_chassis` にし、ペアの属性をノードに置く) は
MLAG の固定ペアに寄っていたので廃棄した。ユーザーの 2 つの指摘 (構成図に MAC アドレス相当は書かない / MLAG とスタックで LAG の IF の出方が違う) から、
ADR-0005 D4 補則に問い 5 (構成図の粒度) を足して `anycast_mac` をなくし (ADR-0022)、LAG を機器ごとにして、
複数の機器の LAG を相手から 1 本に見せる関係を `layer1.ethernet_segments` に書く形にした (ADR-0023)。ピアリンク・ドメインの番号・ESI の値は書かない。

### L1 の整理: 下流のツールの値 (2026-11-09)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0024](0024-remove-node-overrides.md) | 機器の `overrides` をなくす (2026-11-09 実装) | **Accepted** | C |
| [evaluations/adr0024](evaluations/adr0024/) | 試し書き (`overrides` あり / なし + 下流のツールの設定) | — | — |

機器の `overrides` (`dict[str, Any]`) は、EVE-NG の CPU / RAM を mlndl に書く穴で、CLAUDE.md §8 と ADR-0022 の問い 5 に食い違っていた。なくして、下流のツールが自分の設定で機器の id を引く形にした。ツール向けの汎用の欄は 1.x では足さない。

### 1.0 の前の片付け (2026-11-09)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0025](0025-end-grace-for-old-forms.md) | 1.0 の前に旧形式の猶予 (warning) をやめる (2026-11-09 実装) | **Accepted** | C |

「ndl_version 1.x の間は読み替えて warning」とした旧形式 (L3 IF の `interface`、短縮形 `interface: vlan-N`、`{interface: <LAG 等>}`、
VLAN のポートの `node`、L2VNI の `vtep_source` / `members`) を、移動先を示す error にした。OSPF / IS-IS の通り道の食い違いも BGP と同じ error に繰り上げた。
エクスポーターの旧キー (L3 IF の `interface` / `kind` など、推定の代表アドレス `lo_ip` / `lo_ipv6`) を外し、実装済みの ADR-0014・ADR-0015 を Accepted にした。

### L2VNI と機器ごとの VLAN (2026-11-15〜)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [0026](0026-l2vni-vlans.md) | L2VNI に、機器によって番号の違う VLAN を載せる (`vlans`) (2026-11-15 実装) | **Accepted** | C |
| [drafts/0026](drafts/0026-l2vni-vlans.md) | 同上 Pass A ドラフト (改訂 1) | Superseded by 0026 | A |
| [evaluations/adr0026](evaluations/adr0026/evaluation.md) | 横断評価メモ (Pass B) と Pass C の結果。試し書き `passb/` B1〜B5、`passc/` P1〜P4 | — | — |

EVPN-VXLAN では VLAN の番号は機器の中だけの番号で、機器ごとに別の番号を同じ L2VNI に載せられる。L2VNI の `vlan` が 1 つの VLAN しか指せず、これを書けなかった。
L2VNI の `vlan` を `vlans` (リスト) にし、旧 `vlan` は移動先を示す error、1 台の機器で 1 つの VNI に VLAN は 1 つまで、anycast gateway の一致は VNI 単位、とする案。
Pass B (2026-11-15) で、D3 の定義を L2VNI に入る / 入らない VLAN の 2 段にし、SVI から機器を導くのを L2VNI の中に限り、SVI の VRF の食い違いを error に足した (改訂 1)。
Pass C (2026-11-15) でも参照の向きは 4/5 が案 A で、ユーザーが案 A で確定した。同じ機器での `vlan_id` の重複の検査に SVI も数え、`anycast_gateway` と `vrrp` の混在を warning に足した。

### 1.0 に向けて (2026-11-18〜)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [evaluations/release-1.0](evaluations/release-1.0/inventory.md) | 1.0 に向けた棚卸し (1.0 の前に決めること・やること・後でよいこと) | — | — |
| [0027](0027-compatibility-promise.md) | 互換の約束 — 1.0 の後、1.x で許す変更と 2.0 が要る変更 (2026-11-19 実装) | **Accepted** | C |
| [drafts/0027](drafts/0027-compatibility-promise.md) | 同上 Pass A ドラフト (改訂 1) | Superseded by 0027 | A |
| [evaluations/adr0027](evaluations/adr0027/evaluation.md) | ADR-0027 横断評価メモ (Pass B) と Pass C の結果。試し書き C1〜C6、`passb/` B1〜B6、`passc/` P1〜P4b | — | — |
| [0028](0028-names-and-types.md) | 1.0 の前の名前と型の直し — `lags` / `vxlans`、IS-IS の `level` を下線に、`lacp.mode` の `static` と LAG の直下の `min_links`、空のリスト・既定値・値域 (2026-11-20 実装) | **Accepted** | C |
| [drafts/0028](drafts/0028-names-and-types.md) | 同上 Pass A ドラフト (改訂 1) | Superseded by 0028 | A |
| [evaluations/adr0028](evaluations/adr0028/recommendation.md) | ADR-0028 Pass A の検討と試し書き a1〜a5。Pass B の評価は [evaluation.md](evaluations/adr0028/evaluation.md)、試し書き `passb/` B1〜B6、`passc/` P1〜P3 | — | — |
| [0029](0029-overlay-domains.md) | オーバーレイのドメイン — EVPN Multi-Site のトンネルの範囲を書く (`overlay_domains`。2026-11-26 実装) | **Accepted** | C |
| [evaluations/adr0029](evaluations/adr0029/passa-summary.md) | ADR-0029 Pass A の 5 つの報告とまとめ、試し書き a1〜a3。Pass B は [passb/summary.md](evaluations/adr0029/passb/summary.md) と試し書き b1〜b4、Pass C は [passc/](evaluations/adr0029/passc/README.md) | — | — |
| [0030](0030-vswitch-as-node.md) | vSwitch を L1 の機器として書く (L1 は物理に限らない。2026-12-06 実装) | **Accepted** | C |
| [evaluations/adr0030](evaluations/adr0030/passa-summary.md) | ADR-0030 Pass A のまとめ (5 つのエージェントの評価 3 回)、[Pass A の草案](evaluations/adr0030/passa-draft-0030.md)、試し書き a1〜a4 | — | — |
| [evaluations/adr0030/passb](evaluations/adr0030/passb/summary.md) | ADR-0030 Pass B のまとめ (5 つのエージェントの横断の評価) と試し書き b1〜b8 | — | — |
| [evaluations/adr0030/passc](evaluations/adr0030/passc/README.md) | ADR-0030 Pass C の 5 つの報告と試し書き p1・p2・p3-1〜p3-5 | — | — |

1.0 の後は破壊的な変更にメジャーバージョンの更新が要る、という方針の中身を決める。`ndl_version` を必須にし、YAML より古い mlndl は版の違いを知らせて止まる。
1.x で許すのはキー・値を足す、値域を広げる、検査を緩める、warning を足すこと。既存の YAML を落とす新しい error は 2.0 まで待ち、`--strict` はその版の warning を error にすることだけを約束する。
Pass B (2026-11-18) で、エクスポーターの規範キーの一覧と出力のルートの `meta` (バージョン)、バグの修正の線引き、`ndl_version` の書式と比べ方を足した (改訂 1)。
Pass C (2026-11-18) で確定した。1.0 の前の名前と型の直し (`lags` / `vxlans` / IS-IS の `level_all`、`vteps` と `address_families` の `min_length=1`、既定値の一覧) は ADR-0028 で決める。

ADR-0028 は、1.0 の後は 2.0 が要る名前と型の直しを 1.0 の前に済ませる。id を持つエントリの一覧は複数形 (`lags` / `vxlans`)、列挙の値は下線区切り (IS-IS の `level_1` / `level_2` / `level_all`)。
要素なしでは成り立たないリスト (`vteps` / `address_families` / LAG の `members` / bridge の `ports`) は 1 つ以上を必須に。LACP と BFD のタイマーは既定値をなくし、`lacp.mode` の `on` を `static` に、`min_links` を LAG の直下に移す。
`local_as`・`vni`・BFD・トンネルの `mtu` に値域を置く。Pass C (2026-11-20) で確定した。

ADR-0029 は、EVPN Multi-Site のトンネルの範囲を書くために、オーバーレイのドメイン (中でフルメッシュにトンネルを張る VTEP の集合) を足す。
`layer2.overlay_domains` と VTEP の `overlay_domain:` (任意。書かなければ全 VTEP が 1 つの暗黙のドメイン)。トンネルの対は同じ L2VNI・同じドメインの VTEP どうしで、
2 つのドメインに VTEP を持つ機器を BGW として導く。Pass A は ADR の本文を書かず、5 つのエージェントの報告と試し書きで検討した。Pass C (2026-11-26) で確定した。

ADR-0030 は、「L1 は物理」という制約を外し、L1 を「箱・ポート・2 点を結ぶ線」の層と読み直す (「物理構成図」の語は残し、定義だけ直す)。そのうえで vSwitch をホストに載る L1 の機器として書く。
vSwitch のアップリンクは vmnic の上に載る L1 IF (`attaches_to: {interface:}`)、VM の vNIC と vmk は vSwitch のポートと仮想の線で結ぶ。SR-IOV の VF と macvtap はホストの IF を vmnic に載せる。
スキーマは変えず、検査 5 つ・導出 2 つ・エクスポーターの `attached_interfaces` を足し、推奨語彙に `vswitch` を加える。drafts/0007 を置き換える。Pass C (2026-12-05) で決め、2026-12-06 に実装した。実装のときに D10 (VM の配置はある時点の配置。vMotion を追いかけず、ポートの id にホスト名を入れない規約) を足した。

### NetBox からの連携 (2026-12-09〜)

| ADR | タイトル | Status | Pass |
|-----|---------|--------|------|
| [evaluations/netbox-adapter](evaluations/netbox-adapter/README.md) | 検討の体制と計画。Phase 0 の NetBox 4.7 のモデルの棚卸しは [p0-model-map.md](evaluations/netbox-adapter/p0-model-map.md) | — | — |
| [0031](0031-netbox-adapter-contract.md) | NetBox アダプターの契約 (別リポジトリ・片方向・報告の 5 語・`meta.netbox`・補足 YAML・言語の変更は SVI の紐づけ忘れを info にする 1 件) | **Accepted** | C |
| [0032](0032-netbox-mapping.md) | NetBox → mlndl の写像 (informative。ADR-0005 D3-1 末尾の IF 種別の表を置き換える) | **Accepted** | C |
| [evaluations/netbox-adapter/passa](evaluations/netbox-adapter/passa/summary.md) | Pass A のまとめ、6 つのエージェントの報告、試し書き a1〜a3、Pass A の草案 ([draft-0031](evaluations/netbox-adapter/passa/draft-0031.md)・[draft-0032](evaluations/netbox-adapter/passa/draft-0032.md)) | — | — |
| [evaluations/netbox-adapter/passb](evaluations/netbox-adapter/passb/summary.md) | Pass B のまとめ、6 つのエージェントの報告、試し書き b1〜b7。割れた論点 P1〜P6 は推奨どおりに決定 | — | — |
| [evaluations/netbox-adapter/passc](evaluations/netbox-adapter/passc/README.md) | Pass C の 6 つの報告 (NetBox 4.7 の事実の確認を含む)、統合のときに直した報告の誤り、試し書き p1〜p4 | — | — |

アダプターは別のリポジトリ (`mlndl-netbox`) で、NetBox → mlndl の片方向。mlndl は NetBox を知らない。
NetBox にない情報 (SVI と VLAN・サブ IF のタグ・VTEP・ES・anycast gateway・vSwitch) は推定で埋めず、補足の YAML で与える。
Pass C (2026-12-09) で ADR-0031 (契約・規範) と ADR-0032 (写像・informative) を確定した。言語の変更は SVI の紐づけ忘れを info にする 1 件で、同じ日に実装した。アダプターの実装は `mlndl-netbox` のリポジトリで進める (計画書の実装 1〜3)。
