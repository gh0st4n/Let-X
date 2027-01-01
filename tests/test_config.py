import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import letx
from letx.src.config import (
    AUTO_DETECT,
    ConfigError,
    append_external_repository,
    default_config_path,
    default_config_toml,
    ensure_config,
    load_config,
    migrate_legacy_config,
    migrate_legacy_database,
    write_default_config,
)
from letx.src.utility import ensure_dirs


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.tmp = Path(self._temp.name)

    def write_config(self, text, name="letx.conf"):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_write_default_config_creates_valid_file(self):
        path = self.tmp / "config" / "letx.conf"
        result = write_default_config(path)

        self.assertEqual(result, path)
        self.assertTrue(path.is_file())
        self.assertEqual(path.read_text(encoding="utf-8"), default_config_toml())

        config = load_config(path)
        self.assertEqual(config.main.schema_version, 1)
        self.assertEqual(config.main.name, "Let-X")
        self.assertEqual(config.main.version, letx.__version__)
        self.assertEqual(
            [repo.name for repo in config.external_repositories],
            ["osowoso"],
        )

    def test_missing_config_returns_defaults_without_writing(self):
        path = self.tmp / "missing.conf"
        config = load_config(path)

        self.assertFalse(path.exists())
        self.assertEqual(config.path, path.resolve())
        self.assertEqual(config.main.schema_version, 1)
        self.assertEqual(
            config.paths.database_dir,
            Path("~/.config/letx/conf/db").expanduser().resolve(),
        )
        self.assertEqual(
            config.paths.cache_dir,
            Path("~/.cache/letx").expanduser().resolve(),
        )
        self.assertEqual(
            config.paths.external_dir,
            Path("~/.config/letx/add-pkgs").expanduser().resolve(),
        )

    def test_ensure_config_creates_default_without_overwriting_existing(self):
        missing = self.tmp / "new.conf"
        created = ensure_config(missing)
        self.assertTrue(missing.is_file())
        self.assertEqual(created.main.name, "Let-X")

        existing = self.write_config('[main]\nname = "Custom"\n', "existing.conf")
        before = existing.read_text(encoding="utf-8")
        loaded = ensure_config(existing)
        self.assertEqual(existing.read_text(encoding="utf-8"), before)
        self.assertEqual(loaded.main.name, "Custom")

        with self.assertRaises(ConfigError) as context:
            write_default_config(existing)
        self.assertIn("already exists", str(context.exception))
        self.assertEqual(existing.read_text(encoding="utf-8"), before)

    def test_relative_paths_resolve_against_config_directory(self):
        base = self.tmp / "etc" / "letx"
        base.mkdir(parents=True)
        (base / "backend").mkdir()
        path = base / "letx.conf"
        path.write_text(
            "[paths]\n"
            'config_dir = "."\n'
            'database_dir = "data/db"\n'
            'cache_dir = "cache"\n'
            'template_dir = "templates"\n'
            'external_dir = "external"\n'
            "[xbps_src]\n"
            "enabled = false\n"
            'path = "backend"\n',
            encoding="utf-8",
        )

        config = load_config(path)

        self.assertEqual(config.paths.config_dir, base.resolve())
        self.assertEqual(config.paths.database_dir, (base / "data/db").resolve())
        self.assertEqual(config.paths.cache_dir, (base / "cache").resolve())
        self.assertEqual(config.paths.template_dir, (base / "templates").resolve())
        self.assertEqual(config.paths.external_dir, (base / "external").resolve())
        self.assertEqual(config.xbps_src.path, (base / "backend").resolve())

    def test_home_path_is_expanded(self):
        path = self.write_config(
            "[paths]\n"
            'cache_dir = "~/custom-letx-cache"\n'
            "[xbps_src]\n"
            "enabled = false\n"
        )
        config = load_config(path)

        self.assertEqual(
            config.paths.cache_dir,
            (Path.home() / "custom-letx-cache").resolve(),
        )

    def test_auto_detect_resolves_backend(self):
        path = self.write_config('[xbps_src]\npath = "AUTO-DETECT"\n')
        config = load_config(path)

        self.assertIsNotNone(config.xbps_src.path)
        self.assertTrue(config.xbps_src.path.is_absolute())
        self.assertNotEqual(config.xbps_src.path, AUTO_DETECT)
        self.assertTrue((config.xbps_src.path / "xbps-src").is_file())

    def test_missing_explicit_backend_is_reported(self):
        path = self.write_config('[xbps_src]\npath = "missing-backend"\n')

        with self.assertRaises(ConfigError) as context:
            load_config(path)
        self.assertEqual(context.exception.field, "xbps_src.path")
        self.assertIn("does not exist", str(context.exception))

    def test_invalid_toml_reports_file_and_solution(self):
        path = self.write_config("[main\n")

        with self.assertRaises(ConfigError) as context:
            load_config(path)
        error = context.exception
        self.assertEqual(error.field, str(path.resolve()))
        self.assertIn("invalid TOML", error.message)
        self.assertIn("fix the TOML syntax", error.solution)

    def test_unknown_field_is_rejected(self):
        path = self.write_config("[vur]\nunknown_key = true\n")

        with self.assertRaises(ConfigError) as context:
            load_config(path)
        error = context.exception
        self.assertEqual(error.field, "vur.unknown_key")
        self.assertIn("unknown configuration field", error.message)
        self.assertIn("remove it", error.solution)

    def test_invalid_values_are_rejected_with_field_names(self):
        cases = [
            ('[vur]\nenabled = "yes"\n', "vur.enabled", "boolean"),
            ('[vur]\nbase_url = "ftp://example.com"\n', "vur.base_url", "http"),
            (
                '[vur]\nbase_url = "https://user:pass@example.com"\n',
                "vur.base_url",
                "credentials",
            ),
            (
                '[vur]\njson_files = ["../packages.json"]\n',
                "vur.json_files",
                "invalid JSON",
            ),
            (
                '[paths]\ndatabase_dir = 123\n',
                "paths.database_dir",
                "non-empty string",
            ),
            (
                '[categories]\nenabled = ["core", "core"]\n',
                "categories.enabled",
                "duplicate",
            ),
            (
                '[resolver]\npriority = ["vur", "unknown"]\n',
                "resolver.priority",
                "invalid source",
            ),
            (
                '[[external.repositories]]\nname = "one"\n'
                'url = "https://example.com/repo"\nenabled = true\n',
                "external.repositories[0].priority",
                "missing required field",
            ),
            (
                '[[external.repositories]]\nname = "one"\n'
                'url = "https://example.com/one"\nenabled = true\npriority = 1\n'
                '[[external.repositories]]\nname = "two"\n'
                'url = "https://example.com/two"\nenabled = true\npriority = 1\n',
                "external.repositories[1].priority",
                "duplicate repository priority",
            ),
        ]
        for content, field, message in cases:
            with self.subTest(field=field):
                path = self.write_config(content, f"invalid-{field}.conf")
                with self.assertRaises(ConfigError) as context:
                    load_config(path)
                self.assertEqual(context.exception.field, field)
                self.assertIn(message, str(context.exception))

    def test_unsupported_schema_version_is_rejected(self):
        path = self.write_config("[main]\nschema_version = 2\n")

        with self.assertRaises(ConfigError) as context:
            load_config(path)
        error = context.exception
        self.assertEqual(error.field, "main.schema_version")
        self.assertIn("unsupported schema version", error.message)
        self.assertIn("upgrade Let-X", error.solution)

    def test_legacy_database_is_copied_without_deleting_or_overwriting(self):
        home = self.tmp / "home"
        legacy = home / "db"
        target = home / "conf" / "db"
        legacy.mkdir(parents=True)
        target.mkdir(parents=True)
        (legacy / "packages.json").write_text('[{"name": "old"}]', encoding="utf-8")
        (legacy / "search.json").write_text("[]", encoding="utf-8")
        (target / "packages.json").write_text('[{"name": "new"}]', encoding="utf-8")
        path = self.write_config(
            "[paths]\n"
            f'config_dir = "{home.as_posix()}"\n'
            f'database_dir = "{target.as_posix()}"\n'
            f'cache_dir = "{(home / "cache").as_posix()}"\n'
            f'template_dir = "{home.as_posix()}"\n'
            f'external_dir = "{(home / "add-pkgs").as_posix()}"\n'
            "[xbps_src]\n"
            "enabled = false\n"
            f'path = "{home.as_posix()}"\n',
            "migration.conf",
        )
        config = load_config(path)

        copied = migrate_legacy_database(config)

        self.assertEqual([item.name for item in copied], ["search.json"])
        self.assertEqual(
            (target / "packages.json").read_text(encoding="utf-8"),
            '[{"name": "new"}]',
        )
        self.assertEqual((target / "search.json").read_text(encoding="utf-8"), "[]")
        self.assertTrue((legacy / "packages.json").is_file())
        self.assertTrue((legacy / "search.json").is_file())

    def test_ensure_dirs_uses_config_paths_and_migrates(self):
        home = self.tmp / "home"
        legacy = home / ".config" / "letx" / "db"
        legacy.mkdir(parents=True)
        (legacy / "packages.json").write_text("[]", encoding="utf-8")

        with patch.dict(os.environ, {"HOME": str(home)}):
            ensure_dirs()
            config_path = default_config_path()
            self.assertEqual(
                config_path,
                home / ".config" / "letx" / "conf" / "letx.conf",
            )
            self.assertTrue(config_path.is_file())
            config = load_config()
            self.assertTrue(config.paths.database_dir.is_dir())
            self.assertTrue(config.paths.cache_dir.is_dir())
            self.assertTrue(config.paths.external_dir.is_dir())
            for category in config.categories:
                self.assertTrue((config.paths.template_dir / category).is_dir())
            self.assertTrue(
                (config.paths.database_dir / "packages.json").is_file()
            )
            self.assertTrue((legacy / "packages.json").is_file())

    def test_legacy_config_is_moved_to_new_path(self):
        home = self.tmp / "home"
        legacy = home / ".config" / "letx" / "letx.conf"
        legacy.parent.mkdir(parents=True)
        legacy.write_text(
            '[main]\nname = "Custom"\n[xbps_src]\nenabled = false\n',
            encoding="utf-8",
        )
        with patch.dict(os.environ, {"HOME": str(home)}):
            migrated = migrate_legacy_config()
            self.assertEqual(
                migrated,
                home / ".config" / "letx" / "conf" / "letx.conf",
            )
            self.assertFalse(legacy.exists())
            config = load_config()
            self.assertEqual(config.main.name, "Custom")

    def test_append_external_repository_writes_valid_toml(self):
        path = self.tmp / "conf" / "letx.conf"
        write_default_config(path)
        config = load_config(path)
        added = append_external_repository(
            "newrepo",
            "https://github.com/owner/newrepo",
            config_path=path,
        )
        self.assertEqual(added.name, "newrepo")
        self.assertEqual(added.priority, 2)
        reloaded = load_config(path)
        names = [repo.name for repo in reloaded.external_repositories]
        self.assertIn("newrepo", names)
        with self.assertRaises(ConfigError):
            append_external_repository(
                "newrepo",
                "https://github.com/owner/other",
                config_path=path,
            )

    def test_example_config_matches_default_template(self):
        example = Path(__file__).resolve().parents[1] / "letx" / "letx.conf"
        self.assertEqual(example.read_text(encoding="utf-8"), default_config_toml())


if __name__ == "__main__":
    unittest.main()
