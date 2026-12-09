
# Pass A の試し書き — 完了報告

## 書いたファイル (すべて `docs/decisions/evaluations/netbox-adapter/passa/` の下)

| 見本 | ファイル | 想定の結果 |
|---|---|---|
| 索引 | `passa/README.md` | — |
| **a1** 1 サイト基本形 | `a1/a1.netbox.json` / `a1/a1.yaml` | **valid のつもり** |
| a1 源泉参照の案 1 (エントリ側) | `a1/a1-source-refs-option1.yaml` | **言語変更なしなら error** (スキーマが受け付けない)。Pass A の議論用 |
| a1 源泉参照の案 2 (meta に集める) | `a1/a1-source-refs-option2.yaml` | **現仕様で valid のはず** (meta は未知のキーを受け付ける。ADR-0027) |
| **a2** EVPN ファブリック (NetBox コアだけ) | `a2/a2.netbox.json` / `a2/a2-core-only.yaml` | **わざと不完全**。L2VNI を捨てたが、2 leaf の SVI に同じ IP を書いて anycast gateway を書かないため、SVI の IP の重複がどう扱われるかは仕様で明確でない (後述) |
| a2 案 (b) カスタムフィールド | `a2/a2-supplement-b.netbox.json` / `a2/a2-supplement-b.yaml` | **valid のつもり** |
| a2 案 (c) 補足 YAML を重ねる | `a2/a2-overlay.yaml` / `a2/a2-supplement-c.yaml` | **valid のつもり** (merged). overlay 単体は部分レコードなので型で落ちる想定 |
| **a3** そのままでは書けない NetBox データ | `a3/a3.netbox.json` / `a3/a3-dropped.yaml` | **valid のつもり** (ただし本来書きたかった構成からいくつか捨てた。各判断はコメントに残した) |

a2 の案 (b) と案 (c) は最終結果が同じ YAML になることを示した。取り口の違いが何に効くかは下の feedback 参照。

## 書きにくかった点・決めないと書けない点 (仕様 feedback)

### 言語の不足の疑い (新しい論点 or 既存の論点の具体化)

1. **【新論点】anycast gateway 以外の SVI 間の IP 重複** (a2-core-only.yaml)
   - 2 leaf の SVI に同じ `ip: 172.16.100.1/24` を書き、`gateway_redundancy` を**書かない**と、
     現仕様で検査が何を言うかが読み取れない。validator.py の「IP アドレス」は型検査だけで、SVI 間の IP の
     重複を検査するかは `validation.ja.md` で明記されていない (anycast_gateway の群での `ip` 一致検査はある)。
   - Pass B で確かめ、error/warning/許容のどれかを `validation.ja.md` に書き足すべき
2. **【S3 の具体】secondary IP** (a3)
   - NetBox で `role: secondary` の IP は普通にある。今の mlndl では捨てるか、`(node, name)` の重複に当たる。
     解決策 (a) 言語に `ip_secondary` を足す (ADR-0011 D5 の加算、1.x で許される)、(b) アダプター側で常に捨てて報告
3. **【S5 の具体】VLAN ID の衝突回避の id** (a1)
   - NetBox の VLAN Group が違うと同じ vid を持てる。今の慣例 `vlan-<vid>` だと衝突するので、仮に
     `vlan-10-east-dc-core` のように group の slug を混ぜた。style-guide.ja.md に「衝突するときの付け方」が
     要る (ADR-0026 D3 で先送りした論点)
4. **【B9/S1 の具体】SVI と VLAN の結び付き** (a2-core-only)
   - NetBox の `virtual` IF の `untagged_vlan` を手がかりにしていいかが決まらない。ADR-0011 D11 は L3 IF の
     `name` での推定を禁じただけで、`untagged_vlan` のような「公式でない結び付き」の扱いが未定。推定で埋めると
     ndl-viz の方針 (推定で埋めない) と緊張する
5. **【新論点】overlay の部分上書きの規約** (a2-supplement-c)
   - 案 (c) の overlay は「同じ id のエントリを部分上書きするか全置換か」で意味が変わる。アダプターの契約で
     決める必要があり、結果の YAML を見るだけでは分からない。`layer2.vlans[].access_ports` を結合にすると
     重複検査に当たるので、置換のほうが素直

### Pass A の論点を具体化したもの (既出)

6. **【A6】`source_refs` の置き場所の案 2 つ**: a1 の 2 ファイルに書いた。
   - 案 1 (エントリ側): 1 対 N がエントリ内で完結し読みやすい。でも全エントリに付けると長い・冪等性の順序
   - 案 2 (meta に集める): エンティティのスキーマに触らず **1.x で valid のはず**。でも meta を見に行かないと
     PK が分からない。id を変えると meta のキーも全部直す必要がある
   - 両方で 1 Interface → L1 IF + L3 IF の 1 対 N と、VC の 1 対 N を書けることは確認した
