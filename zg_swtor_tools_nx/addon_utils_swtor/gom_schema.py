"""Parse SWTOR's ``client.gom`` (GOM type definitions) into plain Python dicts.

What ``client.gom`` contains (reverse-engineered; verified against the PCS field IDs and
enum values documented in the handoff):

* Enum definitions   : the enum's member names, as plain text. NO enum-type name.
* Field definitions  : field ID -> declared type (see "Type specs"). NO field name.
* Class definitions  : class ID -> list of field IDs. NO class name.
* A few named records: FQN-like names with their own IDs (``named_nodes``).

Names are NOT stored. Every enum / field / class record carries a 32-bit hash of its name:

    hash = FNV-1a 32-bit over the UPPERCASE ASCII name   (offset 0x811C9DC5, prime 0x01000193)

Verified: 7/7 documented field names, plus ``appAppearanceSlot``, ``appEyeColor`` and
``appPlayerCustomizationSet`` (class ``0x40000003970f92b2``) match their records exactly.
So names can only be *recovered* from a dictionary of candidate names (``GomSchema.add_names``);
KNOWN_NAMES below seeds it with every name documented so far. Any text source that contains the
identifiers (e.g. the output of ``strings`` on the game executable, Jedipedia / PugTools labelled
exports) can be fed to ``add_names``.

File layout (all little-endian):
    'DBLB' u32 version(=2)
    records, each starting on an 8-byte aligned offset:
        u32 length          record length in bytes, including these 16 header bytes
        u32 name_hash       FNV-1a of the uppercase name (0 for named_nodes)
        u32 id_lo, u32 id_hi
            -> 64-bit ID = (id_hi << 32) | id_lo, e.g. 0x4000000316c18126
        body...
    Record kind is identified by body u16[1..3]:
        (0x1e, 0x1c, 0x1d)  enum
        (0x20, 0x1e, 0x1f)  field
        (0x34, 0x32, 0x33)  class
        (0x1c, 0x1a, 0x1b)  small stub record (kept raw)
        anything else       FQN-named record with its own zstd payload (kept as name -> ID only)

Enum body : u16 flags, 3 x u16 (constants), u16 count, u32 table_offset, NUL-terminated member
            strings, then ``count`` x u16 member-string offsets (record-relative) at table_offset.
            Member VALUES are not stored: value = member index + ``enum_base`` (see GomSchema).
Field body: u16 flags, 3 x u16, u16 a, u16 b (meaning unknown, kept), u32 spec_offset (=0x20),
            then a type spec at spec_offset.
Class body: u16 flags, 3 x u16, u64 ref1, u64 ref2 (meaning unknown, kept), u32 attrs,
            u16 fields_offset, u16 field_count, u16, u16, u32, then field_count x u64 field IDs
            at fields_offset.

Type specs (recursive):
    tag byte, then
        5 enum / 9 object / 15 reference : u64 ID follows (enum ID / class ID / target ID)
        7  list  : 1 child spec
        8  map   : 2 child specs (key, value)
        24 tuple : u8 count, then ``count`` child specs
        others   : no payload
    Tag names follow Jedipedia's types.json (TAG_NAMES): 1 Id, 2 Integer, 3 Boolean, 4 Float, 5 Enum,
    6 String, 7 List, 8 LookupList (map), 9 ClassView (object), 14 ScriptRef, 15 NodeRef, 17 Timer,
    18 Vector3, 20 TimeInterval, 21 DateTime, 24 Tuple ... gom_decode currently reads 1-9; the
    others raise until their stream encoding is known.
"""
import json
import mmap
import re
import struct

# --- name hashing -----------------------------------------------------------------------------
_FNV_OFFSET = 0x811C9DC5
_FNV_PRIME = 0x01000193

