# LET-X — MASTER DEVELOPMENT PROMPT
## VUR Helper | XBPS-SRC Integration | Repository & Dependency Management

## 1. Project Overview

Saya sedang mengembangkan Let-X, sebuah Void User Repository (VUR) Helper Tool berbasis Python untuk Void Linux.

Let-X dikembangkan oleh T4n Labs dengan tujuan mengintegrasikan:

- VUR sebagai repository package utama.
- Void Official Repository sebagai sumber binary package.
- External Repositories sebagai sumber package tambahan.
- XBPS-SRC sebagai backend build system.
- Dependency Resolver untuk pengelolaan dependency lintas repository.

Tujuan utama adalah menghasilkan package manager helper yang modular, stabil, efisien, dan kompatibel dengan ekosistem Void Linux.

Let-X bukan sekadar package downloader. Let-X harus mampu mengelola source package dari berbagai repository dan mempersiapkannya untuk dibangun menggunakan mekanisme resmi XBPS-SRC.

---

## 2. Project Directory & Reference Files

### Root project

```text
Let-X_Dev/
├── Freebuff/
│   ├── mcpelauncher/
│   │   └── template
│   ├── mcpelauncher-ui/
│   │   └── template
│   ├── PROMPT.md
│   ├── REPORT.md
│   ├── tree.txt
│   └── LetX.md
│
├── letx/
│   ├── __init__.py
│   ├── backend/
│   │   └── [VOID-PACKAGES SOURCE CODE]
│   └── [LET-X SOURCE CODE]
│
└── [PROJECT FILES]
```

Catatan penting:

`letx/backend/` merupakan root repository `void-packages`.

Struktur backend yang benar:

```text
letx/backend/
├── xbps-src
├── common/
├── etc/
├── srcpkgs/
├── ...
```

JANGAN menggunakan:

```text
letx/backend/void-packages/
```

Jangan membuat direktori `void-packages` tambahan di dalam `backend`.

### Freebuff — External References

Seluruh informasi, referensi, hasil riset, dan bahan pengembangan eksternal berada di:

```text
./Freebuff/
```

Sebelum melakukan implementasi, pelajari seluruh file relevan di direktori tersebut.

Prioritaskan:

| File | Kegunaan |
|---|---|
| `Freebuff/LetX.md` | Master development prompt |
| `Freebuff/PROMPT.md` | Referensi prompt dan rencana pengembangan sebelumnya |
| `Freebuff/REPORT.md` | Hasil riset teknis void-packages dan xbps-src |
| `Freebuff/tree.txt` | Struktur direktori aktual project |
| `Freebuff/mcpelauncher/template` | Contoh source package |
| `Freebuff/mcpelauncher-ui/template` | Contoh source package dengan dependency eksternal |

Ketentuan:

1. Baca semua referensi relevan sebelum melakukan perubahan.
2. Gunakan `tree.txt` sebagai acuan struktur aktual.
3. Gunakan `REPORT.md` sebagai referensi teknis backend.
4. Gunakan kedua template untuk memahami dependency resolution.
5. Jangan menganggap isi referensi selalu mencerminkan kondisi source code terbaru.
6. Verifikasi seluruh informasi terhadap implementasi aktual.
7. Jika terdapat konflik informasi, prioritaskan source code aktual dan dokumentasikan perbedaannya.

`Freebuff/` adalah direktori referensi. Jangan menghapus atau memodifikasi bahan riset dan template di dalamnya selama implementasi tanpa persetujuan.

Master prompt ini disimpan di `Freebuff/LetX.md`.

---

## 3. Execution Rules

Sebelum melakukan perubahan:

1. Audit keseluruhan source code Let-X.
2. Pelajari hubungan antar-module.
3. Identifikasi fitur yang sudah berjalan.
4. Identifikasi fitur yang belum selesai.
5. Identifikasi bug dan potensi konflik.
6. Audit integrasi backend.
7. Susun rencana implementasi.

Jangan menulis ulang project dari awal.

Jangan membuat module duplikat.

Pertahankan fitur yang sudah berjalan dengan baik.

