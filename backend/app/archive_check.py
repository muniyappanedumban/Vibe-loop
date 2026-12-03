"""Archive safety checks for uploaded zip/docx/xlsx/pptx (HGV2-D4, vlq #149). Read the central directory only — nothing is
extracted to disk. Refused: path traversal / absolute paths / symlinks, decompression bombs (size or ratio), too many
entries, encrypted entries, archives nested deeper than MAX_DEPTH, Office files without [Content_Types].xml, and programs
inside (by extension, or by the first bytes of each entry: Windows/ELF/Mach-O/WebAssembly headers and #! scripts). No virus
scanner is bundled: this is a structural check only (R90, vibeloop8)."""
import io, stat, zipfile

MAX_ENTRIES = 10_000
MAX_TOTAL = 2 * 1024 ** 3      # uncompressed bytes, whole tree
MAX_RATIO = 200                # per entry, only checked above RATIO_MIN uncompressed bytes
RATIO_MIN = 1024 ** 2
MAX_DEPTH = 2                  # an archive may contain archives, which may contain archives — no deeper
NESTED_READ_MAX = 64 * 1024 ** 2
ARCHIVE_EXT = (".zip", ".jar", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".apk", ".epub")
OPAQUE_EXT = (".7z", ".rar", ".gz", ".tgz", ".bz2", ".xz", ".tar", ".cab", ".iso")   # can't be inspected here → refused
OFFICE = ("docx", "xlsx", "pptx")
EXEC_EXT = (".exe", ".dll", ".scr", ".com", ".bat", ".cmd", ".msi", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".hta",
            ".lnk", ".sh", ".app", ".dmg", ".pkg", ".deb", ".rpm", ".so", ".dylib", ".elf", ".bin", ".apk", ".jar", ".class")
EXEC_MAGIC = (b"MZ", b"\x7fELF", b"#!", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe",
              b"\xca\xfe\xba\xbe", b"\x00asm")


class Unsafe(Exception): pass


def _bad_name(n: str) -> bool:
    p = n.replace("\\", "/")
    return not p or "\x00" in p or p.startswith("/") or (len(p) > 1 and p[1] == ":") or any(seg == ".." for seg in p.split("/"))


def _walk(zf: zipfile.ZipFile, depth: int, budget: list[int]):
    infos = zf.infolist()
    if len(infos) > MAX_ENTRIES: raise Unsafe(f"too many entries ({len(infos)})")
    for i in infos:
        if _bad_name(i.filename): raise Unsafe(f"unsafe path {i.filename[:80]!r}")
        if stat.S_ISLNK(i.external_attr >> 16): raise Unsafe(f"symlink {i.filename[:80]!r}")
        if i.flag_bits & 0x1: raise Unsafe("encrypted entry")
        budget[0] -= i.file_size
        if budget[0] < 0: raise Unsafe("too large when unpacked (zip bomb)")
        if i.file_size > RATIO_MIN and i.file_size > MAX_RATIO * max(1, i.compress_size): raise Unsafe("compression ratio too high (zip bomb)")
        low = i.filename.lower()
        if not i.is_dir():
            if low.endswith(EXEC_EXT): raise Unsafe(f"program or script inside {i.filename[:80]!r} (code and scripts, e.g. .js/.sh, can't be shared in an archive)")
            if i.file_size >= 2:
                with zf.open(i) as fh: head = fh.read(8)
                if any(head.startswith(m) for m in EXEC_MAGIC): raise Unsafe(f"program or script inside {i.filename[:80]!r} (code and scripts, e.g. .js/.sh, can't be shared in an archive)")
        if low.endswith(OPAQUE_EXT): raise Unsafe(f"nested archive that can't be checked {i.filename[:80]!r}")
        if low.endswith(ARCHIVE_EXT) and not i.is_dir():
            if depth >= MAX_DEPTH: raise Unsafe("archives nested too deep")
            if i.file_size > NESTED_READ_MAX: raise Unsafe("nested archive too large to check")
            data = zf.read(i)   # bounded by NESTED_READ_MAX and the ratio check above
            try: inner = zipfile.ZipFile(io.BytesIO(data))
            except zipfile.BadZipFile: continue   # not really an archive: treated as an opaque file
            with inner: _walk(inner, depth + 1, budget)


def inspect(path: str, ext: str, max_total: int | None = None) -> str | None:
    """None if the archive is safe, else a short reason. max_total: the unpacked budget (R96: follows the person's file cap, up to 200 GB);
    bombs still hit the per-entry ratio check."""
    try:
        with zipfile.ZipFile(path) as zf:
            if ext in OFFICE and "[Content_Types].xml" not in zf.namelist(): return f"not a valid .{ext} file"
            _walk(zf, 0, [max_total or MAX_TOTAL])
    except Unsafe as e: return str(e)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, RuntimeError, ValueError, EOFError) as e: return f"damaged archive ({type(e).__name__})"
    return None
