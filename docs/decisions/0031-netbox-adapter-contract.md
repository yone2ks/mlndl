# ADR-0031: NetBox アダプターの契約

- **Status**: Accepted (2026-12-09 に Pass C で決めた。アダプターの実装は別リポジトリ `mlndl-netbox` で行う。言語に入れる変更は D11 の 1 件で、この ADR と一緒に実装した)。2026-12-12 に D7 へ `device_names` を足した (下の「追記」。言語は変えていない)
- **Date**: 2026-12-09
- **Deciders**: mlndl-spec-architect, mlndl-linguist, mlndl-dsl-designer, network-tech-reviewer, mlndl-example-author, ecosystem-reviewer (NetBox との整合を見るため、`CLAUDE.md` の 5 エージェントに加えて並列で動かした)、ユーザー。ユーザーは Pass A の S1〜S11 と Pass B の P1〜P6 を推奨どおりに決めた。主な決定は次のとおり
  - アダプターは別リポジトリに置く
  - 言語の変更は D11 の 1 件 (SVI の紐づけ忘れを info に下げる) に限る
  - 報告の語に `transformed` を足して 5 語にする
  - VC で同じ名前になった IF は `-member<N>` に改名する
  - MLAG のペアを入れた VC は、補足で指定すれば 1 台に畳まない
  - 補足には `netbox:` 区画の専用の形を設ける
  - 対象の NetBox は 4.7 を試験する
- **Pass**: C。[計画](evaluations/netbox-adapter/README.md)、[Phase 0 の棚卸し](evaluations/netbox-adapter/p0-model-map.md)、[Pass A のまとめ](evaluations/netbox-adapter/passa/summary.md)、[Pass B のまとめ](evaluations/netbox-adapter/passb/summary.md) を入力に書き直した。Pass A の草案は読まず、決定と評価だけを使った。[Pass C の報告と統合の記録](evaluations/netbox-adapter/passc/)
- **Supersedes**: Pass A の草案 ([evaluations/netbox-adapter/passa/draft-0031.md](evaluations/netbox-adapter/passa/draft-0031.md))
- **Amends**: 次の文書を直した。直した文面は「Consequences」の「文書」に挙げる
  - [ADR-0005](0005-mlndl-expressive-scope.md) D3-1 末尾の NetBox の IF 種別の表 (ADR-0032 D3 に置き換え、元の表は履歴として残す)
  - [ADR-0011](0011-layer3-data-plane.md) D3 (VC で改名した IF の名前の読み方) と D11 (SVI の紐づけ忘れを info に)
  - [ADR-0017](0017-sites-and-wan.md) D1 (`labels.site` に NetBox の Site の slug を書く) と D7 (Region / SiteGroup / Location で終わる回線の行)
  - [ADR-0027](0027-compatibility-promise.md) D7 (`meta` の名前空間)
  - `CLAUDE.md`、`docs/reference/validation.ja.md`、`docs/decisions/deferred.md`、`docs/style-guide.ja.md`、`docs/label-vocabulary.md`、`docs/role-vocabulary.md`
- **関連**: ADR-0002 (ID の文法、D6 のアダプターの id の作り方)、ADR-0003 (推奨語彙)、ADR-0005 D3-2 (パッチパネル)、ADR-0009 (`labels`)、ADR-0017 (サイト・事業者網・回線情報)、ADR-0022 (構成図の粒度)、ADR-0023 (LAG と Ethernet Segment)、ADR-0025 (旧形式は読み替えない)、ADR-0027 (互換の約束)、ADR-0030 (vSwitch を L1 の機器にする)、[ADR-0032](0032-netbox-mapping.md) (NetBox → mlndl の写像、informative)

## Context

MLNDL の生態系は「NetBox などのソース → アダプター → mlndl → ndl-viz / eve-lab-builder」と並ぶ。mlndl はその真ん中の中間フォーマットに当たる (`CLAUDE.md` の冒頭)。NetBox からの連携はこれまでの ADR で何度も前提にしてきた。けれども、アダプターをどこに置き、何を約束するかを 1 本の ADR にまとめてはいなかった。今回、それを決める材料が揃った。

- `meta.source_refs` (元のシステムの主キー) は `deferred.md` で「NetBox などからのアダプターを書くときに始める」とされていた (ADR-0002 D6 の 2)。この ADR がそのきっかけに当たる
- ADR-0023 (LAG を機器 1 台にし、ES で束ねる) と ADR-0030 (vSwitch を L1 の機器にする) で、NetBox にない情報の境界がはっきりした。NetBox にないのは、ES・VTEP・anycast gateway・SVI と VLAN の結び付き・サブ IF のタグ・vSwitch と仮想の線
- Phase 0 で NetBox 4.7 のモデルを棚卸しし、推定なしでは決まらないものを 6 件に絞った ([p0-model-map.md](evaluations/netbox-adapter/p0-model-map.md))
- Pass A では、6 エージェントが契約の骨組みで一致した。別リポジトリに置き、片方向に変換し、IR・補足・設定の 3 つを入力にした純粋関数にする
- Pass B では NetBox の原文を確かめ直した。割れた論点 (Pass A の S1〜S11、Pass B の P1〜P6) はユーザーがすべて推奨どおりに決めた

