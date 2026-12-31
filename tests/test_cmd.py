import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from letx.src import cmd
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
