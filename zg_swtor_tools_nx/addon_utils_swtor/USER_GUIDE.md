# SWTOR node tools: user guide

Modules: `node_cache.py` (find and read nodes in `*.bkt` buckets), `gom_decode.py` (payload bytes to dict),
`gom_schema.py` (names and enums from `client.gom`), `tag_survey.py` (diagnostics, not covered here).
Requires `pip install zstandard` for `node_cache.py` (zlib frames from older game versions need nothing extra).
Nothing here writes files: you save whatever you need.

## 0. Common setup

```python
from functools import partial
from node_cache import (build_index, find_by_ids, dump, iter_payloads, iter_nodes, filter_index,
                        node_metadata)
from gom_decode import decode_node
from gom_schema import load_schema, names_from_jedipedia

BUCKETS = r"path\to\buckets"             # folder with the *.bkt files (searched recursively)

# Schema: field/class names and enum member names. Optional but recommended.
schema = load_schema("client.gom")
schema.add_name_sources(names_from_jedipedia("client_gom_2026-12-19.json"))
# Optional switches (defaults shown):
#   schema.use_external   = True    # names for IDs that client.gom does not declare (server-only fields)
#   schema.use_unverified = False   # names whose hash does not match client.gom (47 fields); numeric key if False
#   schema.enum_base      = 1       # enum value of an enum's first member
```

### Key concepts

* **Index**: `{fqn: entry}` where `entry = {"bucket": "0.bkt", "offset": int, "node_id": int, "class_id": int}`.
  Built by one scan of the buckets (headers only, no decompression). Any function below that takes an index
  also accepts a sub-dict of it.
* **Payload**: the decompressed node bytes (`bytes`). `decode_node` turns it into a dict.
* **Node ID**: the bucket header stores 48 bits. The full 64-bit ID Jedipedia shows is `0xE000 << 48 | node_id`.
* **`_metadata`**: pass `metadata=node_metadata(fqn, entry)` to `decode_node` to get Jedipedia's
  `{"id", "fqn", "baseClass"}` header (plus `"glommed"` when present) as the first key.
* Decoded values: ints are strings (`"1265"`), bools are `True/False`, floats are floats, enums are member names
  (numeric strings if unknown), field keys are names (decimal-ID strings if unknown).

### Function reference

| Function | Signature | Returns |
|---|---|---|
| `build_index` | `(bucket_dir, fqn_filter=None, *, match="prefix", class_ids=None)` | index dict |
| `find_by_ids` | `(bucket_dir, ids, *, strict=False, fallback_scan=True)` | index dict |
| `dump` | `(bucket_dir, element, index=None, *, strip_pad=False)` | payload `bytes` |
| `iter_payloads` | `(bucket_dir, elements, *, strip_pad=False)` | yields `(fqn, entry, payload)` |
| `iter_nodes` | `(bucket_dir, elements, predicate=None, *, needle=None, decode=None, with_metadata=False)` | yields `(fqn, entry, result)` |
| `filter_index` | `(bucket_dir, index, predicate, *, needle=None, decode=None, with_metadata=False)` | sub-index dict |
| `node_metadata` | `(fqn, entry, id_prefix=0xE000)` | `{"id","fqn","baseClass"}` (strings) |
| `decode_node` | `(payload, schema=None, names=None, enums=None, metadata=None)` | decoded dict (`_trailing` = unread bytes, 0 is good) |

Parameter notes:

* `fqn_filter`: `None` (all nodes), a string, or a list of strings.
* `match`: `"prefix"` (default, `startswith`), `"contains"` (substring), `"exact"`.
* `class_ids`: collection of int class IDs; header-only filter, cheap.
* `element` (for `dump`): an entry dict (`index[fqn]`), an `(fqn, entry)` pair, or an FQN string plus `index=`.
* `elements` (for `iter_*`): an index dict, or an iterable of `(fqn, entry)` pairs.
* `predicate` in `filter_index` is a required positional argument; pass `None` for "keep everything that passes the other checks".
* `decode`: a callable `decode(payload)`. With `with_metadata=True` it is called as `decode(payload, metadata=...)`.
* `names=False` / `enums=False` in `decode_node` disable name or enum conversion even when a schema is given.

---

## 1. Decode a single node

### By FQN

```python
fqn = "abl.pvp.warzone.ship.temp.teama560score/0/1"

index = build_index(BUCKETS, fqn, match="exact")     # scans all buckets once, keeps one entry
entry = index[fqn]                                    # KeyError if the FQN does not exist

payload = dump(BUCKETS, entry)                        # decompressed bytes
node = decode_node(payload, schema, metadata=node_metadata(fqn, entry))
```

