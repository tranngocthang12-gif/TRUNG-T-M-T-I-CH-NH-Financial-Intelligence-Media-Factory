import sys, zipfile, hashlib, zlib, stat
p = sys.argv[1]
with zipfile.ZipFile(p) as z:
    names = z.namelist()
    print("entries", len(names), "unique", len(set(names)))
    bad = []
    for i in z.infolist():
        n = i.filename
        mode = (i.external_attr >> 16)
        if n.startswith('/') or '..' in n.split('/') or '\\' in n or stat.S_ISLNK(mode):
            bad.append(n)
        data = z.read(i)
        if zlib.crc32(data) & 0xffffffff != i.CRC: bad.append("CRC:"+n)
        print(f"{i.file_size:>8} {hashlib.sha256(data).hexdigest()} {i.CRC:08x} {oct(mode)} {n}")
    print("unsafe/bad:", bad)
