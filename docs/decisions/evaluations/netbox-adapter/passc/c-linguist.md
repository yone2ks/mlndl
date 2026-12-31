
Pass C で既存文書に入れる文を、貼れる形でまとめた。ファイルは書かず、場所と前後文脈つきで提示する。参照したファイル (リポジトリ相対パス):

- 入力
  - `docs/decisions/evaluations/netbox-adapter/passb/summary.md`
  - `docs/decisions/evaluations/netbox-adapter/passb/b-linguist.md`
  - `docs/decisions/evaluations/netbox-adapter/passa/summary.md`
- 直す対象 (本文を読んだ)
  - `docs/decisions/0011-layer3-data-plane.md` (D3 の規範箇条書きの末尾、D11 の分類表のあと)
  - `docs/decisions/0017-sites-and-wan.md` (D1 の末尾、D7 の表)
  - `docs/decisions/0027-compatibility-promise.md` (D7 の `meta` のサブ箇条書き、ヘッダの Amends / 関連)
  - `docs/decisions/0005-mlndl-expressive-scope.md` (D3-1 の「NetBox Interface type マトリクス」の見出し直後、実装同期メモの表の末尾)
  - `CLAUDE.md` (§11 の「サイト」の行、「エコシステム内の役割」の図、バリデーション項目の表の SVI の行)
  - `docs/reference/validation.ja.md` (layer3 の表の SVI の行)
  - `docs/label-vocabulary.md` (障害軸の表の `site` の行)
  - `docs/role-vocabulary.md` (「NetBox DeviceRole slug 対応表」の見出し直後)
  - `docs/decisions/deferred.md` (言語全体・ツールの表の `source_refs` の行、L3・制御プレーンの表の末尾に 2 行追加)
  - `docs/style-guide.ja.md` (id の表の VLAN / VNI の行、その下に新しい節 "VLAN id の衝突回避")

以下が全文。

---

# Pass C: 既存文書に入れる文 (NetBox アダプター)

## 1. `docs/decisions/0011-layer3-data-plane.md`

### 1-1. D3 に VC 改名の注記を追加

**場所**: D3 の規範箇条書き「`name` は機器上の名前で〜」「`attaches_to` が参照の唯一の手段である〜」「`node` は必須〜」「SVI の短縮形 `interface: vlan-N` は廃止した〜」の末尾に新しい箇条を加える。

**前の文** (現状):
> - SVI の短縮形 `interface: vlan-N` は廃止した。「名前を参照として解決する」唯一の例外だったため (D10 で移行)

**この後ろに次を貼る**:
> - **例外: NetBox の Virtual Chassis をアダプターで 1 台に畳むとき**、メンバー機器どうしで同じ `name` を持つ L1 IF を `<name>-member<vc_position>` に改名してよい。これは「機器上の名前そのまま」の原則の例外ではなく、**畳んだあとの 1 台から見た名前**として読む (元の機器上の名前は `meta.netbox.source_refs` から追える)。接尾辞に機種固有の語 (`fpc`・`vc` など) は使わない。詳細は NetBox アダプターの ADR-0031 D6 / ADR-0032 D6 を参照

### 1-2. D11 の加筆 — SVI 紐づけ忘れを info に下げる

