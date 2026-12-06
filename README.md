# agent-skill-sync

Tool kecil buat sinkron file `SKILL.md` agen AI dari repo GitHub ke folder
`custom-skills/` lokal, biar skill yang dipakai agen selalu ikut versi
terbaru repo sumbernya.

Lahir dari kebutuhan nyata: banyak agen, skill yang sama harus terpasang
seragam di semuanya, dan update dari GitHub harus ketahuan, bukan ditebak.

Python stdlib murni, tanpa dependensi. Butuh Python 3.9 ke atas.

## Cara pakai

Salin contoh konfigurasi, sesuaikan repo dan skillnya:

```bash
cp skills.example.json skills.json
```

Cek ada update atau tidak, tanpa mengubah file apa pun:

```bash
python3 agent_skill_sync.py check --config skills.json
```

Kode keluar `0` kalo sudah terbaru, `1` kalo ada update, `2` kalo error.
Cocok buat cron atau skrip pemantau.

Unduh versi terbaru dan simpan state:

```bash
python3 agent_skill_sync.py sync --config skills.json
```

Keluaran JSON buat diolah skrip lain:

```bash
python3 agent_skill_sync.py check --config skills.json --json
```

## Konfigurasi

```json
{
  "target_dir": "custom-skills",
  "state_file": ".agent-skill-sync-state.json",
  "sources": [
    {
      "repo": "obra/superpowers",
      "branch": "main",
      "skills_path": "skills",
      "skills": ["brainstorming", "systematic-debugging"]
    }
  ]
}
```

- `target_dir`: folder tujuan, tiap skill masuk ke `target_dir/<nama>/SKILL.md`.
- `state_file`: catatan commit, hash sha256, dan ukuran tiap skill hasil sinkron terakhir.
- `sources[].repo`: format `pemilik/nama`.
- `sources[].skills_path`: folder skill di dalam repo, bawaan `skills`.
- Nama skill tidak boleh dobel antar sumber.

Contoh lengkap di `skills.example.json` memakai
[obra/superpowers](https://github.com/obra/superpowers) dan
[miqdadbadjuber/anti-slop](https://github.com/miqdadbadjuber/anti-slop).

## Cara kerja

1. Commit terbaru tiap repo dicek lewat API GitHub.
2. `SKILL.md` tiap skill diunduh dari `raw.githubusercontent.com`.
3. File kosong ditolak, tidak ditulis.
4. File ditulis atomik, jadi file lama tidak rusak kalo unduhan gagal.
5. Hash sha256 dan ukuran dicatat di file state, jadi keseragaman antar
   mesin bisa dibuktikan, bukan diklaim.

## Batasnya, jujur

- Cuma mengunduh `SKILL.md`. File pendamping seperti folder `references/`
  di repo sumber tidak ikut.
- Tidak menjamin runtime agen memuat skillnya. Yang diverifikasi cuma
  file ada di disk, tidak kosong, dan hashnya tercatat.
- API GitHub tanpa token punya batas rate. Buat pemakaian wajar
  seminggu sekali itu cukup, buat polling tiap menit tidak.
- Isi skill adalah instruksi buat agen. Sinkron hanya dari repo yang
  benar-benar dipercaya, dan baca dulu isinya sebelum dipakai.
- Repo privat tidak didukung, tidak ada token yang disimpan tool ini.

## Tes

```bash
python3 -m unittest discover -s tests -v
```

## Lisensi

MIT. Lihat `LICENSE`.
