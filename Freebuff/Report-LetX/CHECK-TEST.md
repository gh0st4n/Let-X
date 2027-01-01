# Let-X — Daftar Periksa Pengujian Manual

## 1. Gambaran Umum Pengujian

- **Tujuan:** Memverifikasi seluruh fitur Let-X yang telah diimplementasikan sebelum rilis.
- **Status:** Pengembangan selesai hingga Fase 8; 114 pengujian otomatis lulus; skrip instalasi `setup.sh` dan `setup` tersedia, tetapi build wheel dan instalasi sistem belum diverifikasi.
- **Lingkungan:** Void Linux atau host yang kompatibel, Python 3.11+, backend `xbps-src`, akses jaringan untuk pengujian langsung (*live*).
- **Izin:** Pengguna normal untuk sebagian besar pengujian; root atau VM sekali pakai untuk pengujian backend, instalasi, dan operasi destruktif.
- **Keterbatasan:** Pengujian repositori langsung bergantung pada jaringan dan batas laju (*rate limit*) GitHub. Instalasi sistem membutuhkan root dan build wheel. Tidak ada hasil pengujian yang diklaim lulus.

## 2. Persiapan Pra-Pengujian

- Wajib: Python 3.11+, checkout proyek, `./letx/backend/`, direktori home pengujian sementara.
- Wajib untuk pengujian backend: file eksekusi `./letx/backend/xbps-src`.
- Wajib untuk pengujian instalasi: VM sekali pakai atau akses root, `xbps-install`, dan `python3-build`, `python3-installer`, `python3-setuptools`, `python3-wheel` (atau akses jaringan agar skrip memasangnya).
- Opsional: akses jaringan, dependensi build `xbps-src` asli.
- Cadangan: salin `~/.config/letx`, `~/.cache/letx`, dan root proyek sebelum pengujian destruktif.

## 3. Verifikasi Lingkungan Pengujian

### TEST-001 — Versi Python
**Kategori:** Environment  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi versi Python yang didukung.  
**Prasyarat:** Akses shell.  
**Prosedur Pengujian:**
1. Jalankan `python3 --version`.
2. Pastikan versinya adalah 3.11 atau lebih baru.  
**Perintah:** `python3 --version`  
**Hasil yang Diharapkan:** Python 3.11 atau lebih baru.  
**Hasil Aktual:**  
**Status:** [*] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**
```
┌──> [ gh0st4n @ Gh0sT4n ] <<|= user =|>> [ Fri Jan 01 ] [ Let-X_Dev ]
└[T4n OS]->> python3 --version
Python 3.14.10
```

### TEST-002 — Impor proyek
**Kategori:** Environment  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi Let-X dapat diimpor dan dijalankan.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `PYTHONPATH=. python3 letx/main.py --version`.  
**Perintah:** `PYTHONPATH=. python3 letx/main.py --version`  
**Hasil yang Diharapkan:** Mencetak `Let-X 1.1.0`.  
**Hasil Aktual:**  
**Status:** [*] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**
```
┌──> [ gh0st4n @ Gh0sT4n ] <<|= user =|>> [ Fri Jan 01 ] [ Let-X_Dev ]
└[T4n OS]->> PYTHONPATH=. python3 letx/main.py --version
Let-X 1.1.0

 -> 2.0.0
```

### TEST-003 — File eksekusi backend
**Kategori:** Environment  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi jalur dan izin eksekusi backend.  
**Prasyarat:** Checkout backend.  
**Prosedur Pengujian:**
1. Jalankan `test -x ./letx/backend/xbps-src && echo OK`.  
**Perintah:** `test -x ./letx/backend/xbps-src && echo OK`  
**Hasil yang Diharapkan:** Mencetak `OK`.  
**Hasil Aktual:**  
**Status:** [*] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**
```
┌──> [ gh0st4n @ Gh0sT4n ] <<|= user =|>> [ Fri Jan 01 ] [ Let-X_Dev ]
└[T4n OS]->> test -x ./letx/backend/xbps-src && echo OK
OK
```

## 4. Pengujian CLI