Jangan menghapus atau memindahkan file tanpa alasan teknis yang jelas.

Setiap perubahan harus mempertimbangkan kompatibilitas dengan implementasi yang sudah tersedia.

---

## 4. CLI Restructuring

Ubah CLI Let-X dari Subcommands menjadi Short Options dan Long Options.

### Target CLI

| Short | Long | Fungsi |
|---|---|---|
| `-g` | `--get` | Mengambil package template |
| `-s` | `--search` | Mencari package |
| `-Sy` | `--Sync` | Memperbarui database dan repository |
| `-i` | `--info` | Informasi package |
| `-l` | `--list` | Daftar package |
| `-xs` | `--xbps-src` | Integrasi XBPS-SRC |
| `-v` | `--version` | Versi Let-X |
| `-h` | `--help` | Bantuan |

### Contoh

```bash
letx -g dinit
letx --get dinit

letx -s browser
letx --search browser

letx -Sy
letx --Sync

letx -i calamares
letx --info calamares

letx -l
letx --list

letx -xs chroot
letx -xs pkg mcpelauncher

letx -v
letx -h
```

Ketentuan:

- Short dan long options memiliki perilaku identik.
- Validasi argument.
- Tangani konflik argument.
- Gunakan argparse jika sesuai.
- Pastikan forwarding argument XBPS-SRC berjalan dengan benar.
- Perbarui dokumentasi help.

Pertahankan penamaan `-Sy` dan `--Sync` sesuai desain.

---

## 5. Configuration Management

Konfigurasi utama:

```text
~/.config/letx/letx.conf
```

Gunakan TOML.

Rancangan awal:

```toml
[main]
name = "Let-X"
version = "1.0.0"
architecture = "x86_64"

[paths]
config_dir = "~/.config/letx"
database_dir = "~/.config/letx/conf/db"
template_dir = "~/.config/letx"
external_dir = "~/.config/letx/add-pkgs"

[vur]
enabled = true
base_url = "https://raw.githubusercontent.com/T4n-Labs/vur/main"
api_url = "https://api.github.com/repos/T4n-Labs/vur/contents"

[void_repo]
enabled = true
url = "https://repo-default.voidlinux.org"

[xbps_src]
enabled = true
path = "AUTO-DETECT"
command = "xbps-src"

[categories]
enabled = ["core", "extra", "multilib"]

[[external.repositories]]
name = "osowoso"
url = "https://github.com/oSoWoSo/oco"
enabled = true
priority = 1

[[external.repositories]]
name = "event-horizon-vl"
url = "https://github.com/Event-Horizon-VL/blackhole-vl"
enabled = true
priority = 2

[[external.repositories]]
name = "lazylinuxos"
url = "https://github.com/lazylinuxos/lazy-repo"
enabled = true
priority = 3

[resolver]
enabled = true

priority = [
    "void_repo",
    "vur",
    "external"
]

dependencies = [
    "depends",
    "makedepends",
    "hostmakedepends",
    "checkdepends"
]
```

Ketentuan:

- Jangan hardcode konfigurasi.
- Gunakan `tomllib` atau `tomli`.
- Validasi konfigurasi.
- Gunakan `Path.expanduser()`.
- Tangani konfigurasi hilang atau rusak.
- Sediakan default configuration.
- Jangan menimpa konfigurasi pengguna tanpa persetujuan.
- Lokasi backend harus dapat dideteksi secara dinamis.

`AUTO-DETECT` merupakan konsep konfigurasi, bukan nilai yang harus diteruskan langsung ke subprocess.

---

## 6. Repository Management

### VUR

Repository utama:

```text
https://github.com/T4n-Labs/vur
```

Kategori:

- core
- extra
- multilib

Implementasikan:

1. Package discovery.
2. Package search.
3. Package information.
4. Template retrieval.
5. Files retrieval.
6. Patches retrieval.
7. Package update.
8. Database synchronization.
9. Category management.

Gunakan struktur dan metadata aktual VUR.

Jangan mengasumsikan format repository tanpa pemeriksaan.

### External Repositories

Repository contoh:

```text
https://github.com/oSoWoSo/oco
https://github.com/Event-Horizon-VL/blackhole-vl
https://github.com/lazylinuxos/lazy-repo
```

Setiap repository memiliki:

- Name.
- URL.
- Enabled.
- Priority.
- Package source location.
- Repository format.

Buat adapter jika struktur repository berbeda.

Jangan menganggap seluruh repository eksternal memiliki struktur VUR.

---

## 7. XBPS-SRC Backend Integration

### Backend Location

Lokasi backend adalah:

```text
./letx/backend/
```

Direktori ini secara langsung berisi source code `void-packages`.

Contoh:

```text
letx/backend/
├── xbps-src
├── common/
├── etc/
├── srcpkgs/
├── README.md
├── CONTRIBUTING.md
└── ...
```

JANGAN:

- Membuat `letx/backend/void-packages/`.
- Mengubah root backend tanpa alasan teknis.
- Memindahkan source code upstream ke direktori tambahan.
- Menghapus komponen inti yang diperlukan XBPS-SRC.

### Backend Integration

Let-X harus mampu:

1. Mendeteksi backend.
2. Memvalidasi executable `xbps-src`.
3. Memeriksa konfigurasi backend.
4. Menjalankan command.
5. Meneruskan argument.
6. Menangani stdout dan stderr.
7. Menangani exit code.
8. Menampilkan error yang informatif.

Contoh:

```bash
letx -xs chroot
letx -xs pkg mcpelauncher
letx -xs show mcpelauncher
```

Let-X bertindak sebagai frontend.

Jangan mengimplementasikan ulang mekanisme build yang sudah ditangani XBPS-SRC.

### Backend Cleanup

Tujuan saya adalah menjaga backend tetap bersih dan ringan dengan mengurangi template package upstream yang tidak dibutuhkan.

Namun, jangan mengosongkan `srcpkgs/`.

Berdasarkan `REPORT.md`, audit dan pertahankan:

- `srcpkgs/base-files`
- `srcpkgs/xbps-triggers`
- `common/shlibs`
- `common/repo-keys`
- `common/options.description`
- `common/scripts/parse-py-metadata.py`
- `common/environment/`
- `common/hooks/`
- `common/build-style/`
- `common/build-helper/`
- `common/wrappers/`
- `common/xbps-src/`
- `etc/defaults.conf`
- `etc/defaults.virtual`
- `etc/xbps.d/`
- `xbps-src`

Audit juga kebutuhan `base-chroot` dan bootstrap closure jika source bootstrap akan didukung.

Jangan menghapus template upstream berdasarkan nama saja.

Sebelum menghapus template, periksa dependency dan ketersediaan binary package.

Pertahankan kompatibilitas upstream.

---

## 8. Dependency Resolver

Dependency resolver merupakan salah satu fitur terpenting Let-X.

### Dependency Types

Identifikasi:

```text
depends
makedepends
hostmakedepends
checkdepends
```

Bedakan runtime dependency, build dependency, host build dependency, dan check dependency.

Perhatikan:

- Conditional dependencies.
- Version constraints.
- Virtual packages.
- Subpackages.
- Template syntax Void Linux.

Jangan mengandalkan parser sederhana yang hanya membaca daftar nama package.

### Repository Priority

Urutan pencarian:

```text
1. Void Official Repository
2. VUR
3. External Repository 1
4. External Repository 2
5. External Repository 3
```

Priority mengikuti konfigurasi pengguna.

### Resolution Workflow

Ketika package diminta:

1. Identifikasi template target.
2. Baca dependency.
3. Identifikasi jenis dependency.
4. Periksa binary package di repository resmi.
5. Jika tidak ditemukan, cari template VUR.
6. Jika tidak ditemukan, cari external repository.
7. Verifikasi sumber template.
8. Ambil template jika diperlukan.
9. Periksa dependency secara rekursif.
10. Bangun dependency graph.
11. Deteksi circular dependency.
12. Laporkan dependency yang tidak ditemukan.

### Binary versus Source

Pisahkan:

**Binary Package**

Package tersedia di repository XBPS dan dapat digunakan oleh sistem XBPS.

