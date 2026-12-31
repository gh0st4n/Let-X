# Phase 1 — Project Audit

## Tujuan

Lakukan audit menyeluruh terhadap kondisi aktual Let-X sebelum implementasi atau refactoring. Fase ini bersifat observasi dan analisis saja.

## Instruksi utama

Baca master plan `./Freebuff/LetX.md` jika tersedia. Periksa struktur proyek aktual; jangan mengasumsikan path, nama modul, atau implementasi berdasarkan dokumentasi lama.

## Ruang lingkup audit

1. Struktur direktori dan file proyek.
2. Seluruh source code Python Let-X.
3. Tanggung jawab modul, class, function, import, dan hubungan antarmodul.
4. Implementasi CLI, parsing argumen, alur command, dan error handling.
5. Konfigurasi `letx.conf`, default, validasi, serta penanganan path.
6. Integrasi VUR dan kategori repository.
7. Implementasi database, schema, lifecycle, dan konsistensi data.
8. Integrasi repository eksternal dan format metadata yang didukung.
9. Seluruh backend XBPS-SRC yang berada langsung di `./letx/backend/`.
10. Test suite, cakupan pengujian, fixture, dan efek samping test.
11. Dokumentasi serta file referensi di `./Freebuff/`.

## Audit backend XBPS-SRC

Periksa keberadaan dan fungsi aktual komponen seperti `xbps-src`, `common/`, `etc/`, `srcpkgs/`, metadata shared libraries, repository keys, build helpers, build styles, hooks, environment, virtual packages, dan kebutuhan bootstrap. Daftar tersebut adalah petunjuk pemeriksaan, bukan asumsi bahwa semua path pasti ada.

Analisis:
- komponen inti yang diperlukan agar `xbps-src` bekerja;
- relasi template dan metadata;
- mekanisme dependency bawaan;
- risiko jika `srcpkgs/` dikosongkan;
- template bootstrap atau paket dasar yang mungkin diperlukan;
- bagian yang tidak aman untuk dihapus;
- perbedaan fungsi backend upstream dan tanggung jawab Let-X.

Backend root wajib ditulis sebagai `./letx/backend/`, bukan `./letx/backend/void-packages/`.

## Audit dependency resolver

Evaluasi kebutuhan resolver Let-X untuk:
- paket binary dari repository resmi Void;
- paket/template dari VUR;
- repository eksternal;
- `depends`, `makedepends`, `hostmakedepends`, dan `checkdepends`;
- conditional dependencies, version constraints, virtual packages, subpackages, dan dependency cycles;
- dependency yang baru dapat diketahui saat template dievaluasi atau build berjalan.

Jangan menganggap parsing regex sederhana cukup untuk memahami seluruh template shell XBPS. Pisahkan hal yang dapat diketahui secara statis dari hal yang membutuhkan evaluasi mekanisme upstream.

Gunakan template contoh yang tersedia, termasuk `mcpelauncher` dan `mcpelauncher-ui` jika file tersebut memang ada. Verifikasi hubungan dependency dari isi template aktual.

## Batasan

- Jangan mengubah, memindahkan, atau menghapus source code.
- Jangan menginstal dependency.
- Jangan menjalankan build paket.
- Jangan mengubah sistem host.
- Jangan memperbaiki bug pada fase ini.
- Satu-satunya file baru yang boleh dibuat adalah laporan fase yang ditentukan di bawah.

## Standar bukti

Untuk setiap temuan penting, sertakan:
- path file aktual;
- nama fungsi/class/variabel atau bagian konfigurasi;
- nomor baris jika tersedia;
- perilaku yang diamati;
- dampak;
- level CRITICAL/HIGH/MEDIUM/LOW;
- status: terverifikasi, indikasi, atau belum dapat dipastikan.

Catat juga file referensi `./Freebuff/` yang dibaca dan informasi yang diperoleh dari masing-masing file.

## Deliverable

Simpan laporan lengkap ke:

```text
./Freebuff/Report-LetX/Phase1.md
```

Laporan minimal mencakup:
1. Executive Summary.
2. Snapshot struktur proyek aktual.
3. Arsitektur dan inventaris modul Python.
4. Audit CLI.
5. Audit konfigurasi.
6. Audit VUR.
7. Audit database.
8. Audit repository eksternal.
9. Audit lengkap backend XBPS-SRC.
10. Analisis dependency resolver.
11. Audit test.
12. Temuan bug dan risiko.
13. Fitur yang belum tersedia.
14. Urutan implementasi yang direkomendasikan untuk Phase 2–8.
15. Daftar referensi yang diperiksa.
16. Keterbatasan audit.
17. Checklist verifikasi.

## Verifikasi akhir

- Pastikan `./Freebuff/Report/Phase1.md` benar-benar ada dan dapat dibaca.
- Pastikan struktur proyek dan backend root sesuai filesystem aktual.
- Pastikan setiap klaim penting memiliki bukti atau diberi label belum terverifikasi.
- Pastikan tidak ada source code yang berubah.
- Jangan mulai Phase 2.

Berhenti setelah laporan disimpan dan diverifikasi. Tunggu persetujuan eksplisit.