### TEST-010 — Output bantuan (Help)
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi output bantuan dan kode keluar (*exit code*).  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `letx -h`.  
**Perintah:** `letx -h`  
**Hasil yang Diharapkan:** Teks bantuan beserta seluruh opsi dan kode keluar 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-011 — Output versi
**Kategori:** CLI  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi output versi.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `letx -v`.  
**Perintah:** `letx -v`  
**Hasil yang Diharapkan:** `Let-X 1.1.0`, kode keluar 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-012 — Tanpa argumen
**Kategori:** CLI  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi perilaku tanpa argumen.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `letx`.  
**Perintah:** `letx`  
**Hasil yang Diharapkan:** Output bantuan dan kode keluar 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-013 — Opsi pencarian pendek dan panjang
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi parsing opsi pencarian.  
**Prasyarat:** Basis data yang sudah di-cache.  
**Prosedur Pengujian:**
1. Jalankan `letx -s browser`.
2. Jalankan `letx --search browser`.  
**Perintah:** `letx -s browser`  
**Hasil yang Diharapkan:** Hasil pencarian yang sama untuk kedua bentuk.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-014 — Opsi ambil (get) pendek dan panjang
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi parsing opsi get.  
**Prasyarat:** Basis data yang sudah di-cache.  
**Prosedur Pengujian:**
1. Jalankan `letx -g dinit`.
2. Jalankan `letx --get dinit`.  
**Perintah:** `letx -g dinit`  
**Hasil yang Diharapkan:** Perilaku pengambilan template yang sama.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-015 — Opsi info pendek dan panjang
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi parsing opsi info.  
**Prasyarat:** Basis data yang sudah di-cache.  
**Prosedur Pengujian:**
1. Jalankan `letx -i dinit`.
2. Jalankan `letx --info dinit`.  
**Perintah:** `letx -i dinit`  
**Hasil yang Diharapkan:** Informasi paket yang sama.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-016 — Opsi daftar (list)
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi pemilih (*selector*) daftar.  
**Prasyarat:** Basis data yang sudah di-cache.  
**Prosedur Pengujian:**
1. Jalankan `letx -l`.
2. Jalankan `letx -l core`.
3. Jalankan `letx -l repos`.  
**Perintah:** `letx -l`  
**Hasil yang Diharapkan:** Semua paket, paket per kategori, dan daftar repositori.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-017 — Opsi sinkronisasi (sync)
**Kategori:** CLI  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi sinkronisasi repositori.  
**Prasyarat:** Akses jaringan, konfigurasi sementara.  
**Prosedur Pengujian:**
1. Jalankan `letx -Sy`.
2. Jalankan `letx --Sync`.  
**Perintah:** `letx -Sy`  
**Hasil yang Diharapkan:** Metadata diperbarui atau laporan kegagalan yang jelas.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-018 — Penerusan ke backend
**Kategori:** CLI  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi penerusan perintah ke `xbps-src`.  
**Prasyarat:** Backend yang valid.  
**Prosedur Pengujian:**
1. Jalankan `letx -xs show mcpelauncher`.
2. Jalankan `letx --xbps-src chroot`.  
**Perintah:** `letx -xs show mcpelauncher`  
**Hasil yang Diharapkan:** Output backend dan kode keluar yang diteruskan. `letx -xs obsidian` juga dipetakan menjadi `pkg obsidian`.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-019 — Opsi yang berkonflik
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi penolakan konflik opsi.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `letx -g foo -s bar`.  
**Perintah:** `letx -g foo -s bar`  
**Hasil yang Diharapkan:** Kode keluar 2 dan pesan konflik.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-020 — Argumen yang kurang
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi penanganan argumen yang hilang.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `letx -g`.
2. Jalankan `letx -xs`.  
**Perintah:** `letx -g`  
**Hasil yang Diharapkan:** Kode keluar 2.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-021 — Subperintah lama (legacy) dihapus
**Kategori:** CLI  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi perintah lama ditolak.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `letx search browser`.
2. Jalankan `letx update`.
3. Jalankan `letx get dinit`.
4. Jalankan `letx info dinit`.  
**Perintah:** `letx search browser`  
**Hasil yang Diharapkan:** Semua perintah legacy ditolak dengan exit code 2.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:** Subcommand legacy dihapus pada pembaruan 2027-01-01; verifikasi otomatis ada di `tests/test_cli.py`.

## 5. Pengujian Manajemen Konfigurasi

### TEST-030 — Pembuatan konfigurasi default
**Kategori:** Configuration  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi pembuatan konfigurasi default.  
**Prasyarat:** Direktori home sementara.  
**Prosedur Pengujian:**
1. Hapus `~/.config/letx/conf/letx.conf`.
2. Jalankan perintah apa pun yang membutuhkan konfigurasi.  
**Perintah:** `HOME=/tmp/letx-test letx -l repos`  
**Hasil yang Diharapkan:** Konfigurasi default dibuat di `~/.config/letx/conf/letx.conf` tanpa menimpa file yang sudah ada; config lama di `~/.config/letx/letx.conf` dipindahkan otomatis.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-031 — TOML tidak valid
**Kategori:** Configuration  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi kegagalan yang aman pada TOML yang tidak valid.  
**Prasyarat:** File konfigurasi sementara.  
**Prosedur Pengujian:**
1. Tulis TOML yang tidak valid ke jalur konfigurasi.
2. Jalankan `letx -l repos`.  
**Perintah:** `HOME=/tmp/letx-test letx -l repos`  
**Hasil yang Diharapkan:** ConfigError disertai kolom (*field*) dan petunjuk; kode keluar 1.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-032 — Deteksi otomatis backend
**Kategori:** Configuration  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi deteksi otomatis jalur backend.  
**Prasyarat:** Backend tersedia.  
**Prosedur Pengujian:**
1. Atur `xbps_src.path = "AUTO-DETECT"`.
2. Jalankan `letx -xs show mcpelauncher`.  
**Perintah:** `letx -xs show mcpelauncher`  
**Hasil yang Diharapkan:** Backend terdeteksi dan berjalan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-033 — Migrasi basis data lama
**Kategori:** Configuration  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi migrasi basis data lama.  
**Prasyarat:** File lama `~/.config/letx/db/packages.json`.  
**Prosedur Pengujian:**
1. Tempatkan file lama.
2. Jalankan `letx -l`.  
**Perintah:** `letx -l`  
**Hasil yang Diharapkan:** File disalin tanpa menimpa atau menghapus.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 6. Pengujian Manajemen Repositori

