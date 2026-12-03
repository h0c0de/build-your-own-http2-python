"""http2ku — lapisan framing HTTP/2 (RFC 9113) dari nol.

Dua lapis: codec bingkai murni (header 9 oktet + muatan
terurai per jenis) dan mesin keadaan `Koneksi` yang
menegakkan jabat tangan, ACK, dan flow control di atas
transport kirim/ambil byte. Blok header HEADERS adalah
urusan HPACK (build 35, di-vendor) — lapisan ini hanya
mengantarnya.

Di luar lingkup: TLS/ALPN, server push aktif, prioritas
pohon. Pendidikan semata.
"""

import struct

PREFACE = b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"

DATA, HEADERS, PRIORITY, RST_STREAM, SETTINGS, PUSH_PROMISE, \
    PING, GOAWAY, WINDOW_UPDATE, CONTINUATION = range(10)

NAMA_BINGKAI = {0: "DATA", 1: "HEADERS", 2: "PRIORITY",
                3: "RST_STREAM", 4: "SETTINGS", 5: "PUSH_PROMISE",
                6: "PING", 7: "GOAWAY", 8: "WINDOW_UPDATE",
                9: "CONTINUATION"}

KODE_GALAT = {0x0: "NO_ERROR", 0x1: "PROTOCOL_ERROR",
              0x2: "INTERNAL_ERROR", 0x3: "FLOW_CONTROL_ERROR",
              0x4: "SETTINGS_TIMEOUT", 0x5: "STREAM_CLOSED",
              0x6: "FRAME_SIZE_ERROR", 0x7: "REFUSED_STREAM",
              0x8: "CANCEL", 0x9: "COMPRESSION_ERROR",
              0xA: "CONNECT_ERROR", 0xB: "ENHANCE_YOUR_CALM",
              0xC: "INADEQUATE_SECURITY", 0xD: "HTTP_1_1_REQUIRED"}

# ID pengaturan (RFC 9113 pasal 6.5.2)
SET_HEADER_TABLE_SIZE = 0x1
SET_ENABLE_PUSH = 0x2
SET_MAX_CONCURRENT_STREAMS = 0x3
SET_INITIAL_WINDOW_SIZE = 0x4
SET_MAX_FRAME_SIZE = 0x5
SET_MAX_HEADER_LIST_SIZE = 0x6

JENDELA_AWAL = 65535
UKURAN_BINGKAI_BAWAAN = 16384
UKURAN_BINGKAI_MAKS = 16777215


class GalatHTTP2(Exception):
    def __init__(self, pesan, kode=0x1):
        super().__init__(pesan)
        self.kode = kode


class Bingkai:
    def __init__(self, jenis, bendera, stream, muatan):
        self.jenis = jenis
        self.bendera = bendera
        self.stream = stream
        self.muatan = muatan

    def __repr__(self):
        return (f"Bingkai({NAMA_BINGKAI.get(self.jenis, self.jenis)}"
                f", bendera={self.bendera:#x}, stream={self.stream}"
                f", {len(self.muatan)} byte)")

    def ke_bytes(self):
        return (len(self.muatan).to_bytes(3, "big")
                + bytes([self.jenis, self.bendera])
                + (self.stream & 0x7FFFFFFF).to_bytes(4, "big")
                + self.muatan)

    # --- muatan terurai per jenis ------------------------------
    def settings(self):
        if len(self.muatan) % 6:
            raise GalatHTTP2("muatan SETTINGS bukan kelipatan 6",
                             0x6)
        return [(int.from_bytes(self.muatan[i:i + 2], "big"),
                 int.from_bytes(self.muatan[i + 2:i + 6], "big"))
                for i in range(0, len(self.muatan), 6)]

    def kenaikan_jendela(self):
        return int.from_bytes(self.muatan, "big") & 0x7FFFFFFF

    def kode_galat(self):
        return int.from_bytes(self.muatan[:4], "big")

    def data_bersih(self, jenis_utama=None):
        """DATA/HEADERS: singkirkan padding & awalan prioritas."""
        muatan = self.muatan
        pos = 0
        pad = 0
        if self.bendera & 0x8:  # PADDED
            pad = muatan[0]
            pos = 1
        if self.jenis == HEADERS and self.bendera & 0x20:
            pos += 5  # dependensi stream + bobot (usang di 9113)
        akhir = len(muatan) - pad if pad else len(muatan)
        return muatan[pos:akhir]


def buat_settings(pasangan):
    muatan = b"".join(i.to_bytes(2, "big") + v.to_bytes(4, "big")
                      for i, v in pasangan)
    return Bingkai(SETTINGS, 0, 0, muatan)


def baca_bingkai(buffer):
    """Satu bingkai dari awal buffer -> (Bingkai, sisa) atau
    None bila buffer belum cukup."""
    if len(buffer) < 9:
        return None
    panjang = int.from_bytes(buffer[0:3], "big")
    if len(buffer) < 9 + panjang:
        return None
    jenis, bendera = buffer[3], buffer[4]
    stream = int.from_bytes(buffer[5:9], "big") & 0x7FFFFFFF
    muatan = bytes(buffer[9:9 + panjang])
    return Bingkai(jenis, bendera, stream, muatan), \
        buffer[9 + panjang:]


