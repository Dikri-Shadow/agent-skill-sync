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
- [x] Mode cepat `--repo` + `--skill` tanpa file konfigurasi (0.3.0)
- [x] `GITHUB_TOKEN` opsional dari environment buat batas rate (0.3.0)
- [x] Pin versi ke SHA commit penuh, konfigurasi dan `--pin` (0.4.0)
- [x] Hapus file usang yang tercatat di state, file pengguna aman (0.4.0)
- [x] Paket install dari GitHub lewat pip/pipx, perintah `agent-skill-sync` (0.4.0)
- [x] README bahasa Inggris (0.4.0)

## Berikutnya

- [ ] Repo privat teruji dengan token environment.
- [ ] Verifikasi tanda tangan atau checksum rilis sumber kalo repo
      sumber menyediakannya.
- [ ] Terbit di PyPI biar bisa `pip install agent-skill-sync` tanpa URL git.
- [ ] Mode watch ringan buat pengembangan skill lokal.

## Prinsip yang tidak berubah

- Python stdlib murni, tanpa dependensi runtime.
- Tidak menulis apa pun di mode check, status, dan dry-run.
- File kosong dan path berbahaya selalu ditolak.
- Jujur soal batas: tool ini menyinkronkan file, bukan menjamin
  runtime agen memuat skillnya.
