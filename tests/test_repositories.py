import gzip
import io
import json
import plistlib
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from letx.src import repositories
from letx.src.config import load_config
from letx.src.errors import CommandError, HttpStatusError, NetworkError
from letx.src.repositories import (
    KIND_BINARY,
    KIND_SOURCE,
    ORIGIN_EXTERNAL,
    ORIGIN_OFFICIAL,
    ORIGIN_VUR,
    ExternalGithubAdapter,
    PackageRecord,
    RepositoryAdapter,
    RepositoryDescriptor,
    RepositoryManager,
    RepositorySnapshot,
    VoidOfficialAdapter,
    VurAdapter,
    build_repository_adapters,
    parse_github_repository_url,
    parse_repodata,
)
from letx.src.utility import atomic_write_many, parse_template

try:
    from compression import zstd as _zstd
except ImportError:  # pragma: no cover - Python < 3.14
    _zstd = None


def make_repodata(index, compression="zstd"):
    plist_bytes = plistlib.dumps(index, fmt=plistlib.FMT_XML)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        info = tarfile.TarInfo("index.plist")
        info.size = len(plist_bytes)
        archive.addfile(info, io.BytesIO(plist_bytes))
    tar_bytes = buffer.getvalue()
    if compression == "zstd":
        if _zstd is None:
            raise unittest.SkipTest("compression.zstd is not available")
        return _zstd.compress(tar_bytes)
    if compression == "gzip":
        return gzip.compress(tar_bytes)
    return tar_bytes


def make_tar_without_index():
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        info = tarfile.TarInfo("other.txt")
        info.size = 2
        archive.addfile(info, io.BytesIO(b"hi"))
    return buffer.getvalue()


def package_record(
    name,
    *,
    kind=KIND_SOURCE,
    origin=ORIGIN_VUR,
    repository="vur",
    priority=1,
    description="",
    category=None,
    path=None,
    version="1.0",
    metadata=None,
):
    return PackageRecord(
        name=name,
        kind=kind,
        origin=origin,
        repository=repository,
        priority=priority,
        version=version,
        description=description,
        category=category,
        path=path,
        metadata=metadata or {},
    )


def descriptor(
    repo_id,
    *,
    name=None,
    kind=KIND_SOURCE,
    origin=ORIGIN_VUR,
    priority=1,
):
    return RepositoryDescriptor(
        id=repo_id,
        name=name or repo_id,
        kind=kind,
        origin=origin,
        adapter="test",
        url="https://example.test/repo",
        enabled=True,
        priority=priority,
    )


class FakeAdapter(RepositoryAdapter):
    def __init__(self, repo_descriptor, packages=(), *, files=None, fail=None):
        super().__init__(repo_descriptor)
        self.packages = tuple(packages)
        self.files = dict(files or {})
        self.fail = fail
        self.fetch_calls = 0
        self.retrieve_calls = 0

    def fetch(self):
        self.fetch_calls += 1
        if self.fail is not None:
            raise self.fail
        return RepositorySnapshot(packages=self.packages, files=self.files)

    def retrieve(self, record, dest_dir):
        self.retrieve_calls += 1
        destination = Path(dest_dir)
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "template").write_text(
            f"pkgname={record.name}\nversion={record.version}\n",
            encoding="utf-8",
        )
        return destination


