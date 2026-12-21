# mlndl labels 軸名リファレンス

> **ステータス: Informative (参考情報)**
>
> このドキュメントは [ADR-0009](decisions/0009-membership-orthogonality.md) D3 に基づく informative リファレンスです。
> mlndl コアのバリデーターはこのドキュメントを参照せず、`labels` のキー域・値域チェックを一切行いません。
> `role` (ADR-0003) と同じ**注釈側構成子**の扱いです。

---

## `labels` とは

ノードが**同時に複数の直交した軸に所属する**ことを表す key-value マップです。

```yaml
- id: leaf1
  role: leaf
  attaches_to: esxi-01       # Realization  — どこで動くか（物理基盤）
  parent: pod-tokyo          # Containment  — どこに属するか（論理階層・まだ書けない）
  labels:                    # Classification — どんな属性か（多軸）
    az: ap-northeast-1a
    tenant: acme
    env: prod
```

三者の役割分担は [ADR-0009](decisions/0009-membership-orthogonality.md) を参照してください。

`labels` は、同じ値を複数の要素が共有する**分類**です。1 つの要素だけを識別する値 (回線 ID、契約番号、資産タグ) は
`labels` ではなく `description` に書いてください ([ADR-0017](decisions/0017-sites-and-wan.md) D4)。

---

## 推奨軸名

`src/mlndl/constants.py` の `FAULT_AXIS_LABEL_KEYS` / `MANAGEMENT_AXIS_LABEL_KEYS` と同一の語彙です。

### 障害軸 (fault axis)

同じ値を持つノードは**同じ障害を共有しうる**軸。将来の `blast_radius` の問い合わせは、この軸をたどる候補になります。

| キー | 意味 | 値の例 | 備考 |
|------|------|--------|------|
| `az` | Availability Zone。電源・冷却・建屋の障害単位 | `ap-northeast-1a` | クラウド・オンプレ共通。AZ ⊇ 複数 pod が一般的 |
| `pod` | Clos ファブリックの増設単位 (Cisco PoD = Point of Delivery) | `pod-tokyo` | IS-IS / underlay BGP が pod 内で完結する。**Kubernetes Pod ではない** |
| `rack` | 物理ラック。ToR 障害・ラック電源の単位 | `rack-a01` | |
| `site` | 物理拠点 / データセンター建屋 | `tokyo` / `tokyo-dc` | DCI をまたぐ単位。値はサイトの名前をそのまま書く (`site-tokyo` としない)。図のサイトの枠にも使う。両端のノードの `site` が違うリンクがサイト間のリンク。事業者網の箱には付けない ([ADR-0017](decisions/0017-sites-and-wan.md) D1)。NetBox のアダプターを通すと NetBox の Site の slug (`tokyo-dc`) になる。同じトポロジーで slug と手書きの名前を混ぜない ([ADR-0031](decisions/0031-netbox-adapter-contract.md)) |
| `region` | 地理リージョン | `ap-northeast-1` | クラウドのリージョン境界 |

### 管理軸 (management axis)

課金・所有・ライフサイクルの分類。**障害は伝播しません。**

| キー | 意味 | 値の例 |
|------|------|--------|
| `tenant` | テナント (管理・課金・所有の単位)。VRF とは別の軸 (下の「`tenant` と VRF」) | `acme` |
| `env` | 環境区分 | `prod` / `stg` / `dev` |
| `stage` | デプロイ段階 | `canary` / `ga` |
| `owner` | 責任チーム | `net-infra` |
| `cost-center` | コストセンター | `eng-platform` |
| `cluster` | ハイパーバイザのクラスタ (VM が vMotion / HA で移れる範囲)。ホストに書き、VM には書かない (VM のクラスタは `attaches_to` のホストから分かる) | `prod` |

#### `tenant` と VRF

`tenant` は「誰のものか」(所有・課金の単位)、VRF は「どのルーターのどの経路表か」(転送の実体) で、別の軸です。
1 対 1 になるとは限りません。

- 1 つのテナントが複数の VRF を持つ (本番と開発、DMZ と内部)
- 1 つの VRF を複数のテナントで使う (小さなテナントを相乗りさせる VRF、共用のサービスの VRF)
- L2 だけのテナント (VRF を持たない)
- VM やサーバーは VRF を持たなくても (自分の default のルーティング表だけでも)、テナントは持つ

書き方の指針:

- `tenant` はテナントのものである機器 (VM・サーバー・テナント専用の FW など) に書きます。
  ESXi・vSwitch・leaf のような共用の基盤には書きません (1 台に 2 つのテナントが載るので、値が 1 つの `labels` では書けません)
- 値は VRF の id と字面をそろえないでください (`tenant: tenant-a` と `vrf-tenant-a`)。`labels` の値は参照ではない
  ([ADR-0009](decisions/0009-membership-orthogonality.md)) のに、VRF を指しているように読めます。会社や部署の名前 (`a-company`) にします
- テナントのネットワークの範囲 (VRF のルーター・VLAN・ゲートウェイの先の機器) は、`tenant` ではなく VRF と参照から導きます。
  ndl-viz では VRF のバッジを押すと、その VRF の IF を持つ機器・VLAN と、その VLAN の先の VM・サーバーまで出ます

