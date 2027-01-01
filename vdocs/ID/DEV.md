# Panduan Pengembang Let-X

Dokumen ini memberikan gambaran teknis tentang *source code* Let-X bagi pengembang yang ingin memahami arsitektur, berkontribusi pada proyek, atau memodifikasi alat ini.

## Arsitektur & Alur Data

Let-X memisahkan parsing argumen, orkestrasi perintah, logika bisnis, output, dan eksekusi backend. Berikut adalah alur sebuah perintah di dalam sistem:

```text
  [ Input Pengguna ]
       │
       ▼
 ┌─────────────┐
 │   main.py   │  ◀── Entry point tipis; memanggil run_cli().
 └─────────────┘
       │
       ▼
 ┌─────────────┐
 │   cli.py    │  ◀── Opsi argparse, cek konflik, dispatch, exit code.
 └─────────────┘
       │
       ├──▶ ┌──────────────┐
       │    │  cmd.py      │  ◀── Logika bisnis (tanpa print): sync, search, get, info, list, panggilan backend.
       │    └──────────────┘
       │           │
       │           ├──▶ ┌──────────────┐
       │           │    │  config.py   │  ◀── Loader TOML, default, validasi, path.
       │           │    └──────────────┘
       │           │
       │           ├──▶ ┌──────────────┐
       │           │    │  backend.py  │  ◀── Validasi xbps-src dan subprocess argument-list yang aman.
       │           │    └──────────────┘
       │           │
       │           ├──▶ ┌────────────────┐
       │           │    │ repositories.py│  ◀── Adapter repositori, cache ternormalisasi, pencarian berprioritas.
       │           │    └────────────────┘
       │           │
       │           ▼
       │      ┌──────────────┐
       │      │  utility.py  │  ◀── HTTP aman dengan retry, tulis atomik, validasi path, parsing template.
       │      └──────────────┘
       │
       ▼
 ┌─────────────┐
 │  output.py  │  ◀── Render output dan pesan status untuk pengguna.
 └─────────────┘
```

## Rincian Modul

| File | Peran | Fungsi Utama |
| :--- | :--- | :--- |
| `main.py` | **Entry Point CLI**. Wrapper tipis untuk `run_cli()`. | `main()` |
| `cli.py` | **Parser & Dispatcher CLI**. Mem-parsing opsi, menolak aksi konflik, melakukan dispatch, dan memetakan error ke exit code. | `build_parser()`, `run_cli()`, `CommandRequest` |
| `cmd.py` | **Logika Perintah**. Hanya logika bisnis; mengembalikan data dan melempar error bertipe tanpa mencetak output. | `sync_database()`, `search_packages()`, `get_package()`, `get_package_info()`, `list_packages()`, `add_repository()`, `list_repositories()`, `forward_xbps_src()` |
| `output.py` | **Output**. Memformat dan mencetak tabel, info paket, pesan status, dan kegagalan backend. | `print_search_results()`, `print_package_info()`, `print_repositories()` |
| `backend.py` | **Batas XBPS-SRC**. Memvalidasi path/executable backend dan menjalankan `subprocess.run` dengan argument list serta `shell=False`. | `validate_backend()`, `validate_xbps_args()`, `run_xbps_src()` |
| `repositories.py` | **Lapisan Repositori**. Mendefinisikan interface adapter, adapter resmi/VUR/eksternal, metadata ternormalisasi, cache atomik, deduplikasi, dan pencarian berprioritas. | `RepositoryAdapter`, `VoidOfficialAdapter`, `VurAdapter`, `ExternalGithubAdapter`, `RepositoryManager` |
| `errors.py` | **Error & Exit Code**. Mendefinisikan `LetxError`, `CommandError`, `UsageError`, `BackendError`, `NetworkError`, `HttpStatusError`, dan konstanta exit code. | `EXIT_OK`, `EXIT_ERROR`, `EXIT_USAGE`, `EXIT_BACKEND` |
| `utility.py` | **Utilitas Inti**. HTTP aman dengan timeout/retry, tulis atomik, validasi path, pemuatan JSON, dan parsing template tanpa eksekusi. | `fetch_bytes()`, `fetch_url()`, `atomic_write_many()`, `download_github_dir()`, `parse_template()` |
| `config.py` | **Konfigurasi**. Memuat dan memvalidasi TOML, membuat default, menyelesaikan path, menambah repositori eksternal, dan memigrasi config/database lama. | `load_config()`, `ensure_config()`, `write_default_config()`, `append_external_repository()`, `migrate_legacy_config()`, `migrate_legacy_database()`, `ConfigError` |

