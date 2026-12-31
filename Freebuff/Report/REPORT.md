# Laporan Analisis Mendalam void-packages untuk Let-X (VUR-Helper)

Analisis dilakukan secara **read-only** terhadap repositori ini (commit terakhir: `fe508c3beef`). Tidak ada build yang dijalankan. Semua kesimpulan berasal dari inspeksi kode sumber dan data repositori.

---

## 1. Ringkasan Eksekutif (Executive Summary)

Repositori ini adalah `void-packages`: backend pembuatan paket XBPS `xbps-src` ditambah koleksi template paket.

Data utama yang terverifikasi:

| Komponen | Ukuran / jumlah |
|---|---:|
| `xbps-src` | 40 KB, 1 file eksekusi |
| `common/` | 1,7 MB, 295 file reguler + 34 symlink |
| `etc/` | 48 KB |
| `srcpkgs/` | 137 MB, 9.747 template, 5.434 symlink subpaket, 17.845 file reguler |
| `common/shlibs` | 182 KB, 4.713 baris, 4.690 entri aktif |
| Template dengan `bootstrap=yes` | 50 direktori source package, 139 path template termasuk symlink |

Kesimpulan utama:

1. **Infrastruktur inti `xbps-src` sangat kecil dibandingkan data template.** `common/` dan `etc/` bisa dipertahankan hampir seluruhnya dengan biaya kecil.
2. **`srcpkgs` tidak bisa dikosongkan begitu saja.** `xbps-src` meng-hardcode `XBPS_SRCPKGDIR=$XBPS_DISTDIR/srcpkgs` (`xbps-src:626`) dan `XBPS_TRIGGERSDIR=$XBPS_SRCPKGDIR/xbps-triggers/files` (`xbps-src:629`). Selain itu, `chroot_prepare` menyalin file langsung dari `srcpkgs/base-files/files/{passwd,group,hosts}` (`common/xbps-src/shutils/chroot.sh:118-125`).
3. **Template minimal yang wajib dipertahankan untuk operasi dasar adalah `srcpkgs/base-files` dan `srcpkgs/xbps-triggers`**, termasuk file pendukungnya. Untuk mempertahankan target `xbps-src bootstrap` dari sumber, `srcpkgs/base-chroot` dan closure paket `bootstrap=yes` juga wajib dipertahankan.
4. **`common/shlibs` tidak boleh dipangkas sembarangan.** Hook runtime dependency membaca file ini untuk memetakan SONAME ke nama paket (`common/hooks/pre-pkg/04-generate-runtime-deps.sh:86,144`). Ada 15 nama paket di `common/shlibs` yang tidak memiliki template saat ini, dan sebagian memang alias virtual/legacy (misalnya `libGL`, `libEGL`, `libGLES` dipenuhi lewat `provides` di `srcpkgs/libglvnd/template:17`).
5. **Let-X sebaiknya menaruh template kustom langsung di `srcpkgs/<pkgname>/template`.** Jalur ini tidak memerlukan patch pada `xbps-src`. Jika Let-X memakai penyimpanan paket eksternal, buat mekanisme sinkronisasi/overlay yang menghasilkan direktori nyata di `srcpkgs/`, bukan sekadar symlink direktori template.
6. **Pertahankan `xbps-src`, `common/*` inti, `etc/*`, `common/shlibs`, `common/repo-keys`, serta `srcpkgs/base-files` dan `srcpkgs/xbps-triggers`.** File CI/container/dokumentasi dapat dipisahkan tanpa memengaruhi operasi dasar.

---

## 2. Arsitektur Repositori (Repository Architecture)

### 2.1 Struktur level atas

| Path | Isi | Peran | Kategori |
|---|---|---|---|
| `xbps-src` | Skrip Bash utama | Entry point, parsing argumen, konfigurasi, dispatch target | Infrastruktur inti |
| `common/xbps-src/shutils/*.sh` | 11 file | Fungsi inti: setup paket, dependensi, chroot, bulk, show, consistency | Infrastruktur inti |
| `common/xbps-src/libexec/*.sh` | 10 file | Eksekusi tiap fase build dan pembuatan paket | Infrastruktur inti |
| `common/environment/` | 76 file | Snippet environment, unset variabel, default build-style, flag kompilasi | Infrastruktur inti |
| `common/hooks/` | 43 skrip `.sh` dalam 26 direktori fase | Hook sebelum/sesudah setiap fase build | Infrastruktur inti |
| `common/build-style/` | 29 file `.sh` | Implementasi `do_configure`, `do_build`, `do_install` | Infrastruktur inti |
| `common/build-helper/` | 12 file `.sh` | Helper tambahan lewat variabel `build_helper` | Infrastruktur inti |
| `common/wrappers/` | 6 file | Wrapper build (`strip`, `install`, `date`, `cross-cc`, dll.) | Infrastruktur inti |
| `common/build-profiles/` | 21 file | Profil flag per arsitektur | Infrastruktur inti |
| `common/cross-profiles/` | 32 file | Profil cross-compile | Infrastruktur inti |
| `common/chroot-style/` | 4 skrip + README | Metode chroot: `uchroot`, `uunshare`, `bwrap`, `ethereal` | Infrastruktur inti |
| `common/repo-keys/` | 2 file `.plist` | Kunci verifikasi repositori Void | Infrastruktur inti |
| `common/shlibs` | 4.713 baris | Peta SONAME ke paket/versi | Infrastruktur inti |
| `common/options.description` | 1 file | Deskripsi opsi build untuk `show-options` | Infrastruktur inti |
| `common/scripts/` | 9 file | Skrip pendukung; sebagian dipakai saat build, sebagian hanya CI/maintenance | Campuran |
| `common/container/`, `common/travis/`, `.github/` | CI/container | Otomasi pengujian dan build upstream | Pendukung/CI |
| `etc/defaults.conf`, `etc/defaults.virtual` | Konfigurasi default | Default `xbps-src` dan pemetaan paket virtual | Infrastruktur inti |
| `etc/xbps.d/*.conf` | Konfigurasi repo | Daftar repo lokal/remote per arsitektur | Infrastruktur inti |
| `srcpkgs/` | 9.747 direktori template | Data paket dan template | Data/template |
| `Manual.md`, `README.md`, `CONTRIBUTING.md`, `COPYING` | Dokumen | Dokumentasi dan lisensi | Dokumentasi |
| `.gitignore`, `.gitattributes`, `.editorconfig`, `.dockerignore`, `.mailmap` | Metadata repo | Aturan Git/editor/container | Metadata repo |

### 2.2 Struktur `srcpkgs`

Fakta terverifikasi:

- Ada **9.747 direktori nyata** di `srcpkgs/`, dan semuanya memiliki file `template`.
- Ada **5.434 symlink level atas** di `srcpkgs/`. Semua symlink valid dan menunjuk ke direktori template. Contoh: `srcpkgs/zlib-devel -> zlib`.
- Total ada **5.526 symlink** di dalam `srcpkgs/` (termasuk symlink di dalam direktori paket).
- **2.172 direktori** memiliki subdirektori `patches/`.
- **919 direktori** memiliki subdirektori `files/`.
- **1.606 direktori** memiliki file `update`.
- Tidak ada file lain di level atas `srcpkgs/` selain direktori dan symlink.

Model penemuan template:

- Setiap source package berada di `srcpkgs/<pkgname>/template`.
- Subpaket tidak memiliki direktori template sendiri. Subpaket adalah symlink `srcpkgs/<subpkg> -> <sourcepkg>`.
- Fungsi subpaket didefinisikan di template source package, misalnya `zlib-devel_package()` di `srcpkgs/zlib/template`.

### 2.3 Aturan khusus repositori

- `.gitattributes` baris 3 menetapkan `common/shlibs merge=union`. Ini penting saat sinkronisasi upstream, tetapi berisiko untuk override SONAME karena aturan first-match di `common/shlibs`.
- `.gitignore` memakai pola `/*` lalu whitelist (`!/common`, `!/etc`, `!/srcpkgs`, `!/xbps-src`, dll.). Artinya **direktori level atas baru milik Let-X akan diabaikan Git kecuali ditambahkan ke whitelist**.
- `srcpkgs/removed-packages/template` adalah paket meta untuk membersihkan paket yang dihapus dari repo upstream. Ini bukan dependensi build `xbps-src`, tetapi menunjukkan bahwa upstream mencatat penghapusan paket lewat template terpisah.

