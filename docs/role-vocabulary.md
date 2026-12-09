# mlndl role 語彙リファレンス

> **ステータス: Informative (参考情報)**
>
> このドキュメントは ADR-0003 (Pass C2) D6 に基づく informative リファレンスです。
> mlndl コアのバリデーターはこのドキュメントを参照せず、`role` 値域チェックを行いません。
> ndl-viz の**既定スタイル適用**および ndl-viz / ValidationPlugin の語彙チェックは、
> このドキュメントの推奨語彙を前提とします。

---

## 推奨語彙 (CANONICAL_ROLES)

以下の 10 語が推奨値として定義されています。`src/mlndl/constants.py` の `CANONICAL_ROLES` と同一の語彙です。

| role | 意味 | 想定 implementation | 備考 |
|------|------|---------------------|------|
| `spine` | Clos ファブリックのスパイン層。スパイン同士の水平接続を持たない | vm / physical / container | Spine-Leaf DC ファブリックの上位層 |
| `leaf` | Clos ファブリックのリーフ層。サーバー・ストレージへのアクセス段 | vm / physical / container | Spine-Leaf DC ファブリックの下位層 |
| `core` | エンタープライズ/SP コアレイヤ。高速転送専用 | physical | エンタープライズ 3-Tier / SP コアバックボーン |
| `border` | AS 境界ルーターまたは DC エッジ。外部 BGP を終端 | physical / vm | ASBR / DC Border-Leaf 兼用 |
| `server` | エンドホスト。アプリケーション・サービスを稼働させる | physical / vm / container | ベアメタル・仮想マシン・コンテナノード |
| `firewall` | L2〜L7 のトラフィック検査・制御デバイス | physical / vm | NGFW・L4 ACL デバイス・透過型 FW を含む |
| `load-balancer` | L3〜L7 の負荷分散デバイス | physical / vm / container | F5 / Citrix / NGINX / ECMP ルーター |
| `hypervisor` | Type-1 / Type-2 ハイパーバイザを提供するホスト | physical / vm (ネステッド) | ⚠️ `implementation: container` との組み合わせは **normative error** (ADR-0004 D-1) |
| `management` | アウトオブバンド管理ネットワーク専用デバイス | physical / vm | Jump host / Bastion / OOB スイッチ |
| `vswitch` | ホストの中で VM・vmk・コンテナのフレームを転送する実体 (vSS、vDS のホストごとのインスタンス、Hyper-V の Virtual Switch、Linux bridge、OVS の bridge) | 書かない | `attaches_to` でホストに載せ、`implementation` と `device_type` は書かない。書き方は [ADR-0030](decisions/0030-vswitch-as-node.md) |

---

## 慣習表記

- **文字セット**: 小文字英数字とハイフンのみ (`^[a-z][a-z0-9-]*$` に準拠)
- **ハイフン区切り**: 複合語はハイフンで接続 — 例: `load-balancer`、`route-reflector`
- **アンダースコア不使用**: `load_balancer` ではなく `load-balancer`

---

## ndl-viz スタイル適用ポリシー

| 状況 | ndl-viz の動作 |
|------|---------------|
| role が上記 10 語に一致 | 対応する既定スタイル (アイコン・色・配置) を適用 |
| role が 10 語以外 (例: `tap-aggregator`) | 汎用アイコンで、role の文字列をそのまま表示する。色は文字列から決める (同じ文字列は同じ色) |
| role が未設定 (`null`) | フォールバックスタイルを適用。警告は出力しない |

---

## NetBox DeviceRole slug 対応表

NetBox から mlndl YAML に変換する際のアダプター参照表 (informative)。

> **注意 (NetBox 4.3 以降)**: DeviceRole に `parent` が入り、slug の一意は `(parent, slug)` になった。親の違う同じ slug の DeviceRole がありうる。アダプターは slug をそのまま `role` に写す ([ADR-0032](decisions/0032-netbox-mapping.md) D2)。DeviceRole の階層は写さない。要るなら `labels` で軸を作る

| NetBox DeviceRole slug (慣用例) | 推奨 mlndl role | 備考 |
|-------------------------------|----------------|------|
| `spine`, `spine-switch` | `spine` | そのまま利用 |
| `leaf`, `leaf-switch`, `top-of-rack`, `tor` | `leaf` | ToR は位置概念であり論理 role 軸では `leaf` と同義 |
| `core`, `core-router` | `core` | |
| `border`, `border-router`, `asbr`, `border-leaf` | `border` | |
| `server`, `bare-metal` | `server` | |
| `firewall`, `ngfw`, `fw` | `firewall` | |
| `load-balancer`, `loadbalancer`, `lb` | `load-balancer` | |
| `hypervisor`, `esxi-host`, `kvm-host` | `hypervisor` | |
| `management`, `mgmt`, `oob` | `management` | |
| その他 / 未知 | そのまま転写 (warning 出力を推奨) | アダプターが `warning` を記録し mlndl role に渡す |

---

## 推奨しない語彙

以下は推奨語彙に含みません:

| 語彙 | 理由 | 代替表現 |
|------|------|---------|
| `dvswitch` | vDS もフレームを転送するのはホストごとのインスタンス。複数のホストにまたがる 1 つの箱に書くと、ホストどうしが L2 で直結しているように読める | ホストごとに `vswitch` を書く ([ADR-0030](decisions/0030-vswitch-as-node.md) D2) |
| `isp`, `carrier-network`, `transit`, `cloud` (事業者網の箱として) | 狭い (`isp` はインターネット、`carrier-network` は通信事業者に寄る)、または別の意味と衝突する (`transit` は BGP の transit) | `provider-network` (ADR-0017 D3) |
| `eor` (End of Row) | 物理配置概念であり論理 role 軸と直交 | `leaf` または `core` で表現 |
| `router` | 機能ではなく実装タイプ。`border`/`core` 等で役割を示すほうが明確 | — |