この ADR は、アダプターの**契約**を規範として決める。決めるのは、置き場所・入力・出力・失敗の扱い・報告の語・補足の与え方・冪等性・対象の NetBox のバージョン・言語側に返すもの。NetBox のどのモデルを mlndl の何に写すかの個別の規則は、[ADR-0032](0032-netbox-mapping.md) に informative として分けた。コードの構成や関数名など、実装の細部は `mlndl-netbox` のリポジトリで決める。

## Decision

### D1. アダプターは別リポジトリ・別パッケージで、NetBox → mlndl の片方向

- アダプターは mlndl のコアに入れない。別の pip パッケージ **`mlndl-netbox`** として出す (Python のモジュール名は `mlndl_netbox`、CLI は `mlndl-netbox`)。「mlndl はソースのツールを知らない」(`CLAUDE.md` の冒頭、ADR-0017 D7) の境界をそのまま守る
- 向きは **NetBox → mlndl の片方向**だけ。NetBox に書き戻さない (ADR-0017 D7)。NetBox のプラグイン (NetBox の画面から呼ぶ版) は、`mlndl-netbox` を呼ぶ薄い層として後から足せる
- 依存は `mlndl-netbox` → `mlndl` の向きだけ。`mlndl` のソースに `netbox` や `mlndl_netbox` を持ち込まない

### D2. 入力は IR・補足・設定の 3 つ、変換は純粋関数

アダプターの変換の本体は、次の 3 つを入力に、トポロジーと報告を返す純粋関数とする。

```
transform(ir: NetBoxIR, supplement: Supplement | None, config: AdapterConfig) -> (MLNDLTopology, Report)
```

- **IR (NetBoxIR)**: NetBox から取り出したデータを JSON で表した中間表現。NetBox の API を読む層 (取り出し) と、変換の本体を切り分ける
  - 取り出しは **REST を既定**とする (`pynetbox`)。ページングは `limit` / `offset` を使い、`start=<PK>` の cursor が使える版ではそれを使ってよい。GraphQL と手元の JSON ダンプは、後から足せる口として空けておく
  - **ケーブルの経路は取り出しのときに畳む**。Interface の `connected_endpoints` か `trace` を使い、パッチパネルを越えた端の機器どうしの 1 本を IR に書く。変換の本体では経路を計算しない (ADR-0005 D3-2 と合う)
  - IR のスキーマには **`mlndl-netbox-ir/1`** と版を付ける。フィールドを足すだけなら `/1` のまま、破壊的に変えたら `/2` にする。IR の版は `mlndl-netbox` のパッケージの版と別に動かす
- **補足 (Supplement)**: NetBox にない情報を YAML で与える口 (D7)。なくてもよい
- **設定 (AdapterConfig)**: 範囲の選び方 (D3)、カスタムフィールドやタグの名前 (D8)、報告のどの語で終了コードを立てるか (D5) など

変換の本体には NetBox の API を読むコードを入れない。そうすれば、CI は NetBox を立てずに、IR の JSON を fixture にして変換を試験できる。

### D3. 範囲の選び方と、範囲の外とつながる所

- 設定で **site・tag・tenant・device** を指定し、そのどれかに当たる機器を範囲に入れる (OR)
- **範囲の外の機器とつながるケーブル**: L1 リンクは作らず、`dropped` で報告する (D5)。範囲の中の機器の L1 IF は残す
- 範囲の外の機器は、トポロジーの外の相手として id を作らない。`meta.netbox.source_refs` にも載せない
- **制御プレーンは最初の版では出さない** (D10。BGP などは NetBox のコアになく、プラグインを読まないため)。範囲の外の機器とのセッションをどう書くか (トポロジーの外の相手 `{address, local_as}`、ADR-0010 D7) は、プラグインを読む版で決める
- 回線の終端が Region / SiteGroup / Location のときの写し方は ADR-0032 D2 に置く (ADR-0017 D7 に行を足した)

### D4. 副作用は取り出しとファイルの書き出しに閉じる

- `transform` は副作用を持たない。入力が同じなら、出力の YAML と報告がバイト単位で同じになる (ADR-0002 D6 の 1。並び順は D9)
- 取り出しの層 (REST を呼ぶ・手元の JSON を読む) と、書き出しの層 (YAML と報告を書く) は変換の本体から分ける
- CLI は「NetBox から取り出して IR の JSON を書く」と「IR と補足と設定から YAML を作る」の 2 つのサブコマンドに分け、片方だけでも使えるようにする

### D5. 報告の 5 語