---

## 3. Komponen Esensial (Essential Components)

### 3.1 Infrastruktur inti

| Path | Fungsi | Bukti | Status |
|---|---|---|---|
| `xbps-src` | Entry point, parsing opsi, membaca konfigurasi, menetapkan path readonly, dispatch target | `xbps-src:463-496`, `xbps-src:626-633`, `xbps-src:781-784`, `xbps-src:800-1091` | Wajib |
| `common/xbps-src/shutils/common.sh` | `run_step`, `run_pkg_hooks`, `setup_env`, `setup_pkg`, build option, source template, setup build-style/helper | `common.sh:75-119`, `225-315`, `400-560`, `747-757` | Wajib |
| `common/xbps-src/shutils/build_dependencies.sh` | `setup_pkg_depends`, `install_pkg_deps`, resolusi virtual, build dependensi dari template/repo | `build_dependencies.sh:3-55`, `145-432` | Wajib |
| `common/xbps-src/shutils/chroot.sh` | Bootstrap binary, inisialisasi masterdir, chroot handler | `chroot.sh:3-31`, `118-125`, `140-...` | Wajib |
| `common/xbps-src/shutils/*.sh` lainnya | `bulk`, `show`, `pkgtarget`, `consistency_check`, `purge_distfiles`, `update_check`, `update_hash_cache`, `cross` | Dimuat otomatis oleh `xbps-src:781-784` | Wajib |
| `common/xbps-src/libexec/*.sh` | Fase fetch, extract, patch, configure, build, check, install, prepkg, dopkg, dan orchestrator build | `common/xbps-src/libexec/build.sh:57-100` | Wajib |
| `common/environment/*` | Sanitasi variabel/fungsi template, setup subpaket, default argumen configure, hardening, cross | `common/environment/setup/sourcepkg.sh:1-77`, `common/environment/setup-subpkg/subpkg.sh:1-57` | Wajib |
| `common/hooks/*` | Hook tiap fase, termasuk `do-fetch`, `do-patch`, `post-install`, `pre-pkg`, `do-pkg` | `common/xbps-src/shutils/common.sh:305-315` | Wajib |
| `common/build-style/*.sh` | Fungsi `do_*` berdasarkan `build_style` | `common/xbps-src/shutils/common.sh:89-100` | Wajib |
| `common/build-helper/*.sh` | Helper berdasar `build_helper` | `common/xbps-src/shutils/common.sh:749-757` | Wajib |
| `common/wrappers/*` | Wrapper tool build | `common/hooks/pre-configure/02-script-wrapper.sh:163`, `181-187` | Wajib |
| `common/build-profiles/*`, `common/cross-profiles/*` | Flag kompilasi native/cross | `common/xbps-src/shutils/common.sh:585-588`, `common/environment/configure/gnu-configure-args.sh:14` | Wajib |
| `common/chroot-style/*` | Implementasi chroot | `common/xbps-src/shutils/chroot.sh:159-160` memanggil `${XBPS_COMMONDIR}/chroot-style/${XBPS_CHROOT_CMD:=uunshare}.sh` | Wajib |
| `common/repo-keys/*` | Kunci repo disalin ke masterdir | `common/xbps-src/shutils/chroot.sh` bagian `chroot_sync_repodata` (copy `repo-keys/*.plist`) | Wajib |
| `common/shlibs` | Peta SONAME ke paket runtime | `common/hooks/pre-pkg/04-generate-runtime-deps.sh:86,144` | Wajib |
| `common/options.description` | Deskripsi opsi build | `common/xbps-src/shutils/show.sh:143` | Wajib untuk `show-options` |
| `common/scripts/parse-py-metadata.py` | Parsing metadata Python saat build | `common/hooks/pre-pkg/04-generate-provides.sh:19`, `common/hooks/pre-pkg/06-verify-python-deps.sh:11` | Wajib |
| `etc/defaults.conf` | Konfigurasi default | `xbps-src:479-480` | Wajib |
| `etc/defaults.virtual` | Default pemetaan paket virtual | `common/xbps-src/shutils/build_dependencies.sh:27-30` | Wajib |
| `etc/xbps.d/*.conf` | Konfigurasi repo lokal/remote | Dibaca oleh `xbps-install`/`xbps-query` di `xbps-src:701-703` | Wajib |

### 3.2 Komponen `srcpkgs` yang diwajibkan oleh infrastruktur

1. **`srcpkgs/xbps-triggers/files/` dan `srcpkgs/xbps-triggers/template`**
   - `XBPS_TRIGGERSDIR=$XBPS_SRCPKGDIR/xbps-triggers/files` (`xbps-src:629`).
   - Hook metadata memeriksa keberadaan file trigger (`common/hooks/post-install/04-create-xbps-metadata-scripts.sh:323-330`).
   - Jika template memakai trigger (misalnya `system_accounts`, `make_dirs`, `xml_catalogs`, `pycompile`, `dkms`), build gagal dengan pesan `unknown trigger`.
   - `srcpkgs/xbps-triggers/files` berisi 25 file trigger.
   - `srcpkgs/base-files/template` juga bergantung pada `xbps-triggers` (`srcpkgs/base-files/template:5`).

2. **`srcpkgs/base-files/files/{passwd,group,hosts}` dan `srcpkgs/base-files/template`**
   - `chroot_prepare()` menyalin ketiga file tersebut secara langsung dari `srcpkgs/base-files/files/` ke masterdir (`common/xbps-src/shutils/chroot.sh:118-125`).
   - `base-files` juga punya perlakuan khusus di hook (`common/hooks/pre-install/00-libdir.sh:6`, `common/hooks/post-install/00-libdir.sh:4`, `common/hooks/pre-pkg/99-pkglint.sh:13`).

3. **`srcpkgs/base-chroot/template` dan paket `bootstrap=yes`**
   - Target `xbps-src bootstrap` membangun `base-chroot` dari template (`xbps-src:817-826`).
   - Ada 50 direktori source package dengan `bootstrap=yes`; total 139 path template bila symlink subpaket dihitung.
   - Paket-paket ini adalah closure bootstrap dari sumber. Untuk `binary-bootstrap`, `base-chroot` diambil dari repositori remote (`common/xbps-src/shutils/chroot.sh:16`), bukan dari template.

4. **Template target Let-X**
   - Target `fetch|extract|...|pkg` wajib memiliki `srcpkgs/<pkg>/template` (`common/xbps-src/shutils/common.sh:475-476`).

### 3.3 Komponen pendukung / CI / dokumentasi

- `.github/`, `common/travis/`, `common/container/`: otomasi CI/container. Grep menunjukkan referensi ke `srcpkgs` hanya di workflow/testing, bukan jalur runtime `xbps-src`.
- `common/scripts/` selain `parse-py-metadata.py`: `check-custom-licenses`, `lint-commits`, `lint-conflicts`, `lint-version-change`, `lint2annotations.awk`, `xbps-cycles.py`, `gen-wrap-distfiles.py`. Ini dipakai CI/maintenance, bukan hook build.
- `Manual.md`, `README.md`, `CONTRIBUTING.md`, `COPYING`, `.mailmap`: dokumentasi/lisensi.
- `.gitignore`, `.gitattributes`, `.editorconfig`, `.dockerignore`: metadata pengembangan.

---

## 4. Alur Kerja Internal XBPS-SRC (XBPS-SRC Internal Workflow)

### 4.1 Startup