---

## informative 慣用語彙: エンタープライズ 3-Tier キャンパス

DC Clos ファブリック (spine/leaf) とは別に、エンタープライズ キャンパスでは
**Core / Distribution / Access** の 3 階層モデルが Cisco 由来で広く使われます。
これらは CANONICAL_ROLES には含めません (ADR-0003 C2 のオープン語彙方針を維持) が、
ndl-viz は既定スタイルを用意しており、慣用語として推奨します。

| 語彙 | 階層 | 役割 | 備考 |
|------|------|------|------|
| `core` | 最上位 | バックボーン / L3 終端 | CANONICAL にも含まれる |
| `distribution` | 中間 | 集約 / L2-L3 境界 / FHRP (HSRP/VRRP) 終端 | — |
| `access` | エッジ | ホスト収容 | — |

> **注意 (用語の揺れ)**: ベンダーにより中間層を `aggregation` と呼ぶ場合があります
> (Arista/Juniper 等)。`aggregation` は「リンク集約 (LAG)」「経路集約 (route aggregation)」
> とも衝突しうるため、3-Tier 文脈では **`distribution` を推奨**します。
> また Cisco 3-Tier の `distribution` は L2/L3 境界の集約層であり、ホスト収容は `access`
> です。中間層を `distribution`、ホスト収容層を `access` と命名してください。

---

## informative 慣用語彙: グルーピングの箱

ADR-0009 と drafts/0008 (Draft) で、クラウド・オンプレの「箱」をノードとして表現する方針を立てた。箱への所属を書く `parent` はまだない ([先送りした項目](decisions/deferred.md))。事業者網の箱 (`provider-network`) は ADR-0017 で使っている。
箱の種別も `role` が担うため、以下を慣用語彙として推奨する。CANONICAL_ROLES には含めない
(ADR-0003 C2 のオープン語彙方針を維持)。

| 語彙 | 意味 | 備考 |
|------|------|------|
| `vpc` | クラウドの論理ネットワーク境界 | AWS VPC / Azure VNet / GCP VPC / OCI VCN の総称 |
| `subnet` | VPC 配下のサブネット | ⚠️ クラウドの subnet は **L2 ブロードキャストドメインではない** (BUM 不在、L3 のみ)。`broadcast_domain` クエリは `location: cloud` の subnet を L2 ドメインと誤認しないこと |
| `pod` | Clos ファブリックの物理増設単位 | 下記の注意を参照 |
| `tenant` | テナント (管理・課金の単位) | 1 tenant ⊃ 複数 VPC。ただし AWS RAM の subnet sharing により 1 VPC ⊃ 複数 tenant も実在するため、階層は多対多になりうる |
| `gateway` | 境界ゲートウェイ | 種別は `kind: internet-gateway` / `nat-gateway` / `transit-gateway` 等で細分 |
| `provider-network` | 自社の外の事業者網 (IP-VPN・広域イーサ・インターネット・閉域接続など) | [ADR-0017](decisions/0017-sites-and-wan.md) D3。サービスの種類は `role` で分けず `name` に書く。`implementation` と `labels.site` は書かない。箱の中 (L3 IF) は書かない (規約。validator は検査しない)。ndl-viz は雲で描く |

> **⚠️ `role: pod` の意味制約 (strongly recommended)**
>
> `role: pod` は **Cisco PoD (Point of Delivery) 型の、オンプレ Clos ファブリックの物理増設単位**を指す。
> ACI Multi-Pod / Facebook F4-F16 の pod / Juniper IP Fabric の pod と同じ意味である。
>
> - **Kubernetes Pod ではない**
> - クラウド VPC / VNet / tenant を表現するのに使わない
> - 配下 (`parent: pod-*`) は物理機器 (leaf / spine / server / rack) を想定する
>
> `labels: {pod: pod-tokyo}` として分類軸に使う場合も同じ意味制約が適用される
> (`docs/label-vocabulary.md` 参照)。

---

## informative 慣用語彙: EVPN Multi-Site の境界

EVPN Multi-Site で、サイトの中とサイトのあいだ (DCI) の 2 つのオーバーレイのドメインで VXLAN を終端する機器を指す語。
推奨語彙 (CANONICAL_ROLES) には含めない (ADR-0003 C2 のオープン語彙の方針) が、慣用の語として推奨する。mlndl のコアは `role` の値を読まない。

| 語彙 | 意味 | 備考 |
|---|---|---|
| `border-gateway` | EVPN Multi-Site の境界に置き、サイト側と DCI 側の両方で VXLAN を終端する機器 (境界ゲートウェイ、BGW) | NX-OS の Multi-Site BGW など。BGW かどうかは `overlay_domains` の構造 (2 つのドメインに VTEP を持つ機器) から導くので、`role` の値に頼らない ([ADR-0029](decisions/0029-overlay-domains.md) D9)。BGP と紛らわしいので `bgw` は値に使わない |

## 将来の拡張

`role` は open-form (ADR-0003 D1) のため、上記リストにない語彙を使っても mlndl コアは error を出しません。

新語彙を mlndl エコシステム全体で共有する場合は、このドキュメントへの Pull Request を送ってください。mlndl の ADR は動かしません。

---

*参照: [ADR-0003](decisions/0003-role-vocabulary.md) (Pass C2) — D1・D4・D6*