NetBox のデータを mlndl に写した結果を、次の **5 語**で報告する。mlndl の severity (`error` / `warning` / `info`) とは別の集合にする。NetBox のデータに由来する問題と、mlndl の validator の結果を混ぜないため (Pass A S4。Pass B P2 で `transformed` を足した)。

| 語 | 日本語の動詞 | 変換を続けるか | 何に付けるか | 既定で報告に出すか |
|---|---|---|---|---|
| `fatal` | **止める** | 止める (YAML を書かない) | 決まった規則で id を作れない (ADR-0002 D6 の 5)、VC に master がなく master から取る値が決まらない、範囲の中で L2VPN の `identifier` が重複する、Interface と IP の VRF が食い違う、対象外のバージョンの NetBox (D10)、補足どうしで同じ対象に 2 つの値 (D7)、補足が生成したトポロジーにない id を指す (D9)、`device_names` が IR にない Device・NetBox に名前のある Device を指す、その名前から作る id がほかの機器の id と重なる (D7) | 出す |
| `dropped` | **捨てて報告する** | 続ける (その行だけ落とす) | mlndl に書く場所はあるが、条件が揃わず写せなかったもの。範囲の外の機器とつながるケーブル、`tagged-all` の IF、`type: bridge` の IF と `bridge` フィールド、secondary IP、`q-in-q` のサブ IF、mlndl にないトンネルの種類と hub / spoke のトンネル、mlndl にない FHRP の種類 (`glbp` など)、5 条件を満たさない `role: anycast`、経路が分かれる・途切れるケーブル、`device_names` が範囲の外の Device や 1 台に畳む VC のメンバーを指す (D7) | 出す |
| `out_of_scope` | **範囲外として外す** | 続ける | mlndl が意図して書かないもの (ADR-0022 の粒度、言語の範囲の外) と、範囲の選び方 (D3) から外れた機器。MAC アドレス、無線リンク、Interface の `mtu`、VirtualDeviceContext、FHRP の認証、プラグインだけが持つデータ (最初の版では読まない) など | 出さない (件数だけを要約に出す) |
| `transformed` | **書き換えた** | 続ける | 情報を落とさず、推定もせず、NetBox と mlndl の形や綴りの違いを吸収したもの。VC で同じ名前の IF を `-member<vc_position>` に改名した、VLAN の id に接尾辞を付けた、`untagged_vlan` の番号をサブ IF のタグとして読んだ、`role: anycast` を `anycast_gateway` に写した、FHRP の `vrrp2` / `vrrp3` を `vrrp` にした・IPv4 と IPv6 の VIP を別のエントリに分けた、トンネルの `ip-ip` を `ipip` にした、区画名で書いた補足が `netbox:` 区画の値に勝った、名前のない Device に `device_names` の名前を与えた | 出す |
| `inferred` | **推定で埋めた** | 続ける | 公式のフィールドにない値を、名前などから推し量って埋めたもの。**1.0 のアダプターには `inferred` を付ける規則はない**。名前から SVI やタグを推し量らない (ADR-0011 D3・D11)。語は、将来の推定の口のために取っておく | 出さない |

- `transformed` を既定で出すのは、下流の利用者が「NetBox の値と YAML の値が違う」ことに気付けるようにするため (Pass B P2)
- `dropped` と `out_of_scope` の分け目: mlndl に書く場所があるのに写せなかったものは `dropped`、mlndl がもともと書かないものは `out_of_scope`。後者を 1 件ずつ出すと報告が埋もれる
- 報告の 1 件は `{severity, code, source: {model, pk}, target: {entity, id}, message}` の形で、`severity` に 5 語のどれかを書く。`code` は `<領域>.<事象>` (`vc.member-rename`・`vlan.id-suffixed` など)。報告全体に `schema: mlndl-netbox-report/1` と版を付ける。`code` の一覧は `mlndl-netbox` のリポジトリで管理する
- CLI の終了コード: `fatal` が 1 件でもあれば 0 以外。ほかの語では既定で 0 にし、設定でどの語を 0 以外にするかを変えられる。`mlndl validate --strict` は mlndl の warning を error にするだけで、報告の 5 語とは関係しない (ADR-0027 D4)

### D6. `meta.netbox` の名前空間 — `source_refs` と `sites`

NetBox から来た情報の記録は、言語の規範のキーにせず、**`meta.netbox`** の下に書く。`meta` は未知のキーを受け付けるので (ADR-0027 D7)、言語を変えずに書ける。運用が固まれば、1.x で規範のキーに上げられる (加算)。

