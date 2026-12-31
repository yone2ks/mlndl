# ADR-0031 / ADR-0032 Pass B レビュー (ネットワーク技術)

## 評価対象

- `docs/decisions/drafts/0031-netbox-adapter-contract.md`
- `docs/decisions/drafts/0032-netbox-mapping.md`
- 根拠資料: `docs/decisions/evaluations/netbox-adapter/p0-model-map.md`、`passa/summary.md`、`passa/a-*.md`、試し書き `passa/a1/`〜`a3/`

利用者が S1〜S11 を推奨どおりに決めた前提で、Pass A で見落としていた、または不足の疑いがあるネットワーク技術面を洗い出した。

---

## 技術的正確性

総合: 概ね △ (致命的な誤りは無いが、下記 1〜9 は Pass C で詰めるべき)。

### 1. D2 #28 (FHRP) — IPv4/IPv6 の二重エントリ化と priority の扱いが未記載 (△)

CLAUDE.md の `gateway_redundancy` の例では **IPv4 の VIP と IPv6 の VIP は別エントリ**で書く (「IPv4 と IPv6 は別エントリ。IPv6 の VIP はリンクローカル」)。一方 NetBox の FHRPGroup は 1 つに IPv4 VIP と IPv6 VIP を混在させられ、`protocol` も 1 つしか持たない。

- `vrrp3` はルーティング実装によっては v4 と v6 の両方を 1 グループで扱えるが、mlndl では **別エントリにばらす必要がある**。D2 #28 と D3 の表には「FHRPGroup に IPv4 と IPv6 の VIP が両方あるときは 2 エントリに展開」と書くべき。
- NetBox の `FHRPGroupAssignment.priority` を `gateway_redundancy[].priority` に写すこと、`FHRPGroup.group_id` を `group_id` に写すこと、`authentication_type` / `authentication_key` は捨てる (ADR-0022 粒度) ことが書かれていない。

### 2. D8 anycast gateway の判定条件が広すぎる (×)

**同じ IP が複数 IF に付き、IP の `role: anycast`** だけで `gateway_redundancy: [{mode: anycast_gateway}]` に写すと、次のケースを**誤検知**する:

- **Anycast loopback (anycast BGP / anycast DNS)**: 複数機器のループバックに同じ IP を `role: anycast` で付ける現実的な運用 (anycast DNS、L3 anycast サービス)。mlndl の意味 (SVI のゲートウェイ) とは違う。
- **MLAG の共有 VTEP アドレス**: NetBox の `role: anycast` は MLAG VTEP の共有 IP (secondary loopback) にも使われる慣行がある (ecosystem 報告 1-5 の近傍と Nautobot の例)。これは `layer2.vteps.address` に写すべきで、`gateway_redundancy` ではない。
- **Anycast RP (PIM-SM)**: 複数の RP ループバックに同じ IP。ゲートウェイではない。
- **VRF 違いで同じ IP**: NetBox は VRF ごとに IP の一意性を持つので、別 VRF で同じ `role: anycast` の IP が出る (サービス切り出し等)。VRF 境界を越えて 1 グループに畳むのは意味的に誤り。

**最小の条件補強案** (Pass C で D8 に書き足す):

1. 該当 L3 IF は **`attaches_to: {vlan: ...}`** (SVI) であること。NetBox 側で言えば **`type: virtual` かつ `parent` を持たない** Interface のうち、補足 YAML か推定で SVI と判定されたもの。
2. グループに含まれる全 IF の **`vrf` が一致**すること。食い違えば**グループを作らず捨てて報告**。
3. グループに含まれる全 IF は **別の L1 ノード**に属すること (同一ノードの 2 IF で同じ IP は NetBox 側のモデリング異常で、ADR-0011 D5 の単数 `ip` にも反する)。
4. 1〜3 を満たさない「同じ IP が複数 IF」は、**VTEP 候補として報告** (補足 YAML で VTEP に書けるヒント) + `gateway_redundancy` に写さず捨てる。