### TEST-040 — Sinkronisasi resmi dan VUR
**Kategori:** Repository  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi sinkronisasi repositori resmi dan VUR.  
**Prasyarat:** Akses jaringan, home sementara.  
**Prosedur Pengujian:**
1. Jalankan `letx -Sy`.  
**Perintah:** `letx -Sy`  
**Hasil yang Diharapkan:** `void_repo` dan `vur` diperbarui tanpa kegagalan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-041 — Sinkronisasi repositori eksternal
**Kategori:** Repository  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi sinkronisasi GitHub eksternal.  
**Prasyarat:** Repositori eksternal telah dikonfigurasi.  
**Prosedur Pengujian:**
1. Tambahkan repositori eksternal ke konfigurasi.
2. Jalankan `letx -Sy`.  
**Perintah:** `letx -Sy`  
**Hasil yang Diharapkan:** Repositori eksternal diperbarui atau kegagalan jelas.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-042 — Pencarian offline
**Kategori:** Repository  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi pencarian dari cache.  
**Prasyarat:** Cache telah disinkronkan.  
**Prosedur Pengujian:**
1. Putuskan jaringan.
2. Jalankan `letx -s browser`.  
**Perintah:** `letx -s browser`  
**Hasil yang Diharapkan:** Hasil berasal dari cache tanpa jaringan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-043 — Basis data tidak ada
**Kategori:** Repository  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi penanganan basis data yang hilang.  
**Prasyarat:** Tidak ada `packages.json`.  
**Prosedur Pengujian:**
1. Jalankan `letx -s browser`.  
**Perintah:** `letx -s browser`  
**Hasil yang Diharapkan:** Pesan basis data tidak ditemukan yang jelas dan kode keluar 1.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-044 — Pemisahan biner dan sumber
**Kategori:** Repository  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi pembedaan biner/sumber.  
**Prasyarat:** Cache telah disinkronkan.  
**Prosedur Pengujian:**
1. Jalankan `letx -i dinit`.  
**Perintah:** `letx -i dinit`  
**Hasil yang Diharapkan:** Menampilkan keduanya (biner dan sumber) jika tersedia.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-045 — Mengambil paket khusus biner
**Kategori:** Repository  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi paket biner tidak diunduh sebagai sumber.  
**Prasyarat:** Cache telah disinkronkan.  
**Prosedur Pengujian:**
1. Jalankan `letx -g dinit` jika hanya biner yang ada.  
**Perintah:** `letx -g dinit`  
**Hasil yang Diharapkan:** Error yang menjelaskan paket hanya tersedia dalam bentuk biner.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-046 — Pelestarian cache saat sinkronisasi gagal
**Kategori:** Repository  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi sinkronisasi yang gagal tetap mempertahankan cache lama.  
**Prasyarat:** Cache valid dan konfigurasi repositori tidak valid.  
**Prosedur Pengujian:**
1. Konfigurasikan URL eksternal yang tidak valid.
2. Jalankan `letx -Sy`.  
**Perintah:** `letx -Sy`  
**Hasil yang Diharapkan:** Kegagalan dilaporkan; cache lama tetap ada.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 7. Pengujian Backend XBPS-SRC

### TEST-050 — Validasi backend
**Kategori:** Backend  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi validasi jalur dan file eksekusi backend.  
**Prasyarat:** Backend valid.  
**Prosedur Pengujian:**
1. Jalankan `letx -xs show mcpelauncher`.  
**Perintah:** `letx -xs show mcpelauncher`  
**Hasil yang Diharapkan:** Backend berjalan atau melaporkan error yang jelas.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-051 — Backend dinonaktifkan
**Kategori:** Backend  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi penanganan backend yang dinonaktifkan.  
**Prasyarat:** `xbps_src.enabled = false`.  
**Prosedur Pengujian:**
1. Jalankan `letx -xs show mcpelauncher`.  
**Perintah:** `letx -xs show mcpelauncher`  
**Hasil yang Diharapkan:** Kode keluar 3; tidak ada subproses yang dijalankan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-052 — Operasi tidak didukung
**Kategori:** Backend  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi daftar izin (*allowlist*) operasi.  
**Prasyarat:** Backend valid.  
**Prosedur Pengujian:**
1. Jalankan `letx -xs zap`.  
**Perintah:** `letx -xs zap`  
**Hasil yang Diharapkan:** Kode keluar 2 dan daftar operasi yang didukung.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-053 — Materialisasi template
**Kategori:** Backend  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi materialisasi template yang aman.  
**Prasyarat:** Backend sementara dan template sumber.  
**Prosedur Pengujian:**
1. Materialisasikan contoh template melalui API backend.
2. Periksa `srcpkgs/<pkg>/template`.  
**Perintah:** `python3 -c "from letx.src import backend; ..."`  
**Hasil yang Diharapkan:** File disalin dan manifes dicatat.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-054 — Konflik template tidak terkelola
**Kategori:** Backend  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi template yang tidak terkelola tidak ditimpa.  
**Prasyarat:** Template tidak terkelola yang sudah ada.  
**Prosedur Pengujian:**
1. Buat `srcpkgs/foo/template` yang tidak terkelola.
2. Coba lakukan materialisasi untuk `foo`.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** Error konflik; file yang ada tidak berubah.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-055 — Penggantian template terkelola
**Kategori:** Backend  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi template yang terkelola dapat diganti.  
**Prasyarat:** Template terkelola.  
**Prosedur Pengujian:**
1. Materialisasikan paket yang sama dua kali.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** Materialisasi kedua berhasil dan memperbarui manifes.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-056 — Penolakan pelarian symlink
**Kategori:** Backend  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi penolakan symlink yang tidak aman.  
**Prasyarat:** Pohon sumber dengan symlink yang mengarah keluar.  
**Prosedur Pengujian:**
1. Buat symlink yang menunjuk ke luar direktori sumber.
2. Coba lakukan materialisasi.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** BackendError dan tidak ada target parsial.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-057 — Penanganan batas waktu (timeout)
**Kategori:** Backend  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi konversi batas waktu.  
**Prasyarat:** Perintah backend yang menggantung (*hang*).  
**Prosedur Pengujian:**
1. Jalankan backend dengan timeout kecil.  
**Perintah:** Memerlukan pemanggilan API Python dengan `timeout`.  
**Hasil yang Diharapkan:** BackendError, tidak crash.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 8. Pengujian Dependency Resolver