1. `xbps-src` menentukan `XBPS_DISTDIR` dari lokasi skrip (`xbps-src:472-476`).
2. Membaca `etc/defaults.conf` lalu `etc/conf`, `etc/conf.<config>`, atau konfigurasi XDG/home (`xbps-src:479-496`).
3. Memeriksa utility host wajib (`REQHOST_UTILS`: `xbps-install`, `xbps-query`, `xbps-rindex`, `xbps-uhelper`, `xbps-reconfigure`, `xbps-remove`, `xbps-create`, `xbps-uchroot`, `xbps-uunshare`) (`xbps-src:457-459`).
4. Mencari `git` atau `chroot-git`; jika tidak ada dan `XBPS_USE_BUILD_MTIME` tidak aktif, `xbps-src` keluar (`xbps-src:594-601`).
5. Menetapkan variabel readonly:
   - `XBPS_SRCPKGDIR=$XBPS_DISTDIR/srcpkgs` (`xbps-src:626`)
   - `XBPS_COMMONDIR=$XBPS_DISTDIR/common` (`xbps-src:627`)
   - `XBPS_SHUTILSDIR=$XBPS_COMMONDIR/xbps-src/shutils` (`xbps-src:628`)
   - `XBPS_TRIGGERSDIR=$XBPS_SRCPKGDIR/xbps-triggers/files` (`xbps-src:629`)
   - `XBPS_BUILDSTYLEDIR=$XBPS_COMMONDIR/build-style` (`xbps-src:631`)
   - `XBPS_LIBEXECDIR=$XBPS_COMMONDIR/xbps-src/libexec` (`xbps-src:632`)
   - `XBPS_BUILDHELPERDIR=$XBPS_COMMONDIR/build-helper` (`xbps-src:633`)
6. Memuat semua fungsi dari `common/xbps-src/shutils/*.sh` (`xbps-src:781-784`).

### 4.2 Dispatch target

Switch utama ada di `xbps-src:800`.

- `binary-bootstrap`: memanggil `install_base_chroot`, memasang paket `base-chroot` dan dependensinya dari repositori binary, lalu menjalankan `xbps-reconfigure base-files` (`xbps-src:801-807`, `common/xbps-src/shutils/chroot.sh:3-31`).
- `bootstrap`: membangun `base-chroot` dari source memakai template (`xbps-src:808-828`).
- `fetch|extract|patch|configure|build|check|install|pkg`: memanggil `read_pkg` lalu `build.sh` (`xbps-src:895-911`).
- Target lain: `show`, `show-deps`, `show-build-deps`, `show-options`, `show-shlib-provides`, `show-shlib-requires`, `purge-distfiles`, `consistency-check`, `update-check`, `bulk`, dll. (`xbps-src:885-1091`).

### 4.3 Penemuan dan pemrosesan template

1. `read_pkg()` (`xbps-src:343-349`):
   - Jika `XBPS_TARGET_PKG` kosong, memeriksa `./template` di direktori kerja; nama paket diambil dari nama direktori.
   - Memanggil `setup_pkg "$XBPS_TARGET_PKG" "$XBPS_CROSS_BUILD"`.
2. `setup_pkg()` (`common/xbps-src/shutils/common.sh:452`):
   - `basepkg=${pkg%-32bit}`.
   - Menjalankan `setup_env` (profil arsitektur, flag, variabel cross).
   - Memuat `common/environment/setup-subpkg/*.sh` dan `common/environment/setup/*.sh` **sebelum** template. Ini meng-unset variabel/fungsi yang tidak boleh bocor antar build (`common/environment/setup/sourcepkg.sh:1-77`).
   - Memeriksa keberadaan `${XBPS_SRCPKGDIR}/${basepkg}/template`; jika tidak ada: `nonexistent file` (`common.sh:475-476`).
   - Membaca template dengan `source_file` (`common.sh:480-484`).
   - Memvalidasi variabel wajib: `pkgname version short_desc revision homepage license` (`common.sh:489-497`).
   - Jika `srcpkgs/<basepkg>` adalah symlink, maka `pkgname=$pkg` dan memeriksa fungsi `<basepkg>_package()` (`common.sh:518-529`).
   - Menetapkan `FILESDIR=$XBPS_SRCPKGDIR/$sourcepkg/files` dan `PATCHESDIR=$XBPS_SRCPKGDIR/$sourcepkg/patches` (`common.sh:547-548`).
   - Memuat snippet `common/environment/build-style/${build_style}.sh` dan semua file `build_helper` (`common.sh:747-757`).

3. `run_step()` (`common/xbps-src/shutils/common.sh:75-119`) menjalankan urutan:
   - hook `pre-<step>`,
   - fungsi `pre_<step>` dari template,
   - fungsi `do_<step>` dari template; jika tidak ada, dari `common/build-style/<build_style>.sh`,
   - hook `do-<step>`,
   - fungsi `post_<step>` dari template,
   - hook `post-<step>`.
   Hook dimuat secara leksikal dari `common/hooks/<phase>/*.sh` (`common.sh:305-315`).

4. `build.sh` (`common/xbps-src/libexec/build.sh`) mengatur urutan build:
   - `setup_pkg`
   - `check_existing_pkg`, `show_pkg_build_options`, `check_pkg_arch`
   - `install_pkg_deps`
   - `xbps-src-dofetch.sh`
   - `xbps-src-doextract.sh`
   - `xbps-src-dopatch.sh`
   - `xbps-src-doconfigure.sh`
   - `xbps-src-dobuild.sh`
   - `xbps-src-docheck.sh`
   - instalasi source package dan subpaket ke destdir (`xbps-src-doinstall.sh`)
   - `xbps-src-prepkg.sh` untuk tiap paket/subpaket
   - `xbps-src-dopkg.sh` untuk membuat `.xbps`
   - registrasi ke repo lokal dengan `xbps-rindex` (`build.sh:57-100` dan bagian akhir).

### 4.4 Resolusi dependensi build

- `setup_pkg_depends()` (`build_dependencies.sh:3-55`) mengumpulkan `depends` dari source package dan subpaket.
- Dependensi `virtual?foo` dipetakan lewat `etc/virtual`, atau `etc/defaults.virtual` jika `etc/virtual` tidak ada (`build_dependencies.sh:24-35`).
- `install_pkg_deps()` (`build_dependencies.sh:145-432`) memeriksa dependensi dalam urutan:
  1. Jika `$XBPS_SRCPKGDIR/<dep>/template` ada, dependensi dianggap tersedia sebagai template sumber (`build_dependencies.sh:180`, `230`, `280`, `330`).
  2. Jika tidak ada template, cari binary package di repositori remote/lokal dengan `xbps-query -R -prepository` (`build_dependencies.sh` bagian pengecekan dependensi).
  3. Jika tidak ditemukan di repositori, `xbps-checkvers` mencocokkan template yang ada; paket yang tidak ditemukan akan gagal dengan pesan `does not exist`.
  4. Dependensi yang binary-nya tidak ada tetapi template-nya ada akan dibangun dari source (`build_dependencies.sh:385-432`).
- Perintah tampilan dependensi (`show-build-deps`, `show-makedepends`, dll.) memakai `show_eval_dep()` yang **mewajibkan template dependensi ada** (`common/xbps-src/shutils/show.sh:83-97`).

### 4.5 Metadata paket

- `common/hooks/post-install/04-create-xbps-metadata-scripts.sh` membuat `INSTALL`/`REMOVE` dari trigger yang dipakai template (`system_accounts`, `make_dirs`, `xml_catalogs`, `pycompile`, dll.).
  - Trigger divalidasi terhadap `$XBPS_TRIGGERSDIR` (`baris 323-330`).
  - File opsional `INSTALL`, `REMOVE`, `INSTALL.msg`, `REMOVE.msg` dibaca dari `$XBPS_SRCPKGDIR/<pkgname>/...` (`baris 389-398`).
- `common/hooks/post-install/98-shlib-provides.sh` memindai file `.so*` dan menghasilkan `shlib-provides`.
- `common/hooks/do-pkg/00-gen-pkg.sh` memanggil `xbps-create` dengan metadata `rdeps`, `shlib-provides`, `shlib-requires`, `provides`, dll.

---

## 5. Analisis Resolusi Dependensi (Dependency Resolution Analysis)

### 5.1 Peran `common/shlibs` saat build

