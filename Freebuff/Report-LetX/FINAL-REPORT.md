# Let-X — Laporan Pengembangan Final

## 1. Ikhtisar Proyek

Let-X adalah alat CLI Python untuk membantu pengguna Void User Repository (VUR). Alat ini mencari metadata paket, menampilkan informasi paket, mengunduh template sumber, dan menyiapkan integrasi dengan backend `xbps-src`. Implementasi final menggunakan Python 3.11+ dan pustaka standar, tanpa dependensi runtime `pip`.

Ruang lingkup pengembangan mencakup konfigurasi TOML, arsitektur CLI, manajemen repositori, integrasi backend `xbps-src`, resolver dependensi statis, pengujian, dan dokumentasi.

## 2. Ringkasan Pengembangan

Pengembangan dilakukan dalam delapan fase:

1. Audit proyek dan backend `xbps-src`.
2. Manajemen konfigurasi TOML.
3. Restrukturisasi CLI berbasis opsi.
4. Manajemen repositori multi-sumber.
5. Integrasi backend `xbps-src` dan materialisasi template.
6. Resolver dependensi statis.
7. Pengujian integrasi.
8. Dokumentasi dan audit final.

Hasil akhir: 114 unit test lulus, pemeriksaan compile lulus, dan status backend Git tetap bersih. Addendum 2027-01-01 mencatat perubahan lokasi konfigurasi, penghapusan subcommand legacy, opsi repositori baru, perbaikan `-xs`, dan pembersihan backend.

## 3. Hasil Implementasi

### Konfigurasi

- Konfigurasi dibaca dari `~/.config/letx/conf/letx.conf` dalam format TOML.
- Default dibuat hanya jika file tidak ada; file yang ada tidak ditimpa.
- Konfigurasi lama di `~/.config/letx/letx.conf` dipindahkan otomatis ke path baru bila file baru belum ada.
- Isi default dihasilkan dari `DEFAULT_CONFIG_TEMPLATE` di `letx/src/config.py`; `letx/letx.conf` adalah contoh yang dijaga sama oleh test.
- Validasi mencakup field, URL, path, kategori, repositori eksternal, dan `schema_version`.
- Path relatif diselesaikan terhadap direktori file konfigurasi.
- `xbps_src.path = "AUTO-DETECT"` diselesaikan ke path backend nyata.
- Migrasi database lama dari `~/.config/letx/db/` ke `~/.config/letx/conf/db/` dilakukan tanpa menghapus file lama.

### Arsitektur CLI

- Opsi yang didukung: `-g/--get`, `-r/--repo`, `-s/--search`, `-Sy/--Sync`, `-i/--info`, `-l/--list`, `-dr/--add-repo`, `-lr/--list-repo`, `-xs/--xbps-src`, `-v/--version`, `-h/--help`.
- Perintah lama `get`, `search`, `update`, dan `info` sudah dihapus dan ditolak sebagai penggunaan tidak valid.
- `-g <pkg> -r <repo>` memilih repositori source tertentu dan output menampilkan repositori asal package.
- `-xs <pkg>` diterjemahkan menjadi `xbps-src pkg <pkg>`; operasi eksplisit seperti `-xs show <pkg>` tetap didukung.
- Pesan `-g` memakai kata "Getting" dan menampilkan repositori asal.
- Konflik opsi dan argumen tidak valid menghasilkan exit code 2.
- Exit code: 0 sukses, 1 runtime/konfigurasi, 2 penggunaan, 3 backend, kode lain dari `xbps-src`.

### Manajemen Repositori

- Tiga adapter: Void official (binary), VUR (source), dan GitHub external (source).
- Metadata dinormalisasi menjadi `PackageRecord` dengan `kind`, `origin`, `repository`, `priority`, dan `alternatives`.
- Prioritas repositori mengikuti konfigurasi; binary dan source dengan nama sama tidak digabung.
- Repositori eksternal GitHub dapat ditambah dengan `-dr/--add-repo <URL|NAME=URL>` dan ditampilkan dengan `-lr/--list-repo`.
- Cache indeks disimpan atomik di `~/.cache/letx/repositories/`.
- Kegagalan sync mempertahankan cache dan file lama.
- Fallback read-only dari `packages.json` lama tersedia jika indeks VUR tidak ada.
- HTTP menggunakan timeout, retry terbatas, batas ukuran, dan validasi URL/path.

