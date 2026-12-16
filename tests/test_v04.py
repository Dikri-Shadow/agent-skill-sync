"""v0.4.0: pin commit, hapus file usang tercatat, paket install."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent_skill_sync as ass

PIN = "a" * 40
AKAR = Path(__file__).resolve().parent.parent


def fetcher_sederhana(url):
    if "/contents/" in url:
        return json.dumps([{"name": "panduan.md", "type": "file"}]).encode()
    if url.endswith("/references/panduan.md"):
        return b"panduan contoh\n"
    return b"# skill\nisi\n"


def fetcher_tanpa_refs(url):
    if "/contents/" in url:
        return json.dumps([]).encode()
    return b"# skill\nisi baru\n"


class TestPin(unittest.TestCase):
    def test_pin_tidak_valid_ditolak(self):
        with self.assertRaises(ass.SyncError):
            ass.quick_config("contoh/repo", ["satu"], pin="abc123")
        with self.assertRaises(ass.SyncError):
            ass.quick_config("contoh/repo", ["satu"], pin="z" * 40)

    def test_check_dipin_tidak_tanya_commit_terbaru(self):
        config = ass.quick_config("contoh/repo", ["satu"], pin=PIN)
        state = {"version": 2, "targets": {"default": {"sources": {
            "contoh/repo": {"commit": PIN, "skills": {}}}}}}
        def meledak(repo, branch):
            raise AssertionError("commit terbaru tidak boleh ditanya saat dipin")
        hasil = ass.check(config, state, commit_fetcher=meledak)
        self.assertFalse(hasil[0]["ada_update"])
        self.assertEqual(hasil[0]["pin"], PIN)

    def test_sync_dipin_unduh_dari_sha_pin(self):
        url_terlihat = []
        def fetcher(url):
            url_terlihat.append(url)
            return fetcher_sederhana(url)
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.quick_config("contoh/repo", ["satu"],
                                      include_references=True, pin=PIN)
            state = {"version": 2, "targets": {}}
            laporan = ass.sync(config, state, Path(tmp) / "custom-skills",
                               fetcher=fetcher,
                               commit_fetcher=lambda r, b: "b" * 40)
            self.assertEqual(laporan[0]["commit"], PIN)
            self.assertTrue(all(f"/{PIN}/" in u or f"ref={PIN}" in u
                                for u in url_terlihat))

    def test_pin_di_file_konfigurasi(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skills.json"
            path.write_text(json.dumps({
                "sources": [{"repo": "contoh/repo", "skills": ["satu"],
                             "pin": PIN.upper()}],
            }), encoding="utf-8")
            config = ass.load_config(path)
            self.assertEqual(config["sources"][0]["pin"], PIN)


class TestHapusUsang(unittest.TestCase):
    def _pasang_awal(self, tmp):
        config = ass.quick_config("contoh/repo", ["satu"],
                                  include_references=True)
        state = {"version": 2, "targets": {}}
        tujuan = Path(tmp) / "custom-skills"
        ass.sync(config, state, tujuan, fetcher=fetcher_sederhana,
                 commit_fetcher=lambda r, b: "c" * 40)
        return config, state, tujuan

    def test_dry_run_lapor_dihapus_tanpa_menghapus(self):
        with tempfile.TemporaryDirectory() as tmp:
            config, state, tujuan = self._pasang_awal(tmp)
            laporan = ass.sync(config, state, tujuan,
                               fetcher=fetcher_tanpa_refs,
                               commit_fetcher=lambda r, b: "d" * 40,
                               dry_run=True)
            self.assertEqual(laporan[0]["dihapus"], 1)
            self.assertTrue((tujuan / "satu" / "references" / "panduan.md").exists())

    def test_sync_hapus_tercatat_saja_file_pengguna_aman(self):
        with tempfile.TemporaryDirectory() as tmp:
            config, state, tujuan = self._pasang_awal(tmp)
            catatan = tujuan / "satu" / "catatan-sendiri.md"
            catatan.write_text("punya pengguna\n", encoding="utf-8")
            laporan = ass.sync(config, state, tujuan,
                               fetcher=fetcher_tanpa_refs,
                               commit_fetcher=lambda r, b: "d" * 40)
            self.assertEqual(laporan[0]["dihapus"], 1)
            self.assertFalse((tujuan / "satu" / "references" / "panduan.md").exists())
            self.assertFalse((tujuan / "satu" / "references").exists())
            self.assertTrue(catatan.exists())

    def test_skill_dicabut_dari_konfigurasi_ikut_dihapus(self):
        with tempfile.TemporaryDirectory() as tmp:
            config, state, tujuan = self._pasang_awal(tmp)
            config2 = ass.quick_config("contoh/repo", ["dua"])
            laporan = ass.sync(config2, state, tujuan,
                               fetcher=fetcher_tanpa_refs,
                               commit_fetcher=lambda r, b: "d" * 40)
            self.assertEqual(laporan[0]["dihapus"], 2)
            self.assertFalse((tujuan / "satu").exists())
            self.assertTrue((tujuan / "dua" / "SKILL.md").exists())


class TestPaket(unittest.TestCase):
    def test_pyproject_console_script_dan_versi_cocok(self):
        isi = (AKAR / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('agent-skill-sync = "agent_skill_sync:main"', isi)
        self.assertIn(f'version = "{ass.__version__}"', isi)
        self.assertIn('py-modules = ["agent_skill_sync"]', isi)


if __name__ == "__main__":
    unittest.main()