7. **【B3】VC を 1 ノードに畳んだときの管理 IF の同名衝突** (a3)
   - `Mgmt0` が各メンバーにある。仮に name を `Mgmt0-fpc0` / `Mgmt0-fpc1` に変えたが、NetBox の値と乖離する。
     3 択 (改名 / 片方捨て / 言語の変更) を明示的に Pass A で決める必要がある
8. **【A5・tagged-all】全 VLAN を通す IF** (a3)
   - mlndl には書き方がない。捨てて報告しかなさそう。VLAN Group のスコープを使って列挙する案は、スコープの
     定義に依存するので危うい
9. **【B8】サブ IF でタグが name にしかない** (a3)
   - `eth0.100` の `.100` を取り出すか、捨てるか。ADR-0011 D11 は L3 IF の分類の話で、サブ IF の tag は
     対象外のはず。ADR-0012 D3 (vlan_id と layer2.vlans を照合しない) との兼ね合いを確認
10. **【B15】device なしの VM** (a3)
    - `attaches_to` が決まらず捨てるしかない。labels.cluster だけでは Realization にならない (ADR-0009)

### 書いていて気付いたそのほか

11. **ES の脚の LAG に LACP mode がない**: NetBox の LAG に LACP の mode フィールドがないので `lacp` を書かない。
    これは「書いていない」で足りる (ADR-0028 D4) ので feedback というほどではないが、アダプターの出力の例として
    「NetBox から作ると `lacp` は常に空」が自明になることは、style-guide に書き足してもよい
12. **`labels.site` の値は slug か name か**: slug のほうが id の文法に合うので slug にした (`east-dc`)。
    label-vocabulary.md では「名前そのまま」としか書いていない (「`site-tokyo` としない」)。NetBox の name に
    スペースや日本語があるケースのアダプターの規約は要定義
13. **`device_type` の元**: Platform が未設定の機器が多いと p0 にある。DeviceType へのフォールバックは記した
    が、mlndl 側で両者を区別する方法はない (抽象キーに畳む)
14. **Circuit の cid を id に入れたい誘惑**: 契約の一意性は cid なので id に入れたくなるが、ADR-0017 D4 で
    description に書くのが規約。a1 で守った

## 技術的疑問 (network-tech-reviewer へ引き継ぎ)

- a2-core-only.yaml で、サーバー側に bond (LAG) がない (NetBox にない) 状態で、2 本の L1 リンクが別々に
  存在する構成は、サーバーから見ると「アクティブ/スタンバイか、2 本別々に転送か」が決まらない。mlndl は
  この状態をどう扱うか (そのまま書けるが、ndl-viz の表示や derive.l2vni_node_vlans の結果が実態と乖離しうる)
- a1 の VC acc-01 で、core-01 側は LAG (`ae0`) を組み、core-02 側は組まない非対称な構成を書いた。VC
  が両方の core へリンクを持つとき、両側で LAG を組まないのは実務的に妥当か (技術的疑問)
- a2 の MLAG peer-link を `link_role: peer-link` のただの L1 リンクで書いた。実機では peer-link も LAG で
  組むのがふつうだが、NetBox の型にその情報がないため LAG にしなかった。ADR-0023 の「ピアリンクは普通の LAG」
  の精神には合うが、「実機の構成を正確に写しているか」は技術側の判断が要る
- NetBox の IPAddress の `role: anycast` を mlndl の `gateway_redundancy: [{mode: anycast_gateway}]` と同一視
  してよいか (a2-supplement-b では cf でさらに補強したが、本当に `role: anycast` だけで判断できるか)

## 提案 (spec-architect へ)

- **A6**: 案 2 (`meta.source_refs`) を規範にしたい。`meta` は未知のキーを受け付ける (ADR-0027) ので、1.x の
  加算に収まる。規範にするなら `meta.source_refs.<system>.{base_url, version, exported_at, map}` の形を
  ADR-0031 で固め、エクスポーターの規範キーに加える
- **S3 (secondary IP)**: 1.x の加算で `ip_secondary: [...]` を入れる余地がある。NetBox 以外の源 (ベンダー機器
  の設定) からも secondary IP は普通に出るので、アダプター固有ではなく言語側に入れる価値がある
- **S5 (VLAN id)**: 「衝突回避の推奨」を style-guide.ja.md に書く (ADR までは行かない加算)。
  形は `vlan-<vid>-<group-slug>` を推奨する、程度でよい
- **a2-core-only.yaml が浮き彫りにした**: 「NetBox のコアだけから作れる YAML」は、L2VNI・ES・SVI の結び付きが
  落ちるため、ndl-viz で表示してもファブリックに見えない。ADR-0032 (informative) で「NetBox だけからは
  EVPN は完全に書けない」を明示し、A7 の規約を必須部分の一覧とセットで載せる
- **Pass B の準備**: a1 / a2-supplement-b / a2-supplement-c / a3-dropped は `python -m mlndl validate --strict`
  で確かめる。a2-core-only は意図的に不完全なので、どの error が出たかの一覧を Pass B の summary に書くと、
  言語の不足の疑いの 1〜4 に答えが出る
