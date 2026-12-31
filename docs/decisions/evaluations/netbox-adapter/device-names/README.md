# 名前のない Device に補足で名前を与える (ADR-0031 D7 の追記)

2026-12-12。実装 1 を公開のデモ (demo.netbox.dev、NetBox 4.7.7) の構内 4 サイト (ncsu-065・117・118・128) で通したところ、名前のない Device が 1 台あり、ADR-0002 D6 の 5 と ADR-0031 D5 のとおり変換全体が `fatal` で止まった。ユーザーは次の 3 案から A を選んだ。

- A. 補足で名前を与える
- B. `fatal` をやめて `dropped` にする
- C. 今のまま止める

## 検討の進め方

`CLAUDE.md` の 5 エージェントに ecosystem-reviewer を加えた 6 エージェントで、次の 9 点を並列に評価した。

1. 欄の名前と、値を名前にするか mlndl の id にするか
2. 対象 (`target.model`)
3. NetBox に名前のある Device を指したとき
4. 名前から作る id が衝突したとき
5. `target` が IR にない・範囲の外のとき
6. `vc_unfold` のメンバーに使えるか
7. `source_refs` への載せ方
8. 区画名の口との分け方
9. ADR の扱いと補足の版

## 一致したこと

| 論点 | 決めたこと |
|---|---|
| 1 | `netbox.device_names: [{target: {model, pk}, name}]`。値は NetBox の Device の `name` と同じ扱いにし、アダプターが ADR-0002 D6 の 4 で正規化して id を作る。mlndl の id を直接書かせると正規化の規則を利用者と二重に持つ |
| 2 | `dcim.device` だけ。VirtualChassis と VirtualMachine は NetBox で `name` が必須 (ecosystem-reviewer が NetBox のソースで確かめた。VirtualChassis は未確認) |
| 3 | `fatal`。NetBox の名前を上書きしない |
| 5 | IR にない Device は `fatal` |
| 6 | 使える (メンバーは Device なので同じ欄で足りる) |
| 7 | 載せる。機器は NetBox から来たもので、補足で足したエントリとは違う |
| 8 | 区画名の口は id で指すので、名前のない機器は指せない。まず `device_names` で id を作る |
| 9 | ADR-0031 D7 への追記で足りる。補足の版は `mlndl-netbox-supplement/1` のまま (加算) |

## 割れたことと、統合での決め方

- **4. id の衝突**: ecosystem-reviewer は ADR-0002 D6 の 3 の `-N` と `transformed`、spec-architect・dsl-designer・example-author は `fatal`。補足の名前は利用者が選んだもので、黙って `-2` にすると書いた名前と違う id になる。また補足の名前が PK の順で先に id を取ると、NetBox の機器のほうに `-N` が付いてしまう。`fatal` にした
- **5. 範囲の外の Device**: ecosystem-reviewer は `out_of_scope`、spec-architect と dsl-designer は `dropped`。書いたのに効かなかったことを見せたいので `dropped` にした。範囲を変えて同じ補足を使い回せるよう、止めはしない
- **報告のコードの名前**: linguist の推奨に従い `device.name-from-supplement` にした (案は `device.named-by-supplement`)。IR にない PK を指したときは、mlndl の id を指す `supplement.unknown-id` と原因・直し方が違うので、別のコード `supplement.unknown-target` にした (example-author の F8)

## 入れなかったこと

- **範囲の選び方での除外** (network-tech-reviewer): 名前のない Device の多くは、在庫・台帳用の登録・ブレードのシャーシで、そもそも範囲から外すのが筋という指摘。デモの 1 台 (role `application-server`、DeviceType `flex-system`) もこれに近い。Device の `status` での既定の絞り込みや role での除外は ADR-0031 D3 の範囲の選び方の話なので、`deferred.md` に足した。今は「写さない」印 (D8) で外せる
- **カスタムフィールドで名前を与える口** (ecosystem-reviewer): Ansible の inventory プラグインの `hostname_field` と同じ作法。補足と両立し、設定の加算で足せる。要望が出てから決める

## 試し書き

example-author が書いた 3 つの場面を、mlndl-netbox の実装に通して報告を作り直した (`report.yaml` は実装の出力)。

- [1-single-server](1-single-server/): 名前のない単独のサーバーに名前を与え、leaf とケーブルでつなぐ。`expected.yaml` は実装の出力の L1 と一致し、`mlndl validate --strict` を通る
- [2-vc-unfold](2-vc-unfold/): `vc_unfold` の VC の、名前のないメンバー 2 台に名前を与える。同上
- [3-errors](3-errors/): id の衝突 (`device.name-collision`)、IR にない PK (`supplement.unknown-target`)、NetBox に名前のある Device (`device.named-in-netbox`)。どれも `fatal` で YAML を書かない

## デモでの確認

構内 4 サイトの IR に、名前のない 1 台へ `device_names` で名前を与える補足を添えて変換した。`fatal` は 0 件で、出力は `mlndl validate --strict` を通った。
