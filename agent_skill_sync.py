"""Sinkron skill agen dari repo GitHub, ke banyak folder tujuan.

Tool tanpa dependensi: baca konfigurasi JSON, cek commit terbaru tiap
repo sumber, unduh SKILL.md dan folder references/ tiap skill dari raw
GitHub, verifikasi file tidak kosong dan path aman, hitung hash sha256,
simpan state versi per folder tujuan.

Perintah:
- check   : ada update atau tidak, tanpa menulis file apa pun.
- status  : versi terpasang lawan commit terbaru tiap repo dan tujuan.
- sync    : unduh dan tulis. Dengan --dry-run cuma menunjukkan diff
            hash per file, tanpa menulis apa pun.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

__version__ = "0.4.0"

SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
REPO_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
PIN_COMMIT = re.compile(r"^[0-9a-fA-F]{40}$")
USER_AGENT = f"agent-skill-sync/{__version__}"


class SyncError(Exception):
    """Kesalahan konfigurasi atau sinkronisasi yang bisa dilaporkan."""


def _cek_nama_aman(nama, label):
    if not isinstance(nama, str) or not SAFE_NAME.match(nama) or ".." in nama:
        raise SyncError(f"{label} tidak aman atau tidak valid: {nama!r}")
    return nama


def _cek_path_relativ(path, label):
    """Path di dalam repo/tujuan: relatif, tanpa segmen berbahaya."""
    if not isinstance(path, str) or not path or path.startswith("/") or "\\" in path:
        raise SyncError(f"{label} tidak valid: {path!r}")
    for segmen in path.split("/"):
        if segmen in ("", ".", "..") or not SAFE_NAME.match(segmen):
            raise SyncError(f"{label} tidak aman: {path!r}")
    return path


def _cek_pin(pin, label):
    """Pin wajib SHA commit penuh, biar hasil sinkron bisa diulang persis."""
    if pin is None:
        return None
    if not isinstance(pin, str) or not PIN_COMMIT.match(pin):
        raise SyncError(f"{label} harus SHA commit penuh 40 karakter heksadesimal: {pin!r}")
    return pin.lower()


def _ref_sumber(src):
    return src.get("pin") or src["branch"]


def _commit_diinginkan(src, commit_fetcher):
    return src.get("pin") or commit_fetcher(src["repo"], src["branch"])


def _normalisasi_targets(data):
    """Terima 'targets', 'target_dirs', atau 'target_dir' lama."""
    mentah = data.get("targets", data.get("target_dirs"))
    if mentah is None:
        return [{"name": "default", "path": data.get("target_dir", "custom-skills")}]
    if not isinstance(mentah, list) or not mentah:
        raise SyncError("'targets' wajib daftar tidak kosong")
    targets = []
    nama_terlihat = set()
    for i, t in enumerate(mentah):
        if isinstance(t, str):
            nama, path = f"tujuan-{i + 1}", t
        elif isinstance(t, dict):
            path = t.get("path")
            nama = t.get("name", f"tujuan-{i + 1}")
        else:
            raise SyncError(f"targets[{i}] harus string atau objek name/path")
        if not isinstance(path, str) or not path:
            raise SyncError(f"targets[{i}].path wajib string tidak kosong")
        _cek_nama_aman(nama, f"targets[{i}].name")
        if nama in nama_terlihat:
            raise SyncError(f"nama tujuan dobel: {nama}")
        nama_terlihat.add(nama)
        targets.append({"name": nama, "path": path})
    return targets


def load_config(path):
    """Baca dan validasi file konfigurasi JSON."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SyncError(f"file konfigurasi tidak ditemukan: {path}")
    except json.JSONDecodeError as e:
        raise SyncError(f"konfigurasi bukan JSON valid: {e}")
    if not isinstance(data, dict):
        raise SyncError("konfigurasi harus berupa objek JSON")
    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        raise SyncError("konfigurasi wajib punya 'sources' berupa daftar tidak kosong")

    bersih = []
    nama_skill_terlihat = set()
    for i, src in enumerate(sources):
        if not isinstance(src, dict):
            raise SyncError(f"sources[{i}] harus berupa objek")
        repo = src.get("repo", "")
        if not isinstance(repo, str) or not REPO_NAME.match(repo):
            raise SyncError(f"sources[{i}].repo harus format 'pemilik/nama': {repo!r}")
        branch = _cek_nama_aman(src.get("branch", "main"), f"sources[{i}].branch")
        skills_path = src.get("skills_path", "skills")
        if skills_path:
            _cek_path_relativ(skills_path, f"sources[{i}].skills_path")
        skills = src.get("skills")
        if not isinstance(skills, list) or not skills:
            raise SyncError(f"sources[{i}].skills wajib daftar tidak kosong")
        for skill in skills:
            _cek_nama_aman(skill, f"sources[{i}].skills")
            if skill in nama_skill_terlihat:
                raise SyncError(f"nama skill dobel di konfigurasi: {skill}")
            nama_skill_terlihat.add(skill)
        refs = src.get("include_references", False)
        if not isinstance(refs, bool):
            raise SyncError(f"sources[{i}].include_references harus true/false")
        pin = _cek_pin(src.get("pin"), f"sources[{i}].pin")
        bersih.append(
            {
                "repo": repo,
                "branch": branch,
                "pin": pin,
                "skills_path": skills_path.strip("/"),
                "skills": list(skills),
                "include_references": refs,
            }
        )

    targets = _normalisasi_targets(data)
    return {
        "target_dir": targets[0]["path"],
        "targets": targets,
        "state_file": data.get("state_file", ".agent-skill-sync-state.json"),
        "sources": bersih,
    }