`common/shlibs` adalah **satu-satunya** peta SONAME yang dibaca hook runtime dependency. Hook menetapkan:

```bash
mapshlibs=$XBPS_COMMONDIR/shlibs
```

`common/hooks/pre-pkg/04-generate-runtime-deps.sh:86`.

Alur detail:

1. `post-install/98-shlib-provides.sh` (`collect_sonames`, baris 4-66):
   - Memindai `*.so*` di `PKGDESTDIR`.
   - Mengambil `SONAME` menggunakan `objdump -p`.
   - Menyimpan daftar SONAME ke `${XBPS_STATEDIR}/shlib-provides` dan map subpaket di `${XBPS_STATEDIR}/shlib-provides/<pkg>.soname` / `.nosoname`.
2. `pre-pkg/04-generate-runtime-deps.sh` (`hook`, baris 74-176):
   - Memindai file ELF di `PKGDESTDIR` dengan `OBJDUMP -p` untuk membaca `NEEDED` (baris 58-71).
   - Mengabaikan file dalam `skiprdeps`.
   - Mengabaikan SONAME yang disediakan sendiri oleh paket atau subpaket (`shlib-provides`).
   - Jika SONAME disediakan subpaket dari source package yang sama, dependensi diarahkan ke subpaket tersebut (`baris 133-143`).
   - Jika tidak, mencari baris di `common/shlibs` dengan:

     ```bash
     awk -v sl="$f" -v arch="$XBPS_TARGET_MACHINE" \
       '$1 == sl && ($3 == "" || $3 == "ignore" || $3 == arch) { print $2; exit; }' \
       "$mapshlibs"
     ```

     (`baris 144`).
   - Hasil `$2` adalah `<pkgname>-<version>_<revision>`. Hook memisahkan nama dan versi dengan `xbps-uhelper getpkgname` / `getpkgversion`, lalu membuat dependensi `pkgname>=version_revision` (`baris 150-158`).
   - Jika SONAME tidak ditemukan: `broken_shlibs=1` dan build abort dengan `cannot guess required shlibs, aborting!` kecuali `allow_unknown_shlibs` diset (`baris 169-170`).
   - Hook menulis `rdeps` dan `shlib-requires` (`baris 174-176`).

3. `pre-pkg/99-pkglint.sh` (`baris 184-236`):
   - Memeriksa apakah SONAME yang dihasilkan paket ada di `common/shlibs`.
   - Jika ada perubahan versi SONAME (SONAME bump), build abort dan meminta pembaruan `common/shlibs` serta rebuild reverse dependency.
   - Mencoba mencocokkan `provides` virtual dengan paket di `common/shlibs` (`baris 219-228`).

### 5.2 Ketergantungan pada template `srcpkgs`

- Dependensi runtime yang dihasilkan dari `common/shlibs` adalah **nama paket binary**, bukan path template (`baris 150-158`).
- Namun saat dependensi tersebut perlu dipasang ke masterdir, `xbps-install` memerlukan binary package yang tersedia di repo lokal/remote atau template yang bisa dibangun (`install_pkg_from_repos`, `build_dependencies.sh`).
- Untuk dependensi template (`depends`, `makedepends`, `hostmakedepends`, `checkdepends`), `install_pkg_deps` mencari template terlebih dahulu; jika tidak ditemukan, mencari repo (`build_dependencies.sh:180`, `230`, `280`, `330`).
- Kesimpulan: **menghapus template tidak langsung menghapus entri `common/shlibs`, tetapi membuat paket yang membutuhkan library tersebut hanya bisa dipenuhi dari binary repo jika templatenya dihapus.**

### 5.3 Analisis referensi `common/shlibs` ke `srcpkgs`

Data aktual:

- 4.690 entri aktif.
- 4.671 SONAME unik; 11 SONAME duplikat (misalnya `ld.so.1`, `libc.so`, `libnvidia-ml.so.1`).
- 2.469 pasangan paket/versi unik.
- 18 entri memiliki field ketiga `ignore`.
- Entri khusus arsitektur ada untuk `x86_64`, `i686`, `aarch64`, `riscv64`, `ppc`, `ppc64`, `mips`, `armv5tel`, `armv6l-musl`, `armv7l-musl`.

Pemetaan nama paket di `common/shlibs` ke `srcpkgs`:

| Kategori | Jumlah |
|---|---:|
| Nama paket yang cocok dengan direktori source package | 1.728 |
| Nama paket yang cocok dengan symlink subpaket | 562 |
| Nama paket yang **tidak memiliki template/direktori** di `srcpkgs` | 15 |

15 nama tanpa template saat ini:

`cpp-hocon`, `gtksourceview2`, `libEGL`, `libGL`, `libGLES`, `libglapi`, `libgnomecanvas`, `libgnomecanvasmm`, `libicu73`, `libllvm17`, `libclang17`, `libclang-cpp17`, `liblldb17`, `leatherman`, `libanthy`.

Penjelasan terverifikasi untuk sebagian:

- `libEGL`, `libGL`, `libGLES` dipenuhi oleh `provides="libGL-7.11_1 libEGL-7.11_1 libGLES-7.11_1"` di `srcpkgs/libglvnd/template:17`.
- `cpp-hocon`, `leatherman`, `libanthy`, `libgnomecanvas`, `libgnomecanvasmm`, dan paket lama lain tercatat di `srcpkgs/removed-packages/template` sebagai paket yang dihapus dari repo.
- `libicu73`, `libllvm17`, `libclang17`, `libclang-cpp17`, `liblldb17` adalah nama paket versi lama yang tidak memiliki template saat ini.

Ini membuktikan dua hal:

1. `common/shlibs` **bukan cermin 1:1 dari `srcpkgs`**. Baris untuk paket legacy/virtual tetap diperlukan untuk kompatibilitas binary lama atau SONAME yang masih dipertahankan.
2. Menghapus template tidak otomatis membuat baris `common/shlibs` salah, tetapi memangkas `common/shlibs` berdasarkan keberadaan template justru berbahaya.

---

## 6. Analisis `common/shlibs` (common/shlibs Analysis)

### 6.1 Format dan semantik

Header file (`common/shlibs:1-16`) menyatakan:

- Field 1: SONAME persis yang tertanam di binary.
- Field 2: pasangan `<paket>-<versi>_<revisi>` yang menyediakan SONAME.
- Field 3 opsional: pembatasan arsitektur, misalnya `x86_64` atau `armv6l-musl`, atau `ignore` untuk menandai agar dicek khusus.
- Jika beberapa paket menyediakan SONAME sama, **baris paling atas yang menang** (`first one (order top->bottom) is preferred`).

Contoh aturan arsitektur:

```text
libc.so musl1.1-1.1.24_8 armv6l-musl
libc.so musl1.1-1.1.24_8 armv7l-musl
libc.so musl-1.2.5_1
```

Baris armv6l/armv7l harus berada sebelum baris umum musl agar menang untuk arsitektur tersebut.

### 6.2 Temuan operasional

1. Hook `04-generate-runtime-deps.sh` hanya memprioritaskan baris dengan field ketiga kosong, `ignore`, atau sama dengan `XBPS_TARGET_MACHINE` (`baris 144`). Baris arsitektur lain dilewati.
2. `pre-pkg/99-pkglint.sh` juga membaca `common/shlibs` dan akan gagal jika SONAME bump tidak tercatat.
3. `common/shlibs` dapat dimerge otomatis oleh Git karena `.gitattributes:3` (`merge=union`), tetapi **urutan baris tetap penting** karena `awk ... exit` mengambil baris pertama yang cocok.
4. Karena itu, untuk Let-X:
   - Jangan memangkas `common/shlibs` berdasarkan template yang dihapus.
   - Jangan mengandalkan `merge=union` untuk mengganti baris SONAME yang sudah ada; override harus ditempatkan lebih awal atau baris upstream diubah secara eksplisit.
   - Jika Let-X menambah SONAME lokal, simpan sebagai file terpisah (misalnya `shlibs.local`) lalu hasilkan `common/shlibs` final secara deterministik saat sinkronisasi, atau tambahkan di bagian akhir untuk SONAME baru yang belum ada di upstream.