# Jedipedia's data type list (types.json), shared by client.gom specs and node-stream tags.
TAG_NAMES = {1: "Id", 2: "Integer", 3: "Boolean", 4: "Float", 5: "Enum", 6: "String", 7: "List",
             8: "LookupList", 9: "ClassView", 10: "Association", 11: "Array", 12: "Table", 13: "Cubic",
             14: "ScriptRef", 15: "NodeRef", 16: "GuiControl", 17: "Timer", 18: "Vector3", 19: "FsGuid",
             20: "TimeInterval", 21: "DateTime", 22: "Raw_Data", 23: "FuncRef", 24: "Tuple", 25: "Any"}

# --- type tags (client.gom spec tags; 2/4/5/6/7/8/9 equal the node-stream tags) ----------------
T_ID, T_INT, T_BOOL, T_FLOAT, T_ENUM, T_STR, T_LIST, T_MAP, T_OBJ, T_REF, T_TUPLE = 1, 2, 3, 4, 5, 6, 7, 8, 9, 15, 24
_ID_TAGS = (T_ENUM, T_OBJ, T_REF)        # spec tags followed by a u64 ID

# --- record kind signatures: body u16[1], u16[2], u16[3] ---------------------------------------
_SIG_ENUM = (0x1E, 0x1C, 0x1D)
_SIG_FIELD = (0x20, 0x1E, 0x1F)
_SIG_CLASS = (0x34, 0x32, 0x33)
_SIG_STUB = (0x1C, 0x1A, 0x1B)

# Names documented in swtor_pcs_handoff.md. Every one was verified by hash against client.gom.
KNOWN_NAMES = (
    "utlTemplateId", "locTextRetrieverMap",
    "appPlayerCustomizationSet", "appPcsCustomizationSlots", "appPcsSliderMap", "appPcsHeadSkeletonMap",
    "appPcsSkeletonDisplayList", "appPcsCustomizationSlotNameIds", "appPcsSkeletonRandomWeights",
    "appAppearanceSlot", "appAppearanceSlotType", "appAppearanceSlotModelID",
    "appAppearanceSlotMaterialIndex", "appAppearanceSlotAttachments", "appAppearanceSlotRandomWeight",
    "appAppearanceSlotPaidPermissionBit", "appAppearanceSlotFxSpecs", "appAppearanceSlotFxData",
    "appEyeColor",
)


def name_hash(name):
    """Return the 32-bit hash client.gom stores for ``name`` (FNV-1a over the uppercased name).

    Args:
        name: identifier such as ``"appAppearanceSlotType"`` (case-insensitive).
    Returns:
        int in [0, 2**32).
    """
    h = _FNV_OFFSET
    for c in name.upper().encode("latin1"):
        h = ((h ^ c) * _FNV_PRIME) & 0xFFFFFFFF
    return h


# --- type spec parsing ---------------------------------------------------------------------------
def _parse_spec(buf, pos):
    """Parse one recursive type spec from ``buf`` at ``pos``.

    Returns:
        (spec, new_pos) where spec = {"tag": int, "id": int | None, "of": [child specs]}.
    """
    tag = buf[pos]
    pos += 1
    ident, children = None, []
    if tag in _ID_TAGS:                       # enum / object / reference: 8-byte ID
        ident = struct.unpack_from("<Q", buf, pos)[0]
        pos += 8
    if tag == T_LIST:                         # list<child>
        child, pos = _parse_spec(buf, pos)
        children = [child]
    elif tag == T_MAP:                        # map<key, value>
        key, pos = _parse_spec(buf, pos)
        val, pos = _parse_spec(buf, pos)
        children = [key, val]
    elif tag == T_TUPLE:                      # tuple: u8 count then that many specs
        count = buf[pos]
        pos += 1
        for _ in range(count):
            child, pos = _parse_spec(buf, pos)
            children.append(child)
    return {"tag": tag, "id": ident, "of": children}, pos