class RepositoryTestBase(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.tmp = Path(self._temp.name)
        self.backend_dir = self.tmp / "backend"
        self.backend_dir.mkdir()

    def make_config(
        self,
        *,
        priority=("void_repo", "vur", "external"),
        externals=(),
        vur_enabled=True,
        void_enabled=True,
        categories=("core", "extra", "multilib"),
        architecture="x86_64",
    ):
        paths = {
            "config_dir": self.tmp / "config",
            "database_dir": self.tmp / "db",
            "cache_dir": self.tmp / "cache",
            "template_dir": self.tmp / "templates",
            "external_dir": self.tmp / "external",
        }
        lines = [
            "[main]",
            f'architecture = "{architecture}"',
            "[paths]",
        ]
        for key, value in paths.items():
            lines.append(f'{key} = "{value.as_posix()}"')
        lines.extend(
            [
                "[vur]",
                f"enabled = {'true' if vur_enabled else 'false'}",
                'base_url = "https://vur.example"',
                'api_url = "https://api.github.com/repos/test/vur/contents"',
                'json_files = ["packages.json", "search.json", "index.json", "categories.json"]',
                "[void_repo]",
                f"enabled = {'true' if void_enabled else 'false'}",
                'url = "https://void.example"',
                "[xbps_src]",
                "enabled = false",
                f'path = "{self.backend_dir.as_posix()}"',
                "[categories]",
                "enabled = [" + ", ".join(f'"{item}"' for item in categories) + "]",
            ]
        )
        for item in externals:
            lines.extend(
                [
                    "[[external.repositories]]",
                    f'name = "{item["name"]}"',
                    f'url = "{item["url"]}"',
                    f"enabled = {'true' if item.get('enabled', True) else 'false'}",
                    f"priority = {item['priority']}",
                ]
            )
        lines.extend(
            [
                "[resolver]",
                "enabled = true",
                "priority = [" + ", ".join(f'"{item}"' for item in priority) + "]",
                'dependencies = ["depends"]',
            ]
        )
        path = self.tmp / "config" / "letx.conf"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return load_config(path)


class RepodataTests(RepositoryTestBase):
    def test_parse_zstd_repodata(self):
        index = {
            "dinit": {
                "pkgver": "dinit-0.22.1_1",
                "short_desc": "Service manager",
                "architecture": "x86_64",
                "run_depends": ["glibc>=2.41_1"],
            }
        }
        parsed = parse_repodata(make_repodata(index, "zstd"))
        self.assertEqual(parsed, index)

    def test_parse_gzip_and_plain_repodata(self):
        index = {"foo": {"pkgver": "foo-1.0_1"}}
        self.assertEqual(parse_repodata(make_repodata(index, "gzip")), index)
        self.assertEqual(parse_repodata(make_repodata(index, "plain")), index)

    def test_parse_invalid_repodata_is_rejected(self):
        cases = [
            b"",
            b"not a tar archive",
            make_tar_without_index(),
            make_repodata({}),
        ]
        for data in cases:
            with self.subTest(data=data[:20]):
                with self.assertRaises(CommandError):
                    parse_repodata(data)

    def test_invalid_plist_is_rejected(self):
        tar_buffer = io.BytesIO()
        with tarfile.open(fileobj=tar_buffer, mode="w") as archive:
            content = b"not a plist"
            info = tarfile.TarInfo("index.plist")
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
        with self.assertRaises(CommandError):
            parse_repodata(tar_buffer.getvalue())

    def test_official_adapter_fetch_and_binary_semantics(self):
        config = self.make_config()
        repo = descriptor(
            "void_repo",
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
            priority=1,
        )
        adapter = VoidOfficialAdapter(config, repo)
        index = {
            "dinit": {
                "pkgver": "dinit-0.22.1_1",
                "short_desc": "Service manager",
                "architecture": "x86_64",
                "homepage": "https://davmac.org/projects/dinit/",
                "license": "Apache-2.0",
                "maintainer": "Maintainer",
                "run_depends": ["glibc>=2.41_1"],
                "filename-size": 10,
            }
        }
        with patch(
            "letx.src.repositories.fetch_bytes",
            return_value=make_repodata(index),
        ) as fetch:
            snapshot = adapter.fetch()

        self.assertEqual(
            fetch.call_args.args[0],
            "https://void.example/current/x86_64-repodata",
        )
        self.assertEqual(len(snapshot.packages), 1)
        record = snapshot.packages[0]
        self.assertEqual(record.name, "dinit")
        self.assertEqual(record.kind, KIND_BINARY)
        self.assertEqual(record.origin, ORIGIN_OFFICIAL)
        self.assertEqual(record.repository, "void_repo")
        self.assertEqual(record.version, "dinit-0.22.1_1")
        self.assertEqual(record.description, "Service manager")
        self.assertEqual(record.metadata["run_depends"], ["glibc>=2.41_1"])
        with self.assertRaises(CommandError) as context:
            adapter.retrieve(record, self.tmp / "out")
        self.assertIn("binary package", str(context.exception))

    def test_official_adapter_rejects_invalid_entry(self):
        config = self.make_config()
        repo = descriptor(
            "void_repo",
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
        )
        adapter = VoidOfficialAdapter(config, repo)
        for index in (
            {"../escape": {"pkgver": "bad"}},
            {"foo": "not-an-object"},
            {"foo": {"pkgver": 123}},
            {"foo": {"run_depends": "not-a-list"}},
        ):
            with self.subTest(index=index):
                with patch(
                    "letx.src.repositories.fetch_bytes",
                    return_value=make_repodata(index),
                ):
                    with self.assertRaises(CommandError):
                        adapter.fetch()


class VurAdapterTests(RepositoryTestBase):
    def make_adapter(self, **config_kwargs):
        config = self.make_config(**config_kwargs)
        repo = descriptor(
            "vur", kind=KIND_SOURCE, origin=ORIGIN_VUR, priority=2
        )
        return config, VurAdapter(config, repo)

    def vur_url_fetcher(self, packages):
        payloads = {
            "packages.json": packages,
            "search.json": [],
            "index.json": [],
            "categories.json": [],
        }

        def fake_fetch(url, **kwargs):
            filename = url.rsplit("/", 1)[-1]
            return json.dumps(payloads[filename])

        return fake_fetch

    def test_vur_adapter_fetch_normalizes_source_templates(self):
        packages = [
            {
                "name": "dinit",
                "category": "core",
                "path": "core/dinit",
                "version": "0.22.1",
                "archs": ["x86_64"],
                "description": "Service manager",
                "homepage": "https://example.test/dinit",
                "maintainer": "Maintainer",
                "distributor": "Distributor",
                "depends": ["libcap"],
                "makedepends": ["m4"],
                "hostmakedepends": [],
            }
        ]
        config, adapter = self.make_adapter()
        with patch(
            "letx.src.repositories.fetch_url",
            side_effect=self.vur_url_fetcher(packages),
        ):
            snapshot = adapter.fetch()

        self.assertEqual(
            set(snapshot.files),
            {"packages.json", "search.json", "index.json", "categories.json"},
        )
        self.assertEqual(len(snapshot.packages), 1)
        record = snapshot.packages[0]
        self.assertEqual(record.kind, KIND_SOURCE)
        self.assertEqual(record.origin, ORIGIN_VUR)
        self.assertEqual(record.path, "core/dinit")
        self.assertEqual(record.category, "core")
        self.assertEqual(record.metadata["depends"], ["libcap"])
        self.assertEqual(record.metadata["archs"], ["x86_64"])

    def test_vur_category_filter_skips_disabled_category_with_warning(self):
        packages = [
            {"name": "one", "category": "core", "path": "core/one"},
            {"name": "two", "category": "extra", "path": "extra/two"},
        ]
        config, adapter = self.make_adapter(categories=("core",))
        with patch(
            "letx.src.repositories.fetch_url",
            side_effect=self.vur_url_fetcher(packages),
        ):
            snapshot = adapter.fetch()
        self.assertEqual([record.name for record in snapshot.packages], ["one"])
        self.assertTrue(any("two" in warning for warning in snapshot.warnings))

    def test_vur_invalid_metadata_is_rejected(self):
        invalid_payloads = [
            {"name": "foo", "category": "core", "path": "../escape"},
            {"name": "foo", "category": "core", "path": "/absolute"},
            {"name": "../bad", "category": "core", "path": "core/bad"},
            {"name": "foo", "category": "unknown!", "path": "core/foo"},
            {
                "name": "foo",
                "category": "core",
                "path": "core/foo",
                "depends": "not-a-list",
            },
            [
                {"name": "dupe", "category": "core", "path": "core/a"},
                {"name": "dupe", "category": "core", "path": "core/b"},
            ],
        ]
        for packages in invalid_payloads:
            with self.subTest(packages=packages):
                config, adapter = self.make_adapter()
                with patch(
                    "letx.src.repositories.fetch_url",
                    side_effect=self.vur_url_fetcher(packages),
                ):
                    with self.assertRaises(CommandError):
                        adapter.fetch()

    def test_vur_invalid_json_root_is_rejected(self):
        config = self.make_config()
        repo = descriptor("vur", kind=KIND_SOURCE, origin=ORIGIN_VUR)

        def fake_fetch(url, **kwargs):
            if url.endswith("packages.json"):
                return "{}"
            return "[]"

        with patch("letx.src.repositories.fetch_url", side_effect=fake_fetch):
            with self.assertRaises(CommandError):
                VurAdapter(config, repo).fetch()

    def test_vur_retrieve_downloads_to_destination(self):
        config, adapter = self.make_adapter()
        record = package_record(
            "dinit", path="core/dinit", repository="vur", priority=2
        )
        destination = self.tmp / "templates" / "core" / "dinit"
        with patch("letx.src.repositories.download_github_dir") as download:
            result = adapter.retrieve(record, destination)
        self.assertEqual(result, destination)
        download.assert_called_once_with(
            "https://api.github.com/repos/test/vur/contents/core/dinit",
            destination,
        )


class ExternalAdapterTests(RepositoryTestBase):
    def make_external(self, *, url="https://github.com/test/repo"):
        config = self.make_config()
        external = config.external_repositories[0] if config.external_repositories else None
        if external is None:
            raise AssertionError("config has no external repository")
        repo = descriptor(
            "external-repo",
            name="repo",
            kind=KIND_SOURCE,
            origin=ORIGIN_EXTERNAL,
            priority=3,
        )
        return config, ExternalGithubAdapter(config, external, repo)

    def make_external_config(self):
        return self.make_config(
            externals=[
                {
                    "name": "repo",
                    "url": "https://github.com/test/repo",
                    "priority": 1,
                }
            ]
        )

    def make_adapter(self):
        config = self.make_external_config()
        external = config.external_repositories[0]
        repo = descriptor(
            "external-repo",
            name="repo",
            kind=KIND_SOURCE,
            origin=ORIGIN_EXTERNAL,
            priority=3,
        )
        return config, ExternalGithubAdapter(config, external, repo)

    def test_parse_github_repository_url(self):
        self.assertEqual(
            parse_github_repository_url("https://github.com/oSoWoSo/oco"),
            ("oSoWoSo", "oco"),
        )
        for url in (
            "https://example.com/test/repo",
            "https://github.com/only-owner",
            "https://github.com/owner/repo/tree/main",
        ):
            with self.subTest(url=url):
                with self.assertRaises(CommandError):
                    parse_github_repository_url(url)

    def test_external_adapter_fetch_templates_and_warnings(self):
        _, adapter = self.make_adapter()
        listing = [
            {"name": "foo", "type": "dir"},
            {"name": "bar", "type": "dir"},
            {"name": "alias", "type": "symlink"},
            {"name": ".github", "type": "file"},
        ]
        templates = {
            "foo": (
                'pkgname=foo\nversion=1.2\nrevision=1\n'
                'short_desc="Foo package"\n'
                'depends="libx\n liby"\n'
                'hostmakedepends="make"\n'
            ),
            "bar": "pkgname=bar\nversion=2.0\nshort_desc='Bar package'\n",
        }

        def fake_fetch(url, **kwargs):
            if url == "https://api.github.com/repos/test/repo":
                return json.dumps({"default_branch": "main"})
            if url.startswith(
                "https://api.github.com/repos/test/repo/contents/srcpkgs"
            ):
                return json.dumps(listing)
            for name, content in templates.items():
                if url == (
                    f"https://raw.githubusercontent.com/test/repo/main/"
                    f"srcpkgs/{name}/template"
                ):
                    return content
            raise HttpStatusError(url, 404, "Not Found")

        with (
            patch.object(repositories, "EXTERNAL_FETCH_WORKERS", 1),
            patch("letx.src.repositories.fetch_url", side_effect=fake_fetch),
        ):
            snapshot = adapter.fetch()

        self.assertEqual([record.name for record in snapshot.packages], ["bar", "foo"])
        foo = snapshot.packages[1]
        self.assertEqual(foo.kind, KIND_SOURCE)
        self.assertEqual(foo.origin, ORIGIN_EXTERNAL)
        self.assertEqual(foo.repository, "repo")
        self.assertEqual(foo.version, "1.2")
        self.assertEqual(foo.description, "Foo package")
        self.assertEqual(foo.path, "srcpkgs/foo")
        self.assertEqual(foo.metadata["branch"], "main")
        self.assertEqual(foo.metadata["template_file"], "template")
        self.assertIn("libx", foo.metadata["depends"])
        self.assertTrue(
            any("1 symlinked package aliases" in warning for warning in snapshot.warnings)
        )

    def test_external_skips_invalid_templates_and_missing_templates(self):
        _, adapter = self.make_adapter()
        listing = [
            {"name": "good", "type": "dir"},
            {"name": "wrongname", "type": "dir"},
            {"name": "missing", "type": "dir"},
        ]

        def fake_fetch(url, **kwargs):
            if url == "https://api.github.com/repos/test/repo":
                return json.dumps({"default_branch": "main"})
            if url.startswith(
                "https://api.github.com/repos/test/repo/contents/srcpkgs"
            ):
                return json.dumps(listing)
            if url.endswith("/srcpkgs/good/template"):
                return "pkgname=good\nversion=1\n"
            if url.endswith("/srcpkgs/wrongname/template"):
                return "pkgname=other\nversion=1\n"
            raise HttpStatusError(url, 404, "Not Found")

        with (
            patch.object(repositories, "EXTERNAL_FETCH_WORKERS", 1),
            patch("letx.src.repositories.fetch_url", side_effect=fake_fetch),
        ):
            snapshot = adapter.fetch()
        self.assertEqual([record.name for record in snapshot.packages], ["good"])
        self.assertTrue(any("wrongname" in warning for warning in snapshot.warnings))
        self.assertTrue(any("missing" in warning for warning in snapshot.warnings))

    def test_external_rejects_unsafe_or_empty_listing(self):
        _, adapter = self.make_adapter()
        cases = [
            [{"name": "../escape", "type": "dir"}],
            [{"name": "foo", "type": "unknown-without-type-missing"}],
            [{"name": "foo", "type": "symlink"}],
            {"not": "a list"},
        ]
        for listing in cases:
            with self.subTest(listing=listing):

                def fake_fetch(url, **kwargs):
                    if url == "https://api.github.com/repos/test/repo":
                        return json.dumps({"default_branch": "main"})
                    if url.startswith(
                        "https://api.github.com/repos/test/repo/contents/srcpkgs"
                    ):
                        return json.dumps(listing)
                    raise AssertionError(url)

                with (
                    patch.object(repositories, "EXTERNAL_FETCH_WORKERS", 1),
                    patch(
                        "letx.src.repositories.fetch_url", side_effect=fake_fetch
                    ),
                ):
                    with self.assertRaises(CommandError):
                        adapter.fetch()

    def test_external_invalid_branch_and_unsupported_url(self):
        config = self.make_external_config()
        external = config.external_repositories[0]
        repo = descriptor(
            "external-repo",
            name="repo",
            kind=KIND_SOURCE,
            origin=ORIGIN_EXTERNAL,
        )

        with patch(
            "letx.src.repositories.fetch_url",
            return_value=json.dumps({"default_branch": "../bad"}),
        ):
            with self.assertRaises(CommandError):
                ExternalGithubAdapter(config, external, repo).fetch()

        bad_config = self.make_config(
            externals=[
                {
                    "name": "bad",
                    "url": "https://example.com/not-github",
                    "priority": 1,
                }
            ]
        )
        bad_repo = descriptor(
            "external-bad",
            name="bad",
            kind=KIND_SOURCE,
            origin=ORIGIN_EXTERNAL,
        )
        with self.assertRaises(CommandError):
            ExternalGithubAdapter(
                bad_config, bad_config.external_repositories[0], bad_repo
            ).fetch()

    def test_external_repository_unavailable_raises(self):
        _, adapter = self.make_adapter()
        with patch(
            "letx.src.repositories.fetch_url",
            side_effect=NetworkError("Connection failed"),
        ):
            with self.assertRaises(NetworkError):
                adapter.fetch()

    def test_external_retrieve_uses_contents_api(self):
        _, adapter = self.make_adapter()
        record = package_record(
            "foo",
            origin=ORIGIN_EXTERNAL,
            repository="repo",
            path="srcpkgs/foo",
            metadata={"branch": "main", "template_file": "template"},
        )
        destination = self.tmp / "external" / "repo" / "foo"
        with patch("letx.src.repositories.download_github_dir") as download:
            result = adapter.retrieve(record, destination)
        self.assertEqual(result, destination)
        download.assert_called_once_with(
            "https://api.github.com/repos/test/repo/contents/srcpkgs/foo?ref=main",
            destination,
        )


class ManagerTests(RepositoryTestBase):
    def test_build_adapters_follows_configured_priority(self):
        config = self.make_config(
            priority=("external", "vur", "void_repo"),
            externals=[
                {
                    "name": "one",
                    "url": "https://github.com/test/one",
                    "priority": 2,
                },
                {
                    "name": "two",
                    "url": "https://github.com/test/two",
                    "priority": 1,
                },
                {
                    "name": "disabled",
                    "url": "https://github.com/test/three",
                    "priority": 3,
                    "enabled": False,
                },
            ],
        )
        adapters = build_repository_adapters(config)
        self.assertEqual(
            [adapter.descriptor.display_name for adapter in adapters],
            ["external:two", "external:one", "vur", "void_repo"],
        )
        self.assertEqual(
            [adapter.descriptor.priority for adapter in adapters], [1, 2, 3, 4]
        )
        self.assertEqual(
            [adapter.descriptor.kind for adapter in adapters],
            [KIND_SOURCE, KIND_SOURCE, KIND_SOURCE, KIND_BINARY],
        )

    def test_sync_cache_refresh_and_failure_preserves_old_index(self):
        config = self.make_config()
        repo = descriptor("vur", priority=1)
        adapter = FakeAdapter(
            repo, [package_record("one", repository="vur", priority=1)]
        )
        manager = RepositoryManager(config, adapters=(adapter,))

        report = manager.sync()
        self.assertEqual(report.updated, ("vur",))
        self.assertEqual(report.failed, ())
        index_path = manager.index_path(repo)
        self.assertTrue(index_path.is_file())
        self.assertEqual(
            [record.name for record in manager.load_cached(adapter).packages],
            ["one"],
        )

        adapter.packages = (package_record("two", repository="vur", priority=1),)
        report = manager.sync()
        self.assertEqual(report.updated, ("vur",))
        self.assertEqual(
            [record.name for record in manager.load_cached(adapter).packages],
            ["two"],
        )

        adapter.fail = CommandError("offline")
        report = manager.sync()
        self.assertEqual(report.updated, ())
        self.assertEqual(len(report.failed), 1)
        self.assertIn("offline", report.failed[0].message)
        self.assertEqual(
            [record.name for record in manager.load_cached(adapter).packages],
            ["two"],
        )

    def test_sync_keeps_old_vur_files_when_refresh_is_invalid(self):
        config = self.make_config()
        repo = descriptor("vur", kind=KIND_SOURCE, origin=ORIGIN_VUR)
        adapter = VurAdapter(config, repo)
        manager = RepositoryManager(config, adapters=(adapter,))
        valid_payload = [
            {"name": "dinit", "category": "core", "path": "core/dinit"}
        ]

        def valid_fetch(url, **kwargs):
            if url.endswith("packages.json"):
                return json.dumps(valid_payload)
            return "[]"

        with patch("letx.src.repositories.fetch_url", side_effect=valid_fetch):
            report = manager.sync()
        self.assertEqual(report.updated, ("vur",))
        packages_path = config.paths.database_dir / "packages.json"
        self.assertIn("dinit", packages_path.read_text(encoding="utf-8"))

        def invalid_fetch(url, **kwargs):
            if url.endswith("packages.json"):
                return "{broken"
            return "[]"

        with patch("letx.src.repositories.fetch_url", side_effect=invalid_fetch):
            report = manager.sync()
        self.assertEqual(report.updated, ())
        self.assertEqual(len(report.failed), 1)
        self.assertIn("dinit", packages_path.read_text(encoding="utf-8"))
        self.assertEqual(
            [record.name for record in manager.load_cached(adapter).packages],
            ["dinit"],
        )

    def test_search_deduplicates_by_kind_and_respects_priority(self):
        config = self.make_config()
        binary_repo = descriptor(
            "void_repo",
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
            priority=1,
        )
        vur_repo = descriptor("vur", priority=2)
        external_repo = descriptor(
            "external-one",
            name="one",
            origin=ORIGIN_EXTERNAL,
            priority=3,
        )
        adapters = (
            FakeAdapter(
                binary_repo,
                [
                    package_record(
                        "shared",
                        kind=KIND_BINARY,
                        origin=ORIGIN_OFFICIAL,
                        repository="void_repo",
                        priority=1,
                        description="Binary shared",
                    ),
                    package_record(
                        "onlybin",
                        kind=KIND_BINARY,
                        origin=ORIGIN_OFFICIAL,
                        repository="void_repo",
                        priority=1,
                    ),
                ],
            ),
            FakeAdapter(
                vur_repo,
                [
                    package_record(
                        "shared",
                        origin=ORIGIN_VUR,
                        repository="vur",
                        priority=2,
                        description="Source shared",
                        category="core",
                    ),
                    package_record(
                        "onlysource",
                        origin=ORIGIN_VUR,
                        repository="vur",
                        priority=2,
                        category="extra",
                    ),
                ],
            ),
            FakeAdapter(
                external_repo,
                [
                    package_record(
                        "shared",
                        origin=ORIGIN_EXTERNAL,
                        repository="one",
                        priority=3,
                        description="External shared",
                    )
                ],
            ),
        )
        manager = RepositoryManager(config, adapters=adapters)
        report = manager.sync()
        self.assertEqual(report.failed, ())
        self.assertEqual(
            report.updated, ("void_repo", "vur", "external:one")
        )

        results = manager.search("shared")
        self.assertEqual(
            [(item.kind, item.origin, item.repository) for item in results],
            [
                (KIND_BINARY, ORIGIN_OFFICIAL, "void_repo"),
                (KIND_SOURCE, ORIGIN_VUR, "vur"),
            ],
        )
        source = results[1]
        self.assertEqual(source.alternatives, ("external:one",))

        source_match = manager.find_source("shared")
        self.assertIsNotNone(source_match)
        self.assertEqual(source_match.repository, "vur")
        external_match = manager.find_source("shared", repository="one")
        self.assertIsNotNone(external_match)
        self.assertEqual(external_match.repository, "one")
        self.assertIsNone(manager.find_source("shared", repository="missing"))
        binary_match = manager.find_binary("shared")
        self.assertIsNotNone(binary_match)
        self.assertEqual(binary_match.repository, "void_repo")
        self.assertEqual(manager.find_source("onlybin"), None)
        self.assertIsNotNone(manager.find_binary("onlybin"))

        with self.assertRaises(CommandError):
            manager.retrieve(binary_match, self.tmp / "out")

    def test_priority_change_selects_other_source_without_resync(self):
        config = self.make_config()
        first_repo = descriptor(
            "external-one",
            name="one",
            origin=ORIGIN_EXTERNAL,
            priority=1,
        )
        vur_repo = descriptor("vur", priority=2)
        first = FakeAdapter(
            first_repo,
            [
                package_record(
                    "shared",
                    origin=ORIGIN_EXTERNAL,
                    repository="one",
                    priority=1,
                )
            ],
        )
        second = FakeAdapter(
            vur_repo,
            [
                package_record(
                    "shared",
                    origin=ORIGIN_VUR,
                    repository="vur",
                    priority=2,
                )
            ],
        )
        RepositoryManager(config, adapters=(first, second)).sync()

        swapped = RepositoryManager(
            config,
            adapters=(
                FakeAdapter(
                    descriptor(
                        "external-one",
                        name="one",
                        origin=ORIGIN_EXTERNAL,
                        priority=2,
                    )
                ),
                FakeAdapter(descriptor("vur", priority=1)),
            ),
        )
        result = swapped.find_source("shared")
        self.assertIsNotNone(result)
        self.assertEqual(result.repository, "vur")

    def test_search_is_offline_and_uses_cached_indexes(self):
        config = self.make_config()
        repo = descriptor("vur", priority=1)
        adapter = FakeAdapter(
            repo, [package_record("dinit", description="Service manager")]
        )
        manager = RepositoryManager(config, adapters=(adapter,))
        manager.sync()
        calls_after_sync = adapter.fetch_calls

        with patch.object(
            adapter, "fetch", side_effect=AssertionError("network used")
        ):
            results = manager.search("service")
        self.assertEqual([record.name for record in results], ["dinit"])
        self.assertEqual(adapter.fetch_calls, calls_after_sync)

    def test_corrupt_cache_is_reported(self):
        config = self.make_config()
        repo = descriptor("vur", priority=1)
        manager = RepositoryManager(
            config, adapters=(FakeAdapter(repo, []),)
        )
        manager.sync()
        manager.index_path(repo).write_text("{broken", encoding="utf-8")
        with self.assertRaises(CommandError) as context:
            manager.search("dinit")
        self.assertIn("-Sy", str(context.exception))

    def test_legacy_packages_json_is_used_when_cache_is_missing(self):
        config = self.make_config()
        repo = descriptor(
            "vur", kind=KIND_SOURCE, origin=ORIGIN_VUR, priority=1
        )
        adapter = VurAdapter(config, repo)
        manager = RepositoryManager(config, adapters=(adapter,))
        config.paths.database_dir.mkdir(parents=True, exist_ok=True)
        (config.paths.database_dir / "packages.json").write_text(
            json.dumps(
                [
                    {
                        "name": "dinit",
                        "category": "core",
                        "path": "core/dinit",
                        "description": "Service manager",
                    }
                ]
            ),
            encoding="utf-8",
        )
        results = manager.search("dinit")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].origin, ORIGIN_VUR)
        self.assertEqual(results[0].kind, KIND_SOURCE)

    def test_missing_database_is_reported(self):
        config = self.make_config()
        repo = descriptor("vur", priority=1)
        manager = RepositoryManager(config, adapters=(FakeAdapter(repo, []),))
        with self.assertRaises(CommandError) as context:
            manager.search("dinit")
        self.assertIn("letx -Sy", str(context.exception))


