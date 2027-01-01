import importlib.util
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import letx
from letx.src import backend_store
from letx.src.config import load_config

ROOT = Path(__file__).resolve().parents[1]


def make_backend(root: Path) -> Path:
    backend = root / "backend"
    backend.mkdir()
    executable = backend / "xbps-src"
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o755)
    (backend / "COPYING").write_text("license\n", encoding="utf-8")

    common = backend / "common"
    (common / "scripts").mkdir(parents=True)
    (common / "shlibs").mkdir()
    (common / "repo-keys").mkdir()
    (common / "options.description").write_text("", encoding="utf-8")
    (common / "scripts" / "parse-py-metadata.py").write_text(
        "", encoding="utf-8"
    )
    (common / "xbps-src").write_text("", encoding="utf-8")
    (common / "link-to-copying").symlink_to("../COPYING")

    etc = backend / "etc"
    (etc / "xbps.d").mkdir(parents=True)
    (etc / "defaults.conf").write_text("", encoding="utf-8")
    (etc / "defaults.virtual").write_text("", encoding="utf-8")

    srcpkgs = backend / "srcpkgs"
    for name in ("base-chroot", "base-files", "xbps-triggers"):
        package = srcpkgs / name
        package.mkdir(parents=True)
        (package / "template").write_text(f"pkgname={name}\n", encoding="utf-8")

    # Runtime and materialized files must not go into the system payload.
    (backend / "masterdir-x86_64").mkdir()
    (backend / "masterdir-x86_64" / "junk").write_text("", encoding="utf-8")
    (backend / "hostdir").mkdir()
    (backend / "hostdir" / "junk").write_text("", encoding="utf-8")
    (backend / ".xbps-checkvers-0.58.plist").write_text("", encoding="utf-8")
    extra = srcpkgs / "obsidian"
    extra.mkdir()
    (extra / "template").write_text("pkgname=obsidian\n", encoding="utf-8")
    cache = common / "__pycache__"
    cache.mkdir()
    (cache / "x.pyc").write_bytes(b"")
    return backend


class BackendDistributionTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.tmp = Path(self._temp.name)

    def test_repository_backend_has_required_components(self):
        backend = ROOT / "letx" / "backend"
        self.assertEqual(backend_store.validate_backend_source(backend), [])

    def test_install_system_backend_copies_only_static_payload(self):
        source = make_backend(self.tmp)
        destdir = self.tmp / "dest"
        dest = backend_store.install_system_backend(source, destdir, "9.9.9")

        self.assertEqual(dest, destdir / "usr" / "share" / "letx" / "backend")
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o755)
        self.assertTrue((dest / "xbps-src").is_file())
        self.assertTrue(os.access(dest / "xbps-src", os.X_OK))
        self.assertEqual(
            (dest / ".letx-version").read_text(encoding="utf-8").strip(),
            "9.9.9",
        )
        self.assertTrue((dest / "common" / "link-to-copying").is_symlink())
        self.assertEqual(
            os.readlink(dest / "common" / "link-to-copying"),
            "../COPYING",
        )
        self.assertTrue((dest / "etc" / "defaults.conf").is_file())
        self.assertTrue((dest / "srcpkgs" / "base-files").is_dir())
        self.assertFalse((dest / "masterdir-x86_64").exists())
        self.assertFalse((dest / "hostdir").exists())
        self.assertFalse((dest / ".xbps-checkvers-0.58.plist").exists())
        self.assertFalse((dest / "srcpkgs" / "obsidian").exists())
        self.assertFalse((dest / "common" / "__pycache__").exists())

    def test_uninstall_system_backend_requires_marker(self):
        source = make_backend(self.tmp)
        destdir = self.tmp / "dest"
        dest = backend_store.install_system_backend(source, destdir, "9.9.9")

        self.assertTrue(backend_store.uninstall_system_backend(destdir))
        self.assertFalse(dest.exists())

        unmanaged = destdir / "usr" / "share" / "letx" / "backend"
        unmanaged.mkdir(parents=True)
        with self.assertRaises(ValueError):
            backend_store.uninstall_system_backend(destdir)
        self.assertTrue(unmanaged.is_dir())

    def test_auto_detect_prepares_user_backend_workspace(self):
        system = make_backend(self.tmp)
        home = self.tmp / "home"
        home.mkdir()
        config_path = home / "letx.conf"
        config_path.write_text(
            "[paths]\n"
            f'config_dir = "{(home / ".config" / "letx").as_posix()}"\n'
            f'database_dir = "{(home / ".config" / "letx" / "db").as_posix()}"\n'
            f'cache_dir = "{(home / ".cache" / "letx").as_posix()}"\n'
            f'template_dir = "{(home / ".config" / "letx").as_posix()}"\n'
            f'external_dir = "{(home / "add-pkgs").as_posix()}"\n'
            "[xbps_src]\n"
            'path = "AUTO-DETECT"\n',
            encoding="utf-8",
        )

        with (
            patch.dict(os.environ, {"HOME": str(home)}),
            patch(
                "letx.src.config._local_backend_candidates",
                return_value=[],
            ),
            patch(
                "letx.src.config.SYSTEM_BACKEND_DIRS",
                (system,),
            ),
        ):
            config = load_config(config_path)

        workspace = home / ".local" / "share" / "letx" / "backend"
        self.assertEqual(config.xbps_src.path, workspace)
        self.assertTrue((workspace / "xbps-src").is_file())
        self.assertTrue(os.access(workspace / "xbps-src", os.X_OK))
        self.assertTrue((workspace / "common" / "link-to-copying").is_symlink())
        self.assertFalse((workspace / "masterdir-x86_64").exists())

        # A refresh must keep runtime build state in the user workspace.
        masterdir = workspace / "masterdir-x86_64"
        masterdir.mkdir()
        (masterdir / "keep").write_text("keep", encoding="utf-8")
        (system / ".letx-version").write_text("2.0.1\n", encoding="utf-8")
        with (
            patch.dict(os.environ, {"HOME": str(home)}),
            patch(
                "letx.src.config._local_backend_candidates",
                return_value=[],
            ),
            patch(
                "letx.src.config.SYSTEM_BACKEND_DIRS",
                (system,),
            ),
        ):
            refreshed = load_config(config_path)
        self.assertEqual(refreshed.xbps_src.path, workspace)
        self.assertTrue((masterdir / "keep").is_file())
        self.assertEqual(
            (workspace / ".letx-version").read_text(encoding="utf-8").strip(),
            "2.0.1",
        )


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.tmp = Path(self._temp.name)

    def test_version_matches_pyproject(self):
        metadata = tomllib.loads(
            (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        )
        self.assertEqual(metadata["project"]["version"], letx.__version__)
        self.assertEqual(
            metadata["project"]["scripts"]["letx"], "letx.main:main"
        )

    @unittest.skipUnless(
        importlib.util.find_spec("build") is not None,
        "python3-build is not installed",
    )
    def test_wheel_contains_only_runtime_package(self):
        source = self.tmp / "source"
        source.mkdir()
        for name in ("pyproject.toml", "setup.py", "README.md"):
            shutil.copy2(ROOT / name, source / name)
        shutil.copytree(
            ROOT / "letx",
            source / "letx",
            ignore=shutil.ignore_patterns(
                "backend", "__pycache__", "*.pyc", "*.pyo"
            ),
        )
        outdir = self.tmp / "wheel"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "build",
                "--no-isolation",
                "--wheel",
                "--outdir",
                str(outdir),
                str(source),
            ],
            cwd=source,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        wheels = sorted(outdir.glob("*.whl"))
        self.assertEqual(len(wheels), 1)

        with zipfile.ZipFile(wheels[0]) as archive:
            names = set(archive.namelist())
            self.assertIn("letx/__init__.py", names)
            self.assertIn("letx/main.py", names)
            self.assertIn("letx/src/backend_store.py", names)
            self.assertFalse(
                any(
                    name.startswith("tests/")
                    or name.startswith("letx/backend/")
                    for name in names
                )
            )
            dist_info = next(
                name for name in names if name.endswith(".dist-info/entry_points.txt")
            )
            entry_points = archive.read(dist_info).decode("utf-8")
        self.assertIn("letx = letx.main:main", entry_points)


class SetupScriptTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.tmp = Path(self._temp.name)

    def test_setup_script_is_posix_shell_valid(self):
        result = subprocess.run(
            ["sh", "-n", str(ROOT / "setup.sh")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_local_setup_script_delegates_help(self):
        result = subprocess.run(
            ["sh", str(ROOT / "setup.sh"), "--help"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage: setup", result.stdout)

    @unittest.skipUnless(
        shutil.which("curl") is not None and shutil.which("sh") is not None,
        "curl and sh are required",
    )
    def test_piped_setup_downloads_archive_and_runs_installer(self):
        archive_root = self.tmp / "archive" / "Let-X-main"
        (archive_root / "letx" / "backend").mkdir(parents=True)
        (archive_root / "pyproject.toml").write_text(
            "[project]\nname = \"letx\"\n", encoding="utf-8"
        )
        (archive_root / "letx" / "backend" / "xbps-src").write_text(
            "#!/bin/sh\n", encoding="utf-8"
        )
        log_file = self.tmp / "fake-setup.log"
        fake_setup = archive_root / "setup"
        fake_setup.write_text(
            "#!/usr/bin/env python3\n"
            "import os, pathlib, sys\n"
            "pathlib.Path(os.environ['FAKE_SETUP_LOG']).write_text("
            "'called:' + ','.join(sys.argv[1:]) + '\\n', encoding='utf-8')\n",
            encoding="utf-8",
        )
        fake_setup.chmod(0o755)

        archive_path = self.tmp / "source.tar.gz"
        with tarfile.open(archive_path, "w:gz") as archive:
            archive.add(archive_root, arcname="Let-X-main")

        empty = self.tmp / "empty"
        empty.mkdir()
        env = os.environ.copy()
        env["LETX_ARCHIVE_URL"] = archive_path.as_uri()
        env["FAKE_SETUP_LOG"] = str(log_file)
        script = (ROOT / "setup.sh").read_text(encoding="utf-8")
        result = subprocess.run(
            ["sh"],
            input=script,
            cwd=empty,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Downloading Let-X source", result.stdout)
        self.assertEqual(
            log_file.read_text(encoding="utf-8").strip(),
            "called:",
        )


class GitIgnoreTests(unittest.TestCase):
    @unittest.skipUnless(
        (ROOT / ".git").exists() and shutil.which("git") is not None,
        "git repository is required",
    )
    def test_backend_runtime_is_ignored_and_static_payload_is_not(self):
        ignored = [
            "letx/backend/masterdir-x86_64/keep",
            "letx/backend/hostdir/keep",
            "letx/backend/.xbps-checkvers-0.58.plist",
            "letx/backend/srcpkgs/obsidian/template",
        ]
        tracked = [
            "letx/backend/xbps-src",
            "letx/backend/common/xbps-src",
            "letx/backend/etc/defaults.conf",
            "letx/backend/srcpkgs/base-files/template",
            "letx/backend/srcpkgs/xbps-triggers/template",
        ]
        for path in ignored:
            with self.subTest(path=path):
                result = subprocess.run(
                    ["git", "check-ignore", "-q", path],
                    cwd=ROOT,
                )
                self.assertEqual(result.returncode, 0, path)
        for path in tracked:
            with self.subTest(path=path):
                result = subprocess.run(
                    ["git", "check-ignore", "-q", path],
                    cwd=ROOT,
                )
                self.assertEqual(result.returncode, 1, path)


if __name__ == "__main__":
    unittest.main()
