# Changelog

Semua perubahan penting dicatat di sini. Format mengikuti
[Keep a Changelog](https://keepachangelog.com/id/1.1.0/), versi mengikuti
[Semantic Versioning](https://semver.org/lang/id/).

## [Belum rilis]

### Ditambah

- `examples/cek-update.sh`: pembungkus `check` buat cron, diam kalo
  sudah terbaru, mencetak laporan cuma kalo ada update atau error,
  plus bagian "Pantau update otomatis" di README dengan contoh
  crontab harian.

## [0.3.0] - 2026-12-07

### Ditambah

- Mode cepat tanpa file konfigurasi: `--repo pemilik/nama` plus
  `--skill` yang boleh diulang, jalan di `check`, `status`, dan
  `sync`. `--branch`, `--skills-path`, dan `--include-references`
  buat repo sumber yang susunannya beda. Validasi nama dan path sama
  ketatnya dengan mode konfigurasi.
- `GITHUB_TOKEN` opsional dari environment buat menaikkan batas rate
  API GitHub, tidak pernah disimpan tool ini.
- Bagian "Coba semenit, tanpa konfigurasi" di README dengan keluaran
  nyata, biar pengguna pertama lihat hasil sebelum menulis konfigurasi.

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
