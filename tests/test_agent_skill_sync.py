import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent_skill_sync as ass


def tulis_config(tmp, sources=None):
    config = {
        "target_dir": str(Path(tmp) / "custom-skills"),
        "state_file": str(Path(tmp) / "state.json"),
        "sources": sources
        or [{"repo": "contoh/repo", "branch": "main", "skills_path": "skills", "skills": ["satu", "dua"]}],
    }
    path = Path(tmp) / "skills.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def commit_palsu(sha="a" * 40):
    return lambda repo, branch: sha


def fetcher_palsu(url):
    nama = url.rstrip("/").split("/")[-2]
    return f"# skill {nama}\nisi contoh\n".encode()


class TestKonfigurasi(unittest.TestCase):
    def test_config_valid_dibaca(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(tulis_config(tmp))
            self.assertEqual(config["sources"][0]["repo"], "contoh/repo")
            self.assertEqual(config["sources"][0]["skills"], ["satu", "dua"])

    def test_repo_tanpa_pemilik_ditolak(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = tulis_config(tmp, [{"repo": "tanpa-pemilik", "skills": ["satu"]}])
            with self.assertRaises(ass.SyncError):
                ass.load_config(path)

    def test_nama_skill_berbahaya_ditolak(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = tulis_config(tmp, [{"repo": "contoh/repo", "skills": ["../kabur"]}])
            with self.assertRaises(ass.SyncError):
                ass.load_config(path)

    def test_skill_dobel_ditolak(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = tulis_config(
                tmp,
                [
                    {"repo": "contoh/satu", "skills": ["sama"]},
                    {"repo": "contoh/dua", "skills": ["sama"]},
                ],
            )
            with self.assertRaises(ass.SyncError):
                ass.load_config(path)

    def test_config_tidak_ada(self):
        with self.assertRaises(ass.SyncError):
            ass.load_config("/tidak/ada/skills.json")


class TestUrlDanCommit(unittest.TestCase):
    def test_raw_url(self):
        self.assertEqual(
            ass.raw_url("obra/superpowers", "main", "skills", "brainstorming"),
            "https://raw.githubusercontent.com/obra/superpowers/main/skills/brainstorming/SKILL.md",
        )

    def test_latest_commit_dari_api(self):
        def fetcher(url):
            self.assertIn("api.github.com/repos/contoh/repo/commits/main", url)
            return json.dumps({"sha": "b" * 40}).encode()

        self.assertEqual(ass.latest_commit("contoh/repo", "main", fetcher=fetcher), "b" * 40)

    def test_latest_commit_tanpa_sha_error(self):
        with self.assertRaises(ass.SyncError):
            ass.latest_commit("contoh/repo", "main", fetcher=lambda url: b"{}")


class TestCheckDanSync(unittest.TestCase):
    def test_check_tidak_menulis_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(tulis_config(tmp))
            hasil = ass.check(config, {"sources": {}}, commit_fetcher=commit_palsu())
            self.assertTrue(hasil[0]["ada_update"])
            self.assertFalse(Path(config["target_dir"]).exists())
            self.assertFalse(Path(config["state_file"]).exists())

    def test_check_sudah_terbaru(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(tulis_config(tmp))
            state = {"sources": {"contoh/repo": {"commit": "a" * 40}}}
            hasil = ass.check(config, state, commit_fetcher=commit_palsu())
            self.assertFalse(hasil[0]["ada_update"])

    def test_sync_menulis_file_hash_dan_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(tulis_config(tmp))
            state = {"sources": {}}
            laporan = ass.sync(
                config, state, config["target_dir"], fetcher=fetcher_palsu, commit_fetcher=commit_palsu()
            )
            isi = (Path(config["target_dir"]) / "satu" / "SKILL.md").read_bytes()
            self.assertEqual(isi, b"# skill satu\nisi contoh\n")
            self.assertEqual(
                laporan[0]["skills"]["satu"]["sha256"], hashlib.sha256(isi).hexdigest()
            )
            self.assertEqual(state["sources"]["contoh/repo"]["commit"], "a" * 40)
            ass.save_state(config["state_file"], state)
            tersimpan = ass.load_state(config["state_file"])
            self.assertEqual(tersimpan["targets"]["default"]["sources"]["contoh/repo"]["commit"], "a" * 40)

    def test_sync_file_kosong_ditolak(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(tulis_config(tmp))
            with self.assertRaises(ass.SyncError):
                ass.sync(
                    config,
                    {"sources": {}},
                    config["target_dir"],
                    fetcher=lambda url: b"   \n",
                    commit_fetcher=commit_palsu(),
                )

    def test_cli_check_kode_keluar(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = tulis_config(tmp)
            kode = ass.main(
                ["check", "--config", str(path), "--json"], commit_fetcher=commit_palsu()
            )
            self.assertEqual(kode, 1)

    def test_cli_sync_lalu_check_bersih(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = tulis_config(tmp)
            kode = ass.main(
                ["sync", "--config", str(path)],
                fetcher=fetcher_palsu,
                commit_fetcher=commit_palsu(),
            )
            self.assertEqual(kode, 0)
            kode = ass.main(["check", "--config", str(path)], commit_fetcher=commit_palsu())
            self.assertEqual(kode, 0)


if __name__ == "__main__":
    unittest.main()