### Integrasi Backend XBPS-SRC

- Backend root tetap `./letx/backend/`.
- Backend tidak bergantung pada `.github`, `common/travis`, atau `common/container`.
- `srcpkgs/` hanya menyimpan `base-chroot`, `base-files`, dan `xbps-triggers`; template paket kustom dimaterialisasikan oleh Let-X.
- `validate_backend()` memvalidasi path dan executable.
- `validate_backend_components()` memeriksa komponen runtime inti.
- `run_xbps_src()` menjalankan backend dengan daftar argumen, `shell=False`, `cwd` backend, env, timeout, stdout/stderr, dan kode keluar.
- Operasi build dan inspeksi diklasifikasikan.
- Materialisasi template menyalin file, patch, dan permission ke `./letx/backend/srcpkgs/<pkgname>/`.
- Pembaruan dilakukan secara atomik dengan rollback.
- Manifest JSON di `~/.config/letx/backend-manifest.json` mencatat asal dan file yang dikelola.
- Template yang tidak dikelola Let-X tidak ditimpa dan tidak dihapus.

### Resolver Dependensi

- `resolver.py` menyediakan parsing dependensi statis dari metadata dan template.
- Tipe dependensi: `depends`, `makedepends`, `hostmakedepends`, `checkdepends`.
- Resolusi menggunakan prioritas repositori dan memilih binary bila prioritas sama.
- Graph dependensi, deteksi siklus, pelaporan dependensi hilang, dan urutan resolusi dihasilkan.
- Resolver tidak mengeksekusi template dan tidak membangun paket.

### Integrasi dan Pengujian

- Skenario `mcpelauncher-ui` diuji untuk parsing template, identifikasi dependensi, dan materialisasi template.
- Bug `N/A` yang terbaca sebagai dependensi `N` ditemukan dan diperbaiki.
- Sync langsung, build, dan instalasi tidak dilakukan.

### Instalasi Sistem

- `setup.sh` (Bash) dan `setup` (Python) mengikuti `build_style=python3-pep517` dari `letx/backend/common/build-style/python3-pep517.sh`.
- Build wheel memakai `python3 -m build --no-isolation --wheel`; instalasi memakai `python3 -m installer --destdir / --no-compile-bytecode`.
- Kedua skrip wajib root. Jika dijalankan sebagai user biasa, skrip menjalankan ulang dirinya melalui `sudo` dan meminta password.
- Build tool yang belum ada (`python3-build`, `python3-installer`, `python3-setuptools`, `python3-wheel`) dipasang lewat `xbps-install -Sy` bila tersedia.
- Opsi yang didukung: `--install` (default), `--uninstall`, `--clean-config`, `--help`.
- Uninstall membaca `RECORD` paket terpasang dan hanya menghapus file milik Let-X; sisa instalasi lama di `/usr/local` dan `~/.local` dibersihkan bila terdeteksi.

### Dokumentasi

- README, panduan pengguna, dan panduan developer diperbarui.
- Dokumentasi instalasi menjelaskan metode `python3-pep517` melalui `setup.sh` dan `setup`, kebutuhan root, dan tool build.
- Dokumentasi mencatat perilaku aktual, batasan, dan aturan keamanan.
- Audit final memeriksa konsistensi arsitektur, CLI, konfigurasi, adapter, database, backend, resolver, dan test.

## 4. Ikhtisar Arsitektur

Alur utama:

```text
CLI (cli.py)
  -> Command logic (cmd.py)
     -> Config (config.py)
     -> Repository layer (repositories.py)
     -> Utilities (utility.py)
     -> Backend boundary (backend.py)
     -> Dependency resolver (resolver.py)
```

- `main.py` hanya memanggil `run_cli()`.
- `cli.py` menangani parsing, validasi, dan dispatch.
- `cmd.py` berisi logika bisnis tanpa cetak output.
- `output.py` menangani tampilan.
- `repositories.py` menangani adapter, cache, prioritas, dan deduplikasi.
- `backend.py` satu-satunya modul yang memulai `xbps-src`.
- `resolver.py` menganalisis dependensi secara statis.

## 5. Verifikasi dan Pengujian

Perintah yang dijalankan:

```bash
python3 -m unittest discover -s tests
python3 -m compileall -q letx/src letx/main.py letx/__init__.py
bash -n setup.sh
python3 -c "compile(open('setup', encoding='utf-8').read(), 'setup', 'exec')"
./setup.sh --help
./setup --help
```