**場所**: D11「補則: L3 IF の分類 (2026-10-24 追記)」の分類表のあと、「`unattached` の中身は定義しない」の箇条書きの直後 (「#### 役割 (参照から導く)」の直前) に、次の節を差し込む。

**前の文** (現状):
> - **`unattached` の中身は定義しない**。ループバックのほか、dummy IF、L1 を書かずに書いた管理 IF、`attaches_to` の書き忘れもありうる。ループバックとはみなさない。ループバックを言語で明示する必要がはっきりしたら、そのときに判断する (加算で足せる)

**この後ろに次を貼る**:
> #### SVI の紐づけ忘れの severity (2026-12-09 追記)
>
> validator の警告「`name` が VLAN らしい名前 (`Vlan100` など) なのに `attaches_to` がない」は、**info に下げる**。`name` の文字列を根拠にする判定は D11 の「`name` では決めない」と緊張するため、`--strict` で止めず、`validate_all()` の `notes` に流す。書き手への案内としては残す (手書きで `attaches_to: {vlan:}` を忘れる例は現場にあるため)。validator のメッセージは「`name '<name>' は SVI の慣用の名前です。SVI として書くなら attaches_to: {vlan: <VLAN id>} を指定してください (ADR-0011 D3)」に改め、「SVI に見えますが VLAN に紐づいていません」の断定を避ける。
>
> この変更は 1.0 の前の検査の緩和 (ADR-0027 D2 の「検査を緩める」。1.x でも許されるが、前倒しで入れる)。

---

## 2. `docs/decisions/0017-sites-and-wan.md`

### 2-1. D1 に「D1 加筆」として slug の規約を足す

**場所**: D1 の箇条書きの末尾 (「### D2. `link_role` に WAN の推奨値を足さない」の直前) に追加。

**前の文** (現状):
> - サイトに属性 (住所・ラック数など) を持たせたくなったら、サイトを箱ノードにして `parent` で指す (drafts/0008、Phase 3+)。`labels.site` はそれまでの書き方で、昇格したあとも分類として残せる。`labels.site` に構造 (`{name:, address:}` など) を持たせない

**この後ろに次を貼る**:
> **D1 加筆 (2026-12-09)**: アダプター経由では NetBox の Site の **slug** を書く (`east-dc` のように id 文法 (ADR-0002 D1) と整合する短い文字列)。手書きのときは、読み手に伝わる短い名前 (`tokyo`・`osaka`・`dc1`) を勧める。id 文法に合わせておくと、あとで NetBox などからの連携の値と揃いやすい。
>
> 値は参照ではない (ADR-0009 D2) ので、手書きの `tokyo` と NetBox 由来の `tokyo` が同じ文字列になれば図のサイトの枠として同じ扱いになる。識別子が揃うかは書き手の責任で、**同じトポロジーで slug と手書きの名前を混ぜると同じサイトが別の枠に分かれる**。混在は避ける。validator は検査しない。
>
> NetBox の Site の表示名 (`Tokyo DC` など) を人の目に残したいときは、アダプターが `meta.netbox.sites: {<slug>: <name>}` に出す (ADR-0031 D7。言語の変更は要らない)。

### 2-2. D7 に Region / SiteGroup / Location 終端の回線の行を足す

**場所**: D7「NetBox からの変換 (informative)」の表。現状 4 行。

**この表を次に差し替える** (行を 2 つ足し、Site の行を slug に直す):

> | NetBox | mlndl |
> |---|---|
> | A / Z の終端がどちらも自社のデバイスの Circuit | `L1Link`。回線 ID・事業者・Commit Rate は `description` |
> | Provider Network に終端する Circuit | Provider Network ごとに箱 (`role: provider-network`、`name` はその名前) + 拠点から箱への `L1Link` |
> | **Region / SiteGroup / Location に終端する Circuit (自社のデバイスで終端しない)** | **終端点ごとに箱 (`role: provider-network`、`name` は Region / SiteGroup / Location の名前) + 拠点から箱への `L1Link`。Region と SiteGroup は論理的なまとめで事業者網そのものではないが、相手側の設備の集合として 1 つの箱にまとめる (D3 の「事業者網への接続」と同じ形)** |
> | Circuit Type | 箱の `name` か `description` |
> | Site | ノードの `labels.site` (値は Site の **slug**。D1 加筆) |

---

## 3. `docs/decisions/0027-compatibility-promise.md`

### 3-1. D7 の `meta` の名前空間のサブ箇条書きを差し替え

**場所**: D7「1.0 の後も残す形」の 2 つ目の箇条書き「**`meta` は未知のキーを受け付ける**」の下のサブ箇条書き。

**前の文** (現状):
> - 下流のツールは、自分の名前 (`ndl-viz` など) をキーにして設定を置く (`meta.ndl-viz.layout` など)。mlndl が `meta` に足すキーは下線区切りの名前 (今は `name` / `network_types` など) にし、ハイフンを含む名前は下流のツールに空けておく

**この 2 つ目のサブ箇条書きを次に差し替える**:
> - `meta` の直下のキーには 3 つの置き場所がある。
>   - **mlndl が規範として使うキー**: 下線区切りの名前 (`name`・`network_types` など)。これは mlndl の言語の一部で、1.x で加算的に足せる
>   - **下流のツール (ndl-viz・eve-lab-builder など) の設定**: `meta.<ツールの名前>.*`。ツールの名前はハイフンを含むパッケージ名でも下線区切りでもよい (`meta.ndl-viz.layout` / `meta.ndl_viz.layout`)
>   - **アダプター (NetBox・neteye など) が残すソース情報**: `meta.<ソースのシステムの名前>.*`。**アダプターはソースのシステムの名前 (`netbox`・`neteye`) を使い、パッケージ名 (`mlndl-netbox`) は使わない**。ソース名なので、将来 Nautobot からのアダプターが書くときも `meta.nautobot.*` と並べられる (ADR-0031 D11-3)
>
>   同じ階層 (`meta` の直下) に 3 種類が並ぶが、どのキーがどの層のものかは「下線区切りの名前なら mlndl、それ以外は `<名前>.*` の 2 階下まで中身がある」で見分けられる

### 3-2. ヘッダの Amends と 関連 に ADR-0031 を足す

**Amends の末尾に足す**:
> D7 の `meta` の名前空間の規則を ADR-0031 D11-3 で直した (2026-12-09)。下線区切りは mlndl、ハイフン可は下流のツールとアダプターの両方で、アダプターはソースのシステムの名前を使う

**関連の末尾に足す**:
> [ADR-0031](0031-netbox-adapter-contract.md) (NetBox アダプターの契約、`meta.netbox.*` の例)

---

## 4. `docs/decisions/0005-mlndl-expressive-scope.md`

### 4-1. D3-1 の「NetBox Interface type 振り分けマトリクス」の見出しの直後に注記

**場所**: 「##### NetBox Interface type 振り分けマトリクス (P9 採用)」の見出しのすぐ下、表の前。「NetBox → mlndl アダプター実装時の参照表:」の後ろに次を挟む。

> > **改訂 (ADR-0032 D3, 2026-12-09)**: 下表は NetBox アダプターの写像の最初の試案である。NetBox 4.7 時点での完全版は [ADR-0032](0032-netbox-mapping.md) D3 に置き換えた (informative)。下表は履歴として残す。以後の NetBox アダプターの写像の規範は ADR-0032 を参照すること。下表の判定 (`virtual` を parent の有無で振り分ける・SVI を `name` で判定する) は、ADR-0011 D3 / D11 と整合しないため、ADR-0032 D3 では取らない。

### 4-2. 実装同期メモの表の末尾に 1 行追加

**追加する行**:
> | D3-1 (NetBox Interface type マトリクス) | ADR-0032 D3 に置き換えた。元の表は履歴として残す (D1 加筆の直前の注記) | ADR-0031・ADR-0032 (2026-12-09) |

---

## 5. `CLAUDE.md`

### 5-1. §11 の「サイト」の行の末尾に追記

**前の文** (現状):
> - **サイト**は `labels: {site: tokyo}`（値はサイトの名前そのまま。`site-tokyo` としない）。規約で、書かなくても valid。サイト間のリンクは両端の `site` の違いから取り出す

**同じ箇条書きの末尾に次を追記** (改行なしの続き文として):
> ...。NetBox アダプター経由では値は NetBox の Site の **slug** (`east-dc` のように id 文法と整合する短い文字列)。手書きのときは短い名前で、同じトポロジーで slug と手書きの名前を混ぜない (同じサイトが別の枠に分かれる。ADR-0017 D1 加筆)

### 5-2. エコシステム内の役割の図を差し替え

**現状**:
> ```
> 【ソース層】
>   neteye / NetBox / 手書き YAML
>        ↓（アダプター経由）
> 【mlndl】← このパッケージ（スキーマ・パーサー・バリデーター・エクスポーター）
>        ↓
> 【利用層】
>   ndl-viz（可視化）/ eve-lab-builder（EVE-NG デプロイ）
> ```
>
> mlndl は EVE-NG を知らない。ndl-viz も知らない。純粋な中間フォーマットライブラリ。

**差し替え**:
> ```
> 【ソース層】
>   neteye / NetBox / 手書き YAML
>        ↓（アダプター経由。NetBox は mlndl-netbox。ADR-0031）
> 【mlndl】← このパッケージ（スキーマ・パーサー・バリデーター・エクスポーター）
>        ↓
> 【利用層】
>   ndl-viz（可視化）/ eve-lab-builder（EVE-NG デプロイ）
> ```
>
> mlndl は EVE-NG を知らない。ndl-viz も知らない。NetBox も知らない。純粋な中間フォーマットライブラリ。アダプター (`mlndl-netbox` など) は別リポジトリで、ソースのシステムの事情はそちらに閉じる。

### 5-3. バリデーション項目の SVI の行を差し替え

**前の文** (現状の表の 1 行):
> | SVI の紐づけ忘れ | `name` が VLAN らしき名前（`Vlan100` 等）なのに `attaches_to` が未指定 | warning |

**差し替え**:
> | SVI の紐づけ忘れ | `name` が VLAN らしい名前（`Vlan100` 等）なのに `attaches_to` が未指定（ADR-0011 D11。1.0 の前に warning から info に下げた。`--strict` で止めない） | info |

---

## 6. `docs/reference/validation.ja.md`

### 6-1. layer3 の表の SVI 紐づけ忘れの行

**前の文** (現状):
> | **SVI の紐づけ忘れ**: `name` が VLAN らしい名前 (`Vlan100` など) なのに `attaches_to` がない | warning |

**差し替え**:
> | **SVI の紐づけ忘れ**: `name` が VLAN らしい名前 (`Vlan100` など) なのに `attaches_to` がない (SVI として書くなら `attaches_to: {vlan:}` を指定する案内。[ADR-0011](../decisions/0011-layer3-data-plane.md) D11) | info |

---

## 7. `docs/label-vocabulary.md`

### 7-1. 障害軸の表の `site` の行を差し替え

**前の文** (現状):
> | `site` | 物理拠点 / データセンター建屋 | `tokyo` | DCI をまたぐ単位。値はサイトの名前をそのまま書く (`site-tokyo` としない)。図のサイトの枠にも使う。両端のノードの `site` が違うリンクがサイト間のリンク。事業者網の箱には付けない ([ADR-0017](decisions/0017-sites-and-wan.md) D1) |

**差し替え**:
> | `site` | 物理拠点 / データセンター建屋 | `tokyo` / `east-dc` | DCI をまたぐ単位。値はサイトの名前をそのまま書く (`site-tokyo` としない)。図のサイトの枠にも使う。両端のノードの `site` が違うリンクがサイト間のリンク。事業者網の箱には付けない。**アダプター経由では NetBox の Site の slug (`east-dc`)、手書きでは短い名前 (`tokyo`)。混ぜない** ([ADR-0017](decisions/0017-sites-and-wan.md) D1 加筆) |

---

## 8. `docs/role-vocabulary.md`

### 8-1. 「NetBox DeviceRole slug 対応表」の見出し直後に注記

**場所**: 「NetBox から mlndl YAML に変換する際のアダプター参照表 (informative)。」と表の間に次を挟む。

> > **注意 (NetBox 4.3 以降の `DeviceRole.parent`)**: NetBox 4.3 で DeviceRole に `parent` が入り、slug の一意制約は **`(parent, slug)`** になった (NetBox 全体で一意ではなくなった)。別の親の下に同じ slug の DeviceRole が共存しうるので、下表の slug だけでは一意に写せない場合がある。NetBox アダプターの既定は、下表の慣用 slug にだけ従って写し、親の違う同名は報告に出して書き手に判断を委ねる (ADR-0032 D2 #6 の扱いに準じる)。DeviceRole の階層そのもの (`parent` の木) はこの表では写さず、必要な場合は `labels` で軸を切る。

---

## 9. `docs/decisions/deferred.md`

### 9-1. 「言語全体・ツール」の表の `source_refs` の行を差し替え

**前の文** (現状):
> | 元のシステムの主キー (`meta.source_refs`) | ADR-0002 | NetBox などから MLNDL を作るアダプターを書くとき |

**差し替え**:
> | 元のシステムの主キー (`meta.<ソース>.source_refs`、例: `meta.netbox.source_refs`) を規範キーに昇格させる | ADR-0002、[ADR-0031](0031-netbox-adapter-contract.md) D7 (今は `meta` の未知のキーとして運用) | 1.x の運用で `source_refs` の構造 (`{<mlndl id>: [{system, type, id}, ...]}`) が複数のアダプター (NetBox・neteye) で安定し、下流ツールがそれを読む需要が明確になったとき |

### 9-2. 「L3・制御プレーン」の表の末尾に 2 行追加

> | **`ip_secondary` (L3 IF の副 IP)** (ADR-0033 の候補) | [ADR-0031](0031-netbox-adapter-contract.md) D11-1 (1.0 では secondary IP を捨てて報告) | ベンダー機器 (キャンパス・PE・ファイアウォール) で secondary IP の出現頻度が上がり、VLAN の端点の検査 (`derive.vlan_endpoints`) で secondary のホストが範囲外に見える問題が運用で表面化したとき。1.x の加算 (任意フィールド) として足せる |
> | **SVI 間の IP 重複の検査** (ADR-0034 の候補) | [ADR-0031](0031-netbox-adapter-contract.md) D11-2 (別 ADR に送る) | 同じ VRF・同じ VLAN (または同じ L2VNI) で冗長の記述 (`gateway_redundancy`) なしに同じ IP の SVI が複数書かれる構成を拾いたくなったとき。severity・VRF をまたいだ扱い・ふつうの L3 IF の重複を同時に扱うかの設計判断を別に行う。既存の `ip` フィールドに足せる検査の上限は ADR-0027 D3 により 1.x では **warning**。error にするのは 2.0 |

---

## 10. `docs/style-guide.ja.md`

### 10-1. 「id の付け方」の表の VLAN / VNI の行を差し替え

**前の文** (現状):
> | VLAN / VNI | `vlan-<番号>` / `vni-<番号>` | `vlan-100`、`vni-10100` |

**差し替え**:
> | VLAN / VNI | `vlan-<番号>` / `vni-<番号>` (基本形)。番号の衝突や Group・Scope があるときは末尾にスコープ (下記の注記) | `vlan-100`、`vni-10100`、`vlan-100-tokyo` (スコープ付き) |

### 10-2. 「id の付け方」の表の下 (次の見出し「## name は機器の上での名前」の直前) に、新しい節を差し込む

> ### VLAN id の衝突回避
>
> 同じ番号の VLAN が複数ある NetBox の運用 (VLAN Group・Site Scope) や、手書きで同じ `vlan_id` を別のブロードキャストドメインに使う場合、`vlan-<番号>` だけでは id が衝突する。次の順で付ける。
>
> | 条件 | id の形 | 例 |
> |---|---|---|
> | 衝突なし (基本) | `vlan-<番号>` | `vlan-100` |
> | VLAN Group または Site Scope の指定がある | `vlan-<番号>-<スコープの slug>` | `vlan-100-tokyo` |
> | 上記いずれにも当てはまらず、同じ番号が複数ある | `vlan-<番号>-<N>` (`N` は 2 から、NetBox の PK の昇順) | `vlan-100`・`vlan-100-2`・`vlan-100-3` |
>
> - 1 つのトポロジーの中で `-<スコープの slug>` と `-<N>` は混ぜない (NetBox アダプターが決定する。[ADR-0032](decisions/0032-netbox-mapping.md) D5 の二項対立)
> - スコープなしの VLAN とスコープ付きの VLAN が同じ番号で衝突した場合、スコープなしは `vlan-<番号>` のまま残り、スコープ付きだけに接尾辞が付く非対称を許す
> - `global` のような特別な語は接尾辞に使わない (ADR-0032 D5)
>
> 書き手がこの慣用を守ると、NetBox アダプターの出力と手書きのトポロジーを統合するときに id のぶつかりが起きにくい。守らなくても valid (推奨のレベル。[ADR-0002](decisions/0002-id-naming-convention.md) D7 の推奨プレフィックスの warning は `vlan-100-tokyo` でも通る)。

---

## 貼る前の注意

- ADR-0031 と ADR-0032 本体は Pass C で別途書かれる前提。上の文中で参照する `ADR-0031 D7 / D8 / D11-3`・`ADR-0032 D1 / D3 / D5 / D6 / D9` の番号は、Pass B のまとめと決定の対応から付けた。ADR 本体の章立てが違えば番号だけ直す
- CLAUDE.md §11 と ADR-0017 D1 加筆は同じ内容を 2 ヶ所に書くが、CLAUDE.md は要約・ADR-0017 D1 が規範、という既存の運用に沿う
- `docs/label-vocabulary.md` §「ndl-viz での利用」の `site` の行は現状のままでよい (slug / 手書き名のどちらでも「同じ値を 1 つの枠にまとめる」動作は変わらない)
