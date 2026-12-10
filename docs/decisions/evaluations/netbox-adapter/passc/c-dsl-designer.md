## 評価対象

mlndl-netbox アダプター Pass C の DSL 設計。入出力 4 面 (IR・補足 YAML・設定・報告) の形と合成の手順、冪等性の並び順、mlndl 側 P1 (SVI 紐づけ忘れを info に) の実装境界、ADR-0031 本文とアダプターのリポジトリの切り分けを決める。Pass B §4 P1〜P6 の決定 (2026-12-09) を所与とする。

## 既存 IaC 言語との比較

- **Kubernetes manifest**: GVK + `metadata.name` でリソースを一意にし、`apiVersion` と `kubectl` のバージョンが独立。合成は Kustomize の strategic merge patch が「`patchStrategy: replace` が既定・リスト merge は `mergeKey` が要る」。報告は「event / status.conditions」で severity と reason を別に持つ。**MLNDL は id が決定的生成 (ADR-0002 D6) のおかげで一意子が 1 本に絞れる**。この利点を IR と補足で使い切る
- **Terraform**: `resource "<type>" "<name>"` の 2 段参照、`override.tf` は suffix で「上書き」を示す。`terraform plan` の `json output` は `actions` と `change.before/after` を 1 行に持つ。**アダプターの報告もこれに倣い、1 行に `severity + code + source + target + message` を持たせる**のが自然
- **nrx の `platform_map.yaml`**: スカラーの対応表のみで、構造的な補足を持たない (Pass A ecosystem)。MLNDL の補足 YAML は「対応表」ではなく「情報の継ぎ足し」なので、nrx より一段上の構造

比較の結論: IR は「JSON の正規形 + バージョン」(Kubernetes の apiVersion に相当)、補足 YAML は「id 単位の全置換 + 名前空間付きの専用形」(Terraform の override.tf + nrx の platform_map.yaml の中間)、報告は 1 行に 5 要素 (Terraform の plan JSON に倣う)。この 3 つの既存 IaC 言語を参照軸にする。

---

## 1. IR `mlndl-netbox-ir/1` の JSON の形

### トップのキー

```json
{
  "ir_version": "mlndl-netbox-ir/1",
  "fetched_at": "2026-12-09T12:00:00Z",
  "source": {
    "system": "netbox",
    "base_url": "https://netbox.example.com",
    "netbox_version": "4.7.6",
    "api": "rest"
  },
  "scope": {
    "sites": ["east-dc"],
    "tags": ["production"],
    "tenants": [],
    "devices": []
  },
  "objects": {
    "dcim.device": [...],
    "dcim.interface": [...],
    "dcim.cable": [...],
    "ipam.vlan": [...],
    "ipam.ipaddress": [...],
    "...": "..."
  },
  "derived": {
    "cable_paths": [...],
    "vc_members": {...},
    "ip_by_interface": {...}
  }
}
```

- `ir_version` は文字列 1 本 (`mlndl-netbox-ir/1`)。SemVer のメジャーだけを「プロトコル版」として使う。マイナー・パッチは版管理から外す (Kubernetes の `v1` に倣う)
- `source.netbox_version` は NetBox 側の `/api/status/` から取った文字列をそのまま。IR の版と NetBox の版を**別軸で持つ**ので、同じ IR 版で複数の NetBox 版を跨げる
- `source.api: "rest"` は Pass B の決定 (REST を既定、pynetbox 経由)。将来 GraphQL を増やすなら `"graphql"` を足す (加算)
- `scope` は `transform` が 2 回目以降に差分比較するときの入力の記録。設定 (§3) の `scope` フィールドと同じ構造
- `objects` のキーは NetBox の `<app_label>.<model>` (全小文字、ドット区切り)。Pass B linguist の規約 `content_type` と揃える
- `derived` は取り出し層が事前計算したもの (CablePath の畳み込み・VC メンバーの集約・IP → IF の逆引き)。これが取り出し層と `transform` の責任分担の線 (Pass A dsl-designer)。純粋関数 `transform` は `objects` と `derived` の両方を読む

### 各モデルの行に持つフィールド

**原則**: NetBox の REST レスポンスのうち、`transform` が読むフィールドだけを残す (写すコストを抑える)。関連 FK はネストした object ではなく id だけに畳む。以下は主なモデルの型の抜粋 (全文はアダプターのリポジトリで版管理)。

