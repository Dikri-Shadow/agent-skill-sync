# agent-skill-sync

[Bahasa Indonesia](README.md) · [English](README.en.md)

Sinkron skill agen AI dari repo GitHub ke banyak folder `custom-skills/`
sekaligus, biar semua agen selalu memakai versi skill yang sama dan
terbaru, dan update dari GitHub ketahuan, bukan ditebak.

Lahir dari kebutuhan nyata: banyak agen, skill yang sama harus terpasang
seragam di semuanya, lengkap dengan folder `references/`-nya.

Python stdlib murni, tanpa dependensi runtime. Butuh Python 3.9 ke atas.
Tesnya jalan lokal dengan `python3 -m unittest discover -s tests`;
CI GitHub Actions belum aktif, file workflow-nya belum terpush.

## Pasang

Belum terbit di PyPI. Pasang langsung dari GitHub:

```bash
pipx install git+https://github.com/Dikri-Shadow/agent-skill-sync
# atau
pip install git+https://github.com/Dikri-Shadow/agent-skill-sync
agent-skill-sync --version
```

Sesudah terpasang, semua contoh `python3 agent_skill_sync.py ...`
di bawah bisa diganti `agent-skill-sync ...`.

## Coba semenit, tanpa konfigurasi

Belum perlu file konfigurasi buat lihat hasilnya. Satu perintah ini
mengecek apakah skill `brainstorming` dari
[obra/superpowers](https://github.com/obra/superpowers) ada update,
tanpa mengubah file apa pun:

```bash
git clone https://github.com/Dikri-Shadow/agent-skill-sync
cd agent-skill-sync
python3 agent_skill_sync.py check --repo obra/superpowers --skill brainstorming
```

Keluaran nyatanya (7 Des 2026, commit akan beda mengikuti repo sumber):

```text
[default] obra/superpowers@main: ada update (22f0b463e7a5)
```

Kode keluar `1` artinya ada update, `0` sudah terbaru, `2` error.
Mau langsung pasang ke folder `custom-skills/` kamu:

```bash
python3 agent_skill_sync.py sync --repo obra/superpowers \
  --skill brainstorming --skill writing-plans \
  --target custom-skills --include-references
```

`--skill` boleh diulang, `--branch` dan `--skills-path` bisa diganti
kalo repo sumber beda susunan. Buat hasil yang bisa diulang persis,
kunci ke satu commit dengan `--pin <sha-commit-penuh-40-karakter>`:
`check` lalu membandingkan terpasang lawan pin itu, bukan lawan
commit terbaru branch. Mode cepat ini cocok buat coba-coba
dan satu repo. Buat banyak repo dan banyak folder tujuan sekaligus,
pakai file konfigurasi di bawah.

## Cara pakai dengan konfigurasi

Salin contoh konfigurasi, sesuaikan repo, skill, dan folder tujuannya:

```bash
cp skills.example.json skills.json
```

Cek ada update atau tidak, tanpa mengubah file apa pun:

```bash
python3 agent_skill_sync.py check --config skills.json
```

Lihat versi terpasang lawan commit terbaru tiap repo dan tujuan:

```bash
python3 agent_skill_sync.py status --config skills.json
```

Pratinjau perubahan per file, diff hash, tanpa menulis apa pun:

```bash
python3 agent_skill_sync.py sync --config skills.json --dry-run
```

Unduh versi terbaru ke semua folder tujuan dan simpan state:

```bash
python3 agent_skill_sync.py sync --config skills.json
```

Keluaran JSON buat diolah skrip lain, tersedia di semua perintah:

```bash
python3 agent_skill_sync.py status --config skills.json --json
```

Kode keluar `check` dan `status`: `0` sudah terbaru, `1` ada update,
`2` error. Cocok buat cron atau skrip pemantau.

## Pantau update otomatis, tanpa cek manual

`examples/cek-update.sh` membungkus `check` buat cron: diam total
kalo sudah terbaru, mencetak laporan cuma kalo ada update, dan
menulis ke stderr kalo error. Jadi cron tidak mengirimi kamu laporan
"tidak ada apa-apa" tiap hari.

```bash
# coba sekali, ganti path-nya dengan lokasi clone dan skills.json kamu
/path/agent-skill-sync/examples/cek-update.sh /path/skills.json
echo "kode keluar: $?"
```

Pasang di crontab (`crontab -e`), contoh cek tiap hari jam 07.00:

```cron
0 7 * * * GITHUB_TOKEN=token_kamu /path/agent-skill-sync/examples/cek-update.sh /path/skills.json
```

`GITHUB_TOKEN` opsional, cuma menaikkan batas rate API GitHub, dan
tidak pernah disimpan tool ini. Kalo laporan update muncul, jalankan
`sync` sendiri sesudah membaca isi skill barunya, pantau otomatis ini
sengaja tidak memasang apa pun tanpa kamu lihat dulu.

## Konfigurasi

```json
{
  "targets": [
    { "name": "agen-a", "path": "agen-a/custom-skills" },
    { "name": "agen-b", "path": "agen-b/custom-skills" }
  ],
  "state_file": ".agent-skill-sync-state.json",
  "sources": [
    {
      "repo": "obra/superpowers",
      "branch": "main",
      "skills_path": "skills",
      "include_references": true,
      "skills": ["brainstorming", "systematic-debugging"]
    }
  ]
}
```

- `targets`: daftar folder tujuan, tiap tujuan dapat laporan dan state
  sendiri. Format lama `target_dir` tunggal masih diterima, dan
  `--target` di CLI boleh diulang.
- `state_file`: catatan commit, hash sha256, dan ukuran tiap file
  hasil sinkron terakhir, terpisah per tujuan.
- `sources[].repo`: format `pemilik/nama`.
- `sources[].skills_path`: folder skill di dalam repo, bawaan `skills`.
- `sources[].include_references`: kalo `true`, folder `references/`
  tiap skill ikut tersinkron rekursif.
- Nama skill tidak boleh dobel antar sumber, nama tujuan tidak boleh
  dobel.
- `sources[].pin` opsional: SHA commit penuh 40 karakter. Kalo diisi,
  sumber dikunci ke commit itu dan branch terbaru diabaikan, cocok
  buat tim yang harus memakai versi skill yang persis sama.

Contoh lengkap di `skills.example.json` memakai
[obra/superpowers](https://github.com/obra/superpowers) dan
[miqdadbadjuber/anti-slop](https://github.com/miqdadbadjuber/anti-slop).

## Cara kerja

1. Commit terbaru tiap repo dicek lewat API GitHub.
2. `SKILL.md` dan file `references/` tiap skill diunduh dari
   `raw.githubusercontent.com`, daftar references diambil dari API.
3. File kosong dan path berbahaya ditolak, tidak ditulis.
4. Semua file diunduh dulu sebelum ada yang ditulis atau dihapus,
   jadi unduhan gagal tidak meninggalkan tujuan setengah jadi.
   File ditulis atomik; yang hashnya sudah sama tidak ditulis ulang.
   File lama yang tercatat di state tapi sudah hilang di sumber
   ikut dihapus, file buatanmu yang tidak tercatat tidak disentuh.
5. Hash sha256 dan ukuran dicatat di state per tujuan, jadi
   keseragaman antar agen bisa dibuktikan, bukan diklaim.
6. Mode `check`, `status`, dan `sync --dry-run` tidak menulis apa pun.

## Batasnya, jujur

- Tidak menjamin runtime agen memuat skillnya. Yang diverifikasi cuma
  file ada di disk, tidak kosong, dan hashnya tercatat.
- API GitHub tanpa token punya batas rate 60 permintaan/jam per IP,
  gampang habis di jaringan bersama. Setel `GITHUB_TOKEN` di
  environment buat menaikkan batasnya, tokennya tidak pernah disimpan
  tool ini. Buat polling tiap menit tetap tidak cocok.
- Isi skill adalah instruksi buat agen. Sinkron hanya dari repo yang
  benar-benar dipercaya, dan baca dulu isinya sebelum dipakai.
- Repo privat belum teruji, jangan andalkan dulu.

## Dipakai beneran, bukan demo

Alat ini dipakai pemiliknya sendiri buat mengecek update dua sumber
skill yang terpasang di workspace agennya. Hasil cek live 9 Des 2026,
mode `check` tanpa mengubah file:

```text
$ python3 agent_skill_sync.py check --repo obra/superpowers --skill brainstorming
[default] obra/superpowers@main: ada update (22f0b463e7a5)
$ python3 agent_skill_sync.py check --repo miqdadbadjuber/anti-slop --skill antislop
[default] miqdadbadjuber/anti-slop@main: ada update (aff9f88931fd)
```

Jujur soal batas buktinya: sampai 9 Des 2026 belum ada pengguna luar
yang tercatat, bintang dan issue masih nol. Kalo kamu mencobanya,
issue soal bagian yang membingungkan adalah umpan balik yang paling
dibutuhkan sekarang.

## Pengembangan

Riwayat versi di [CHANGELOG.md](CHANGELOG.md), arah berikutnya di
[ROADMAP.md](ROADMAP.md).

```bash
python3 -m unittest discover -s tests -v
```

## Lisensi

MIT. Lihat `LICENSE`.
