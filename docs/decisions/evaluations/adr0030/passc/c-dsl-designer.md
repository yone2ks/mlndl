# ADR-0030 Pass C — mlndl-dsl-designer (導出・検査・エクスポーターの形)

エージェントの報告を残す。統合で直したことは `README.md` に書く (導出で `role` を読まない、など)。

## 1. derive の関数

**(a) 1 段たどる関数** (`l3_attachments` (derive.py:418) と同じ流儀)

```python
def l1_interface_supports(topology) -> dict[str, str]:
    """L1 IF の id → attaches_to: {interface:} の先の L1 IF の id (1 段だけ。ADR-0030)

    attaches_to がない・{node:}・参照先がない・参照先が L1 IF でないものは入れない
    (参照の存在と形は Ref / _resolve_ref が検査する)。LAG のメンバーは含めない
    """
```

**(b) VM の出口をたどる関数**

```python
@dataclass
class EgressPath:
    vnic: str                  # VM 側の L1 IF (線の端)
    peer: str                  # 線の相手 (vSwitch のポート、または VF / macvtap の IF)
    via_switch: str | None     # 線の相手の機器 (vSwitch。VF / macvtap なら None)
    uplink: str                # 外に出る L1 IF (vSwitch のアップリンク、または VF / macvtap の IF 自身)
    uplink_lag: str | None     # アップリンクがメンバーの LAG
    vmnic: str                 # uplink の attaches_to の先
    external_link: str | None  # vmnic が端の L1 リンク
    external_peer: str | None  # その対向の L1 IF

def vm_egress_paths(topology) -> dict[str, list[EgressPath]]:
    """VM 側の L1 IF の id → そこから外に出る経路 (ADR-0030 D5)"""
```

- VLAN で絞らない (呼び出し側で VLAN のポートと交差させる)
- VF / macvtap も同じ関数で返す (`via_switch=None`、`uplink == peer`)
- 報告の案では vSwitch 経由かを `role: vswitch` で判定していた

## 2. validator の (1)〜(5)

`_validate_l1` (validator.py:252) から呼ぶ関数を 1 つ足し (案の名前 `_validate_virtual_fabric`)、`_check_refs` と `_check_attaches_to` の後に走らせる。

- (1) L1 IF ごとに端になるリンクを数え、2 本目に `layer1.links[<id>].endpoints[<pos>]` で error
- (2) `attaches_to: {interface:}` の先の機器が自分か自分のホストでなければ `layer1.interfaces[<id>].attaches_to.interface` に error
- (3) 載る先 T ごとに、T と別の機器の IF を数え、2 つ目以降に error
- (4) リンクの両端の機器のホストを見て、片端がホスト H に載るのにもう片端が H でも H に載る機器でもなければ `layer1.links[<id>]` に error
- (5) 別の機器の IF に載る IF がリンクの端なら error

重ねない規則:
- (2) に当たった IF は (3) で数えない
- 端や参照先が未定義なら出さない (参照の検査に任せる)
- `attaches_to` の先が L1 IF でないものは `_resolve_ref` が拾う
- (5) と (1) は同じ IF に当たりうるが、直し方が違うので両方出す

## 3. エクスポーター

`uplinks` は VF / macvtap に合わないので、中立の名前にする。ノードの `data` に規範キー **`attached_interfaces`**:

```json
"attached_interfaces": [
  {"id": "vsw-esxi01-prod-up0", "name": "uplink0",
   "attaches_to": {"interface": "esxi-01-vmnic0", "interface_name": "vmnic0", "node": "esxi-01"}}
]
```

- 解決した `interface_name` / `node` を添える (`vlan_member.endpoints` と同じ流儀)。参照先が未定義なら省く
- 辺は出さない (Cytoscape のノード = L1 ノード、を崩さない)
- 逆向き (`supports`) と `vm_egress_paths` の出力は今は出さない
- `docs/exporter-cytoscape.md` のノードの表に 1 行 (規範 ○)。エッジの `link` に「仮想の線の `link_speed` は書かない」の注 (informative)

## 4. テスト

- fixture: valid 2 本 (KVM と OVS、SR-IOV)、invalid 5 本 ((1)〜(5) に 1 本ずつ)
- `tests/test_virtual_fabric.py`: valid が空、invalid がそれぞれ 1 件 (パスと ADR を含む)、`vm_egress_paths` (vSwitch 経由・SR-IOV)、`l1_interface_supports` が 1 段だけ返す、エクスポーターの `attached_interfaces`
- `tests/test_refs.py` の `NOT_REFERENCES` / `KEYED_REFERENCES` は変えない (新しい文字列のフィールドがない)

## 5. 実装の順序と影響

1. derive の 2 関数とテスト
2. validator とテスト
3. エクスポーターの `attached_interfaces`
4. `docs/exporter-cytoscape.md`
5. `docs/reference/layer1.ja.md`

`experimental_vswitch_A_chain.yaml` は (3) に当たり、テストから参照されていないので、実装のコミットで消す。B / C も見直し、当たらなければ残す。
D6 の新しい error は、今まで曖昧だった L1 IF の `attaches_to: {interface:}` に付くので、1.0 の前に入れる。

## 申し送り

- `attached_interfaces` の逆向きは、ndl-viz で VM の出口を表示するときに足す
- `vm_egress_paths` を使う検査 (vSwitch のポートがあるのにその vSwitch にアップリンクがない、など) は次の ADR
