"""Irisan 2 — mesin keadaan: jabat tangan, ping, flow control."""
import sys

sys.path.insert(0, ".")

import http2ku as h
from uji_bersama import Saluran, pasangan

lulus = 0


def cek(kondisi, pesan):
    global lulus
    assert kondisi, pesan
    lulus += 1


def cek_galat(fungsi, pesan):
    global lulus
    try:
        fungsi()
    except h.GalatHTTP2:
        lulus += 1
        return
    raise AssertionError(f"tidak naik GalatHTTP2: {pesan}")


ta, tb = pasangan()
klien = h.Koneksi(ta, klien=True)
server = h.Koneksi(tb, klien=False)

# Jabat tangan: klien kirim preface + SETTINGS
klien.mulai()
peristiwa = server.proses()
cek([p[0] for p in peristiwa] == ["settings"],
    "server menerima SETTINGS klien")
server.mulai()
peristiwa = klien.proses()
cek(sorted(p[0] for p in peristiwa)
    == ["settings", "settings_ack_diterima"],
    "klien menerima SETTINGS + ACK server")
peristiwa = server.proses()
cek([p[0] for p in peristiwa] == ["settings_ack_diterima"],
    "server menerima ACK klien")

# PING -> PING ACK otomatis
klien.ping(b"abcdefgh")
peristiwa = server.proses()
cek([p[0] for p in peristiwa] == ["ping"], "server melihat ping")
peristiwa = klien.proses()
cek([p[0] for p in peristiwa] == ["ping_ack"]
    and peristiwa[0][1].muatan == b"abcdefgh",
    "klien menerima ping_ack dgn muatan sama")

# HEADERS + DATA + flow control
klien.kirim_headers(1, b"\x82\x84\x86")
peristiwa = server.proses()
cek(peristiwa[0][0] == "headers"
    and peristiwa[0][2] == b"\x82\x84\x86",
    "server menerima blok HEADERS utuh")
server.buka_stream(1)
jendela_awal = klien.jendela_kirim_koneksi
klien.kirim_data(1, b"x" * 1000)
cek(klien.jendela_kirim_koneksi == jendela_awal - 1000,
    "jendela koneksi berkurang 1000")
peristiwa = server.proses()
cek(peristiwa[0][0] == "data"
    and peristiwa[0][2] == b"x" * 1000,
    "server menerima DATA byte-exact")
cek_galat(lambda: klien.kirim_data(1, b"y" * 70000),
          "kirim melebihi jendela ditolak")
server.tambah_jendela(0, 5000)
server.tambah_jendela(1, 5000)
peristiwa = klien.proses()
cek([p[0] for p in peristiwa] == ["window_update"] * 2
    and klien.jendela_kirim_koneksi == jendela_awal - 1000 + 5000,
    "WINDOW_UPDATE mengisi ulang jendela")

# Pelanggaran protokol
ta2, tb2 = pasangan()
server2 = h.Koneksi(tb2, klien=False)
ta2.kirim(b"BUKAN PREFACE HTTP/2 SAMSEK....")
cek_galat(server2.proses, "preface salah ditolak")

ta3, tb3 = pasangan()
klien3 = h.Koneksi(ta3, klien=True)
server3 = h.Koneksi(tb3, klien=False)
klien3.mulai()
server3.proses()
server3.mulai()
klien3.proses()
server3.proses()
ta3.kirim(h.Bingkai(h.DATA, 0, 99, b"liar").ke_bytes())
cek_galat(server3.proses, "DATA di stream idle ditolak")
ta3.kirim(h.Bingkai(h.WINDOW_UPDATE, 0, 0,
                    (0).to_bytes(4, "big")).ke_bytes())
cek_galat(server3.proses, "WINDOW_UPDATE kenaikan 0 ditolak")

print(f"irisan 2: {lulus} cek lulus")
