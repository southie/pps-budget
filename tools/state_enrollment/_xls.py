"""A minimal reader for legacy Excel 97-2003 (.xls, BIFF8) workbooks: cell values only (numbers, shared strings,
inline strings and cached formula results), no formatting, nothing executed. Written because xlrd is not installed;
used for Ohio's fall headcount file.

    read_xls(path) -> {sheet name: list of rows (lists of values, None for empty cells)}
"""
import struct

ENDOFCHAIN, FREESECT = 0xFFFFFFFE, 0xFFFFFFFF


def _ole_stream(data, name):
    """The named stream of an OLE compound file (regular, not mini, streams only: a workbook is over 4 KB)."""
    assert data[:8] == bytes.fromhex('D0CF11E0A1B11AE1'), 'not an OLE compound file'
    ssz = 1 << struct.unpack_from('<H', data, 30)[0]
    n_fat, dir_start = struct.unpack_from('<I', data, 44)[0], struct.unpack_from('<I', data, 48)[0]
    difat_start, n_difat = struct.unpack_from('<II', data, 68)
    sec = lambda i: data[512 + i * ssz: 512 + (i + 1) * ssz]
    difat = list(struct.unpack_from('<109I', data, 76))
    s = difat_start
    for _ in range(n_difat):
        if s in (ENDOFCHAIN, FREESECT):
            break
        v = struct.unpack(f'<{ssz // 4}I', sec(s))
        difat += v[:-1]
        s = v[-1]
    fat = []
    for f in difat[:n_fat]:
        fat += struct.unpack(f'<{ssz // 4}I', sec(f))

    def chain(start):
        out, s, seen = [], start, set()
        while s not in (ENDOFCHAIN, FREESECT) and s < len(fat):
            assert s not in seen, 'FAT loop'
            seen.add(s)
            out.append(sec(s))
            s = fat[s]
        return b''.join(out)

    d = chain(dir_start)
    for k in range(len(d) // 128):
        e = d[k * 128:(k + 1) * 128]
        nlen = struct.unpack_from('<H', e, 64)[0]
        nm = e[:max(nlen - 2, 0)].decode('utf-16-le', 'replace')
        if nm == name:
            start, size = struct.unpack_from('<IQ', e, 116)
            size &= 0xFFFFFFFF
            return chain(start)[:size]
    raise KeyError(name)


def _rk(v):
    if v & 2:  # 30-bit signed integer
        x = float(struct.unpack('<i', struct.pack('<I', v & 0xFFFFFFFC))[0] >> 2)
    else:  # top 30 bits of a double
        x = struct.unpack('<d', struct.pack('<Q', (v & 0xFFFFFFFC) << 32))[0]
    return x / 100 if v & 1 else x


class _Segs:
    """Reads across an SST record and its CONTINUE records (each CONTINUE restarts a split string with a flag byte)."""
    def __init__(self, segs):
        self.segs, self.i, self.p = segs, 0, 0

    def _need(self):
        if self.p >= len(self.segs[self.i]):
            self.i += 1
            self.p = 0

    def take(self, n):
        out = b''
        while n:
            self._need()
            s = self.segs[self.i]
            k = min(n, len(s) - self.p)
            out += s[self.p:self.p + k]
            self.p += k
            n -= k
        return out

    def chars(self, n, wide):
        out = []
        while n:
            self._need()
            if self.p == 0 and out:  # a string continued in a new record: fresh flag byte
                wide = self.segs[self.i][0] & 1
                self.p = 1
            s = self.segs[self.i]
            w = 2 if wide else 1
            k = min(n, (len(s) - self.p) // w)
            if k == 0:  # boundary at this exact point
                self.i += 1
                self.p = 0
                wide = self.segs[self.i][0] & 1
                self.p = 1
                continue
            raw = s[self.p:self.p + k * w]
            out.append(raw.decode('utf-16-le' if wide else 'latin-1'))
            self.p += k * w
            n -= k
        return ''.join(out)


def _sst(segs):
    r = _Segs(segs)
    total, uniq = struct.unpack('<II', r.take(8))
    out = []
    for _ in range(uniq):
        n = struct.unpack('<H', r.take(2))[0]
        flags = r.take(1)[0]
        runs = struct.unpack('<H', r.take(2))[0] if flags & 8 else 0
        ext = struct.unpack('<I', r.take(4))[0] if flags & 4 else 0
        out.append(r.chars(n, flags & 1))
        r.take(4 * runs + ext)
    return out


def _ustr(b, off, lenbytes=2):
    n = struct.unpack_from('<H' if lenbytes == 2 else '<B', b, off)[0]
    flags = b[off + lenbytes]
    p = off + lenbytes + 1
    return b[p:p + n * 2].decode('utf-16-le') if flags & 1 else b[p:p + n].decode('latin-1')


def read_xls(path):
    wb = _ole_stream(open(path, 'rb').read(), 'Workbook')
    recs, p = [], 0
    while p + 4 <= len(wb):
        t, n = struct.unpack_from('<HH', wb, p)
        recs.append((p, t, wb[p + 4:p + 4 + n]))
        p += 4 + n
    sheets, sst = [], []
    for k, (off, t, b) in enumerate(recs):
        if t == 0x85:  # BOUNDSHEET
            sheets.append((struct.unpack_from('<I', b, 0)[0], _ustr(b, 6, 1)))
        elif t == 0xFC:  # SST + CONTINUEs
            segs, j = [b], k + 1
            while j < len(recs) and recs[j][1] == 0x3C:
                segs.append(recs[j][2])
                j += 1
            sst = _sst(segs)
    pos = {off: k for k, (off, t, b) in enumerate(recs)}
    out = {}
    for start, name in sheets:
        cells, k = {}, pos[start] + 1
        while k < len(recs) and recs[k][1] != 0x0A:  # to EOF
            _, t, b = recs[k]
            if t == 0xFD:
                r, c, _, i = struct.unpack_from('<HHHI', b)
                cells[r, c] = sst[i]
            elif t == 0x203:
                r, c, _, v = struct.unpack_from('<HHHd', b)
                cells[r, c] = v
            elif t == 0x27E:
                r, c, _, v = struct.unpack_from('<HHHI', b)
                cells[r, c] = _rk(v)
            elif t == 0xBD:  # MULRK
                r, c = struct.unpack_from('<HH', b)
                for q in range((len(b) - 6) // 6):
                    cells[r, c + q] = _rk(struct.unpack_from('<I', b, 4 + q * 6 + 2)[0])
            elif t == 0x204:  # LABEL
                r, c, _ = struct.unpack_from('<HHH', b)
                cells[r, c] = _ustr(b, 6)
            elif t == 0x06:  # FORMULA: cached result only
                r, c, _ = struct.unpack_from('<HHH', b)
                res = b[6:14]
                if res[6:8] != b'\xff\xff':
                    cells[r, c] = struct.unpack('<d', res)[0]
                elif res[0] == 0 and k + 1 < len(recs) and recs[k + 1][1] == 0x207:
                    cells[r, c] = _ustr(recs[k + 1][2], 0)
            k += 1
        if cells:
            nr, nc = max(r for r, _ in cells) + 1, max(c for _, c in cells) + 1
            rows = [[None] * nc for _ in range(nr)]
            for (r, c), v in cells.items():
                rows[r][c] = v
        else:
            rows = []
        out[name] = rows
    return out
