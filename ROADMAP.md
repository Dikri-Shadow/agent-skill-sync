# Roadmap

Arah pengembangan agent-skill-sync. Urutan bisa berubah mengikuti
kebutuhan nyata, bukan janji tanggal.

## Sudah jalan

- [x] `check` dan `sync` SKILL.md dari GitHub dengan hash dan state (0.1.0)
- [x] Folder `references/` ikut tersinkron rekursif (0.2.0)
- [x] `sync --dry-run` dengan diff hash per file (0.2.0)
- [x] Banyak folder tujuan, laporan dan state per tujuan (0.2.0)
- [x] Perintah `status` terpasang lawan terbaru (0.2.0)
- [x] CI GitHub Actions di banyak versi Python (0.2.0)

## Berikutnya

- [ ] Hapus file references yang sudah tidak ada di repo sumber,
      dengan laporan jelas sebelum menghapus.
- [ ] Token GitHub opsional dari environment buat menaikkan batas
      rate API dan mendukung repo privat, tanpa menyimpan token.
- [ ] Pin versi: kunci satu sumber ke commit tertentu, bukan selalu
      branch terbaru.
- [ ] Verifikasi tanda tangan atau checksum rilis sumber kalo repo
      sumber menyediakannya.
- [ ] Paket PyPI biar bisa `pip install agent-skill-sync`.
- [ ] Mode watch ringan buat pengembangan skill lokal.

## Prinsip yang tidak berubah

- Python stdlib murni, tanpa dependensi runtime.
- Tidak menulis apa pun di mode check, status, dan dry-run.
- File kosong dan path berbahaya selalu ditolak.
- Jujur soal batas: tool ini menyinkronkan file, bukan menjamin
  runtime agen memuat skillnya.