---

## 慣習表記

- **キーの文字セット**: ADR-0002 D1 の ID 正規表現 (`^[a-z][a-z0-9]*(-[a-z0-9]+)*$`) に準拠することを**推奨**します。
  表記揺れ (`az` / `AZ` / `availability_zone` / `availabilityZone`) を避けるためです。
  違反は **`warning`** になります（`validate_all()` と `python -m mlndl validate` で表示。
  error ではないので `validate()` の戻り値には含まれず、トポロジーは valid のまま。`--strict` で error に昇格）。
- **値は自由文字列**。ADR-0002 の ID 規則に従う必要はありません (`ap-northeast-1a` のようにハイフンを含む値も可)。
- **値は参照ではありません**。`labels: {pod: pod-tokyo}` の `pod-tokyo` は `layer1.nodes` の ID を
  指してはいません。属性を持つ箱に所属させたい場合は `parent:` を使ってください ([ADR-0009](decisions/0009-membership-orthogonality.md) D2)。
- **値の型は `str` のみ**。`labels: {vlan: 100}` は error です。

---

## ndl-viz での利用

| 状況 | ndl-viz の動作 |
|------|---------------|
| `site` がある | 同じ値のノードを 1 つの枠にまとめ、値を枠の名前にする。`site` のないノードには枠を出さない |
| `rack` がある | サイトの中の各段 (spine・leaf などの段) で、同じ `rack` のノードを隣どうしに並べる。ラックの左右の順は全部の段で同じ。ラックの縦の帯は作らない |
| `site` 以外のキーがある | 凡例の「枠」で軸を 1 つ選ぶと、値ごとに色を変えた破線の枠で囲む。候補は推奨軸名を先に、推奨軸名にないキー (例: `ticket`) も名前の順に出す |
| 検索欄に `key:value` | その軸の値が当たるノードを強調する。キーと値は候補に出す |
| 障害軸 (`site` / `region` / `az` / `pod` / `rack`) と `cluster` | ホストの値を、`attaches_to` で載るノード (vSwitch・VM) に広げて枠と検索に使う (`site` の枠は、載るノードをホストの下に置くので広げなくても同じ)。載るノード自身に値があればそちらを使う。管理軸 (`tenant` など) は広げない (1 台のホストに別のテナントの VM が載ることがある) |
| `labels` 未設定 | 何もしない。警告は出さない |

値を載るノードに広げるのは ndl-viz の表示の解釈です。mlndl コアは `labels` を広げず、`validate()` も広げた値を見ません。

**重要**: `labels` は注釈側構成子のため、**下流ツールは特定のキーの存在を前提にできません。**
`az` でグループ分けする実装は、`availability_zone` と書かれたトポロジーでは効きません。
アダプター (NetBox / neteye) 側で推奨軸名へ正規化することを推奨します。

---

## 推奨しない用法

| 用法 | 理由 | 代替表現 |
|------|------|---------|
| `labels: {vpc: vpc-prod}` で階層を表現する | `labels` は多軸フラット分類。VPC ⊃ subnet ⊃ instance の階層は連鎖で辿れる必要がある | `parent: vpc-prod` (まだ書けない) |
| `labels: {node: leaf1}` のような ID 参照 | `labels` は非参照。参照整合性の検証対象外 | `attaches_to` / `parent` |
| `labels: {circuit-id: KD-0123}` のような識別子 | 同じ値を共有する要素がなく、分類にならない | `description` (ADR-0017 D4) |
| 同一軸に複数値を持たせる | map なので構造的に不可能 | 軸を分ける (`az` と `az-secondary` 等)、または障害軸の構造化を待つ |

---

## 将来の拡張

### 障害軸の構造化 (先送り)

現在の `labels` は障害軸と管理軸をフラットに混在させるため、`blast_radius` クエリが
「どのキーが障害軸か」を判定できません。`blast_radius(tenant=acme)` は意味をなしませんが、
mlndl コアはそれを止められません。

当面はこのドキュメントの分類 (障害軸 / 管理軸) を informative な指針とし、
`blast_radius` の問い合わせを作るときに必要性が明確になった時点で、
障害軸を構造化構成子 (`fault_domains:` 等) に昇格させる方針です。
**昇格は加算的変更であり、既存の `labels` を壊しません。**

### 適用範囲の拡大

`labels` は `layer1.nodes` にだけ書けます。
lag / vlan / vxlan / vrf / routing_neighbor などへ広げるかは先送りしています ([先送りした項目](decisions/deferred.md))。
リンク (`L1Link.labels`) は、リンクを分類で選ぶ用途が出るまで足しません ([ADR-0017](decisions/0017-sites-and-wan.md) D4)。

### 語彙の追加

`labels` は open-form のため、上記リストにない軸名を使っても mlndl コアは error を出しません。
新語彙を mlndl エコシステム全体で共有する場合は、このドキュメントへの Pull Request を送ってください。
mlndl の ADR は動かしません。

---

*参照: [ADR-0009](decisions/0009-membership-orthogonality.md) — D1・D2・D3 / [ADR-0003](decisions/0003-role-vocabulary.md) — 注釈側構成子の設計パターン*
