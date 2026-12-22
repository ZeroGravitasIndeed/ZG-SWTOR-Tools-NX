# ---------------------------------------------------------------------------
# region Long term temp files management
# Functions for managing add-ons and extensions' long term temporary files
# meant to survive between sessions and even disable/enable cycles.
# ---------------------------------------------------------------------------

import os
import bpy

# Prefix Blender gives to the module path of every installed extension.
_EXTENSION_PREFIX = "bl_ext."


def _is_extension(package):
    """Return True if the given package name belongs to an extension.

    Args:
        package (str): Dotted package name, normally ``__package__``.

    Returns:
        bool: True for extensions (``bl_ext.<repo>.<id>[...]``), False for
            legacy add-ons.
    """
    return package.startswith(_EXTENSION_PREFIX)


def _root_package(package):
    """Return the name of the top-level package of the add-on or extension.

    Works from any submodule, since ``__package__`` there is the dotted
    name of the subpackage rather than of the root.

    Args:
        package (str): Dotted package name, normally ``__package__``.

    Returns:
        str: ``bl_ext.<repo>.<id>`` for extensions, or the add-on's
            top-level module name for legacy add-ons.
    """
    parts = package.split(".")
    if _is_extension(package):
        # Extension root is always the first three components.
        return ".".join(parts[:3])
    # Legacy add-on root is the first component only.
    return parts[0]


def _get_cache_root(package):
    """Return the cache root directory, created if missing.

    Args:
        package (str): Package name of the calling module.

    Returns:
        str: Absolute path of the cache root.
    """
    root = _root_package(package)

    if _is_extension(package):
        # Per-extension directory; create=True makes it if absent.
        return bpy.utils.extension_path_user(root, path="", create=True)

    # Legacy add-on: namespace under the root package name.
    return bpy.utils.user_resource('DATAFILES', path=root, create=True)


def get_cache_dir(subfolder="", package=__package__):
    """Return the persistent directory for generated data files.

    Safe to call from any module or subpackage of the add-on/extension.
    Optionally resolves (and creates) a subfolder inside the cache root.

    Args:
        subfolder (str): Relative path inside the cache root, e.g.
            ``"meshes"`` or ``"meshes/lod"``. Both ``/`` and ``\\`` are
            accepted as separators. Empty string returns the cache root.
        package (str): Package name of the calling module. Defaults to the
            ``__package__`` of this module.

    Returns:
        str: Absolute path of the directory, created if missing.

    Raises:
        ValueError: If ``subfolder`` is absolute or resolves outside the
            cache root (e.g. contains ``..`` components).
    """
    cache_root = os.path.realpath(_get_cache_root(package))

    # No subfolder requested: return the root itself.
    if not subfolder:
        return cache_root

    # Normalize separators so "a\\b" and "a/b" behave identically on all OSes.
    normalized = subfolder.replace("\\", "/")

    # Reject absolute paths; os.path.join would discard cache_root for them.
    if os.path.isabs(normalized) or os.path.splitdrive(normalized)[0]:
        raise ValueError(f"Subfolder must be a relative path: {subfolder!r}")

    # Resolve the final path and ensure it remains inside the cache root.
    target = os.path.realpath(os.path.join(cache_root, *normalized.split("/")))
    if os.path.commonpath((cache_root, target)) != cache_root:
        raise ValueError(f"Subfolder escapes the cache root: {subfolder!r}")

    # Create the full chain of directories; no error if already present.
    os.makedirs(target, exist_ok=True)
    return target


def get_or_generate(filename, generate_func, subfolder="", force=False,
                    package=__package__):
    """Return the path to a cached file, generating it only when needed.

    Args:
        filename (str): Name of the cached file.
        generate_func (callable): Takes a target filepath and writes the file.
        subfolder (str): Relative subfolder inside the cache root.
        force (bool): If True, regenerate even when the file exists
            (e.g. when the source data has changed).
        package (str): Package name of the calling module.

    Returns:
        str: Absolute path of the cached file.
    """
    filepath = os.path.join(get_cache_dir(subfolder, package), filename)

    # Generate only if the file is absent or regeneration is requested.
    if force or not os.path.isfile(filepath):
        generate_func(filepath)

    return filepath

# endregion




# ---------------------------------------------------------------------------
# region tar.zst decompression
# Functions for decompressing tar.zst files. It seems to be the best
# compressing format available that is directly supported by Blender's
# default Python modules set (which includes stuff like numpy or zstandard).
# ---------------------------------------------------------------------------