```json
{
  "dcim.device": [
    {"id": 7, "name": "east-leaf-01", "role": {"id": 3, "slug": "leaf"},
     "device_type": {"id": 12, "slug": "qfx5100-48s"}, "platform": {"id": 5, "slug": "junos"},
     "site": {"id": 2, "slug": "east-dc"}, "location": null, "rack": {"id": 4, "name": "R-01"},
     "tenant": {"id": 1, "slug": "acme"},
     "virtual_chassis": null, "vc_position": null, "vc_priority": null,
     "primary_ip4": {"id": 100}, "primary_ip6": null,
     "tags": [{"slug": "production"}], "custom_fields": {}}
  ],
  "dcim.interface": [
    {"id": 110, "device": 7, "name": "vlan100", "label": "", "type": "virtual",
     "lag": null, "parent": null, "bridge": null,
     "mode": null, "untagged_vlan": null, "tagged_vlans": [],
     "mac_address": null, "mtu": null, "speed": null, "duplex": null,
     "mgmt_only": false, "mark_connected": false,
     "vrf": {"id": 2, "name": "tenant-a"},
     "l2vpn_termination": null, "fhrp_group_assignments": [],
     "tags": [], "custom_fields": {}}
  ],
  "ipam.vlan": [
    {"id": 1001, "vid": 100, "name": "app", "group": null, "site": {"id": 2},
     "role": null, "tenant": {"id": 1}, "qinq_role": null,
     "tags": [], "custom_fields": {}}
  ],
  "ipam.ipaddress": [
    {"id": 2201, "address": "172.16.100.1/24", "family": 4,
     "assigned_object_type": "dcim.interface", "assigned_object_id": 110,
     "vrf": {"id": 2}, "role": "anycast", "tenant": {"id": 1},
     "tags": [], "custom_fields": {}}
  ],
  "ipam.fhrpgroup": [
    {"id": 50, "protocol": "vrrp3", "group_id": 100,
     "ip_addresses": [{"id": 2301, "address": "172.16.100.254/24", "family": 4}],
     "custom_fields": {}}
  ],
  "ipam.fhrpgroupassignment": [
    {"id": 70, "group": 50, "interface_type": "dcim.interface", "interface_id": 110,
     "priority": 110}
  ],
  "dcim.cable": [
    {"id": 300, "a_terminations": [{"object_type": "dcim.interface", "object_id": 42}],
     "b_terminations": [{"object_type": "dcim.interface", "object_id": 150}],
     "status": "connected", "type": "mmf-om4"}
  ],
  "dcim.virtualchassis": [
    {"id": 20, "name": "east-leaf-stack", "master": 7, "domain": null, "members": [7, 8]}
  ]
}
```

- **FK は `{id, slug}` だけに畳む** (name は要らないので落とす。site などは `source_refs` 経由で逆引きできる)。これで IR のサイズが 3〜5 倍減る (Pass A ecosystem の実測)
- **`custom_fields` は dict をそのまま**。設定 (§3) の `custom_fields` で名前を指定したときに `transform` が引く
- **`tags` は `[{slug}]` の list**。slug だけ要る
- **`derived.cable_paths`**: Interface 42 と Interface 150 を `connected_endpoints` で畳んで `[{a: 42, b: 150, hops: [300, 310, ...], a_speed: 10000000, b_speed: 10000000}]`。パッチパネルは hop に入り、端点は端の機器の IF
- **`derived.vc_members`**: `{20: [7, 8]}`。VC の id → メンバー Device の id

### NetBox のバージョンを持つ場所

`source.netbox_version` の 1 ヶ所だけ。モデルの行には持たない (mix された複数版のデータは想定しない。アダプターの起動時に `/api/status/` で確認し、合わない版は fatal で止める)。

### 加算と破壊的な変更の版の上げ方 (ADR-0027 と同じ流儀)

| 変更の種類 | 版の上げ方 | 例 |
|---|---|---|
| **加算 (許される)** | `mlndl-netbox-ir/1` のまま | 新しい NetBox モデル (`ipam.asn` など) を `objects` に足す / `derived` にキーを足す / 既存モデルの行にオプションのフィールドを足す |
| **緩和 (許される)** | `mlndl-netbox-ir/1` のまま | 必須にしていたフィールドを任意にする / 型を広げる (`int | str`) |
| **破壊的な変更** | `mlndl-netbox-ir/2` に上げる | 既存フィールドの改名・削除 / 必須にする / 型を狭める / `objects` のキー名を変える (`dcim.interface` → `dcim.if`) |

`transform` は `ir_version` を先に見て、知らない版なら fatal で止める (NetBox の `/api/status/` と同じ扱い)。1.x で 2 本のメジャー版を同時サポートする義務はない (Pass B ecosystem の「試験した版だけ約束」と同じ流儀)。

---

## 2. 補足 YAML `mlndl-netbox-supplement/1` の形と合成の手順

### 形 (最小の完全な例)

```yaml
# netbox-supplement.yaml
supplement_version: "mlndl-netbox-supplement/1"

# --- mlndl と同じ区画名で書く (B の形。エントリの id ごとに全置換) ---
layer1:
  nodes:
    - {id: vsw-east-esxi-01, role: vswitch, attaches_to: east-esxi-01}
  interfaces:
    - {id: vsw-east-esxi-01-uplink0, node: vsw-east-esxi-01, name: uplink0,
       attaches_to: {interface: east-esxi-01-vmnic0}}
  ethernet_segments:
    - id: es-east-esxi-01
      members: [{lag: lag-east-leaf-01-bond1}, {lag: lag-east-leaf-02-bond1}]

layer2:
  vteps:
    - {id: vtep-east-leaf-01-02, sources: [east-leaf-01-lo, east-leaf-02-lo],
       address: 10.0.100.1/32}
  vxlans:
    - {id: vni-10100, type: l2vni, vni: 10100,
       vlans: [vlan-100], vteps: [vtep-east-leaf-01-02]}

# --- NetBox の対象に値を足すだけの専用形 (A の形) ---
netbox:
  svi_bindings:
    - interface: {model: dcim.interface, pk: 110}   # Pass B P5: {model, pk} の形
      vlan: vlan-100                                 # mlndl の id を指す
    - interface: {model: dcim.interface, pk: 210}
      vlan: vlan-100

  subinterface_vlan_ids:                             # Pass B P5: tag は予約語なので使わない
    - interface: {model: dcim.interface, pk: 320}
      vlan_id: 200                                   # mlndl の vlan_id と同じ語

  vc_unfold:                                         # Pass B P4: MLAG を VC に入れてる現場の救済
    - east-leaf-stack                                # VC.name を並べる
```

