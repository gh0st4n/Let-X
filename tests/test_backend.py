import dataclasses
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from letx.src.backend import (
    find_built_package,
    run_xbps_src,
    runtime_paths,
    validate_backend,
    validate_xbps_args,
)
from letx.src.config import load_config
from letx.src.errors import BackendError, UsageError


class BackendTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.tmp = Path(self._temp.name)
        self.backend_dir = self.tmp / "backend"
        self.backend_dir.mkdir()
        self.executable = self.backend_dir / "xbps-src"
        self.executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.executable.chmod(0o755)
        self.config_path = self.tmp / "config" / "letx.conf"
        self.config_path.parent.mkdir()

    def make_config(self, *, enabled=True):
        directories = {
            "config_dir": self.tmp / "config",
            "database_dir": self.tmp / "db",
            "cache_dir": self.tmp / "cache",
            "template_dir": self.tmp / "templates",
            "external_dir": self.tmp / "external",
        }
        lines = ["[paths]"]
        for key, value in directories.items():
            lines.append(f'{key} = "{value.as_posix()}"')
        lines.extend(
            [
                "[xbps_src]",
                f"enabled = {'true' if enabled else 'false'}",
                f'path = "{self.backend_dir.as_posix()}"',
                'command = "xbps-src"',
            ]
        )
        self.config_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return load_config(self.config_path)

    def test_validate_backend_returns_directory_and_executable(self):
        location = validate_backend(self.make_config())

        self.assertEqual(location.directory, self.backend_dir)
        self.assertEqual(location.executable, self.executable)

    def test_validate_xbps_args_preserves_special_characters(self):
        args = (
            "show",
            "pkg name",
            "$(touch /tmp/should-not-run)",
            "semi;colon",
            "quote'\"",
        )
        self.assertEqual(validate_xbps_args(args), args)

    def test_validate_xbps_args_rejects_invalid_values(self):
        cases = [
            (),
            ("",),
            ("show", ""),
            ("show", "bad\x00arg"),
            ("--help",),
            ("bad/name",),
            ("show",),
            ("pkg",),
        ]
        for args in cases:
            with self.subTest(args=args):
                with self.assertRaises(UsageError):
                    validate_xbps_args(args)

    def test_validate_xbps_args_accepts_targets_without_arguments(self):
        for target in ("chroot", "list", "consistency-check"):
            with self.subTest(target=target):
                self.assertEqual(validate_xbps_args((target,)), (target,))

    def test_validate_xbps_args_treats_package_as_pkg_operation(self):
        self.assertEqual(
            validate_xbps_args(("obsidian",)), ("pkg", "obsidian")
        )
        self.assertEqual(
            validate_xbps_args(("blocaled", "-q")),
            ("pkg", "blocaled", "-q"),
        )

    def test_run_uses_argument_list_without_shell(self):
        config = self.make_config()
        mock_run = MagicMock(return_value=MagicMock(returncode=0))
        args = (
            "show",
            "pkg name",
            "$(touch /tmp/should-not-run)",
            "semi;colon",
            "quote'\"",
        )

        with patch("letx.src.backend.subprocess.run", mock_run):
            code = run_xbps_src(config, args)

        self.assertEqual(code, 0)
        mock_run.assert_called_once()
        command = mock_run.call_args.args[0]
        kwargs = mock_run.call_args.kwargs
        self.assertIsInstance(command, list)
        hostdir = self.config_path.parent / "hostdir"
        masterdir = self.config_path.parent / "masterdir-x86_64"
        self.assertEqual(
            command,
            [
                str(self.executable),
                "-m",
                str(masterdir),
                "-H",
                str(hostdir),
                *args,
            ],
        )
        self.assertTrue(hostdir.is_dir())
        self.assertTrue(masterdir.is_dir())
        self.assertEqual(kwargs["cwd"], str(self.backend_dir))
        self.assertIs(kwargs["shell"], False)
        self.assertIs(kwargs["check"], False)

    def test_runtime_paths_are_under_config_directory(self):
        config = self.make_config()
        hostdir, masterdir = runtime_paths(config)
        self.assertEqual(hostdir, self.config_path.parent / "hostdir")
        self.assertEqual(masterdir, self.config_path.parent / "masterdir-x86_64")

    def test_find_built_package_returns_newest_exact_match(self):
        config = self.make_config()
        binpkgs = self.config_path.parent / "hostdir" / "binpkgs" / "dev"
        binpkgs.mkdir(parents=True)
        old = binpkgs / "obsidian-1.15.0_1.x86_64.xbps"
        new = binpkgs / "obsidian-1.15.1_1.x86_64.xbps"
        unrelated = binpkgs / "obsidian-helper-1.0_1.x86_64.xbps"
        for path in (old, new, unrelated):
            path.write_bytes(b"xbps")
        os.utime(old, (1000, 1000))
        os.utime(new, (2000, 2000))
        os.utime(unrelated, (3000, 3000))

        self.assertEqual(find_built_package(config, "obsidian"), new)
        self.assertIsNone(find_built_package(config, "missing"))

    def test_run_returns_subprocess_exit_code(self):
        config = self.make_config()
        runner = MagicMock(return_value=MagicMock(returncode=7))

        self.assertEqual(
            run_xbps_src(config, ("show", "foo"), runner=runner), 7
        )
        runner.return_value = MagicMock(returncode=-9)
        self.assertEqual(
            run_xbps_src(config, ("show", "foo"), runner=runner), 137
        )

    def test_disabled_backend_raises_backend_error(self):
        config = self.make_config(enabled=False)

        with patch("letx.src.backend.subprocess.run") as subprocess_run:
            with self.assertRaises(BackendError) as context:
                run_xbps_src(config, ("show", "foo"))
        self.assertEqual(context.exception.exit_code, 3)
        self.assertIn("disabled", str(context.exception))
        subprocess_run.assert_not_called()

    def test_missing_executable_raises_backend_error(self):
        config = self.make_config()
        self.executable.unlink()

        with patch("letx.src.backend.subprocess.run") as subprocess_run:
            with self.assertRaises(BackendError) as context:
                run_xbps_src(config, ("show", "foo"))
        self.assertEqual(context.exception.exit_code, 3)
        self.assertIn("not found", str(context.exception))
        subprocess_run.assert_not_called()

    def test_non_executable_command_raises_backend_error(self):
        config = self.make_config()
        self.executable.chmod(0o644)

        with patch("letx.src.backend.subprocess.run") as subprocess_run:
            with self.assertRaises(BackendError) as context:
                run_xbps_src(config, ("show", "foo"))
        self.assertEqual(context.exception.exit_code, 3)
        self.assertIn("not executable", str(context.exception))
        subprocess_run.assert_not_called()

    def test_missing_backend_directory_raises_backend_error(self):
        config = self.make_config()
        broken = dataclasses.replace(
            config,
            xbps_src=dataclasses.replace(
                config.xbps_src, path=self.tmp / "missing-backend"
            ),
        )

        with self.assertRaises(BackendError) as context:
            validate_backend(broken)
        self.assertEqual(context.exception.exit_code, 3)
        self.assertIn("does not exist", str(context.exception))

    def test_subprocess_start_failure_raises_backend_error(self):
        config = self.make_config()
        runner = MagicMock(side_effect=OSError("cannot execute"))

        with self.assertRaises(BackendError) as context:
            run_xbps_src(config, ("show", "foo"), runner=runner)
        self.assertEqual(context.exception.exit_code, 3)
        self.assertIn("failed to start", str(context.exception))


if __name__ == "__main__":
    unittest.main()
