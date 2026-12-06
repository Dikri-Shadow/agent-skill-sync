# Changelog

Semua perubahan penting dicatat di sini. Format mengikuti
[Keep a Changelog](https://keepachangelog.com/id/1.1.0/), versi mengikuti
[Semantic Versioning](https://semver.org/lang/id/).

## [0.2.0] - 2026-12-07

### Ditambah

- Sinkron folder `references/` tiap skill secara rekursif, daftar file
  diambil dari API GitHub, path dan nama file berbahaya ditolak.
  Diaktifkan per sumber dengan `include_references: true`.
- `sync --dry-run`: diff hash per file (baru, berubah, sama) tanpa
  menulis file atau state apa pun.
- Banyak folder tujuan dalam satu konfigurasi lewat `targets`
  (nama + path), buat menyinkronkan banyak agen atau workspace dalam
  sekali jalan, dengan laporan dan state per tujuan.
- Perintah `status`: versi terpasang lawan commit terbaru tiap repo
  dan tujuan.
- GitHub Actions CI: tes jalan di Python 3.9 sampai 3.12 pada tiap
  push dan pull request.
- `ROADMAP.md` publik.

### Diubah

- Format state naik ke versi 2, terpisah per folder tujuan. State
  v0.1 lama dibaca dan dimigrasikan otomatis.
- `--target` sekarang boleh diulang buat banyak tujuan dari CLI.
- Laporan sync menyebut jumlah file baru, berubah, dan sama.

## [0.1.0] - 2026-12-07

### Ditambah

- Rilis pertama: `check` dan `sync` file `SKILL.md` dari repo GitHub,
  verifikasi file kosong, hash sha256, state versi, keluaran JSON,
  kode keluar ramah cron.
