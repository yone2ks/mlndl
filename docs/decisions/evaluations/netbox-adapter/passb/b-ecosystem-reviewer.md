# Pass B 報告: 既存ツールとの整合 (ADR-0031 / ADR-0032 草案)

方法の注記: NetBox のコードは GitHub の raw を WebFetch で取得した。WebFetch は小モデルが要約して返すので、引用は断片で、一語一句の保証はない。「確認」と書いたものは取得した断片で裏が取れたもの、「未確認」は取れなかったものを指す。出典の基点は `raw = https://raw.githubusercontent.com/netbox-community/netbox/main/`。

## 0. 先に結論

S1〜S11 の決定を覆す事実は見つからなかった。ただし次の 5 点は草案の文面を直す必要がある。

1. **D7 (S7)**: 向きは正しいが、`untagged_vlan` は `mode` がないと書けず、保存でも消える。草案はこの前提を書いていない。`mode` が何のときに読むかを決める必要がある (§1-1)。
2. **D8 (S8)**: ループバックの共有 IP (vPC の共有 VTEP や anycast RP) にも `role: anycast` は付く。草案のままだと、ループバックに `anycast_gateway` を付けてしまう (§1-2)。
3. **D6 (S6)**: VC の `name` は必須で、`master` は任意。「VC.name → master.name → 止める」の 2 段目は到達しない。本当の止める条件は別にある (§1-3)。
4. **D5 (S5)**: `VLANGroup.slug` は全体で一意ではない。「Group の slug を優先」だけでは衝突する (§1-4)。
5. **D1 / D2 の NetBox 側の記述に誤りがある**。特に D1 の「Interface の `label` を mlndl の `name` に写す」は ADR-0011 D3 や D2 #10 と矛盾する (§3)。

## 1. 決定が依る NetBox 4.7 の事実

### 1-1. サブ IF の `mode` と `untagged_vlan` (S7)

- `mode` と `untagged_vlan` は `BaseInterface` にあり、`Interface` と `VMInterface` で共通。`mode` は `null=True, blank=True` で、選択肢は `access` / `tagged` / `tagged-all` / `q-in-q` の 4 つ。
  - 出典: `raw`+`netbox/dcim/models/device_components.py`、`raw`+`netbox/dcim/choices.py`
- `Interface.clean()` に `if not self.mode and self.untagged_vlan:` があり、「Interface mode does not support an untagged vlan.」で error になる。`BaseInterface.save()` は `if not self.mode:` で `untagged_vlan = None` に戻す。
  - **つまり `untagged_vlan` を持つ IF には必ず `mode` がある**。
- `InterfaceValidationMixin` は、parent を持てるのが `virtual` 型と `channel_id` 付きの channel 副 IF だけだと検査する。`virtual` や parent 付きの IF に `mode` / `untagged_vlan` を禁じる検査は見つからなかった。サブ IF に `mode` を書くことはできる。
  - 出典: `raw`+`netbox/dcim/models/mixins.py`
- `Interface.clean()` には、`untagged_vlan` が機器の site か global であることの検査がある。
- 4.7 に `type: channel` (`TYPE_CHANNEL = 'channel'`) はある。これは `virtual` と同じ「仮想 IF」の分類の中にある。D2 #21 の記述は正しい。

**S7 への影響**
- 向き (`untagged_vlan.vid` をタグ番号に使う) は成り立つ。ただし `mode` の意味が逆になる。NetBox の `access` は「単一 VLAN の untagged」で、サブ IF のタグ番号とは意味が逆になる。D7 の「現場によって意味が逆」という懸念は事実に基づく。
- 次の 2 点を D7 に足すことを勧める。
  - (a) 読む条件は「`mode` が `access` / `tagged` / `tagged-all` のどれかで、かつ `untagged_vlan` がある」。`q-in-q` は捨てて報告する。
  - (b) NetBox の語彙により忠実なのは `mode: tagged` と `tagged_vlans` が 1 件、の形。(a) と (b) の両方が書かれていて食い違うときは止める。(b) だけのときは、1 件ならその `vid` を使い「推定ではなく値の取り出し」として報告する。