これらの条件は推定ではなく、NetBox の公式フィールドの値 (`assigned_object` の `type` / `vrf` / `device`) の読み。推定禁止の原則とも衝突しない。

### 3. D6 VC の改名規則 (△)

草案の `<name>-fpc<vc_position>` は **Junos 風** (fpc = Flexible PIC Concentrator)。実機の慣行とは:

| ベンダー | VC の実機名規則 | NetBox の実データで衝突が起きるか |
|---|---|---|
| Juniper Virtual Chassis (EX/QFX) | `ge-0/0/1` / `ge-1/0/1` (fpc<N> が既に名前に埋まる) | **衝突しない**。改名は不要 |
| Cisco StackWise (Catalyst) | `GigabitEthernet1/0/1` / `GigabitEthernet2/0/1` (スイッチ番号が名前に埋まる) | **衝突しない**。改名は不要 |
| Cisco VSS (6500/4500) | `Gi1/1/1` / `Gi2/1/1` (シャーシ番号が埋まる) | **衝突しない** |
| Aruba VSF (旧 HPE) | `1/1/1` / `2/1/1` (メンバー番号が埋まる) | **衝突しない** |
| Arista stack (EOS) | `Ethernet1` だがスタックは稀。member index 入りの名前規則なし | **衝突しうる** (Loopback0 / Management1 が全メンバーに) |
| Cumulus / SONiC (バーチャル的) | スタック製品では一般的でない | 衝突条件は装置依存 |

実際に衝突が起きるのは、ほぼ **各メンバー共通の擬似 IF** (`Loopback0`, `Mgmt0`, `null0`, `Vlan*`) に限られ、物理 IF での衝突は稀。したがって:

- `fpc<N>` の接頭辞は Junos の術語で、Cisco スタック / Arista では実機の設定にこの語は出ない。**一般名**として `-vc<pos>` (または `-pos<N>`) にするか、**device_type 別の規則**を補足 YAML で受けるのが整合する (ADR-0032 D6 の末尾で言及はあるが、既定を Junos 語にするのは強い仮定)。
- 多くの場合、NetBox 入力の時点でメンバー番号が名前に埋まっていれば**衝突は起きず改名不要**。改名規則を既定で発動させず、**衝突が起きた IF にだけ**発動するのが実態に合う (現状案もそう読めるが、D6 本文で明示したほうが安全)。

### 4. D6 VC の重大な危険 — NetBox の VC を使って MLAG/VSX を書いている現場 (×)

NetBox Issue #18796 (ecosystem 報告の表 2 1 行目) の維持者の見解でも「MLAG は VC ではない」と明示されているが、現実には混同して **MLAG ペア / VSX ペア / vPC ペアを VirtualChassis に入れている現場**が少なくない。次のベンダー実装は **絶対に VC に畳むべきでない**:

- **Aruba VSX** (ArubaOS-CX): 2 台の独立したコントロールプレーンを持ち、VLAN 状態だけ同期する。VC ではない。
- **Cisco Nexus vPC**: 2 台別装置。制御プレーン独立。VC ではない。
- **Arista MLAG**: 同上。VC ではない。
- **Cumulus MLAG (CLAG)**: 同上。
- **HPE Comware IRF**: これは実機では 1 装置扱いなので VC に畳んでよい (StackWise と同等)。

これらを VC で書かれると、アダプターが黙って 1 ノードに畳んだ結果、**mlndl 側で ES の脚が 1 ノードから出る**という矛盾になり、ADR-0023 D7 の「ES の `members` は機器がすべて別」の error で止まる。あるいは、ピアリンクが「ノード内のループ」になり気づきにくい。

**最小の補強案** (Pass C で D6 に書き足す):