## API Konfigurasi

Let-X membaca `~/.config/letx/conf/letx.conf` sebagai TOML. Diperlukan Python 3.11 atau lebih baru karena loader memakai `tomllib` dari standard library.

Isi file default dihasilkan oleh `DEFAULT_CONFIG_TEMPLATE` di `letx/src/config.py`. `letx/letx.conf` adalah salinan contoh yang dijaga sama dengan template tersebut oleh test.

- `load_config(path=None) -> Config`: membaca dan memvalidasi file. File yang hilang memakai default internal. File tidak valid memicu `ConfigError`.
- `ensure_config(path=None) -> Config`: membuat file default jika belum ada, lalu memuatnya. File yang sudah ada tidak ditimpa.
- `write_default_config(path=None, overwrite=False) -> Path`: menulis template TOML default. Penimpaan file yang ada membutuhkan `overwrite` eksplisit.
- `migrate_legacy_config(path=None) -> Path | None`: memindahkan `~/.config/letx/letx.conf` lama ke `~/.config/letx/conf/letx.conf` bila file baru belum ada.
- `migrate_legacy_database(config) -> list[Path]`: menyalin file dari direktori lama `~/.config/letx/db/` ke direktori database yang dikonfigurasi tanpa menghapus file lama dan tanpa menimpa file yang lebih baru.
- `parse_external_repository_spec(spec) -> tuple[str, str]`: mem-parsing `URL` atau `NAME=URL` menjadi nama repositori dan URL GitHub yang tervalidasi.
- `append_external_repository(name, url, *, config_path=None, priority=None) -> ExternalRepositoryConfig`: menambahkan entri `[[external.repositories]]` tervalidasi secara atomik.
- `ConfigError`: memuat nama field, masalah, dan saran perbaikan.

Loader menyelesaikan path relatif terhadap direktori file konfigurasi dan memperluas `~`. `xbps_src.path = "AUTO-DETECT"` diselesaikan menjadi path backend aktual yang memiliki `xbps-src`. Modul lain wajib memakai `load_config()` dan tidak membaca TOML sendiri-sendiri.

## Kontrak CLI dan Exit Code

Opsi target adalah `-g/--get`, `-r/--repo`, `-s/--search`, `-Sy/--Sync`, `-i/--info`, `-l/--list`, `-lr/--list-repo`, `-dr/--add-repo`, `-xs/--xbps-src`, `-v/--version`, dan `-h/--help`. Hanya satu aksi yang boleh digunakan sekaligus. `-r/--repo` hanya berlaku dengan `-g/--get`. Subcommand lama `get`, `search`, `update`, dan `info` sudah dihapus dan ditolak sebagai penggunaan tidak valid.

| Kode | Arti |
| :--- | :--- |
| `0` | Berhasil. |
| `1` | Error runtime atau konfigurasi. |
| `2` | Penggunaan tidak valid, argumen hilang, operasi backend tidak didukung, atau aksi konflik. |
| `3` | Backend dinonaktifkan, hilang, tidak executable, atau gagal dijalankan. |
| nonzero lain | Exit code yang dikembalikan oleh `xbps-src`. |

`-xs/--xbps-src` memakai `subprocess.run` dengan argument list, `shell=False`, `check=False`, dan `cwd` diatur ke direktori backend yang sudah divalidasi. Argumen pertama yang diteruskan boleh operasi yang didukung atau nama paket; nama paket diperluas menjadi `pkg <package>`. Argumen kosong dan byte NUL ditolak. Spasi dan karakter khusus diteruskan apa adanya sebagai elemen list terpisah.

### Kebutuhan Backend

Backend sumber di `./letx/backend/` tidak bergantung pada `.github`, `common/travis`, atau `common/container`. Validasi runtime membutuhkan `xbps-src`, file inti `common/` dan `etc/`, serta `srcpkgs/base-chroot`, `srcpkgs/base-files`, dan `srcpkgs/xbps-triggers`. Template paket lain berasal dari repositori terkonfigurasi dan dimaterialisasikan ke `srcpkgs/<package>/` oleh Let-X.