**Rekomendasi R-SHLIBS-1**

- **Path:** `common/shlibs`, `common/hooks/pre-pkg/04-generate-runtime-deps.sh`, `common/hooks/pre-pkg/99-pkglint.sh`.
- **Penjelasan:** Pertahankan seluruh `common/shlibs` upstream. Tambahkan mekanisme Let-X hanya untuk SONAME baru atau override yang disengaja.
- **Bukti:** `04-generate-runtime-deps.sh:86,144,169-170`; `99-pkglint.sh:184-236`; `.gitattributes:3`; 15 nama paket di `common/shlibs` tidak memiliki template.
- **Konsekuensi jika dihapus/dipangkas:** Paket kustom yang menautkan library dengan SONAME hilang akan gagal dengan `cannot guess required shlibs`; build lama/legacy bisa rusak; `pkglint` bisa salah melaporkan ketidaksesuaian.
- **Confidence:** Tinggi.

---

## 7. Komponen yang Dapat Dihapus (Removable Components)

### R-REMOVE-1: Template paket bawaan selain paket wajib

- **Path:** `srcpkgs/<pkgname>/` dan symlink subpaket `srcpkgs/<subpkg>` untuk paket yang *bukan*:
  - template target Let-X,
  - `srcpkgs/base-files`,
  - `srcpkgs/xbps-triggers`,
  - `srcpkgs/base-chroot` dan closure `bootstrap=yes` jika target `xbps-src bootstrap` harus tetap berfungsi.
- **Penjelasan teknis:**
  - `xbps-src` hanya membaca template target dan template dependensi yang diperlukan.
  - Template tidak diperlukan untuk binary package yang sudah tersedia di repo remote/lokal.
  - Symlink subpaket hanya diperlukan untuk resolusi dan build subpaket berdasarkan nama.
- **Bukti:**
  - `setup_pkg` hanya membaca `$XBPS_SRCPKGDIR/$basepkg/template` (`common/xbps-src/shutils/common.sh:475-484`).
  - `install_pkg_deps` memeriksa template lebih dulu, lalu repo (`build_dependencies.sh:180`, `230`, `280`, `330`).
  - Paket wajib path hardcode: `xbps-src:626-629` dan `common/xbps-src/shutils/chroot.sh:118-125`.
- **Konsekuensi penghapusan:**
  - Paket yang template-nya dihapus tidak bisa dibangun dari source.
  - `xbps-src pkg <nama-paket-terhapus>` gagal: template tidak ditemukan.
  - Jika paket tersebut dibutuhkan sebagai dependensi dan binary-nya tidak ada di repo, build dependensi gagal (`does not exist`).
  - `consistency-check` akan melaporkan dependensi yang tidak memiliki template.
  - `show-build-deps` untuk template yang bergantung pada paket terhapus bisa gagal (`show.sh:83-97`).
  - `bulk`/`xbps-checkvers` dan `purge-distfiles` hanya mencakup template yang tersisa.
- **Confidence:** Tinggi untuk penghapusan dari sudut pandang build paket tertentu; **Sedang** jika “operasi normal `xbps-src`” mensyaratkan kemampuan build semua paket upstream, karena dengan definisi itu template tidak boleh dihapus.

### R-REMOVE-2: File CI dan container

- **Path:** `.github/`, `common/travis/`, `common/container/`.
- **Penjelasan teknis:** File-file ini dipakai workflow CI/container upstream, bukan oleh `xbps-src` saat build. `xbps-src` tidak mereferensikan direktori `common/travis` atau `common/container`.
- **Bukti:** Pencarian referensi `common/travis` dan `.github` hanya ditemukan di konfigurasi workflow/CI; tidak ada pemanggilan di `xbps-src`, `common/xbps-src`, `common/hooks`, atau `common/environment`.
- **Konsekuensi:** Tidak memengaruhi build lokal. Kehilangan CI upstream, aturan lint, serta kemudahan sinkronisasi dengan upstream.
- **Confidence:** Tinggi untuk keamanan runtime; **Sedang** untuk kelayakan jika Let-X ingin mempertahankan kompatibilitas penuh dengan alur upstream.

### R-REMOVE-3: Skrip maintenance di `common/scripts/` selain `parse-py-metadata.py`

- **Path yang bisa dipertimbangkan untuk dihapus:** `common/scripts/check-custom-licenses`, `lint-commits`, `lint-conflicts`, `lint-version-change`, `lint2annotations.awk`, `xbps-cycles.py`, `gen-wrap-distfiles.py`.
- **Path yang harus dipertahankan:** `common/scripts/parse-py-metadata.py`.
- **Penjelasan:** `parse-py-metadata.py` dipanggil hook Python provides/dependency verification. Skrip lain hanya dipakai CI/maintenance.
- **Bukti:** `common/hooks/pre-pkg/04-generate-provides.sh:19`, `common/hooks/pre-pkg/06-verify-python-deps.sh:11`. Skrip lain hanya muncul di `.github/workflows` atau tidak direferensikan jalur build inti.
- **Konsekuensi:** Build paket Python tetap berjalan jika `parse-py-metadata.py` dipertahankan; kehilangan alat lint utama.
- **Confidence:** Tinggi.

### R-REMOVE-4: Dokumentasi dan metadata repo lain

- **Path:** `Manual.md`, `README.md`, `CONTRIBUTING.md`, `.mailmap`, `.github/ISSUE_TEMPLATE`, template PR/issue.
- **Penjelasan:** Tidak dibaca oleh `xbps-src`. `COPYING` sebaiknya dipertahankan untuk kepatuhan lisensi.
- **Bukti:** Tidak ada referensi runtime ke file-file tersebut di `xbps-src` atau `common/`.
- **Konsekuensi:** Tidak memengaruhi build. Kehilangan dokumentasi dan informasi kontribusi.
- **Confidence:** Tinggi untuk aspek build; **Rendah** untuk keputusan produk karena dokumentasi mungkin tetap diinginkan.

### R-REMOVE-5: Apakah `srcpkgs` bisa dikosongkan?

**Tidak.** `srcpkgs` tidak dapat dikosongkan secara aman. Minimal harus ada `srcpkgs/` dengan paket wajib dan template target.

Alasan terverifikasi:

1. **Build paket gagal total:** `setup_pkg` menolak jika `${XBPS_SRCPKGDIR}/${basepkg}/template` tidak ada (`common/xbps-src/shutils/common.sh:475-476`).
2. **Inisialisasi chroot gagal/miring:** `chroot_prepare` menyalin `base-files/files/passwd`, `group`, `hosts` (`common/xbps-src/shutils/chroot.sh:118-125`). Tanpa file ini, masterdir tidak memiliki user/group/host yang benar.
3. **Trigger gagal:** `XBPS_TRIGGERSDIR` menunjuk ke path kosong (`xbps-src:629`); hook metadata akan menolak trigger (`04-create-xbps-metadata-scripts.sh:323-330`).
4. **Bootstrap sumber mustahil:** target `bootstrap` membutuhkan template `base-chroot` dan closure-nya (`xbps-src:808-828`).
5. **Perintah pemeliharaan rusak:** `purge-distfiles` keluar dengan error jika tidak ada template (`purge_distfiles.sh:16-21`); `consistency-check` tidak punya input; `bulk`/`xbps-checkvers` tidak menemukan paket.
6. **Subpaket tidak bisa diresolusi berdasarkan nama** tanpa symlink `srcpkgs/<subpkg>` ke source package.

**Confidence:** Tinggi.

---

## 8. Komponen yang Harus Dipertahankan (Components That Must Be Preserved)

### R-KEEP-1: Seluruh inti `xbps-src`

- **Path:** `xbps-src`, `common/xbps-src/shutils/*`, `common/xbps-src/libexec/*`.
- **Penjelasan:** Semua skrip ini dimuat langsung atau menjadi entry point target build. Penghapusan salah satu fungsi akan merusak dispatch atau fase build.
- **Bukti:** `xbps-src:781-784` memuat semua `shutils/*.sh`; `build.sh:57-100` memanggil semua `libexec/*.sh`.
- **Konsekuensi jika dihapus:** `xbps-src` tidak berjalan atau fase build tertentu mati.
- **Confidence:** Tinggi.