def spec_to_str(spec):
    """Compact human-readable form of a type spec, e.g. ``map<int, map<enum:0x...124, list<int>>>``."""
    base = TAG_NAMES.get(spec["tag"], f"tag{spec['tag']}")
    if spec["id"] is not None:
        base += f":0x{spec['id']:x}"
    if spec["of"]:
        base += "<" + ", ".join(spec_to_str(c) for c in spec["of"]) + ">"
    return base


# --- record parsing ----------------------------------------------------------------------------
def parse_client_gom(data):
    """Decode the bytes of ``client.gom`` into a plain dict (no file access, nothing saved).

    Args:
        data: bytes-like content of client.gom.
    Returns:
        dict with
          "enums"       {enum_id: {"hash": int, "members": [str, ...]}}
          "fields"      {field_id: {"hash": int, "type": spec, "info": (a, b), "flags": int}}
          "classes"     {class_id: {"hash": int, "fields": [field_id, ...], "ref1": int, "ref2": int,
                                    "attrs": int, "flags": int}}
          "named_nodes" {fqn: id}   (FQN-like records; payload not decoded)
          "stubs"       [{"id": int, "raw": bytes}]
    Raises:
        ValueError: if the magic is wrong or a record is malformed.
    """
    data = bytes(data)
    if data[:4] != b"DBLB":
        raise ValueError("not a client.gom file (missing 'DBLB' magic)")
    out = {"enums": {}, "fields": {}, "classes": {}, "named_nodes": {}, "stubs": []}
    pos = 8                                              # records start after magic + version
    while pos + 16 <= len(data):
        length, nhash, id_lo, id_hi = struct.unpack_from("<IIII", data, pos)
        if length < 16 or pos + length > len(data):      # trailing padding / end of file
            break
        rec_id = (id_hi << 32) | id_lo
        rec = data[pos:pos + length]
        flags, s1, s2, s3 = struct.unpack_from("<HHHH", rec, 16)
        sig = (s1, s2, s3)

        if sig == _SIG_ENUM:
            count, table = struct.unpack_from("<HI", rec, 24)
            offs = struct.unpack_from(f"<{count}H", rec, table)
            members = [rec[o:rec.index(b"\0", o)].decode("latin1") for o in offs]
            out["enums"][rec_id] = {"hash": nhash, "members": members}

        elif sig == _SIG_FIELD:
            info = struct.unpack_from("<HH", rec, 24)
            spec_off = struct.unpack_from("<I", rec, 28)[0]
            spec, _ = _parse_spec(rec, spec_off)
            out["fields"][rec_id] = {"hash": nhash, "type": spec, "info": info, "flags": flags}

        elif sig == _SIG_CLASS:
            ref1, ref2, attrs = struct.unpack_from("<QQI", rec, 24)
            fields_off, fcount = struct.unpack_from("<HH", rec, 44)
            fids = list(struct.unpack_from(f"<{fcount}Q", rec, fields_off)) if fcount else []
            out["classes"][rec_id] = {"hash": nhash, "fields": fids, "ref1": ref1, "ref2": ref2,
                                      "attrs": attrs, "flags": flags}

        elif sig == _SIG_STUB:
            out["stubs"].append({"id": rec_id, "raw": rec[16:]})

        else:                                            # FQN-named record (marker 05 00 01 02|03)
            i = rec.find(b"\x05\x00\x01", 16)
            if i >= 0:
                fqn = rec[i + 4:rec.index(b"\0", i + 4)].decode("latin1")
                out["named_nodes"][fqn] = rec_id
        pos = (pos + length + 7) & ~7                    # records are 8-byte aligned
    return out


