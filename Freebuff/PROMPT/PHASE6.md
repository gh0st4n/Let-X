# Phase 6 — Dependency Resolver

## Tujuan

Membangun resolver Let-X untuk membantu menemukan paket dan source template lintas repository, sambil mempertahankan `xbps-src` sebagai otoritas untuk dependency build yang memerlukan evaluasi upstream.

## Prasyarat

Baca master plan dan laporan Phase 1–5. Gunakan repository adapter serta backend integration yang telah disepakati.

## Batas tanggung jawab

Resolver Let-X membantu:
- menemukan paket;
- mengidentifikasi sumber paket;
- membangun dependency graph sejauh informasinya tersedia;
- mendeteksi dependency yang belum tersedia;
- menjelaskan rencana pemenuhan dependency.

Resolver Let-X tidak boleh mengklaim menggantikan evaluasi penuh template shell atau dependency resolver internal XBPS-SRC.

## Ruang lingkup

1. Normalisasi metadata paket dari seluruh adapter.
2. Bedakan binary package, source template, dan dependency host.
3. Dukung jenis dependency template:
   - `depends`;
   - `makedepends`;
   - `hostmakedepends`;
   - `checkdepends`.
4. Pertimbangkan version constraints, conditional dependencies, virtual packages, subpackages, dan dependency cycles.
5. Buat dependency graph dengan asal dan alasan setiap edge.
6. Deduplikasi paket dan resolusi konflik nama/versi berdasarkan kebijakan yang terdokumentasi.
7. Tentukan strategi ketika dependency hanya tersedia sebagai source template.
8. Bedakan dependency yang dapat dianalisis statis dari yang membutuhkan evaluasi shell atau informasi build-time.
9. Berikan pesan dependency missing yang menyebut paket, jenis dependency, dan sumber yang telah diperiksa.
10. Sediakan dry-run/plan sebelum operasi yang mengubah filesystem atau menjalankan build.

## Strategi analisis template

Template XBPS adalah shell script dan dapat menggunakan variabel, fungsi, conditional, helper, serta metadata yang dievaluasi oleh environment upstream. Karena itu:
- jangan mengandalkan regex sebagai parser lengkap;
- jangan mengeksekusi template tidak tepercaya hanya untuk memperoleh dependency;
- dokumentasikan false positive dan false negative;
- gunakan metadata upstream atau mekanisme aman yang telah diverifikasi bila tersedia;
- serahkan keputusan final build dependency kepada `xbps-src`.

## Skenario uji

Gunakan `mcpelauncher` dan `mcpelauncher-ui` jika template referensinya tersedia. Verifikasi isi template aktual dan alur:
1. mencari paket UI;
2. menemukan source template;
3. membaca dependency yang dideklarasikan;
4. mencari dependency pada binary repository, VUR, dan external repository;
5. mengidentifikasi dependency yang belum tersedia;
6. menyiapkan rencana pemenuhan tanpa otomatis menjalankan build.

Jangan mengarang dependency yang tidak ditemukan pada template atau metadata aktual.

## Pengujian

Tambahkan test untuk graph, dependency cycle, duplicate, missing dependency, version constraint, virtual package, conditional/static limitation, dan perbedaan binary/source. Gunakan fixture agar test deterministik.

## Deliverable

Simpan `./Freebuff/Report-LetX/Phase6.md` berisi model data, algoritma, batasan analisis, contoh dependency graph, hasil skenario uji, dan keputusan integrasi dengan `xbps-src`.

## Kriteria selesai

Resolver menghasilkan dependency plan yang dapat dijelaskan dan tidak mengklaim kepastian di luar data yang tersedia. Berhenti dan tunggu persetujuan sebelum Phase 7.