### TEST-060 — Dependensi langsung
**Kategori:** Resolver  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi parsing dependensi langsung.  
**Prasyarat:** Cache repositori.  
**Prosedur Pengujian:**
1. Resolusi paket dengan dependensi yang diketahui.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** Dependensi langsung tercantum.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-061 — Dependensi transitif
**Kategori:** Resolver  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi resolusi rekursif.  
**Prasyarat:** Cache repositori.  
**Prosedur Pengujian:**
1. Resolusi paket dengan dependensi bersarang.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** Dependensi transitif disertakan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-062 — Dependensi yang hilang
**Kategori:** Resolver  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi pelaporan dependensi yang hilang.  
**Prasyarat:** Cache repositori.  
**Prosedur Pengujian:**
1. Resolusi paket dengan dependensi yang tidak tersedia.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** Dependensi yang hilang dilaporkan, tidak crash.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-063 — Dependensi melingkar (circular)
**Kategori:** Resolver  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi deteksi siklus.  
**Prasyarat:** Cache repositori dengan siklus.  
**Prosedur Pengujian:**
1. Resolusi paket dengan dependensi melingkar.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** Siklus dilaporkan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-064 — Klasifikasi biner vs sumber
**Kategori:** Resolver  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi klasifikasi jenis dependensi.  
**Prasyarat:** Cache repositori.  
**Prosedur Pengujian:**
1. Resolusi `mcpelauncher-ui`.  
**Perintah:** Memerlukan pemanggilan API Python.  
**Hasil yang Diharapkan:** `mcpelauncher` sebagai sumber, dependensi Qt sebagai biner.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 9. Pengujian Integrasi

### TEST-070 — CLI ke konfigurasi
**Kategori:** Integration  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi pemuatan konfigurasi melalui CLI.  
**Prasyarat:** Home sementara.  
**Prosedur Pengujian:**
1. Jalankan `letx -l repos` dengan konfigurasi sementara.  
**Perintah:** `HOME=/tmp/letx-test letx -l repos`  
**Hasil yang Diharapkan:** Repositori terdaftar tanpa error.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-071 — Repositori ke persiapan backend
**Kategori:** Integration  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi pengambilan sumber lalu materialisasi.  
**Prasyarat:** Paket ter-cache dan backend sementara.  
**Prosedur Pengujian:**
1. Ambil template sumber.
2. Materialisasikan ke dalam backend.  
**Perintah:** Memerlukan CLI dan API Python.  
**Hasil yang Diharapkan:** Template ada di `srcpkgs/` dan manifes diperbarui.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-072 — Dependency resolver ke materialisasi
**Kategori:** Integration  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi output resolver dapat memandu persiapan.  
**Prasyarat:** Cache repositori dan backend sementara.  
**Prosedur Pengujian:**
1. Resolusi `mcpelauncher-ui`.
2. Siapkan template sumber yang teridentifikasi.  
**Perintah:** Memerlukan API Python.  
**Hasil yang Diharapkan:** Template sumber dimaterialisasikan; dependensi biner teridentifikasi.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 10. Pengujian Penanganan Error dan Pemulihan

### TEST-080 — Jaringan terputus
**Kategori:** Error Handling  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi penanganan kegagalan sinkronisasi.  
**Prasyarat:** Tidak ada jaringan.  
**Prosedur Pengujian:**
1. Jalankan `letx -Sy` secara offline.  
**Perintah:** `letx -Sy`  
**Hasil yang Diharapkan:** Kegagalan jelas dan cache tetap terjaga.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-081 — Konfigurasi rusak
**Kategori:** Error Handling  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi penanganan konfigurasi rusak.  
**Prasyarat:** File konfigurasi tidak valid.  
**Prosedur Pengujian:**
1. Tulis TOML tidak valid.
2. Jalankan `letx -l repos`.  
**Perintah:** `letx -l repos`  
**Hasil yang Diharapkan:** Error jelas dan kode keluar 1.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-082 — Operasi terinterupsi
**Kategori:** Error Handling  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi penanganan interupsi.  
**Prasyarat:** Sinkronisasi yang berjalan lama.  
**Prosedur Pengujian:**
1. Mulai `letx -Sy`.
2. Interupsi dengan Ctrl+C.  
**Perintah:** `letx -Sy`  
**Hasil yang Diharapkan:** Proses berhenti tanpa merusak cache yang ada.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-083 — Template tidak valid
**Kategori:** Error Handling  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi penanganan template tidak valid.  
**Prasyarat:** Cache repositori.  
**Prosedur Pengujian:**
1. Resolusi atau materialisasikan paket dengan template tidak valid.  
**Perintah:** Memerlukan pemanggilan API.  
**Hasil yang Diharapkan:** Error jelas atau dilewati dengan peringatan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 11. Pengujian Keamanan dan Keselamatan Sistem

