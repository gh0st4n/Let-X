import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from letx.src import backend, cmd
from letx.src.errors import CommandError, UsageError
from letx.src.repositories import (
    KIND_BINARY,
    KIND_SOURCE,
    ORIGIN_OFFICIAL,
    ORIGIN_VUR,
    PackageRecord,
)


def make_config(tmp: Path):
    return SimpleNamespace(
        categories=("core", "extra", "multilib"),
        paths=SimpleNamespace(
            template_dir=tmp / "templates",
            external_dir=tmp / "external",
        ),
    )


def record(
    name,
    *,
    kind=KIND_SOURCE,
    origin=ORIGIN_VUR,
    repository="vur",
    path=None,
    description="",
    category=None,
    metadata=None,
):
    return PackageRecord(
        name=name,
        kind=kind,
        origin=origin,
        repository=repository,
        priority=1,
        version="1.0",
        description=description,
        category=category,
        path=path,
        metadata=metadata or {},
    )


class CommandTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.tmp = Path(self._temp.name)
        self.config = make_config(self.tmp)
        self.config_patch = patch(
            "letx.src.cmd.load_config", return_value=self.config
        )
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)

    def test_search_packages_delegates_to_manager(self):
        expected = [record("dinit", description="Service manager")]
        manager = MagicMock()
        manager.search.return_value = expected
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            results = cmd.search_packages("dinit")
        self.assertEqual(results, expected)
        manager.search.assert_called_once_with("dinit")

    def test_search_packages_empty_result(self):
        manager = MagicMock()
        manager.search.return_value = []
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            results = cmd.search_packages("nonexistent")
        self.assertEqual(results, [])

    def test_list_packages_all_and_category(self):
        all_records = [record("dinit"), record("brave", category="extra")]
        core_records = [record("dinit", category="core")]
        manager = MagicMock()
        manager.list_packages.side_effect = [all_records, core_records]
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            all_packages = cmd.list_packages(None)
            core_packages = cmd.list_packages("core")

        self.assertEqual(all_packages, all_records)
        self.assertEqual(core_packages, core_records)
        self.assertEqual(
            manager.list_packages.call_args_list,
            [unittest.mock.call(None), unittest.mock.call("core")],
        )

    def test_list_packages_unknown_category(self):
        manager = MagicMock()
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            with self.assertRaises(UsageError) as context:
                cmd.list_packages("unknown")
        self.assertEqual(context.exception.exit_code, 2)
        self.assertIn("unknown list category", str(context.exception))
        manager.list_packages.assert_not_called()

    def test_list_repositories_orders_external_by_priority(self):
        config = SimpleNamespace(
            vur=SimpleNamespace(enabled=True, base_url="https://vur.example"),
            void_repo=SimpleNamespace(enabled=True, url="https://void.example"),
            external_repositories=(
                SimpleNamespace(
                    name="second",
                    url="https://two.example",
                    enabled=True,
                    priority=2,
                ),
                SimpleNamespace(
                    name="first",
                    url="https://one.example",
                    enabled=False,
                    priority=1,
                ),
            ),
        )
        with patch("letx.src.cmd.load_config", return_value=config):
            repositories = cmd.list_repositories()

        self.assertEqual(
            [repo.name for repo in repositories],
            ["vur", "void_repo", "first", "second"],
        )
        self.assertEqual(repositories[2].priority, 1)
        self.assertFalse(repositories[2].enabled)
        self.assertEqual(repositories[3].kind, "external")

    def test_forward_xbps_src_materializes_local_template(self):
        backend_dir = self.tmp / "backend"
        (backend_dir / "srcpkgs").mkdir(parents=True)
        local_dir = self.tmp / "templates" / "core" / "obsidian"
        local_dir.mkdir(parents=True)
        (local_dir / "template").write_text("pkgname=obsidian\n", encoding="utf-8")
        source = record(
            "obsidian", path="core/obsidian", origin=ORIGIN_VUR, repository="vur"
        )
        manager = MagicMock()
        manager.find_source.return_value = source
        config = SimpleNamespace(path=self.tmp / "letx.conf", paths=self.config.paths)
        location = backend.BackendLocation(
            directory=backend_dir, executable=backend_dir / "xbps-src"
        )
        with (
            patch("letx.src.cmd.load_config", return_value=config),
            patch(
                "letx.src.cmd.backend.validate_backend", return_value=location
            ),
            patch(
                "letx.src.cmd.backend.materialize_template"
            ) as materialize,
            patch("letx.src.cmd.backend.run_xbps_src", return_value=0) as run,
            patch("letx.src.cmd.RepositoryManager", return_value=manager),
        ):
            code = cmd.forward_xbps_src(("pkg", "obsidian"))
        self.assertEqual(code, 0)
        materialize.assert_called_once_with(
            config,
            package_name="obsidian",
            source_dir=local_dir.resolve(),
            origin="vur",
        )
        run.assert_called_once_with(config, ("pkg", "obsidian"))

    def test_built_package_finds_pkg_artifact(self):
        expected = Path("/tmp/obsidian.xbps")
        with (
            patch("letx.src.cmd.load_config", return_value=self.config),
            patch(
                "letx.src.cmd.backend.find_built_package",
                return_value=expected,
            ) as find_built,
        ):
            result = cmd.built_package(("pkg", "obsidian"))
        self.assertEqual(result, expected)
        find_built.assert_called_once_with(self.config, "obsidian")
        self.assertIsNone(cmd.built_package(("show", "obsidian")))
        self.assertIsNone(cmd.built_package(("pkg",)))

    def test_forward_xbps_src_skips_materialization_when_template_exists(self):
        backend_dir = self.tmp / "backend"
        (backend_dir / "srcpkgs" / "obsidian").mkdir(parents=True)
        (backend_dir / "srcpkgs" / "obsidian" / "template").write_text(
            "pkgname=obsidian\n", encoding="utf-8"
        )
        config = SimpleNamespace(path=self.tmp / "letx.conf", paths=self.config.paths)
        location = backend.BackendLocation(
            directory=backend_dir, executable=backend_dir / "xbps-src"
        )
        with (
            patch("letx.src.cmd.load_config", return_value=config),
            patch(
                "letx.src.cmd.backend.validate_backend", return_value=location
            ),
            patch(
                "letx.src.cmd.backend.materialize_template"
            ) as materialize,
            patch("letx.src.cmd.backend.run_xbps_src", return_value=0),
            patch("letx.src.cmd.RepositoryManager") as manager,
        ):
            cmd.forward_xbps_src(("pkg", "obsidian"))
        materialize.assert_not_called()
        manager.assert_not_called()

    def test_update_package_missing_source_mentions_binary_availability(self):
        manager = MagicMock()
        manager.find_source.return_value = None
        manager.find_binary.return_value = record(
            "onlybin",
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
            repository="void_repo",
        )
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            with self.assertRaises(CommandError) as context:
                cmd.update_package("onlybin")
        self.assertIn("binary package", str(context.exception))

    def test_update_package_unknown_raises(self):
        manager = MagicMock()
        manager.find_source.return_value = None
        manager.find_binary.return_value = None
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            with self.assertRaises(CommandError) as context:
                cmd.update_package("missing")
        self.assertEqual(context.exception.exit_code, 1)
        self.assertIn("not found", str(context.exception))

    def test_update_package_retrieves_vur_source(self):
        source = record("dinit", path="core/dinit")
        expected_dir = (self.tmp / "templates" / "core" / "dinit").resolve()
        manager = MagicMock()
        manager.find_source.return_value = source
        manager.retrieve.side_effect = lambda rec, directory: directory
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            downloaded = cmd.update_package("dinit")
        self.assertEqual(downloaded.directory, expected_dir)
        self.assertEqual(downloaded.package["name"], "dinit")
        manager.retrieve.assert_called_once_with(source, expected_dir)

    def test_update_package_selects_requested_repository(self):
        source = record(
            "obsidian",
            origin="external",
            repository="osowoso",
            path="srcpkgs/obsidian",
            metadata={"template_file": "template"},
        )
        config = SimpleNamespace(
            vur=SimpleNamespace(enabled=True),
            external_repositories=(
                SimpleNamespace(
                    name="osowoso", enabled=True, priority=1
                ),
            ),
            paths=self.config.paths,
        )
        manager = MagicMock()
        manager.find_source.side_effect = [source]
        manager.retrieve.side_effect = lambda rec, directory: directory
        with (
            patch("letx.src.cmd.load_config", return_value=config),
            patch("letx.src.cmd.RepositoryManager", return_value=manager),
        ):
            downloaded = cmd.get_package("obsidian", repository="osowoso")
        self.assertEqual(downloaded.directory, (self.tmp / "external" / "osowoso" / "obsidian").resolve())
        self.assertEqual(downloaded.record, source)
        manager.find_source.assert_called_once_with(
            "obsidian", repository="osowoso"
        )

    def test_update_package_rejects_unknown_repository(self):
        config = SimpleNamespace(
            vur=SimpleNamespace(enabled=True),
            external_repositories=(),
            paths=self.config.paths,
        )
        with (
            patch("letx.src.cmd.load_config", return_value=config),
            patch("letx.src.cmd.RepositoryManager"),
        ):
            with self.assertRaises(UsageError) as context:
                cmd.get_package("obsidian", repository="missing")
        self.assertIn("unknown or disabled repository", str(context.exception))

    def test_add_repository_appends_external_repository(self):
        config_file = self.tmp / "letx.conf"
        config_file.write_text(
            "[main]\nschema_version = 1\n",
            encoding="utf-8",
        )
        config = SimpleNamespace(path=config_file)
        added = SimpleNamespace(
            name="newrepo",
            url="https://github.com/owner/newrepo",
            enabled=True,
            priority=2,
        )
        with (
            patch("letx.src.cmd.load_config", return_value=config),
            patch(
                "letx.src.cmd.append_external_repository",
                return_value=added,
            ) as append,
        ):
            info = cmd.add_repository(
                "https://github.com/owner/newrepo"
            )
        self.assertEqual(info.name, "newrepo")
        self.assertEqual(info.kind, "external")
        self.assertEqual(info.priority, 2)
        append.assert_called_once_with(
            "newrepo",
            "https://github.com/owner/newrepo",
            config_path=config_file,
        )

    def test_add_repository_invalid_spec_is_usage_error(self):
        config = SimpleNamespace(path=self.tmp / "letx.conf")
        with patch("letx.src.cmd.load_config", return_value=config):
            with self.assertRaises(UsageError):
                cmd.add_repository("https://example.com/not-github")

    def test_update_package_retrieves_external_source(self):
        source = record(
            "Bottles",
            origin="external",
            repository="osowoso",
            path="srcpkgs/Bottles",
            metadata={"template_file": "template"},
        )
        expected_dir = (self.tmp / "external" / "osowoso" / "Bottles").resolve()
        manager = MagicMock()
        manager.find_source.return_value = source
        manager.retrieve.side_effect = lambda rec, directory: directory
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            downloaded = cmd.update_package("Bottles")
        self.assertEqual(downloaded.directory, expected_dir)
        manager.retrieve.assert_called_once_with(source, expected_dir)

    def test_get_package_info_reports_source_and_binary_availability(self):
        source = record(
            "calamares",
            path="core/calamares",
            description="Installer",
            metadata={"archs": ["x86_64"], "maintainer": "M", "homepage": "https://x"},
        )
        binary = record(
            "calamares",
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
            repository="void_repo",
        )
        template_dir = self.tmp / "templates" / "core" / "calamares"
        template_dir.mkdir(parents=True)
        (template_dir / "template").write_text(
            "pkgname=calamares\nversion=3.4.2\nrevision=3\n"
            'license="GPL-3.0"\nbuild_style=cmake\n',
            encoding="utf-8",
        )
        manager = MagicMock()
        manager.exact_matches.return_value = [binary, source]
        manager.find_source.return_value = source
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            info = cmd.get_package_info("calamares")

        self.assertEqual(info.record, source)
        self.assertTrue(info.binary_available)
        self.assertFalse(info.downloaded)
        self.assertEqual(info.template["revision"], "3")
        self.assertEqual(info.package["name"], "calamares")
        self.assertEqual(info.template_path, template_dir / "template")

    def test_get_package_info_binary_only(self):
        binary = record(
            "onlybin",
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
            repository="void_repo",
            metadata={
                "license": "MIT",
                "maintainer": "Maintainer",
                "homepage": "https://example.test",
                "architecture": "x86_64",
                "run_depends": ["glibc>=0"],
            },
        )
        manager = MagicMock()
        manager.exact_matches.return_value = [binary]
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            info = cmd.get_package_info("onlybin")

        self.assertEqual(info.record, binary)
        self.assertTrue(info.binary_available)
        self.assertFalse(info.downloaded)
        self.assertIsNone(info.template_path)
        self.assertEqual(info.template["license"], "MIT")
        self.assertEqual(info.package["description"], "")

    def test_get_package_info_missing_raises(self):
        manager = MagicMock()
        manager.exact_matches.return_value = []
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            with self.assertRaises(CommandError):
                cmd.get_package_info("missing")

    def test_get_package_info_downloads_missing_template(self):
        source = record("dinit", path="core/dinit")
        template_dir = self.tmp / "templates" / "core" / "dinit"
        manager = MagicMock()
        manager.exact_matches.return_value = [source]

        def retrieve(rec, directory):
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "template").write_text(
                "pkgname=dinit\nversion=0.22.1\nrevision=1\n",
                encoding="utf-8",
            )
            return directory

        manager.retrieve.side_effect = retrieve
        with patch("letx.src.cmd.RepositoryManager", return_value=manager):
            info = cmd.get_package_info("dinit")
        self.assertTrue(info.downloaded)
        self.assertEqual(info.template["version"], "0.22.1")
        manager.retrieve.assert_called_once()
        self.assertEqual(
            manager.retrieve.call_args.args[1], template_dir.resolve()
        )


if __name__ == "__main__":
    unittest.main()
