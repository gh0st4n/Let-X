# Panduan Pengguna Let-X

Let-X adalah alat CLI (Command Line Interface) ringan yang dirancang sebagai pembantu untuk Void User Repository (VUR). Alat ini mencari metadata binary resmi Void, source template VUR, dan repositori source eksternal terkonfigurasi, menampilkan informasi paket, dan mengunduh source template.

## Instalasi

Instalasi sistem memakai build style `python3-pep517` dan wajib root. Jalankan salah satu perintah berikut dari root repositori:

```bash
./setup.sh
./setup
```

Kamu juga bisa memasang langsung dari GitHub tanpa clone repositori:
```bash
curl -fsSL https://raw.githubusercontent.com/gh0st4n/Let-X/main/setup.sh | sudo sh
```

Jika dijalankan sebagai user biasa, skrip meminta password melalui `sudo` lalu menjalankan ulang dirinya sebagai root. Skrip membangun wheel dengan `python3 -m build --no-isolation --wheel` dan memasangnya dengan `python3 -m installer --destdir / --no-compile-bytecode`. Skrip juga memasang backend statis `xbps-src` ke `/usr/share/letx/backend` dengan template inti `srcpkgs/xbps-triggers`, `srcpkgs/base-files`, dan `srcpkgs/base-chroot`. Saat pertama dipakai, Let-X menyiapkan salinan statis backend yang bisa ditulis di `~/.local/share/letx/backend`. Data runtime build (`hostdir/` dan `masterdir-<arch>/`) disimpan di `~/.config/letx/conf/`. Installer pipa mengunduh arsip sumber ke direktori sementara, mengekstraknya, lalu menjalankan installer Python yang sama.

Kebutuhan:
- Void Linux atau distribusi kompatibel dengan XBPS.
- Python 3.11 atau lebih baru.
- `python3-build`, `python3-installer`, `python3-setuptools`, dan `python3-wheel`. Skrip memasang paket yang belum ada dengan `xbps-install -Sy` bila `xbps-install` tersedia.

Kedua skrip menerima `--install` (default), `--uninstall`, `--clean-config` (bersama `--uninstall`), dan `--help`.

## Gambaran Alur Kerja (Workflow)

Memahami cara kerja Let-X akan membantumu menggunakan alat ini secara efisien. Berikut adalah alur kerja umum dari terminalmu:

```text
  [ Pengguna ]
       │
       ├─▶ 1. letx -Sy             ──▶ Sinkronisasi JSON VUR ke ~/.config/letx/conf/db/ dan
       │                               cache indeks repositori di ~/.cache/letx/repositories/
       │
       ├─▶ 2. letx -s <query>      ──▶ Mencari metadata cache LOKAL (offline). Menampilkan TYPE dan ORIGIN.
       │
       ├─▶ 3. letx -i <pkg>        ──▶ Menampilkan detail source atau binary.
       │                               (Mengunduh source template jika belum ada)
       │
       └─▶ 4. letx -g <pkg>        ──▶ Mengunduh SOURCE template + folder pendukung
                                       (files/, patches/, INSTALL) dari VUR atau repo eksternal.
```

## Referensi Cepat Perintah (Cheat Sheet)

Berikut adalah referensi cepat untuk opsi yang tersedia:

| Opsi | Deskripsi | Butuh Internet? |
| :--- | :--- | :---: |
| `letx -Sy` / `letx --Sync` | Memperbarui metadata semua repositori aktif: JSON VUR, repodata binary resmi Void, dan repositori source eksternal. | ✅ Ya |
| `letx -s <query>` / `letx --search <query>` | Mencari paket dari cache berdasarkan nama, deskripsi, atau kategori. Hasil menampilkan jenis dan asal paket. | ❌ Tidak (Pakai cache lokal) |
| `letx -i <package>` / `letx --info <package>` | Menampilkan metadata detail dan dependensi untuk source template atau paket binary. | ⚠️ Hanya jika source template belum ada |
| `letx -g <package>` / `letx --get <package>` | Mengunduh source template dan file pendukung ke config lokal. Menampilkan repositori asal. Paket binary tidak diunduh. | ✅ Ya |
| `letx -g <package> -r <repo>` / `letx --get <package> --repo <repo>` | Mengunduh dari repositori source tertentu (`vur` atau nama repositori eksternal). | ✅ Ya |
| `letx -l [category\|repos]` / `letx --list [category\|repos]` | Menampilkan paket cache beserta jenis/asal, satu kategori VUR, atau repositori terkonfigurasi. | ❌ Tidak |
| `letx -lr` / `letx --list-repo` | Menampilkan repositori terkonfigurasi. | ❌ Tidak |
| `letx -dr <repo>` / `letx --add-repo <repo>` | Menambah repositori GitHub eksternal sebagai `URL` atau `NAME=URL`. | ❌ Tidak |
| `letx -xs <operation> [args]` / `letx --xbps-src <operation> [args]` | Meneruskan operasi yang didukung ke backend `xbps-src` terkonfigurasi. | Tergantung operasi |
| `letx -xs <package>` / `letx --xbps-src <package>` | Membangun paket dengan `xbps-src` (alias `-xs pkg <package>`). | Tergantung operasi |
| `letx -v` / `letx --version` | Menampilkan versi Let-X. | ❌ Tidak |
| `letx -h` / `letx --help` | Menampilkan bantuan. | ❌ Tidak |

