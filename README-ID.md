# Let-X

Let-X adalah alat bantu CLI (*Command Line Interface*) yang ringan dan cepat untuk mengelola **Void User Repository (VUR)**. Dibangun menggunakan Python murni (Standard Library), sehingga tidak memerlukan dependensi eksternal `pip`.

## Mirror
1. T4n-Labs Github: https://github.com/T4n-Labs/Let-X
2. Gitlab: https://gitlab.com/t4n-pkg/Let-X

## ✨ Fitur
- 🚀 **Cepat & Ringan**: Tidak memerlukan dependensi eksternal.
- 🔍 **Pencarian Fleksibel**: Cari paket berdasarkan nama, deskripsi, atau kategori.
- 📦 **Pengunduh Paket Rekursif**: Mengunduh `template` beserta seluruh file pendukung seperti `files/`, `patches/`, dan skrip `INSTALL`.
- 📊 **Informasi Detail**: Menampilkan dependensi dalam format grid 4 kolom yang rapi.
- 💾 **Caching Lokal**: Menyimpan database JSON secara lokal untuk akses offline yang cepat.

## 🚀 Mulai Cepat

**Instalasi (via `uv`):**
```bash
git clone https://github.com/T4n-Labs/letx.git
cd letx
uv tool install .
```

**Penggunaan Dasar:**
```bash
letx update              # Sinkronisasi database
letx search browser      # Mencari paket
letx info discord        # Melihat detail paket
letx get discord         # Mengunduh template & file pendukung
```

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