### R-KEEP-2: Seluruh `common/environment`, `common/hooks`, `common/build-style`, `common/build-helper`, `common/wrappers`

- **Path:** `common/environment/*`, `common/hooks/*`, `common/build-style/*`, `common/build-helper/*`, `common/wrappers/*`.
- **Penjelasan:** Template apa pun bisa memakai `build_style` atau `build_helper` tertentu; hook menjalankan logika wajib (`do-extract`, `do-patch`, `post-install`, `pre-pkg`, `do-pkg`). Menghapus salah satunya membuat template yang memakai fitur tersebut gagal.
- **Bukti:** `common/xbps-src/shutils/common.sh:89-100` (build style), `747-757` (build helper), `305-315` (hooks); `common/hooks/README` menjelaskan semua fase; `common/build-style/README` mewajibkan `do_configure`, `do_build`, `do_install`.
- **Konsekuensi:** Build gaya tersebut gagal dengan `cannot find build style ...` atau hook hilang.
- **Confidence:** Tinggi.

### R-KEEP-3: `common/shlibs` dan `common/options.description`

- **Path:** `common/shlibs`, `common/options.description`.
- **Penjelasan:** `common/shlibs` wajib untuk resolusi dependensi runtime; `options.description` dibaca `show-options`.
- **Bukti:** `common/hooks/pre-pkg/04-generate-runtime-deps.sh:86,144`; `common/xbps-src/shutils/show.sh:143`.
- **Konsekuensi:** Build paket dengan shared library gagal; `show-options` kehilangan deskripsi/error source.
- **Confidence:** Tinggi.

### R-KEEP-4: `common/repo-keys`, `etc/defaults.conf`, `etc/defaults.virtual`, `etc/xbps.d/*`

- **Path:** `common/repo-keys/*.plist`, `etc/defaults.conf`, `etc/defaults.virtual`, `etc/xbps.d/*.conf`.
- **Penjelasan:** Kunci diperlukan untuk verifikasi repo; defaults.conf untuk default build; defaults.virtual untuk resolusi dependensi `virtual?`; konfigurasi xbps.d untuk repo lokal/remote saat bootstrap dan instalasi dependensi.
- **Bukti:** `xbps-src:479-480`; `build_dependencies.sh:27-30`; `chroot.sh` menyalin kunci repo dan konfigurasi `xbps.d` ke masterdir; `xbps-src:701-703` memakai `etc/xbps.d`.
- **Konsekuensi:** Sync repo gagal karena kunci hilang; dependensi virtual unresolved; dependensi binary tidak ditemukan.
- **Confidence:** Tinggi.

### R-KEEP-5: `srcpkgs/base-files`

- **Path:** minimal `srcpkgs/base-files/template`, `srcpkgs/base-files/files/passwd`, `srcpkgs/base-files/files/group`, `srcpkgs/base-files/files/hosts`. Sangat disarankan mempertahankan seluruh `srcpkgs/base-files/files/` agar build ulang `base-files` tetap berfungsi.
- **Penjelasan:** Path tersebut di-hardcode di `chroot_prepare`. Template `base-files` juga punya penanganan khusus di hook dan merupakan dependensi `base-chroot`.
- **Bukti:** `common/xbps-src/shutils/chroot.sh:118-125`; `srcpkgs/base-chroot/template` memuat `base-files`; `common/hooks/pre-pkg/99-pkglint.sh:13`, `common/hooks/pre-install/00-libdir.sh:6`, `common/hooks/post-install/00-libdir.sh:4`.
- **Konsekuensi jika dihapus:** Inisialisasi masterdir baru tidak lengkap; build ulang paket `base-files` tidak mungkin; bootstrap/paket yang bergantung pada `base-files` dari source gagal.
- **Confidence:** Tinggi.

### R-KEEP-6: `srcpkgs/xbps-triggers`

- **Path:** `srcpkgs/xbps-triggers/template`, `srcpkgs/xbps-triggers/files/*` (25 file).
- **Penjelasan:** Lokasi trigger di-hardcode `xbps-src:629`. Hook metadata memeriksa file trigger di lokasi ini untuk setiap paket yang memakai trigger.
- **Bukti:** `xbps-src:629`; `common/hooks/post-install/04-create-xbps-metadata-scripts.sh:323-330`; `srcpkgs/xbps-triggers/template` memasang file trigger ke `/usr/libexec/xbps-triggers`.
- **Konsekuensi jika dihapus:** Build paket dengan trigger gagal (`unknown trigger`); metadata INSTALL/REMOVE tidak dapat dibuat.
- **Confidence:** Tinggi.

### R-KEEP-7: `srcpkgs/base-chroot` dan closure bootstrap (opsional tergantung kebutuhan)

- **Path:** `srcpkgs/base-chroot/`, dan 50 direktori source package dengan `bootstrap=yes` (ditambah symlink subpaketnya), termasuk `srcpkgs/xbps/`, `srcpkgs/glibc/`, `srcpkgs/musl/`, `srcpkgs/gcc/`, `srcpkgs/binutils/`, `srcpkgs/chroot-*`, `srcpkgs/base-files/`, `srcpkgs/xbps-triggers/`, dll.
- **Penjelasan:** Diperlukan hanya jika `xbps-src bootstrap` (bootstrap dari source) harus tetap berfungsi. Untuk `binary-bootstrap` dan build paket setelahnya, `base-chroot` diambil dari repo remote.
- **Bukti:** `xbps-src:808-828`; `common/xbps-src/shutils/chroot.sh:16`; daftar 50 source package dengan `bootstrap=yes`.
- **Konsekuensi jika dihapus:** `xbps-src bootstrap` gagal. `binary-bootstrap` masih bisa berjalan bila repo remote menyediakan `base-chroot`.
- **Confidence:** Tinggi untuk fakta teknis; **Sedang** untuk keputusan apakah Let-X perlu mendukung source bootstrap.

### R-KEEP-8: Template target dan konvensi symlink subpaket Let-X

- **Path:** `srcpkgs/<let-x-pkg>/template`, `srcpkgs/<subpkg> -> <sourcepkg>`.
- **Penjelasan:** `xbps-src` membaca template dari `srcpkgs/<pkgname>/template`. Symlink subpaket diperlukan agar subpaket dapat dibuild/diresolusi berdasarkan nama (`setup_pkg` menangani symlink di `common.sh:518-529`; `show_eval_dep` melakukan `readlink -f` di `show.sh:97`).
- **Bukti:** `common/xbps-src/shutils/common.sh:475-484`, `518-529`; `common/xbps-src/shutils/show.sh:83-97`.
- **Konsekuensi jika tidak ada symlink:** `xbps-src pkg <subpkg>` gagal; dependensi pada nama subpaket tidak ditemukan sebagai template dan harus dicari di repo.
- **Confidence:** Tinggi.

### R-KEEP-9: Git dan metadata waktu build

- **Path:** repositori Git backend (`$XBPS_DISTDIR`), `common/environment/setup/git.sh`, dan opsi `etc/conf` (`XBPS_USE_BUILD_MTIME`, `XBPS_USE_GIT_REVS`).
- **Penjelasan:** `xbps-src` mensyaratkan `git` atau `chroot-git` (`xbps-src:594-601`). Hook environment memakai `git ls-files template` dan commit HEAD untuk `SOURCE_DATE_EPOCH`, serta `git rev-parse` untuk `XBPS_GIT_REVS` (`common/environment/setup/git.sh:16-36`). Template kustom yang tidak dilacak Git akan memakai `stat_mtime` template sebagai `SOURCE_DATE_EPOCH`.
- **Bukti:** `xbps-src:594-601`; `common/environment/setup/git.sh:1-36`; `common/hooks/post-install/05-generate-gitrevs.sh:20` (`cd $XBPS_SRCPKGDIR`).
- **Konsekuensi jika diabaikan:** Build gagal jika git tidak tersedia; reproducibility berubah; `XBPS_USE_GIT_REVS` dapat memasukkan SHA yang tidak sesuai.
- **Confidence:** Tinggi.

