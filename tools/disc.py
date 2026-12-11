"""PS1 MODE2/2352 BIN 읽기/쓰기 + ISO9660 파일 목록 + EDC/ECC 재계산."""
import struct

SECTOR = 2352
DATA = 2048
HDR = 24  # sync(12) + header(4) + subheader(8)


# ---------- EDC / ECC ----------
def _edc_table():
    t = []
    for i in range(256):
        e = i
        for _ in range(8):
            e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
        t.append(e)
    return t


_EDC = _edc_table()
_FWD = [0] * 256
_BWD = [0] * 256
for _i in range(256):
    _j = (_i << 1) ^ (0x11D if _i & 0x80 else 0)
    _FWD[_i] = _j
    _BWD[_i ^ _j] = _i


def edc(data):
    e = 0
    for b in data:
        e = (e >> 8) ^ _EDC[(e ^ b) & 0xFF]
    return e


def _ecc_pq(sec, major_count, minor_count, major_mult, minor_inc, out_off):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            temp = sec[0xC + index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= temp
            b ^= temp
            a = _FWD[a]
        a = _BWD[_FWD[a] ^ b]
        sec[out_off + major] = a
        sec[out_off + major + major_count] = a ^ b


def fix_form1(sec):
    """MODE2 Form1 섹터의 EDC/ECC 재계산 (sec: bytearray 2352)."""
    struct.pack_into('<I', sec, 0x818, edc(sec[0x10:0x818]))
    hdr = bytes(sec[0xC:0x10])
    sec[0xC:0x10] = b'\0\0\0\0'  # Mode2 ECC는 헤더를 0으로 보고 계산
    _ecc_pq(sec, 86, 24, 2, 86, 0x81C)
    _ecc_pq(sec, 52, 43, 86, 88, 0x8C8)
    sec[0xC:0x10] = hdr


# ---------- 디스크 ----------
class Disc:
    def __init__(self, path, write=False):
        self.f = open(path, 'r+b' if write else 'rb')

    def read_sector(self, lba):
        self.f.seek(lba * SECTOR)
        return bytearray(self.f.read(SECTOR))

    def read_data(self, lba, size):
        out = bytearray()
        n = (size + DATA - 1) // DATA
        for i in range(n):
            out += self.read_sector(lba + i)[HDR:HDR + DATA]
        return bytes(out[:size])

    def write_data(self, lba, offset, data):
        """파일 시작 LBA 기준 offset에 data를 쓰고 해당 섹터 EDC/ECC를 다시 계산."""
        pos = 0
        while pos < len(data):
            s = lba + (offset + pos) // DATA
            o = (offset + pos) % DATA
            n = min(DATA - o, len(data) - pos)
            sec = self.read_sector(s)
            assert sec[0x12] & 0x20 == 0, 'Form2 섹터에는 쓸 수 없음'
            sec[HDR + o:HDR + o + n] = data[pos:pos + n]
            fix_form1(sec)
            self.f.seek(s * SECTOR)
            self.f.write(sec)
            pos += n

    def files(self):
        """ISO9660 전체 파일 목록: {경로: (lba, size)}"""
        pvd = self.read_data(16, DATA)
        root = pvd[156:156 + 34]
        res = {}
        self._walk(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '', res)
        return res

    def _walk(self, lba, size, prefix, res):
        d = self.read_data(lba, size)
        i = 0
        while i < len(d):
            ln = d[i]
            if ln == 0:
                i = (i // DATA + 1) * DATA
                continue
            elba, esz = struct.unpack_from('<I', d, i + 2)[0], struct.unpack_from('<I', d, i + 10)[0]
            flags, nl = d[i + 25], d[i + 32]
            name = d[i + 33:i + 33 + nl]
            if name not in (b'\0', b'\1'):
                name = name.decode('ascii').split(';')[0]
                p = prefix + '/' + name
                if flags & 2:
                    self._walk(elba, esz, p, res)
                else:
                    res[p] = (elba, esz)
            i += ln
