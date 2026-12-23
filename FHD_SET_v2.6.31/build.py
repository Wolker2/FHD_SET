#!/usr/bin/env python3
"""
One-command standalone builder for FHD_SET v2.6.31 (Python 3 stdlib only).
Compiles plain-text BlockPar sources (src/CFG/*.txt) into binary SRHD .dat files,
verifies lossless round-trip & srt=1 invariants, and packages dist/FHD_SET_v2.6.31.zip.
"""
import hashlib
import os
import shutil
import struct
import zipfile
import zlib

KEY_MAIN_LANG = 0xB1E8C689
MOD_VERSION = "2.6.31"
MOD_REL_PATH = os.path.join("Mods", "FHD_MODS", "FHD_SET")

DAT_SPECS = [
    ("src/CFG/Main.txt", "CFG/Main.dat", 0x1A2B3C4D),
    ("src/CFG/Rus/Lang.txt", "CFG/Rus/Lang.dat", 0x2B3C4D5E),
    ("src/CFG/Eng/Lang.txt", "CFG/Eng/Lang.dat", 0x3C4D5E6F),
]


def unescape_bp_value(s: str) -> str:
    out = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n:
            nxt = s[i + 1]
            if nxt == "n":
                out.append("\n")
                i += 2
                continue
            if nxt == "r":
                out.append("\r")
                i += 2
                continue
            if nxt == "t":
                out.append("\t")
                i += 2
                continue
            if nxt == "\\":
                out.append("\\")
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def parse_blockpar_txt(text: str) -> dict:
    root_sorted = 0
    root = {"sorted": 0, "entries": []}
    stack = [root]
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("# root_sorted="):
            root_sorted = int(line.split("=", 1)[1].strip())
            root["sorted"] = root_sorted
            continue
        if line.startswith("#"):
            continue
        if line == "}":
            if len(stack) <= 1:
                raise ValueError(f"Unexpected '}}' at line {lineno}")
            stack.pop()
            continue
        if (line.endswith(" { [srt=1]") or line.endswith(" {")) and "=" not in line.split(" {", 1)[0]:
            is_sorted = 1 if line.endswith("{ [srt=1]") else 0
            name = line[:-len("{ [srt=1]")].strip() if is_sorted else line[:-1].strip()
            blk = {"sorted": is_sorted, "entries": []}
            stack[-1]["entries"].append(("block", name, blk))
            stack.append(blk)
            continue
        if "=" not in line:
            raise ValueError(f"Expected key=value at line {lineno}: {line[:80]}")
        k, v = line.split("=", 1)
        stack[-1]["entries"].append(("param", k, unescape_bp_value(v)))
    if len(stack) != 1:
        raise ValueError(f"Unclosed block(s): depth={len(stack) - 1}")
    return root


def encode_wstr(s: str) -> bytes:
    return s.encode("utf-16le") + b"\x00\x00"


def read_wstr(buf: bytes, pos: int):
    end = pos
    n = len(buf)
    while end + 1 < n:
        if buf[end] == 0 and buf[end + 1] == 0:
            return buf[pos:end].decode("utf-16le"), end + 2
        end += 2
    raise ValueError(f"Unterminated UTF-16LE string at {pos}")


def serialize_block(node: dict) -> bytes:
    sorted_flag = node["sorted"]
    entries = node["entries"]
    out = bytearray()
    out.append(sorted_flag)
    out.extend(struct.pack("<I", len(entries)))
    if sorted_flag == 1:
        i = 0
        n = len(entries)
        while i < n:
            j = i + 1
            while j < n and entries[j][1] == entries[i][1]:
                j += 1
            run_len = j - i
            for k in range(run_len):
                kind, name, val = entries[i + k]
                idx = k
                unk = run_len if k == 0 else 0
                out.extend(struct.pack("<II", idx, unk))
                out.append(1 if kind == "param" else 2)
                out.extend(encode_wstr(name))
                if kind == "param":
                    out.extend(encode_wstr(val))
                else:
                    out.extend(serialize_block(val))
            i = j
    else:
        for kind, name, val in entries:
            out.append(1 if kind == "param" else 2)
            out.extend(encode_wstr(name))
            if kind == "param":
                out.extend(encode_wstr(val))
            else:
                out.extend(serialize_block(val))
    return bytes(out)


def parse_block(buf: bytes, pos: int = 0):
    sorted_flag = buf[pos]
    pos += 1
    count = struct.unpack_from("<I", buf, pos)[0]
    pos += 4
    entries = []
    for _ in range(count):
        if sorted_flag == 1:
            pos += 8
        etype = buf[pos]
        pos += 1
        name, pos = read_wstr(buf, pos)
        if etype == 1:
            val, pos = read_wstr(buf, pos)
            entries.append(("param", name, val))
        elif etype == 2:
            sub, pos = parse_block(buf, pos)
            entries.append(("block", name, sub))
        else:
            raise ValueError(f"Unknown BlockPar entry type {etype} at {pos}")
    return {"sorted": sorted_flag, "entries": entries}, pos