---

## 9. Risiko Potensial (Potential Risks)

| ID | Risiko | Pemicu | Konsekuensi | Mitigasi | Confidence |
|---|---|---|---|---|---|
| R1 | Template dependensi hilang | Menghapus `srcpkgs/<dep>` padahal template kustom menunjuk ke `<dep>` | `install_pkg_deps` gagal `does not exist` jika binary tidak ada di repo | Pertahankan repo remote/lokal atau pulihkan template dari upstream | Tinggi |
| R2 | `common/shlibs` dipangkas | Menghapus baris karena templatenya dihapus | `cannot guess required shlibs, aborting!` untuk library yang masih dipakai | Pertahankan file penuh; tambah lokal secara terkontrol | Tinggi |
| R3 | Trigger hilang | Menghapus `srcpkgs/xbps-triggers/files` | `unknown trigger` di hook metadata | Pertahankan seluruh file trigger | Tinggi |
| R4 | `base-files` hilang | Menghapus `srcpkgs/base-files/files/passwd/group/hosts` | Masterdir baru tanpa user/group/hosts; `cp` gagal | Pertahankan direktori `srcpkgs/base-files` | Tinggi |
| R5 | Source bootstrap rusak | Menghapus `base-chroot`/paket `bootstrap=yes` | `xbps-src bootstrap` gagal | Pertahankan closure bootstrap atau dokumentasikan hanya dukungan binary bootstrap | Tinggi |
| R6 | `show-build-deps` gagal | Template dependensi hilang tetapi masih dipakai di `makedepends` | `show_eval_dep` error | Simpan template dependensi atau patch tooling bila perlu | Tinggi |
| R7 | `consistency-check` gagal | Banyak dependensi tanpa template | Banyak peringatan `unsatisfied ... does not exist` | Gunakan hanya untuk template kustom atau filter hasil | Tinggi |
| R8 | `merge=union` merusak urutan override `common/shlibs` | Dua sisi menambah/mengubah SONAME sama | First-match `awk` mengambil paket yang salah | Kelola `shlibs` dengan skrip deterministik; uji hasil merge | Sedang |
| R9 | `.gitignore` menyembunyikan folder Let-X | Menambah folder level atas baru tanpa whitelist | File tidak masuk Git | Tambahkan whitelist di `.gitignore` fork Let-X | Tinggi |
| R10 | Skrip CI/maintenance dihapus | Menghapus `common/scripts/parse-py-metadata.py` | Hook provides/verify Python gagal | Pertahankan file itu | Tinggi |
| R11 | Kehilangan kunci/config repo | Menghapus `common/repo-keys` atau `etc/xbps.d` | Sync/verifikasi repo remote gagal | Pertahankan; sesuaikan repo target Let-X | Tinggi |
| R12 | Build non-reproducible | Repo bukan Git atau template tidak dilacak | `SOURCE_DATE_EPOCH` dari mtime; perilaku berbeda | Pertahankan Git repository; dokumentasikan `XBPS_USE_BUILD_MTIME` | Sedang |
| R13 | Symlink direktori eksternal di `srcpkgs` | Menaruh symlink `srcpkgs/foo -> ../external/foo` | `purge_distfiles` memakai `find ... -type d` sehingga melewatkan symlink; perilaku Git/checkvers perlu diuji | Gunakan direktori nyata di `srcpkgs` (hasil sinkronisasi), bukan symlink direktori eksternal | Sedang |
| R14 | Menghapus build-style/helper | Template kustom memakai gaya/helper tersebut | Gagal `cannot find build style/helper` | Pertahankan semua build-style/helper atau audit pemakaian | Tinggi |

---

## 10. Rekomendasi Struktur Backend Minimal untuk Let-X (Recommended Minimal Backend Structure for Let-X)

### 10.1 Prinsip desain

1. **Jangan memodifikasi jalur hardcode `XBPS_SRCPKGDIR` atau `XBPS_TRIGGERSDIR`.** Pertahankan `xbps-src` upstream agar kompatibel.
2. **Pisahkan infrastruktur inti dari data template.** Infrastruktur (`xbps-src`, `common/`, `etc/`) relatif kecil dan harus mengikuti upstream; template adalah lapisan data yang dikelola Let-X.
3. **Gunakan direktori nyata di `srcpkgs/` untuk template kustom.** Ini menghindari masalah `find -type d`, resolusi `git ls-files`, dan perilaku `xbps-checkvers`.
4. **Jangan memangkas `common/shlibs`.** Simpan file upstream utuh; tambahkan override lokal dengan urutan yang terkontrol.

### 10.2 Struktur direktori yang disarankan

```text
let-x-backend/
├── xbps-src                         # upstream, tanpa perubahan
├── common/                          # upstream core
│   ├── xbps-src/                    # shutils + libexec
│   ├── environment/
│   ├── hooks/
│   ├── build-style/
│   ├── build-helper/
│   ├── wrappers/
│   ├── build-profiles/
│   ├── cross-profiles/
│   ├── chroot-style/
│   ├── repo-keys/
│   ├── scripts/parse-py-metadata.py  # wajib; skrip CI opsional
│   ├── shlibs                       # hasil sinkronisasi upstream + lokal
│   └── options.description
├── etc/
│   ├── defaults.conf
│   ├── defaults.virtual
│   └── xbps.d/                      # repo Let-X + repo Void
├── srcpkgs/
│   ├── base-files/                  # wajib: template + files/passwd, group, hosts
│   ├── xbps-triggers/               # wajib: template + files/*
│   ├── base-chroot/                 # jika source bootstrap didukung
│   ├── <bootstrap-closure>/         # jika source bootstrap didukung
│   └── <let-x-pkg>/                 # direktori nyata template kustom
│       ├── template
│       ├── files/                   # opsional
│       ├── patches/                 # opsional
│       └── update                   # opsional
├── let-x/                           # (opsional) penyimpanan master template/konfigurasi Let-X
├── shlibs.local                     # (opsional) tambahan SONAME lokal
├── hostdir/                         # runtime, tidak di-commit
└── masterdir-<arch>/                # runtime, tidak di-commit
```

Catatan:

- Jika Let-X menyimpan template master di `let-x/packages/<pkg>`, buat proses sinkronisasi yang **menyalin/menghasilkan direktori nyata** ke `srcpkgs/<pkg>`, bukan symlink direktori sumber.
- Symlink subpaket relatif di dalam `srcpkgs/` tetap boleh dan diperlukan: `srcpkgs/<subpkg> -> <sourcepkg>`.
- File di `srcpkgs/base-files/files/` sebaiknya dipertahankan lengkap dari upstream (`srcpkgs/base-files/files/`), bukan hanya tiga file hardcode, agar build ulang `base-files` tetap dimungkinkan.
- `common/repo-keys/` dipertahankan; bila Let-X memakai repo sendiri, tambahkan kunci yang sesuai.
- `.gitignore` fork Let-X perlu whitelist untuk folder tambahan Let-X (misalnya `!/let-x`, `!/shlibs.local`), karena aturan upstream `/*` mengabaikan folder baru level atas.

### 10.3 Integrasi template eksternal/kustom

**Rekomendasi R-INT-1: Materialisasi ke `srcpkgs/`**

- **Path:** `srcpkgs/<pkgname>/template` (target akhir).
- **Penjelasan:** `xbps-src` hanya mengenali `srcpkgs/<pkgname>/template`; tidak ada variabel konfigurasi untuk memindahkan lokasi `srcpkgs`. Let-X dapat menyimpan sumber template di tempat lain, tetapi sebelum build harus ada direktori nyata di `srcpkgs/`.
- **Bukti:** `xbps-src:626` (`readonly XBPS_SRCPKGDIR`), `common/xbps-src/shutils/common.sh:475-484`.
- **Konsekuensi:** Template di luar `srcpkgs/` tidak akan ditemukan; symlink direktori eksternal berisiko pada tooling yang memakai `find -type d` (misalnya `purge_distfiles.sh:16`).
- **Confidence:** Tinggi.