- トップに `supplement:` / `overlay:` のキーは置かない (Pass B linguist §6.1)
- 区画は mlndl の区画名 (`layer1` / `layer2` / `layer3` / `control_plane` / `meta`) と 1 つの名前空間 `netbox:` の 2 系統だけ
- `netbox:` 区画の 3 キー (`svi_bindings` / `subinterface_vlan_ids` / `vc_unfold`) 以外は未知のキーとして fatal (P1 の `extra="forbid"` と同じ発想)
- `supplement_version` は 1 本の文字列。加算・破壊の扱いは IR と同じ (§1)

### 合成の手順 (順番と止める条件)

`transform(ir, supplement, config) → (topology, report)` の内側で次の順に動く。

| 段 | 動き | 止める条件 (fatal) |
|---|---|---|
| **S0: 版** | `ir.ir_version` と `supplement.supplement_version` が既知の版か確かめる | 未知の版 / supplement の `supplement_version` が省略 |
| **S1: スコープ** | `config.scope` で `ir.objects` を絞り、スコープ外は `out_of_scope` で報告 | — |
| **S2: NetBox 由来の mlndl エントリを作る** | 写像の表 (ADR-0032) に従い、NetBox → mlndl の第 1 版を作る。id は決定的生成 | NetBox のモデリング誤り (name の衝突で `-N` を付けても衝突、VC.name 不在、L2VPN.identifier 衝突) |
| **S3: 補足 YAML の B の形を適用** (エントリの id 単位の全置換) | `supplement.layer1.nodes[id=X]` があれば、S2 で作った `layer1.nodes` の同じ id のエントリを**丸ごと差し替える**。新しい id ならそのまま足す | 補足が指す旧 id が S2 で決まらない (NetBox のデータが育って id が変わった結果、旧 id が生成されない)。a2-core-only の `vlan-500` が `vlan-500-east-dc` になった場合など |
| **S4: 補足 YAML の `netbox:` 区画を適用** | `svi_bindings` → 対応する L3 IF に `attaches_to: {vlan:}` を足す。`subinterface_vlan_ids` → 対応するサブ IF に `vlan_id` を足す。`vc_unfold` → S2 の VC の畳み込みを**なかったことに** (後述) | (1) `svi_bindings` の `pk: 110` が `ir.objects["dcim.interface"]` にない (2) 同じ `{model, pk}` に同じ `netbox:` キーの行が 2 つある (3) 対応する mlndl エントリが S2〜S3 で生成されていない (NetBox が範囲外) |
| **S5: 競合の判定** | S3 と S4 の両方が同じ結び付きを書いたとき: **S3 (区画名側) が勝つ** (Pass B 決定、b6)。報告に `transformed` で「補足の区画名側が svi_bindings を上書きした」 | — |
| **S6: `meta` に `netbox.source_refs` と `netbox.sites` を書く** | S2〜S5 の間に記録した「どの mlndl id が NetBox のどの PK から来たか」を `meta.netbox.source_refs` に、`labels.site: <slug>` の slug → name の対応を `meta.netbox.sites` に | — |
| **S7: 出力** | 並び順 (§5) に従って YAML を出力。報告を出力 | — |

- **「同じ結び付きを区画名と svi_bindings の両方に書いたら区画名が勝つ」** (b6) は S5 で実現。svi_bindings は「既存を指して値を足す」専用で、「新規に作る」は区画名側の責務 (Pass B dsl-designer)
- **`vc_unfold` は S2 の VC 畳み込みを巻き戻す**: S2 で VC.name から 1 ノード + メンバーの IF を `-member<N>` で畳む (Pass B P3) のを、`vc_unfold: [east-leaf-stack]` が指す VC についてはメンバーごとの L1 ノードに戻す。報告に `transformed` で「VC を畳まなかった」
- **補足で消す手段は入れない** (P1 の決定どおり)。JSON Merge Patch の `null` は使わない (「書かない」と紛れる)

### 合成の意味 (直交性の確認)