If you decode many single nodes over time, build the full index once and reuse it. Each `dump` then
costs one decompression and no scan:

```python
index = build_index(BUCKETS)                          # all nodes; keep in memory or save as JSON yourself
node = decode_node(dump(BUCKETS, index[fqn]), schema, metadata=node_metadata(fqn, index[fqn]))
```

### By ID

`find_by_ids` accepts full 64-bit IDs (as shown by Jedipedia / PugTools) or the 48-bit header form, and returns the
same kind of index dict as `build_index`:

```python
index = find_by_ids(BUCKETS, [16140948531385084051])
fqn, entry = next(iter(index.items()))
node = decode_node(dump(BUCKETS, entry), schema, metadata=node_metadata(fqn, entry))
```

How it works: the bucket that should hold each node is computed from its ID (`bucket_for_id`), and only those
files are scanned. IDs not found there are looked for in a second pass over all buckets.

| Parameter | Meaning |
|---|---|
| `ids` | iterable of node IDs (any mix of 64-bit and 48-bit) |
| `strict=False` | `True` raises `KeyError` listing the IDs not found; `False` leaves them out of the result |
| `fallback_scan=True` | `False` disables the all-buckets second pass (fast path only) |

* The fast path expects bucket files named `<N>.bkt`. Renamed files (e.g. `0 (current).bkt`) are still found,
  through the fallback pass, which scans every bucket; that is correct but slower.
* `bucket_for_id` is an empirical formula, checked on all 723 nodes of one 7.5 bucket only; the fallback pass
  covers it if it ever points to the wrong file.
* Without `strict`, compare what you asked for with `{e["node_id"] for e in index.values()}`.

---

## 2. Decode a list of nodes

Do not loop `build_index` or the single-node recipe per node: every `build_index` call rescans all buckets.
Scan once, then read in one pass; `iter_payloads` opens each bucket file once and reads nodes in file order.

### Known FQNs

```python
fqns = ["abl.pvp.warzone.ship.temp.teama560score/0/1",
        "npc.test.bret.space_dungeon.dungeon_test_end"]

index = build_index(BUCKETS, fqns, match="exact")     # one scan for the whole list
nodes = {fqn: decode_node(payload, schema, metadata=node_metadata(fqn, entry))
         for fqn, entry, payload in iter_payloads(BUCKETS, index)}
```

* FQNs that do not exist are silently absent from `index`: compare `set(fqns) - set(index)`.
* Results come in bucket/offset order, not in your list order (it is a dict, so look up by FQN).
* If you already hold a full index, skip the scan: `sub = {f: full_index[f] for f in fqns if f in full_index}`.

### Known IDs

```python
index = find_by_ids(BUCKETS, ids)                     # scans only the buckets that hold these IDs
nodes = {fqn: decode_node(payload, schema, metadata=node_metadata(fqn, entry))
         for fqn, entry, payload in iter_payloads(BUCKETS, index)}
```

---

## 3. Select and decode by partial FQN path

```python
# every node under a prefix
index = build_index(BUCKETS, "itm.gen.offset.")                    # match="prefix" (default)

# several prefixes at once
index = build_index(BUCKETS, ["itm.eq.", "itm.gen."])

# substring anywhere in the FQN
index = build_index(BUCKETS, "artifact", match="contains")

# prefix plus a class filter (header-only, no decompression)
ITM_CLASS = 4611686018445921550                                     # itmItem (0x40000000011ACD0E)
index = build_index(BUCKETS, "itm.", class_ids=[ITM_CLASS])

# decode everything selected
nodes = {fqn: result for fqn, entry, result in iter_nodes(
            BUCKETS, index, decode=partial(decode_node, schema=schema), with_metadata=True)}
```

`partial(decode_node, schema=schema)` is the `decode` callable; `with_metadata=True` makes `iter_nodes`
call it as `decode(payload, metadata=node_metadata(fqn, entry))`, so each result starts with `_metadata`.
`build_index(BUCKETS)` with no filter returns every node of every bucket: indexing is cheap, decoding all of
them is not, so narrow first.

---

## 4. Select and decode by raw byte search

`needle` is searched in the decompressed payload as a plain `bytes in bytes` test, before any decoding.
It is the fastest content test: it skips the expensive decode for non-matches.

```python
index = build_index(BUCKETS, "abl.")                                # narrow first with FQN and/or class

# which nodes contain this text? (case-sensitive, UTF-8 bytes)
hits = filter_index(BUCKETS, index, None, needle=b"Republic Score")   # sub-index; predicate must be None

# then decode only those
nodes = {fqn: decode_node(payload, schema, metadata=node_metadata(fqn, entry))
         for fqn, entry, payload in iter_payloads(BUCKETS, hits)}
```

