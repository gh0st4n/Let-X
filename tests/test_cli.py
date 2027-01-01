import contextlib
import io
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import letx
from letx.src import cmd
from letx.src.cli import run_cli
from letx.src.config import ConfigError, load_config
from letx.src.errors import BackendError, CommandError
from letx.src.repositories import (
    KIND_BINARY,
    KIND_SOURCE,
    ORIGIN_OFFICIAL,
    ORIGIN_VUR,
    PackageRecord,
    SyncFailure,
    SyncReport,
)


class CliTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.home = Path(self._temp.name)
        self.env_patch = patch.dict(os.environ, {"HOME": str(self.home)})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def run_command(self, argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = run_cli(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_help_short_and_long(self):
        for flag in ("-h", "--help"):
            with self.subTest(flag=flag):
                code, out, err = self.run_command([flag])
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                self.assertIn("usage: letx", out)
                for option in (
                    "--get",
                    "--repo",
                    "--search",
                    "--Sync",
                    "--info",
                    "--list",
                    "--add-repo",
                    "--list-repo",
                    "--xbps-src",
                    "--version",
                ):
                    self.assertIn(option, out)

    def test_version_short_and_long(self):
        for flag in ("-v", "--version"):
            with self.subTest(flag=flag):
                code, out, err = self.run_command([flag])
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                self.assertEqual(out.strip(), f"Let-X {letx.__version__}")

    def test_no_arguments_prints_help(self):
        code, out, err = self.run_command([])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("usage: letx", out)

    def test_get_short_and_long_dispatch(self):
        downloaded = cmd.DownloadedPackage(
            package={"name": "dinit"},
            directory=self.home / "core" / "dinit",
        )
        for argv in (["-g", "dinit"], ["--get", "dinit"]):
            with self.subTest(argv=argv):
                with (
                    patch("letx.src.cli.ensure_dirs"),
                    patch(
                        "letx.src.cli.cmd.get_package", return_value=downloaded
                    ) as get_package,
                ):
                    code, out, err = self.run_command(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                get_package.assert_called_once_with("dinit")
                self.assertIn("Getting package 'dinit'", out)
                self.assertIn("dinit", out)
                self.assertIn(str(downloaded.directory), out)

    def test_get_with_repo_selects_repository_and_shows_source(self):
        record = PackageRecord(
            name="obsidian",
            kind=KIND_SOURCE,
            origin="external",
            repository="osowoso",
            priority=1,
        )
        downloaded = cmd.DownloadedPackage(
            package={"name": "obsidian"},
            directory=self.home / "add-pkgs" / "osowoso" / "obsidian",
            record=record,
        )
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch(
                "letx.src.cli.cmd.get_package", return_value=downloaded
            ) as get_package,
        ):
            code, out, err = self.run_command(
                ["-g", "obsidian", "-r", "osowoso"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        get_package.assert_called_once_with("obsidian", repository="osowoso")
        self.assertIn("from repository 'osowoso'", out)
        self.assertIn("external", out)

    def test_search_short_and_long_dispatch(self):
        results = [
            {
                "name": "dinit",
                "category": "core",
                "description": "Service manager",
            }
        ]
        for argv in (["-s", "dinit"], ["--search", "dinit"]):
            with self.subTest(argv=argv):
                with (
                    patch("letx.src.cli.ensure_dirs"),
                    patch(
                        "letx.src.cli.cmd.search_packages", return_value=results
                    ) as search_packages,
                ):
                    code, out, err = self.run_command(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                search_packages.assert_called_once_with("dinit")
                self.assertIn("Found 1 package(s)", out)
                self.assertIn("dinit", out)

    def test_search_no_results_keeps_success_code(self):
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch("letx.src.cli.cmd.search_packages", return_value=[]),
        ):
            code, out, err = self.run_command(["-s", "nothing"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("No packages match 'nothing'", out)

    def test_sync_short_and_long_dispatch(self):
        for argv in (["-Sy"], ["--Sync"]):
            with self.subTest(argv=argv):
                with (
                    patch("letx.src.cli.ensure_dirs"),
                    patch(
                        "letx.src.cli.cmd.sync_database",
                        return_value=("packages.json", "search.json"),
                    ) as sync_database,
                ):
                    code, out, err = self.run_command(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                sync_database.assert_called_once_with()
                self.assertIn("Database successfully updated", out)
                self.assertIn("packages.json", out)

    def test_info_short_and_long_dispatch(self):
        info = cmd.PackageInfo(
            package={
                "name": "calamares",
                "version": "3.4.2",
                "archs": ["x86_64"],
                "description": "Installer",
                "maintainer": "maintainer",
                "distributor": "distributor",
                "homepage": "https://example.com",
            },
            template={
                "revision": "3",
                "license": "GPL-3.0-or-later",
                "build_style": "cmake",
                "hostmakedepends": "cmake",
                "makedepends": "qt6",
                "depends": "qt6-declarative",
            },
            template_path=self.home / "template",
            downloaded=False,
        )
        for argv in (["-i", "calamares"], ["--info", "calamares"]):
            with self.subTest(argv=argv):
                with (
                    patch("letx.src.cli.ensure_dirs"),
                    patch(
                        "letx.src.cli.cmd.get_package_info", return_value=info
                    ) as get_info,
                ):
                    code, out, err = self.run_command(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                get_info.assert_called_once_with("calamares")
                self.assertIn("Name Package    : calamares", out)
                self.assertIn("Revision        : 3", out)

    def test_list_packages_and_selectors(self):
        packages = [
            {
                "name": "dinit",
                "category": "core",
                "description": "Service manager",
            }
        ]
        for argv in (["-l"], ["--list"]):
            with self.subTest(argv=argv):
                with (
                    patch("letx.src.cli.ensure_dirs"),
                    patch(
                        "letx.src.cli.cmd.list_packages", return_value=packages
                    ) as list_packages,
                ):
                    code, out, err = self.run_command(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                list_packages.assert_called_once_with(None)
                self.assertIn("dinit", out)

        with (
            patch("letx.src.cli.ensure_dirs"),
            patch(
                "letx.src.cli.cmd.list_packages", return_value=packages
            ) as list_packages,
        ):
            code, out, err = self.run_command(["-l", "core"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        list_packages.assert_called_once_with("core")
        self.assertIn("in 'core'", out)

    def test_list_repositories_selector(self):
        repositories = [
            cmd.RepositoryInfo(
                name="osowoso",
                kind="external",
                enabled=True,
                priority=1,
                url="https://example.com/repo",
            )
        ]
        for argv in (["-l", "repos"], ["--list", "repositories"]):
            with self.subTest(argv=argv):
                with (
                    patch("letx.src.cli.ensure_dirs"),
                    patch(
                        "letx.src.cli.cmd.list_repositories",
                        return_value=repositories,
                    ) as list_repositories,
                    patch("letx.src.cli.cmd.list_packages") as list_packages,
                ):
                    code, out, err = self.run_command(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                list_repositories.assert_called_once_with()
                list_packages.assert_not_called()
                self.assertIn("osowoso", out)
                self.assertIn("external", out)

    def test_xbps_src_forwards_supported_targets(self):
        cases = [
            (["-xs", "show", "mcpelauncher"], ("show", "mcpelauncher")),
            (["--xbps-src", "show", "mcpelauncher"], ("show", "mcpelauncher")),
            (["-xs", "chroot"], ("chroot",)),
            (["-xs", "pkg", "mcpelauncher", "-q"], ("pkg", "mcpelauncher", "-q")),
            (["-xs", "obsidian"], ("pkg", "obsidian")),
            (["-xs", "blocaled"], ("pkg", "blocaled")),
        ]
        for argv, expected in cases:
            with self.subTest(argv=argv):
                with (
                    patch("letx.src.cli.ensure_dirs") as ensure_dirs,
                    patch(
                        "letx.src.cli.cmd.forward_xbps_src", return_value=0
                    ) as forward,
                ):
                    code, out, err = self.run_command(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                forward.assert_called_once_with(expected)
                ensure_dirs.assert_not_called()

    def test_xbps_src_preserves_spaces_and_special_characters(self):
        special = "pkg name;$(touch /tmp/letx-should-not-run)'\""
        with patch(
            "letx.src.cli.cmd.forward_xbps_src", return_value=0
        ) as forward:
            code, out, err = self.run_command(["-xs", "show", special])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        forward.assert_called_once_with(("show", special))

    def test_xbps_src_pkg_prints_built_binary_path(self):
        binary = Path("/tmp/hostdir/binpkgs/dev/obsidian-1.15.1_1.x86_64.xbps")
        with (
            patch("letx.src.cli.cmd.forward_xbps_src", return_value=0),
            patch("letx.src.cli.cmd.built_package", return_value=binary) as built,
        ):
            code, out, err = self.run_command(["-xs", "pkg", "obsidian"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        built.assert_called_once_with(("pkg", "obsidian"))
        self.assertIn(
            f"✔ Binary package 'obsidian' created at: {binary}", out
        )

    def test_xbps_src_nonzero_exit_code_is_forwarded(self):
        with patch("letx.src.cli.cmd.forward_xbps_src", return_value=7):
            code, out, err = self.run_command(["-xs", "show", "foo"])
        self.assertEqual(code, 7)
        self.assertIn("failed with exit code 7", err)

    def test_missing_and_invalid_arguments(self):
        cases = [
            ["-g"],
            ["--get"],
            ["-g", ""],
            ["-g", "../escape"],
            ["-g", "two words"],
            ["-s"],
            ["-s", ""],
            ["-l", ""],
            ["-l", "../escape"],
            ["--unknown"],
            ["unexpected"],
            ["-xs"],
            ["-xs", "show"],
            ["-xs", "bad/name"],
            ["-xs", "-q", "show", "foo"],
            ["-xs", "show", ""],
            ["-xs", "show", "bad\x00arg"],
            ["-r", "vur"],
            ["-g", "dinit", "-r"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                code, out, err = self.run_command(argv)
                self.assertEqual(code, 2)
                self.assertIn("error", err.lower())

    def test_conflicting_actions_are_rejected(self):
        cases = [
            ["-g", "foo", "-s", "bar"],
            ["-Sy", "-i", "foo"],
            ["-l", "core", "--get", "foo"],
            ["-i", "foo", "-l"],
            ["-Sy", "-xs", "show", "foo"],
            ["-lr", "-Sy"],
            ["-dr", "https://github.com/a/b", "-g", "foo"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                code, out, err = self.run_command(argv)
                self.assertEqual(code, 2)
                self.assertIn("only one action", err)

    def test_sync_report_shows_sources_and_failure_exit_code(self):
        report = SyncReport(
            updated=("vur", "void_repo"),
            failed=(SyncFailure("external:one", "offline"),),
        )
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch("letx.src.cli.cmd.sync_database", return_value=report),
        ):
            code, out, err = self.run_command(["-Sy"])
        self.assertEqual(code, 1)
        self.assertIn("✔ vur", out)
        self.assertIn("✔ void_repo", out)
        self.assertNotIn("successfully updated", out)
        self.assertIn("Failed to update external:one: offline", err)

        success = SyncReport(updated=("vur",))
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch("letx.src.cli.cmd.sync_database", return_value=success),
        ):
            code, out, err = self.run_command(["--Sync"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("Database successfully updated", out)

    def test_search_output_shows_type_origin_and_alternatives(self):
        binary = PackageRecord(
            name="shared",
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
            repository="void_repo",
            priority=1,
            description="Binary package",
        )
        source = PackageRecord(
            name="shared",
            kind=KIND_SOURCE,
            origin=ORIGIN_VUR,
            repository="vur",
            priority=2,
            description="Source template",
            category="core",
            alternatives=("external:one",),
        )
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch(
                "letx.src.cli.cmd.search_packages", return_value=[binary, source]
            ),
        ):
            code, out, err = self.run_command(["-s", "shared"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("TYPE", out)
        self.assertIn("ORIGIN", out)
        self.assertIn("binary", out)
        self.assertIn("source", out)
        self.assertIn("official", out)
        self.assertIn("vur (+external:one)", out)

    def test_info_output_shows_source_type_origin_and_binary_availability(self):
        record = PackageRecord(
            name="calamares",
            kind=KIND_SOURCE,
            origin=ORIGIN_VUR,
            repository="vur",
            priority=2,
            alternatives=("external:one",),
        )
        info = cmd.PackageInfo(
            package={
                "name": "calamares",
                "version": "3.4.2",
                "archs": ["x86_64"],
                "description": "Installer",
                "maintainer": "maintainer",
                "distributor": "distributor",
                "homepage": "https://example.com",
            },
            template={
                "revision": "3",
                "license": "GPL-3.0-or-later",
                "build_style": "cmake",
                "hostmakedepends": "cmake",
                "makedepends": "qt6",
                "depends": "qt6-declarative",
            },
            template_path=self.home / "template",
            downloaded=False,
            record=record,
            alternatives=record.alternatives,
            binary_available=True,
        )
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch("letx.src.cli.cmd.get_package_info", return_value=info),
        ):
            code, out, err = self.run_command(["-i", "calamares"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("Type            : source", out)
        self.assertIn("Origin          : vur", out)
        self.assertIn("Also available  : external:one", out)
        self.assertIn("Binary package  : yes", out)

    def test_runtime_error_uses_exit_code_one(self):
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch(
                "letx.src.cli.cmd.search_packages",
                side_effect=CommandError("Database 'packages.json' not found."),
            ),
        ):
            code, out, err = self.run_command(["-s", "dinit"])
        self.assertEqual(code, 1)
        self.assertIn("[ERROR] Database 'packages.json' not found.", err)

    def test_config_error_uses_exit_code_one(self):
        error = ConfigError("vur.enabled", "must be a boolean", "fix the value")
        with patch("letx.src.cli.ensure_dirs", side_effect=error):
            code, out, err = self.run_command(["-s", "dinit"])
        self.assertEqual(code, 1)
        self.assertIn("Configuration error", err)

    def test_backend_error_uses_exit_code_three(self):
        with patch(
            "letx.src.cli.cmd.forward_xbps_src",
            side_effect=BackendError("xbps-src backend is disabled"),
        ):
            code, out, err = self.run_command(["-xs", "show", "foo"])
        self.assertEqual(code, 3)
        self.assertIn("[ERROR] xbps-src backend is disabled", err)

    def test_backend_unavailable_config_cases(self):
        base = load_config(self.home / "missing.conf")
        disabled = replace(
            base, xbps_src=replace(base.xbps_src, enabled=False)
        )
        with (
            patch("letx.src.cmd.load_config", return_value=disabled),
            patch("letx.src.backend.subprocess.run") as subprocess_run,
        ):
            code, out, err = self.run_command(["-xs", "show", "foo"])
        self.assertEqual(code, 3)
        self.assertIn("disabled", err)
        subprocess_run.assert_not_called()

        missing_path = replace(
            base,
            xbps_src=replace(
                base.xbps_src,
                enabled=True,
                path=self.home / "missing-backend",
            ),
        )
        with (
            patch("letx.src.cmd.load_config", return_value=missing_path),
            patch("letx.src.backend.subprocess.run") as subprocess_run,
        ):
            code, out, err = self.run_command(["-xs", "show", "foo"])
        self.assertEqual(code, 3)
        self.assertIn("does not exist", err)
        subprocess_run.assert_not_called()

    def test_keyboard_interrupt_uses_exit_code_130(self):
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch(
                "letx.src.cli.cmd.search_packages",
                side_effect=KeyboardInterrupt,
            ),
        ):
            code, out, err = self.run_command(["-s", "dinit"])
        self.assertEqual(code, 130)
        self.assertIn("Interrupted", err)

    def test_legacy_subcommands_are_rejected(self):
        for argv in (
            ["get", "dinit"],
            ["search", "browser"],
            ["update"],
            ["update", "dinit"],
            ["info", "calamares"],
        ):
            with self.subTest(argv=argv):
                code, out, err = self.run_command(argv)
                self.assertEqual(code, 2)
                self.assertIn("error", err.lower())

    def test_add_and_list_repositories(self):
        added = cmd.RepositoryInfo(
            name="newrepo",
            kind="external",
            enabled=True,
            priority=2,
            url="https://github.com/owner/newrepo",
        )
        with (
            patch("letx.src.cli.ensure_dirs"),
            patch(
                "letx.src.cli.cmd.add_repository", return_value=added
            ) as add_repository,
        ):
            code, out, err = self.run_command(
                ["-dr", "https://github.com/owner/newrepo"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        add_repository.assert_called_once_with(
            "https://github.com/owner/newrepo"
        )
        self.assertIn("Repository 'newrepo' added", out)
        self.assertIn("priority 2", out)

        for flag in ("-lr", "--list-repo"):
            with self.subTest(flag=flag):
                with (
                    patch("letx.src.cli.ensure_dirs"),
                    patch(
                        "letx.src.cli.cmd.list_repositories",
                        return_value=[added],
                    ) as list_repositories,
                ):
                    code, out, err = self.run_command([flag])
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                list_repositories.assert_called_once_with()
                self.assertIn("newrepo", out)


if __name__ == "__main__":
    unittest.main()