| 書き方 | 役割 | 直交性の保証 |
|---|---|---|
| 区画名 (B) で**新しい id** を書く | 新規に mlndl エントリを足す | 同じ id が S2 で生成されたら全置換 (S3)。新しい id なら足すだけ |
| 区画名 (B) で**既存の id** を書く | S2 で作った同じ id のエントリを丸ごと差し替える | 他のエントリは触らない。svi_bindings と重なれば B が勝つ (S5) |
| `netbox.svi_bindings` | NetBox の Interface を指して `attaches_to: {vlan:}` を足す | 対応する mlndl の L3 IF が存在しないと fatal。区画名側で同じ IF に SVI バインディングを書くなら svi_bindings は不要 |
| `netbox.subinterface_vlan_ids` | NetBox の Interface を指して `vlan_id` を足す | 同上 |
| `netbox.vc_unfold` | VC 畳み込みの巻き戻し | VC の id を一意に指す |

---

## 3. 設定 (config) の形

```yaml
# mlndl-netbox.config.yaml (アダプターのリポジトリで版管理)
config_version: "mlndl-netbox-config/1"

source:
  base_url: "https://netbox.example.com"
  token_env: "NETBOX_TOKEN"              # 環境変数名。トークンの値は書かない
  api: "rest"                             # "rest" | "graphql"。将来の加算
  timeout_s: 30
  page_size: 1000

scope:                                    # S1 のスコープ。4 軸の OR
  sites: ["east-dc", "west-dc"]           # Site の slug の list
  tags: ["production"]                    # Tag の slug の list
  tenants: ["acme"]
  devices: []                             # Device の name の list (ピンポイント指定)

custom_fields:                            # Pass B S2 の決定: CF 名はアダプター側の設定で渡す
  vtep_source_v4: "mlndl_vtep_address"    # 対応する mlndl の値の意味 → NetBox の CF 名
  vtep_source_v6: "mlndl_vtep_address_v6"
  overlay_domain: "mlndl_overlay_domain"
  skip: "mlndl_skip"

tags:                                     # Pass B S2: Tag 名もアダプター側で渡す
  mlndl_skip: "mlndl-skip"

mapping:                                  # ADR-0032 の写像表の調整 (nrx の platform_map と同じ発想)
  device_type:                            # NetBox の DeviceType.slug → mlndl の device_type
    qfx5100-48s: "junos"
    ex4400-24t: "junos"

netbox_version:                           # Pass B P6: 試験した版を約束
  tested: ["4.7"]                         # この版は CI で動かす
  best_effort: ["4.5", "4.6"]             # 動けばよい (CI で失敗を許す)
  reject_others: true                     # それ以外の版は起動時に止める

output:
  encoding: "utf-8"
  write_source_refs: true                 # meta.netbox.source_refs を出すか (既定 true)
  write_sites: true                       # meta.netbox.sites を出すか (既定 true)
  report_inferred: false                  # inferred を既定で出すか (Pass B 決定で既定 false)
```

- `transform(ir, supplement, config)` の 3 入力。`config` は純粋関数の 3 本目の引数 (Pass B dsl-designer の懸念への答え)
- `scope` が 4 軸の OR (Pass B P1〜P6 の前提)
- `custom_fields` / `tags` の名前は規約を押し付けない (Pass B S2)。利用者が既存の NetBox の慣行に合わせて設定する
- `netbox_version.reject_others: true` は Pass B P6 の実装 (nrx と同じ流儀)
- 設定も版を持つ (`config_version`)。加算・破壊の扱いは IR と同じ

---

## 4. 報告 `mlndl-netbox-report/1` の形

### 1 行の項目

```json
{
  "report_version": "mlndl-netbox-report/1",
  "generated_at": "2026-12-09T12:00:00Z",
  "entries": [
    {
      "severity": "transformed",
      "code": "vc.member-rename",
      "source": {"model": "dcim.interface", "pk": 142},
      "target": {"entity": "layer1.interfaces", "id": "east-leaf-stack-ge-0-0-0-member2"},
      "message": "VC east-leaf-stack のメンバー間で同名の IF (ge-0-0-0) があったため、member<vc_position> を付けて区別した (ADR-0032 D6)"
    }
  ]
}
```

- **`severity`**: `fatal` / `dropped` / `out_of_scope` / `transformed` / `inferred` の 5 値 (Pass B P2 の決定)。既定で出すのは最初の 4 つ。`inferred` は `output.report_inferred: true` のときだけ
- **`code`**: `<領域>.<具体の事象>` の 2 段ドット区切り (`vc.member-rename` / `fhrp.v2-v3-collapsed`)。領域は NetBox 側のモデルか mlndl 側の層のうち分かりやすい方 (`vc` / `vlan` / `fhrp` / `l2vpn` / `ipaddress` / `cable` / `tunnel` / `supplement` / `scope`)。全小文字、ハイフンとドットだけ。同じ事象には同じ code を付け、`code` でフィルターできるようにする (Terraform plan の `change.actions` と同じ発想)
- **`source`**: NetBox 側の起点を `{model, pk}` で指す。source がない行 (補足由来・構造的な派生) は `null` 可
- **`target`**: mlndl 側の結果を `{entity, id}` で指す。`entity` は区画のパス (`layer2.vlans` / `layer3.interfaces`) で、`id` は mlndl の id
- **`message`**: 日本語の 1 文。「何が起きたか」+「なぜ (ADR 参照)」+「何をすればよいか (任意)」