Installer hanya menyalin payload statis backend ke `/usr/share/letx/backend` (termasuk `srcpkgs/xbps-triggers`, `srcpkgs/base-files`, dan `srcpkgs/base-chroot`); state runtime (`masterdir*`, `hostdir`, `.xbps-checkvers-*`) dan template hasil materialisasi tambahan tidak masuk payload sistem dan diabaikan oleh Git. `backend_store.py` memvalidasi sumber, memasang/menghapus payload sistem bertanda, dan membuat salinan statis per-user di `~/.local/share/letx/backend` untuk sistem terpasang. `AUTO-DETECT` memeriksa source checkout lebih dulu (`letx/backend`, lalu `./letx/backend`), kemudian `/usr/share/letx/backend`, `/usr/local/share/letx/backend`, dan `/usr/libexec/letx/backend`. `runtime_paths()` memetakan `hostdir` dan `masterdir-<arch>` ke direktori konfigurasi (`~/.config/letx/conf/`); `run_xbps_src()` meneruskannya ke xbps-src dengan `-m` dan `-H`. Setelah operasi `pkg` berhasil, `find_built_package()` menemukan binary `.xbps` terbaru yang cocok di bawah `hostdir/binpkgs/` dan CLI mencetak path-nya. Unit test untuk packaging, payload backend, runtime path, pencarian binary, `.gitignore`, dan installer pipa ada di `tests/test_distribution.py`, `tests/test_backend.py`, dan `tests/test_cli.py`.

## Lapisan Repositori

`repositories.py` mendefinisikan satu interface untuk sumber paket. Setiap adapter mengembalikan `PackageRecord` ternormalisasi dengan field `name`, `kind` (`binary` atau `source`), `origin` (`official`, `vur`, atau `external`), `repository`, `priority`, `version`, `description`, `category`, `path`, dan `metadata`.

Adapter yang didukung:

1. **`VoidOfficialAdapter`** membaca `<void_repo.url>/current/<architecture>-repodata`. File ini adalah arsip tar terkompresi zstd berisi plist XML `index.plist`; Let-X hanya membaca member tersebut dan tidak mengekstrak path dari arsip. Entri berupa paket binary dengan origin `official`.
2. **`VurAdapter`** membaca file JSON VUR terkonfigurasi dari `vur.base_url`, memvalidasi dan menormalisasi `packages.json`, memfilter kategori memakai `[categories] enabled`, dan mengunduh folder source VUR melalui `vur.api_url`. Entri berupa source template dengan origin `vur`.
3. **`ExternalGithubAdapter`** mendukung repositori GitHub bergaya void-packages dengan `srcpkgs/`. Adapter membaca default branch dan daftar `srcpkgs` melalui GitHub API, lalu membaca setiap template dari `raw.githubusercontent.com` dengan parsing statis. Template dengan nama tidak aman, `pkgname` tidak cocok, atau versi statis hilang dilewati dengan peringatan. Alias subpackage berupa symlink dilewati dan dilaporkan. Entri berupa source template dengan origin `external` dan nama repositori.

Urutan pencarian mengikuti `[resolver] priority` (default `void_repo`, `vur`, `external`); repositori eksternal memakai `priority` masing-masing. `RepositoryManager` mengelompokkan hasil pencarian tepat berdasarkan nama paket dan jenis, memilih angka prioritas terkecil (prioritas tertinggi), dan mencatat asal berprioritas lebih rendah sebagai `alternatives`. Entri binary dan source dengan nama sama tetap menjadi hasil terpisah.

Indeks ternormalisasi disimpan secara atomik di `~/.cache/letx/repositories/<repository-id>.json` (`void_repo.json`, `vur.json`, `external-<name>.json`). File JSON VUR juga ditulis secara atomik ke `~/.config/letx/conf/db/`. Refresh yang gagal atau tidak valid mempertahankan indeks dan file lama. Jika indeks VUR hilang tetapi `packages.json` lama ada, Let-X memakainya sebagai fallback baca-saja sampai `-Sy` dijalankan.

Aturan keamanan lapisan ini:

- URL harus HTTP(S), memiliki host, tanpa kredensial, dan tanpa spasi atau byte NUL.
- Nama paket, nama repositori, nama file, dan path relatif divalidasi; path absolut dan traversal `.`/`..` ditolak.
- Penulisan distage di file sementara lalu diganti secara atomik.
- Request HTTP memakai timeout, batas 2 retry untuk error sementara, dan batas ukuran respons.
- Metadata template diparsing sebagai teks tanpa eksekusi shell.
- Metadata repositori divalidasi sebelum cache diganti; indeks cache korup melaporkan error yang menyarankan `letx -Sy`.
- `-g` hanya mengambil source template. Paket binary dari repositori resmi tidak diunduh atau dipasang oleh Let-X.

## Deep Dive: Pengunduh Rekursif

Bagian paling kompleks dari Let-X adalah cara mengunduh paket. Paket Void Linux sering kali terdiri dari file `template` dan beberapa sub-direktori (seperti `files/` dan `patches/`). 