- **`meta.netbox.source_refs`**: mlndl の id から NetBox のオブジェクトへの対応 (1 対多)。VC を畳んだ L1 ノードは複数の Device に当たる。物理 IF から作った L1 IF と L3 IF は同じ Interface に当たる

  ```yaml
  meta:
    netbox:
      source_refs:
        leaf1:                                  # VC を畳んだ L1 ノード
          - {model: dcim.device, pk: 101}
          - {model: dcim.device, pk: 102}
        leaf1-swp1:                             # L1 IF
          - {model: dcim.interface, pk: 2001}
        leaf1-swp1-l3:                          # 同じ Interface から作った L3 IF
          - {model: dcim.interface, pk: 2001}
        vni-10100:
          - {model: vpn.l2vpn, pk: 7}
  ```

  - 値は `{model, pk}` の一覧。`model` は NetBox の `<app_label>.<model>` (`dcim.device`・`dcim.interface`・`ipam.ipaddress`・`ipam.vlan`・`vpn.l2vpn`・`vpn.tunnel`・`virtualization.virtualmachine` など)
  - NetBox から作ったエントリは、変えなかったものも含めてすべて載せる (書き換えたものだけに絞ると、どれが NetBox から来たかが分からなくなる)。補足で足したエントリの id は載せない (NetBox から来ていないため)
- **`meta.netbox.sites`**: `labels.site` には Site の slug を書く (ADR-0032 D9)。slug では表示名 (`Tokyo DC` など) が消えるので、slug から表示名への対応を残す

  ```yaml
  meta:
    netbox:
      sites:
        osaka-dc: "Osaka DC"
        tokyo-dc: "Tokyo DC"
  ```

- アダプターはこの 2 つを必ずこの形で書く (アダプターの契約)。下流のツールは `meta.netbox` を任意の情報として読み、読まなくてもよい (ADR-0027 D7)

### D7. 補足 YAML — mlndl の区画名で書く口と、`netbox:` 区画

NetBox のコアにない情報は、**補足 YAML** で与える。補足ファイルは mlndl のトポロジーではない (`ndl_version` がなく、`netbox:` を持つ)。mlndl の parser に読ませず、アダプターが読む。

- ファイルの先頭に `supplement_version: "mlndl-netbox-supplement/1"` を書く (IR と同じ考え方の版)
- 1 本のファイルでも、複数のファイルに分けてもよい。分け方と読む順は結果に影響しない (全部を読んでから id ごとに重ねる。D9)
- 補足には 2 つの口がある。片方だけでも、両方でもよい
  1. **mlndl と同じ区画名で書く口**: `layer1` / `layer2` / `layer3` / `control_plane` を補足にも書き、mlndl のエントリとして重ねる。重ね方は**エントリの id ごとの全置換**。同じ id のエントリが NetBox から来たものと補足の両方にあれば、補足のエントリで丸ごと置き換える。NetBox にない新しい id のエントリも足せる (VTEP・ES・vSwitch はこれが本線)
  2. **`netbox:` 区画**: NetBox のオブジェクトに値を足す専用の形。写像の規則に効く値をここに書く

  ```yaml
  supplement_version: "mlndl-netbox-supplement/1"

  # 1. mlndl と同じ区画名 (id ごとの全置換)
  layer1:
    ethernet_segments:
      - {id: es-server1, members: [{lag: lag-leaf1-server1}, {lag: lag-leaf2-server1}]}
  layer2:
    vteps:
      - {id: vtep-leaf1-leaf2, sources: [leaf1-lo, leaf2-lo], address: 10.0.100.12/32}

  # 2. NetBox のオブジェクトに値を足す
  netbox:
    svi_bindings:                 # この Interface は、この VLAN の SVI
      - {target: {model: dcim.interface, pk: 3101}, vlan: vlan-100}
    subinterface_vlan_ids:        # このサブ IF のタグの番号
      - {target: {model: dcim.interface, pk: 4201}, vlan_id: 200}
    vc_unfold:                    # この VC は 1 台に畳まない (VirtualChassis の name)
      - "dc1-mlag-pair"
    device_names:                 # 名前のない Device に名前を与える (NetBox の Device.name と同じ扱い)
      - {target: {model: dcim.device, pk: 106}, name: app-server-1}
  ```

  - `target` は `meta.netbox.source_refs` と同じ `{model, pk}` の形で書く
  - `svi_bindings` の `vlan` は mlndl の VLAN の id (NetBox の VLAN の PK ではない)
  - `subinterface_vlan_ids` は、NetBox からタグの番号が取れない、または取れた番号が意図と違うサブ IF に番号を与える。キーの名前は mlndl の `vlan_id` に合わせ、ADR-0002 で予約した `tag` は使わない
  - `vc_unfold` は、MLAG / vPC / VSX のペアを VirtualChassis に入れている現場のための口 (Pass B P4)。ここに書いた VC はメンバーごとに L1 ノードを作る (ADR-0032 D5)
  - `device_names` は、NetBox で `name` のない Device に名前を与える口 (2026-12-12 の追記)。ADR-0002 D6 の 5 の「利用者に手動マッピングを要求する」の受け皿にあたる。規則は次のとおり
    - `name` は NetBox の Device の `name` と同じ扱いにする。アダプターが ADR-0002 D6 の 4 で正規化して L1 ノードの id を作り、L1 ノードの `name` にも書く。mlndl の id を直接書く欄にはしない (正規化の規則を利用者と二重に持たないため)
    - `target.model` は `dcim.device` だけ。VirtualChassis と VirtualMachine は NetBox で `name` が必須なので要らない。ほかの値は `fatal`
    - NetBox に `name` がある Device を指したら `fatal`。NetBox の名前を上書きしない (上書きを許すと、NetBox を直しても補足が勝ち続ける)。id を変えたいときは NetBox の名前を直す
    - 名前から作る id がほかの機器の id と重なったら `fatal`。NetBox の名前から作る id の衝突は `-N` で解くが (ADR-0002 D6 の 3)、補足の名前は利用者が選んだものなので黙って変えない。補足の名前が NetBox の機器の id を押し出して `-N` を付けさせることもしない
    - IR にない Device を指したら `fatal` (案内に名前のない Device の PK を並べる)。範囲の外か「写さない」印の付いた Device、1 台に畳む VC のメンバーを指したら `dropped` (範囲を変えて同じ補足を使い回せるように止めない)。`vc_unfold` に書いた VC のメンバーには使える
    - 名前を与えたら `transformed` (`device.name-from-supplement`) で報告し、NetBox にも名前を付けるよう案内する。機器は NetBox から来たものなので `meta.netbox.source_refs` に載せる (D6。補足で足したエントリとは違う)
    - 区画名の口は id で指すので、名前のない機器を指せない。名前のない機器は、まず `device_names` で id を作る。id ができたあとは、区画名の口でその id のエントリを全置換できる