Hasil:

- 114 test lulus.
- Pemeriksaan compile lulus.
- Sintaks `setup.sh` dan `setup` lulus.
- `./setup.sh --help` dan `./setup --help` keluar dengan kode 0.
- Status backend Git bersih.

Smoke test yang lulus:

- CLI help dan version.
- Validasi backend sementara.
- Materialisasi template dan manifest.
- Penolakan konflik template tidak dikelola.
- Parsing dependensi dan graph.

Tidak diuji:

- Sync repositori live pada review ini.
- Build atau instalasi paket.
- Build wheel dan instalasi sistem melalui `setup.sh` atau `setup`.
- Operasi `xbps-src` nyata.
- Pengujian host-level permission dan timeout.

## 6. Isu dan Keterbatasan

- Resolver dependensi bersifat statis; XBPS-SRC tetap otoritas build.
- Kendala versi dan dependensi kondisional XBPS hanya ditangani sebagian.
- Belum ada flag CLI untuk dry-run dependensi.
- Permintaan GitHub masih tanpa autentikasi.
- Materialisasi template tidak otomatis memanggil resolver.
- `get` tetap mengunduh ke direktori konfigurasi pengguna secara default.
- Validasi komponen runtime terpisah dari validasi path minimal.
- Rate limit GitHub dapat memengaruhi pengambilan template.
- Instalasi sistem melalui `setup.sh`/`setup` belum dijalankan; hanya sintaks dan `--help` yang diverifikasi.
- `srcpkgs/` menyimpan hanya tiga paket wajib; source bootstrap penuh tidak didukung, gunakan binary bootstrap atau materialisasi template.
- `-xs <pkg>` mematerialisasikan template lokal dari `-g` ke `letx/backend/srcpkgs/` bila ada; jika belum diunduh, jalankan `letx -g <pkg>` terlebih dahulu.
- Build nyata dengan `xbps-src` tidak dijalankan dalam verifikasi ini.

## 7. Status Final

| Komponen | Status |
| :--- | :--- |
| Konfigurasi | Selesai |
| Arsitektur CLI | Selesai |
| Manajemen repositori | Selesai |
| Integrasi backend `xbps-src` | Selesai |
| Materialisasi template | Selesai |
| Resolver dependensi | Selesai dengan batasan |
| Pengujian | Selesai dengan catatan |
| Dokumentasi | Selesai |
| Instalasi sistem (`setup.sh`, `setup`) | Selesai dengan catatan; build/install nyata belum dijalankan |
| Build/installasi paket | Tidak dilakukan |
| Sync repositori live | Tidak diverifikasi |

## 8. Pembaruan 2027-01-01

Perubahan yang diterapkan:

- Lokasi konfigurasi default menjadi `~/.config/letx/conf/letx.conf`; config lama dipindahkan otomatis tanpa menimpa file baru.
- Konfigurasi default tetap dihasilkan dari `DEFAULT_CONFIG_TEMPLATE` di `letx/src/config.py`; `letx/letx.conf` hanya contoh yang disinkronkan oleh test.
- Subcommand legacy `get`, `search`, `update`, dan `info` dihapus.
- `letx -xs obsidian` dan `letx -xs blocaled` sekarang dipetakan ke `pkg <package>` sehingga tidak lagi ditolak sebagai operasi tidak didukung.
- Output `letx -g` memakai "Getting" dan menampilkan repositori asal package.
- Ditambahkan `-r/--repo` untuk `-g`, `-dr/--add-repo`, dan `-lr/--list-repo`.
- Backend dibersihkan: `.github` sudah tidak ada dan tidak dipakai; `common/travis`, `common/container`, skrip non-runtime di `common/scripts/`, dan dokumen non-runtime dihapus; `srcpkgs/` hanya berisi `base-chroot`, `base-files`, dan `xbps-triggers`.
- Validasi backend sekarang memeriksa `common/repo-keys` dan `srcpkgs/base-chroot` bersama komponen inti lain.

Verifikasi yang dijalankan:

```bash
python3 -m unittest discover -s tests
python3 -m compileall -q letx/src letx/main.py letx/__init__.py
```

