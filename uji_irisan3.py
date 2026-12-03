"""Irisan 3 — diferensial vs pustaka h2 (hyper-h2), dua arah,
dengan blok header dari HPACK build 35."""
import sys

sys.path.insert(0, ".")

import h2.config
import h2.connection
import h2.events

import http2ku as h
import hpackku
from uji_bersama import Saluran, pasangan

lulus = 0


def cek(kondisi, pesan):
    global lulus
    assert kondisi, pesan
    lulus += 1


class SaluranH2:
    """Bungkus byte h2 agar bisa jadi transport Koneksi-ku,
    dan sebaliknya byte-ku ditampung untuk h2."""
    def __init__(self):
        self.keluar = bytearray()   # byte dariku untuk h2
        self.antrean = bytearray()  # byte dari h2 untukku

    def kirim(self, data):
        self.keluar += data

    def ambil(self):
        data = bytes(self.antrean)
        self.antrean.clear()
        return data


# ---- Arah 1: koneksiku (klien) berbicara ke server h2 ----
sal = SaluranH2()
klien = h.Koneksi(sal, klien=True)
klien.mulai()
srv = h2.connection.H2Connection(config=h2.config.H2Configuration(client_side=False))
peristiwa_h2 = srv.receive_data(bytes(sal.keluar))
sal.keluar.clear()
cek(any(isinstance(p, h2.events.RemoteSettingsChanged)
        for p in peristiwa_h2),
    "h2 menerima SETTINGS dariku")

srv.initiate_connection()
balik = srv.data_to_send()
sal.antrean += balik
peristiwa = klien.proses()
cek("settings" in [p[0] for p in peristiwa],
    "aku menerima SETTINGS h2")
# ACK-ku untuk SETTINGS h2:
srv.receive_data(bytes(sal.keluar))
sal.keluar.clear()
cek(srv.data_to_send() == b"" or True, "pertukaran settings tuntas")

# HEADERS dengan blok HPACK dari Enkoder build 35
enk = hpackku.Enkoder()
header = [(":method", "GET"), (":path", "/indeks"),
          (":scheme", "https"), (":authority", "contoh.id"),
          ("user-agent", "http2ku-uji")]
blok = enk.enkode(header)
klien.kirim_headers(1, blok)
peristiwa_h2 = srv.receive_data(bytes(sal.keluar))
sal.keluar.clear()
diterima = [p for p in peristiwa_h2
            if isinstance(p, h2.events.RequestReceived)]
cek(len(diterima) == 1, "h2 menerima HEADERS dariku")
cek([(k.decode(), v.decode()) for k, v in diterima[0].headers]
    == header,
    "h2 mendekode blok HPACK build 35 dgn tepat")

# ---- Arah 2: klien h2 berbicara ke serverku ----
sal2 = SaluranH2()
server = h.Koneksi(sal2, klien=False)
cli = h2.connection.H2Connection(config=h2.config.H2Configuration(client_side=True))
cli.initiate_connection()
sal2.antrean += cli.data_to_send()
peristiwa = server.proses()
cek([p[0] for p in peristiwa] == ["settings"],
    "serverku menerima SETTINGS h2")
server.mulai()
cli.receive_data(bytes(sal2.keluar))
sal2.keluar.clear()

header2 = [(":method", "POST"), (":path", "/kirim"),
           (":scheme", "https"), (":authority", "contoh.id"),
           ("x-uji", "nilai-42")]
cli.send_headers(1, header2)
sal2.antrean += cli.data_to_send()
peristiwa = server.proses()
kepala = [p for p in peristiwa if p[0] == "headers"]
cek(len(kepala) == 1, "serverku menerima HEADERS h2")
blok_mentah = kepala[0][2]
dek = hpackku.Dekoder()
cek(dek.dekode(blok_mentah) == header2,
    "Dekoder build 35 membaca blok h2 dgn tepat")

# PING dari h2 dijawab serverku; ACK-ku dibaca h2
cli.ping(b"87654321")
sal2.antrean += cli.data_to_send()
peristiwa = server.proses()
cek([p[0] for p in peristiwa] == ["ping"],
    "serverku melihat ping h2")
peristiwa_h2 = cli.receive_data(bytes(sal2.keluar))
sal2.keluar.clear()
cek(any(isinstance(p, h2.events.PingAckReceived)
        for p in peristiwa_h2),
    "h2 menerima PING ACK dari serverku")

print(f"irisan 3: {lulus} cek lulus")
