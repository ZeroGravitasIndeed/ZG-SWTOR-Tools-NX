"""Decoder for SWTOR GOM compact node payloads, with optional ID -> name / enum conversion.

Without a schema the output is identical to the original gom_decode.py (Jedipedia numerical layout):
    object -> {"_count": type id, "_numfields": n, "<field id>": value, ...}   (field ids = decimal strings)
    map    -> {"<key>": value}        list -> [values]      int/enum/string -> str      float -> float

With a schema (gom_schema.GomSchema, built from client.gom):
    * ``names=True`` : field-ID keys become field names where the ID has been resolved
      (GomSchema.add_names); unresolved IDs keep their decimal-string key.
    * ``enums=True`` : enum values become member names when the field's declared type points to a
      known enum (applies to plain fields, list elements, map keys and map values).
      Unmappable values stay numeric strings.

Stream primitives
  compact int : byte < 0xC0 is the value itself; 0xC8..0xCF = big-endian int of (tag-0xC7) bytes;
                0xC0..0xC7 = NEGATIVE, (tag-0xBF) big-endian magnitude bytes follow
                (C0 03 = -3, C7 + 8 bytes = int64; verified on -3 and on int64 values)
  type tags   : 20 time interval (compact int) | 01 id (compact int, assumed) | 03 bool (compact int) | 02 int | 04 float32 (LE) | 05 enum | 06 string (len + bytes) | 07 list | 08 map | 09 object
  object      : <type id> <num fields>, then per field: <field-id DELTA> <tag> <value>
                (field id = previous id in the same object + delta; first delta is relative to 0)
  list        : [elem tag] <n> <n>   then n x (<1-based index> <value of elem tag>)
  map         : [key tag] [value tag] <n> <n>   then n x (<key> <value>); a STRING key is preceded by a D2 byte
Leading zero pad bytes (0-7) at the start of the payload are stripped first.
"""
import struct

ID, INT, BOOL, FLOAT, ENUM, STR, LIST, MAP, OBJ = 1, 2, 3, 4, 5, 6, 7, 8, 9
NODE_REF, VECTOR3 = 15, 18
STR_KEY_MARKER = 0xD2                        # precedes every string KEY of a map (1147/1147 cases in the 7.5 bucket)
TIME_INTERVAL = 20                           # Jedipedia 'TimeInterval': compact int (milliseconds; 14 C9 05 DC = 1500)
# Tag names follow Jedipedia's types.json (see gom_schema.TAG_NAMES). BOOL is verified on real nodes
# (compact int 0/1 -> bool); ID (tag 1) is assumed to be a compact int and is unverified.
# TimeInterval (20) is verified as a compact int. NodeRef (15, compact int) and Vector3 (18, 3 x float32)
# are inferred from raw samples and need comparison with Jedipedia. Still unsupported (raise, naming the
# field): the other tags 10-25, e.g. 14 ScriptRef, 17 Timer, 21 DateTime.


class UnsupportedTagError(ValueError):
    """A value with a stream type tag the decoder cannot read yet.

    Attributes:
        tag: the tag number (see gom_schema.TAG_NAMES).
        offset: payload offset (after zero-pad stripping) of the tag byte.
        field: name or numeric ID of the field being read, or None.
    """

    def __init__(self, tag, offset, field):
        super().__init__(f"unknown type tag {tag} at {offset} (field {field})")
        self.tag, self.offset, self.field = tag, offset, field