Hasil: 114 test lulus, compile lulus. Smoke test sementara HOME untuk `-lr`, `-dr`, `-lr` setelah tambah repo, penolakan subcommand legacy, `--help`, `--version`, audit backend, dan pemetaan `-xs obsidian` ke `pkg obsidian` lulus. Sebelum build, template lokal yang sudah diunduh melalui `-g` dimaterialisasikan otomatis ke `letx/backend/srcpkgs/<pkg>/`. Build nyata dengan `xbps-src` dan instalasi sistem belum dijalankan.

## 9. Pembaruan 2027-01-01 (v2.0.0)

Perubahan yang diterapkan:

- Versi dinaikkan dari `1.1.0` menjadi `2.0.0` di `letx/__init__.py`, `pyproject.toml`, `setup.py`, konfigurasi default, dan `letx/letx.conf`.
- Repositori default dibatasi menjadi tiga: `vur` (source), `void_repo` (binary), dan `osowoso` (external, priority 1). Entri `event-horizon-vl` dan `lazylinuxos` dihapus dari konfigurasi default dan contoh `letx/letx.conf`; cache keduanya dihapus.
- Instalasi lama di-uninstall dengan `./setup.sh --uninstall --clean-config`, lalu dipasang ulang dengan `./setup.sh --install`. Binary terpasang di `/usr/bin/letx` dan melaporkan `Let-X 2.0.0`.
- `python3 -m unittest discover -s tests` lulus 114 test.
- `letx -Sy` menyinkronkan tiga repositori tanpa error.
- Template diunduh lewat `letx -g obsidian -r vur` dan `letx -g blocaled -r osowoso`.
- Build nyata dijalankan lewat `letx -xs obsidian` dan `letx -xs blocaled` setelah `./letx/backend/xbps-src binary-bootstrap`. Keduanya selesai dengan exit 0 dan menghasilkan `letx/backend/hostdir/binpkgs/dev/obsidian-1.15.1_1.x86_64.xbps` serta `letx/backend/hostdir/binpkgs/dev/blocaled-0.7_1.x86_64.xbps`.
- Manifest backend mencatat `obsidian` (origin `vur`) dan `blocaled` (origin `external:osowoso`).

Catatan: `xbps_src.path = "AUTO-DETECT"` mencari backend di `./letx/backend` relatif terhadap direktori kerja. Jalankan `letx` dari root repositori atau set `xbps_src.path` eksplisit bila menjalankannya dari direktori lain.

## 10. Kesimpulan

Let-X telah berkembang dari alat VUR sederhana menjadi CLI yang terstruktur dengan konfigurasi TOML, repositori multi-sumber, integrasi backend `xbps-src`, materialisasi template, resolver dependensi statis, dan skrip instalasi PEP 517 untuk sistem. Seluruh test yang ada lulus; build wheel dan instalasi sistem belum dijalankan tanpa persetujuan. Beberapa fitur lanjutan, terutama evaluasi dependensi live dan CLI dry-run, masih tertunda. Status proyek siap untuk peninjauan maintainer.

## 11. Addendum Distribusi Backend dan Instalasi Pipa (2027-01-02)

Perubahan yang diterapkan:

- Backend statis sekarang dipasang oleh installer ke `/usr/share/letx/backend` dengan penanda `.letx-version` dan izin direktori `0755`. Payload hanya berisi `xbps-src`, `COPYING`, `common/`, `etc/`, dan tiga template inti `srcpkgs/` (`base-chroot`, `base-files`, `xbps-triggers`).
- State runtime (`masterdir*`, `hostdir`, `.xbps-checkvers-*`) dan template hasil materialisasi tambahan tidak masuk payload sistem dan diabaikan di `.gitignore`.
- `AUTO-DETECT` memeriksa source checkout lebih dulu (`letx/backend`, lalu `./letx/backend`), kemudian `/usr/share/letx/backend`, `/usr/local/share/letx/backend`, dan `/usr/libexec/letx/backend`. Untuk backend sistem, Let-X membuat workspace tulis user di `~/.local/share/letx/backend`; refresh saat versi berubah mempertahankan `masterdir`/`hostdir`.
- Gitlink rusak `letx/backend` (objek commit `fe508c3...` tidak ada) dilepas dari index agar file backend statis dapat ikut distribusi. `.gitignore` mengabaikan runtime backend dan hanya melacak template inti.
- `setup.py` membaca versi dari `letx/__init__.py` tanpa mengimpor paket terpasang, dan wheel hanya memuat paket runtime `letx` (tanpa `tests` dan tanpa backend). Classifier dipindahkan ke `pyproject.toml`.
- `setup.sh` ditulis ulang sebagai bootstrap POSIX `sh`: mode lokal menjalankan `setup` dari repo; mode pipa (`curl -fsSL https://raw.githubusercontent.com/gh0st4n/Let-X/main/setup.sh | sudo sh`) mengunduh arsip sumber GitHub ke direktori sementara, mengekstraknya, lalu menjalankan installer Python yang sama.
- `setup` sekarang menangani reinstall dengan membersihkan file wheel lama sebelum memasang wheel baru. Uninstall menghapus `/usr/share/letx/backend` hanya bila penanda Let-X ada; workspace user dipertahankan.
- Ditambahkan `tests/test_distribution.py` untuk payload backend, izin sistem, deteksi backend sistem dan workspace user, wheel, `.gitignore`, serta mode pipa `setup.sh`.

