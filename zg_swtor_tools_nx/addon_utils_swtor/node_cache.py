"""Locate and read nodes of any type from SWTOR PBUK buckets (``*.bkt``).

An FQN cannot be turned into a bucket without scanning, but a scan only needs a regex over the raw
bucket bytes (nothing is decompressed). ``build_index`` does that scan once and returns a plain dict;
every later ``dump`` is one mmap slice + one zstd frame.

Nothing here writes files or keeps state between calls: persist the index / payloads yourself
(the index is JSON-serialisable as returned).

Bucket node header (little-endian; M = offset of the ``05 00 01 02|03`` marker):
    M-38  node ID (6 bytes)      M-22  class ID (8 bytes)      M  marker, then FQN\\0 extra\\0, then a zstd frame
(zlib frame in game versions up to at least 7.5; both are detected automatically)
Payload = decompressed frame, which may start with 0-7 zero pad bytes.

Lookup by node ID instead of FQN: ``find_by_ids``.

Needs: ``pip install zstandard`` (not bundled with Blender's Python; run the indexing with a system
Python and ship JSON / decoded dicts to Blender, or vendor a wheel).
"""
import mmap
import re
import struct
import zlib
from pathlib import Path

import zstandard

# Header tail: marker | FQN \0 | extra string \0 | frame start. Marker's 4th byte is 03 for most nodes
# and 02 for others (dynamic.*, cnd.*, schem.*, ach.*, ...); accepting only 03 drops ~8% of nodes.
# Frame start: zstd magic (current game versions) or a zlib header 78 01/5E/9C/DA (7.5 and older).
_ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
_FAST = re.compile(rb"\x05\x00\x01[\x02\x03]([\x20-\x7e]+)\x00([\x20-\x7e]*)\x00"
                   rb"(?:\x28\xb5\x2f\xfd|\x78[\x01\x5e\x9c\xda])")
_NBUCKETS = 997
_RESIDUE_SHIFT = 530          # empirical: bucket N holds node IDs with id % 997 == (N + 530) % 997


def bucket_for_id(node_id):
    """Bucket file number expected to contain a 48-bit header node ID (empirical formula)."""
    return ((node_id % _NBUCKETS) - _RESIDUE_SHIFT) % _NBUCKETS


def scan_bucket(data):
    """Yield ``(fqn, class_id, node_id, frame_offset)`` for every node, without decompressing.

    Args:
        data: bytes-like content of one bucket (bytes or mmap).
    """
    for m in _FAST.finditer(data):
        i = m.start()                                # offset of the marker
        if i < 38:                                   # not enough room for a node header
            continue
        yield (m.group(1).decode("latin1"),
               struct.unpack_from("<Q", data, i - 22)[0],            # class ID
               int.from_bytes(data[i - 38:i - 32], "little"),        # node ID
               m.end() - (4 if data[m.end() - 1] == 0xFD else 2))   # start of the frame (zstd: 4-byte magic, zlib: 2-byte header)


def _fqn_matcher(fqn_filter, match):
    """Build a predicate ``f(fqn) -> bool`` from a str / iterable of str / None.

    match: "prefix" (startswith), "contains" (substring) or "exact".
    """
    if fqn_filter is None:
        return lambda fqn: True
    pats = (fqn_filter,) if isinstance(fqn_filter, str) else tuple(fqn_filter)
    if match == "prefix":
        return lambda fqn: fqn.startswith(pats)
    if match == "contains":
        return lambda fqn: any(p in fqn for p in pats)
    if match == "exact":
        return lambda fqn: fqn in pats
    raise ValueError(f"match must be 'prefix', 'contains' or 'exact', not {match!r}")


def _bucket_files(bucket_dir):
    """Sorted list of ``*.bkt`` files under bucket_dir (numeric buckets in numeric order)."""
    files = Path(bucket_dir).rglob("*.bkt")
    return sorted(files, key=lambda p: (len(p.stem), p.stem))