class GomSchema:
    """Lookup helper around the dict returned by :func:`parse_client_gom`.

    Attributes:
        enums, fields, classes, named_nodes : the parsed tables (see parse_client_gom).
        names : {id: name} for every ID resolved through ``add_names`` (fields, classes, enums).
        enum_base : value of an enum's first member in node payloads (default 1).
            Verified for the appSlot* enum (Age=1 ... SkinColor=16 match the documented PCS slot
            types) and consistent with the "default value is omitted" behaviour of PCS slots.
            Not verified for other enums; change it here if another convention shows up.
    """

    def __init__(self, parsed, names=KNOWN_NAMES, enum_base=1):
        """Build lookup tables from parsed client.gom data.

        Args:
            parsed: dict from parse_client_gom.
            names: iterable of candidate names to resolve immediately (default: KNOWN_NAMES).
            enum_base: see class docstring.
        """
        self.enums = parsed["enums"]
        self.fields = parsed["fields"]
        self.classes = parsed["classes"]
        self.named_nodes = parsed["named_nodes"]
        self.enum_base = enum_base
        self.names = {}                  # hash-verified {id: name}
        self.unverified = {}             # {id: name} matched by ID only (hash differs: renamed / stale source)
        self.use_unverified = False      # True -> key_name() falls back to ``unverified``
        self.external = {}               # {id: name} for IDs ABSENT from client.gom (newer game data);
                                         # cannot be hash-checked, no type info, so enums stay numeric
        self.use_external = True         # True -> key_name() uses ``external``
        # hash -> [(kind, id)], used to match candidate names to records.
        self._by_hash = {}
        for kind, table in (("field", self.fields), ("class", self.classes), ("enum", self.enums)):
            for rid, rec in table.items():
                if rec["hash"]:
                    self._by_hash.setdefault(rec["hash"], []).append((kind, rid))
        if names:
            self.add_names(names)

    # -- names --------------------------------------------------------------------------------
    def add_names(self, candidates):
        """Resolve candidate names to IDs by hash and remember the matches.

        Args:
            candidates: iterable of identifier strings (extra whitespace / duplicates are fine).
        Returns:
            dict {"matched": {name: [(kind, id), ...]}, "unmatched": [name, ...]}.
            A name matching several records (32-bit hash collision) is assigned to all of them.
        """
        matched, unmatched = {}, []
        for name in dict.fromkeys(c.strip() for c in candidates if c and c.strip()):
            hits = self._by_hash.get(name_hash(name))
            if not hits:
                unmatched.append(name)
                continue
            matched[name] = list(hits)
            for _kind, rid in hits:
                self.names[rid] = name
        return {"matched": matched, "unmatched": unmatched}

    def add_names_from_binary(self, source, **harvest_kwargs):
        """harvest_names(source) + add_names, with a report of what the binary resolved.

        Args:
            source: path or bytes of the binary to mine (e.g. the game executable).
            harvest_kwargs: forwarded to harvest_names (min_len, max_len, wide).
        Returns:
            dict {"candidates": int, "matched_names": int,
                  "newly_resolved": {"fields": int, "classes": int, "enums": int},
                  "unresolved": {"fields": int, "classes": int, "enums": int}}.
            "newly_resolved" counts IDs that had no verified name before this call.
        """
        tables = {"fields": self.fields, "classes": self.classes, "enums": self.enums}
        before = {k: sum(1 for i in t if i in self.names) for k, t in tables.items()}
        cands = harvest_names(source, **harvest_kwargs)
        res = self.add_names(cands)
        after = {k: sum(1 for i in t if i in self.names) for k, t in tables.items()}
        for rid in [r for r in self.unverified if r in self.names]:   # promoted to verified
            del self.unverified[rid]
        return {"candidates": len(cands), "matched_names": len(res["matched"]),
                "newly_resolved": {k: after[k] - before[k] for k in tables},
                "unresolved": {k: len(t) - after[k] for k, t in tables.items()}}

    def name_of(self, rid, default=None):
        """Name of a field / class / enum ID, or ``default`` if it has not been resolved."""
        return self.names.get(rid, default)

    def key_name(self, rid):
        """Name used for dict keys by the decoder: verified, else external (if enabled), else unverified (if enabled), else None."""
        n = self.names.get(rid)
        if n is None and self.use_external:
            n = self.external.get(rid)
        if n is None and self.use_unverified:
            n = self.unverified.get(rid)
        return n

    def add_id_names(self, id_names):
        """Attach names from an {id: name} or {id: [names]} source, checking each by hash.

        With several candidates per ID (Jedipedia current name + aliases + old names) the one whose
        hash equals the record's stored hash is the verified name for this client.gom version.
        If none matches, the first candidate goes to ``unverified`` (only used when
        ``use_unverified`` is True). IDs absent from client.gom go to ``external`` (first candidate =
        current name): a 64-bit ID names the same field in newer game data, but it cannot be
        hash-checked here and has no type info, so its enum values stay numeric.

        Returns:
            dict {"verified": int, "unverified": int, "external": int}.
        """
        tables = (self.fields, self.classes, self.enums)
        res = {"verified": 0, "unverified": 0, "external": 0}
        for rid, cand in id_names.items():
            rec = next((t[rid] for t in tables if rid in t), None)
            cands = [cand] if isinstance(cand, str) else list(cand)
            if rec is None:
                if cands and rid not in self.external:
                    self.external[rid] = cands[0]
                    res["external"] += 1
                continue
            hit = next((n for n in cands if name_hash(n) == rec["hash"]), None)
            if hit is not None:
                self.names[rid] = hit
                res["verified"] += 1
            elif cands and rid not in self.names:
                self.unverified[rid] = cands[0]
                res["unverified"] += 1
        return res

    def add_name_sources(self, *sources):
        """Use one or more {id: name | [names]} maps (see names_from_jedipedia / names_from_json / names_from_xml) in two passes.

        Pass 1 hash-matches every name of every source against all records, which also names
        records whose ID is missing from, or differs in, the sources. Pass 2 applies the ID pairs
        through add_id_names (verified / unverified split).

        Returns:
            dict {"hash_matched": int, "by_id": {...add_id_names result...}}.
        """
        pool = {n for src in sources for v in src.values() for n in ((v,) if isinstance(v, str) else v)}
        before = len(self.names)
        self.add_names(pool)
        summary = {"hash_matched": len(self.names) - before, "by_id": {"verified": 0, "unverified": 0, "external": 0}}
        for src in sources:
            for k, v in self.add_id_names(src).items():
                summary["by_id"][k] += v
        # an ID that ended up verified through a later source must not stay in ``unverified``
        for rid in list(self.unverified):
            if rid in self.names:
                del self.unverified[rid]
        return summary

    # -- fields / enums -----------------------------------------------------------------------
    def field_type(self, fid):
        """Type spec dict of a field ID, or None if the field is unknown."""
        rec = self.fields.get(fid)
        return rec["type"] if rec else None

    def enum_name(self, enum_id, value):
        """Member name for an enum value, or ``str(value)`` if it cannot be mapped.

        Args:
            enum_id: 64-bit enum type ID (from a field's type spec).
            value: integer read from the node payload.
        """
        members = self.enums.get(enum_id, {}).get("members")
        idx = int(value) - self.enum_base
        if members is not None and 0 <= idx < len(members):
            return members[idx]
        return str(value)

    def enum_value(self, enum_id, member):
        """Inverse of enum_name: integer value of a member name (None if unknown)."""
        members = self.enums.get(enum_id, {}).get("members", [])
        return members.index(member) + self.enum_base if member in members else None

    def describe_field(self, fid):
        """Readable summary ``"<name or id>: <type>"`` for debugging."""
        spec = self.field_type(fid)
        label = self.names.get(fid, f"0x{fid:x}")
        return f"{label}: {spec_to_str(spec) if spec else '?'}"


