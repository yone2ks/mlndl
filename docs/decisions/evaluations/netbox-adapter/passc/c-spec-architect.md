# ADR-0031: NetBox アダプターの契約

- **Status**: Accepted (2026-12-09 に Pass C で確定。アダプターの実装は別リポジトリ `mlndl-netbox` に移す。言語側に返す項目は D11 と Amends 詳細に分けて追う)
- **Date**: 2026-12-09
- **Deciders**: mlndl-spec-architect, mlndl-linguist, mlndl-dsl-designer, network-tech-reviewer, mlndl-example-author, ecosystem-reviewer (NetBox との整合を見るために `CLAUDE.md` の 5 エージェントに加えて並列で動かした)、ユーザー (Pass A の S1〜S11 と Pass B の P1〜P6 を推奨どおりに決めた。アダプターは別リポジトリ、言語の変更は D11 に挙げた 1 件 (P1 の SVI 紐づけ忘れを info に下げる) に限る、報告の 5 語に `transformed` を入れる、VC の改名は `-member<N>`、MLAG を入れた VC は補足で畳まない、補足は `netbox:` 区画の専用形、対象 NetBox は 4.7 を試験)
- **Pass**: C ([計画](evaluations/netbox-adapter/README.md)、[Phase 0 の棚卸し](evaluations/netbox-adapter/p0-model-map.md)、[Pass A のまとめ](evaluations/netbox-adapter/passa/summary.md) と [Pass B のまとめ](evaluations/netbox-adapter/passb/summary.md) を入力にゼロから書き直した。Pass A の草案 [drafts/0031](drafts/0031-netbox-adapter-contract.md) は読まず、決定と評価だけを参照した)
- **Supersedes**: なし (Pass A の草案は Superseded by 0031 として `drafts/0031` に残す)
- **Amends**: [ADR-0005](0005-mlndl-expressive-scope.md) D3-1 末尾の IF 種別の表 (今の構文に合わせて書き直す。本文は [ADR-0032](0032-netbox-mapping.md) D3 に移し、ADR-0005 側は D3 を指す 1 行に置き換える)、[ADR-0011](0011-layer3-data-plane.md) D3 (VC で同名の IF を `<name>-member<vc_position>` に改名する運用の注記、「`name` は機器上の名前そのまま」の例外として加筆) と D11 (「名前では分類を決めない」はアダプターにも及ぶことを加筆)、[ADR-0017](0017-sites-and-wan.md) D1 (`labels.site` に NetBox の Site の slug を書く規約を加筆、slug と手書き名を混ぜると同じサイトが別の枠に分かれる注意) と D7 (Region / SiteGroup / Location 終端の行は ADR-0032 D2 の写像の表に出す)、[ADR-0027](0027-compatibility-promise.md) D7 (`meta` の名前空間の文言を「mlndl は `meta` の直下に下線区切りの名前、ツールとアダプターは `meta.<ソースのシステムの名前>` の下」と緩和。`meta` が未知のキーを受け付ける境界は変えない)、`CLAUDE.md` §11 (`labels.site` の値の加筆)・エコシステム内の役割の図 (`mlndl-netbox`)・ADR 一覧・バリデーション項目の SVI の紐づけ忘れの行 (D11 L1 → info)、`docs/reference/validation.ja.md` の同じ行、`docs/decisions/deferred.md` (`source_refs` の行の始めるきっかけを果たした旨、`ip_secondary` と SVI 間 IP 重複を ADR-0033 / 0034 の候補として追加)
- **関連**: ADR-0002 (ID の文法と正規化・一意化、推奨プレフィックス)、ADR-0003 (推奨語彙、`vswitch` / `provider-network`)、ADR-0005 D3-1・D3-2 (IF 種別の表、パッチパネル)、ADR-0009 (`labels`)、ADR-0017 (サイト・事業者網・回線情報)、ADR-0022 (構成図の粒度)、ADR-0023 (LAG と Ethernet Segment)、ADR-0025 (旧形式は読み替えない)、ADR-0027 (互換の約束)、ADR-0030 (vSwitch を L1 の機器にする)、ADR-0032 (NetBox → mlndl の写像、informative)、`docs/decisions/evaluations/netbox-adapter/`

## Context

MLNDL の生態系は「NetBox などのソース → アダプター → mlndl → ndl-viz / eve-lab-builder」の中間フォーマットの立ち位置をとる (`CLAUDE.md` の冒頭)。NetBox からの連携はこれまでの ADR で何度も前提にしてきたが、どこに置き何を契約にするかを 1 本の ADR にまとめていなかった。これを決める材料は次の 3 つが揃った。

- `meta.source_refs` は `deferred.md` に「NetBox などからのアダプターを書くときに始める」と書かれた項目で、本 ADR がそのきっかけに当たる (ADR-0002 D6-2)
- ADR-0030 (vSwitch を L1 の機器にする) と ADR-0023 (LAG を機器 1 台にし ES で束ねる) で、NetBox にない情報 (vSwitch・ES・VTEP・anycast gateway・SVI の結び付き・サブ IF のタグ) をどう与えるかの境界が明確になった
- NetBox 4.7 のモデルを Phase 0 で棚卸しし、推定なしでは決まらないものを 6 件に絞った ([p0-model-map.md](evaluations/netbox-adapter/p0-model-map.md))。Pass A で 6 エージェントが契約の骨組みに一致 (別リポジトリ・片方向・IR + 補足 + 設定の純粋関数)、Pass B で NetBox の原文を再確認し、割れていた 11 + 6 の論点を利用者がすべて推奨どおりに決めた (Pass A § 3 の S1〜S11、Pass B § 4 の P1〜P6)

本 ADR はアダプターの**契約** (置き場所・入力・出力・失敗の扱い・報告の語・補足の与え方・冪等性・対象の NetBox のバージョン・言語側に返すもの) を規範として決める。写像の個別の規則 (B1〜B15・C1〜C4 の表) は [ADR-0032](0032-netbox-mapping.md) に informative として分ける。アダプターの実装の細部 (コード構成・CablePath の畳み込みの関数名・テストの置き場所など) は `mlndl-netbox` のリポジトリを作るときにそちらへ移す。