def build_index(bucket_dir, fqn_filter=None, *, match="prefix", class_ids=None):
    """Scan all buckets and index the nodes that satisfy the selection criteria.

    Only header data is used (no decompression), so the criteria can be the FQN and class ID, not
    field values (see ``filter_index`` for those).

    Args:
        bucket_dir: directory holding the ``*.bkt`` files (searched recursively).
        fqn_filter: None -> every node; a str or iterable of str -> partial or complete FQN(s),
            e.g. ``"pcs."``, ``"itm.gen.armor"``, ``"pcs.bounty_hunter.male.cathar"``.
        match: how fqn_filter is applied: "prefix" (default), "contains" or "exact".
        class_ids: optional collection of int class IDs; keep only nodes of those classes.
    Returns:
        dict ``{fqn: {"bucket": str, "offset": int, "node_id": int, "class_id": int}}``.
        ``bucket`` is the file path relative to bucket_dir; ``offset`` is the zstd frame offset.
        If an FQN occurs twice the last occurrence wins.
    """
    wanted = _fqn_matcher(fqn_filter, match)
    classes = None if class_ids is None else set(class_ids)
    root = Path(bucket_dir)
    index = {}
    for path in _bucket_files(root):
        if path.stat().st_size == 0:
            continue
        with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            if mm[:4] != b"PBUK":                    # e.g. buckets.info or foreign files
                continue
            rel = path.relative_to(root).as_posix()
            for fqn, class_id, node_id, offset in scan_bucket(mm):
                if not wanted(fqn):
                    continue
                if classes is not None and class_id not in classes:
                    continue
                index[fqn] = {"bucket": rel, "offset": offset, "node_id": node_id, "class_id": class_id}
    return index


def find_by_ids(bucket_dir, ids, *, strict=False, fallback_scan=True):
    """Index the nodes with the given IDs, scanning as few buckets as possible.

    The bucket that should hold a node is computed from its ID (``bucket_for_id``) and only those files
    are scanned. IDs not found there (renamed bucket files, or the empirical formula failing) are searched
    for in a second pass over all buckets when ``fallback_scan`` is True.

    Args:
        bucket_dir: directory holding the ``*.bkt`` files (searched recursively). Files are expected to be
            named ``<N>.bkt`` for the fast path; any other name is covered by the fallback scan.
        ids: iterable of node IDs, full 64-bit (e.g. 16140948531385084051) or the 48-bit header form.
        strict: raise KeyError listing the IDs that were not found (default: they are silently absent).
        fallback_scan: allow the all-buckets second pass for IDs the fast path did not find.
    Returns:
        index dict ``{fqn: entry}`` (same format as build_index), usable with dump / iter_payloads / iter_nodes.
    Raises:
        KeyError: only if ``strict`` and some IDs were not found.
    """
    mask = (1 << 48) - 1
    wanted = {i & mask for i in ids}                         # 48-bit IDs still to find
    files = {p.stem: p for p in _bucket_files(bucket_dir)}   # bucket number (file stem) -> path
    root = Path(bucket_dir)
    index = {}

    def scan(path, nids):
        """Add entries for any of ``nids`` found in one bucket file; return the IDs found."""
        found = set()
        with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            if mm[:4] != b"PBUK":
                return found
            rel = path.relative_to(root).as_posix()
            for fqn, class_id, node_id, offset in scan_bucket(mm):
                if node_id in nids:
                    index[fqn] = {"bucket": rel, "offset": offset, "node_id": node_id, "class_id": class_id}
                    found.add(node_id)
        return found

    by_bucket = {}                                           # fast path: group IDs by computed bucket
    for nid in wanted:
        by_bucket.setdefault(str(bucket_for_id(nid)), set()).add(nid)
    for stem, nids in by_bucket.items():
        if stem in files and files[stem].stat().st_size:
            wanted -= scan(files[stem], nids)

    if wanted and fallback_scan:                             # slow path: everything not found yet
        for path in files.values():
            if not wanted:
                break
            if path.stat().st_size:
                wanted -= scan(path, wanted)

    if wanted and strict:
        raise KeyError("node IDs not found: " + ", ".join(f"0x{i:012x}" for i in sorted(wanted)))
    return index


def node_metadata(fqn, entry, id_prefix=0xE000):
    """Build the ``_metadata`` dict Jedipedia puts at the top of its JSON exports.

    The bucket header stores the node ID as 48 bits; the full 64-bit GUID is ``id_prefix << 48 | id``
    (prefix 0xE000 verified on item nodes). ``baseClass`` is the header class ID, which equals
    Jedipedia's base class on the nodes checked (items).

    Args:
        fqn: node FQN (the key in a build_index dict).
        entry: its index entry.
        id_prefix: 16-bit GUID prefix.
    Returns:
        {"id": str, "fqn": str, "baseClass": str}.
    """
    return {"id": str((id_prefix << 48) | entry["node_id"]), "fqn": fqn, "baseClass": str(entry["class_id"])}