class SecurityAndUtilityTests(RepositoryTestBase):
    def test_download_github_dir_rejects_path_traversal_and_bad_urls(self):
        destination = self.tmp / "dest"
        api_url = "https://api.github.com/repos/test/repo/contents"

        def fake_bytes(url, **kwargs):
            if url == api_url:
                return json.dumps(
                    [
                        {
                            "name": "../escape",
                            "type": "file",
                            "download_url": "https://raw.githubusercontent.com/test/repo/main/template",
                        }
                    ]
                ).encode("utf-8")
            return b"data"

        with patch("letx.src.utility.fetch_bytes", side_effect=fake_bytes):
            with self.assertRaises(CommandError):
                repositories.download_github_dir(api_url, destination)
        self.assertFalse((self.tmp / "escape").exists())

        with self.assertRaises(CommandError):
            repositories.download_github_dir("javascript:alert(1)", destination)

        def bad_host_item(url, **kwargs):
            return json.dumps(
                [
                    {
                        "name": "file",
                        "type": "file",
                        "download_url": "ftp://example.com/file",
                    }
                ]
            ).encode("utf-8")

        with patch("letx.src.utility.fetch_bytes", side_effect=bad_host_item):
            with self.assertRaises(CommandError):
                repositories.download_github_dir(api_url, destination)

    def test_download_github_dir_writes_valid_files_and_skips_symlinks(self):
        destination = self.tmp / "dest"
        api_url = "https://api.github.com/repos/test/repo/contents"
        file_url = "https://raw.githubusercontent.com/test/repo/main/template"

        def fake_bytes(url, **kwargs):
            if url == api_url:
                return json.dumps(
                    [
                        {
                            "name": "template",
                            "type": "file",
                            "download_url": file_url,
                        },
                        {
                            "name": "alias",
                            "type": "symlink",
                            "download_url": "https://raw.githubusercontent.com/test/repo/main/alias",
                        },
                    ]
                ).encode("utf-8")
            if url == file_url:
                return b"pkgname=foo\nversion=1\n"
            raise AssertionError(url)

        with patch("letx.src.utility.fetch_bytes", side_effect=fake_bytes):
            repositories.download_github_dir(api_url, destination)
        self.assertEqual(
            (destination / "template").read_text(encoding="utf-8"),
            "pkgname=foo\nversion=1\n",
        )
        self.assertFalse((destination / "alias").exists())

    def test_template_metadata_is_parsed_without_execution(self):
        marker = self.tmp / "should-not-exist"
        content = (
            "pkgname=foo\n"
            "version=1\n"
            'short_desc="$(touch ' + marker.as_posix() + ')"\n'
            'depends="`touch ' + marker.as_posix() + '`"\n'
        )
        parsed = parse_template(content)
        self.assertIn("$(touch", parsed["short_desc"])
        self.assertIn("`touch", parsed["depends"])
        self.assertFalse(marker.exists())

    def test_atomic_write_many_replaces_validated_files(self):
        first = self.tmp / "db" / "packages.json"
        first.parent.mkdir(parents=True)
        first.write_text("old", encoding="utf-8")
        second = self.tmp / "cache" / "index.json"
        atomic_write_many({first: b"new", second: b"index"})
        self.assertEqual(first.read_bytes(), b"new")
        self.assertEqual(second.read_bytes(), b"index")
        self.assertEqual(
            sorted(path.name for path in first.parent.iterdir()), ["packages.json"]
        )


if __name__ == "__main__":
    unittest.main()