- VC のメンバー Device に `role` が `leaf` / `tor` / `spine` 等で **ピアリンクらしき物 (互いを結ぶ L1 リンク) が存在**するときは、MLAG/VSX の疑いとして **止めて報告** (dropped ではなく fatal)。
- もしくは、VC メンバーの **DeviceType の Manufacturer**が Arista/Cisco Nexus 系かつ VC 人数 ≤ 2 で、member 間に直結のケーブルがあれば警告。

### 5. D4 `ipsec_vti` の条件 — 概ね妥当。補足が 1 点 (△)

5 条件は現実の VTI (route-based IPsec) の構造 (Cisco `interface Tunnel X` + `tunnel protection ipsec`、Junos `st0.N`、Linux `ip-xfrm interface`) をよく捉えている。

ただし:

- **policy-based IPsec (crypto map 方式)** は、NetBox 側で `ipsec-tunnel` を書いても terminating IF が virtual でなく IP も付かないので、条件 1 で弾かれる。結果「捨てて報告」になり、情報が落ちる。これは意図どおりだが、報告メッセージに「policy-based IPsec の疑い。mlndl にこの種別がないので捨てた」と出すのが親切。
- **GRE over IPsec** (GRE が外、IPsec が外装) は NetBox では `encapsulation: gre` + `ipsec_profile` で書かれるのが慣例。D2 #35 の「`gre` はそのまま」で受かるが、`ipsec_profile` を捨てることになる。これは ADR-0022 の粒度 (暗号ではなく経路) に合う。

### 6. D2 #30 L2VPN VNI 衝突 (△)

ecosystem 報告 1-6 のとおり NetBox の `L2VPN.identifier` には**一意制約がない**。同じ `identifier` の L2VPN が 2 つあると mlndl の VNI ユニーク性検査 (CLAUDE.md §バリデーション「VNI ユニーク性」) で error になる。D2 #30 でこれに触れていない。

**最小の補強案**: 「同じ `identifier` の L2VPN が 2 件以上あれば**止める** (dropped でなく fatal)。範囲内で起きたらアダプターが切り分けできない」の 1 行を #30 に足す。

### 7. D2 #9 `primary_ip` → ループバック L3 IF / Mgmt L3 IF (△)

草案は「ループバック L3 IF (または Mgmt の L3 IF)」と二択で書いているが、NetBox の `primary_ip4` は IPAddress FK で、その IPAddress の `assigned_object` が実 IF を指す。アダプターは **その assigned_object が指す IF の L3 IF に書けば一意に決まる**。両候補のどちらかを選ぶ余地はない。

**最小の補強案**: #9 の「既定の動き」を「写す (IPAddress.assigned_object が指す IF の L3 IF に紐づく)」と直す。ループバック / Mgmt の語は「よくある置き場所」の例示として括弧で残す。

### 8. D10 速度 — 片側に優先 `speed` なし + 片側に `speed` ありのケース (○)

「片側だけに `speed` があればそれを使う」で正しい。実機では NIC 側に speed を明示せず SFP 側に書くことが多く、片側だけで決まる状況は普通にある。

ただし **Ethernet メディアコンバータ** (両端 100G、中間 10G メディアコンバータが物理に挟まるケース) は NetBox に出ないので `link_speed` が実速度とずれる。これは mlndl 粒度の問題で、アダプター側の責任ではない。D10 に注記は不要。

### 9. D7 untagged_vlan.vid → サブ IF タグ (概ね ○、Q-in-Q の 1 行補足を推奨)

ベンダー実機の慣行:

| 装置 | サブ IF のタグ番号の書き方 | NetBox の慣行 |
|---|---|---|
| Junos (unit) | `unit 100 { vlan-id 100 }` | `virtual` IF の子に `untagged_vlan.vid: 100` |
| Cisco IOS/IOS-XE | `interface GigabitEthernet0/1.100` + `encapsulation dot1Q 100` | 同上 |
| Cisco NX-OS | subinterface は `.100` 命名が多い | 同上 |
| Arista EOS | `Ethernet1.100` + `encapsulation dot1q vlan 100` | 同上 |
| Linux / Cumulus | `eth0.100` | 名前にしか情報がない (ADR-0011 D11 で推定禁止) → `untagged_vlan.vid` を書く運用になる |