class GomReader:
    """Sequential reader over one (already de-padded) node payload.

    Args:
        data: payload bytes without leading zero padding.
        schema: optional gom_schema.GomSchema; enables name / enum conversion.
        watch: optional collection of tag numbers to log; every value read with one of them appends
            ``(tag, field_id, offset)`` to ``self.hits`` (used by tag_survey).
        names: convert field-ID keys to names (needs schema; default True when a schema is given).
        enums: convert enum values to member names (needs schema; default True when a schema is given).
    """

    def __init__(self, data, schema=None, names=None, enums=None, watch=None):
        self.d = data
        self.i = 0                                   # read cursor
        self.last_field = None                       # field name/ID being read, for error messages
        self.cur_fid = None                          # numeric ID of the field being read
        self.watch = frozenset(watch) if watch else None
        self.hits = []                               # (tag, field_id, offset) for watched tags
        self.schema = schema
        self.names = bool(schema) and (True if names is None else names)
        self.enums = bool(schema) and (True if enums is None else enums)

    # -- primitives ---------------------------------------------------------------------------
    def rd(self):
        """Read one compact int (see module docstring) and advance the cursor."""
        b = self.d[self.i]
        if 0xC0 <= b <= 0xC7:                        # negative: (b - 0xBF) big-endian magnitude bytes
            n = b - 0xBF                             # C0 -> 1 byte (e.g. C0 03 = -3) ... C7 -> 8 bytes
            v = -int.from_bytes(self.d[self.i + 1:self.i + 1 + n], "big")
            self.i += 1 + n
            return v
        if 0xC8 <= b <= 0xCF:                        # multi-byte big-endian form
            n = b - 0xC7
            v = int.from_bytes(self.d[self.i + 1:self.i + 1 + n], "big")
            self.i += 1 + n
            return v
        self.i += 1
        return b

    # -- typed values ---------------------------------------------------------------------------
    def by_type(self, t, spec=None):
        """Read one value of stream tag ``t``.

        Args:
            t: stream type tag (INT, FLOAT, ENUM, STR, LIST, MAP, OBJ).
            spec: optional schema type spec (gom_schema) describing this value; only used for
                enum conversion and to descend into list / map element specs.
        """
        if self.watch and t in self.watch:
            self.hits.append((t, self.cur_fid, self.i))
        if t == BOOL:                                # assumed encoding: compact int 0 / 1
            return bool(self.rd())
        if t in (INT, ENUM, ID, TIME_INTERVAL, NODE_REF):
            # ID and NODE_REF (a 0xE000... node GUID) are assumed compact ints, unverified against Jedipedia;
            # TIME_INTERVAL is verified.
            v = self.rd()
            if t == ENUM and self.enums and spec and spec["tag"] == ENUM and spec["id"] is not None:
                return self.schema.enum_name(spec["id"], v)
            return str(v)
        if t == VECTOR3:                             # 12 raw bytes: 3 little-endian float32 (x, y, z)
            v = list(struct.unpack_from("<3f", self.d, self.i))
            self.i += 12
            return v
        if t == FLOAT:                               # 4 raw bytes, little-endian float32
            v = struct.unpack_from("<f", self.d, self.i)[0]
            self.i += 4
            return v
        if t == STR:
            n = self.rd()
            s = self.d[self.i:self.i + n].decode("utf-8", "replace")
            self.i += n
            return s
        if t == LIST:
            et = self.rd(); n = self.rd(); self.rd()   # element tag, count, repeated count
            child = spec["of"][0] if spec and spec["tag"] == LIST and spec["of"] else None
            out = []
            owner = self.cur_fid                     # nested objects change cur_fid; restore per element
            for _ in range(n):
                self.cur_fid = owner
                self.rd()                            # 1-based index (unused)
                out.append(self.by_type(et, child))
            return out
        if t == MAP:
            kt = self.rd(); vt = self.rd(); n = self.rd(); self.rd()
            kspec = vspec = None
            if spec and spec["tag"] == MAP and len(spec["of"]) == 2:
                kspec, vspec = spec["of"]
            out = {}
            owner = self.cur_fid
            for _ in range(n):
                self.cur_fid = owner
                if kt == STR and self.d[self.i] == STR_KEY_MARKER:
                    self.i += 1                      # string keys are prefixed by a constant D2 byte
                k = self.by_type(kt, kspec)
                out[k] = self.by_type(vt, vspec)
            return out
        if t == OBJ:
            return self.obj()
        raise UnsupportedTagError(t, self.i - 1, self.last_field)

    def obj(self):
        """Read one object. Field IDs are delta-coded; keys are decimal strings or resolved names."""
        tid = self.rd()                              # Script_TypeId (11 for most objects)
        n = self.rd()                                # number of fields actually stored
        out = {"_count": tid, "_numfields": n}
        fid = 0
        for _ in range(n):
            fid += self.rd()
            self.cur_fid = fid
            self.last_field = (self.schema.key_name(fid) if self.schema else None) or fid
            t = self.rd()
            spec = None
            if self.schema is not None:
                spec = self.schema.field_type(fid)   # declared type of this field (may be None)
            key = str(fid)
            if self.names:
                name = self.schema.key_name(fid)
                if name and name not in out:         # never overwrite an existing key
                    key = name
            out[key] = self.by_type(t, spec)
        return out