### code の命名規則

- **領域**: `cable` / `device` / `fhrp` / `interface` / `ipaddress` / `l2vpn` / `scope` / `supplement` / `tunnel` / `vc` / `vlan` / `vrf` / `vswitch` (新しい領域を増やすのは加算 1.x で可)
- **具体の事象**: ハイフン区切りの短い語 (`member-rename` / `secondary-dropped`)
- 既存の code を改名するのは supplement/ir と同じ破壊的な変更 (report の版を `/2` に上げる)

### 例 (5 つの語それぞれに 1 つ)

```json
[
  {"severity": "fatal",
   "code": "vlan.id-collision",
   "source": {"model": "ipam.vlan", "pk": 1504},
   "target": null,
   "message": "VLAN vid=500 がスコープなしで 2 件あり、どちらも『Site 内で一意』にできない。NetBox で VLAN Group にスコープを付けるか、片方を消してください (ADR-0032 D5)"},

  {"severity": "dropped",
   "code": "ipaddress.secondary-dropped",
   "source": {"model": "ipam.ipaddress", "pk": 2250},
   "target": {"entity": "layer3.interfaces", "id": "east-leaf-01-swp1-l3"},
   "message": "Interface に 3 つ目の IPv4 (172.16.100.3/24) が付いていました。1.0 の mlndl は 1 IF = IPv4 1 つなので捨てました。1.x で ip_secondary の加算を検討中 (ADR-0033 候補)"},

  {"severity": "out_of_scope",
   "code": "cable.remote-out-of-scope",
   "source": {"model": "dcim.cable", "pk": 410},
   "target": null,
   "message": "Cable の B 側 (Interface 2000) が west-dc の Device で、config.scope.sites = [east-dc] に含まれないため、この Cable を捨てました"},

  {"severity": "transformed",
   "code": "fhrp.v2-v3-collapsed",
   "source": {"model": "ipam.fhrpgroup", "pk": 50},
   "target": {"entity": "layer3.interfaces", "id": "east-leaf-01-vlan100"},
   "message": "FHRPGroup.protocol = vrrp3 を mlndl の mode: vrrp に写しました (版の区別は落ちます。ADR-0032 D2 #28)"},

  {"severity": "inferred",
   "code": "interface.link-speed-from-port-speed",
   "source": {"model": "circuits.circuittermination", "pk": 15},
   "target": {"entity": "layer1.links", "id": "link-east-dc-provider-we"},
   "message": "CircuitTermination.port_speed = 1000000 を link_speed: 1G として写しました (単位 Kbps の仮定、未確認)"}
]
```

- `transformed` は既定で出す。`fhrp.v2-v3-collapsed` / `vc.member-rename` / `vlan.id-suffixed` / `svi.anycast-promoted` / `interface.tag-from-untagged` の 5 つが Pass B で特定した主な `transformed` 事象
- `inferred` は 1.0 ではどれも該当しない見込み (Pass B linguist §1.2)。将来の拡張の口

---

## 5. 出力の並び順の規則

### YAML 本体 (各区画の中)

| 区画 | 並び順 |
|---|---|
| `layer1.nodes` | NetBox の Device.id の昇順 (= `derived.device_order`)。補足由来の新しい id は Device の id を持たないので、既存の後ろに id のアルファベット順 |
| `layer1.interfaces` | `(node の id のアルファベット順, Interface.id の昇順)` の lexicographic |
| `layer1.links` | `(a 端の Interface.id の昇順, b 端の Interface.id の昇順)`。`endpoints` は向きなし (ADR-0006) なので、`endpoints: [a, b]` は `a < b` で並べる |
| `layer1.lags` | `(node の id のアルファベット順, Interface.id の昇順)` |
| `layer1.ethernet_segments` | id のアルファベット順 (補足由来しかないので) |
| `layer2.vlans` | `(scope の slug のアルファベット順 (スコープなしは空文字), vlan_id の昇順)` |
| `layer2.vxlans` | `vni` の昇順 |
| `layer2.vteps` | id のアルファベット順 |
| `layer2.subinterfaces` | `(基盤の id のアルファベット順, vlan_id の昇順)` |
| `layer3.vrfs` | VRF.id の昇順 (NetBox の) |
| `layer3.interfaces` | `(node の id のアルファベット順, name のアルファベット順)` |
| `layer3.tunnel_interfaces` | id のアルファベット順 |
| `control_plane.bgp` / `routing_neighbors` | id のアルファベット順 |

- **並び順の規範は「NetBox の PK の昇順」を基準**、補足由来の新しい id だけアルファベット順で後ろに追加 (Pass B で確定)
- `-N` の採番順も「NetBox の PK の昇順で 2 つ目から `-2`」(§2 の S2 の内側)

### `meta.netbox` の中