Subcommand lama `get`, `search`, `update`, dan `info` sudah dihapus. Gunakan bentuk opsi.

## Penggunaan Detail

### 1. Sinkronisasi Metadata Repositori
Sebelum menggunakan fitur lain untuk pertama kali, kamu harus menyinkronkan metadata repositori.
```bash
letx -Sy
```
**Apa yang terjadi?**
Let-X mengambil metadata dari setiap repositori aktif. File VUR (`packages.json`, `search.json`, `index.json`, `categories.json`) disimpan di `~/.config/letx/conf/db/`. Indeks ternormalisasi untuk repositori resmi Void, VUR, dan repositori eksternal disimpan di `~/.cache/letx/repositories/`. Jika repositori offline atau mengembalikan data tidak valid, indeks cache lamanya tetap aman dan perintah keluar dengan kode 1.

### 2. Mencari Paket
Cari paket berdasarkan nama, deskripsi, atau kategori.
```bash
letx -s browser
```
**Apa yang terjadi?**
Alat ini memindai indeks repositori lokal yang sudah di-cache. Tidak ada request jaringan yang dilakukan. Tabel menampilkan `TYPE` (`binary` atau `source`) dan `ORIGIN` (`official`, `vur`, atau `external:<repository>`). Paket yang sama bisa muncul sebagai paket binary dan source template. Jika nama source yang sama ada di beberapa repositori, source dengan prioritas tertinggi ditampilkan dan asal berprioritas lebih rendah ditampilkan sebagai alternatif.

### 3. Menampilkan Informasi Paket
Menampilkan informasi detail tentang paket tertentu, termasuk dependensi dan build style.
```bash
letx -i zen-browser
```
**Apa yang terjadi?**
Alat ini mencari kandidat paket di indeks cache dan menampilkan jenis, asal, repositori, serta alternatif paket. Untuk source template, Let-X membaca template dari `~/.config/letx/<category>/<package>/template` (VUR) atau `~/.config/letx/add-pkgs/<repository>/<package>/template` (eksternal).
*   **Jika template belum ada:** Let-X mengunduh source template terlebih dahulu, lalu menampilkan informasinya.
*   **Jika hanya ada paket binary:** Let-X menampilkan metadata dari repositori resmi Void dan menandainya sebagai paket binary.

### 4. Mengunduh Source Template (Get)
Mengunduh template build beserta seluruh file pendukungnya (seperti `files/`, `patches/`, atau skrip `INSTALL`) untuk source package tertentu.
```bash
letx -g discord
```
**Apa yang terjadi?**
Let-X menemukan source template berprioritas tertinggi di indeks cache. Template VUR diunduh ke `~/.config/letx/<category>/<package>/`; template repositori eksternal diunduh ke `~/.config/letx/add-pkgs/<repository>/<package>/`. Pesan selesai menampilkan repositori asal. Gunakan `-r <repo>` untuk memilih repositori secara eksplisit:
```bash
letx -g obsidian -r osowoso
```
Paket binary dari repositori resmi Void tidak diunduh oleh `-g`; gunakan `xbps-install` untuk itu.

> ⚠️ **Catatan tentang Batas API:** Karena perintah ini menggunakan GitHub API tanpa autentikasi untuk menelusuri folder, kamu dibatasi hingga **60 request per jam**. Jika kamu mencapai batas tersebut, tunggu beberapa saat sebelum mengunduh paket lagi.

### 5. Memperbarui Paket Tertentu
Jika maintainer merilis revisi baru untuk paket yang sudah kamu miliki, kamu bisa memperbarui paket itu saja tanpa mengunduh ulang seluruh database.
```bash
letx --get discord
```
**Apa yang terjadi?**
Alat ini melakukan tindakan yang sama seperti `letx -g discord`, yaitu mengunduh ulang folder dan menimpa file lama dengan versi terbaru dari repositori.

### 6. Menampilkan Paket atau Repositori
```bash
letx -l              # semua paket cache beserta jenis dan asal
letx -l core         # paket source VUR dalam kategori 'core'
letx -l repos        # repositori VUR, Void resmi, dan eksternal terkonfigurasi
letx -lr             # menampilkan repositori terkonfigurasi
letx -dr https://github.com/owner/repo  # menambah repositori eksternal
letx -dr myrepo=https://github.com/owner/repo  # menambah dengan nama kustom
```