- **消す口は 1.0 では入れない**。消したいものは NetBox の側で消すか、「写さない」印のカスタムフィールド (D8) を付ける。JSON Merge Patch の `null` のような書き方は「書いていない」と紛れる
- **優先順位**: 区画名で書いた補足 > `netbox:` 区画の値 > NetBox のデータ。同じ SVI の結び付きを区画名の側 (L3 IF の `attaches_to: {vlan:}`) と `svi_bindings` の両方に書いたら、区画名の側を使い `transformed` で報告する。区画名の口の中で同じ id を 2 回書いた、または `netbox:` 区画の中で同じ `target` に 2 つの値を書いたら `fatal`
- 補足のトップに `supplement:` や `overlay:` のような入れ物のキーは置かない。mlndl と同じ区画名で書けるのが利点なので、入れ子を増やさない (Pass A S1)

### D8. カスタムフィールドとタグの名前は設定で渡す

NetBox の利用者の間に、カスタムフィールドの名前の慣行はない。`mlndl_` のような名前を規約で決めると、既存の運用に押し付けになる (Pass A S2)。名前は決めず、アダプターの設定で利用者が渡す。

- 用途 (どれも任意): 写さない印、`device_type` の上書き、補足の代わりに NetBox の中に置きたい値 (VTEP の共有アドレスなど)
- タグも同じ扱いで、名前を設定で渡す
- 設定の例は `mlndl-netbox` の手引きに置く。mlndl は規範として持たない

### D9. 冪等性と id の安定

ADR-0002 D6 の冪等性を、アダプターの約束として具体にする。

- **並び順**: トポロジーのどの一覧も、エントリの id の辞書順に並べる。`meta.netbox.source_refs` のキーは id の辞書順、各 id の一覧は `model` の辞書順、次に `pk` の昇順。`meta.netbox.sites` のキーは slug の辞書順。CI で「同じ IR から 2 回作った YAML に差がない」ことを試験する。この並び順はアダプターの約束で、下流のツールが並び順に頼ってよいという意味ではない (ADR-0027 D1)
- **id の衝突**: ADR-0002 D6 の 3 のとおり、2 つ目から `-2`・`-3` … を付ける。順は NetBox の PK の昇順。VLAN の id の具体は ADR-0032 D4
- **NetBox のデータが増えると id が変わる**: たとえば 1 つのサイトにしかなかった `vlan-500` は、別のサイトに `vid: 500` の VLAN が足されると `vlan-500-east-dc` に変わる (Pass B の試し書き b1-grown)。補足の参照が、生成したトポロジーにない id を指したら `fatal` で止め、候補 (`vlan-500-east-dc`・`vlan-500-north-dc` など) を案内に並べる。どれに結ぶかをアダプターは推し量らない
- 下流のツールが NetBox のオブジェクトを長く追いかけたいときは、id ではなく `meta.netbox.source_refs` の `{model, pk}` を使う

### D10. 対象の NetBox のバージョン

