# Phase 5 — XBPS-SRC Backend Integration

## Tujuan

Mengintegrasikan backend `xbps-src` ke Let-X tanpa menduplikasi atau merusak mekanisme build dan dependency bawaan Void Linux.

## Prasyarat

Baca master plan serta laporan Phase 1–4. Audit Phase 1 menjadi acuan utama untuk struktur backend aktual.

## Lokasi backend

Root backend adalah:

```text
./letx/backend/
```

Jangan membuat atau mengasumsikan direktori `./letx/backend/void-packages/`.

## Prinsip integrasi

- `xbps-src` tetap menjadi mekanisme utama untuk menjalankan build paket.
- Let-X bertanggung jawab menemukan, memvalidasi, menyiapkan, dan mengelola source template.
- Jangan menulis ulang fungsi internal XBPS-SRC yang sudah tersedia.
- Jangan menghapus komponen upstream yang diperlukan untuk bootstrap, metadata, dependency, atau build.
- Jangan mengosongkan `srcpkgs/` tanpa audit dependency dan persetujuan eksplisit.

## Ruang lingkup

1. Validasi backend path dan kelengkapan komponen runtime.
2. Deteksi executable `xbps-src` dan konfigurasi backend.
3. Definisikan interface Python untuk menjalankan operasi backend.
4. Kelola environment, working directory, timeout, stdout/stderr, dan exit code.
5. Teruskan argumen menggunakan subprocess argument list.
6. Bedakan operasi yang hanya mengambil template dengan operasi yang menjalankan build.
7. Siapkan source template ke `./letx/backend/srcpkgs/<pkgname>/` dengan validasi.
8. Pertahankan file template, patch, file pendukung, dan permission yang diperlukan.
9. Terapkan update atomik dan rollback jika penyiapan gagal.
10. Catat asal template dan file yang dikelola Let-X melalui manifest atau mekanisme tracking yang dirancang.
11. Pastikan template yang sudah ada tidak tertimpa tanpa aturan konflik yang jelas.
12. Jangan menghapus template yang tidak dikelola Let-X.

## Dependency dan metadata

Jangan menggantikan resolver upstream. Evaluasi bagaimana `xbps-src` memakai metadata dan dependency template. Perhatikan `common/shlibs`, repository keys, virtual package metadata, bootstrap packages, serta file konfigurasi lain berdasarkan hasil audit aktual.

Jika suatu operasi membutuhkan dependency host atau hak akses khusus, dokumentasikan dan minta persetujuan sebelum menjalankannya.

## Keamanan

- Tolak nama paket/path yang mengandung traversal.
- Jangan mengeksekusi script template saat hanya melakukan fetch atau inspeksi.
- Jangan mengikuti symlink keluar dari target backend saat menyalin file.
- Batasi operasi penghapusan hanya pada file yang kepemilikannya dapat dibuktikan.
- Jangan menjalankan build secara implisit dari command `get`.
- Laporkan command yang akan dijalankan dan hasilnya.

## Pengujian

Gunakan unit test dan fixture untuk path, copy, conflict, manifest, rollback, dan subprocess. Jangan menjalankan build paket kecuali ada persetujuan eksplisit untuk pengujian build.

## Deliverable

Simpan `./Freebuff/Report-LetX/Phase5.md` berisi arsitektur integrasi, daftar operasi, alur template materialization, pengamanan, file berubah, test, dan batasan.

## Kriteria selesai

Let-X dapat memvalidasi backend dan menyiapkan template dengan aman, serta memanggil `xbps-src` melalui interface yang teruji tanpa mengambil alih tanggung jawab internalnya. Berhenti dan tunggu persetujuan sebelum Phase 6.
