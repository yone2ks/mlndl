# NetBox 4.7 の事実確認 (Pass C 用)

## 0. 方法と信頼度

- 原文は WebFetch で取った。WebFetch は小モデルの要約を通すので、引用は断片で一語一句の保証はない。
- 読んだ版が 2 通りある。
  - `v4.7.6` タグ: `device_components.py`、`circuits/models/circuits.py`、`ipam/models/{vlans,ip,vrfs}.py`、`ipam/constants.py`、各 `api/urls.py`、`dcim/api/views.py`、`netbox/api/views.py`、`vpn/api/serializers_/tunnels.py`、`docs/models/vpn/tunneltermination.md`、`docs/integrations/rest-api.md`。
  - `main`: 上の以外。4.7.6 より新しい変更が混じる可能性が少しある。
- 基点の URL は次の 2 つ。以下、出典は基点からの相対で書く。
  - `RAW = https://raw.githubusercontent.com/netbox-community/netbox/main/`
  - `RAW476 = https://raw.githubusercontent.com/netbox-community/netbox/v4.7.6/`
- 「未確認」は取れなかったもの、または要約が食い違ったものを指す。

## 1. Pass B で未確認だったもの

| 項目 | 結果 | 出典 |
|---|---|---|
| Region / SiteGroup / Location の slug | **ある**。`NestedGroupModelMixin` が `name` と `slug` を持つ (一意ではない)。一意制約は Region・SiteGroup が `(parent, name)` と `(parent, slug)`、Location が `(site, parent, name)` と `(site, parent, slug)`。どれも `nulls_distinct=False` | `RAW`netbox/dcim/models/sites.py、`RAW`netbox/netbox/models/__init__.py |
| Site の slug | `slug` は `unique=True`、`name` も `unique=True` (どちらも全体で一意) | 同上 |
| Rack の slug | **ない**。一意制約は `(location, name)` と `(location, facility_id)`。`location` は null 可で、null の Rack では名前が重複しうる。ordering のコメントに「(site, location, name) may be non-unique」とある | `RAW`netbox/dcim/models/racks.py |
| Cluster の slug | **ない**。`name` は `max_length=100`。一意制約は `(group, name)` と `(_site, name)` | `RAW`netbox/virtualization/models/clusters.py |
| ClusterGroup / ClusterType / RackRole の slug | `OrganizationalModel` を継ぐ。この基底は `name` と `slug` を持ち、どちらも `unique=True`。ただし 3 つのモデル自体のコードで継承を見たわけではない | netbox/models/__init__.py |
| RackGroup | `/api/dcim/rack-groups/` は `v4.7.6` の `dcim/api/urls.py` にある (4.7 の新しい要素かもしれない)。slug の有無は**未確認** (要約が食い違った) | `RAW476`netbox/dcim/api/urls.py |
| VirtualChassis の name の一意性 | **一意ではない**。コードのコメントに「Name may be non-unique」。`name` は必須 (`max_length=64`、`blank` なし)、`master` は OneToOne で null 可、`domain` は `max_length=30` で任意。Meta に一意制約はなく、`(name, id)` の通常の索引だけ。Device 側には `(virtual_chassis, vc_position)` の一意制約がある | `RAW`netbox/dcim/models/devices.py |
| サブ IF に `mode: tagged` + `tagged_vlans` 1 件でタグを書く慣行 | **見つからなかった**。Issue #20361 (2025-09、v4.3.7、not planned で close) の maintainer の回答は、親の virtual 子 IF に **`mode: access` と `untagged_vlan`** を付ける方法。ユーザーは `et-0/0/0.100` のように**名前**にタグを入れている。他に #1519 (親子関係、close 済み) がある。**`access` では `tagged_vlans` を REST が拒否する**ので、`mode: tagged` + `tagged_vlans` 1 件の形は成り立つが、慣行とは言えない | https://github.com/netbox-community/netbox/issues/20361 、https://github.com/netbox-community/netbox/issues/1519 |
| `tagged-all` と `tagged_vlans` の併記の拒否 | **拒否する。ただし REST API のシリアライザだけ**で、モデルの `clean()`・`save()` ではない。`InterfaceSerializer.validate()` に `elif mode in (MODE_TAGGED_ALL, MODE_ACCESS) and tagged_vlans:` があり、`tagged_vlans` を拒否する (メッセージは「Interface mode does not support tagged vlans」)。`mode` が空のときも `untagged_vlan` と `tagged_vlans` を拒否する。モデルの `save()` は、既存の IF で `mode` が `tagged` でなければ `tagged_vlans` を消すだけ。版は、リリースノート 4.2.5 の「Prevent setting tagged VLANs on interfaces with mode: tagged-all」(#15924)。Pass B の「原文で見つからなかった」は、モデルだけを読んでいたため。**シリアライザに書いてある**ので、「4.2.5 から拒否」は REST 経由なら成り立つ | `RAW`netbox/dcim/api/serializers_/device_components.py、`RAW`docs/release-notes/version-4.2.md、`RAW476`netbox/dcim/models/device_components.py |
| `tagged-all` の `untagged_vlan` | 書ける。`access` のときの `untagged_vlan` の検査はシリアライザになかった。選択肢の説明は「Untagged VLAN plus all tagged VLANs」 | `RAW`netbox/dcim/choices.py |
| CircuitTermination の `port_speed` / `upstream_speed` の単位 | **Kbps**。verbose_name が「port speed (Kbps)」と「upstream speed (Kbps)」。Circuit の `commit_rate` も「commit rate (Kbps)」(`PositiveIntegerField`)。選択肢は `Choice(10000, '10 Mbps')` と `Choice(1544, 'T1 (1.544 Mbps)')` で、整合する | `RAW476`netbox/circuits/models/circuits.py、`RAW`netbox/circuits/choices.py |
| Interface の `speed` の単位 | **Kbps**。`PositiveBigIntegerField` (null 可) で verbose_name が「speed (Kbps)」。help_text や validator はない | `RAW476`netbox/dcim/models/device_components.py |

## 2. p0-model-map.md §2 の NetBox 側の直し (行ごと)

直しがない行は「直しなし」と書いた。

**B1 Device・Site 系**
- Device の `name`: `CharField(max_length=64)`、null 可。一意制約は `Lower(name)` と `site` と `tenant` (名前が null でないときだけ、`nulls_distinct=False`)。直しなし。
- Site の `name` と `slug` は**どちらも全体で一意**。Region / SiteGroup / Location は `(parent, slug)` の一意で slug を持つ (§1)。
- Rack と Cluster は **slug がない**。Rack の `name` は `(location, name)` の一意で、location が null だと重複しうる。Cluster の `name` は `(group, name)` と `(_site, name)` の一意。
- p0 の「labels.site に name と slug のどちらを使うか」は、Site には両方あるので選べる。Location・Rack・Cluster を載せるなら slug のない所がある。

**B2 DeviceRole・Platform**
- DeviceRole は `(parent, slug)` と `(parent, name)` の一意 (`nulls_distinct=False`)。親なし (最上位) では slug は全体で一意で、子では同じ親の下でだけ一意。「文書とコードの食い違い」は、Meta ではこのとおり。
- Platform は `(manufacturer, name)` と `(manufacturer, slug)` の一意。`clone_fields` に `parent` があるので階層はありそうだが、`parent` の定義は**未確認**。manufacturer が null の Platform では `nulls_distinct=False` のため、slug が全体で一意になる。
- DeviceType が必須かどうかは、今回**未確認**。

**B3 VirtualChassis**
- 上の §1 のとおり。p0 の「`master` が未設定の VC」は成り立つ (nullable)。
- VC の name は一意でないので、Pass B の「VC.name の slug 化が衝突しうる」は現実にある。
- `Interface.Meta` の一意制約は `(device, name)` なので、VC のメンバーどうしで同じ名前の IF は作れる。p0 の注意のとおり。

**B4 Cable**
- Cable のフィールドは `type`、`status`、`tenant`、`label`、`color`、`length`、`length_unit`、`profile`。
- `a_terminations` / `b_terminations` はプロパティで、DB のフィールドではない (`CableTermination` の行 `cable_end`・`termination_type`・`termination_id` が実体)。
- `status` の選択肢は `connected` / `planned` / `decommissioning` の 3 つ。既定は `connected`。
- `mark_connected` は Cable ではなく**終端側** (`CabledObjectModel` を継ぐモデル。Interface と CircuitTermination を確認) のフィールドで、help_text は「Treat as if a cable is connected」。
  - `mark_connected` の IF にケーブルを付けるとエラー。
  - ProviderNetwork に付いた CircuitTermination にもケーブルを付けられない。
  - channel の子 IF にもケーブルを付けられない。親 IF に付ける。
  - `NONCONNECTABLE_IFACE_TYPES` (`dcim.constants`) の中身は**未確認**。
- Cable の status を `link_role` などに写す手がかりにはなるが、mlndl 側のスキーマは見ていない。

**B5 LAG**
- `type: lag`、メンバー側の `lag` は `to='self'`、`related_name='member_interfaces'`、verbose_name「parent LAG」。
- `limit_choices_to` はなく、型の制限は `clean()`。次の 3 つが確認できた。
  - virtual な IF は LAG を持てない。
  - 自分自身を LAG にできない。
  - LAG は同じ Device か同じ VC の中。
- LAG の入れ子 (LAG 型の IF を別の LAG のメンバーにする) を禁じる規則は今回の取得では**見つからなかった**。p0 の「許される」は未反証。

**B7 VLAN**
- `VLAN` は `(group, vid)`・`(group, name)`・`(qinq_svlan, vid)`・`(qinq_svlan, name)` が一意。`(site, vid)` の一意制約はない。p0 のとおり。
- `vid` は 1〜4094。`name` は `max_length=64`。`status` は `active` / `reserved` / `deprecated`。
- `role` は `ipam.Role` への FK。`qinq_role` は `svlan` / `cvlan`。
- `VLANGroup` は `(scope_type, scope_id, name)` と `(scope_type, scope_id, slug)` が一意で、`name` と `slug` は単独では一意でない。`vid_ranges` は IntegerRange の配列で、既定は全 VID 範囲。
- `VLAN.clean()` は次を検査する。
  - グループのスコープが Site のとき、VLAN の `site` が一致すること。
  - スコープが SiteGroup のとき、VLAN の site がその SiteGroup に属すること。
  - `vid` が `vid_ranges` の中にあること。
- 後半の 2 つ (Location / Rack / Cluster スコープでの検査) は**未確認**。Pass B の「Group の scope が location / rack / cluster のとき `VLAN.site` が別に付くことがある」は、検査がないので成り立つ。
- Interface の `mode` は `access` / `tagged` / `tagged-all` / `q-in-q` の 4 値。
- `tagged_vlans` の各 VLAN は、`vlan.site not in [device.site, None]` なら拒否 (シリアライザ)。つまりサイトが別の VLAN は載せられない。p0 §4 の #1 の「別のサイトの VLAN まで載る」は、全 VLAN への展開ではなく `tagged_vlans` の場合の話で、NetBox は止める。

**B8 サブ IF**
- `type` は `virtual` / `bridge` / `lag` / `channel`。
- `parent` を持てるのは **virtual の IF**、または **channel_id を持つ channel の子 IF** だけ (`InterfaceValidationMixin`)。p0 の「4.7 の `type: channel` はブレークアウト」は言い方が違う。
  - ブレークアウトの選択肢は `CableProfileChoices` (`breakout-1c4p-4c1p` など) にある。
  - `type: channel` の IF は `channels` / `channel_id` で表すチャネル化の IF。
  - 結論 (802.1Q のサブ IF ではない) は変わらない。
- 親は同じ Device か同じ VC でなければならない。
- `bridge` に型の制限はなく、自分自身を指すのだけ禁止。同じ Device か同じ VC (`bridge` も `parent` と同じ規則)。
- タグ番号専用のフィールドはない (§1 のとおり)。

**B9 SVI**: 直しなし (IF と VLAN を結ぶ関係は、今回の取得でも見つからなかった)。Prefix の `vlan` は `ForeignKey` (`PROTECT`、null 可)。

**B10 IP・VRF**
- `IPAddress.role` は `loopback` / `secondary` / `anycast` / `vip` / `vrrp` / `hsrp` / `glbp` / `carp` の 8 値 (null 可)。
- `status` は `active` / `reserved` / `deprecated` / `dhcp` / `slaac`。
- `vrf` は FK (null 可)。`assigned_object` は generic (`assigned_object_type` + `assigned_object_id`)。`nat_inside` は自己 FK。
- `(address)` に一意制約はない。同じアドレスを複数の IF に付けられる (VRF が同じでも `enforce_unique` の設定次第)。
- VRF の `name` は一意でない。`rd` は `unique=True` で null 可 (null の VRF はいくつでも作れる)。`import_targets` / `export_targets` は RouteTarget への M2M。RouteTarget の `name` は一意。
- Interface の `vrf` は `Interface` 側のフィールド (`BaseInterface` ではない。VMInterface にも `vrf` はある)。
- `Device.primary_ip4` の定義は**未確認**。`IPAddress.is_primary_ip` が `parent.primary_ip4_id == self.pk` で判定している。

**B11 FHRP**
- `FHRPGroup.protocol` は `vrrp2` / `vrrp3` / `hsrp` / `glbp` / `carp` / `clusterxl` / `other` の 7 値。p0 のとおり。
- `group_id` は `PositiveSmallIntegerField` で validator なし。`name` は `max_length=100` で任意。
- `auth_type` は `plaintext` / `md5` (null 可)。`auth_key` は `max_length=255`。
- `ip_addresses` は **`GenericRelation`** (VIP は `IPAddress` を `assigned_object` として FHRPGroup に付ける形)。VIP が FHRPGroup のフィールドとして入っているわけではない。
- `FHRPGroupAssignment` は `interface_type` / `interface_id` (generic で Interface と VMInterface)、`group`、`priority`。
  - `priority` は `PositiveSmallIntegerField` で **0〜255** (`FHRPGROUPASSIGNMENT_PRIORITY_MIN/MAX`、`ipam/constants.py`)。
  - 一意制約は `(interface_type, interface_id, group)`。
- `preempt` はない。anycast もない。p0 のとおり。
- `FHRPGroup` の Meta には一意制約がない。同じ `(protocol, group_id)` を複数作れる。

**B12 L2VPN**
- `type` の選択肢は次の 15 値。p0 は `vxlan` と `vxlan-evpn` しか書いていない。
  - VPLS 系: `vpws` / `vpls`
  - VXLAN 系: `vxlan` / `vxlan-evpn`
  - EVPN 系: `mpls-evpn` / `pbb-evpn` / `evpn-vpws`
  - E-Line: `epl` / `evpl`
  - E-LAN: `ep-lan` / `evp-lan`
  - E-Tree: `ep-tree` / `evp-tree`
  - その他: `spb`
- `P2P` の組は `vpws` / `epl` / `ep-lan` / `ep-tree`。なお `ep-lan` と `ep-tree` が P2P なのは、要約を通した取得のため**要確認**。P2P は終端 3 つ以上でエラー (`clean()`)。
- `identifier` は `BigIntegerField` で null 可、**一意でない**。`name` と `slug` は一意。`status` あり。
- `L2VPNTermination` は `(assigned_object_type, assigned_object_id)` が一意 (1 つの VLAN・IF・VMInterface は 1 つの L2VPN にだけ)。
- 終端の型の制限はモデルにない (`limit_choices_to` なし)。フォームの制限は**未確認**。
- `import_targets` / `export_targets` は M2M。p0 の「VNI を identifier に入れる運用が一般的か」は**未確認のまま**。
- 1 つの VLAN は 1 つの L2VPN にしか載せられない。これは mlndl の ADR-0026 の「1 つの VLAN が 2 つの L2VNI は error」と整合する。

**B13 Tunnel**
- `encapsulation` は `gre` / `ipsec-transport` / `ipsec-tunnel` / `ip-ip` / `l2tp` / `openvpn` / `pptp` / `wireguard` の 8 値。p0 は 7 つ書き、`gre` と `wireguard` を落としていないか確認が要る。mlndl の 4 種 (`gre` / `ipip` / `ipsec_vti` / `wireguard`) のうち、`gre` と `wireguard` は綴りが同じ。
- `Tunnel.name` は `unique=True` (全体で一意)。`status` は `planned` / `active` / `disabled`。`tunnel_id` は任意。`ipsec_profile` と `group` は任意の FK。
- `TunnelTermination.role` は `peer` / `hub` / `spoke` (既定 `peer`)。
- **p0 の「終端は Device か VM だけ」は誤り**。
  - 文書は「The device or virtual machine **interface** terminated to the tunnel」と書いている (`RAW476`docs/models/vpn/tunneltermination.md)。
  - `TunnelTerminationTypeChoices` の `dcim.device` / `virtualization.virtualmachine` は `choices.py` にあるが、`termination` 自体は generic で、モデルに `limit_choices_to` はなく、シリアライザの `termination_type` も `ContentTypeField(queryset=ContentType.objects.all())` で制限がない。
  - 使い道 (作成フォームの選択肢と思われる) は**未確認**。
  - 実際の使われ方は文書のとおり Interface / VMInterface。
- `(termination_type, termination_id)` が一意 (1 つの IF は 1 つのトンネルにだけ)。
- `outside_ip` は `ipam.IPAddress` への FK (`related_name='tunnel_terminations'`)。p0 のとおり。
- トンネルの IP は終端の IF に付く。

**B14 Circuit**
- `Circuit` の `cid` は `(provider, cid)` と `(provider_account, cid)` が一意。`status` は 6 値 (active、planned、provisioning、offline、deprovisioning、decommissioned)。
- `termination_a` / `termination_z` は `editable=False` のキャッシュ。`CircuitTermination.term_side` は `A` / `Z`。`(circuit, term_side)` が一意。
- `CircuitTermination.termination` は generic で、実際に処理される型は **Region / SiteGroup / Site / Location / ProviderNetwork** (`cache_related_objects()`)。`limit_choices_to` はない。p0 の「4.2 から汎用」「Region / Location などのときの扱い」は合う。
- `xconnect_id` は「ID of the local cross-connect」、`pp_info` は「Patch panel ID and port number(s)」。ともに `description` の材料に使える。
- CircuitTermination は `CabledObjectModel` を継ぐので、`cable` と `link_peers`、`mark_connected` を持つ。ProviderNetwork に付いた終端にはケーブルを付けられない。p0 の「経路は ProviderNetwork で終わる」と整合。
- `port_speed` / `upstream_speed` / `commit_rate` は Kbps (§1)。

**B15 VM**
- `VirtualMachine` の `site`・`cluster`・`device`・`role`・`platform` はいずれも null 可。`clean()` は「site、cluster、device のどれかが必要」。
  - `device` を指すなら `cluster` も合わせて指すこと (同じ `cluster` であること)、という規則がある。
  - 具体的な文言は「Must specify the assigned device's cluster ({cluster}) when assigning host device {device}」。cluster が device の cluster と一致するか、device の cluster が空のスタンドアロン機のときは site の一致だけ検査する、と読める。
- 名前の一意性は `Lower(name)` を、`cluster` があれば `(cluster, tenant)` ごとに、`cluster` がなく `device` があれば `(device, tenant)` ごとに検査する。`nulls_distinct=False`。cluster も device もない VM の名前は一意制約がなさそうに読める (**要確認**)。
  - mlndl の id が VM の名前から決まる以上、VM の名前は全体で一意でない。ADR-0002 D6 の `-N` に乗せる必要がある。
- VMInterface は `class VMInterface(ComponentModel, BaseInterface, TrackingModelMixin)`。次の点が確認できた。
  - フィールドは `virtual_machine`、`name` (`max_length=64`)、`vrf`、および `BaseInterface` 由来の `enabled` / `mtu` / `mode` / `parent` / `bridge` / `untagged_vlan` / `tagged_vlans` / `qinq_svlan` / `primary_mac_address`。
  - **`type` と `lag`、`cable`、`speed`、`mark_connected` は持たない** (これらは `Interface` 側にあり、VMInterface の定義には出てこない)。p0 の「cable・type・lag を持たない」は確認できた。
  - 親 IF は同じ VM の中でなければならない。
- VM の `device` の help_text はない。

**C1〜C4**: NetBox 側の事実は変わらない (コアになし)。取得していない。

**「計画になかったもの」の行**
- Interface `speed`: Kbps で確認。
- Interface `mark_connected`: Interface 自身ではなく `CabledObjectModel` 由来 (確認)。
- Interface `mgmt_only`: あり (確認)。
- Interface `mtu`: `BaseInterface` 由来で VMInterface にもある。
- VirtualDeviceContext: `Interface.vdcs` (M2M) がある。
- Cable `profile` / CableBundle: `/api/dcim/cable-bundles/` が `v4.7.6` にある。p0 の「4.5 から PortMapping」と書いた `port-mappings` の REST エンドポイントは `v4.7.6` の `dcim/api/urls.py` に**ない**。4.5 以降の Front / Rear Port の対応づけが REST でどう出るかは**未確認**。
- Interface の `owner` というフィールドが `InterfaceSerializer` の fields にある。意味は**未確認** (新しい機能の可能性)。

## 3. REST の一覧エンドポイントと経路の取り方

出典: `RAW476`netbox/dcim/api/urls.py ほか各 `api/urls.py` (ipam / vpn / circuits / virtualization)。接頭辞は `/api/<アプリ>/`。

| モデル | 一覧 |
|---|---|
| Region / SiteGroup / Site / Location | `/api/dcim/regions/`、`/api/dcim/site-groups/`、`/api/dcim/sites/`、`/api/dcim/locations/` |
| Rack / RackGroup | `/api/dcim/racks/`、`/api/dcim/rack-groups/` (`rack-types/`、`rack-roles/` もある) |
| DeviceRole / Platform / DeviceType / Manufacturer | `/api/dcim/device-roles/`、`/api/dcim/platforms/`、`/api/dcim/device-types/`、`/api/dcim/manufacturers/` |
| Device | `/api/dcim/devices/` |
| VirtualChassis | `/api/dcim/virtual-chassis/` |
| VirtualDeviceContext | `/api/dcim/virtual-device-contexts/` |
| Interface | `/api/dcim/interfaces/` |
| FrontPort / RearPort | `/api/dcim/front-ports/`、`/api/dcim/rear-ports/` |
| Module | `/api/dcim/modules/`、`/api/dcim/module-bays/`、`/api/dcim/device-bays/` |
| Cable | `/api/dcim/cables/`、`/api/dcim/cable-terminations/`、`/api/dcim/cable-bundles/` |
| MACAddress | `/api/dcim/mac-addresses/` |
| VRF / RouteTarget / ASN | `/api/ipam/vrfs/`、`/api/ipam/route-targets/`、`/api/ipam/asns/` |
| Prefix / IPAddress | `/api/ipam/prefixes/`、`/api/ipam/ip-addresses/` |
| VLAN / VLANGroup | `/api/ipam/vlans/`、`/api/ipam/vlan-groups/` |
| FHRP | `/api/ipam/fhrp-groups/`、`/api/ipam/fhrp-group-assignments/` |
| Tunnel | `/api/vpn/tunnels/`、`/api/vpn/tunnel-terminations/` |
| L2VPN | `/api/vpn/l2vpns/`、`/api/vpn/l2vpn-terminations/` |
| Circuit | `/api/circuits/circuits/`、`/api/circuits/circuit-terminations/`、`/api/circuits/providers/`、`/api/circuits/provider-networks/`、`/api/circuits/circuit-types/` |
| VirtualCircuit | `/api/circuits/virtual-circuits/`、`.../virtual-circuit-terminations/` (4.7 にある。意味は今回未確認) |
| Cluster / VM | `/api/virtualization/clusters/`、`.../cluster-groups/`、`.../cluster-types/`、`.../virtual-machines/` |
| VMInterface | `/api/virtualization/interfaces/` (**`vm-interfaces` ではない**) |
| Tenant・Tag・カスタムフィールド | `/api/tenancy/tenants/`、`/api/extras/tags/` は**未確認** (この回では取っていない) |

**connected_endpoints・link_peers・trace の取り方** (出典: `RAW`netbox/dcim/api/serializers_/device_components.py、`RAW476`netbox/dcim/api/views.py)
- `InterfaceSerializer` の `fields` に次の 6 つがある。
  - `cable`、`cable_end`、`mark_connected`
  - `link_peers`、`link_peers_type`
  - `connected_endpoints`、`connected_endpoints_type`、`connected_endpoints_reachable`
- 一覧のたびに取れるが、`InterfaceViewSet` は `field_prefetches` で、`fields=` に指定されたときだけ `link_peers` / `connected_endpoints` を prefetch する。つまり一覧の `fields=` に **これらを書くと効率がよい**。
  - 例: `/api/dcim/interfaces/?fields=id,name,device,link_peers,connected_endpoints,connected_endpoints_reachable&limit=1000`
  - `link_peers` はケーブルの対向 (直結)、`connected_endpoints` は `CablePath` (パッチパネル越し) の終端。
- `trace`: `GET /api/dcim/interfaces/{id}/trace/`
  - `PathEndpointMixin` の `@action(detail=True, url_path='trace')`。
  - 戻りは `[near_ends, cable, far_ends]` の 3 つ組の列。near / far は入れ子のリスト、cable は 1 つのオブジェクト。経路が分岐すると途中で止まる (`if near_ends: ... else: break`)。
  - `?render=svg` で SVG。
  - PathEndpointMixin を使うビューは Interface のほか、Console / Power 系のポートなど。`CircuitTermination` のビューに `trace` があるかは**未確認**。
- `GET /api/dcim/front-ports/{id}/paths/` と `/api/dcim/rear-ports/{id}/paths/` は `PassThroughPortMixin` の `paths` で、そのポートを通る `CablePath` をすべて返す。
- ケーブル本体: `/api/dcim/cables/` の `a_terminations` / `b_terminations` (各端の終端の一覧)。中身のキー (`object_type` / `object_id` / `object`) は**未確認**。
- ページング: 既定 50 件 (`PAGINATE_COUNT`)、`limit` / `offset`、`MAX_PAGE_SIZE` 既定 1000。`start=<PK>` の cursor は `offset` と同時に使うと 400、cursor では `count` と `previous` は常に `null`。`fields=` / `omit=` (`fields` が優先)、`brief` あり。出典 `RAW476`docs/integrations/rest-api.md (cursor の入った版は文書に書いていない)。
- 認証の見出し: v2 トークン (4.5 から) は `Authorization: Bearer nbt_<key>.<token>`、v1 は `Authorization: Token <token>` (4.6 で非推奨、5.0 で削除)。`/api/status/` の認証の要否は**未確認**。

## 4. `/api/status/` のバージョンのキー

- ビューは `netbox/netbox/api/views.py` の `StatusView` (`RAW476`)。応答のキーは 8 つ。
  - `django-version`、`hostname`、`installed_apps`、`netbox-version`、`netbox-full-version`、`plugins`、`python-version`、`rq-workers-running`
- バージョンを読むキーは **`netbox-version`** (`netbox-full-version` もある。違いは**未確認**。ビルド情報を含む完全な文字列と思われる)。
- 綴りに注意: ほかのキーはハイフンだが、`installed_apps` だけ**下線**。
- `plugins` は導入したプラグインの名前とバージョンの辞書と思われる (中身は**未確認**。`netbox-bgp` / `netbox-routing` の検出に使えるかは別途確認が要る)。

## 5. p0 §11 の未確認項目のうち、今回で進んだもの

- 1 `InterfaceValidationMixin`: `parent` は virtual か channel の子 IF だけが持てる。`bridge` は型の制限なし (自分自身のみ禁止)。PoE と RF の型の規則もある。`lag` の規則は `Interface.clean()` にあり、virtual は LAG を持てない。
- 2 L2VPNTermination と TunnelTermination の対象の型: モデルに制限なし。シリアライザの `termination_type` も制限なし (Tunnel)。フォームの制限は未確認。文書では Tunnel は Interface / VMInterface。
- 3 DeviceRole の slug: `(parent, slug)` の一意で、親なしは全体で一意に近い。Platform の階層は未確認。
- 4 VC のメンバーの IF にケーブルを付ける制限: 取得していない (未確認のまま)。
- 5 `connected_endpoints` が CircuitTermination を越えたときの返り値: 未確認のまま。
- 6 VNI を `identifier` に入れる運用: 未確認のまま。

## 6. 未確認の一覧

- RackGroup の slug と継承、Platform の `parent`、DeviceType が必須か。
- `NONCONNECTABLE_IFACE_TYPES` の中身。
- LAG の入れ子を禁じる規則の有無。
- L2VPNTermination・TunnelTermination のフォームの制限。
- CircuitTermination の `trace` エンドポイント。
- Cable の `a_terminations` の JSON のキー。
- `port-mappings` の REST の有無 (4.7.6 の `dcim/api/urls.py` には見当たらない)。
- VirtualCircuit の意味。
- `/api/status/` の認証の要否と `netbox-full-version` の中身。
- `/api/tenancy/` と `/api/extras/` のエンドポイント。
- VM で cluster も device もない場合の名前の一意性。
- `L2VPNTypeChoices.P2P` の中身 (`ep-lan` / `ep-tree` が入る点は要約の誤りかもしれない)。
- `main` から読んだ項目と `v4.7.6` の差。

## 7. 主な出典 URL

- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/dcim/models/device_components.py
- https://github.com/netbox-community/netbox/blob/main/netbox/dcim/models/devices.py
- https://github.com/netbox-community/netbox/blob/main/netbox/dcim/models/sites.py
- https://github.com/netbox-community/netbox/blob/main/netbox/dcim/models/racks.py
- https://github.com/netbox-community/netbox/blob/main/netbox/dcim/models/cables.py
- https://github.com/netbox-community/netbox/blob/main/netbox/dcim/models/mixins.py
- https://github.com/netbox-community/netbox/blob/main/netbox/dcim/choices.py
- https://github.com/netbox-community/netbox/blob/main/netbox/dcim/api/serializers_/device_components.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/dcim/api/views.py
- https://github.com/netbox-community/netbox/blob/main/netbox/netbox/models/__init__.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/netbox/api/views.py
- https://github.com/netbox-community/netbox/blob/main/netbox/ipam/choices.py
- https://github.com/netbox-community/netbox/blob/main/netbox/ipam/models/fhrp.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/ipam/constants.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/ipam/models/vlans.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/ipam/models/ip.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/ipam/models/vrfs.py
- https://github.com/netbox-community/netbox/blob/main/netbox/vpn/choices.py
- https://github.com/netbox-community/netbox/blob/main/netbox/vpn/models/tunnels.py
- https://github.com/netbox-community/netbox/blob/main/netbox/vpn/models/l2vpn.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/vpn/api/serializers_/tunnels.py
- https://github.com/netbox-community/netbox/blob/v4.7.6/docs/models/vpn/tunneltermination.md
- https://github.com/netbox-community/netbox/blob/v4.7.6/netbox/circuits/models/circuits.py
- https://github.com/netbox-community/netbox/blob/main/netbox/circuits/choices.py
- https://github.com/netbox-community/netbox/blob/main/netbox/virtualization/models/virtualmachines.py
- https://github.com/netbox-community/netbox/blob/main/netbox/virtualization/models/clusters.py
- https://github.com/netbox-community/netbox/blob/main/docs/release-notes/version-4.2.md
- https://github.com/netbox-community/netbox/blob/v4.7.6/docs/integrations/rest-api.md
- https://github.com/netbox-community/netbox/issues/20361
- https://github.com/netbox-community/netbox/issues/1519