- **試験する**: NetBox **4.7** (Phase 0 で棚卸しした版)
- **動けばよい**: 4.5・4.6。CI では試すが、失敗を許す。版の違い (ケーブルの経路、FrontPort と RearPort の対応、GraphQL のフィルター) は取り出しの層で吸収し、IR から先には持ち込まない
- **受け付けない**: 4.5 より前。起動のときに `/api/status/` の `netbox-version` を読み、4.5 より前なら `fatal` で止める
- 先の版をすべて約束はしない。試験する版を変えるときは `mlndl-netbox` のリリースノートに書く
- **プラグイン** (`netbox-bgp`・`netbox-routing`・MC-LAG のプラグイン) は**最初の版では読まない** (Pass A・Pass B で一致)。BGP などの制御プレーンは出さない。プラグインを読む版は、要望が出たら `mlndl-netbox` に足す

### D11. 言語に返すもの

アダプターの検討で、mlndl の側を直す候補がいくつか見つかった。**言語の振る舞いを変えるのは L1 の 1 件だけ**にする。ほかは文書の直し、`meta` と今の構文での吸収、別の ADR の候補に分ける。

- **L1 (入れた)**: **SVI の紐づけ忘れの検査を warning から info に下げる**。この検査は、L3 IF の `name` が `vlan` を含むのに `attaches_to` がないときに出る。`name` を根拠にする検査で、ADR-0011 D11「`name` では分類を決めない」と張り合う。また、アダプターの出力では補足で結び付けていない SVI がふつうにあり、warning のままだと `--strict` の CI で落ちる。info なら手書きの利用者への合図は残る。検査を緩める変更なので 1.x でも許されるが (ADR-0027 D2)、1.0 の前に入れた
- **L2 (文書)**: ADR-0027 D7 の `meta` の名前空間の文言を直す。mlndl が規範として足すキーは `meta` の直下に下線区切りの名前で置き、ツールとアダプターは自分の名前の下に置く。アダプターはパッケージ名 (`mlndl-netbox`) ではなく、**ソースのシステムの名前** (`netbox`) を使う。`meta` が未知のキーを受け付けることは変えない
- **L3 (別の ADR の候補)**: L3 IF の secondary IP (`ip_secondary` のようなもの)。1.0 では secondary IP を `dropped` で報告する (ADR-0011 D5 の `ip` は単数)。キャンパス・PE・ファイアウォールでは出るが、EVPN の DC ではほとんど出ない。ADR-0033 の候補として `deferred.md` に送った
- **L4 (別の ADR の候補)**: SVI どうし (と L3 IF 全般) の IP の重複の検査。Pass B の試し書き b4 で、冗長の記述なしに同じ IP を 2 つの SVI に書いても何も出ないことが分かった。severity、VRF をまたぐときの扱い、SVI だけか L3 IF 全般かを、別の ADR で決める。既存の `ip` に 1.x で足せる検査は warning まで (ADR-0027 D3)。ADR-0034 の候補として `deferred.md` に送った
- **L5 (文書)**: ADR-0017 D7 の NetBox の表に、Region / SiteGroup / Location で終わる回線の行を足す (具体は ADR-0032 D2)
- **L6 (文書)**: ADR-0005 D3-1 の末尾の NetBox の IF 種別の表を、ADR-0032 D3 に置き換える。元の表は `layer1.port_channels` と「`name` が `vlan-N` なら SVI」を前提にしていた
- **L7 (文書)**: ADR-0017 D1 と `CLAUDE.md` §11 に、アダプターを通すと `labels.site` には Site の slug が入ることを足す。slug と手書きの名前を混ぜると、同じサイトが別の枠に分かれる
- **L8 (言語に入れない)**: NetBox の Interface の `vrf` と IP の `vrf` の食い違い。mlndl の L3 IF の `vrf` は 1 つなので、mlndl の中では起きない。アダプターが NetBox を読むときに見つけて `fatal` で止める
- **L9 (D7 で決めた)**: 補足の重ね方は、エントリの id ごとの全置換。区画ごとの全置換や部分の上書きはしない
- **L10 (文書)**: `docs/style-guide.ja.md` に、VLAN の id の衝突を避ける付け方を書く (ADR-0032 D4 を根拠にした informative)

### D12. 写像の個別の規則は ADR-0032 に置く

NetBox のモデルを mlndl に写す個別の規則は、この ADR の D5〜D7 を前提に [ADR-0032](0032-netbox-mapping.md) に informative として書く。この ADR からは D の番号で指す。

| ADR-0032 | 扱うこと |
|---|---|
| D1 | NetBox と mlndl で意味のずれる語 (`role`・`label`・`bridge`・`virtual`・`location`・`tag`・`prefix`・`termination`) |
| D2 | 写像の表 (NetBox のモデルとフィールド → mlndl) |
| D3 | IF の分類 (ADR-0005 D3-1 の末尾の表を置き換える) |
| D4 | VLAN の id |
| D5 | Virtual Chassis の畳み方 |
| D6 | サブ IF のタグの番号 |
| D7 | anycast gateway と FHRP |
| D8 | トンネルと L2VPN |
| D9 | サイトとラベル |
| D10 | ケーブルと速度 |
| D11 | 仮想マシン |

## 範囲外 (`deferred.md` に足した)