**Source Template**

Package tersedia sebagai template di VUR atau repository eksternal dan dapat digunakan oleh XBPS-SRC untuk membangun binary package.

Jangan menganggap source template otomatis tersedia sebagai binary package.

Jangan membangun ulang binary dependency yang sudah tersedia tanpa alasan.

Jangan menggantikan resolver internal XBPS-SRC.

Let-X bertanggung jawab atas discovery dan source materialization. XBPS tetap bertanggung jawab atas mekanisme package installation dan dependency build internal.

---

## 9. Integration Test: MCPELAUNCHER

Gunakan dua template referensi:

```text
Freebuff/mcpelauncher/template
Freebuff/mcpelauncher-ui/template
```

Kasus utama:

Template `mcpelauncher-ui` memiliki dependency:

```bash
depends="mcpelauncher qt6-declarative qt6-svg"
```

Package `mcpelauncher` tidak tersedia di repository resmi Void Linux berdasarkan kondisi yang ditemukan, tetapi tersedia di VUR.

Saat ini:

```bash
letx get mcpelauncher-ui
```

Berhasil mengambil template ke:

```text
~/.config/letx/extra/mcpelauncher-ui
```

Namun, pengambilan template belum menyelesaikan dependency.

### Target Behavior

Ketika menjalankan:

```bash
letx -g mcpelauncher-ui
```

Let-X harus:

1. Mengambil template `mcpelauncher-ui`.
2. Membaca dependency.
3. Memeriksa `mcpelauncher` di repository resmi.
4. Jika tidak tersedia, mencari di VUR.
5. Menemukan template `mcpelauncher`.
6. Mengambil template beserta files dan patches.
7. Memeriksa dependency package tersebut.
8. Melanjutkan pemeriksaan secara rekursif.
9. Membuat dependency graph.
10. Memastikan source template yang dibutuhkan tersedia di backend.
11. Menampilkan laporan resolusi.

Jangan langsung melakukan build ketika pengguna menjalankan `get`.

Pisahkan:

- Get.
- Dependency resolution.
- Build.

Jika dependency tidak ditemukan, tampilkan dependency yang gagal beserta sumber yang sudah diperiksa.

---

## 10. Template Materialization

XBPS-SRC menggunakan lokasi template:

```text
./letx/backend/srcpkgs/<pkgname>/
```

Template dari VUR dan external repository harus dimaterialisasikan menjadi direktori nyata.

Contoh:

```text
letx/backend/srcpkgs/
├── base-files/
├── xbps-triggers/
├── mcpelauncher/
│   ├── template
│   ├── files/
│   └── patches/
└── mcpelauncher-ui/
    ├── template
    ├── files/
    └── patches/
```

Ketentuan:

- Jangan menggunakan symlink direktori eksternal.
- Pertahankan file upstream.
- Hindari menimpa template tanpa validasi.
- Deteksi konflik nama package.
- Simpan informasi repository asal.
- Gunakan atomic update.
- Jangan menghapus file yang bukan milik Let-X.
- Implementasikan ownership tracking atau manifest.

Perhatikan bahwa symlink subpackage yang memang digunakan oleh konvensi upstream `void-packages` tetap harus ditangani dengan benar.

---

## 11. Database Management

Database lokal:

```text
~/.config/letx/conf/db/
├── categories.json
├── index.json
├── packages.json
└── search.json
```

Pertahankan implementasi database yang sudah tersedia.

Pastikan:

- Tidak ada duplikasi.
- Data tervalidasi.
- Update menggunakan atomic write.
- Database lama tetap aman ketika update gagal.
- Database dapat dibangun ulang.
- Repository asal package dapat diketahui.
- Status binary availability tidak dianggap permanen.

Pisahkan repository metadata dan dependency resolution state.

---

## 12. Security & Code Quality

Ikuti standar:

- Modular architecture.
- pathlib.
- Proper exception handling.
- Input validation.
- Safe subprocess execution.
- Hindari `shell=True` untuk input pengguna.
- Network timeout.
- HTTP error handling.
- Atomic file operations.
- Hindari hardcoded paths.
- Logging yang konsisten.

