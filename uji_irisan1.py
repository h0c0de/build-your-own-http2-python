"""Irisan 1 — codec bingkai: pulang-pergi semua jenis."""
import sys

sys.path.insert(0, ".")

import http2ku as h

lulus = 0


def cek(kondisi, pesan):
    global lulus
    assert kondisi, pesan
    lulus += 1


cek(h.PREFACE == b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"
    and len(h.PREFACE) == 24, "preface 24 byte persis")

# Pulang-pergi: bangun -> urai untuk kesepuluh jenis
contoh = [
    h.Bingkai(h.DATA, 0x1, 1, b"isi data"),
    h.Bingkai(h.HEADERS, 0x4, 3, b"\x82\x84"),
    h.Bingkai(h.PRIORITY, 0, 5, b"\x00\x00\x00\x01\x10"),
    h.Bingkai(h.RST_STREAM, 0, 7, (8).to_bytes(4, "big")),
    h.buat_settings([(h.SET_INITIAL_WINDOW_SIZE, 100000),
                     (h.SET_MAX_FRAME_SIZE, 32768)]),
    h.Bingkai(h.PUSH_PROMISE, 0x4, 1, b"\x00\x00\x00\x03\x82"),
    h.Bingkai(h.PING, 0, 0, b"12345678"),
    h.Bingkai(h.GOAWAY, 0, 0,
              (3).to_bytes(4, "big") + (0).to_bytes(4, "big")),
    h.Bingkai(h.WINDOW_UPDATE, 0, 0, (1000).to_bytes(4, "big")),
    h.Bingkai(h.CONTINUATION, 0x4, 3, b"\x86"),
]
gabung = b"".join(b.ke_bytes() for b in contoh)
sisa = gabung
for asli in contoh:
    hasil = h.baca_bingkai(sisa)
    cek(hasil is not None, f"{h.NAMA_BINGKAI[asli.jenis]} terbaca")
    urai, sisa = hasil
    cek((urai.jenis, urai.bendera, urai.stream, urai.muatan)
        == (asli.jenis, asli.bendera, asli.stream, asli.muatan),
        f"{h.NAMA_BINGKAI[asli.jenis]} pulang-pergi identik")
cek(sisa == b"", "semua byte terkonsumsi")

# Muatan terurai
cek(contoh[4].settings() == [(h.SET_INITIAL_WINDOW_SIZE, 100000),
                              (h.SET_MAX_FRAME_SIZE, 32768)],
    "SETTINGS berpasangan terurai")
cek(contoh[8].kenaikan_jendela() == 1000, "WINDOW_UPDATE terurai")
cek(contoh[3].kode_galat() == 8
    and h.KODE_GALAT[8] == "CANCEL", "RST kode galat bernama")

# Padding & prioritas disingkirkan dari muatan bersih
bertam = h.Bingkai(h.DATA, 0x8, 1, bytes([3]) + b"data" + b"\x00" * 3)
cek(bertam.data_bersih() == b"data", "DATA PADDED bersih")
berprio = h.Bingkai(h.HEADERS, 0x8 | 0x20 | 0x4, 1,
                    bytes([2]) + b"\x00\x00\x00\x00\x10"
                    + b"\x82\x84" + b"\x00" * 2)
cek(berprio.data_bersih() == b"\x82\x84",
    "HEADERS PADDED+PRIORITY bersih")

# Buffer belum cukup -> None
cek(h.baca_bingkai(b"\x00\x00\x05\x00") is None,
    "header separuh -> None")
cek(h.baca_bingkai(contoh[0].ke_bytes()[:11]) is None,
    "muatan separuh -> None")

print(f"irisan 1: {lulus} cek lulus")