- プラグイン (`netbox-bgp`・`netbox-routing`・MC-LAG のプラグイン) を入力にすること (D10)
- ブレークアウト (NetBox 4.7 の Interface の `type: channel` など)。1 つの物理ポートを複数の論理 IF に分ける話で、mlndl の L1 IF の粒度を考え直す必要がある
- VirtualDeviceContext (1 台の中の複数の論理機器)。mlndl の「機器 1 台」とずれる
- Q-in-Q。mlndl の `stag_vlan_id` / `ctag_vlan_id` は名前を予約しただけ (`CLAUDE.md` §10)
- mlndl から NetBox への書き戻し (D1 の片方向を覆すので、別の ADR が要る)

## Consequences

### mlndl 本体

- `src/mlndl/validator.py` の SVI の紐づけ忘れを `info` に変えた (D11 L1)。`validate()` の戻り値は変わらず、`validate_all()` では `notes` に入る。`--strict` では落ちない
- `tests/` に、`meta.netbox.source_refs` と `meta.netbox.sites` を持つ valid な fixture を足した (`meta` の未知のキーとして通ることの試験)
- エクスポーターは変えない

### `mlndl-netbox` (別リポジトリ)

- この ADR を規範として読み、IR の版 (D2)、報告の 5 語 (D5)、`meta.netbox` (D6)、補足 YAML (D7)、冪等性 (D9)、バージョンの検査 (D10) を実装する
- 写像は ADR-0032 を参考の規則として読む。実装で規則を変えたら ADR-0032 を直す
- IR の JSON Schema、`AdapterConfig` の型、報告の `code` の一覧、テストの fixture の置き場所は、`mlndl-netbox` のリポジトリで決める

### 下流のツール

- ndl-viz と eve-lab-builder は `meta.netbox` を読まなくてよい (ADR-0027 D7)。ndl-viz がサイトの枠の見出しに表示名を出したいなら、`meta.netbox.sites` を読む対応を足せる
- 補足 YAML は下流のツールが読むものではない。下流のツールはアダプターが出した YAML だけを読む

### 文書

- [ADR-0005](0005-mlndl-expressive-scope.md) D3-1: 末尾の NetBox の IF 種別の表の前に、ADR-0032 D3 に置き換えた注記を置いた。元の表は履歴として残した
- [ADR-0011](0011-layer3-data-plane.md) D3: VC で改名した IF の名前は、畳んだあとの 1 台から見た名前として読む注記を足した。D11: SVI の紐づけ忘れを info に下げた
- [ADR-0017](0017-sites-and-wan.md) D1: アダプター経由では `labels.site` に Site の slug を書くことを足した。D7: Region / SiteGroup / Location で終わる回線の行を足した
- [ADR-0027](0027-compatibility-promise.md) D7: `meta` の名前空間の文言を直した
- `CLAUDE.md`: エコシステムの図、§11 のサイト、バリデーション項目の SVI の行、ADR の一覧
- `docs/reference/validation.ja.md`: SVI の紐づけ忘れを info に
- `docs/decisions/deferred.md`: `source_refs` の行、secondary IP (ADR-0033 の候補)、L3 IF の IP の重複の検査 (ADR-0034 の候補)、この ADR の範囲外
- `docs/style-guide.ja.md`: VLAN の id の衝突を避ける付け方
- `docs/label-vocabulary.md`: `site` の値に slug の但し書き
- `docs/role-vocabulary.md`: NetBox の DeviceRole の slug は `(parent, slug)` で一意になった注記

## Alternatives Considered

### アダプターを mlndl のコアに入れる (`mlndl[netbox]` の extras)

採らない。「mlndl はソースのツールを知らない」の境界が崩れる (D1)。NetBox のモデルが変わるたびに mlndl のリリースが要り、下流のツールが巻き込まれる。別のパッケージなら `mlndl-netbox` だけを動かせる。

### IR を決めず、NetBox の REST の応答を変換の本体に直接渡す

採らない。取り出しと変換を分けないと、NetBox の版の違いが変換の本体に漏れ、CI で NetBox を立てることになる。IR に畳めば、変換の本体は JSON の fixture で試験でき、取り出しの層は版ごとに直せる。

### 補足を `{model, pk}` の専用の形だけで書く (Pass A S1 の A)

採らない。mlndl に慣れた利用者が区画名 (`layer2.vteps` など) で書ける利点がなくなる。VTEP・ES・vSwitch は NetBox にないエントリを足すだけで、NetBox のオブジェクトを指す必要がない。SVI の結び付きとサブ IF のタグは、NetBox の既存の Interface に値を足す作業なので専用の形が合う。両方を 1 つのファイルに書けるようにした (D7)。

### `source_refs` を言語の規範のキーにする (Pass A S3 の A)

