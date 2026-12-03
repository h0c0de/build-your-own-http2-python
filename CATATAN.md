# Catatan — Build 42: Framing HTTP/2 (RFC 9113)

## Konsep inti

- HTTP/2 membuang teks HTTP/1.1 dan menggantinya dengan
  bingkai biner 9-oktet-header: panjang 24-bit, jenis,
  bendera, stream id. Semua kesopanan protokol — jabat
  tangan, pengakuan, flow control — adalah bingkai juga.
- Urutan jabat tangan kaku: klien membuka dengan preface
  24 byte yang sengaja terlihat seperti request HTTP/1.1
  yang rusak ("PRI * HTTP/2.0"), lalu bingkai pertama dari
  KEDUA pihak wajib SETTINGS, dan setiap SETTINGS wajib
  diakui (ACK) — bukan dijawab dengan SETTINGS lain.
- Flow control dua tingkat: jendela koneksi dan jendela
  per-stream berjalan bersamaan; DATA menguras keduanya,
  WINDOW_UPDATE mengisi yang ditujunya. Mengubah
  INITIAL_WINDOW_SIZE menggeser semua jendela stream yang
  sudah ada sebesar selisihnya — aturan yang paling mudah
  salah dan ditegakkan di `_tangani`.
- Blok header bukan urusan lapisan ini: HEADERS hanya
  mengantar potongan HPACK. Di sinilah seri ini memanen
  komposisinya — Enkoder/Dekoder build 35 di-vendor utuh
  dan terbukti saling membaca dengan `h2` di kedua arah.

## Temuan

- Wasit `h2` mengembalikan header sebagai pasangan byte,
  implementasi build 35 sebagai str latin-1; isi identik,
  representasi beda — normalisasi di uji, bukan di kode.
  Pola yang sama berulang dari wasit-wasit sebelumnya
  (dnspython TXT tuple, cryptography API berubah).
- API h2 4.x berpindah dari ingatan: konstruktor kini
  memakai objek `H2Configuration`, dan peristiwa SETTINGS
  lawan bernama `RemoteSettingsChanged`. Keduanya
  tertangkap uji dalam hitungan detik — wasit yang hidup
  selalu menang atas hafalan API.
- PREFACE yang salah harus ditolak sebelum satu bingkai
  pun dibaca: server yang menerimanya diam-diam akan
  berbicara dengan klien HTTP/1.1 selamanya.
- WINDOW_UPDATE berkenaikan 0 adalah galat protokol, dan
  DATA di stream yang tak pernah dibuka adalah galat
  stream-tertutup — keduanya diuji sebagai penolakan,
  bukan sekadar dicatat.

## Hasil uji

- Irisan 1: 29 cek — preface byte-exact; pulang-pergi
  kesepuluh jenis bingkai; muatan SETTINGS/WINDOW_UPDATE/
  RST terurai; padding + prioritas disingkirkan; buffer
  separuh menghasilkan None.
- Irisan 2: 13 cek — jabat tangan dua Koneksi saling
  berhadapan (SETTINGS + ACK dua arah); PING dijawab ACK
  bermuatan sama; DATA menguras jendela, kirim berlebih
  ditolak, WINDOW_UPDATE mengisi ulang; preface salah,
  DATA stream idle, dan WINDOW_UPDATE 0 semuanya ditolak.
- Irisan 3: 10 cek — diferensial `h2` dua arah: SETTINGS
  dan blok HEADERS dariku dibaca h2 (header terdekode
  tepat oleh dekoder HPACK mereka), blok HEADERS h2
  didekode tepat oleh Dekoder build 35, PING h2 dijawab
  ACK yang diterima h2 sebagai PingAckReceived.

Total: **52 cek, semua lulus.**
