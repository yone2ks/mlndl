# エコシステム整合 Pass A 報告 (NetBox 連携)

方法の注記: WebFetch は取得ページを小モデルが要約して返す。表の「原文」は要約を通した断片で、一語一句の保証はない。設計の根拠にする行 (特に 1-3 と 1-1) は、ADR に書く前に原文を GitHub で開いて 1 回見直すこと。ほかに検索ツールはなく、GitHub の検索ページ・Issue 一覧を取得して調べたので、「見つからなかった」は網羅の保証にならない。

raw = https://raw.githubusercontent.com/netbox-community/netbox/main/

## 1. p0 §11 の未確認の確認

| # | 項目 | 結果 | 原文 (短く) | 出典 |
|---|---|---|---|---|
| 1 | `InterfaceValidationMixin` | `parent` を持てるのは `type == virtual` か、`channel_id` を持つ channel 副 IF (4.7 の ブレークアウト) だけ。**`bridge` には型の制限がない** (自分自身は不可)。`bridge` と `lag` は「同じ機器か同じ VC」が条件。`lag` に「LAG 型であること」の検査は見当たらない (virtual 型が lag を持つのは不可、自分自身も不可)。`VIRTUAL_IFACE_TYPES` は virtual / lag / bridge の 3 つ | `if self.parent_id and self.type != InterfaceTypeChoices.TYPE_VIRTUAL:` → channel_id がなければ error / `# An interface cannot be bridged to itself` / `if self.type == InterfaceTypeChoices.TYPE_VIRTUAL and self.lag is not None:` | raw`netbox/dcim/models/mixins.py`、raw`netbox/dcim/models/device_components.py` (`Interface.clean`)、raw`netbox/dcim/constants.py` |
| 2 | L2VPNTermination の対象の型 | **モデル・シリアライザーは型を制限しない** (GFK、`limit_choices_to` なし、API は `ContentType.objects.all()`)。**フォームだけ**が VLAN / Interface / VMInterface の 1 つに制限。`vpn/constants.py` に `L2VPN_ASSIGNMENT_MODELS` (interface / vlan / vminterface) があるが、使われる場所は未確認。同じ対象は 1 つの L2VPN にしか載らない (UniqueConstraint)。P2P 型は終端が 2 つまで。`identifier` は一意でない | `assigned_object_type = models.ForeignKey(to='contenttypes.ContentType', ...)` (制限なし) / フォーム: `'A termination must specify an interface or VLAN.'` / `fields=('assigned_object_type', 'assigned_object_id')` | raw`netbox/vpn/models/l2vpn.py`、raw`netbox/vpn/forms/model_forms.py`、raw`netbox/vpn/constants.py`、raw`netbox/vpn/api/serializers_/l2vpn.py` |
| 2' | TunnelTermination の対象の型 | モデルに `limit_choices_to` なし。フォームは既定で Interface、Tunnel の `type` が VM のときだけ VMInterface。`clean()` に型の検査なし。同じ対象は 1 つのトンネルにしか載らない | `constraints = (UniqueConstraint(fields=('termination_type', 'termination_id'), ... "An object may be terminated to only one tunnel at a time."` | raw`netbox/vpn/models/tunnels.py`、raw`netbox/vpn/forms/model_forms.py` |
| 3 | DeviceRole の slug の一意性 | **slug は全体で一意ではなく `(parent, slug)` で一意** (4.3 以降)。`nulls_distinct=False` なので、親なしの役割どうしでは slug が一意。つまり**親の違う子は同じ slug を持てる** (例: 2 つの親の下の `leaf`)。「文書とコードの食い違い」は、文書が "unique URL-friendly identifier" とだけ書くためで、実際は親ごと。Platform も `(manufacturer, slug)` で一意 (manufacturer は任意、同じく `nulls_distinct=False`)。Platform の `parent` は `NestedLtreeGroupModel` 由来で、あることは**確定しきれず** (基底クラスの定義を読めていない) | `fields=('parent', 'slug'), nulls_distinct=False, violation_error_message=_("A device role with this slug already exists.")` / Platform: `fields=('manufacturer', 'slug')` | raw`netbox/dcim/models/devices.py`、https://netboxlabs.com/docs/netbox/en/stable/models/dcim/devicerole/ |
| 4 | VC のメンバーの IF へのケーブル | **VC 固有の制限は `Cable.clean` / `CableTermination.clean` にない**。メンバーの Device ごとの IF に普通にケーブルが付く。制限は IF の型 (virtual / LAG / bridge / 無線 / channel にはケーブル不可) と、provider network につながる回線の終端にはケーブル不可。VC を 1 台にまとめると IF 名はメンバー間で重複しうる (NetBox は Device ごとの名前で一意) | `"Cables cannot be terminated directly to a channel subinterface..."` / `"Circuit terminations attached to a provider network may not be cabled."` / `if self.virtual_chassis and self.vc_position is None:` | raw`netbox/dcim/models/cables.py`、raw`netbox/dcim/models/devices.py` |
| 5 | `connected_endpoints` が CircuitTermination を越えたとき | `destinations` は **経路が完全 (`is_complete`) なときだけ** `path_objects[-1]` を返し、不完全・分岐 (`is_split`) は `[]`。回線が **ProviderNetwork で終わると `is_complete = True`**。このとき終点は ProviderNetwork になる。REST の `connected_endpoints` はその終点のシリアライザー (ProviderNetwork 用) で出し、`connected_endpoints_type` は `circuits.providernetwork`。`connected_endpoints_reachable` は `is_complete and is_active`。**`is_active` は `destinations` の条件に入っていない**ので、ケーブルの状態が connected でなくても終点は返る。Site などの CircuitTermination は終点が相手側の Interface | `if not self.is_complete: return []` / `# Circuit terminates to a ProviderNetwork ... is_complete = True` / `return path.is_complete and path.is_active` | raw`netbox/dcim/models/cables.py` (`CablePath`)、raw`netbox/dcim/api/serializers_/base.py` |
| 6 | VNI を L2VPN の `identifier` に入れる運用 | 文書上の `identifier` は "optional numeric identifier. This can be used to track a pseudowire ID, for example." で VNI とは書いていない。`type` に VXLAN / VXLAN-EVPN がある。**一般的かどうかは未確認**。VNI 専用のフィールドを求める Issue (VRF に VNI を足す #20964、VLAN を EVPN-VXLAN の L2VPN に付ける #10183) は、どれも「closed (revisions needed / pending closure)」で採用されていない。VNI の置き場が公式にないことの傍証にはなる | `identifier = models.BigIntegerField(..., null=True, blank=True)` (一意制約なし) | https://raw.githubusercontent.com/netbox-community/netbox/main/docs/models/vpn/l2vpn.md 、https://github.com/netbox-community/netbox/issues?q=is%3Aissue+VTEP+OR+VXLAN |
| 7 | `DanSheps/netbox-routing` は公式か | **公式ではない。個人 (`DanSheps` のユーザー) のリポジトリ**。README は「NetBox 4.7+」と書く。`COMPATABILITY.md` は 0.5.x が 4.6.x・4.7.x。プラグインの版と NetBox の対応は不規則 (0.3.1 は 4.3〜4.4、0.5.x は 4.6〜4.7)。BGP / OSPF / EIGRP / IS-IS / BFD プロファイル / スタティックを扱う (EIGRP も) | `A plugin for tracking all kinds of routing information.` | https://github.com/DanSheps/netbox-routing 、raw 同リポジトリの `COMPATABILITY.md` |
| 10 | Export Template / Data Source / netbox-diode | **Export Template は使えるが向かない**: 1 つのオブジェクト型に 1 つ (`queryset` がその型)、Jinja2、`GET /api/dcim/...?export=<名前>` で出力。関連オブジェクトは属性でたどれる (`device.primary_ip...`) が、**ケーブルの経路 (trace) の記述は文書にない**。**Data Source は逆向き** (git などから NetBox へ取り込む)。**Diode も取り込み専用** (読み出しの機能の記述なし)。GraphQL は `connected_endpoints` / 経路の記述が文書にない (ケーブルの終端は取れる)。深さの制限・版ごとのフィルターの変化の記述も文書にはなく、p0 §7 の元の確認は未了 | `Each export template is associated with a certain type of object.` / Diode: `data ingestion service for NetBox` / Data Source: データは `synchronized locally ... as data files` | https://netboxlabs.com/docs/netbox/en/stable/customization/export-templates/ 、https://github.com/netboxlabs/diode 、https://netboxlabs.com/docs/netbox/en/stable/integrations/synchronized-data/ 、https://netboxlabs.com/docs/netbox/en/stable/integrations/graphql-api/ |

p0 §11 の 8 (demo data の件数) と 9 (プラグイン不在) は依頼の範囲外で未着手。9 は今回の調べでも VXLAN / EVPN 専用のプラグインは見つからなかった (`topic/netbox-plugin` の一覧の 1 ページ目のみ。MLAG は下表の `netbox-plugin-mclag` がある。p0 の「MLAG のプラグインは見つからなかった」は訂正が要る)。

## 2. NetBox にない情報を利用者・既存ツールはどう扱っているか

| 道具・慣行 | 情報 | 扱い方 | 出典 | 判定 |
|---|---|---|---|---|
| NetBox Issue #18796 (MLAG の文書化) | MLAG / vPC / EVPN multihoming | コアには入らず、stale で自動 close。維持者 (jeremystretch) は「MLAG は VC ではない」と認めつつ **タグかカスタムフィールドを勧めた**。回避策は VC (管理 IP を別にする)、機器の「MLAG Peer」フィールド (不採用)。LAG をまたぐ関係は **カスタムフィールドでは IF の型で絞れない**と指摘 | https://github.com/netbox-community/netbox/issues/18796 | 慣行は割れている。標準はない |
| `pv2b/netbox-plugin-mclag` | MLAG | 「Multi-Chassis Domain」と「MC-LAG」の 2 モデル。NetBox 4.2 向けと書き、リリースなし、24 star | https://github.com/pv2b/netbox-plugin-mclag | 実在するが保守が細い。アダプターの標準の入力にはできない |
| NetBox Discussions | vPC / MLAG | 「Modeling vPC ... + FEX」(2026-07)、「Mapping of MLAG across devices」(2021, 22 comments) など、**未解決のスレッドが並ぶ** | https://github.com/netbox-community/netbox/discussions?discussions_q=MLAG+OR+vPC+OR+VTEP | 利用者ごとの流儀。規約を作る余地 |
| NetBox Issue #20512 | VXLAN の終端 (VTEP) | 「VXLAN を Interface でなく Device に終端したい」(HPE Comware の VSI)。応答なしで投稿者が close。**VTEP という語は出てこない** | https://github.com/netbox-community/netbox/issues/20512 | VTEP の置き場は NetBox にない |
| NetBox Issue #18994 / #14102 (VARP を IP の role に) | anycast gateway | 要望は 2 回出て close (状態の理由は未確認)。**現行の IP `role` の `anycast` が唯一の手がかり** (p0 B11)。Nautobot は `Anycast` が既定の role で、**1 つの IP を複数の IF に付けられる** (M2M) | https://github.com/netbox-community/netbox/issues?q=is%3Aissue+VTEP+OR+VXLAN 、https://docs.nautobot.com/projects/core/en/stable/user-guide/core-data-model/ipam/ipaddress/ | anycast は「IP の role + 同一 IP を複数 IF」が現実解。mlndl の「anycast gateway 群で ip が一致」と相性がよい |
| Nautobot の IF | VLAN / parent / LAG / mode | tagged / untagged VLAN、`parent_interface`、LAG の入れ子、802.1Q mode は NetBox と同じ系統。bridge と VRF の割り当ては文書に記述なし。**SVI と VLAN の結び付き・VTEP の専用モデルはこのページには出てこない** | https://docs.nautobot.com/projects/core/en/stable/user-guide/core-data-model/dcim/interface/ | Nautobot でも SVI・VTEP は第一級ではない (確認は 1 ページ) |
| `netreplica/nrx` | トポロジーの書き出し | 後述 3 の表。Containerlab / CML / NVIDIA Air / Graphite / D2 / CYJS を **Jinja2 テンプレート**で出す。機器の選択は `--site` / `--tags`、**NetBox の Platform の `slug` でノードの型を選び `platform_map.yaml` で上書き**、Interface のタグでリンクを絞る。ケーブルの経路は Cable Tracing API でパッチパネル・回線を越える。LAG・VLAN・IP の扱いは文書に記述なし。「Ethernet だけ」「early phase」 | https://github.com/netreplica/nrx | **最も近い先行例**。「機器の型は Platform の slug、設定の写像は利用者の YAML」は mlndl の `device_type` / 下流ツールの写像と同じ形 |
| `netbox-topology-views` | 図 | ケーブルから線を描く。パッチパネル越しは端と端だけ表示。**座標をカスタムフィールド (`coordinates`) に持っていたが非推奨にして専用モデルへ移した**。機器の画像は DeviceRole の slug で引く。VLAN / L3 は扱わない | https://github.com/netbox-community/netbox-topology-views | 「描画のための情報を NetBox のカスタムフィールドに入れる」は結局モデルに昇格した、という前例 |
| `ansible netbox.netbox.nb_inventory` | 在庫 | `custom_fields` は host var の辞書、`config_context: true` で host var に追加、`group_by` は site / role / tag / cluster など (**カスタムフィールドは group_by にない**)、`virtual_chassis_name` で VC の名前を在庫の名前にし値は master から取る、`interfaces: true` で IF と IP を取る。**ケーブル・トポロジーは取らない**。VLAN は文書に記述なし | https://docs.ansible.com/ansible/latest/collections/netbox/netbox/nb_inventory_inventory.html | NetBox → 別形式の「標準の道具」でも、カスタムフィールドは「付随の属性を運ぶ」役目。構造 (トポロジー) には使っていない |
| `nornir_netbox` | 在庫 | URL が 404 で**未確認** | — | 未確認 |
| Containerlab | NetBox 連携 | 公式の community のページには NetBox 連携のツールの一覧なし (NetBox Labs の実験で使われた記述のみ)。nrx が事実上の連携 | https://containerlab.dev/community/#netbox | 未確認ではないが「公式の連携は無い」止まり |
| Batfish | NetBox 連携 | NetBox から Batfish のスナップショットを作る道具は**見つからなかった** (Batfish の入力は機器の設定ファイル。トポロジーは設定から導く) | GitHub 検索のみ | 未確認 (網羅していない) |
| Nautobot Golden Config | 設定生成 | GraphQL で機器ごとのデータ構造を取り、Jinja で設定を作る (config context やカスタムフィールドの使い方は文書では不明) | https://github.com/nautobot/nautobot-app-golden-config | 「GraphQL で必要な形に取る」は A3 の取り出しの層の参考 |

要約: VTEP・ES・anycast gateway・SVI・vSwitch は、NetBox の利用者の間に**共通の入れ方がない**。維持者の推奨は「タグかカスタムフィールド」だが、カスタムフィールド名は利用者ごとに違う。したがって、mlndl 側で「規約の名前」を決めるなら、既存の慣行に合わせる余地はなく、設定で名前を渡せる形にする方が現実的。

## 3. A1 (置き場所) の比較材料

| 形 | 例 | 保守の負担 (NetBox の版) | 長所 | 短所 |
|---|---|---|---|---|
| 独立の CLI / ライブラリ (REST・GraphQL) | `nrx` (4.1・4.2 でテスト、古い版は未テストと明記)、nb_inventory | **NetBox のマイナーごとの版出しは不要**だが、REST / GraphQL の破壊的な変更 (p0 §7: 4.0 と 4.5 のフィルター、4.5 の Front / Rear Port) に追従し、テストの対象を決める。nrx は対象を 2 つの版に絞り、それ以外は「試験していない」と書く | NetBox を触れない環境でも動く。入力の JSON に変換の本体を分けられる (A3)。mlndl の「ソースを知らない」と一致 | 取り出しの層が版に依存する。経路 (`connected_endpoints`) の畳み込みを自分で書く |
| NetBox のプラグイン | `netbox-bgp` (0.20.2 = 4.7.x、0.19.0 = 4.6.x … **マイナーごとに 1 版**)、`netbox-topology-views` (4.7.X は v5.0.3、版が合わなければ動かず、NetBox の更新前に外すよう警告)、`netbox-routing` | **NetBox のマイナーごとに版を出す必要がある** (上の 2 つの表)。プラグインの公式の指針は `COMPATIBILITY.md` と `min_version` / `max_version` で、必須ではなく推奨 | NetBox の内部のモデルに直接触れる (経路の再計算が不要)。UI のボタンが作れる | 4 マイナー (年 3〜4 回) ごとの追従。NetBox のデプロイを持つ人にしか使えない。CI で NetBox が要る |
| Export Template | NetBox 標準 | NetBox の版に追従する必要はない (利用者が自分の NetBox に登録) | 追加のインストール不要 | **1 つの型だけ**、**経路の trace が書けない** (文書に記述なし)。Interface 1 つから「L1 IF + L3 IF + SubIF」の複数の型をまたぐ変換には向かない。変換の試験が難しい |
| Data Source / netbox-diode | — | — | — | **逆向き (取り込み用)** で、取り出しには使えない |
| Containerlab / Nautobot の形 | — | — | — | NetBox 連携の公式の枠は見つからない |

## 4. 推奨 (エコシステムの観点)

**A1 (置き場所): (a) 別リポジトリ・別の pip パッケージを推す。** 慣行として、トポロジーを別の形式に書き出す道具 (nrx、graphite) は外部の CLI で、プラグインを要求しない。graphite の README は「NetBox にプラグインを入れなくてよい」を売りにしている。プラグインにすると `netbox-bgp` のようにマイナーごとの版を出す必要が生じ (4.7.x まで毎マイナー)、保守の負担が大きい。(b) extras は「mlndl はソースを知らない」を壊す。(c) は後から (a) を呼ぶ形で足せる、という計画の案のままでよい。対象の版は「4.7 だけをテスト済みとし、他は明記して試験していない」と書く nrx の書き方が先例になる。

**A3 (入力): 変換の本体は取り出した JSON を入力にした純粋な関数、取り出しは別の層、が慣行から外れない。** nrx も「NetBox から読む」と「CYJS ファイルから読む」の 2 つの入力を持ち、同じ描画に渡す。取り出しは REST (pynetbox) を既定にし、GraphQL は `connected_endpoints` の記述が文書にないため経路の取得には使えるか未確認。Export Template と Data Source / Diode は使えない (1-10)。経路は REST の `connected_endpoints` / `trace` で取れる (1-5)。ただし ProviderNetwork で終わる回線は、終点が相手の IF ではなく ProviderNetwork になる点を取り出し JSON の契約に明記する (ADR-0017 D7 の写像はこれに沿う)。

**A7 (NetBox にない情報の与え方): (b) 補足の YAML を重ねる を本線に、(a) は「名前を設定で渡せる任意の入力」に留める。** 理由は 3 つ。
1. 維持者は MLAG にタグ / カスタムフィールドを勧めるが、**名前の標準はなく**、利用者ごとに違う (Issue #18796、Discussions)。規約の名前を mlndl が決めても、既存の NetBox のデータには付いていない。
2. nrx も、NetBox にない写像 (Platform の slug → ノードの型) は **利用者が持つ `platform_map.yaml`** に外出ししており、これは mlndl の `device_type` を下流の設定で引く方針 (CLAUDE.md §8) と同じ形。
3. 推定で埋めない方針と、「入れていなければ書かない・報告する」が両立する。VTEP・ES は補足の YAML で id を指して重ねる (例: 補足の `layer2.vteps` / `layer1.ethernet_segments`)、anycast は NetBox の IP の `role: anycast` を**入力に使ってよい (推定ではなく NetBox のデータ)**。SVI と VLAN の結び付き・サブ IF のタグは、NetBox のデータだけでは決まらない (p0 B8・B9)。(a) のカスタムフィールドを使うなら、**フィールド名はアダプターの設定で渡し、名前の既定値を言語に入れない**。(c) 人が書き足す、は出力の YAML を NetBox から再生成すると消えるので、(b) が冪等性 (A8) と両立する。
注意: MLAG 用の既存プラグイン (`pv2b/netbox-plugin-mclag`) は NetBox 4.2 向けでリリースがなく、標準の入力にしない。入力として読める任意の層に留める。

**その他、整合の観点で言語側に返すこと:**
- DeviceRole の slug は `(親, slug)` で一意なので、`role` の元に **slug だけ**を使うと別の親の同名が衝突する。親をたどった値か `name` か、アダプターの設定の写像で決める (`docs/role-vocabulary.md` の表は slug 前提なら注記が要る)。Platform の slug も `(manufacturer, slug)` で一意。nrx は Platform の slug を使うが、`device_type` の元の候補としては同じ注意が要る。
- 「悪い乖離」の候補: `meta.source_refs` を言語に入れる前に、nrx など既存の道具は元の主キーを出力に持たない (CYJS の ID のみ) ことを踏まえ、規範にしない (informative か、アダプターの別ファイル) 案を先に検討するのが整合的。ただし mlndl は VC の 1 対多があるので、これは差別化の側。
- p0 の「MLAG のプラグインは見つからなかった」と「DanSheps/netbox-routing は公式か未確認」を、上の 1-7 と 2 の表で更新すること。

## 未確認の一覧
- InterfaceValidationMixin の `lag` が LAG 型かの検査 (読んだ範囲に見当たらないだけ。否定の確認ではない)
- `L2VPN_ASSIGNMENT_MODELS` の使用箇所
- Platform の `parent` の有無 (基底クラスを読めていない)
- VNI を `identifier` に入れる運用が一般的か
- GraphQL の `connected_endpoints` の扱い、深さの制限
- `nornir_netbox`、Batfish と NetBox の連携、Containerlab の公式の連携
- nrx の LAG・VLAN・IP の扱い、netbox-bgp の release の運用の詳細 (COMPATIBILITY.md の表のみ確認)
- Issue #18994 / #14102 が close された理由

(ファイルは書いていない。対象リポジトリの該当ファイルは `docs/decisions/evaluations/netbox-adapter/README.md` と `p0-model-map.md`)