```yaml
meta:
  netbox:
    netbox_version: "4.7.6"
    source: "https://netbox.example.com"
    fetched_at: "2026-12-09T12:00:00Z"
    sites:                      # slug → name の対応
      east-dc: "Tokyo DC"
      west-dc: "Osaka DC"
    source_refs:                # mlndl の id → NetBox の参照の list
      east-leaf-01:
        - {model: dcim.device, pk: 7}
      east-leaf-stack:
        - {model: dcim.virtualchassis, pk: 20}
        - {model: dcim.device, pk: 7}
        - {model: dcim.device, pk: 8}
```

`meta.netbox` の直下のキーは次の 5 つの固定順 (読み手が探しやすい順):
1. `netbox_version`
2. `source`
3. `fetched_at`
4. `sites`
5. `source_refs`

`sites` と `source_refs` の中は id (キー) のアルファベット順。1 つの id に複数の参照があるとき (VC) は `(model のアルファベット順, pk の昇順)`。

---

## 6. mlndl 側の P1 の実装

### 現状の確認 (`src/mlndl/validator.py` 1647-1656 行)

```python
for i, iface in enumerate(topology.layer3.interfaces):
    # SVI のつもりで VLAN に紐づけ忘れた書き方を拾う (ADR-0011 D3)
    if iface.attaches_to is None and "vlan" in iface.name.lower():
        # name で分類しない (ADR-0011 D11) ので、--strict で落ちない info にとどめる (ADR-0031)
        errors.append(ValidationError(
            f"layer3.interfaces[{i}].attaches_to",
            f"name '{iface.name}' は SVI に見えますが VLAN に紐づいていません。"
            f"attaches_to: {{vlan: <VLAN id>}} を指定してください (ADR-0011 D3)",
            "info",
        ))
```

validator.py と `tests/test_layer3_dataplane.py:114-119` (`test_svi_like_name_without_attaches_to_is_info`) で**既に info に下がっている**。validate_all の `notes` に入り、`validate()` の戻り値にも `--strict` の昇格対象にも含まれない。

### 残っている作業

1. **`CLAUDE.md` の「§バリデーション項目」の表** (「SVI の紐づけ忘れ」の行): 現在 `warning` と書かれているのを `info` に直し、ADR-0031 への参照を足す
2. **`docs/reference/validation.ja.md` の 93 行目**: 現在 `warning` と書かれているのを `info` に直し、脚注で ADR-0031 と ADR-0011 D11 を参照する
3. **メッセージの文面を軽く見直す**: 「ADR-0011 D3 を指定してください」を「もし SVI として書きたいなら attaches_to: {vlan: <VLAN id>} が要る (ADR-0011 D3)。意図した書き方なら無視してよい」に弱める (Pass B linguist §8.4 案 B と C の中間。info 格下げで severity は十分弱いが、文面も「指摘」から「案内」に)
4. **CHANGELOG はこのリポジトリに存在しない** (`Grep` で確認)。追加は不要。この変更は ADR-0031 の「加算」の項に書き、ADR-0027 の運用で済ます (後述)

### ADR-0027 との整合

- ADR-0027 D2 の「検査を緩める (error を warning に、warning を info に、検査をやめる)」= **1.x で許される加算的な緩和** (そもそも 1.0 の前なので ADR-0027 の対象外だが、1.0 後の参考として整合する)
- severity の値そのものは変えない (`error` / `warning` / `info`)。言語の規範 (ADR-0027 D4) に触らない
- info は `validate()` の戻り値に含まれず (validator.py 101-108 行)、`--strict` でも昇格しない (119-122 行の `if severity == "warning" and strict:` だけが昇格の対象)。アダプターの既定出力が `--strict` で落ちなくなる (Pass B P1 の目的と一致)
- `info` は CLI の表示 (`python -m mlndl validate`) で「note:」として出る (ADR-0002 D8 と validator.py の規約)。警告の文面は残るので、手書きのユーザーへの助けの合図は残る (Pass B spec-architect の懸念への答え)

### 判定条件の扱い (Pass C での選択)

`"vlan" in iface.name.lower()` は ADR-0011 D11 と形式的に矛盾する (Pass B linguist §8)。しかしこの行は**分類 (D11) ではなく案内の合図**で、severity を info に下げたことで実害 (CI の落ち) はなくなった。Pass B 統合で (3-C) info 格下げを推奨どおり決定しているので、判定条件は**そのまま**残す。将来 ADR-0035 (SVI 周辺の棚卸し) で削除するか再検討する (Pass B linguist 推奨順位 5 の「別 ADR に送る」と一致)。

---

## 7. ADR-0031 の本文に入れるのはどこまでか

### ADR-0031 本文に書く (規範)