## Decision

### D1. アダプターは別リポジトリ・別パッケージ、NetBox → mlndl の片方向

- アダプターは mlndl のコアに入れず、別の pip パッケージ **`mlndl-netbox`** として公開する (Python モジュール名 `mlndl_netbox`、CLI は `mlndl-netbox`)。mlndl は NetBox を知らない (`CLAUDE.md` の冒頭、ADR-0017 D7) 境界をそのまま守る
- 向きは **NetBox → mlndl の片方向**だけ。NetBox 側の書き戻しはしない (ADR-0017 D7)。NetBox のプラグイン (NetBox の中から呼ぶ版) は、`mlndl-netbox` を呼ぶ薄い層として後から足せる
- 依存関係は `mlndl-netbox` → `mlndl` の 1 方向。`mlndl` のソースに `netbox` や `mlndl_netbox` の語を入れない

### D2. 入力は IR + 補足 + 設定の 3 つ、変換は純粋関数

アダプターは次の 3 つを入力に、1 つの mlndl トポロジー (YAML か `MLNDLTopology`) を出力する純粋関数とする。

```
transform(ir: NetBoxIR, supplement: Supplement | None, config: AdapterConfig) -> MLNDLTopology
```

- **IR (NetBoxIR)**: NetBox から取り出したデータを JSON で表した**中間表現**。NetBox の API に依存する取り出しの層 (REST / GraphQL / ローカルのダンプ) と、変換の本体を切り分ける
  - 取り出しは **REST を既定**とする (`pynetbox`、ページングは NetBox 4.6 以降の `start=<PK>` の cursor 型を使う)。GraphQL と手元の JSON ダンプは加算の口として空ける
  - **CablePath (`connected_endpoints` / `trace`) は取り出し時に畳み込む**。パッチパネルを越えた端の機器どうしの 1 本を IR に書き、変換の本体では経路の計算をしない (ADR-0005 D3-2 と合う)
  - IR のスキーマは **`mlndl-netbox-ir/1`** と版を付ける。加算 (フィールドを足す) なら `/1` のまま、破壊的な変更で `/2`。IR の版は `mlndl-netbox` パッケージの版と独立に動かす (取り出しの層と変換の層を別のテンポで直せる)