def _entry_of(element, index=None):
    """Normalise anything produced by an index into its entry dict.

    Accepts an entry dict, an ``(fqn, entry)`` pair (``index.items()`` element) or an FQN string
    (then ``index`` is required).
    """
    if isinstance(element, dict):
        return element
    if isinstance(element, tuple) and len(element) == 2:
        return element[1]
    if isinstance(element, str):
        if index is None:
            raise ValueError("an FQN string needs the index it belongs to")
        return index[element]
    raise TypeError(f"cannot interpret {type(element).__name__} as an index element")


def _read_frame(buf, offset):
    """Decompress the single zstd or zlib frame starting at ``offset`` of ``buf`` (stops at frame end)."""
    view = memoryview(buf)[offset:]
    if bytes(view[:4]) == _ZSTD_MAGIC:
        return zstandard.ZstdDecompressor().decompressobj().decompress(view)
    return zlib.decompressobj().decompress(view)


def dump(bucket_dir, element, index=None, *, strip_pad=False):
    """Return the decompressed payload of one indexed node.

    Args:
        bucket_dir: same directory given to build_index.
        element: an entry dict (``index[fqn]``), an ``(fqn, entry)`` pair or an FQN str (+ index).
        index: dict from build_index; only needed when ``element`` is an FQN str.
        strip_pad: remove the 0-7 leading zero bytes (decode_node does this itself).
    Returns:
        bytes.
    """
    entry = _entry_of(element, index)
    with open(Path(bucket_dir) / entry["bucket"], "rb") as f, \
            mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        payload = _read_frame(mm, entry["offset"])
    return payload.lstrip(b"\0") if strip_pad else payload


def iter_payloads(bucket_dir, elements, *, strip_pad=False):
    """Yield ``(fqn, entry, payload)`` for many nodes, opening each bucket only once.

    Args:
        bucket_dir: same directory given to build_index.
        elements: a build_index dict, or an iterable of ``(fqn, entry)`` pairs.
        strip_pad: see dump().
    Yields:
        tuples ordered by bucket then offset (not by input order).
    """
    pairs = elements.items() if isinstance(elements, dict) else elements
    pairs = sorted(pairs, key=lambda kv: (kv[1]["bucket"], kv[1]["offset"]))
    root = Path(bucket_dir)
    current, f, mm = None, None, None
    try:
        for fqn, entry in pairs:
            if entry["bucket"] != current:           # switch bucket: close previous, map next
                if mm is not None:
                    mm.close(); f.close()
                current = entry["bucket"]
                f = open(root / current, "rb")
                mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
            payload = _read_frame(mm, entry["offset"])
            yield fqn, entry, (payload.lstrip(b"\0") if strip_pad else payload)
    finally:
        if mm is not None:
            mm.close(); f.close()


def iter_nodes(bucket_dir, elements, predicate=None, *, needle=None, decode=None, with_metadata=False):
    """Yield ``(fqn, entry, result)`` for nodes passing the checks, cheapest check first.

    Order of checks per node: (1) ``needle`` byte search on the raw payload, (2) ``decode``,
    (3) ``predicate`` on the decoded result. Use it to test field values.

    Args:
        bucket_dir: same directory given to build_index.
        elements: a build_index dict (ideally already narrowed by FQN / class) or (fqn, entry) pairs.
        predicate: callable(result) -> bool. None -> keep everything that passed the needle.
        needle: bytes that must occur in the raw payload. Strings are stored as plain bytes, so
            ``b"chest"`` is a valid pre-filter; numbers are compact ints and field IDs are
            delta-coded, so they are NOT reliably searchable. Skips decoding of non-matches.
        decode: callable(payload) -> object, e.g. ``partial(decode_node, schema=schema)``.
            None -> the predicate receives the raw payload bytes.
        with_metadata: call ``decode(payload, metadata=node_metadata(fqn, entry))`` so the decoded dict
            starts with ``"_metadata"`` (gom_decode.decode_node supports this keyword).
    """
    for fqn, entry, payload in iter_payloads(bucket_dir, elements):
        if needle is not None and needle not in payload:
            continue
        if decode:
            result = decode(payload, metadata=node_metadata(fqn, entry)) if with_metadata else decode(payload)
        else:
            result = payload
        if predicate is None or predicate(result):
            yield fqn, entry, result


def filter_index(bucket_dir, index, predicate, *, needle=None, decode=None, with_metadata=False):
    """Return the sub-index (same format as build_index) of nodes whose content passes ``predicate``.

    Args: see iter_nodes. Result entries are the original entries, so they work with dump().
    """
    return {fqn: entry for fqn, entry, _ in iter_nodes(bucket_dir, index, predicate,
                                                       needle=needle, decode=decode,
                                                       with_metadata=with_metadata)}