### TEST-090 — Ketahanan terhadap shell injection
**Kategori:** Security  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi argumen yang diteruskan tidak ditafsirkan oleh shell.  
**Prasyarat:** Backend valid.  
**Prosedur Pengujian:**
1. Jalankan `letx -xs show 'foo; rm -rf /'`.  
**Perintah:** `letx -xs show 'foo; rm -rf /'`  
**Hasil yang Diharapkan:** Argumen diperlakukan sebagai literal; tidak ada eksekusi shell.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-091 — Path traversal
**Kategori:** Security  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi penolakan path traversal.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `letx -g ../etc/passwd`.  
**Perintah:** `letx -g ../etc/passwd`  
**Hasil yang Diharapkan:** Kode keluar 2.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-092 — Penolakan byte NUL
**Kategori:** Security  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi penolakan byte NUL.  
**Prasyarat:** Shell Python.  
**Prosedur Pengujian:**
1. Panggil argumen yang mengandung byte NUL.  
**Perintah:** Memerlukan pemanggilan Python.  
**Hasil yang Diharapkan:** Error penggunaan (*usage error*).  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-093 — Input repositori tidak tepercaya
**Kategori:** Security  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi metadata repositori yang tidak aman ditolak.  
**Prasyarat:** Konfigurasi dan cache sementara.  
**Prosedur Pengujian:**
1. Sisipkan metadata repositori yang tidak valid.
2. Jalankan sinkronisasi atau pencarian.  
**Perintah:** `letx -Sy`  
**Hasil yang Diharapkan:** Error validasi; tidak ada operasi file yang tidak aman.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-094 — Perlindungan template tidak terkelola
**Kategori:** Security  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi template yang tidak terkelola tetap terlindungi.  
**Prasyarat:** Template tidak terkelola.  
**Prosedur Pengujian:**
1. Coba lakukan materialisasi di atas template yang tidak terkelola.  
**Perintah:** Memerlukan API Python.  
**Hasil yang Diharapkan:** Error konflik; file tetap ada.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 12. Pengujian Performa dan Sumber Daya

### TEST-100 — Waktu startup CLI
**Kategori:** Performance  
**Prioritas:** Rendah  
**Tujuan:** Mengukur waktu startup.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `time letx --version`.  
**Perintah:** `time letx --version`  
**Hasil yang Diharapkan:** Waktu startup yang wajar.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-101 — Durasi sinkronisasi
**Kategori:** Performance  
**Prioritas:** Sedang  
**Tujuan:** Mengukur durasi sinkronisasi repositori.  
**Prasyarat:** Akses jaringan.  
**Prosedur Pengujian:**
1. Ukur waktu `letx -Sy`.  
**Perintah:** `time letx -Sy`  
**Hasil yang Diharapkan:** Selesai dalam waktu yang dapat diterima.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-102 — Pohon dependensi besar
**Kategori:** Performance  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi resolver pada set dependensi besar.  
**Prasyarat:** Cache repositori.  
**Prosedur Pengujian:**
1. Resolusi paket dengan banyak dependensi.  
**Perintah:** Memerlukan API Python.  
**Hasil yang Diharapkan:** Selesai tanpa penggunaan memori berlebihan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 13. Pengujian End-to-End

### TEST-110 — Inisialisasi dan inspeksi
**Kategori:** End-to-End  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi alur kerja dasar.  
**Prasyarat:** Home sementara.  
**Prosedur Pengujian:**
1. Jalankan `letx -l repos`.
2. Jalankan `letx -Sy`.
3. Jalankan `letx -s browser`.  
**Perintah:** `letx -l repos`  
**Hasil yang Diharapkan:** Konfigurasi, sinkronisasi, dan pencarian berfungsi.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-111 — Alur kerja mcpelauncher-ui
**Kategori:** End-to-End  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi alur kerja contoh paket tanpa build.  
**Prasyarat:** Cache repositori dan backend sementara.  
**Prosedur Pengujian:**
1. Cari `mcpelauncher-ui`.
2. Tampilkan info.
3. Resolusi dependensi.
4. Siapkan template.  
**Perintah:** `letx -s mcpelauncher-ui`  
**Hasil yang Diharapkan:** Pencarian, info, resolusi, dan persiapan berhasil.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-112 — Konsistensi operasi berulang
**Kategori:** End-to-End  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi operasi berulang tetap konsisten.  
**Prasyarat:** Backend sementara.  
**Prosedur Pengujian:**
1. Materialisasikan template terkelola yang sama dua kali.  
**Perintah:** Memerlukan API Python.  
**Hasil yang Diharapkan:** Operasi kedua berhasil dan memperbarui manifes.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-113 — Instalasi sistem dengan setup.sh (PEP 517)
**Kategori:** End-to-End  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi `setup.sh` membangun wheel dengan `python3-pep517` dan memasang Let-X.  
**Prasyarat:** VM sekali pakai atau akses root, checkout proyek, Python 3.11+, `xbps-install` atau tool build sudah terpasang.  
**Prosedur Pengujian:**
1. Jalankan dari root repositori: `./setup.sh --install`.
2. Amati permintaan password `sudo` bila dijalankan sebagai user biasa.
3. Verifikasi perintah `letx` dan versinya.  
**Perintah:** `./setup.sh --install`  
**Hasil yang Diharapkan:** Wheel dibangun dengan `python3 -m build --no-isolation --wheel`, dipasang dengan `python3 -m installer --destdir / --no-compile-bytecode`, lalu `letx --version` mencetak `Let-X 1.1.0` dan exit 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:** Memerlukan VM/root; jangan uji instalasi pada host utama tanpa rencana pemulihan.