- **補足 (Supplement)**: NetBox にない情報を YAML で与える口 (D7)。省略可
- **設定 (AdapterConfig)**: カスタムフィールド (CF) やタグの名前、CI の失敗の扱い (`--strict` の既定、報告のどの語で終了コードを立てるか)、対象 NetBox のバージョン上書きなど。NetBox 利用者の間に CF 名の慣行はない (Pass A ecosystem、NetBox issue #18796) ため、CF 名は**規約で固定せず**設定で渡す (D8)

変換の本体に NetBox API を読むコードを入れない。CI は NetBox なしで変換の関数だけをテストできる。

### D3. 範囲の選び方と範囲外の端

アダプターの設定で、**site・tag・tenant・device** の **OR** で範囲を絞る (いずれかに一致する機器を入れる。NetBox 4.7 の `Device.site` と `Device.tenant` は FK、tag は多対多)。範囲外との境界は次のように扱う。

- **範囲外の機器につながる Cable**: 相手の機器が範囲外なら、その L1 Link は**捨てて報告** (`dropped`、D5)。相手の L1 IF ごと捨てるかどうかは、相手機器ではなく「範囲内の機器に属する L1 IF を残し、Link だけ捨てる」
- **範囲外の機器への BGP セッション**: 範囲内の 1 端と、範囲外を**トポロジー外の相手** (`to: {address, local_as}`、ADR-0010 D7) として写す
- **広域イーサ越しに範囲内の機器どうしが張るセッション**: ADR-0017 D5-2 と ADR-0018 のとおり、通り道は `{bridge:}` か `{tunnel:}` から導く。Circuit の終端が Region / Location / SiteGroup のときは ADR-0032 D2 で写像の行として出し、終端が Provider Network でないことを **`transformed` で報告する**
- 範囲外の相手 (トポロジー外として書いたもの) の **id は作らない**。`address` と `local_as` だけで書き、`meta.netbox.source_refs` にも載せない

### D4. 変換は純粋関数、副作用は取り出しとファイル書き出しに閉じる

- `transform(ir, supplement, config)` は副作用を持たない。入力が同じなら出力 (YAML) と報告がバイト単位で同じ (ADR-0002 D6-1、D9 の並び順と合わせる)
- 取り出し層 (REST を呼ぶ・ローカルの JSON を読む) とファイル書き出し層 (YAML・報告・`source_refs` を書く) は変換の本体から分ける
- CLI (`mlndl-netbox`) は「取り出し → IR の JSON を書く」「IR + 補足 + 設定から YAML を作る」の 2 つのサブコマンドに分け、片方だけでも使えるようにする。CI では IR の JSON を fixture にして変換の本体をテストする

### D5. 失敗の区分と報告の 5 語

NetBox のデータを mlndl に写すときの結果を、次の **5 語**で報告する。語は mlndl の severity (`error` / `warning` / `info`) と**別の集合**にする。NetBox 由来の問題と mlndl の validator の結果が混ざらないようにするため (Pass A S4、Pass B P2 で `transformed` を追加)。

| 報告の語 | 日本語の動詞 | 変換は続けるか | 対象 | 既定で報告に出すか |
|---|---|---|---|---|
| `fatal` | **止める** | いいえ | ADR-0002 D6-5 (id 衝突の `-N` の上限超・id 正規化できない)、VC.name と master がどちらも取れない、L2VPN.identifier が範囲内で衝突、IF と IP の VRF が食い違う、入力の NetBox が対象外のバージョン (D10)、補足の優先順位の衝突 (D7)、補足が旧 id を指し新 id に解決できない (D9) | 出す |
| `dropped` | **捨てて報告** | はい (その行だけ落とす) | 範囲外機器につながる Cable、`type: bridge` の IF (写し方が決まらない)、`tagged-all` の IF、`ipsec-transport` / `l2tp` / `openvpn` などの mlndl にない Tunnel 種別、`type: channel` (ブレークアウト先送り)、WirelessLink・MACAddress・VLAN Translation、無線 / セルラー / スタック用の IF の型、FHRP の `glbp` / `carp` / `clusterxl` / `other`、CircuitTermination に属さない Provider の切り出し | 出す |
| `out_of_scope` | **範囲外として外す** | はい | 範囲 (site / tag / tenant / device) の OR から外れた機器そのもの、プラグインしか持たないデータ (BGPSession・OSPFInstance など、最初の版では読まない) | **出さない** (件数だけを要約で出す) |
| `transformed` | **書き換えた** | はい | VC で同名 IF を `-member<vc_position>` に改名、VLAN id に `-<scope-slug>` の接尾辞を付けた、`untagged_vlan.vid` をサブ IF のタグとして読んだ、`role: anycast` の IP を `mode: anycast_gateway` に写した、FHRP `vrrp2` / `vrrp3` を `vrrp` に、Tunnel `ip-ip` を `ipip` に綴り変更、CircuitTermination を Region / Location 終端として写した、`labels.site` に Site の slug を入れた | 出す |
| `inferred` | **推定で埋めた** | はい | 補足も `role: anycast` もない SVI を名前の VLAN 番号から推定した (ADR-0011 D3・D11 に反するので**既定で発動しない**。設定で明示的に有効にしたときだけ使う) | **出さない** (発動時のみ) |

- `transformed` は情報を落とさず、推定もしない。公式フィールドの値をそのまま読んだうえで NetBox と mlndl の綴りや形の違いを吸収したものに付ける。既定で出すのは、下流の利用者が「NetBox の生の値と YAML の値が違う」ことに気付けるようにするため (Pass B P2)
- `inferred` は既定で発動しない。既定で有効なのは「補足と公式フィールドの値だけで決める」までで、推定を使うかどうかは**設定で利用者が選ぶ**
- CLI の終了コード: `fatal` が 1 件でもあれば非ゼロ。`dropped` / `transformed` / `inferred` は既定では 0 で終わり、設定で「どの語を非ゼロにするか」を上書きできる (`--strict-on dropped,transformed` のような形)。`mlndl validate --strict` は mlndl 側の warning を error にするだけで、`mlndl-netbox` の報告の 5 語とは独立 (ADR-0027 D4)

### D6. `meta.netbox.*` の名前空間 — `source_refs` と `sites`

NetBox 由来の情報の追跡は、言語の規範キーに昇格させず **`meta.netbox.*`** の名前空間で書く。`meta` は ADR-0027 D7 で未知のキーを受け付けるため、言語の変更は要らない。将来運用が固まれば 1.x の加算で規範キーに昇格できる。

- **`meta.netbox.source_refs`**: mlndl の id を、NetBox のオブジェクトの集合に戻す地図 (1 対多。VC の L1 ノードは複数の Device に、物理 IF から作った L1 IF と L3 IF は同じ Interface にぶら下がる)

  ```yaml
  meta:
    netbox:
      source_refs:
        leaf1:                                  # mlndl のノード id
          - {model: dcim.device, pk: 101}
          - {model: dcim.device, pk: 102}       # 同じ VC の別メンバー
        leaf1-swp1:                             # L1 IF
          - {model: dcim.interface, pk: 2001}
        leaf1-swp1-l3:                          # 同じ Interface から作った L3 IF
          - {model: dcim.interface, pk: 2001}
        bgp-peer-leaf1-spine1:
          - {model: plugins.netbox_bgp.bgpsession, pk: 7}
  ```

  - 値は `{model, pk}` の配列。`model` は NetBox の `app_label.model` 表記 (`dcim.device` / `dcim.interface` / `ipam.ipaddress` / `vpn.l2vpn` / `vpn.tunnel` / `virtualization.virtualmachine` など)。プラグインは `plugins.<app_label>.<model>`
  - 補足が足した mlndl エントリの id は `source_refs` に載せない (NetBox 由来ではない)
  - `meta` の未知のキーは ADR-0027 D7 で許されているが、本 ADR はアダプターが書く形を規範として固める (下流が読める保証を付ける)
- **`meta.netbox.sites`**: slug では表示名 (`Tokyo DC` など) が消えるので、`labels.site` に入れる slug から NetBox の表示名への地図を出す

  ```yaml
  meta:
    netbox:
      sites:
        tokyo-dc: "Tokyo DC"
        osaka-dc: "Osaka DC"
  ```

- 下流は `meta.netbox.*` を**任意の情報**として読む。未知のキーで止まってはならない (ADR-0027 D7)

### D7. 補足 YAML — mlndl の区画名での全置換 + `netbox:` 区画の専用形

NetBox のコアにない情報 (SVI と VLAN の結び付き・サブ IF のタグ・VTEP・ES・anycast gateway・vSwitch と仮想の線) は、**補足 YAML**で与える。

- **ファイル名の規約**: `netbox-supplement.yaml` (1 本) か `netbox-supplement/*.yaml` (複数)。ファイル分けはアダプター側の作法で、合成の結果に影響させない (D9 の冪等性)
- **ndl_version なし**: 補足ファイルは mlndl のトポロジーではない。`mlndl` の parser に直接食わせても valid ではない (`ndl_version` がない・`netbox:` が未知のキー)。アダプターが読む
- 補足は **2 つの口**を併せ持つ。片方だけ、両方、どちらでもよい

  1. **mlndl と同じ区画名で書くもの**: `layer1` / `layer2` / `layer3` / `control_plane` を補足にも置き、mlndl のエントリとしてそのまま重ねる。合成の単位は**エントリの id ごとの全置換**。同じ id のエントリが NetBox 由来と補足の両方にあれば、補足側が丸ごと置き換える (区画ごとの全置換ではない)。補足は NetBox 由来でない新しい id を足せる (VTEP・ES・vSwitch はこれが本線)
  2. **NetBox の対象に値を足す `netbox:` 区画**: 補足ファイルのトップに `netbox:` を置き、その下に専用のキーを並べる。写像の個別規則に効くもの (SVI と VLAN の結び付き、サブ IF のタグ) をここに書く

  ```yaml
  # mlndl と同じ区画名 (全置換の口)
  layer2:
    vteps:
      - id: vtep-leaf1-leaf2
        sources: [leaf1-lo, leaf2-lo]
        address: 10.0.100.12/32
    overlay_domains:
      - {id: od-east, description: East site fabric}
  layer1:
    ethernet_segments:
      - {id: es-server1, members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]}

  # NetBox の対象に値を足す口 (アダプターが読んで写像に使う)
  netbox:
    svi_bindings:
      - {target: {model: dcim.interface, pk: 3101}, vlan: vlan-100}
      - {target: {model: dcim.interface, pk: 3102}, vlan: vlan-100}
    subinterface_vlan_ids:
      - {target: {model: dcim.interface, pk: 4201}, vlan_id: 200}
    vc_unfold:
      - "DC1 Core VC"                    # VirtualChassis.name
  ```

  - `svi_bindings` の値の `vlan:` は mlndl の VLAN の id (NetBox の VLAN の PK ではない)。NetBox の対象は `{model: dcim.interface, pk: <N>}` の形で `meta.netbox.source_refs` と同じ形に合わせる
  - `subinterface_vlan_ids` は、NetBox で「`untagged_vlan` を書いていない」「`q-in-q` などタグ番号を取り出せない」サブ IF に明示でタグ番号を与える口。mlndl の `vlan_id` と同じ語にし、ADR-0002 が予約する `tag` を避ける (linguist)
  - **`vc_unfold`**: NetBox の VirtualChassis に MLAG / VSX / vPC のペアを入れている現場のために、「この VC は 1 台に畳まない」と明示する口 (Pass B P4)。畳まなければメンバー 1 台ごとに L1 ノードを作る。ES の検査 (同じ機器の脚が 2 つ) で止まったときはアダプターの報告に「VC に MLAG のペアを入れていないか」の案内を出す
- **消す手段は 1.0 では入れない**。NetBox 側で消すか、該当の NetBox オブジェクトに「写さない」印を付ける CF (D8) で表す。JSON Merge Patch の `null` は「書かない」と紛れる
- **優先順位**: 「mlndl と同じ区画名で書いた補足」(全置換) > 「`netbox:` 区画で足した情報」 > 「NetBox 由来」。同じ SVI の結び付きを区画名側と `netbox.svi_bindings` の両方に書いたら、区画名側が勝つ (`transformed` で報告)。全置換の口どうし・`netbox:` 区画どうしで同じ対象に 2 回値を与えたときは `fatal` で止める
- トップに `supplement:` / `overlay:` などのキーは**置かない**。mlndl と同じ区画名で書けるのが利点なので、入れ子を増やさない (Pass A S1 = C)

### D8. カスタムフィールド (CF) 名はアダプターの設定で渡す

NetBox 利用者の間に CF 名の慣行はない。`mlndl_` 接頭辞のような名前を規約で固定すると既存の NetBox 運用に押し付けになる (Pass A S2 = B)。本 ADR は CF 名を**固定しない**。

- アダプターの設定 (`AdapterConfig`) で、どの CF をどの用途に使うかを**利用者が指定する**。例: `custom_fields: {anycast_gateway: nb_anycast, vtep_shared_address: nb_vtep_addr, skip: nb_mlndl_skip}`
- 用途の一覧 (すべて任意): VTEP の共有アドレス、ES の id 指定、anycast gateway の明示 (`role: anycast` が付いていない運用)、`skip` (写さない印)、`device_type` の抽象キーの上書き
- タグ (NetBox の Tag) も同じ扱い。アダプターの設定で名前を渡す
- 推奨の既定値は mlndl が規範で持たず、`docs/` の運用の手引き (`mlndl-netbox` のリポジトリ側) に例として置く

### D9. 冪等性 — 同じ入力から同じ YAML・同じ報告がバイト単位で出る

ADR-0002 D6-1 の冪等性を本 ADR に下ろす。

- **並び順**: トポロジーのどの一覧も、エントリの id の辞書順で安定させる。`meta.netbox.source_refs` のキーも id の辞書順、各 id の配列は `{model}` の辞書順 → `{pk}` の昇順。`meta.netbox.sites` のキーも slug の辞書順。CI では「同じ IR から出る YAML を 2 回作って差分なし」を試験する
- **id の `-N` の書式**: ADR-0002 D6 のとおり **`-2` / `-3` …** を「2 つ目から」付ける。優先順は NetBox の PK の昇順。スコープなし VLAN とスコープ付き VLAN が同じ vid で衝突したとき、スコープなしを `vlan-<vid>` のまま残し、スコープ付きの片方にだけ接尾辞を付ける非対称を許す (写像の具体は ADR-0032 D4)
- **NetBox のデータが育つと id は変わる**: 1 つのサイトしかなかった `vlan-500` が、別サイトに `vid: 500` の VLAN が足されると `vlan-500-east-dc` に変わる。利用者が id を手書きの補足から指しているときに、**旧 id に対応する新 id が一意に決まれば `transformed` で続行**、決まらなければ **`fatal` で止める** (「`vlan-500` が指していた VLAN がどれか決まらない。`vlan-500-east-dc` または `vlan-500-west-dc` のどちらかに書き換えること」の案内を出す)
- 補足のファイル分割 (1 本か複数か) は合成の結果に影響しない。複数のファイルを読む順も結果に影響しない (順に重ねるのでなく、全ファイルを読んでからエントリの id ごとに重ねる)
- `meta.netbox.*` の下のキーの順も安定させる (`source_refs` → `sites` → 1.x で足す他のキー、下線区切りの辞書順)

### D10. 対象の NetBox のバージョン

- **試験する**: NetBox **4.7** (2026-11 時点で最新の安定版、Phase 0 の棚卸しの対象)
- **動けばよい**: 4.5・4.6。CI でマトリックスには入れるが、失敗を許す。マイナー差 (GraphQL のフィルター・CablePath・FrontPort と PortMapping) は取り出しの層で吸収し、変換の本体は IR で切り離す
- **動かさない**: 4.5 より前。アダプターの起動時に `/api/status/` の `netbox-version` を見て、**4.5 未満は `fatal` で止める** (「NetBox 4.5 以降を使うこと」の案内を出す)
- NetBox は年に 3〜4 回マイナーを出すため、将来の版を全部は約束しない (`nrx` の方針と同じ)。試験した版が変わるときは `mlndl-netbox` のリリースノートに書く
- プラグイン (`netbox-bgp` / `DanSheps/netbox-routing` / `pv2b/netbox-plugin-mclag`) は **最初の版では読まない** (Pass A と Pass B 一致)。`DanSheps/netbox-routing` は個人のリポジトリで公式でなく、MCLAG プラグインはリリースなし。プラグインを入力にする版は本 ADR の範囲外とし、要望が集まった段階で `mlndl-netbox` の加算として扱う

### D11. 言語側に返すもの

アダプターの検討で見つかった mlndl 側の変更の候補を整理する。**本 ADR で言語に入れる変更は L1 の 1 件だけ**。他は別 ADR の候補として `deferred.md` に送るか、`meta` と既存の構文で吸収する。

- **L1 (入れる)**: **SVI の紐づけ忘れ warning を info に下げる**。現在の validator は L3 IF の `name` が `vlan` を含み `attaches_to` がないときに warning を出し、`--strict` で error になる。これは ADR-0011 D11 の「`name` では分類を決めない」の趣旨と、アダプターが既定で出す「SVI だが補足で結び付けていない」ケースが `--strict` の CI で落ちる問題にぶつかる。**severity を info に下げる** (ADR-0027 D2 の「検査を緩める」で 1.x でも許される変更。1.0 の前に入れる)。手書きの利用者への合図 (`name` が `Vlan100` なのに `attaches_to` を書き忘れた) は残す
- **L2 (入れる、文言だけ)**: ADR-0027 D7 の `meta` の名前空間の文言を「mlndl は `meta` の直下に下線区切りの名前、ツールとアダプターは `meta.<ソースのシステムの名前>` の下」に緩和。アダプターはパッケージ名 (`mlndl-netbox`) ではなく**ソースのシステムの名前** (`netbox`) を使う (linguist の指摘)。`meta` が未知のキーを受け付ける境界は変えない。実装は ADR-0027 本文の加筆として扱い、本 ADR では文面だけ示す
- **L3 (別 ADR の候補)**: `ip_secondary` の 1.x 加算。1.0 では secondary IP は**常に捨てて `transformed` で報告** (ADR-0011 D5 の `ip` は単数)。実データでの出現頻度 (キャンパス・PE・ファイアウォールでは出る、EVPN の DC ではほぼ出ない。Pass B network-tech) を見てから **ADR-0033 の候補**として `deferred.md` に送る
- **L4 (別 ADR の候補)**: SVI 間 (と L3 IF 全般) の IP 重複の検査。Pass B の b4 で「同じ IP を 2 つの SVI に書いて冗長の記述がない」構成に対して何も出ない現状を見つけた。severity (error か warning か)・VRF をまたいだ扱い・SVI だけか L3 IF 全般か、を別 ADR で設計する。**ADR-0034 の候補**として `deferred.md` に送る。ADR-0027 D3 により 1.x で既存の `ip` に足せるのは warning までで、error にするなら 2.0 を待つ
- **L5 (ADR-0032 で吸収)**: ADR-0017 D7 に Region / SiteGroup / Location 終端の CircuitTermination の行を足す。本 ADR の Amends で ADR-0017 D7 を直し、具体は ADR-0032 D2 の写像の表に出す
- **L6 (ADR-0032 で吸収)**: ADR-0005 D3-1 末尾の IF 種別の表を今の構文 (`lags` / `ethernet_segments` / `bridges` / `subinterfaces`) に合わせて書き直す。本文は ADR-0032 D3 に移し、ADR-0005 側は D3 を指す 1 行に置き換える (informative の直しで、言語の変更ではない)
- **L7 (文言、別 PR)**: ADR-0017 D1 と `CLAUDE.md` §11 に `labels.site` の値は NetBox 経由では **slug** を書く規約を加筆 (加算的な緩和)。slug と手書き名を混ぜると同じサイトが別の枠に分かれる注意を併記する
- **L8 (言語に入れない)**: NetBox の Interface の `vrf` と IP の `vrf` が食い違う場合の検査。mlndl のモデル内では L3 IF の `vrf` が 1 つで、この食い違いは mlndl の中では起きない。**アダプターが NetBox を読むときに検査し `fatal` で止める** (D5)。mlndl の validator には足さない
- **L9 (本 ADR の D7 で決着)**: 補足の合成が「部分上書き」か「全置換」か。エントリの id ごとに**全置換**にする。区画ごとの全置換・部分上書き (JSON Merge Patch) は入れない
- **L10 (別 PR)**: `docs/style-guide.ja.md` に VLAN id の衝突回避の規約 (ADR-0032 D4 を根拠に informative) を書き足す

### D12. 写像の個別の規則は ADR-0032 を参照する

NetBox のモデルを mlndl のエンティティにどう写すか (VLAN id の付け方、VC の畳み方、サブ IF のタグの取り出し、anycast gateway の判定、Tunnel の綴り変換など) は、本 ADR の D5 / D6 / D7 の契約を前提に **[ADR-0032](0032-netbox-mapping.md)** に informative として分けて書く。本 ADR はその D の番号だけを指す。

| ADR-0032 の D | 扱う話題 | 本 ADR での関連 |
|---|---|---|
| D1 | NetBox と mlndl の**語の衝突** (`bridge` / `role` / `virtual` / `label` / `location` / `tag` / `prefix` / `termination` / `vlan_id` ほか) | 読み替えの基点 |
| D2 | 写像の表 (NetBox のモデル → mlndl のエンティティの対応) | D3 の範囲の選び方、D5 の `transformed` / `dropped` の対象 |
| D3 | **IF の分類** (NetBox の Interface `type` / `parent` / `lag` / `bridge` / `mode` から mlndl の L1 IF / L3 IF / サブ IF / LAG / SVI / トンネル IF への振り分け)。ADR-0005 D3-1 末尾の表を置き換える | 本 ADR の Amends 対象 |
| D4 | **VLAN の id** の付け方 (`vlan-<vid>`、衝突時に `vlan-<vid>-<scope-slug>`、スコープなしは接尾辞なしを残す非対称) | D9 の冪等性と id が育つことの実例 |
| D5 | **Virtual Chassis** の畳み方 (ノード id は VC.name → master.name の順、同名 IF は `-member<vc_position>` に改名、`vc_unfold` で畳まない指定) | D5 の `transformed`、D7 の `vc_unfold` |
| D6 | **サブ IF のタグ番号**の取り出し (`untagged_vlan.vid` を使う、`q-in-q` は捨てて報告、補足の `subinterface_vlan_ids` で上書き) | D7 の補足、D5 の `transformed` / `dropped` |
| D7 | **anycast gateway と FHRP** (`role: anycast` + 同じ IP が複数 IF ほか 5 条件、FHRP の `vrrp2` / `vrrp3` → `vrrp`、`glbp` / `carp` / `clusterxl` / `other` は捨てる) | D5 の `transformed` / `dropped` |
| D8 | **トンネル**の写像 (`ip-ip` → `ipip`、`ipsec-tunnel` → `ipsec_vti` は条件つき、`ipsec-transport` / `l2tp` / `openvpn` / `pptp` は捨てる、hub-spoke は捨てる) | D5 |
| D9 | **サイトとラベル** (`labels.site` に Site の slug、`meta.netbox.sites` に表示名、Region / SiteGroup / Location 終端の CircuitTermination) | 本 ADR の Amends、D6 の `meta.netbox.sites` |
| D10 | **ケーブルと速度** (CablePath の畳み込みの材料、`link_speed` は両端の IF の `speed` の min、CircuitTermination の `port_speed` の扱い、`description` に盤と回線 ID を書く) | D2 の IR の取り出し |
| D11 | **VM** の写像 (`implementation: vm`、`attaches_to: <ホスト>`、`labels.cluster`、`device` が空の VM はノードと vNIC だけ出す、vmk を見分けるフィールドがないこと) | D3 の範囲、ADR-0030 D10 |

## 範囲外 (deferred.md に足す)

- **プラグイン (netbox-bgp・DanSheps/netbox-routing・pv2b/netbox-plugin-mclag) からの入力**。最初の版では読まない (D10)。きっかけは「`mlndl-netbox` の 1.0 を出し、プラグインの採用が落ち着いてから」
- **ブレークアウト** (NetBox 4.5 の Cable `profile`・4.6 の CableBundle・4.7 の `type: channel`)。1 本の物理ポートを複数の論理 IF に分ける話で、mlndl の L1 IF の粒度を再検討する必要がある
- **VirtualDeviceContext** (1 台の中の複数の論理機器)。mlndl の「機器 1 台」の粒度とずれる
- **Module / ModuleBay / DeviceBay**。IF 名がテンプレートから作られる仕組みで、mlndl の `name` (機器上の名前そのまま、ADR-0011 D3) との折り合いを別に検討する
- **Q-in-Q**。mlndl 側が `stag_vlan_id` / `ctag_vlan_id` を先送りしている (`CLAUDE.md` §10 の予約語)
- **NetBox → mlndl の双方向化** (mlndl から NetBox への書き戻し)。D1 の片方向を覆す話で、別 ADR が要る
- **アダプターの NetBox プラグイン化** (NetBox の中から呼ぶ版)。D1 のとおり後から薄い層として足せる

## Consequences

### mlndl 本体

- `src/mlndl/validator.py` の SVI の紐づけ忘れの severity を `warning` から `info` に変える (D11 L1)。`validate()` の戻り値 (errors のみ) は変わらず、`validate_all()` の `notes` に移る。`--strict` で落ちなくなる
- `docs/reference/validation.ja.md` の SVI の行を同じく info に直す
- `CLAUDE.md` のバリデーション項目の SVI の行の severity を info に、エコシステム内の役割の図に `mlndl-netbox` を書き足し、§11 の `labels.site` の値に「NetBox 経由では slug」の 1 行を足し、ADR 一覧に 0031 と 0032 を加える
- `src/mlndl/exporter/` には変更なし (`meta.netbox.*` は未知のキーとしてすでに読める。ADR-0027 D7)
- `tests/` に `meta.netbox.source_refs` と `meta.netbox.sites` を持つ valid な fixture を 1 本足す (未知のキーとして通ることを試験する)

### `mlndl-netbox` (別リポジトリ)

- 本 ADR を規範として読み、D2 の IR のスキーマ、D5 の報告の 5 語、D6 の `meta.netbox.*`、D7 の補足 YAML、D9 の冪等性、D10 のバージョン検査を実装する
- 写像の個別は ADR-0032 を規範として読む
- 実装の細部 (CablePath の畳み込みの関数名、取り出し層のモジュール構成、`AdapterConfig` の型、テストの fixture の置き場所、`mlndl-netbox-ir/1` の JSON Schema、CLI のサブコマンド名の詳細) は `mlndl-netbox` のリポジトリを作るときにそちらへ移す。本 ADR には書かない

### 下流のツール

- ndl-viz と eve-lab-builder は、`meta.netbox.*` を読まなくてよい (未知のキーを無視して読み進める、ADR-0027 D7)。読みたければ 1.x の加算として対応する
- 補足 YAML は mlndl の parser に直接食わせても valid でない (D7)。ndl-viz と eve-lab-builder はアダプターが出した YAML だけを読み、補足そのものは見ない

### 文書

Amends の節に挙げたとおり:

- **ADR-0005 D3-1 末尾の IF 種別の表**: 本文を ADR-0032 D3 に移し、ADR-0005 側は「IF 種別の対応は ADR-0032 D3 を参照」の 1 行に置き換える。元の表は履歴として残す
- **ADR-0011 D3**: VC での同名 IF の `-member<vc_position>` への改名を「`name` は機器上の名前そのまま」の例外として注記する
- **ADR-0011 D11**: 「名前では分類を決めない」はアダプターにも及ぶ (アダプターも L3 IF の `name` から SVI / ループバックを決めない) を加筆
- **ADR-0017 D1**: `labels.site` に NetBox の Site の slug を書く規約を加筆 (「アダプター経由では NetBox の Site の slug を書く。手書きは id 文法に合わせた短い名前を勧める。同じトポロジーで slug と手書きの名前を混ぜると同じサイトが別の枠に分かれる」) (Pass B §2-22 の linguist の文を採る)
- **ADR-0017 D7**: CircuitTermination の終端が Region / SiteGroup / Location の場合の 1 行を加筆し、具体は ADR-0032 D2 を参照
- **ADR-0027 D7**: `meta` の名前空間の文言を「mlndl は `meta` の直下に下線区切りの名前、ツールとアダプターは `meta.<ソースのシステムの名前>` の下」に緩和
- **`CLAUDE.md`**: §11 (`labels.site` の値)、エコシステム内の役割の図 (`mlndl-netbox` を追加)、ADR 一覧 (0031 / 0032)、バリデーション項目の SVI の行 (info に変更)
- **`docs/reference/validation.ja.md`**: SVI の紐づけ忘れの行を info に
- **`docs/decisions/deferred.md`**: `source_refs` の行に「本 ADR で `meta.netbox.source_refs` として実装した。規範への昇格は 1.x の加算の候補」を書き、`ip_secondary` を ADR-0033 の候補、SVI 間 IP 重複を ADR-0034 の候補として足す
- **`docs/style-guide.ja.md`**: VLAN id の衝突回避の規約 (ADR-0032 D4 を根拠に informative)
- **`docs/role-vocabulary.md`**: NetBox の DeviceRole の `(parent, slug)` の一意性の注記を追加 (ecosystem の指摘)
- **`docs/label-vocabulary.md`**: `site` の値の例に slug の但し書き

## Alternatives Considered

### Pass A S1 (補足 YAML の形) で A (`{model, pk}` の専用スキーマだけ)

採らない。mlndl の運用に慣れた利用者が区画名 (`layer2.vteps` など) で書ける利点を失う。VTEP・ES・vSwitch は NetBox 由来でないエントリを足すだけで、`{model, pk}` の対象を指す必要がない。一方で、SVI の結び付きとサブ IF のタグは NetBox の既存の Interface に値を**足す**作業で、専用の形 (`{model, pk}` の対象) が自然。両方を 1 つの補足ファイルで書けるよう、本 ADR は C の折衷を採った (D7)。

### Pass A S3 (`source_refs` を言語の規範キーに昇格)

採らない。`meta` はすでに未知のキーを受け付けるので、`meta.netbox.source_refs` で書ける (Pass A の試し書き a1-source-refs-option2 が valid)。1.x の間は加算のまま運用し、形が固まったら規範への昇格を別 ADR で判断する。言語の規範キーを増やすと、アダプターを書かない利用者 (手書き・他のソース) にも影響する。

### Pass A S4 (報告の語を mlndl と同じ `errors` / `warnings` / `notes` に揃える)

採らない。NetBox 由来の問題 (CablePath が途切れた、FHRP の `glbp` が mlndl にない) と、mlndl の validator の結果 (`vlan_id` の重複、BGP セッションの通り道の食い違い) は原因が別で、利用者が切り分けられる語がよい。`transformed` と `inferred` は mlndl の severity にはない区別 (書き換えと推定) で、これらを混ぜると下流で扱いが分かれる。

### Pass B P2 (報告の語を 4 語のまま、書き換えは `inferred` に準じる扱い)

採らない。`inferred` は既定で発動しない (推定は ADR-0011 D11 に反するので有効化を利用者に選ばせる)。VC の改名・VLAN id の接尾辞・`untagged_vlan` をタグとして読んだ・`role: anycast` を anycast gateway に写したの 4 つは情報を落としておらず推定もしていない。`dropped` では情報が落ちたと読める。5 語目として `transformed` を足し既定で出す方が、下流で「NetBox の生の値と YAML の値が違う」ことに気付ける。

### Pass B P3 (VC の改名の接尾辞を `-fpc<N>` のまま)

採らない。`fpc` は Junos の語で、StackWise・VSF・Arista のスタックでは機器の上に出ない。ADR-0011 D3 の例外として、どの機器にもない語を埋めるなら中立な語 (`-member<N>`) がよい。NetBox の `vc_position` と合う。発動は同名の IF があったときに限る (Junos・StackWise・VSS・VSF の物理 IF は名前にメンバー番号が入っていて衝突しない)。

### Pass B P4 (MLAG / VSX のペアを VC に入れた現場をメンバー間の直結で自動検出)

採らない。network-tech の指摘のとおり、Junos の Virtual Chassis・StackWise・VSF はメンバーどうしをスタック (VCP) のケーブルで直結するのがふつうで、NetBox にそのケーブルを書く現場もある。この条件では正しい VC が止まる。本 ADR は自動検出を入れず、補足の `vc_unfold` で畳まない指定を利用者に出させる (D7)。ES の検査で止まったときに案内を出す (D7)。

### Pass A S11 (`labels.site` に Site の name を入れる)

採らない。NetBox の Site.name は空白・日本語を含むことがあり、mlndl の id の文法と合わない。slug は id 文法と整合し、ADR-0002 D1 の正規表現と直接重なる。name は `meta.netbox.sites` に出して情報を残す (D6)。ADR-0017 D1 の「サイトの名前そのまま」の趣旨は「冗長な接頭辞を付けない」ことで、name か slug かは未決だった。本 ADR で加筆して解決する。

### A1 (アダプターを mlndl のコアに入れる、`mlndl[netbox]` の extras)

採らない。ADR-0017 D7 の「mlndl はソースのツールを知らない」の境界を保つ (D1)。アダプターが NetBox のモデル変更に追随するたびに mlndl のリリースを切ることになり、下流 (ndl-viz・eve-lab-builder) が巻き込まれる。別パッケージなら `mlndl-netbox` のマイナーを独立に動かせる。

### IR の形を規範化しない (NetBox の REST レスポンスを直接変換の本体に渡す)

採らない。取り出しの層と変換の本体を切り分けないと、NetBox のマイナー差 (4.0 と 4.5 の GraphQL のフィルター、CablePath の計算、4.5 の FrontPort / PortMapping) が変換の本体に漏れ、CI で NetBox を立ち上げることになる。IR に畳み込めば、変換の本体は JSON の fixture でテストでき、取り出しの層は NetBox の版ごとに別に書ける。IR の版 (`mlndl-netbox-ir/1`) は `mlndl-netbox` パッケージの版と独立に動かす。

## Pass C の結果

Pass A・B で 6 エージェントが契約の骨組み (別リポジトリ・片方向・IR + 補足 + 設定の純粋関数・報告の 5 語・補足 YAML の 2 つの口・`meta.netbox.*`) に一致し、割れた論点 11 + 6 を利用者が推奨どおりに決めた。Pass C は Pass A の草案を見ずに、Pass A / B のまとめと試し書き a1〜a3・b1〜b7 の検査結果だけを入力に書き直した。

Pass A の草案と比べて Pass C が変えたこと:

- 契約と写像を 2 本の ADR に明確に分けた (本 ADR は契約、ADR-0032 は写像の個別規則)。実装の細部 (コード構成・関数名) は本 ADR から外し `mlndl-netbox` のリポジトリへ移す
- 報告の 5 語を Pass B P2 の決定 (`transformed` を 5 語目として足す) で確定し、日本語の動詞との対応表 (止める・捨てて報告・範囲外として外す・書き換えた・推定で埋めた) を D5 に付けた。既定で出す語と出さない語を明示した
- 補足 YAML を「mlndl と同じ区画名 (全置換)」と「`netbox:` 区画の専用形」の 2 つの口に明確に分けた (Pass B P5)。優先順位と衝突で止める条件を書いた
- 言語側に返すものを 10 項目 (L1〜L10) に整理し、言語に入れる変更を**本 ADR での 1 件** (L1 = SVI の紐づけ忘れを info に) に限った。他は別 ADR の候補 (ADR-0033・0034)、既存 ADR の Amends、`meta` と既存構文で吸収、のいずれかに分けた
- ADR-0017 D1 の `labels.site` の slug 加筆の文面を、「既存の文の趣旨の読み替え」ではなく「新しい規約として足す」書き方に変えた (Pass B §2-22)
- NetBox のバージョン検査を D10 に明示し、`/api/status/` の読みと 4.5 未満で `fatal` を規範として書いた (Pass B P6)
- VC の改名の接尾辞を `-member<N>` に (Pass B P3)、MLAG を入れた VC は自動検出せず補足の `vc_unfold` に明示 (Pass B P4) を D7 に書いた

## References

- MLNDL 原案 (NAIST, 2011) のうち supporting 関係の継承は `attaches_to` に (ADR-0001)。本 ADR は参照先の記録として `meta.netbox.source_refs` を追加する
- RFC 8345 (supporting-node / supporting-termination-point の元概念)。`meta.netbox.source_refs` は RFC 8345 の supporting-node を NetBox のオブジェクトに拡張したもの
- NetBox 4.7 のモデル: 具体のフィールドと制約は [p0-model-map.md](evaluations/netbox-adapter/p0-model-map.md) の「出典」の節に集約
- Pass A のまとめ: [evaluations/netbox-adapter/passa/summary.md](evaluations/netbox-adapter/passa/summary.md) (§3 の S1〜S11、§4 の L1〜L10)
- Pass B のまとめ: [evaluations/netbox-adapter/passb/summary.md](evaluations/netbox-adapter/passb/summary.md) (§2 の 1〜25、§3 の報告の誤り、§4 の P1〜P6)
- 試し書き: [evaluations/netbox-adapter/passa/](evaluations/netbox-adapter/passa/) a1〜a3、[evaluations/netbox-adapter/passb/](evaluations/netbox-adapter/passb/) b1〜b7

---

## 書いた判断で迷った所

- **ADR-0005 D3-1 の表の扱い**。Pass A / B は「ADR-0032 D3 で差し替え」と決めていたが、ADR-0005 本文に「ADR-0032 D3 を参照」の 1 行だけ残すのか、置き換えつつ元の表を履歴として残すのかが揺れた。本文を移動させて ADR-0005 側に 1 行の参照を残す書き方 (ADR-0030 が ADR-0005 D1 (a) の表を直したやり方に近い) に揃えた。元の表は履歴として残す。
- **`meta.netbox.*` の下のキーの順の規範化の強さ**。D9 で辞書順を規範にしたが、ADR-0027 D1-2 は「値の書式や並び順までは約束しない」としている。アダプターの冪等性 (ADR-0002 D6-1) を保つための内部規則で、下流のツールが並び順に依存してよいと読まれないよう「アダプターの契約」としての規範に限る書き方にした。迷いが残る点なので、`mlndl-netbox` の実装で下流からのフィードバックを見て加算で緩めるか決める。
- **L4 (SVI 間 IP 重複) を本 ADR で決めてしまうか、ADR-0034 に送るか**。severity・対象 (SVI だけか L3 IF 全般か)・VRF をまたいだ扱いが未決で、ADR-0027 D3 により 1.x では warning が上限になる。本 ADR の範囲を膨らませるより、別 ADR で設計判断を別に扱う方が整合するため候補として `deferred.md` に送った。
- **D11 L2 の ADR-0027 D7 加筆の実装位置**。本 ADR は「文言だけ」に留め、実装 (ADR-0027 本文の書き換え) は Amends の節に挙げた。別 PR で ADR-0027 本文を直すことになるが、D11 L2 を「本 ADR で入れる」に含めるかどうかで迷った。SVI の severity 変更 (L1) は mlndl のコードに触る変更なので「入れる」に残し、L2 は文面の加筆だけなので同じ「入れる」の中で軽い扱いにする書き方に落ち着いた。
- **「推定で埋めない」と「`inferred` の有効化スイッチを残す」の両立**。D5 の表で `inferred` は既定で発動しないと書き、ADR-0011 D3・D11 との整合を取った。ただし利用者が明示的に有効化できる口を残した (将来的な推定モードの余地)。「言語は推定で埋めない、アダプターの設定で推定を使うかは利用者が選べる」の 2 段構えにしたが、ADR-0011 D11 の趣旨と微妙に衝突する余地がある。本 ADR では「既定では使わず、設定で有効化したときだけ使い、使ったら必ず `inferred` で報告する」の線を守り、推定を規範的に使うモードは別 ADR に送る前提にした。