**Rekomendasi R-INT-2: Subpaket memakai symlink relatif**

- **Path:** `srcpkgs/<subpkg> -> <sourcepkg>`.
- **Penjelasan:** Konvensi upstream ini diproses oleh `setup_pkg` (`common.sh:518-529`), `show.sh:97`, dan `bulk.sh:4-12`.
- **Bukti:** Data `srcpkgs` menunjukkan 5.434 symlink subpaket; contoh `srcpkgs/zlib-devel -> zlib`.
- **Konsekuensi:** Tanpa symlink, build/resolusi subpaket berdasarkan nama gagal.
- **Confidence:** Tinggi.

**Rekomendasi R-INT-3: Update backend secara periodik dari upstream**

- **Path:** `xbps-src`, `common/`, `etc/`, `srcpkgs/base-files`, `srcpkgs/xbps-triggers`.
- **Penjelasan:** Simpan snapshot upstream, lalu sinkronkan perubahan upstream secara berkala (misalnya merge/rebase dari remote upstream atau subtree vendor). Karena jalurnya hardcode dan hook/metadata dapat berubah antar versi, setiap sinkronisasi harus diuji.
- **Bukti:** `xbps-src` menetapkan versi `XBPS_SRC_VERSION="113"` (`xbps-src:389`) dan mensyaratkan `XBPS_VERSION_REQ="0.60"` (`xbps-src:385`); path inti hardcode (`xbps-src:626-633`); `common/environment/setup/git.sh` bergantung pada Git.
- **Konsekuensi jika tidak dipelihara:** `xbps-src` lokal bisa tidak cocok dengan `common/xbps-src`/hook; `common/shlibs` bisa usang; build gagal setelah perubahan upstream.
- **Confidence:** Sedang (bergantung pada model pemeliharaan Let-X).

### 10.4 Kompatibilitas dengan upstream Void

- Pertahankan `xbps-src`, `common/xbps-src`, `common/environment`, `common/hooks`, `common/build-style`, `common/build-helper`, `common/wrappers`, `common/build-profiles`, `common/cross-profiles`, `common/chroot-style`, `common/repo-keys`, `common/options.description`, `common/scripts/parse-py-metadata.py` semirip mungkin dengan upstream.
- Perubahan Let-X sebaiknya terkonsentrasi pada:
  - `srcpkgs/` (template kustom + paket wajib),
  - `etc/xbps.d/` (repo),
  - `etc/conf` (tidak di-commit; opsional),
  - `common/shlibs` melalui proses merge terkontrol,
  - `.gitignore` fork.
- Pertahankan `base-files` dan `xbps-triggers` dari upstream. Jika Let-X membuat perubahan pada keduanya, catat sebagai patch terpisah agar mudah di-rebase.

---

## 11. Strategi Migrasi dan Pemeliharaan (Migration and Maintenance Strategy)

### 11.1 Tahap migrasi yang disarankan

1. **Baseline:** Catat commit upstream (`fe508c3beef`) dan simpan salinan penuh sebagai rujukan rollback.
2. **Pisahkan lapisan:**
   - Core: `xbps-src`, `common/`, `etc/`.
   - Data: `srcpkgs/`.
   - Runtime: `hostdir/`, `masterdir-*/` (jangan di-commit).
3. **Bentuk `srcpkgs` minimal:**
   - Pertahankan `base-files`, `xbps-triggers`.
   - Jika source bootstrap didukung: pertahankan `base-chroot` + 50 direktori source `bootstrap=yes` beserta symlink subpaketnya.
   - Tambahkan template Let-X sebagai direktori nyata di `srcpkgs/<pkg>`.
   - Hapus template lain dari fork Let-X hanya setelah yakin dependensi binary tersedia di repo.
4. **Hapus komponen non-runtime secara terpisah:** CI/container/docs/maintenance scripts; lakukan setelah memastikan workflow Let-X sendiri tidak membutuhkannya.
5. **Validasi wajib pada fork Let-X:**
   - `xbps-src binary-bootstrap` pada masterdir bersih.
   - Build minimal satu template Let-X tanpa dependensi luar.
   - Build template Let-X dengan subpaket dan symlink subpaket.
   - Build template Let-X yang menautkan library sistem (menguji `common/shlibs`).
   - Build template Let-X yang memakai trigger (misalnya `make_dirs` / `system_accounts`).
   - `xbps-src show-options`, `show-deps`, `show-shlib-requires`.
   - `xbps-src consistency-check` (perhatikan peringatan dependensi yang sengaja dihapus).
   - Jika source bootstrap didukung: uji `xbps-src bootstrap` di lingkungan terpisah.
   - Catatan: langkah-langkah ini belum dijalankan dalam analisis ini.

### 11.2 Strategi pemeliharaan

- **Pin dan sinkronkan upstream:** gunakan commit/tag upstream yang diketahui; lakukan merge/rebase berkala; jangan mengubah struktur `common/` tanpa alasan.
- **Kelola `common/shlibs` secara deterministik:** simpan file upstream utuh dan file tambahan lokal; hasilkan `common/shlibs` final dengan urutan yang benar. Uji SONAME yang terduplikasi karena first-match.
- **Jaga invariant hardcode:** tambahkan pemeriksaan otomatis di pipeline Let-X untuk memastikan:
  - `XBPS_SRCPKGDIR` masih `$XBPS_DISTDIR/srcpkgs`,
  - `XBPS_TRIGGERSDIR` masih `$XBPS_SRCPKGDIR/xbps-triggers/files`,
  - `srcpkgs/base-files/files/{passwd,group,hosts}` ada,
  - `srcpkgs/xbps-triggers/files` ada,
  - `common/scripts/parse-py-metadata.py` ada.
- **Rencana pemulihan dependensi:** simpan daftar template upstream yang dihapus agar dapat dipulihkan cepat jika repo remote tidak menyediakan binary tertentu.
- **Kebijakan repositori:** arahkan `etc/xbps.d` ke repo Let-X dan repo Void yang sesuai; pertahankan `common/repo-keys`. Jika ingin build offline, semua dependensi harus tersedia sebagai binary di repo lokal karena template bawaan sudah dihapus.
- **Kebijakan Git:** pertahankan backend sebagai repo Git; jika template kustom tidak dilacak Git, pahami fallback `stat_mtime` di `common/environment/setup/git.sh` atau aktifkan `XBPS_USE_BUILD_MTIME` di `etc/conf` (jangan mengubah `etc/defaults.conf` langsung).

### 11.3 Ringkasan keputusan yang direkomendasikan

| Keputusan | Rekomendasi | Alasan utama | Confidence |
|---|---|---|---|
| Kosongkan `srcpkgs` | **Jangan** | Path hardcode `base-files`, `xbps-triggers`, target template wajib | Tinggi |
| Pertahankan `common/` inti | **Ya, seluruhnya** (CI opsional) | Dimuat langsung oleh `xbps-src`/hook | Tinggi |
| Pertahankan `common/shlibs` | **Ya, penuh** | Resolusi runtime dependency & pkglint | Tinggi |
| Hapus template bawaan non-wajib | **Ya, selektif** | Mengurangi ukuran; risiko dependensi jika binary repo tidak tersedia | Tinggi (dengan syarat) |
| Pertahankan `base-files` + `xbps-triggers` | **Wajib** | Path hardcode di `xbps-src` dan `chroot.sh` | Tinggi |
| Pertahankan `base-chroot` + 50 paket bootstrap | **Disarankan** jika source bootstrap perlu | `xbps-src bootstrap` membutuhkannya | Tinggi (fakta), Sedang (kebutuhan) |
| Taruh template kustom di `srcpkgs/<pkg>` | **Wajib** | Lokasi template hardcode | Tinggi |
| Pertahankan Git backend | **Ya** | `xbps-src` dan `setup/git.sh` bergantung pada Git | Tinggi |
| Sinkronkan upstream berkala | **Ya** | Keamanan, perbaikan hook, pembaruan `shlibs` | Sedang |