### TEST-114 — Instalasi sistem dengan setup (Python)
**Kategori:** End-to-End  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi skrip Python `setup` melakukan instalasi yang sama.  
**Prasyarat:** VM sekali pakai atau akses root, checkout proyek, Python 3.11+.  
**Prosedur Pengujian:**
1. Jalankan dari root repositori: `./setup --install`.
2. Amati permintaan password `sudo` bila dijalankan sebagai user biasa.
3. Verifikasi `command -v letx` dan `letx --version`.  
**Perintah:** `./setup --install`  
**Hasil yang Diharapkan:** Build wheel dan instalasi berhasil dengan perintah PEP 517 yang sama; `letx --version` mencetak `Let-X 1.1.0` dan exit 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:** Memerlukan VM/root.

### TEST-115 — Perilaku root dan password installer
**Kategori:** End-to-End  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi skrip menjalankan ulang dirinya sebagai root dan meminta password saat dijalankan sebagai user biasa.  
**Prasyarat:** VM sekali pakai, user normal dengan `sudo`, checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `./setup.sh` tanpa argumen sebagai user normal.
2. Batalkan permintaan password dan pastikan tidak ada perubahan sistem.
3. Jalankan `./setup` tanpa argumen sebagai user normal, lalu ulangi.
4. Dengan password yang benar, pastikan aksi default adalah instalasi.  
**Perintah:** `./setup.sh` atau `./setup`  
**Hasil yang Diharapkan:** Muncul pesan bahwa root diperlukan dan prompt password `sudo`; pembatalan tidak mengubah sistem; autentikasi menjalankan instalasi sebagai root.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:** Uji hanya di VM sekali pakai.

### TEST-116 — Pemasangan otomatis build tool PEP 517
**Kategori:** End-to-End  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi `xbps-install` dipakai saat build tool belum tersedia.  
**Prasyarat:** VM sekali pakai dengan `xbps-install`, jaringan, dan salah satu dari `python3-build`, `python3-installer`, `python3-setuptools`, atau `python3-wheel` sengaja belum terpasang.  
**Prosedur Pengujian:**
1. Di VM, hapus salah satu build tool (misalnya `python3-build`).
2. Jalankan `./setup.sh --install` sebagai root.
3. Amati pesan dan pemasangan paket, lalu verifikasi instalasi.  
**Perintah:** `./setup.sh --install`  
**Hasil yang Diharapkan:** Skrip menjalankan `xbps-install -Sy python3-build python3-installer python3-setuptools python3-wheel`, lalu build dan instalasi berhasil.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:** Operasi ini mengubah paket sistem; wajib VM sekali pakai.

### TEST-117 — Uninstalasi melalui setup.sh atau setup
**Kategori:** End-to-End  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi uninstall hanya menghapus file Let-X yang tercatat di `RECORD`.  
**Prasyarat:** Let-X terpasang melalui `setup.sh` atau `setup` di VM/root.  
**Prosedur Pengujian:**
1. Jalankan `./setup.sh --uninstall` atau `./setup --uninstall`.
2. Periksa `command -v letx` dan file konfigurasi `~/.config/letx`.  
**Perintah:** `./setup.sh --uninstall`  
**Hasil yang Diharapkan:** File yang tercatat di `RECORD` dihapus, perintah `letx` tidak lagi ditemukan, `~/.config/letx` tetap ada, dan exit code 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:** Memerlukan VM/root.

### TEST-118 — Uninstalasi dengan clean-config
**Kategori:** End-to-End  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi `--clean-config` menghapus direktori konfigurasi pengguna.  
**Prasyarat:** Let-X terpasang dan `~/.config/letx` berisi konfigurasi/template di VM/root.  
**Prosedur Pengujian:**
1. Jalankan `./setup.sh --uninstall --clean-config` atau `./setup --uninstall --clean-config`.
2. Periksa keberadaan `~/.config/letx`.  
**Perintah:** `./setup.sh --uninstall --clean-config`  
**Hasil yang Diharapkan:** Paket dihapus, direktori `~/.config/letx` dihapus, dan exit code 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:** Memerlukan VM/root.

## 14. Pengujian Regresi