Jangan menambahkan dependency Python yang tidak diperlukan.

Jangan menjalankan perintah destruktif tanpa persetujuan.

---

## 13. Testing

Prioritaskan:

1. CLI.
2. Configuration.
3. VUR integration.
4. External repositories.
5. Package retrieval.
6. Package update.
7. Database synchronization.
8. Binary availability.
9. Dependency parsing.
10. Dependency graph.
11. Circular dependency.
12. Template materialization.
13. XBPS-SRC forwarding.
14. Error handling.

Gunakan `mcpelauncher-ui` sebagai integration test utama.

Uji kondisi:

- Dependency tersedia di repository resmi.
- Dependency hanya tersedia di VUR.
- Dependency hanya tersedia di external repository.
- Dependency ditemukan di beberapa repository.
- Dependency tidak ditemukan.
- Repository tidak dapat diakses.
- Template tidak valid.
- Circular dependency.
- Subpackage.
- Conditional dependency.
- Konflik nama package.

Jangan mengklaim pengujian berhasil jika belum dijalankan.

Jangan menjalankan build package aktual atau mengubah sistem host tanpa persetujuan.

---

## 14. Development Phases

### Phase 1 — Audit

- Pelajari seluruh source code.
- Baca referensi Freebuff.
- Audit backend.
- Identifikasi fitur.
- Buat laporan kondisi proyek.

### Phase 2 — Configuration

- Implementasikan TOML.
- Validasi konfigurasi.
- Integrasikan seluruh module.

### Phase 3 — CLI

- Implementasikan short dan long options.
- Tambahkan list.
- Implementasikan argument forwarding.

### Phase 4 — Repository

- VUR integration.
- External repository adapter.
- Database synchronization.
- Repository priority.

### Phase 5 — Backend

- Audit `./letx/backend/`.
- Pertahankan komponen inti.
- Seleksi template upstream.
- Implementasikan materialization.
- Implementasikan ownership tracking.

### Phase 6 — Dependency Resolver

- Binary availability.
- Source discovery.
- Dependency parser.
- Recursive resolution.
- Dependency graph.
- Circular dependency detection.

### Phase 7 — Integration Testing

- Uji mcpelauncher.
- Uji mcpelauncher-ui.
- Uji external repositories.
- Uji backend.
- Uji error handling.

### Phase 8 — Documentation

Perbarui:

- README.md.
- README-ID.md.
- CLI documentation.
- Configuration documentation.
- Repository documentation.
- Dependency resolver documentation.
- XBPS-SRC integration documentation.

---

## 15. Final Report

Setelah implementasi, laporkan:

1. Kondisi project sebelum perubahan.
2. Arsitektur akhir.
3. File baru.
4. File yang dimodifikasi.
5. File yang dihapus beserta alasannya.
6. Perubahan CLI.
7. Perubahan konfigurasi.
8. Perubahan backend.
9. Dependency resolver.
10. Integration test.
11. Fitur yang belum selesai.
12. Risiko dan rekomendasi.

Jangan menyembunyikan kegagalan pengujian.

Jangan menyatakan fitur selesai jika belum diimplementasikan dan diuji.

---

## FINAL OBJECTIVE

Menghasilkan Let-X sebagai VUR Helper dengan:

- Modern CLI.
- Centralized configuration.
- VUR integration.
- External repository support.
- Package database.
- Repository priority management.
- Cross-repository dependency resolver.
- XBPS-SRC backend integration.
- Safe template materialization.
- Recursive dependency discovery.

Target penggunaan:

```bash
letx -s mcpelauncher-ui
letx -i mcpelauncher-ui
letx -g mcpelauncher-ui
letx -l
letx -xs chroot
```

Ketika pengguna mengambil package, Let-X harus mampu menemukan dependency lintas repository dan mempersiapkan source template yang dibutuhkan untuk XBPS-SRC.

**Development Priority:**

Correctness > Compatibility > Stability > Maintainability > Performance.

Jangan mengorbankan integritas backend Void Linux demi implementasi yang lebih sederhana.