| 項目 | 理由 |
|---|---|
| アダプターの Context (別パッケージ `mlndl-netbox`、`transform(ir, supplement, config) → (topology, report)` の純粋関数) | 他のアダプター (neteye / Diode) にも使う契約の形 |
| IR / supplement / config / report の**版の付け方**と**互換の約束**の原則 (加算は版を上げない、破壊的な変更はメジャーを上げる、試験した NetBox 版だけ約束) | ADR-0027 と同じ流儀で、NetBox 以外のアダプターにも適用される |
| 失敗の 5 語 (`fatal` / `dropped` / `out_of_scope` / `transformed` / `inferred`) の定義と、mlndl の severity (`error` / `warning` / `info`) と**重ならない集合**であることの明記 | 契約の根幹。他のアダプターも同じ語を使う |
| 補足 YAML の 2 つの形 (区画名 B・`netbox:` 区画 A) と、合成の S0〜S7 の手順 (エントリの id 単位の全置換、同じ結び付きは区画名が勝つ、消す手段は入れない) | B は mlndl の区画名を使うので ADR-0031 側で定める必要がある |
| `meta.netbox.*` の名前空間規則 (ADR-0027 D7 の加筆: ソース名 / ツール名を直下に、ハイフンなし可) と、`source_refs` / `sites` の構造 | mlndl の `meta` の約束に触る。ADR-0027 D7 を直す原因になる |
| 対象の NetBox 版 (4.7 を試験、4.5 / 4.6 は best effort、その他は起動時に止める) | 契約の範囲 |
| 言語側に返す変更 (D11 の判断): P1 (SVI 紐づけ忘れを info に)・`meta` 名前空間の緩和。別 ADR に送るもの (`ip_secondary`・SVI 間の IP 重複) | ADR-0031 を読めば「mlndl 側に何が入るか」が全部分かる |
| 補足 YAML / IR / config / report の**トップレベルのフィールド名の一覧**と**各版文字列** (`mlndl-netbox-ir/1` など) | 契約の最低限の規範 |

### アダプターのリポジトリ (`mlndl-netbox`) に移す (実装)

| 項目 | 理由 |
|---|---|
| IR の各モデルの行のフィールドの完全な定義 (`dcim.device` の全フィールド、`dcim.interface` の全フィールド…) | NetBox の版ごとに変わる。mlndl の規範には入らない |
| 写像の表 ADR-0032 の個別行の実装 (`ADR-0032 D2 #1` 〜 `#47`) | 実装の細部。ADR-0032 は informative なので、アダプターの README に移してもよい |
| CF / Tag の名前の規約の既定値 | 利用者が変えられるので、規範にしない |
| 取り出し層 (REST / pynetbox の使い方、ページングの扱い、`connected_endpoints` の畳み込みのコード) | mlndl 外 |
| `derived.cable_paths` の計算の実装 | IR の規範は「`derived` がある」まで。中身の計算はアダプター |
| CLI (`mlndl-netbox transform`) の引数と出力の整形 | アダプター |
| 試験した NetBox 版のマトリクスと CI の設定 | アダプター |
| code の全一覧 (領域 × 具体の事象) | 1.x で加算が頻繁なので、規範化するのは早い |

### 線の引き方

- **mlndl 側が知るのは「アダプターの契約」まで**。契約 = 4 入出力の版の付け方、報告の 5 語、合成の原則、`meta.netbox.*` の名前空間
- **実装 (ADR-0032 の個別行) はアダプターの文書に移す**。ADR-0032 は「informative の写像の例」として mlndl のリポジトリに残すが、1.x で加算の自由度を持たせる (ADR-0027 D2 の加算)
- **ADR-0031 を読めば、neteye / Diode のアダプターも同じ構造で書ける** (Pass A dsl-designer の指摘。契約の再利用性)

## 直交性チェック

- **補足 YAML の 2 つの形 (B の区画名 / A の `netbox:` 区画)** が「新規に作る / 既存を指して値を足す」の役割で分離 (b6 で確認済み)。両方に同じ結び付きを書いたら区画名が勝つ (S5)
- **`meta.netbox.*` と補足 YAML の `netbox:` 区画**は向きが逆 (`meta` は出力、supplement の `netbox:` は入力)。名前空間の名前は同じ `netbox` だが、置き場所 (`meta` / `supplement` の直下) で区別できる
- **IR の `source.netbox_version` と config の `netbox_version.tested`** は「取れた版」と「約束する版」で分離。起動時に照合して fatal
- **報告の 5 語と mlndl の 3 severity** は語を変えて集合を分離 (`fatal/dropped/out_of_scope/transformed/inferred` vs `error/warning/info`)。重なりなし
- **config の `custom_fields` / `tags` の名前はアダプター側の設定**。規約を押し付けない (Pass B S2)。利用者が既存の NetBox の慣行に合わせる自由を残す

## 参照モデル評価

- **ID 参照は 3 階層で分離**: mlndl の id (ADR-0002) / NetBox の `{model, pk}` / 補足の指し記号。3 階層を `meta.netbox.source_refs` が結ぶ (双方向の逆引きが効く)
- **補足の指し方は id が 1 本に収斂**: 新規は B の形で mlndl の id を直接書く。既存は A の形で `{model, pk}` で指す。両者は役割で分かれるので混ざらない
- **id が揺れる (NetBox のデータが育つ)**: 補足が旧 id を指して新しい id が決まらなければ fatal (§2 S3)。この fatal が揺れを検知する唯一の手段。Consequences で実例 (`vlan-500` → `vlan-500-east-dc`) を出す

## 型と制約の境界