"""Utility for extracting .tar.zst archives from Blender add-ons.

Works on Blender 4.5+ (bundled `zstandard` package, Python 3.11) and on any
build whose Python provides the stdlib `compression.zstd` module (3.14+).
The archive is streamed, so memory use stays bounded regardless of its size.
"""

import contextlib
import os
import tarfile
from typing import BinaryIO, Iterator, List

# Stdlib backend (Python >= 3.14 only).
try:
    from compression import zstd as _stdlib_zstd
except ImportError:
    _stdlib_zstd = None

# Third-party backend bundled with Blender's Python.
try:
    import zstandard as _zstandard
except ImportError:
    _zstandard = None


@contextlib.contextmanager
def _open_zstd(path: str) -> Iterator[BinaryIO]:
    """Open a .zst file and yield a readable, decompressing binary stream.

    :param path: Path to the zstd-compressed file.
    :yield: File-like object returning decompressed bytes from ``read()``.
    :raises RuntimeError: If no zstd backend is available.
    """
    if _stdlib_zstd is not None:
        # ZstdFile transparently decompresses, including multi-frame files.
        with _stdlib_zstd.ZstdFile(path, "rb") as stream:
            yield stream
    elif _zstandard is not None:
        with open(path, "rb") as raw:
            dctx = _zstandard.ZstdDecompressor()
            # read_across_frames=True: continue past the end of a frame, so
            # archives written as several concatenated frames (e.g. by
            # parallel compressors) are read completely.
            with dctx.stream_reader(raw, read_across_frames=True) as stream:
                yield stream
    else:
        raise RuntimeError("No zstd backend available (need 'zstandard').")


def _safe_members(tar: tarfile.TarFile, dest: str) -> Iterator[tarfile.TarInfo]:
    """Yield archive members, rejecting any that would escape ``dest``.

    Guards against path traversal ("../x", absolute paths) and against
    links whose targets resolve outside the destination directory.

    :param tar: Open TarFile (stream mode is fine; iterated once).
    :param dest: Absolute, real path of the extraction directory.
    :yield: Members that are safe to extract.
    :raises ValueError: If a member would be written outside ``dest``.
    """
    for member in tar:
        # Resolve where this member would land on disk.
        target = os.path.realpath(os.path.join(dest, member.name))
        if os.path.commonpath([dest, target]) != dest:
            raise ValueError(f"Unsafe path in archive: {member.name!r}")

        # Links: their targets must also stay inside dest.
        if member.issym() or member.islnk():
            if member.issym():
                # Symlink targets are relative to the link's own directory.
                base = os.path.dirname(target)
                link_target = os.path.realpath(os.path.join(base, member.linkname))
            else:
                # Hard-link targets are relative to the archive root.
                link_target = os.path.realpath(os.path.join(dest, member.linkname))
            if os.path.commonpath([dest, link_target]) != dest:
                raise ValueError(f"Unsafe link in archive: {member.name!r}")

        yield member


def extract_tar_zst(archive_path: str, dest_dir: str) -> List[str]:
    """Extract a .tar.zst archive into a directory.

    :param archive_path: Path to the .tar.zst file.
    :param dest_dir: Directory to extract into; created if missing.
    :return: Names of the extracted members, in archive order.
    :raises FileNotFoundError: If ``archive_path`` does not exist.
    :raises ValueError: If the archive contains unsafe paths or links.
    :raises RuntimeError: If no zstd backend is available.
    :raises tarfile.TarError: If the tar payload is malformed.
    """
    if not os.path.isfile(archive_path):
        raise FileNotFoundError(archive_path)

    # Normalize once; _safe_members compares against this exact string.
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.realpath(dest_dir)

    extracted: List[str] = []

    with _open_zstd(archive_path) as stream:
        # "r|" = non-seekable stream mode; required because the decompressed
        # stream cannot seek. Members must be consumed in order.
        with tarfile.open(fileobj=stream, mode="r|") as tar:
            # Wrap the safety generator so names are recorded as extracted.
            def checked() -> Iterator[tarfile.TarInfo]:
                for member in _safe_members(tar, dest):
                    extracted.append(member.name)
                    yield member

            # Python >= 3.11.4 supports extraction filters; "data" strips
            # dangerous modes/ownership. Older builds skip it, relying on
            # the path checks above.
            if hasattr(tarfile, "data_filter"):
                tar.extractall(dest, members=checked(), filter="data")
            else:
                tar.extractall(dest, members=checked())

    return extracted

# endregion


# ---------------------------------------------------------------------------


# region 