def raw_url(repo, branch, skills_path, skill, berkas="SKILL.md"):
    prefix = f"{skills_path}/" if skills_path else ""
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{prefix}{skill}/{berkas}"


def _header_auth():
    """Token GitHub opsional dari environment, tidak pernah disimpan.

    Tanpa token batas API GitHub 60 permintaan/jam per IP, gampang
    habis di jaringan bersama. Dengan GITHUB_TOKEN batasnya naik jauh.
    """
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    return {"Authorization": f"Bearer {token}"} if token else {}


def fetch_bytes(url, timeout=30):
    headers = {"User-Agent": USER_AGENT, **_header_auth()}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def latest_commit(repo, branch, fetcher=fetch_bytes):
    """Ambil sha commit terbaru branch lewat API GitHub (tanpa token)."""
    url = f"https://api.github.com/repos/{repo}/commits/{branch}"
    try:
        data = json.loads(fetcher(url).decode("utf-8"))
    except Exception as e:
        raise SyncError(f"gagal cek commit terbaru {repo}@{branch}: {e}")
    sha = data.get("sha")
    if not sha:
        raise SyncError(f"respons GitHub untuk {repo}@{branch} tidak punya sha")
    return sha


def daftar_references(repo, branch, skills_path, skill, fetcher=fetch_bytes):
    """Daftar path relatif file di references/ skill, rekursif.

    Folder tidak ada (404) berarti skill memang tanpa references,
    bukan error. Path dari API divalidasi ketat sebelum dipakai.
    """
    prefix = f"{skills_path}/" if skills_path else ""
    akar = f"{prefix}{skill}/references"
    hasil = []

    def jelajah(path_repo):
        url = f"https://api.github.com/repos/{repo}/contents/{path_repo}?ref={branch}"
        try:
            mentah = fetcher(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return
            raise SyncError(f"gagal daftar references {repo}:{path_repo}: {e}")
        except Exception as e:
            if "404" in str(e):
                return
            raise SyncError(f"gagal daftar references {repo}:{path_repo}: {e}")
        try:
            entri = json.loads(mentah.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            raise SyncError(f"respons daftar references tidak valid {repo}:{path_repo}: {e}")
        if not isinstance(entri, list):
            raise SyncError(f"respons daftar references bukan daftar {repo}:{path_repo}")
        for item in entri:
            if not isinstance(item, dict):
                continue
            nama = item.get("name", "")
            _cek_nama_aman(nama, "nama file references")
            if item.get("type") == "dir":
                jelajah(f"{path_repo}/{nama}")
            elif item.get("type") == "file":
                relatif = f"{path_repo}/{nama}"[len(akar) + 1 :]
                _cek_path_relativ(relatif, "path references")
                hasil.append(relatif)

    jelajah(akar)
    return sorted(hasil)


def load_state(path):
    p = Path(path)
    if not p.exists():
        return {"version": 2, "targets": {}}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise SyncError(f"file state rusak, bukan JSON valid: {path}")
    if not isinstance(data, dict):
        raise SyncError(f"file state formatnya tidak dikenal: {path}")
    if "targets" in data:
        if not isinstance(data["targets"], dict):
            raise SyncError(f"file state formatnya tidak dikenal: {path}")
        data.setdefault("version", 2)
        return data
    if isinstance(data.get("sources", {}), dict):
        # State v0.1: satu tujuan implisit, dibungkus jadi targets.
        return {"version": 2, "targets": {"default": {"sources": data.get("sources", {})}}}
    raise SyncError(f"file state formatnya tidak dikenal: {path}")


def save_state(path, state):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _state_tujuan(state, nama_tujuan):
    """Ambil dict sources satu tujuan, terima state lama bentuk sources."""
    if "targets" in state:
        return state["targets"].setdefault(nama_tujuan, {"sources": {}})["sources"]
    return state.setdefault("sources", {})


def _unduh_berkas(url, fetcher):
    try:
        isi = fetcher(url)
    except Exception as e:
        raise SyncError(f"gagal unduh {url}: {e}")
    if not isi or not isi.strip():
        raise SyncError(f"file kosong dari {url}, tidak ditulis")
    return isi


def _rencana_skill(src, skill, fetcher):
    """Unduh SKILL.md + references satu skill, tanpa menulis apa pun."""
    ref = _ref_sumber(src)
    berkas = {"SKILL.md": _unduh_berkas(raw_url(src["repo"], ref, src["skills_path"], skill), fetcher)}
    if src.get("include_references"):
        for relatif in daftar_references(src["repo"], ref, src["skills_path"], skill, fetcher=fetcher):
            url = raw_url(src["repo"], ref, src["skills_path"], skill, f"references/{relatif}")
            berkas[f"references/{relatif}"] = _unduh_berkas(url, fetcher)
    return berkas


def _tulis_atomik(tujuan, isi):
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(tujuan.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(isi)
        os.replace(tmp, tujuan)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _berkas_tercatat(state, nama_tujuan, repo):
    """File yang pernah ditulis tool ini, dibaca tanpa mengubah state."""
    if "targets" in state:
        sources = state.get("targets", {}).get(nama_tujuan, {}).get("sources", {})
    else:
        sources = state.get("sources", {})
    skills = sources.get(repo, {}).get("skills", {}) if isinstance(sources, dict) else {}
    hasil = {}
    if not isinstance(skills, dict):
        return hasil
    for skill, info in skills.items():
        if isinstance(info, dict) and isinstance(info.get("files"), dict):
            hasil[skill] = info["files"]
    return hasil


def _hapus_berkas_tercatat(target, skill, relatif):
    """Hapus satu file lama yang tercatat di state, tidak pernah keluar target.

    File buatan pengguna yang tidak tercatat di state tidak disentuh.
    Symlink dihapus sebagai symlink, target link-nya tidak diikuti.
    """
    _cek_nama_aman(skill, "nama skill state")
    _cek_path_relativ(relatif, "path file state")
    akar_skill = target / skill
    tujuan = akar_skill / relatif
    if tujuan.is_symlink():
        tujuan.unlink()
    elif tujuan.is_file():
        akar_nyata = akar_skill.resolve()
        tujuan_nyata = tujuan.resolve()
        if akar_nyata not in tujuan_nyata.parents:
            raise SyncError(f"path file state keluar folder tujuan: {skill}/{relatif}")
        tujuan.unlink()
    else:
        return
    folder = tujuan.parent
    while folder != target and folder.exists():
        try:
            folder.rmdir()
        except OSError:
            break
        folder = folder.parent


def check(config, state, commit_fetcher=latest_commit):
    """Laporkan status update tiap sumber. Tidak menulis file apa pun."""
    hasil = []
    for target in config["targets"]:
        sources_state = _state_tujuan(state, target["name"])
        for src in config["sources"]:
            sha = _commit_diinginkan(src, commit_fetcher)
            tercatat = sources_state.get(src["repo"], {}).get("commit")
            hasil.append(
                {
                    "target": target["name"],
                    "target_path": target["path"],
                    "repo": src["repo"],
                    "branch": src["branch"],
                    "pin": src.get("pin"),
                    "commit_terbaru": sha,
                    "commit_tercatat": tercatat,
                    "ada_update": tercatat != sha,
                    "skills": src["skills"],
                }
            )
    return hasil


def status(config, state, commit_fetcher=latest_commit):
    """Versi terpasang lawan commit terbaru, per tujuan dan repo."""
    hasil = []
    for target in config["targets"]:
        sources_state = _state_tujuan(state, target["name"])
        for src in config["sources"]:
            sha = _commit_diinginkan(src, commit_fetcher)
            tercatat = sources_state.get(src["repo"], {})
            hasil.append(
                {
                    "target": target["name"],
                    "target_path": target["path"],
                    "repo": src["repo"],
                    "branch": src["branch"],
                    "pin": src.get("pin"),
                    "commit_terpasang": tercatat.get("commit"),
                    "commit_terbaru": sha,
                    "synced_at": tercatat.get("synced_at"),
                    "jumlah_skill_terpasang": len(tercatat.get("skills", {})),
                    "ada_update": tercatat.get("commit") != sha,
                }
            )
    return hasil


def sync(config, state, target_dir, fetcher=fetch_bytes, commit_fetcher=latest_commit,
         nama_tujuan="default", dry_run=False):
    """Sinkron semua sumber ke satu folder tujuan.

    Semua file diunduh dulu sebelum ada yang ditulis atau dihapus, jadi
    unduhan yang gagal di tengah tidak meninggalkan tujuan setengah jadi.
    File lama yang tercatat di state tapi sudah tidak ada di sumber
    dihapus; file buatan pengguna yang tidak tercatat tidak disentuh.
    Dengan dry_run=True tidak ada file atau state yang ditulis; laporan
    berisi diff hash per file: baru, berubah, sama, atau dihapus.
    """
    target = Path(target_dir)
    sources_state = {} if dry_run else _state_tujuan(state, nama_tujuan)
    laporan = []
    for src in config["sources"]:
        sha = _commit_diinginkan(src, commit_fetcher)
        tercatat = _berkas_tercatat(state, nama_tujuan, src["repo"])
        rencana = {skill: _rencana_skill(src, skill, fetcher) for skill in src["skills"]}
        info_skill = {}
        diff = []
        for skill in src["skills"]:
            berkas = rencana[skill]
            info_berkas = {}
            for relatif, isi in sorted(berkas.items()):
                hash_baru = hashlib.sha256(isi).hexdigest()
                tujuan = target / skill / relatif
                hash_lama = None
                if tujuan.is_file() and not tujuan.is_symlink():
                    hash_lama = hashlib.sha256(tujuan.read_bytes()).hexdigest()
                keadaan = "baru" if hash_lama is None else ("sama" if hash_lama == hash_baru else "berubah")
                diff.append(
                    {"skill": skill, "file": relatif, "keadaan": keadaan,
                     "sha256_lama": hash_lama, "sha256_baru": hash_baru, "bytes": len(isi)}
                )
                info_berkas[relatif] = {"sha256": hash_baru, "bytes": len(isi)}
                if not dry_run and keadaan != "sama":
                    _tulis_atomik(tujuan, isi)
            info_skill[skill] = {
                "sha256": info_berkas["SKILL.md"]["sha256"],
                "bytes": info_berkas["SKILL.md"]["bytes"],
                "files": info_berkas,
            }
        usang = []
        for skill, berkas_lama in sorted(tercatat.items()):
            berkas_baru = info_skill.get(skill, {}).get("files", {})
            for relatif, info_lama in sorted(berkas_lama.items()):
                if relatif not in berkas_baru:
                    usang.append((skill, relatif))
                    diff.append(
                        {"skill": skill, "file": relatif, "keadaan": "dihapus",
                         "sha256_lama": info_lama.get("sha256") if isinstance(info_lama, dict) else None,
                         "sha256_baru": None, "bytes": 0}
                    )
        if not dry_run:
            for skill, relatif in usang:
                _hapus_berkas_tercatat(target, skill, relatif)
            sources_state[src["repo"]] = {
                "branch": src["branch"],
                "pin": src.get("pin"),
                "commit": sha,
                "synced_at": datetime.now(timezone.utc).isoformat(),
                "skills": info_skill,
            }
        laporan.append(
            {
                "target": nama_tujuan,
                "target_path": str(target_dir),
                "repo": src["repo"],
                "branch": src["branch"],
                "pin": src.get("pin"),
                "commit": sha,
                "dry_run": dry_run,
                "skills": info_skill,
                "diff": diff,
                "total_bytes": sum(f["bytes"] for f in diff),
                "berubah": sum(1 for f in diff if f["keadaan"] == "berubah"),
                "baru": sum(1 for f in diff if f["keadaan"] == "baru"),
                "sama": sum(1 for f in diff if f["keadaan"] == "sama"),
                "dihapus": sum(1 for f in diff if f["keadaan"] == "dihapus"),
            }
        )
    return laporan


def sync_all(config, state, fetcher=fetch_bytes, commit_fetcher=latest_commit, dry_run=False):
    """Sinkron ke semua folder tujuan di konfigurasi, laporan per tujuan."""
    laporan = []
    for target in config["targets"]:
        laporan.extend(
            sync(config, state, target["path"], fetcher=fetcher,
                 commit_fetcher=commit_fetcher, nama_tujuan=target["name"], dry_run=dry_run)
        )
    return laporan


def quick_config(repo, skills, branch="main", skills_path="skills",
                 include_references=False, pin=None):
    """Konfigurasi satu sumber dari argumen CLI, tanpa file konfigurasi.

    Validasi yang sama ketatnya dengan load_config: format repo,
    nama skill aman dan tidak dobel, path relatif aman.
    """
    if not isinstance(repo, str) or not REPO_NAME.match(repo):
        raise SyncError(f"--repo harus format 'pemilik/nama': {repo!r}")
    if not skills:
        raise SyncError("--repo butuh minimal satu --skill")
    for skill in skills:
        _cek_nama_aman(skill, "--skill")
    if len(set(skills)) != len(skills):
        raise SyncError("nama skill dobel di --skill")
    _cek_nama_aman(branch, "--branch")
    pin = _cek_pin(pin, "--pin")
    if skills_path:
        _cek_path_relativ(skills_path, "--skills-path")
    return {
        "target_dir": "custom-skills",
        "targets": [{"name": "default", "path": "custom-skills"}],
        "state_file": ".agent-skill-sync-state.json",
        "sources": [{
            "repo": repo,
            "branch": branch,
            "pin": pin,
            "skills_path": skills_path.strip("/"),
            "skills": list(skills),
            "include_references": bool(include_references),
        }],
    }


def main(argv=None, fetcher=fetch_bytes, commit_fetcher=latest_commit):
    parser = argparse.ArgumentParser(
        prog="agent-skill-sync",
        description="Sinkron skill agen dari repo GitHub ke banyak folder tujuan.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="perintah", required=True)
    for nama, bantuan in (
        ("check", "cek ada update atau tidak, tanpa mengubah file"),
        ("status", "versi terpasang lawan commit terbaru tiap repo"),
        ("sync", "unduh skill terbaru dan simpan state"),
    ):
        p = sub.add_parser(nama, help=bantuan)
        p.add_argument("--config", default="skills.json", help="file konfigurasi JSON")
        p.add_argument("--repo", default=None,
                       help="mode cepat tanpa file konfigurasi: repo 'pemilik/nama'")
        p.add_argument("--skill", action="append", default=None,
                       help="nama skill buat mode cepat, boleh diulang")
        p.add_argument("--branch", default="main", help="branch mode cepat")
        p.add_argument("--pin", default=None,
                       help="mode cepat: kunci ke SHA commit penuh 40 karakter")
        p.add_argument("--skills-path", default="skills",
                       help="folder skill di repo mode cepat")
        p.add_argument("--include-references", action="store_true",
                       help="mode cepat: ikut sinkron folder references/")
        p.add_argument("--target", action="append", default=None,
                       help="folder tujuan, boleh diulang, menimpa targets konfigurasi")
        p.add_argument("--state", default=None, help="file state, menimpa state_file konfigurasi")
        p.add_argument("--json", action="store_true", help="keluaran JSON buat diolah skrip lain")
        if nama == "sync":
            p.add_argument("--dry-run", action="store_true",
                           help="tunjukkan diff hash per file tanpa menulis apa pun")
    args = parser.parse_args(argv)

    try:
        if args.repo:
            config = quick_config(args.repo, args.skill, branch=args.branch,
                                  skills_path=args.skills_path,
                                  include_references=args.include_references,
                                  pin=args.pin)
        elif args.skill or args.pin:
            raise SyncError("--skill dan --pin hanya buat mode cepat, tambahkan --repo")
        else:
            config = load_config(args.config)
        if args.target:
            config["targets"] = [
                {"name": f"tujuan-{i + 1}", "path": path} for i, path in enumerate(args.target)
            ]
            config["target_dir"] = config["targets"][0]["path"]
        state_path = args.state or config["state_file"]
        state = load_state(state_path)

        if args.perintah == "check":
            hasil = check(config, state, commit_fetcher=commit_fetcher)
            if args.json:
                print(json.dumps(hasil, indent=2))
            else:
                for h in hasil:
                    teks = "ada update" if h["ada_update"] else "sudah terbaru"
                    pin = " (dipin)" if h.get("pin") else ""
                    print(f"[{h['target']}] {h['repo']}@{h['branch']}: {teks} ({h['commit_terbaru'][:12]}){pin}")
            return 1 if any(h["ada_update"] for h in hasil) else 0

        if args.perintah == "status":
            hasil = status(config, state, commit_fetcher=commit_fetcher)
            if args.json:
                print(json.dumps(hasil, indent=2))
            else:
                for h in hasil:
                    terpasang = (h["commit_terpasang"] or "belum terpasang")[:12]
                    teks = "ada update" if h["ada_update"] else "sudah terbaru"
                    pin = " (dipin)" if h.get("pin") else ""
                    print(
                        f"[{h['target']}] {h['repo']}@{h['branch']}: terpasang {terpasang}, "
                        f"terbaru {h['commit_terbaru'][:12]}, {h['jumlah_skill_terpasang']} skill, {teks}{pin}"
                    )
            return 1 if any(h["ada_update"] for h in hasil) else 0

        laporan = sync_all(config, state, fetcher=fetcher,
                           commit_fetcher=commit_fetcher, dry_run=args.dry_run)
        if not args.dry_run:
            save_state(state_path, state)
        if args.json:
            print(json.dumps(laporan, indent=2))
        else:
            for lap in laporan:
                awalan = "dry-run " if lap["dry_run"] else ""
                print(
                    f"{awalan}[{lap['target']}] {lap['repo']}@{lap['branch']}: "
                    f"{len(lap['skills'])} skill, {len(lap['diff'])} file "
                    f"({lap['baru']} baru, {lap['berubah']} berubah, {lap['sama']} sama, "
                    f"{lap['dihapus']} dihapus), "
                    f"{lap['total_bytes']} byte, commit {lap['commit'][:12]}"
                )
                if lap["dry_run"]:
                    for d in lap["diff"]:
                        if d["keadaan"] != "sama":
                            print(f"  {d['keadaan']}: {d['skill']}/{d['file']}")
        return 0
    except SyncError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