def split_glommed(payload):
    """Split a bucket payload into ``(glommed class IDs, object bytes)``.

    Layout (verified against Jedipedia's ``glommed`` metadata on 3 nodes): 0-7 zero pad bytes, then one
    8-byte little-endian class ID per glommed component class, then the root object. Jedipedia's own
    ``.node`` exports already have this prefix removed, so they return ``([], payload)`` here.

    A prefix entry is recognised by its top byte (0x40 or 0x80) with the two bytes below it zero
    (e.g. ``b5 5a fb 24 00 00 00 40`` = 0x4000000024FB5AB5). If an ID itself starts with a zero byte, that
    byte is told apart from the pad by trying one byte earlier.

    Args:
        payload: decompressed node bytes.
    Returns:
        (list of int class IDs, bytes of the root object).
    """
    def is_id(buf, i):
        return len(buf) >= i + 8 and buf[i + 7] in (0x40, 0x80) and buf[i + 5] == 0 and buf[i + 6] == 0

    z = len(payload) - len(payload.lstrip(b"\0"))            # leading zero bytes (pad, maybe + ID byte)
    start = next((i for i in (z, z - 1) if i >= 0 and i <= 7 and is_id(payload, i)), None)
    if start is None:
        return [], payload[z:]
    ids = []
    while is_id(payload, start):
        ids.append(struct.unpack_from("<Q", payload, start)[0])
        start += 8
    return ids, payload[start:]


def decode_node(payload, schema=None, names=None, enums=None, metadata=None):
    """Decode a (zero-padded) node payload and return the root object as a dict.

    Args:
        payload: decompressed node bytes (node_cache.dump output), padding allowed.
        schema: optional gom_schema.GomSchema. None -> identical output to the original decoder.
        names: convert field IDs to names (default True if a schema is given).
        enums: convert enum values to member names (default True if a schema is given).
        metadata: optional dict with ``id``, ``fqn`` and ``baseClass`` (see node_cache.node_metadata).
            When given it is inserted as the first key, ``"_metadata"``, like Jedipedia's JSON exports.
            ``id`` and ``baseClass`` are converted to strings. Glommed class IDs found in the payload
            prefix are added as ``metadata["glommed"]`` (a ``_metadata`` is created if none was given).
    Returns:
        dict. ``"_trailing"`` holds the number of unread bytes (0 means fully consumed).
    Raises:
        ValueError: unknown stream type tag (tags beyond the 7 above are not yet supported).
    """
    glommed, d = split_glommed(payload)               # strips the pad and the glommed-class prefix
    r = GomReader(d, schema, names, enums)
    root = r.obj()
    root["_trailing"] = len(d) - r.i
    if metadata is not None or glommed:
        meta = {k: (str(v) if k in ("id", "baseClass") else v) for k, v in (metadata or {}).items()}
        if glommed:
            meta["glommed"] = [str(g) for g in glommed]   # as in Jedipedia; only present when non-empty
        root = {"_metadata": meta, **root}           # "_metadata" first, as in Jedipedia's exports
    return root