Verifikasi yang dijalankan pada 2027-01-02:

```bash
python3 -m unittest discover -s tests
python3 -m py_compile setup letx/src/backend_store.py letx/src/config.py setup.py
sh -n setup.sh
printf 'Gh0sT4n\n' | sudo -S -p '' ./setup.sh --install
(cd /tmp && letx -xs list)
```

Hasil: 124 unit test lulus; `./setup.sh --install` exit 0 setelah pembersihan file wheel lama; `/usr/share/letx/backend` terpasang dengan mode `0755`; pemanggilan `letx -xs list` dari `/tmp` berhasil dan membuat workspace `~/.local/share/letx/backend` dengan `xbps-src` executable. Mode pipa diuji dengan arsip lokal di unit test. One-liner GitHub baru bekerja setelah perubahan ini di-commit dan di-push ke branch `main`; branch `main` remote saat verifikasi masih berisi `setup.sh` lama.

## 12. Addendum Struktur Runtime User dan Info Binary (2027-01-02)

Perubahan yang diterapkan:

- System backend `/usr/share/letx/backend` menyimpan tiga template inti: `srcpkgs/xbps-triggers`, `srcpkgs/base-files`, dan `srcpkgs/base-chroot`. Tidak ada `hostdir` atau `masterdir*` di path sistem.
- Runtime build user dipindahkan ke direktori konfigurasi: `~/.config/letx/conf/hostdir/` dan `~/.config/letx/conf/masterdir-<arch>/`. `run_xbps_src()` meneruskan keduanya ke xbps-src dengan opsi `-m` dan `-H`. Salinan statis backend user tetap di `~/.local/share/letx/backend`.
- `find_built_package()` mencari binary `.xbps` terbaru yang cocok dengan nama paket di bawah `hostdir/binpkgs/`. Setelah `letx -xs pkg <pkgname>` berhasil, CLI mencetak `✔ Binary package '<pkgname>' created at: <path>`.
- `letx/src/backend.py`, `cmd.py`, `cli.py`, dan `output.py` diperbarui; test `test_backend.py`, `test_cmd.py`, dan `test_cli.py` ditambah untuk runtime path dan info binary.

Verifikasi 2027-01-02:

- Runtime build existing dipindahkan dari `letx/backend/` ke `~/.config/letx/conf/`; `letx/backend` tidak lagi menyimpan `hostdir`/`masterdir*`.
- Build nyata `letx -xs pkg base-files -n` berhasil (exit 0) dan mencetak `✔ Binary package 'base-files' created at: /home/gh0st4n/.config/letx/conf/hostdir/binpkgs/dev/base-files-0.147_1.x86_64.xbps`; artefak ada di path tersebut.
- Percobaan `letx -xs pkg blocaled` gagal di sinkronisasi indeks repo Void (`Truncated tar archive detected while reading data`) dan host dependency `pkg-config` tidak ada di masterdir; kegagalan ini berasal dari repo host, bukan dari path runtime. Artefak lama `blocaled-0.7_1.x86_64.xbps` tetap ada di `~/.config/letx/conf/hostdir/binpkgs/dev/`.
- `python3 -m unittest discover -s tests` lulus 128 test.

Catatan: for a fresh masterdir, bootstrap must target the user runtime path, for example `./letx/backend/xbps-src -m ~/.config/letx/conf/masterdir-x86_64 -H ~/.config/letx/conf/hostdir binary-bootstrap`.