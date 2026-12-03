# Rencana — Build 42: Framing HTTP/2 (RFC 9113)

Sumber: teks RFC 9113 utuh (di `../http2-ref/rfc9113.txt`)
untuk format bingkai §4–6. Blok header memakai HPACK
build 35 yang di-vendor apa adanya (hpackku + tabel).
Wasit: pustaka `h2` (hyper-h2) di venv `../http2-ref/venv`
— diferensial dua arah atas transport memori berpasangan.

## Lingkup

- Lapisan bingkai utuh: preface koneksi 24 byte, header
  bingkai 9 oktet, kesepuluh jenis bingkai (DATA, HEADERS,
  PRIORITY, RST_STREAM, SETTINGS, PUSH_PROMISE, PING,
  GOAWAY, WINDOW_UPDATE, CONTINUATION) dengan pengurai
  muatan untuk SETTINGS/PING/WINDOW_UPDATE/RST/GOAWAY
  dan aturan padding + prioritas di DATA/HEADERS.
- Mesin keadaan `Koneksi` di atas transport kirim/ambil:
  jabat tangan (preface + SETTINGS pertama wajib),
  SETTINGS -> ACK otomatis, PING -> PING ACK, akuntansi
  flow control dua tingkat (koneksi & stream, jendela
  kirim ditegakkan), penolakan pelanggaran protokol.
- Di luar lingkup (dinyatakan): TLS/ALPN, prioritas pohon
  penuh RFC 7540 lama (sudah usang di 9113), server push
  aktif, CONTINUATION diterima tapi perakitan blok header
  lintas-bingkai diserahkan ke pemanggil.
- Pendidikan semata.

## Irisan

- [x] Irisan 1 — codec bingkai: bangun/urai pulang-pergi
      kesepuluh jenis; muatan SETTINGS berpasangan; tabel
      kode galat; preface byte-exact.
- [x] Irisan 2 — mesin keadaan: jabat tangan dua Koneksi
      saling berhadapan; PING/ACK; flow control (kirim
      DATA mengurangi jendela, WINDOW_UPDATE mengisi,
      kirim berlebih ditolak); pelanggaran ditolak
      (preface salah, DATA di stream idle, WINDOW_UPDATE 0).
- [x] Irisan 3 — diferensial h2: byte koneksiku dibaca
      h2 sebagai server (peristiwa cocok), byte h2 kubaca;
      blok header dari Enkoder HPACK build 35 di dalam
      HEADERS terdekode h2 dengan benar, dan sebaliknya.
- [x] README + CATATAN lengkap. Total 52 cek (29+13+10), semua lulus.
- [x] Terbit di github.com/h0c0de/build-your-own-http2-python
