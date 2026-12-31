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
- ⚙️ **Konfigurasi TOML**: Membaca `~/.config/letx/letx.conf`, memvalidasi nilai, dan membuat file default tanpa menimpa konfigurasi pengguna.
- 🧭 **CLI Konsisten**: Opsi pendek dan panjang untuk get, search, sync, info, list, dan version, ditambah penerusan `xbps-src` yang aman.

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
Kedua skrip mengikuti build style `python3-pep517`: membangun wheel dengan `python3 -m build --no-isolation --wheel` lalu memasangnya dengan `python3 -m installer --destdir / --no-compile-bytecode`. Build tool yang belum ada (`python3-build`, `python3-installer`, `python3-setuptools`, `python3-wheel`) dipasang lewat `xbps-install` bila diperlukan.

**Penggunaan Dasar:**
```bash
letx -Sy                   # Sinkronisasi metadata repositori
letx -s browser            # Mencari paket dari cache
letx -i discord            # Melihat detail paket
letx -g discord            # Mengunduh source template & file pendukung
letx -l repos              # Menampilkan repositori terkonfigurasi
letx -xs show mcpelauncher # Meneruskan operasi yang didukung ke xbps-src
```

Subcommand lama (`letx update`, `letx search <query>`, `letx info <pkg>`, `letx get <pkg>`) tetap diterima.

## ⚙️ Konfigurasi

Let-X membaca `~/.config/letx/letx.conf` dalam format TOML. Pada perintah pertama yang membutuhkan konfigurasi, Let-X membuat file default jika belum ada. Let-X tidak menimpa file yang sudah ada.

Tata letak default memakai `~/.config/letx/conf/db/` untuk database JSON VUR dan `~/.cache/letx/repositories/` untuk indeks repositori yang dinormalisasi. File lama di `~/.config/letx/db/` disalin ke direktori database baru tanpa menghapus direktori lama.

Urutan pencarian repositori mengikuti `[resolver] priority` (default `void_repo`, `vur`, `external`). Repositori eksternal memakai nilai `priority` masing-masing. Paket binary dari repositori resmi ditampilkan terpisah dari source template.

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