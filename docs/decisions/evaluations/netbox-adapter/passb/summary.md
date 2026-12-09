# NetBox アダプター Pass B のまとめ

6 つのエージェントの Pass B (横断の評価) と試し書き b1〜b7 を並べ、一致した所・報告の中の誤り・利用者に決めてもらう所を整理する。各報告は同じディレクトリの `b-*.md`、試し書きは `b1/`〜`b7/` と [README.md](README.md)。2026-12-09 に作った。

6 つとも **草案 2 本の骨組みを退ける意見はなく、Pass A の決定 S1〜S11 を覆す事実も見つからなかった**。直す所は、NetBox の事実に合わせる書き直し (ecosystem)、危ない写像の条件の補い (network-tech)、語と参照の直し (linguist・spec-architect)、補足 YAML の合成の規則の詰め (dsl-designer・example-author)。スキーマ・validator・エクスポーターの変更は、§4 の P1 を除いてゼロのまま。

## 1. 試し書きの検査の結果

統合のときに `python -m mlndl validate --strict` で確かめた。

| ファイル | 想定 | 実際 |
|---|---|---|
| `b1/b1.yaml`・`b1/b1-grown.yaml` | valid | **OK** |
| `b2/b2-separate.yaml`・`b2-collide.yaml`・`b2-no-vc-name.yaml` | valid | **OK** (ただし b2-no-vc-name は NetBox では起きない。§3) |
| `b3/b3.yaml` | valid | 書いたままでは IPv4 の誤記 2 件 (`10.1.300.1/24`・`10.1.400.1/24`) で error。**30 / 40 に直して OK**。JSON も合わせて直した |
| `b4/b4.yaml` | valid (陰性 2 の「SVI 間で同じ IP、冗長なし」も何も出ない) | 同じ誤記 (`172.16.300.1/24`) を直して **OK**。陰性 2 は想定どおり何も出ない → ADR-0034 の候補の根拠 |
| `b5/b5-core-only.yaml`・`b6/b6-netbox.yaml` | warning (SVI の紐づけ忘れ) | **想定どおり**: 各 2 件の warning が `--strict` で error |
| `b5/b5-supplemented.yaml`・`b6/b6-merged.yaml` | valid | **OK** |
| `b5/b5-supplement.yaml`・`b6/b6-supplement.yaml` | 補足ファイル (mlndl の YAML ではない) | mlndl では読めない (`ndl_version` がない・`netbox:` が未知のキー)。補足は mlndl に渡さず、アダプターが読むものなので想定どおり |
| `b7/b7.yaml` | valid (device なしの VM はノードと vNIC だけ) | **OK**。線のない vNIC には何も出ない |

## 2. 一致した所 (Pass C でそのまま直す)

### 2-1. NetBox の事実に合わせる (ecosystem が原文で確かめ、他の担当と矛盾しない)