### TEST-120 — Regresi dependensi N/A
**Kategori:** Regression  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi `N/A` tidak di-parse sebagai dependensi.  
**Prasyarat:** Contoh template.  
**Prosedur Pengujian:**
1. Parse template `mcpelauncher`.  
**Perintah:** `python3 -c "from letx.src.utility import parse_template; print(parse_template(open('Freebuff/sample/mcpelauncher/template').read()).get('checkdepends'))"`  
**Hasil yang Diharapkan:** `N/A` tidak dikonversi menjadi paket `N`.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-121 — Regresi CLI Fase 3
**Kategori:** Regression  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi kontrak CLI tetap utuh.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Jalankan `python3 -m unittest discover -s tests`.  
**Perintah:** `python3 -m unittest discover -s tests`  
**Hasil yang Diharapkan:** 114 pengujian lulus.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-122 — Migrasi konfigurasi ke lokasi baru
**Kategori:** Configuration  
**Prioritas:** Kritis  
**Tujuan:** Memverifikasi konfigurasi dipindahkan dari `~/.config/letx/letx.conf` ke `~/.config/letx/conf/letx.conf`.  
**Prasyarat:** HOME sementara berisi `~/.config/letx/letx.conf`.  
**Prosedur Pengujian:**
1. Siapkan config lama di HOME sementara.
2. Jalankan `letx -lr` atau `letx -l repos`.
3. Periksa lokasi file.  
**Perintah:** `HOME=/tmp/letx-test letx -lr`  
**Hasil yang Diharapkan:** Config lama pindah ke `~/.config/letx/conf/letx.conf`; file lama tidak ada lagi; isi dipertahankan.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-123 — Pilihan repositori pada `-g`
**Kategori:** Repository  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi `letx -g <pkg> -r <repo>` memilih repositori yang diminta dan menampilkan asal package.  
**Prasyarat:** Cache repositori berisi package source di lebih dari satu repositori.  
**Prosedur Pengujian:**
1. Jalankan `letx -g <pkg> -r <repo>`.
2. Periksa pesan output.  
**Perintah:** `letx -g obsidian -r osowoso`  
**Hasil yang Diharapkan:** Template diambil dari repositori yang dipilih; output memuat "Getting" dan "from repository '<repo>'". Repositori tidak dikenal menghasilkan exit code 2.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-124 — Tambah repositori eksternal
**Kategori:** Repository  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi `letx -dr <repo>` menambahkan repositori ke konfigurasi.  
**Prasyarat:** HOME sementara.  
**Prosedur Pengujian:**
1. Jalankan `letx -dr https://github.com/owner/repo`.
2. Jalankan `letx -dr nama=https://github.com/owner/repo2`.
3. Periksa `~/.config/letx/conf/letx.conf`.  
**Perintah:** `letx -dr https://github.com/owner/repo`  
**Hasil yang Diharapkan:** Entri `[[external.repositories]]` ditambahkan dengan priority berikutnya; nama/URL duplikat dan URL non-GitHub ditolak.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-125 — Daftar repositori melalui `-lr`
**Kategori:** Repository  
**Prioritas:** Sedang  
**Tujuan:** Memverifikasi `letx -lr` dan `letx --list-repo` menampilkan repositori.  
**Prasyarat:** Konfigurasi tersedia.  
**Prosedur Pengujian:**
1. Jalankan `letx -lr`.
2. Jalankan `letx --list-repo`.  
**Perintah:** `letx -lr`  
**Hasil yang Diharapkan:** Tabel repositori VUR, Void resmi, dan eksternal tampil; exit code 0.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-126 — Shorthand `-xs <package>`
**Kategori:** CLI  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi `letx -xs <pkg>` tidak ditolak sebagai operasi tidak didukung.  
**Prasyarat:** Backend valid dan template package tersedia di `letx/backend/srcpkgs/`.  
**Prosedur Pengujian:**
1. Jalankan `letx -xs obsidian`.
2. Jalankan `letx -xs blocaled`.  
**Perintah:** `letx -xs obsidian`  
**Hasil yang Diharapkan:** Argumen dipetakan ke `pkg obsidian` lalu diteruskan ke `xbps-src`; `-xs <pkg>` dengan nama package valid tidak menghasilkan error "unsupported operation". Template lokal yang sudah diunduh lewat `-g` dimaterialisasikan otomatis ke `letx/backend/srcpkgs/<pkg>/`.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

### TEST-127 — Backend tanpa ketergantungan `.github`
**Kategori:** Backend  
**Prioritas:** Tinggi  
**Tujuan:** Memverifikasi backend hanya memakai komponen runtime yang diperlukan.  
**Prasyarat:** Checkout proyek.  
**Prosedur Pengujian:**
1. Periksa isi `letx/backend/`.
2. Periksa isi `letx/backend/srcpkgs/`.
3. Jalankan audit backend.  
**Perintah:** `ls letx/backend/srcpkgs`  
**Hasil yang Diharapkan:** Tidak ada `.github`, `common/travis`, atau `common/container`; `srcpkgs/` hanya berisi `base-chroot`, `base-files`, dan `xbps-triggers`; audit backend melaporkan valid.  
**Hasil Aktual:**  
**Status:** [ ] PASS [ ] FAIL [ ] NOT TESTED [ ] BLOCKED  
**Catatan:**

## 15. Ringkasan Akhir Pengujian

| Kategori | Total Pengujian | Lulus | Gagal | Belum Diuji |
|---|---:|---:|---:|---:|
| Environment | 3 |  |  |  |
| CLI | 13 |  |  |  |
| Configuration | 5 |  |  |  |
| Repository | 10 |  |  |  |
| Backend | 9 |  |  |  |
| Resolver | 5 |  |  |  |
| Integration | 3 |  |  |  |
| Error Handling | 4 |  |  |  |
| Security | 5 |  |  |  |
| Performance | 3 |  |  |  |
| End-to-End | 9 |  |  |  |
| Regression | 2 |  |  |  |

## 16. Addendum Verifikasi Otomatis (2027-01-01)

Perubahan yang diverifikasi tanpa build nyata:

```bash
python3 -m unittest discover -s tests
python3 -m compileall -q letx/src letx/main.py letx/__init__.py
PYTHONPATH=. python3 letx/main.py --help
PYTHONPATH=. python3 letx/main.py --version
```

Hasil:

- 114 unit test lulus (`OK`).
- Compile lulus.
- Help menampilkan `-r/--repo`, `-dr/--add-repo`, `-lr/--list-repo`, dan contoh `-xs <package>`; versi mencetak `Let-X 1.1.0`.
- Smoke test HOME sementara: `-lr` berhasil, `-dr` menambah repo priority 4, `-lr` menampilkan repo baru, `letx get dinit` ditolak dengan exit 2, dan config dibuat di `~/.config/letx/conf/letx.conf`.
- Audit backend: valid; `srcpkgs/` hanya berisi `base-chroot`, `base-files`, `xbps-triggers`; `xbps-src show base-chroot` exit 0.
- Pemetaan argumen `-xs obsidian` menjadi `('pkg', 'obsidian')` terverifikasi.

Belum diuji: build nyata dengan `xbps-src`, instalasi sistem, dan sinkronisasi jaringan.

## 17. Addendum v2.0.0 (2027-01-01)

Perubahan yang diverifikasi:

- Versi: `letx --version` mencetak `Let-X 2.0.0` setelah instalasi ulang.
- Repositori: `letx -lr` hanya menampilkan `vur` (source), `void_repo` (binary), dan `osowoso` (external, priority 1).
- Uninstall/install: `./setup.sh --uninstall --clean-config` lalu `./setup.sh --install` selesai dengan exit 0; binary di `/usr/bin/letx`.
- Test: `python3 -m unittest discover -s tests` lulus 114 test.
- Sync: `letx -Sy` berhasil untuk tiga repositori.
- Download template: `letx -g obsidian -r vur` dan `letx -g blocaled -r osowoso` berhasil.
- Build nyata: `./letx/backend/xbps-src binary-bootstrap` berhasil; `letx -xs obsidian` dan `letx -xs blocaled` keluar dengan kode 0.
- Artefak: `letx/backend/hostdir/binpkgs/dev/obsidian-1.15.1_1.x86_64.xbps` (112 MB) dan `blocaled-0.7_1.x86_64.xbps` (36 KB); keduanya terbaca oleh `xbps-query -R`.

Catatan: jalankan dari root repositori agar `AUTO-DETECT` menemukan `./letx/backend`, atau set `xbps_src.path` eksplisit di `~/.config/letx/conf/letx.conf`.

## 18. Addendum Distribusi Backend dan Instalasi Pipa (2027-01-02)

Perubahan yang diverifikasi:

- `sh -n setup.sh` lulus; `setup.sh` kompatibel `sh`/dash dan mendukung mode lokal serta pipa.
- `python3 -m unittest discover -s tests` lulus 124 test, termasuk 10 test baru di `tests/test_distribution.py` untuk payload backend, izin direktori `0755`, penanda versi, deteksi backend sistem, workspace user, wheel tanpa `tests`, `.gitignore`, dan bootstrap pipa memakai arsip lokal.
- Reinstall lewat `./setup.sh --install` sekarang berhasil di atas instalasi lama: file wheel lama dihapus lalu wheel baru dipasang. Sebelum perbaikan, `installer` gagal karena `/usr/bin/letx` sudah ada.
- `/usr/share/letx/backend` terpasang dengan mode `0755`; `xbps-src` executable dan `.letx-version` berisi `2.0.0`.
- `letx -xs list` dari `/tmp` berhasil (exit 0) dan membuat workspace `~/.local/share/letx/backend` dengan `xbps-src` executable, `.letx-version`, `common`, `etc`, `srcpkgs`, `masterdir-x86_64`, dan `hostdir`.
- `letx --version` mencetak `Let-X 2.0.0`; `/usr/lib/python3.14/site-packages/tests` tidak ada setelah uninstall/install.

Catatan: one-liner `curl ... | sudo sh` pada URL GitHub `main` memerlukan commit dan push ke `main` terlebih dahulu. Verifikasi unit test memakai `LETX_ARCHIVE_URL` lokal; branch `main` remote saat verifikasi masih berisi `setup.sh` lama.

## 19. Addendum Runtime User dan Info Binary (2027-01-02)

Perubahan yang diverifikasi:

- System: `/usr/share/letx/backend` hanya berisi backend statis, termasuk `srcpkgs/xbps-triggers`, `srcpkgs/base-files`, dan `srcpkgs/base-chroot`; tidak ada `hostdir`/`masterdir*`.
- User: `~/.config/letx/conf/hostdir/` dan `~/.config/letx/conf/masterdir-x86_64/` dibuat dan dipakai; `letx/backend/` tidak lagi memiliki `hostdir`/`masterdir-x86_64`.
- `xbps-src` menerima `-m ~/.config/letx/conf/masterdir-x86_64 -H ~/.config/letx/conf/hostdir`; unit test memverifikasi argumen dan pembuatan direktori.
- Build nyata `letx -xs pkg base-files -n` exit 0 dan mencetak `✔ Binary package 'base-files' created at: /home/gh0st4n/.config/letx/conf/hostdir/binpkgs/dev/base-files-0.147_1.x86_64.xbps`. File `.xbps` ada di path tersebut.
- Build `letx -xs pkg blocaled` gagal sebelum tahap build karena update repo host melaporkan `Truncated tar archive detected while reading data` dan `pkg-config` tidak ditemukan di masterdir; ini kegagalan jaringan/repo host, bukan Let-X. Artefak lama `blocaled-0.7_1.x86_64.xbps` tetap ada di `~/.config/letx/conf/hostdir/binpkgs/dev/`.
- `python3 -m unittest discover -s tests` lulus 128 test; `compileall` lulus.

Catatan: masterdir baru perlu di-bootstrap ke path user, misalnya `./letx/backend/xbps-src -m ~/.config/letx/conf/masterdir-x86_64 -H ~/.config/letx/conf/hostdir binary-bootstrap`.