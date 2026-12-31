# Pass A — 試し書き (NetBox → mlndl)

mlndl-example-author が Pass A の試し書きで作ったファイル。`CLAUDE.md`・`p0-model-map.md`・`style-guide.ja.md`・`examples/` を見ながら
人の手で NetBox のデータを mlndl の YAML に変換した。2026-12-09 に作った。結論はここに書かない (Pass A の
草案に送る)。

- validate はまだ回していない。CLAUDE.md の検査の表を見て、valid のつもりかわざと error かを各ファイルの先頭のコメントで区別してある。
  Pass B で `python -m mlndl validate --strict` にかけて確かめる
- NetBox のデータは架空。実在の会社・人・回線 ID は書いていない (Memory: public-repo-no-personal-info)
- JSON は REST の応答を簡略にした「取り出した後」の形で、`connected_endpoints` の経路は畳み込んである (p0-model-map §7)

## ファイル

| 見本 | ねらい | ファイル |
|---|---|---|
| **a1** | 1 サイト・パッチパネル越し・LAG・VLAN 群衝突・事業者回線 (NetBox のコアで書ける範囲) | `a1/a1.netbox.json`、`a1/a1.yaml` |
| a1 補足 | `meta.source_refs` の案 2 つ (A6) | `a1/a1-source-refs-option1.yaml` (全エントリに付ける)、`a1/a1-source-refs-option2.yaml` (meta に集める) |
| **a2** | EVPN の小さなファブリック。NetBox コアだけ / カスタムフィールド (b) / 補足 YAML (c) の 3 通り | `a2/*` |
| **a3** | NetBox で普通のデータが mlndl の検査に当たる / そのままでは書けない (secondary IP・VC の `Mgmt0`・名前にだけタグがあるサブ IF・`tagged-all`・device なし VM) | `a3/*` |

## 書きにくかった点・決めないと書けない点

本文の下方に書いた。それぞれ Pass A のどの論点に当たるかも付けた。