### 7. Meneruskan Operasi ke xbps-src
```bash
letx -xs show mcpelauncher
letx -xs chroot
letx -xs pkg mcpelauncher
letx -xs obsidian        # sama dengan: letx -xs pkg obsidian
```
**Apa yang terjadi?**
Let-X memvalidasi path backend dan executable, lalu menjalankan `xbps-src` menggunakan argument list dengan `shell=False`. Output backend diteruskan dan exit code nonzero dilaporkan. Build atau instalasi hanya berjalan ketika kamu memintanya secara eksplisit. Operasi yang didukung meliputi inspeksi paket (`show`, `show-*`), tahap source/build (`fetch`, `extract`, `patch`, `configure`, `build`, `check`, `install`, `pkg`), dan `chroot`; target pemeliharaan destruktif ditolak. Letakkan opsi `xbps-src` setelah operasi, misalnya `letx -xs pkg mcpelauncher -q`. Jika argumen pertama adalah nama paket, Let-X memperlakukannya sebagai `pkg <package>`. Sebelum operasi build, template yang sudah diunduh lewat `-g` dimaterialisasikan otomatis ke `srcpkgs/<package>/` pada backend aktif. Di source checkout, `AUTO-DETECT` memakai `./letx/backend`. Di sistem terpasang, `AUTO-DETECT` memakai backend sistem `/usr/share/letx/backend` lalu menyalin file statis ke workspace tulis `~/.local/share/letx/backend`. `xbps-src` menerima `-m ~/.config/letx/conf/masterdir-<arch>` dan `-H ~/.config/letx/conf/hostdir`. Setelah `letx -xs pkg <pkgname>` berhasil, Let-X menampilkan path binary `.xbps` yang dihasilkan di bawah `~/.config/letx/conf/hostdir/binpkgs/`.

## Exit Code

| Kode | Arti |
| :--- | :--- |
| `0` | Perintah selesai berhasil. |
| `1` | Error runtime atau konfigurasi, misalnya database hilang atau kegagalan jaringan. |
| `2` | Penggunaan CLI tidak valid, argumen hilang, atau opsi konflik. |
| `3` | Backend `xbps-src` tidak tersedia, dinonaktifkan, atau tidak valid. |
| nonzero lain | Exit code dari `xbps-src` ketika operasi yang diteruskan gagal. |

## Direktori Konfigurasi

Let-X membaca `~/.config/letx/conf/letx.conf` dalam format TOML. Perintah yang membutuhkan konfigurasi akan membuat file default jika belum ada. Let-X tidak menimpa file yang sudah ada. Konfigurasi lama di `~/.config/letx/letx.conf` dipindahkan otomatis ke path baru bila konfigurasi baru belum ada.

```text
~/.config/letx/
├── conf/
│   ├── letx.conf        # Konfigurasi TOML
│   └── db/              # Database JSON lokal
│       ├── packages.json
│       └── ...
├── add-pkgs/            # Sumber paket eksternal
├── core/                # Paket terunduh untuk kategori 'core'
├── extra/               # Paket terunduh untuk kategori 'extra'
│   └── discord/
│       ├── template     # Template build
│       ├── files/       # File pendukung (jika ada)
│       └── patches/     # Patch (jika ada)
└── multilib/            # Paket terunduh untuk kategori 'multilib'
```

Konfigurasi default berasal dari `DEFAULT_CONFIG_TEMPLATE` di `letx/src/config.py`. Cache indeks repositori disimpan di `~/.cache/letx/repositories/` (`void_repo.json`, `vur.json`, `external-<name>.json`). Jika ada file di direktori lama `~/.config/letx/db/`, Let-X menyalinnya ke `~/.config/letx/conf/db/` tanpa menimpa file yang lebih baru dan tanpa menghapus direktori lama.

### Sumber Repositori yang Didukung

| Sumber | Format | Jenis paket |
| :--- | :--- | :--- |
| Void resmi (`void_repo`) | `current/<arch>-repodata`: tar terkompresi zstd berisi plist XML `index.plist` | Binary |
| VUR | `packages.json` dan file JSON terkonfigurasi lainnya; folder template di GitHub | Source template |
| Repositori eksternal | Repositori GitHub dengan folder template `srcpkgs/` (`template` atau `.template`) | Source template |

Konfigurasi default mengaktifkan tiga repositori: `vur` (source), `void_repo` (binary), dan `osowoso` (external, prioritas 1). Prioritas pencarian memakai `[resolver] priority` (default: `void_repo`, `vur`, `external`). Repositori eksternal diurutkan menurut angka `priority`. Repositori eksternal harus memakai URL GitHub `https://github.com/<owner>/<repository>`. Alias paket berupa symlink di dalam `srcpkgs/` dilewati pada fase ini dan dilaporkan sebagai peringatan saat `-Sy`.

## Uninstalasi

Untuk menghapus Let-X dari sistemmu:
```bash
./setup.sh --uninstall
./setup --uninstall
```
Uninstall menghapus paket Python terpasang dan `/usr/share/letx/backend`. Workspace build user di `~/.local/share/letx/backend` tetap disimpan.

Jika kamu juga ingin menghapus database dan template yang sudah diunduh (`~/.config/letx`), gunakan:
```bash
./setup.sh --uninstall --clean-config
./setup --uninstall --clean-config
```

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>