Karena `raw.githubusercontent.com` tidak bisa menampilkan isi direktori, Let-X menggunakan **GitHub Contents API** (`api.github.com`). 

Berikut adalah alur fungsi `download_github_dir()` di `utility.py`:

1. Fungsi mengirim request GET ke API untuk path tertentu (misal: `extra/discord`).
2. API mengembalikan array JSON berisi item-item.
3. Setiap nama dan URL item divalidasi. Symlink dan submodule dilewati; file dan direktori di luar tujuan ditolak.
4. Skrip melakukan *looping* pada setiap item:
   - Jika `type == "file"`, skrip mengunduh konten mentah dan menyimpannya secara atomik di tujuan.
   - Jika `type == "dir"`, skrip membuat direktori lokal dan **memanggil dirinya sendiri secara rekursif** menggunakan URL API direktori tersebut, dengan batas kedalaman.

## Batas Akses GitHub API (Rate Limit)

Karena `download_github_dir()` menggunakan **GitHub API tanpa autentikasi**, kamu tunduk pada batas akses ketat sebesar **60 request per jam** per alamat IP.

*   Mengunduh paket sederhana (hanya template) = ~1-2 request.
*   Mengunduh paket kompleks (dengan `files/` dan `patches/`) = ~5-10 request.

Jika batas API terlampaui, GitHub akan mengembalikan error `403 Forbidden`, dan Let-X akan berhenti. Jika kamu sedang mengembangkan secara lokal dan melakukan pengujian intensif, kamu mungkin akan mencapai batas ini dengan cepat.

> **Tips untuk Pengembang:** Let-X belum mendukung request GitHub terautentikasi. Jangan menyimpan token di `letx.conf`; validasi konfigurasi menolak URL yang mengandung kredensial.

## Struktur Proyek

```text
letx/
├── letx/
│   ├── __init__.py
│   ├── main.py          # Entry point CLI
│   ├── letx.conf        # Contoh konfigurasi TOML
│   └── src/
│       ├── __init__.py
│       ├── backend.py   # Batas xbps-src
│       ├── cli.py       # Parser dan dispatch CLI
│       ├── cmd.py       # Logika bisnis
│       ├── config.py    # Loader dan validasi TOML
│       ├── errors.py    # Tipe error dan exit code
│       ├── output.py    # Render output CLI
│       ├── repositories.py # Adapter repositori, cache, pencarian berprioritas
│       └── utility.py   # HTTP aman, tulis atomik, pembantu
├── tests/               # Suite unittest (kompatibel pytest)
├── vdocs/               # Dokumentasi
├── pyproject.toml       # Konfigurasi build
├── setup                # Installer Python (build style python3-pep517)
├── setup.py             # Metadata packaging (setuptools)
└── setup.sh             # Installer Bash (build style python3-pep517)
```

## Setup Pengembangan & Pengujian

Let-X membutuhkan Python 3.11 atau lebih baru. Python 3.14+ dapat mendekompresi repodata zstd resmi dengan standard library `compression.zstd`; versi Python lebih lama membutuhkan perintah `zstd` untuk sinkronisasi repositori resmi. Kami merekomendasikan penggunaan [`uv`](https://docs.astral.sh/uv/) untuk lingkungan pengembangan yang cepat dan terisolasi.

1. **Clone repositori:**
   ```bash
   git clone https://github.com/T4n-Labs/letx.git
   cd letx
   ```

2. **Sinkronkan dependensi pengembangan:**
   ```bash
   uv sync --extra dev
   ```

3. **Jalankan suite pengujian:**
   Test Let-X memakai `unittest` dari standard library dan juga dapat dijalankan dengan `pytest`. Semua fitur baru atau perbaikan bug wajib menyertakan pengujian.
   ```bash
   python3 -m unittest discover -s tests -v
   # atau, dengan pytest: uv run pytest tests/ -v
   ```

4. **Jalankan secara langsung tanpa menginstal:**
   ```bash
   uv run letx --help
   ```

## Panduan Kontribusi

1. Lakukan *fork* pada repositori.
2. Buat *branch* baru untuk fitur atau perbaikan bug kamu:
   ```bash
   git checkout -b fitur/nama-fitur-kamu
   ```
3. Lakukan *commit* pada perubahanmu dengan pesan yang jelas.
4. *Push* ke *branch* kamu dan buka *Pull Request*.

Pastikan kodemu lolos semua pengujian (`python3 -m unittest discover -s tests -v`, atau `pytest`) dan mengikuti gaya penulisan yang sudah ada (Bahasa Inggris untuk output CLI, Bahasa Indonesia untuk komentar/docstring) sebelum mengirimkannya.

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>