class Koneksi:
    """Mesin keadaan satu ujung koneksi di atas transport
    dengan .kirim(bytes) dan .ambil() -> bytes (non-blok)."""

    def __init__(self, transport, klien=True,
                 settings_awal=None):
        self.t = transport
        self.klien = klien
        self.buffer = bytearray()
        self.preface_kirim = False
        self.preface_terima = klien  # hanya server menunggu preface
        self.settings_terkirim = False
        self.settings_diterima = False
        self.jendela_kirim_koneksi = JENDELA_AWAL
        self.jendela_kirim_stream = {}
        self.jendela_awal_lawan = JENDELA_AWAL
        self.jendela_terima_koneksi = JENDELA_AWAL
        self.stream_terbuka = set()
        self._stream_lawan = set()
        self.tutup = False
        self.settings_saya = settings_awal or {}

    # --- pengiriman -------------------------------------------
    def _kirim(self, bingkai):
        self.t.kirim(bingkai.ke_bytes())

    def mulai(self):
        if self.klien and not self.preface_kirim:
            self.t.kirim(PREFACE)
            self.preface_kirim = True
        if not self.settings_terkirim:
            self._kirim(buat_settings(
                list(self.settings_saya.items())))
            self.settings_terkirim = True

    def kirim_data(self, stream, data, akhiri=False):
        if stream not in self.stream_terbuka:
            raise GalatHTTP2(f"stream {stream} tidak terbuka")
        if len(data) > self.jendela_kirim_koneksi or \
                len(data) > self.jendela_kirim_stream[stream]:
            raise GalatHTTP2("melebihi jendela flow control", 0x3)
        self.jendela_kirim_koneksi -= len(data)
        self.jendela_kirim_stream[stream] -= len(data)
        self._kirim(Bingkai(DATA, 0x1 if akhiri else 0,
                            stream, data))
        if akhiri:
            self.stream_terbuka.discard(stream)

    def buka_stream(self, stream):
        self.stream_terbuka.add(stream)
        self.jendela_kirim_stream.setdefault(
            stream, self.jendela_awal_lawan)

    def kirim_headers(self, stream, blok_hpack, akhiri=False):
        self.buka_stream(stream)
        bendera = 0x4 | (0x1 if akhiri else 0)  # END_HEADERS
        self._kirim(Bingkai(HEADERS, bendera, stream, blok_hpack))

    def ping(self, data8=b"\x00" * 8):
        self._kirim(Bingkai(PING, 0, 0, data8))

    def tambah_jendela(self, stream, kenaikan):
        self._kirim(Bingkai(WINDOW_UPDATE, 0, stream,
                            kenaikan.to_bytes(4, "big")))

    # --- penerimaan -------------------------------------------
    def proses(self):
        """Proses semua byte yang tersedia; kembalikan daftar
        peristiwa (bingkai yang lolos + tindakan otomatis)."""
        peristiwa = []
        masuk = self.t.ambil()
        if masuk:
            self.buffer += masuk
        if not self.preface_terima:
            if len(self.buffer) < len(PREFACE):
                return peristiwa
            if bytes(self.buffer[:len(PREFACE)]) != PREFACE:
                raise GalatHTTP2("preface koneksi salah")
            del self.buffer[:len(PREFACE)]
            self.preface_terima = True
        while True:
            hasil = baca_bingkai(bytes(self.buffer))
            if hasil is None:
                break
            bingkai, sisa = hasil
            self.buffer = bytearray(sisa)
            peristiwa.append(self._tangani(bingkai))
        return peristiwa

    def _tangani(self, b):
        if not self.settings_diterima and b.jenis != SETTINGS:
            raise GalatHTTP2(
                "bingkai pertama wajib SETTINGS", 0x1)
        if b.jenis == SETTINGS:
            if b.stream != 0:
                raise GalatHTTP2("SETTINGS di stream != 0", 0x1)
            if b.bendera & 0x1:
                self.settings_diterima = True
                return ("settings_ack_diterima", b)
            for ident, nilai in b.settings():
                if ident == SET_INITIAL_WINDOW_SIZE:
                    if nilai > 2 ** 31 - 1:
                        raise GalatHTTP2(
                            "INITIAL_WINDOW_SIZE terlalu besar",
                            0x3)
                    selisih = nilai - self.jendela_awal_lawan
                    self.jendela_awal_lawan = nilai
                    for s in self.jendela_kirim_stream:
                        self.jendela_kirim_stream[s] += selisih
            self.settings_diterima = True
            self._kirim(Bingkai(SETTINGS, 0x1, 0, b""))
            return ("settings", b)
        if b.jenis == PING:
            if len(b.muatan) != 8:
                raise GalatHTTP2("PING harus 8 byte", 0x6)
            if not (b.bendera & 0x1):
                self._kirim(Bingkai(PING, 0x1, 0, b.muatan))
                return ("ping", b)
            return ("ping_ack", b)
        if b.jenis == WINDOW_UPDATE:
            kenaikan = b.kenaikan_jendela()
            if kenaikan == 0:
                raise GalatHTTP2("WINDOW_UPDATE kenaikan 0",
                                 0x1 if b.stream == 0 else 0x3)
            if b.stream == 0:
                self.jendela_kirim_koneksi += kenaikan
                if self.jendela_kirim_koneksi > 2 ** 31 - 1:
                    raise GalatHTTP2("jendela koneksi meluap", 0x3)
            else:
                self.jendela_kirim_stream[b.stream] = \
                    self.jendela_kirim_stream.get(
                        b.stream, self.jendela_awal_lawan) + kenaikan
            return ("window_update", b)
        if b.jenis == DATA:
            if b.stream not in self.stream_terbuka and \
                    b.stream not in self._stream_lawan:
                raise GalatHTTP2("DATA di stream idle", 0x5)
            return ("data", b, b.data_bersih())
        if b.jenis == HEADERS:
            self._stream_lawan.add(b.stream)
            self.buka_stream(b.stream)
            return ("headers", b, b.data_bersih())
        if b.jenis == RST_STREAM:
            self.stream_terbuka.discard(b.stream)
            return ("rst", b)
        if b.jenis == GOAWAY:
            self.tutup = True
            return ("goaway", b)
        return ("bingkai", b)