`untagged_vlan.vid` を値として読む判断は妥当。**Q-in-Q サブ IF** (NetBox 4.3+ の `qinq_role` + `qinq_svlan` / `type: virtual + q-in-q`) は mlndl の `stag_vlan_id` / `ctag_vlan_id` 予約語が未実装で先送りなので、ADR-0032 D7 または D3 の表に **「Q-in-Q サブ IF は捨てて報告」**の 1 行を足すのが安全。D2 #44 に「Q-in-Q は範囲外」とあるが、サブ IF × Q-in-Q の交差ケースは明示したほうがよい。

---

## 業界実装との対応

| 項目 | Cumulus Linux | Arista EOS | Cisco NX-OS | NetBox での書き方 | ADR-0032 の写像 |
|---|---|---|---|---|---|
| anycast gateway (D8) | `vlan 100 { address-virtual 00:00:5e:...; ip addr 10.0.0.1/24 }` | `ip virtual-router address 10.0.0.1` | `fabric forwarding anycast-gateway-mac`; `ip address 10.0.0.1/24` + `fabric forwarding mode anycast-gateway` | IP `role: anycast` + 複数 SVI に同 IP | D8 の判定は SVI 限定にすべき (上記 2) |
| MLAG peer / VSX / vPC | MLAG (旧 CLAG): `clagd-peer-ip` on bond | MLAG: `mlag configuration` block | vPC: `vpc domain` | NetBox は標準モデル無し (Issue #18796) | ADR-0031 D8 の補足 YAML (`layer1.ethernet_segments`) |
| VC (Junos VC / StackWise / VSS) | - (Linux は装置のまとまり無し) | ほぼ使わない | VSS / StackWise (旧式) | VirtualChassis + vc_position | D6 (多くは衝突せず改名不要)  |
| VTI (route-based IPsec) | strongswan + vti IF | `interface Tunnel10` + `tunnel protection ipsec` | 同 Cisco 系 | Tunnel `ipsec-tunnel` + 終端 IF `type: virtual` | D4 (条件 1-5 で OK) |
| サブ IF 802.1Q | Linux vlan: `swp1.100` | `Ethernet1.100 + encapsulation dot1q` | `interface Eth1/1.100 + encapsulation dot1Q 100` | `type: virtual + parent + untagged_vlan` | D7 (OK) |
| EVPN VXLAN (L2VNI) | FRR + vxlan-vni | `vxlan vlan 100 vni 10100` | `vlan 100 vn-segment 10100` | L2VPN `type: vxlan-evpn` + Termination(VLAN) + identifier | D2 #30 (OK、ただし VNI 衝突検査が必要) |
| L3VNI (Symmetric IRB) | FRR + l3vni | `vrf instance tenantA + vni 50001` | `vni 50001 l3`; VRF 内 | NetBox に明示なし | D2 #32 補足 YAML (OK) |

VSX / vPC / MLAG は NetBox のコアに標準モデルがなく、Issue #18796 の維持者の助言 (タグ/カスタムフィールド) にも標準名はない。補足 YAML が正解というアダプター設計は、業界標準の慣行に逆らわない。

---

## 危険な未定義動作

### 危険度 高

1. **VSX / MLAG ペアを VirtualChassis に書いている現場を、アダプターが黙って 1 ノードに畳む** (上記 4)
   - 結果: ES の脚が 1 ノードから出る / ピアリンクがノード内に消える。mlndl 側の整合性の error の原因が「NetBox のモデリング誤り」まで遡らないと分からない。
   - 最小対策: D6 に「VC メンバー間に直結の L1 リンクがあるときは MLAG 疑いで**止めて報告**」の判定を 1 項追加。

2. **anycast loopback / VTEP 共有 IP を anycast gateway に誤変換** (上記 2)
   - 結果: VTEP が消え、loopback が勝手に gateway_redundancy に入り、L3VNI の経路が壊れる。
   - 最小対策: D8 の条件に「SVI 限定、同一 VRF、別 L1 ノード」を追加。

### 危険度 中

3. **FHRPGroup の IPv4/IPv6 混在**: D2 #28 で mlndl の 2 エントリ展開を書き忘れると、IPv4 VIP だけ、または IPv6 VIP だけで出てしまう。
4. **L2VPN.identifier の衝突**: NetBox で同じ VNI を 2 L2VPN に書かれると mlndl の VNI ユニーク性で止まる。アダプターで先に検出して止める方が、原因の切り分けが明確。

### 危険度 低

5. **policy-based IPsec の静かな捨て**: D4 の条件を満たさない `ipsec-tunnel` は捨てられる。報告に「policy-based IPsec の疑い」を明示するだけでよい。
6. **Q-in-Q サブ IF**: D7 に明示がなく静かに `untagged_vlan.vid` だけ読んで ctag を落とす可能性。「Q-in-Q サブ IF は捨てて報告」の 1 行を D7 または D3 に追加。

---

## 不足の指摘 (最小追加案)

| # | 不足 | 位置 | 最小追加案 |
|---|---|---|---|
| F1 | FHRP IPv4/IPv6 の 2 エントリ化・priority・group_id の明記 | ADR-0032 D2 #28 | 「FHRPGroup に IPv4 と IPv6 の VIP が両方あるときは `gateway_redundancy` に 2 エントリ。`group_id` は FHRPGroup.group_id、`priority` は FHRPGroupAssignment.priority。認証は捨てる」 |
| F2 | anycast gateway の判定条件に SVI / VRF 一致 / 別ノードを追加 | ADR-0032 D8 | 「`role: anycast` + 同じ IP が複数 IF **かつ 全 IF が SVI (attaches_to: {vlan:}) かつ 全 IF の `vrf` が一致 かつ 全 IF が別の L1 ノード** のとき `anycast_gateway` に写す。そうでなければ **VTEP 候補として報告** し `gateway_redundancy` には写さない」 |
| F3 | VC で MLAG/VSX 疑いの検出 | ADR-0032 D6 | 「VC のメンバー Device 間に直結の L1 リンクがあれば MLAG/VSX の疑いとして**止めて報告**。VC の慣行では member 間に直結ケーブルは入らない」 |
| F4 | L2VPN.identifier の重複 | ADR-0032 D2 #30 | 「同じ `identifier` の L2VPN が範囲内に 2 件以上あれば**止める** (NetBox は一意制約がないが mlndl の VNI は一意)」 |
| F5 | `primary_ip` の写し先を `assigned_object` で明示 | ADR-0032 D2 #9 | 「既定の動き: 写す (IPAddress.assigned_object が指す IF の L3 IF に紐づく。ループバックか Mgmt かはデータが決める)」 |
| F6 | Q-in-Q サブ IF | ADR-0032 D7 または D3 | 「サブ IF が Q-in-Q (qinq_role / qinq_svlan が付く) のときは**捨てて報告** (mlndl の ctag/stag は先送り)」 |
| F7 | VC の改名規則を device_type ごとに受けられる既定にする | ADR-0032 D6 | 既定を `-fpc<N>` でなく `-vc<pos>` の一般名に。Junos 等の実機語を使いたい利用者は補足 YAML の `vc_rename` で上書き。「衝突が起きた IF にだけ発動」の明示 |
| F8 | labels の値形式を slug に統一するか決める | ADR-0032 D2 #1〜#4 | #1 は slug、#2 は name、#4 は未指定。**labels の値は slug を既定にし、slug がなければ name にフォールバック**を全軸で統一 |

ADR-0031 本文の変更は不要 (D11-2 は別 ADR 送りが妥当)。ADR-0032 の D2・D3・D6・D7・D8 の文言修正が中心。

### SVI 間 IP 重複 (D11-2) の別 ADR への引き継ぎ

技術的な判断材料として、`mlndl-spec-architect` に次を引き継ぐ:

- **同じ VRF + 同じ VLAN (または同じ L2VNI の広域ブロードキャストドメイン) + 同じ IP、ゲートウェイ冗長記述なし**: **error** が妥当。ARP の重複応答で壊れる。
- **同じ VRF + 違う VLAN + 同じ IP**: 例外的な PBR / loopback anycast があり warning に留めるべき。
- **違う VRF + 同じ IP**: 検査しない。VRF 境界で分離する運用は正常。
- `gateway_redundancy` 有りの場合の一致検査は現行で動いているので、**無しの場合の duplicate だけ**を補完する形になる。

### secondary IP (別 ADR-0033 候補) の優先度

現代 DC 技術での出現頻度 (私見):

- **Spine-leaf + EVPN** (現代 DC の主流): **ほぼ出ない**。/31 P2P + 単一 SVI の構成が標準。
- **エンタープライズキャンパス / 旧式 L3 スイッチ**: 普通に出る (SVI に 2〜3 subnet を同居させる旧設計、移行期の多重サブネット)。
- **ISP / PE ルーター**: よく出る (顧客の移行、ロードバランサ VIP、サービス収容)。
- **WAN / Firewall**: 普通に出る (NAT の dual-homed、冗長 VIP)。

捨てて失うもの: サブネット単位の到達可能性。`derive.vlan_endpoints` の SVI のサブネット判定で、secondary にいる host の IP が範囲外になる。中規模 DC には影響少、エンタープライズ環境では痛い。

**優先度の判定: 中**。1.0 を遅らせず、1.x の加算として ADR-0033 で扱うのが妥当 (ADR-0031 D11-1 の判断と一致)。Pass B の試し書きで、NetBox 由来のデータに secondary がどれくらい出るか統計を取るのを推奨。

---

## 過剰の指摘

草案 2 本で技術観点から「削除・統合可能」と思える冗長性は少ない。小さな整理候補:

- **D3 の「SVI かどうか は補足で明示」**: D2 #19 と D3 の該当行で重複。片方にまとめてもよい (dsl-designer 判断)。
- **D4 の条件 4 と 5**: 「両端が 1-3 を満たす」と「片側だけ」の 2 文に分けるより、「片側 → `destination_ip`、両側 → `destination_interface`」の 1 文のほうが読みやすい (軽微)。
- 技術上は過剰と断定できるものはなし。

---

## 推奨

1. ADR-0032 D8 の anycast 判定条件に **SVI / 同一 VRF / 別ノード** の 3 条件を足す (**最重要**、誤変換リスクが高い)。
2. ADR-0032 D6 に **VC メンバー間の直結 L1 リンクで MLAG/VSX 疑いを検出して止める** 規則を足す (次点)。
3. ADR-0032 D2 #28 (FHRP IPv4/IPv6 の 2 エントリ化・priority) と #30 (identifier 衝突停止) と #9 (assigned_object 明記) を 1 行ずつ補強。
4. ADR-0032 D7 または D3 に **Q-in-Q サブ IF は捨てて報告** の 1 行を追加。
5. 残り (F7 改名規則・F8 labels の値形式) は informative の整理。Pass B の試し書き (VC の demo data 4 件・NetBox の実データ) で衝突が実際に起きるかを確かめてから本文の文言を決める。

ADR-0031 本文の修正は不要。ADR-0032 D2〜D8 の「怖いケースを 1 行ずつ足す」小さな補強で、Pass C に進める段階にあると判断する。

危険な未定義動作 (VSX を VC で畳む、anycast loopback を gateway に誤変換、L2VPN.identifier 衝突、FHRP IPv4/IPv6 の片方欠落) は `mlndl-spec-architect` に引き継ぎ、ADR-0032 の D6 / D8 / D2 #28 / D2 #30 の補強で解決する方針を推奨。