_IDENT_ASCII = re.compile(rb"[A-Za-z_][A-Za-z0-9_]{3,95}")
_IDENT_WIDE = re.compile(rb"(?<![\x20-\x7e])(?:[A-Za-z_]\x00)(?:[A-Za-z0-9_]\x00){3,95}")


def harvest_names(source, min_len=4, max_len=96, wide=True):
    """Collect identifier-like strings from any binary (executable, DLL, .tor-extracted resource...).

    Intended as a candidate pool for GomSchema.add_names: nothing is validated here.

    Args:
        source: file path (str / Path; read through mmap, so large files are fine) or bytes.
        min_len, max_len: identifier length bounds (letters, digits, underscore; no leading digit).
        wide: also collect UTF-16LE strings (common in Windows binaries).
    Returns:
        set of str.
    """
    pats = [_IDENT_ASCII] + ([_IDENT_WIDE] if wide else [])
    found = set()

    def scan(buf):
        for pat in pats:
            for m in pat.finditer(buf):
                raw = m.group(0)
                text = raw.decode("utf-16-le") if pat is _IDENT_WIDE else raw.decode("ascii")
                if min_len <= len(text) <= max_len:
                    found.add(text)

    if isinstance(source, (bytes, bytearray, memoryview)):
        scan(bytes(source))
    else:
        with open(source, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            scan(mm)
    return found


def names_from_jedipedia(path, sections=("fields", "classes", "enums")):
    """Read the Jedipedia File Reader export made with ``copy(Object.entries(GOM))``.

    File layout: a JSON list of ``[section, data]`` pairs. ``fields`` / ``classes`` / ``enums`` are
    ``{id: current name}``; ``aliases`` and ``knownNames`` are ``{kind: {id: [names]}}`` holding
    alternative / historical names of renamed items.

    Args:
        path: JSON file path.
        sections: which kinds to read ("associations" is not in client.gom).
    Returns:
        {int id: [name, ...]} with the current name first, then aliases and old names (deduplicated).
        Pass it to GomSchema.add_name_sources, which picks the name matching client.gom's hash.
    """
    with open(path, encoding="utf-8-sig") as f:
        doc = dict(json.load(f))
    out = {}
    for kind in sections:
        for k, name in doc.get(kind, {}).items():
            out.setdefault(int(k), []).append(name)
        for extra in ("aliases", "knownNames"):
            for k, names in doc.get(extra, {}).get(kind, {}).items():
                lst = out.setdefault(int(k), [])
                lst.extend(n for n in names if n not in lst)
    return out


def names_from_json(path, sections=("fields", "classes", "enums")):
    """Read a Jedipedia-style GOM.json ({"fields": {id: name}, "classes": ..., "enums": ...}).

    Args:
        path: JSON file path.
        sections: which top-level sections to merge ("associations" is not in client.gom).
    Returns:
        {int id: name}. Nothing is written anywhere.
    """
    with open(path, encoding="utf-8-sig") as f:
        doc = json.load(f)
    return {int(k): v for sec in sections for k, v in doc.get(sec, {}).items()}


def names_from_xml(path):
    """Read a ``<Gom_Field Id="...">name</Gom_Field>`` list (Gom_Fields.xml) into {int id: name}.

    A regex is used instead of an XML parser because the file has several root-level quirks
    (BOM, line breaks between elements) and only this one element shape.
    """
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    return {int(i): n for i, n in re.findall(r'Id="(\d+)">([^<]*)<', text)}


def load_schema(path_or_bytes, names=KNOWN_NAMES, enum_base=1):
    """Parse client.gom (path or raw bytes) straight into a :class:`GomSchema`.

    Args:
        path_or_bytes: filesystem path (str / Path) or the file's bytes.
        names: candidate names to resolve at load time (default: KNOWN_NAMES).
        enum_base: see GomSchema.
    """
    if isinstance(path_or_bytes, (bytes, bytearray, memoryview)):
        data = path_or_bytes
    else:
        with open(path_or_bytes, "rb") as f:
            data = f.read()
    return GomSchema(parse_client_gom(data), names=names, enum_base=enum_base)
