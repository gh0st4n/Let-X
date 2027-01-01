# Let-X

Let-X adalah alat bantu CLI (*Command Line Interface*) yang ringan dan cepat untuk mengelola **Void User Repository (VUR)**. Dibangun menggunakan Python murni (Standard Library), sehingga tidak memerlukan dependensi eksternal `pip`, dan membutuhkan Python 3.11 atau lebih baru.

## Mirror
1. T4n-Labs Github: https://github.com/T4n-Labs/Let-X
2. Gitlab: https://gitlab.com/t4n-pkg/Let-X

## ✨ Fitur
- 🚀 **Cepat & Ringan**: Tidak memerlukan dependensi eksternal.
- 🔍 **Pencarian Fleksibel**: Cari paket berdasarkan nama, deskripsi, atau kategori dari repositori yang sudah di-cache.
- 🗂️ **Sumber Repositori**: Memakai metadata binary resmi Void, source template VUR, dan repositori source eksternal GitHub yang terkonfigurasi. Hasil menampilkan jenis dan asal paket dengan prioritas sesuai konfigurasi.
- 📦 **Pengunduh Paket Rekursif**: Mengunduh `template` beserta seluruh file pendukung seperti `files/`, `patches/`, dan skrip `INSTALL`.
- 📊 **Informasi Detail**: Menampilkan dependensi dalam format grid 4 kolom yang rapi.
- 💾 **Caching Lokal**: Menyimpan database JSON secara lokal untuk akses offline yang cepat.
- ⚙️ **Konfigurasi TOML**: Membaca `~/.config/letx/conf/letx.conf`, memvalidasi nilai, dan membuat file default tanpa menimpa konfigurasi pengguna.
- 🧭 **CLI Konsisten**: Opsi pendek dan panjang untuk get, search, sync, info, list, manajemen repositori, dan version, ditambah penerusan `xbps-src` yang aman.

## 🚀 Mulai Cepat

**Instalasi (via `uv`):**
```bash
git clone https://github.com/T4n-Labs/letx.git
cd letx
uv tool install .
```

**Instalasi (sistem, PEP 517):**
```bash
./setup.sh              # wajib root; meminta password sudo jika dijalankan sebagai user
./setup                 # installer Python, perilaku sama
```
**Instalasi dari GitHub (tanpa clone):**
```bash
curl -fsSL https://raw.githubusercontent.com/gh0st4n/Let-X/main/setup.sh | sudo sh
```
Kedua metode mengikuti build style `python3-pep517`: membangun wheel dengan `python3 -m build --no-isolation --wheel` lalu memasangnya dengan `python3 -m installer --destdir / --no-compile-bytecode`. Build tool yang belum ada (`python3-build`, `python3-installer`, `python3-setuptools`, `python3-wheel`) dipasang lewat `xbps-install` bila diperlukan.

Installer juga memasang backend statis `xbps-src` ke `/usr/share/letx/backend`. Payload sistem berisi tiga template inti: `srcpkgs/xbps-triggers`, `srcpkgs/base-files`, dan `srcpkgs/base-chroot`. Saat pertama dipakai, Let-X menyiapkan salinan statis backend yang bisa ditulis di `~/.local/share/letx/backend`, sedangkan data runtime build (`hostdir/` dan `masterdir-<arch>/`) disimpan di `~/.config/letx/conf/`. Installer pipa mengunduh arsip sumber ke direktori sementara lalu menjalankan installer Python yang sama.

Setelah `letx -xs pkg <pkgname>` berhasil, Let-X menampilkan path binary yang dihasilkan, misalnya `~/.config/letx/conf/hostdir/binpkgs/<repository>/<pkgname>-<version>_<revision>.<arch>.xbps`.

**Penggunaan Dasar:**
```bash
letx -Sy                   # Sinkronisasi metadata repositori
letx -s browser            # Mencari paket dari cache
letx -i discord            # Melihat detail paket
letx -g discord            # Mengunduh source template & file pendukung
letx -g obsidian -r osowoso # Mengambil dari repositori tertentu
letx -lr                   # Menampilkan repositori terkonfigurasi
letx -dr <url|name=url>    # Menambah repositori GitHub eksternal
letx -xs show mcpelauncher # Meneruskan operasi yang didukung ke xbps-src
letx -xs obsidian          # Membangun paket (alias 'pkg obsidian')
```

Subcommand lama (`get`, `search`, `update`, `info`) sudah dihapus. Gunakan bentuk opsi.

## ⚙️ Konfigurasi

Let-X membaca `~/.config/letx/conf/letx.conf` dalam format TOML. Pada perintah pertama yang membutuhkan konfigurasi, Let-X membuat file default jika belum ada. Let-X tidak menimpa file yang sudah ada. Konfigurasi lama di `~/.config/letx/letx.conf` dipindahkan otomatis ke path baru bila konfigurasi baru belum ada.

Konfigurasi default dihasilkan oleh `DEFAULT_CONFIG_TEMPLATE` di `letx/src/config.py`; `letx/letx.conf` adalah salinan contoh yang dijaga sama dengan template tersebut. Tata letak default memakai `~/.config/letx/conf/db/` untuk database JSON VUR dan `~/.cache/letx/repositories/` untuk indeks repositori yang dinormalisasi. File lama di `~/.config/letx/db/` disalin ke direktori database baru tanpa menghapus direktori lama.

Konfigurasi default mengaktifkan tiga repositori: `vur` (source), `void_repo` (binary), dan `osowoso` (external, prioritas 1). Urutan pencarian repositori mengikuti `[resolver] priority` (default `void_repo`, `vur`, `external`). Repositori eksternal memakai nilai `priority` masing-masing. Paket binary dari repositori resmi ditampilkan terpisah dari source template.

## 📚 Dokumentasi

Untuk panduan lengkap, metode instalasi alternatif (seperti `setup.sh`), panduan uninstalasi, dan panduan pengembang, silakan merujuk ke dokumentasi kami:

- 🇮🇩 **Dokumentasi Bahasa Indonesia:**
  - [Panduan Pengguna](vdocs/ID/USER.md)
  - [Panduan Pengembang](vdocs/ID/DEV.md)
- 🇬🇧 **English Documentation:**
  - [User Guide](vdocs/EN/USER.md)
  - [Developer Guide](vdocs/EN/DEV.md)

## 📜 Lisensi
Proyek ini didistribusikan di bawah lisensi yang sama dengan repositori induknya. Lihat file [`LICENSE`](LICENSE) untuk detail lebih lanjut.

## 👥 Maintainer
- **Gh0sT4n** - *Lead Developer & Satu-satunya Maintainer* ([darskevoid@gmail.com](mailto:darskevoid@gmail.com))