- (b) の形が現場で実際に使われているかは未確認。(b) は S7 の決定を覆すものではなく、読める形を加算する提案。

### 1-2. IPAddress の role と同じ IP の複数 IF (S8)

- `IPAddressRoleChoices` は 8 値: `loopback` / `secondary` / `anycast` / `vip` / `vrrp` / `hsrp` / `glbp` / `carp`。
  - 出典: `raw`+`netbox/ipam/choices.py`
- `IPADDRESS_ROLES_NONUNIQUE` は `anycast` / `vip` / `vrrp` / `hsrp` / `glbp` / `carp` の 6 値 (`raw`+`netbox/ipam/constants.py`)。`secondary` と `loopback` は含まれない。
- 重複の検査は `IPAddress.clean()` だけ (`raw`+`netbox/ipam/models/ip.py`)。DB の一意制約はない。
  - 検査が走るのは「VRF なしかつ `ENFORCE_GLOBAL_UNIQUE`」か「その VRF の `enforce_unique`」のとき。
  - 一致の判定は VRF + ホスト部で、プレフィックス長は見ない。
  - 重複が許されるのは「新しい IP と既存の重複のすべてが NONUNIQUE の role」のとき。
- `ENFORCE_GLOBAL_UNIQUE` の既定は `True` (https://netboxlabs.com/docs/netbox/en/stable/configuration/miscellaneous/)。ただし `False` にすると、role なしでも同じ IP を何本でも付けられる。
- `IPAddress` は GenericForeignKey 1 つで、IF には 1 対 1。「同じ IP が複数の IF」は、同じアドレスの IPAddress 行が複数ある状態を指す。

**D8 への影響**
- 「`role: anycast` かつ同じ IP が複数の IF」の 2 条件は事実と合う。
- **穴 1 (重要)**: anycast のループバックはゲートウェイではない。vPC / anycast VTEP の共有ループバック、anycast RP、anycast DNS に `role: anycast` を付けた IP は、この規則に当たる。その L3 IF に `gateway_redundancy: anycast_gateway` を付けるのは誤り。
  - 対策: 写すのは「SVI か routed の L3 IF (`attaches_to` が `{vlan:}` / `{interface:}` / `{lag:}` / `{subinterface:}`) で、`attaches_to` のない L3 IF は対象外」とする。
  - ループバックに当たった場合は捨てず、「VTEP の共有アドレス候補」として報告する。VTEP は補足 YAML で書くので (D2 #33)、橋渡しになる。
- **穴 2**: 同じ IP の role が `vip` / `vrrp` / `hsrp` などの行は anycast ではない。判定は「すべての行が `anycast`」にする。
- **穴 3**: 同じ IP でプレフィックス長が違う行は、NetBox では重複として受け付けられる。mlndl は anycast gateway の `ip` を CIDR で照合するので、食い違うと検査に当たる。アダプターは「ホスト部で束ね、プレフィックス長の食い違いは止める」と書くとよい。

### 1-3. VirtualChassis (S6)

出典: `raw`+`netbox/dcim/models/devices.py`

| 項目 | 事実 |
|---|---|
| `VirtualChassis.name` | 必須。`CharField(max_length=64)` で blank / null 不可 |
| `VirtualChassis.master` | 任意。`OneToOneField(Device)` で null / blank 可。新規作成時は検査なし |
| `VirtualChassis.domain` | 任意 |
| `Device.vc_position` | フィールドは任意。ただし `Device.clean()` が「VC に入る Device は position が必須」と error にする。`(virtual_chassis, vc_position)` は一意 |
| `Device.vc_priority` | 任意 (max 255) |

- master がない VC はありうる。`master` を設定しなくても VC は作れるので、実データにも出る。
- VC を消すと、各メンバーの `virtual_chassis` / `vc_position` / `vc_priority` が空になる。
- 別メンバーにまたがる LAG は NetBox で認められている。VC の削除や移動を妨げるメッセージ (「cross-chassis LAG」) があることから確かめた。

**D6 への影響**
- 「VC の `name` → master の `name` → 止める」の 1 段目は常に成り立つので、2 段目と「止める」には到達しない。
- 現実の止める条件は別のところにある。master が欠けると `labels.site` と `device_type` と `primary_ip` の取り元が決まらない。草案はこの 3 つの取り元を master にしている。そこで次のように直すことを勧める。
  - ノード id は `VC.name` の slug 化から必ず決める。
  - master がないときは、実際に master の値を使う項目 (`primary_ip` / `labels.site` / `device_type`) を決める段で止める。理由は「VC の master が未設定で、取り元が決まらない」と明示する。
- `vc_position` 未設定で止める検査は、NetBox 自身が防いでいるので防御的な検査にとどまる。残してよいが、実際に当たる場面はほぼない。
- VC の name は、Device の name とは別の名前空間にある。VC name と別 site の Device name が同じ slug になって id が衝突することはありうる (VC name の一意性は今回の取得では未確認)。ADR-0002 D6 の `-N` 規則に乗せて、そのことを書く。
- 別メンバーにまたがる LAG のメンバーは、VC を 1 ノードにするので mlndl の「機器 1 台の LAG」に自然に収まる。アダプターは LAG のメンバーが LAG 自身の Device と別の Device にあってもよいことを前提にして実装する。D2 #12 / D3 に一文足すとよい。

### 1-4. VLAN Group の scope と VLAN の site (S5)

出典: `raw`+`netbox/ipam/models/vlans.py`、`raw`+`netbox/ipam/constants.py`

- `VLANGROUP_SCOPE_TYPES` は 8 種: `region` / `sitegroup` / `site` / `location` / `rackgroup` / `rack` / `clustergroup` / `cluster`。
- `VLANGroup.slug` の一意制約は `(scope_type, scope_id, slug)`。**slug は全体で一意ではない**。別 site の group が両方 `access` という slug を持てる。
- `VLAN.site` は null 可。site と group の整合は、group の scope が `site` か `sitegroup` のときだけ検査される。他の scope では site は検査されない。
- VLAN の一意制約は `(group, vid)` と `(group, name)` (どちらも group が NULL なら効かない)。group なしの VLAN は、同じ `vid` を何件でも持てる。
- `VLAN.role` は `ipam.Role` への FK (利用者が作る role)。QinQ 用の `qinq_role` (`svlan` / `cvlan`) は別にある。

**D5 への影響**
- 優先順位 1 の「`VLANGroup.slug` があればそれ」は、そのままでは別 scope の同名 Group で衝突する。
  - 衝突時の `-2` 採番 (D10) でいちおう救える。しかし `vlan-100-access` と `vlan-100-access-2` が、どちらがどの site かを id から読めない。
  - 対策: Group 付きのときは、Group の scope が site か location 系なら「scope の slug + Group の slug」にする (例: `vlan-100-tokyo-access`)。scope が 1 つに決まらなければ `-N` にする。
- 優先順位 2 の「Group がなく Site スコープなら `Site.slug`」は「Group がなく `VLAN.site` が付いているとき」と読める。Group の scope が site のときは `VLAN.site` も同じ site になる。ただし Group の scope が `location` / `rack` / `cluster` のときは `VLAN.site` が別に付くことがあり、その取り方は未定。「Group を先に見て、なければ `VLAN.site`」と決めるのがよい。
- D2 #14 の「スコープが Location / Rack / Cluster のときも slug」は、種類が足りない (`region` / `sitegroup` / `rackgroup` / `clustergroup` が抜けている) うえに、slug の有無も未確認。Rack と Cluster は `name` しか持たないはずなので、確認が要る。確認するまでは「slug があればそれ、なければ name を ADR-0002 D6 で正規化」と書くのが安全。
- slug の文字種 (§1-5) のため、id に入れる前に正規化 (小文字化と `_` → `-`) が要る。正規化で衝突しうるので、D5 の `-N` に乗せる。

### 1-5. Site の slug (S11)

- `Site.slug` は `models.SlugField(max_length=100, unique=True)`、カスタム validator なし。`name` は `max_length=100, unique=True` (`raw`+`netbox/dcim/models/sites.py`)。
- Django の `SlugField` は既定で `[-a-zA-Z0-9_]` を許す (Django の既定の挙動。今回の取得では原文を見ていない)。**大文字とアンダースコアが入りうる**。mlndl の id 文法 `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` とは合わない。
- `labels` の**値**は自由文字列で、コアは検査しない (CLAUDE.md §10)。値に slug をそのまま入れても安全。検査されるのはキーの書式だけ (warning)。
- ただし `labels.site` の値を id の一部に使うところ (D5 の scope-slug など) では正規化が要る。
- S11 は成り立つが、補足を 1 つ勧める。
  - slug だと表示名 (`Tokyo DC`) が失われる。ndl-viz が `labels.site` を枠の見出しにするので、slug は読みにくくなる。
  - 対策: `meta.netbox` に `sites: {<slug>: <name>}` を持たせる。S3 の `meta.netbox.*` の枠内で収まり、言語の変更は要らない。

### 1-6. REST と GraphQL

- GraphQL: オフセットとカーソル (`start`) の 2 方式。`limit` の上限は `MAX_PAGE_SIZE` (既定 1000)。ケーブルの終端 (`a_terminations`) は取れるが、`connected_endpoints` や経路の記述は文書にない。深さや複雑さの制限の記述もない (https://netboxlabs.com/docs/netbox/en/stable/integrations/graphql-api/)。
- pynetbox は REST 用。README に NetBox 4.7 ↔ pynetbox 7.9.0 の対応表があり、各版は対応する NetBox で試験済みとされる (https://github.com/netbox-community/pynetbox)。
- 判断: REST (pynetbox) 既定は妥当。D3 の記述どおりでよい。
- 実装の勧め (設計の推奨で、性能は未計測):
  - Interface の一覧は `device_id` か `site` で絞って取り、`connected_endpoints` は一覧の応答の値を使う。経路が分岐 (`is_split`) か不完全のときだけ、個別に `trace` する。IF ごとの `trace` は N+1 になる。
  - GraphQL を使うなら、4.3 以降の Strawberry 化で版ごとのフィルターの差が出る。文書は 4.3 以降の差を述べていない。REST より版差の吸収が重い。

## 2. 既存ツールの扱いと、草案との離れ

| ツール・題材 | 扱い | 草案との整合 |
|---|---|---|
| `nb_inventory` (Ansible) | VC は「VC の name をホスト名にし、値は master から取る」。非 master のメンバーは在庫に作らず、IF を master の下に集める (https://raw.githubusercontent.com/netbox-community/ansible_modules/devel/plugins/inventory/nb_inventory.py)。VLAN の記述は見つからなかった | **S6 と同じ流れ (良い一致)**。草案の独自点は IF 名の衝突時の `-fpc<vc_position>` で、nb_inventory は名前の衝突を扱っていない。これは mlndl に必要な独自点 |
| `nrx` | 機器の型は Platform の slug で、`platform_map.yaml` で利用者が上書きする。LAG・VLAN・VC・サブ IF の記述は README にない。4.1 / 4.2 でテストし、古い版は試験しないと明記 (https://github.com/netreplica/nrx) | S2 (名前は設定で渡す) と一致。**NetBox の版は絞って試験し、他は「試験していない」と書く**運用が先例になる |
| NetBox の「VLAN の衝突」の扱い | NetBox 自身は `(group, vid)` の一意だけで、group なしは重複を許す | 草案のスコープ付き id は NetBox のデータ構造に沿っている |
| Nautobot | VLAN は 2.2 から複数 location に紐づけられる (M2M)。一意性の規則は文書に記述なし (https://docs.nautobot.com/projects/core/en/stable/user-guide/core-data-model/ipam/vlan/) | 将来 Nautobot アダプターを作るなら、VLAN の id は「スコープ 1 つ」を前提にできない点に注意 (今回は対象外) |
| netbox-diode | 取り込み専用 | 取り出しには使えない。草案どおり |
| Containerlab / Batfish | NetBox 連携の公式の枠は見つからなかった (Batfish は網羅していない) | 草案との離れはない |

サブ IF のタグ、anycast、補足データについては、NetBox 連携の既存ツールで明示的に扱う例は今回見つけられなかった (網羅の保証はない)。草案の決定は先例がない分野なので、「既存と離れている」ではなく「先例なし」と読むのが正確。

追加で勧めること:
- D4 の範囲指定 (site / tag / tenant / Device id の OR) は、`nb_inventory` の `query_filters` のように、NetBox の API フィルターをそのまま渡す口も許すと整合する (`query_filters` の存在は公知の事柄で、今回の取得では原文を見ていない)。必須ではない。

## 3. D1 / D2 の NetBox 側の記述の誤り・不足

| 箇所 | 草案の記述 | 事実 | 直し方 |
|---|---|---|---|
| D1 `role` の行 | 「CircuitTermination の role」 | **CircuitTermination に `role` はない**。フィールドは `term_side`、`termination` (GFK)、`port_speed`、`upstream_speed`、`xconnect_id`、`pp_info`、`description` (`raw`+`netbox/circuits/models/circuits.py`)。`role` を持つのは TunnelTermination (`peer` / `hub` / `spoke`。今回は取得せず、既存の記述を踏襲) | 行から削除 |
| D1 `role` の行 | IP の role は「`loopback` / `anycast` / `vip` / `secondary` ...」 | 8 値 (§1-2)。「...」の中身は `vrrp` / `hsrp` / `glbp` / `carp` | 8 値を並べる。`vrrp` 等は D2 #28 の FHRPGroup と別系統であることを書く |
| D1 `role` の行 | 「VLAN role (タグの用途)」 | `VLAN.role` は `ipam.Role` への FK (プレフィックスや VLAN の機能の分類)。タグの用途ではない。QinQ の `qinq_role` は `svlan` / `cvlan` で別物 | 「VLAN の機能分類 (`ipam.Role`)」に直す |
| D1 `label` の行 | 「Interface の `label` は mlndl の `name` に写す」 | `Interface.name` が機器上の名前で、`label` は物理的な表示名 (ラベルシール)。ADR-0011 D3 と D2 #10 に反する | **`label` は `name` に写さない**。`description` に足すか、写さず報告にとどめる |
| D1 の `bridge` の行 | `type: bridge` と Interface の `bridge` フィールド | `bridge` フィールド (他の IF を橋渡しの先に指す) は型の制限がなく、物理 IF でも付けられる (Pass A の確認)。D3 に「`bridge` フィールドが付いた IF」の行がない | D3 に 1 行足す: 「`bridge` あり → 写さず報告。bridge 側 (`type: bridge`) は vSwitch の補足で扱う」 |
| D2 #17 | 「NetBox は 4.2.5 から `tagged-all` + `tagged_vlans` 併記を拒否する」 | 今回読んだ `save()` は「既存の IF で `mode != tagged` なら `tagged_vlans` を消す」だけ。拒否のエラーは原文で見つからなかった | 「4.2.5 から拒否」は **未確認** と書き直す。`tagged-all` は `untagged_vlan` を持てる (選択肢の説明は「Untagged VLAN plus all tagged VLANs」)。D3 は「`untagged_vlan` が native になる」点も報告する |
| D2 #14 | VLAN (`vid`, `group`, `site`) | `tenant` と `role` と `qinq_svlan` もある | 「写さないもの」を報告する側に明示する程度。#44 の Q-in-Q の行でカバーできる |
| D2 #36 / D10 | `speed` は Interface のみ | CircuitTermination に `port_speed` / `upstream_speed` がある (単位は Kbps と思われるが未確認)。回線の L1Link の `link_speed` の元にできる | D10 に「Circuit の L1Link は両端の `port_speed` の min を使ってよい」を足す。`xconnect_id` と `pp_info` は `description` に入れる材料 |
| D2 #20 / #21 | `type: bridge` / `type: channel` は捨てて報告 | 型の存在は確認 (`TYPE_BRIDGE` / `TYPE_CHANNEL`)。channel 副 IF は parent を持てる (§1-1) ので、`type: virtual` + parent と混同しないこと | D3 の 2 行は正しい。実装の注意として「parent の有無だけでサブ IF と判定しない。`type` を先に見る」と書く |

D2 #29 / D8 は §1-2 の穴 1〜3 を足す。D2 #8 / D6 は §1-3 の直し。

## 4. アダプター (別リポジトリ `mlndl-netbox`) の依存と版の範囲

提案:
- **コアの依存**: `mlndl` (`>=1.0,<2`。`ndl_version` と同じ約束)、`pyyaml`。変換層 (`transform(ir, supplement)`) は IR の dict だけを入力にするので、**pynetbox を import しない**。
- **取り出し層は extras**: `mlndl-netbox[rest]` で `pynetbox` を入れる。版は pynetbox の対応表に従い、4.7 ↔ 7.9 系 (README の表の最上段)。pynetbox の版を下限だけで縛り、上限は付けない運用は nrx と同じ。
- **NetBox の版**: 「4.7 を試験済みの対象とし、4.5 / 4.6 は IR の吸収が働く範囲で動作を狙う (CI では allow-failure)、それ以外は `/api/status/` の `netbox-version` を見て起動時に止める」とする。nrx の「試験した版だけを明記」と同じ。NetBox のマイナーは年 3〜4 回出るので、全マイナーを約束すると保守が持たない。
- **IR と NetBox の版**: IR の版 (`mlndl-netbox-ir/1`) と NetBox の版を別に管理する (D3 の設計どおり)。互換表 (mlndl-netbox の版 × NetBox の版 × mlndl の版) を README に置くのが pynetbox の先例。
- **試験**: 変換層の試験は NetBox なしの IR のフィクスチャ (JSON) で回す。取り出し層の試験は NetBox の公式 Docker 構成に netbox-demo-data を載せて回す。p0 §9 にあるとおり、demo data には FHRP・L2VPN・Tunnel・tagged VLAN・サブ IF がなく、これらは合成データを足す必要がある。
- **プラグイン版**: D1 のとおり後回しでよい。プラグインにすると netbox-bgp のようにマイナーごとの版出しが要る (Pass A の表)。

## 5. 総合

- 決定 S1〜S11 は NetBox の事実と矛盾せず、向きはそのまま使える。S6 は nb_inventory の流儀 (VC name をホスト名、値は master) と一致していて、既存の慣行から離れていない。
- 草案に反映すべきことは、(1) D7 の `mode` 前提、(2) D8 のループバック除外と全行 `anycast` 条件、(3) D6 の止める条件の付け替え、(4) D5 の Group slug の非一意対策、(5) D1 の `label` / CircuitTermination `role` / VLAN role の記述の誤りの訂正、の 5 点。
- 言語側 (スキーマ・validator) への要求は増えない。すべてアダプターの規則と ADR の文面の直しで収まる。

## 出典

- NetBox のコード (すべて `raw`=https://raw.githubusercontent.com/netbox-community/netbox/main/): `netbox/dcim/models/device_components.py`、`netbox/dcim/models/mixins.py`、`netbox/dcim/models/devices.py`、`netbox/dcim/models/sites.py`、`netbox/dcim/choices.py`、`netbox/ipam/choices.py`、`netbox/ipam/constants.py`、`netbox/ipam/models/ip.py`、`netbox/ipam/models/vlans.py`、`netbox/circuits/models/circuits.py`
- NetBox 設定: https://netboxlabs.com/docs/netbox/en/stable/configuration/miscellaneous/
- GraphQL: https://netboxlabs.com/docs/netbox/en/stable/integrations/graphql-api/
- pynetbox: https://github.com/netbox-community/pynetbox
- nrx: https://github.com/netreplica/nrx
- nb_inventory: https://raw.githubusercontent.com/netbox-community/ansible_modules/devel/plugins/inventory/nb_inventory.py
- Nautobot の VLAN: https://docs.nautobot.com/projects/core/en/stable/user-guide/core-data-model/ipam/vlan/

## 未確認として残るもの

- Rack と Cluster が `slug` を持つか (D5 / D2 #14)
- VC の `name` の一意性
- サブ IF に `mode: tagged` + `tagged_vlans` 1 件を使う現場の実態
- `tagged-all` + `tagged_vlans` を NetBox が拒否する版と場所
- Django の `SlugField` の許す文字は、Django の既定の挙動としての記述で、原文は見ていない
- CircuitTermination の `port_speed` の単位 (Kbps か)
- GraphQL の 4.3 以降のフィルターの差、深さの制限
- `query_filters` の仕様の原文 (nb_inventory のページで確認していない)