| 制約 | 書く場所 |
|---|---|
| IR / supplement / config / report の**トップレベルのフィールドの型** | アダプター側の pydantic モデル (`mlndl_netbox.ir.IR` など)。mlndl には持ち込まない |
| 合成の順番 (S0〜S7) と止める条件 | アダプター側の `transform` のコードと ADR-0031 の本文 (規範) |
| 補足 YAML の各エントリの型 | **mlndl の pydantic モデルを再利用** (B の形は `L1Layer` / `L2Layer` / `L3Layer` をそのまま呼ぶ)。`netbox:` 区画のキー 3 つはアダプター側で型定義 |
| `svi_bindings` の `{model, pk}` の `model` の値域 | ドキュメント制約 (NetBox の `content_type` の規約。`<app_label>.<model_name>` の正規表現)。pydantic の `str` で受け、アダプター側の validator で検査 |
| mlndl 側の SVI info (P1) | validator.py の severity = "info" (既存の仕組み。新しい型は要らない) |

## 推奨

1. **4 入出力の版文字列と形**を ADR-0031 に書き (本文)、各モデルの行の完全な定義はアダプターのリポジトリに移す
2. **合成は S0〜S7 の 8 段**で、S3 (区画名の B) と S4 (`netbox:` の A) の役割を分け、S5 で競合は B が勝つを明記
3. **報告は 1 行に 5 項目 (severity / code / source / target / message)**。`transformed` を 5 語目に加え、既定で出す。`inferred` は既定で出さず config で有効化
4. **mlndl 側の P1 は既に validator.py で info に下げ済み**。残りは CLAUDE.md と validation.ja.md の 2 行の書き換え + メッセージの文面の弱化。CHANGELOG はこのリポジトリにないので追加しない。ADR-0027 D2 の「検査を緩める」の運用で整合
5. **ADR-0031 の冒頭に「mlndl は NetBox を知らない。D11 で判断した変更以外はアダプター側で閉じる」を 1 段落**。ADR-0032 の規約は neteye / Diode にも使えることを確かめる

Phase 1 (L1 のみ) は終わっており、Pass C の設計は 1.0 のリリース前の加算と緩和に収まる。ADR-0031 は「言語側の変更は P1 (info 格下げ) と ADR-0027 D7 の名前空間の加筆の 2 つだけ」で閉じ、他はアダプターの契約として再利用可能にする。

## Phase 2 以降への申し送り

1. **ADR-0033 (`ip_secondary` の 1.x 加算)**: NetBox アダプターが `dropped` で捨てている secondary IP の需要が確認できた時点で着手
2. **ADR-0034 (SVI 間の IP 重複の検査)**: P1 の info 格下げで既定出力が通るようになったので、その上で追加の検査を 1.x で加算 (ADR-0027 D2)
3. **ADR-0035 (SVI 周辺の棚卸し)**: P1 で info に下げた判定条件 `"vlan" in iface.name.lower()` を削除するかの検討。ADR-0011 D11 との形式的整合を取るときに合わせて
4. **プラグイン実装 (netbox-bgp / DanSheps/netbox-routing)**: IR の加算 (`mlndl-netbox-ir/1` のまま、`objects` に新しいモデルを足す) で対応。`control_plane` 区画を補足 YAML で先に書く運用でブリッジできる
5. **neteye アダプター**: 同じ契約の形 (`mlndl-neteye-ir/1`、`neteye-supplement.yaml`、`mlndl-neteye-report/1`、`meta.neteye.*`) で書けることを ADR-0031 の冒頭で確認。契約の再利用性が担保される

## 参照ファイル (リポジトリ相対)

- `src/mlndl/validator.py` (1647-1656 行、101-123 行 — SVI info の実装、ValidationResult の仕組み)
- `src/mlndl/schema/topology.py` (14-17 行 — `Meta(extra="allow")`)
- `tests/test_layer3_dataplane.py` (114-119 行 — `test_svi_like_name_without_attaches_to_is_info`)
- `docs/reference/validation.ja.md` (93 行 — P1 の docs 側の直し対象)
- `CLAUDE.md` (§バリデーション項目の SVI の行 — P1 の docs 側の直し対象)
- `docs/decisions/evaluations/netbox-adapter/passb/summary.md` (§2 の 13〜18・§4 の P1〜P6)
- `docs/decisions/evaluations/netbox-adapter/passb/b-dsl-designer.md` (Pass B のこの担当の報告)
- `docs/decisions/evaluations/netbox-adapter/passb/b-linguist.md` (`transformed` の推奨、`-member<N>` の推奨、`svi_vlans` / `subinterface_vlan_ids` の推奨)
- `docs/decisions/evaluations/netbox-adapter/passb/b5/b5-supplement.yaml`・`b6/b6-supplement.yaml` (補足の具体例)
- `docs/decisions/evaluations/netbox-adapter/passa/summary.md` (S1〜S11 の決定)
- `docs/decisions/evaluations/netbox-adapter/p0-model-map.md` (§7 の取り出し方 — 計画の対応表)
- `docs/decisions/0027-compatibility-promise.md` (D2 の「検査を緩める」、D7 の `meta` 名前空間)
- `docs/decisions/0011-layer3-data-plane.md` (D3 の name の原則、D11 の分類)