1. **D7 (S7) サブ IF のタグ**: NetBox は `mode` がない IF に `untagged_vlan` を書けない (`clean()` で error、`save()` で消える)。読む条件を「`mode` が `access` / `tagged` / `tagged-all` で `untagged_vlan` がある」とし、**`q-in-q` のサブ IF は捨てて報告** (network-tech F6 と一致)。`mode: tagged` + `tagged_vlans` 1 件の形も読めるようにする案 (ecosystem) は加算として Pass C で判断
2. **D6 (S6) VC の止める条件**: NetBox 4.7 の `VirtualChassis.name` は必須なので、「VC.name → master.name → 止める」の 2 段目以降には届かない。ノード id は常に VC.name から決め、**master がないとき** (master は任意) は master から取る値 (`primary_ip`・`labels.site`・`device_type`) を決める段で止める。`vc_position` は NetBox がメンバーに必須にしている
3. **D5 (S5) VLAN Group の slug**: 一意制約は `(scope_type, scope_id, slug)` で全体では一意でない。Group 付きの VLAN は「scope の slug + Group の slug」にし、それでも衝突すれば `-N`。Rack・Cluster が slug を持つかは未確認なので「slug があれば slug、なければ name を ADR-0002 D6 で正規化」と書く
4. **D1 の誤り**: Interface の `label` は物理の表示名で、**`name` に写さない** (ADR-0011 D3・D2 #10 と矛盾していた)。CircuitTermination に `role` はない (行から消す)。IP の role は 8 値 (`loopback` / `secondary` / `anycast` / `vip` / `vrrp` / `hsrp` / `glbp` / `carp`)。VLAN の `role` は `ipam.Role` への FK (機能の分類) で、タグの用途ではない。`platform` の行の参照は「D4 の表」ではなく D2 #7 (linguist)
5. **D2 #17** の「4.2.5 から `tagged-all` + `tagged_vlans` を拒否」は原文で見つからなかった → 未確認と書き直す
6. **D10**: 回線の L1 リンクの速度に CircuitTermination の `port_speed` を使ってよい (単位は未確認)。`xconnect_id` / `pp_info` は `description` の材料
7. **D3**: `type` を先に見て、parent の有無だけでサブ IF と判定しない (channel 副 IF も parent を持つ)。サブ IF の parent が LAG なら `{lag:}` (example-author)。Interface の `bridge` フィールドが付いた IF は写さず報告

### 2-2. 危ない写像を止める (network-tech・ecosystem・example-author)

8. **D8 (S8) anycast gateway の判定を狭める**。3 者の指摘をまとめて、写す条件を次の 5 つすべてとする
   - 同じアドレス (ホスト部) の IPAddress の行が 2 つ以上あり、**すべての行が `role: anycast`** (`vip` / `vrrp` などが混じれば写さない)
   - どの行の IF も SVI (補足で `{vlan:}` に結んだもの) か routed の L3 IF で、`attaches_to` のない L3 IF (ループバック) を含まない
   - すべての IF の `vrf` が同じ
   - すべての IF が別の L1 ノード
   - プレフィックス長がそろう (食い違えば止める)

   ループバックで当たったものは捨てず「**VTEP の共有アドレスの候補**」として報告し、補足 YAML の `layer2.vteps` への橋渡しにする。アダプターが VTEP を自分で作ることはしない (推定になる)
9. **D2 #28 FHRP**: FHRPGroup に IPv4 と IPv6 の VIP があれば `gateway_redundancy` の 2 エントリに分ける。`group_id` は FHRPGroup の、`priority` は FHRPGroupAssignment の。認証は捨てる (ADR-0022)
10. **D2 #30 L2VPN**: `identifier` に一意制約はない。範囲の中に同じ `identifier` の L2VPN が 2 つあれば止める (mlndl の VNI の一意性の error より先に、原因を NetBox の側で示す)
11. **D2 #9 `primary_ip`**: IPAddress の `assigned_object` が指す IF の L3 IF に写せば一つに決まる。「ループバック / Mgmt」は例示にする
12. **D4**: policy-based IPsec の疑いで捨てたときは報告にそう書く

### 2-3. 補足 YAML と冪等性 (dsl-designer・example-author)

13. **全置換の単位はエントリの id ごと** (区画ごとではない)。区画名で書いたエントリが同じ id の NetBox 由来のエントリを丸ごと置き換える
14. **補足で消す手段は 1.0 では入れない** (NetBox 側で消すか、D9 の skip の CF で)。JSON Merge Patch の `null` は「書かない」と紛れる
15. 補足は NetBox 由来でない新しい id を足せる (VTEP・ES・vSwitch はこれが本線)。**同じ SVI の結び付きを区画名側 (全置換) と専用の形の両方に書いたら、区画名側が勝つ** (b6)。専用の形は「既存のエントリに結び付き・タグを足すだけ」
16. 衝突の `-N` は `-2`・`-3`… (NetBox の PK の昇順で 2 つ目から)。スコープなしの VLAN とスコープ付きの VLAN が同じ vid で衝突したときは、スコープなしの方が `vlan-<vid>` のまま残り、片方だけに接尾辞が付く非対称を許す (b1-grown の vid 900)。**NetBox のデータが育つと id が変わる** (b1-grown の `vlan-500` → `vlan-500-east-dc`) ことを Consequences に実例で書く。補足が旧 id を指していて、どちらの新 id に結ぶか決まらなければ止める
17. `transform` の入力に設定 (CF 名など) が入る: `transform(ir, supplement, config)`。IR は加算なら `mlndl-netbox-ir/1` のまま、破壊的な変更で `/2`
18. 並び順の規則 (D10) に `meta.netbox.*` のキーの順も入れる

### 2-4. ADR の文面 (spec-architect・linguist)

19. ADR-0031 D11-6 と ADR-0032 D1 の「名前で推定しない」の根拠は **ADR-0011 D3 と D11** の両方を挙げる (D11 は分類、D3 は「`name` は参照ではない」)
20. ADR-0031 D11-2 (SVI 間の IP 重複は別 ADR) に、ADR-0027 D3 により 1.x で既存の `ip` に足せるのは warning までになる見込み、を 1 行
21. ADR-0031 Consequences に「アダプターの実装の細部は `mlndl-netbox` のリポジトリを作るときにそちらへ移す」
22. ADR-0017 D1 の加筆は、既存の文の「趣旨」を読み替える書き方をやめ、「**D1 加筆**: アダプター経由では NetBox の Site の slug を書く。手書きは id 文法に合わせた短い名前を勧める。同じトポロジーで slug と手書きの名前を混ぜると同じサイトが別の枠に分かれる」と新しい規約として足す (linguist の文。spec-architect の「使ってよい」は既定かどうかが曖昧)
23. slug では表示名 (`Tokyo DC`) が消えるので、`meta.netbox.sites: {<slug>: <name>}` を出す (ecosystem。`meta.netbox.*` の中なので言語の変更は要らない)
24. 草案の中の表記をそろえる: 「補足 YAML」(ファイル) と「補足」(補足 YAML・CF・Tag の総称) を分ける。README の「対応表」を「写像の表」に。日本語の動詞 (止める / 捨てて報告 / 黙って捨てる) と報告の語の対応を D5 の表に
25. ADR-0032 D1 の語の衝突の表に `location` / `tag` / `prefix` / `termination` / `vlan_id` を足し、`tenant` / `site` / `cluster` / `circuit` は表の下の段落に

## 3. 報告の中の誤り (統合で直した・採らなかったもの)

- **linguist §5**: 「D2 #10 に『Interface の `label` を mlndl の `name` に写す』を明示」は誤り。NetBox の `label` は物理の表示名で、ecosystem が原文で確かめた (§2 の 4)。採らない
- **network-tech F3**: 「VC のメンバーどうしに直結の L1 リンクがあれば MLAG / VSX の疑いとして止める。VC の慣行ではメンバー間に直結ケーブルは入らない」は誤り。Junos の Virtual Chassis・StackWise・VSF はメンバーどうしをスタック (VCP) のケーブルで直結するのがふつうで、NetBox にそのケーブルを書く現場もある。この条件では正しい VC が止まる。危険 (MLAG のペアを VC に入れた現場を黙って 1 台に畳む) の指摘そのものは正しいので、§4 の P4 で扱う
- **example-author b2-no-vc-name**: 「VC.name が空」は NetBox 4.7 では起きない (§2 の 2)。見本は残し、Pass C の D6 の書き直しで「起きない」と注記する。報告の語を `inferred` にしているのも、`inferred` は既定で出さない語なので合わない (§4 の P2)
- **example-author b3・b4**: IPv4 の誤記 (§1)。直した。README の「利用者が後で validate する」も、統合で回したと直した
- **spec-architect §3 (a)**: 「warning に code を付けて選択的に抑える仕組み (ADR-0027 D4 の 1.x 加算)」の参照は誤り。ADR-0027 D4 は「`--strict` が約束するのは、そのバージョンの warning を error にすることだけ」で、warning の code の仕組みは書いていない。また §2 の S6-2 の加筆案は改名を「`inferred` に準じる扱い」としているが、`inferred` は既定で出さない語 (P2 で扱う)
- **dsl-designer §3**: 「ADR-0011 D11 (2026-11-xx の追記)」の日付は ADR-0011 では 2026-10-24。結論には影響しない

## 4. 割れた論点と決定

**2026-12-09、利用者が P1〜P6 をすべて推奨どおりに決めた**。P2・P3 は Pass A の決定 S4・S6-2 を改める (S4 の 4 語に `transformed` を足す。S6-2 の `-fpc<N>` を `-member<N>` に)。P1 は 1.0 の前に入れる validator の変更 (SVI の紐づけ忘れを info に) になる。

| # | 論点 | 案と立場 | 決定 (推奨どおり) |
|---|---|---|---|
| **P1** | SVI の「紐づけ忘れ」warning (`attaches_to` がなく `name` に `vlan` を含む。`src/mlndl/validator.py` の SVI の検査) と、補足なしのアダプターの出力が `--strict` で落ちる件 | (1) 残し、アダプターの CI では `--strict` を既定にしない (spec-architect。手書きの紐づけ忘れを拾える検査がほかにない、D11 が禁じるのは分類で、合図に `name` を見ることまでは禁じていない) / (3-A) 削除 (dsl-designer。D11 と食い違う) / (3-C) info に下げる (linguist。手書きの人への助けは残り、`--strict` では落ちない) | **(3-C) info に下げる**。手書きの合図は残り (spec-architect の懸念に応える)、`name` を見た判定を `--strict` で落ちる強さで使わない (D11 の趣旨)。ADR-0027 D2 の「検査を緩める」で 1.x でも許される。1.0 の前に入れるなら Pass C で ADR-0011 への加筆として扱う。**スキーマ・validator の変更ゼロの方針から外れる唯一の項目** |
| **P2** | 報告の語に「書き換えた」を足すか (S4 の 4 語への加算) | 4 語のまま。VC の改名などは報告に書くだけ (spec-architect は `inferred` に準じる扱い) / 5 語目に `transformed` を足し、既定で出す (linguist) | **`transformed` を足す**。VC の改名・VLAN id の接尾辞・`untagged_vlan` をタグとして読んだ・`role: anycast` を anycast gateway に写した、の 4 つは情報を落としても推定してもいない。`inferred` (既定で出さない) に入れると既定で見えなくなり、`dropped` では情報が落ちたと読める |
| **P3** | VC で同名の IF の改名の接尾辞 (S6-2 の `-fpc<vc_position>` の見直し) | `-fpc<N>` のまま (S6 の決定) / `-member<N>` (linguist) / `-vc<N>` (network-tech) | **`-member<N>`**。`fpc` は Junos の語で、StackWise・VSF・Arista では機器の上に出ない。ADR-0011 D3 の例外として、どの機器にもない語を埋めるなら中立な語がよい。NetBox の `vc_position` (メンバーの位置) とも合う。発動は同名の IF にだけ (network-tech・example-author の指摘。Junos・StackWise・VSS・VSF の物理 IF は名前にメンバー番号が入っていて衝突しない) |
| **P4** | MLAG / VSX / vPC のペアを NetBox の VC に入れている現場 | メンバー間の直結で検出して止める (network-tech。§3 のとおり誤検知する) / 検出しない | **自動では検出しない**。ADR-0031 D8 の補足 YAML に「畳まない VC」を名前で並べる口 (例: `netbox.vc_unfold: [<VC の name>]`) を足し、畳まなければメンバーを別々のノードとして出す。ES の検査 (同じ機器の脚が 2 つ) で止まったときは、アダプターの報告に「VC に MLAG のペアを入れていないか」の案内を出す。ADR-0032 D6 に注意として書く |
| **P5** | 補足 YAML の専用の形のキー名と置き場所 | `netbox:` 区画に `svi_bindings` / `subinterface_tags`、NetBox の対象は `{dcim.interface: 12345}` (dsl-designer。example-author も `netbox:` 区画で書いた) / トップに `svi_vlans` / `subinterface_vlan_ids`、`{netbox: {model, pk}}` (linguist) | **`netbox:` 区画に `svi_bindings` / `subinterface_vlan_ids`、対象は `{model: dcim.interface, pk: 12345}`**。区画にまとめると「mlndl のエントリを作る (区画名)」と「NetBox の対象に値を足す (`netbox:`)」が置き場所で分かれる (dsl-designer)。タグは mlndl の `vlan_id` と同じ語にし、ADR-0002 が予約する `tag` を避ける (linguist)。`{model, pk}` は `meta.netbox.source_refs` と同じ形にそろえる |
| **P6** | 対象の NetBox のバージョン (計画書 §6 の 2 の未回答) | 4.5 以降、試験は 4.7 (spec-architect) / 4.7 を試験済み、4.5・4.6 は動けばよい (CI で失敗を許す)、それ以外は起動時に `/api/status/` を見て止める (ecosystem) | **ecosystem の案**。nrx と同じく試験した版だけを約束する。NetBox は年に 3〜4 回マイナーが出るので、全部は約束しない |

## 5. 言語側に返すもの (Pass A の §4 から変わった所)

| # | 項目 | Pass B での変化 |
|---|---|---|
| L4 | SVI 間の IP 重複の検査 (ADR-0034 の候補) | b4 の陰性 2 が実データの根拠に加わった。network-tech の判断材料: 同じ VRF・同じ VLAN (か同じ L2VNI)・冗長の記述なしは error が妥当、同じ VRF で別 VLAN は warning、別 VRF は検査しない。ADR-0027 D3 で 1.x では warning が上限 |
| L3 | `ip_secondary` (ADR-0033 の候補) | 優先度は中 (network-tech)。EVPN の DC ではほぼ出ないが、キャンパス・PE・ファイアウォールでは出る。捨てると VLAN の端点の検査 (`derive.vlan_endpoints`) で secondary のホストが範囲外に見える |
| 新 | SVI の紐づけ忘れ warning を info に (P1) | 利用者の判断しだいで、Pass C で ADR-0011 への加筆 + validator の severity の変更 |
| L2 | ADR-0027 D7 の `meta` の文言 | 「mlndl は `meta` の直下に下線区切りの名前、ツールとアダプターは `meta.<自分の名前>` の下」に (dsl-designer の文案)。アダプターは**ソースのシステムの名前** (`netbox`) を使い、パッケージ名 (`mlndl-netbox`) は使わない (linguist) |
| L7 | ADR-0017 D1 の `labels.site` | §2 の 22 の文で加筆 |

## 6. Pass C で直す既存の文書 (spec-architect の一覧に統合で足した)

- ADR-0005 D3-1 末尾の表 → ADR-0032 D3 に置き換える (元の表は履歴として残す)
- ADR-0011 D3 に VC での改名の注記、(P1 しだいで) SVI の紐づけ忘れの severity
- ADR-0017 D1 (`labels.site` の slug)・D7 (Region / SiteGroup / Location 終端の行)
- ADR-0027 D7 (`meta` の名前空間)
- CLAUDE.md: §11 (`labels.site`)、エコシステム内の役割 (`mlndl-netbox`)、ADR の一覧、バリデーション項目の SVI の行 (P1)
- `docs/reference/validation.ja.md` の SVI の紐づけ忘れの行 (P1)
- `docs/decisions/deferred.md`: `source_refs` の行、ADR-0033・0034 の候補
- `docs/style-guide.ja.md`: VLAN id の衝突回避の規約 (informative)
- `docs/role-vocabulary.md`: NetBox の DeviceRole の `(parent, slug)` の注記
- `docs/label-vocabulary.md`: `site` の値の例に slug の但し書き

## 7. Pass C に渡すこと

1. §4 の P1〜P6 の決定 (2026-12-09、推奨どおり)
2. §2 の 1〜25 を草案を見ずに評価から書き直すときの材料にする (Pass C は草案を下敷きにしない)
3. `subinterface_vlan_ids` の具体例 (「タグ剥がし」の意味で `untagged_vlan` を書いている現場の上書き。example-author が書けなかった)
4. device なしの VM の vNIC・L3 IF を出すか (example-author は出した。b7 は検査に当たらない)。ADR-0032 D11 に明記する
5. 未確認として残るもの (ecosystem): Rack・Cluster の slug の有無、VC の name の一意性、サブ IF に `mode: tagged` + `tagged_vlans` 1 件を使う現場、CircuitTermination の `port_speed` の単位、GraphQL の版ごとのフィルターの差