採らない。`meta` は未知のキーを受け付けるので、`meta.netbox.source_refs` で書ける (Pass A の試し書き a1 が valid)。規範のキーを増やすと、アダプターを使わない利用者にも影響する。形が固まったら、1.x で規範に上げるかを判断する。

### 報告の語を mlndl の `errors` / `warnings` / `notes` に揃える (Pass A S4 の B)

採らない。NetBox のデータに由来する問題 (経路が途切れたケーブル、mlndl にない FHRP の種類) と、mlndl の validator の結果 (VLAN 番号の重複、通り道の食い違い) は原因が違い、利用者が切り分けられる語がよい。「書き換えた」と「推定で埋めた」は mlndl の severity にない区別でもある。

### 報告を 4 語のままにし、書き換えを `inferred` に含める (Pass B P2)

採らない。VC の改名・VLAN の id の接尾辞・`untagged_vlan` をタグとして読む・`role: anycast` を anycast gateway に写す、の 4 つは情報を落としておらず、推定もしていない。`inferred` に入れると既定で出なくなり、`dropped` に入れると情報が落ちたと読める。5 語目の `transformed` にして既定で出す。

### カスタムフィールドの名前を `mlndl_` で決める (Pass A S2 の A)

採らない。NetBox の利用者に名前の慣行はなく、規約にすると押し付けになる (D8)。

### 補足の重ね方を JSON Merge Patch のような部分の上書きにする

採らない。「書いていない」と「消す」の区別が `null` に頼ることになり、読み手が迷う。エントリの id ごとの全置換なら、補足を読めばそのエントリの最終の形が分かる (D7・D11 L9)。

## Pass C の記録

- Pass A・B で 6 エージェントが契約の骨組みで一致した。割れた論点 (S1〜S11、P1〜P6) はユーザーが推奨どおりに決めた。Pass C は Pass A の草案を見ずに、まとめと試し書き (a1〜a3、b1〜b7) だけから書き直した
- Pass A の草案から変えたこと:
  - 契約と写像を 2 本の ADR に分けた。実装の細部を契約から外した
  - 報告を 5 語にし、日本語の動詞と、既定で出すかどうかを付けた。`dropped` と `out_of_scope` の分け目を書いた。1.0 では `inferred` を付ける規則を持たないとした
  - 補足を「区画名で書く口」と「`netbox:` 区画」に分け、優先順位と止める条件を書いた
  - 言語の振る舞いを変えるのを 1 件に絞った
  - VC の改名を `-member<N>` に、MLAG を入れた VC は自動で見分けず `vc_unfold` で指定する形にした
  - NetBox のバージョンの検査を書いた
- 統合のときに直した各エージェントの報告の誤りは [passc/README.md](evaluations/netbox-adapter/passc/README.md) にまとめた

### 追記 (2026-12-12): D7 の `device_names`

- 公開のデモ (demo.netbox.dev、NetBox 4.7.7) で実装 1 を通したら、名前のない Device が 1 台あり、変換全体が `fatal` で止まった。ユーザーは「補足で名前を与える」を選んだ (ほかの案は「`dropped` にして止めない」「今のまま止める」)
- 6 エージェントで検討した。欄の名前・値を名前にすること・対象を `dcim.device` に限ること・NetBox の名前を上書きしないこと・`source_refs` に載せること・この ADR への追記で足りること・補足の版を `/1` のままにすることで一致した
- 割れたのは 2 点。統合で次のように決めた
  - id の衝突: ecosystem-reviewer は `-N` を付けて `transformed`、ほかは `fatal`。補足の名前は利用者が選んだものなので `fatal` にした
  - 範囲の外の Device を指したとき: ecosystem-reviewer は `out_of_scope`、spec-architect と dsl-designer は `dropped`。書いたのに効かなかったことを利用者に見せるため `dropped` にした
- network-tech-reviewer は、名前のない Device の多くは在庫・台帳用の登録・ブレードのシャーシで、範囲から外すのが筋だと指摘した (Device の `status` での既定の絞り込み、role での除外)。これは範囲の選び方 (D3) の話なので、この追記には入れず `deferred.md` に残した
- 記録と試し書きは [device-names/](evaluations/netbox-adapter/device-names/) にある

## References

- NetBox 4.7 のモデル: [p0-model-map.md](evaluations/netbox-adapter/p0-model-map.md)、Pass C の事実の確認 [c-ecosystem-reviewer.md](evaluations/netbox-adapter/passc/c-ecosystem-reviewer.md)
- Pass A のまとめ: [passa/summary.md](evaluations/netbox-adapter/passa/summary.md) (§3 の S1〜S11)
- Pass B のまとめ: [passb/summary.md](evaluations/netbox-adapter/passb/summary.md) (§2 の 1〜25、§4 の P1〜P6)
- 試し書き: [passa/](evaluations/netbox-adapter/passa/) の a1〜a3、[passb/](evaluations/netbox-adapter/passb/) の b1〜b7、[passc/](evaluations/netbox-adapter/passc/) の p1〜p4