Or in one pass: `iter_nodes(BUCKETS, index, needle=b"Republic Score", decode=partial(decode_node, schema=schema), with_metadata=True)`.

What is searchable:

* **Strings**: stored as raw bytes, so `b"chest"` works.
* **Integers**: stored as variable-width compact ints, not as plain bytes. Use this to build the byte pattern
  of a value (checked on `6035`, `-3` and a 64-bit node ID in real nodes):

```python
def int_needle(v):
    """Byte pattern of a compact int as stored in payloads (assumes minimal width, as observed)."""
    if v < 0:
        m = -v; n = max(1, (m.bit_length() + 7) // 8)
        return bytes([0xBF + n]) + m.to_bytes(n, "big")          # negative: C0..C7 + magnitude
    if v < 0xC0:
        return bytes([v])                                         # small values are one byte
    n = (v.bit_length() + 7) // 8
    return bytes([0xC7 + n]) + v.to_bytes(n, "big")              # C8..CF + big-endian bytes

# nodes that reference node 0xE000163BA3FEA8A0 anywhere in a value
hits = filter_index(BUCKETS, index, None, needle=int_needle(16140925509906114720))
```

* **Not searchable**: field IDs (delta-coded) and floats are impractical; small ints give many false positives.
  Treat a needle as a pre-filter: confirm with a predicate (section 5) when the pattern is ambiguous.
* Searching the whole game (`build_index(BUCKETS)`) decompresses every node once; it is a one-off cost, so
  narrow by FQN/class where you can.
* The payload includes the glommed-class prefix bytes; this only matters for patterns that begin at byte 0.

---

## 5. Select and decode by data content

Pass `decode` and a `predicate`. `predicate` receives the decoded dict (or raw payload bytes if `decode` is
`None`) and returns truthy to keep the node. `filter_index` returns the matching sub-index; `iter_nodes`
yields the decoded result too, so one pass can both test and collect:

```python
index = build_index(BUCKETS, "abl.")                                # narrow first

def safe_decode(payload, metadata=None):
    """A node with an unsupported encoding must not abort the whole scan."""
    try:
        return decode_node(payload, schema, metadata=metadata)
    except Exception:
        return None

def is_positive_effect(node):
    # node is None for undecodable payloads; keys are field names when the schema knows them
    return node is not None and node.get("effSlotType") == "conSlotEffectPositive"

# A) just the matching index entries
matching = filter_index(BUCKETS, index, is_positive_effect, decode=safe_decode, with_metadata=True)

# B) test and keep the decoded dicts in one pass
nodes = {fqn: node for fqn, entry, node in iter_nodes(
            BUCKETS, index, is_positive_effect, decode=safe_decode, with_metadata=True)}
```

Combine with a needle to skip decoding most nodes (the needle must be bytes that really occur in the raw
payload: strings do, enum member names and field names do not, because payloads store enums as numbers):

```python
nodes = {fqn: node for fqn, entry, node in iter_nodes(
            BUCKETS, index, is_positive_effect,
            needle=b"Republic Score",     # a raw string stored in the payload; enum names are NOT raw text
            decode=safe_decode, with_metadata=True)}
```

Notes for predicates:

* Compare against what the decoder returns: ints as strings (`node["itmBaseLevel"] == "98"`), enums as member
  names (`"itmQualityArtifact"`), bools as `True/False`, and a field absent from the payload as `.get(...) is None`
  (fields equal to their default are omitted by the game).
* A field the schema cannot name appears under its decimal ID string; resolve it with
  `schema.add_names([...])` or filter on that string.
* Nested data is plain dicts/lists, e.g. `node["effSubEffects"][0]["effActions"]`.
* Without a schema, `decode=partial(decode_node)` still works but keys are numeric ID strings and enums are numbers.
* `decode_node(...)["_trailing"] != 0` means bytes were left unread (an encoding is probably wrong or unsupported);
  `UnsupportedTagError` is raised when a value uses a stream tag the decoder cannot read (tags 10-14, 16, 17, 19,
  21-25). `safe_decode` above turns both into "skip", but `tag_survey.survey(...)` can list them if you need to know.

## 6. Cost summary

| Step | Cost |
|---|---|
| `build_index` | one regex pass over all bucket bytes, no decompression (about 1 s per 100 MB, per the earlier handoff measurement) |
| `dump` / `iter_payloads` | one mmap slice plus one decompression per node (about 0.1 ms per node) |
| `needle` test | one `bytes in bytes` search per decompressed payload |
| `decode_node` | Python parse, milliseconds per node; the dominant cost for large selections |

Order of narrowing, cheapest first: `fqn_filter` and `class_ids` (index time), then `needle`, then `decode` with a predicate.
