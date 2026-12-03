# Build Your Own HTTP/2 Framing (RFC 9113)

Lapisan framing HTTP/2 dari nol dengan Python: codec
bingkai 9-oktet untuk kesepuluh jenis bingkai, preface
koneksi, dan mesin keadaan yang menegakkan jabat tangan
SETTINGS/ACK, jawaban PING otomatis, dan flow control
dua tingkat. Blok header diantar oleh HPACK build 35
seri ini yang di-vendor apa adanya.

Bagian dari seri *build-your-own-x* (build ke-42).

## Isi

- `http2ku.py` — implementasinya: `Bingkai`,
  `baca_bingkai`, `buat_settings`, `Koneksi`.
- `hpackku.py`, `tabel.py` — mesin HPACK warisan
  build 35, di-vendor utuh.
- `uji_bersama.py` — transport memori berpasangan.
- `uji_irisan1.py` — codec: pulang-pergi semua bingkai.
- `uji_irisan2.py` — mesin keadaan: jabat tangan, ping,
  flow control, penolakan pelanggaran.
- `uji_irisan3.py` — diferensial dua arah vs `h2`,
  termasuk blok HPACK build 35 yang didekode h2.
- `CATATAN.md` — konsep inti dan temuan.
- `RENCANA.md` — rencana irisan dan pagar selesai.

## Bukti

- **52 cek, semua lulus** — termasuk interop sungguhan
  dengan pustaka `h2` di kedua arah: koneksiku berbicara
  ke server h2, klien h2 berbicara ke serverku, dan blok
  header HPACK dari build 35 terbaca tepat oleh kedua
  dekoder.

## Menjalankan uji

```bash
python3 -m venv venv && venv/bin/pip install h2
python3 uji_irisan1.py
python3 uji_irisan2.py
venv/bin/python uji_irisan3.py
```

## Contoh pakai

```python
from http2ku import Koneksi

klien = Koneksi(transport_socketku, klien=True)
klien.mulai()                      # preface + SETTINGS
for peristiwa in klien.proses():   # SETTINGS lawan + ACK
    print(peristiwa[0])
klien.kirim_headers(1, blok_hpack)
klien.kirim_data(1, b"isi", akhiri=True)
```