def prng_xor(data: bytes, seed_xor_key: int, key: int) -> bytes:
    seed = (seed_xor_key ^ key) & 0xFFFFFFFF
    if seed >= 0x80000000:
        seed -= 0x100000000
    out = bytearray(data)
    for i in range(len(out)):
        k = int(seed / 127773)
        seed = 16807 * (seed - k * 127773) - 2836 * k
        if seed < 0:
            seed += 0x7FFFFFFF
        out[i] ^= ((seed - 1) & 0xFF)
    return bytes(out)


def encode_dat(tree: dict, xor_key: int, seed_xor_key: int) -> bytes:
    payload = serialize_block(tree)
    comp = zlib.compress(payload, level=9)
    zl = b"ZL01" + struct.pack("<I", len(payload)) + comp
    crc = zlib.crc32(zl) & 0xFFFFFFFF
    enc = prng_xor(zl, seed_xor_key, xor_key)
    return struct.pack("<II", crc, seed_xor_key) + enc


def decode_dat(raw: bytes, xor_key: int) -> dict:
    crc_stored, seed_xor_key = struct.unpack_from("<II", raw, 0)
    dec = prng_xor(raw[8:], seed_xor_key, xor_key)
    if (zlib.crc32(dec) & 0xFFFFFFFF) != crc_stored:
        raise ValueError("DAT CRC mismatch")
    if dec[:4] != b"ZL01":
        raise ValueError("Missing ZL01 signature")
    uncomp_size = struct.unpack_from("<I", dec, 4)[0]
    buf = zlib.decompress(dec[8:])
    if len(buf) != uncomp_size:
        raise ValueError("Decompressed size mismatch")
    tree, end_pos = parse_block(buf, 0)
    if end_pos != len(buf):
        raise ValueError(f"Trailing bytes: {end_pos}/{len(buf)}")
    return tree


def check_srt1(node: dict, path: str = "") -> list[str]:
    errs = []
    if node["sorted"] == 1:
        keys = [k for _, k, _ in node["entries"]]
        if keys != sorted(keys):
            errs.append(f"Unsorted srt=1 block at {path}")
    for kind, k, v in node["entries"]:
        if kind == "block":
            errs.extend(check_srt1(v, f"{path}.{k}" if path else k))
    return errs


def main() -> None:
    root_dir = os.path.dirname(os.path.abspath(__file__))
    build_dir = os.path.join(root_dir, "build")
    dist_dir = os.path.join(root_dir, "dist")
    mod_dir = os.path.join(build_dir, MOD_REL_PATH)

    if os.path.exists(build_dir):
        shutil.rmtree(build_dir)
    os.makedirs(mod_dir, exist_ok=True)
    os.makedirs(dist_dir, exist_ok=True)

    shutil.copy2(os.path.join(root_dir, "ModuleInfo.txt"), os.path.join(mod_dir, "ModuleInfo.txt"))

    for src_rel, dst_rel, seed_key in DAT_SPECS:
        src_path = os.path.join(root_dir, src_rel)
        dst_path = os.path.join(mod_dir, dst_rel)
        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        with open(src_path, "r", encoding="utf-8") as f:
            tree = parse_blockpar_txt(f.read())
        srt_errs = check_srt1(tree)
        if srt_errs:
            raise RuntimeError(f"srt=1 check failed in {src_rel}: {srt_errs}")
        dat_bytes = encode_dat(tree, KEY_MAIN_LANG, seed_key)
        if decode_dat(dat_bytes, KEY_MAIN_LANG) != tree:
            raise RuntimeError(f"Lossless round-trip failed for {dst_rel}")
        with open(dst_path, "wb") as f:
            f.write(dat_bytes)
        sha = hashlib.sha256(dat_bytes).hexdigest()[:12]
        print(f"Compiled {dst_rel}: {len(dat_bytes)} bytes | SHA256={sha}")

    out_zip = os.path.join(dist_dir, f"FHD_SET_v{MOD_VERSION}.zip")
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for walk_root, _, fnames in os.walk(build_dir):
            for fn in sorted(fnames):
                full = os.path.join(walk_root, fn)
                rel = os.path.relpath(full, build_dir).replace("\\", "/")
                z.write(full, rel)
    print(f"Built release archive: {out_zip} ({os.path.getsize(out_zip)} bytes)")


if __name__ == "__main__":
    main()
