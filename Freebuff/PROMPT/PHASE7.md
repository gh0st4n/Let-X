# Phase 7 — Integration Testing

## Tujuan

Memastikan seluruh komponen Let-X bekerja bersama melalui skenario nyata, dengan pengujian yang dapat diulang dan tanpa efek samping yang tidak disetujui.

## Prasyarat

Baca master plan dan laporan Phase 1–6. Pastikan implementasi fase sebelumnya telah disetujui.

## Ruang lingkup pengujian

1. Config loading, validation, dan migration.
2. CLI command parsing, dispatch, error, dan exit code.
3. Database lifecycle dan konsistensi.
4. Repository adapters, cache, prioritas, dan deduplikasi.
5. Binary package vs source template.
6. Backend path validation dan subprocess wrapper.
7. Template materialization, conflict, rollback, dan manifest.
8. Dependency graph dan unresolved dependency reporting.
9. Alur end-to-end `search`, `info`, `list`, `get`, `Sync`, dan `xbps-src` sesuai kontrak CLI.
10. Penanganan offline, timeout, repository invalid, backend hilang, dan permission error.

## Skenario end-to-end

Uji skenario `mcpelauncher-ui` jika template dan sumbernya tersedia:
- cari paket;
- tampilkan informasi sumber;
- identifikasi dependency;
- tentukan mana dependency binary dan mana source template;
- siapkan template yang diperlukan;
- tampilkan rencana build;
- jangan melakukan build atau instalasi tanpa persetujuan eksplisit.

Jika skenario tidak dapat dijalankan, dokumentasikan penyebab dan bukti. Jangan mengganti hasil dengan asumsi.

## Aturan keamanan test

- Utamakan unit test dan integration test dengan fixture/mock.
- Hindari perubahan pada sistem host.
- Jangan menjalankan build paket, instalasi, atau operasi destruktif tanpa persetujuan.
- Gunakan direktori sementara untuk operasi filesystem.
- Jangan memakai repository live jika fixture dapat menguji perilaku yang sama.
- Bersihkan hanya artefak test yang dibuat oleh test itu sendiri.
- Jangan menghapus cache atau file pengguna.

## Hasil dan diagnosis

Untuk setiap test, catat:
- perintah;
- environment dan versi relevan;
- hasil pass/fail/skip;
- error utama;
- apakah masalah berasal dari kode, environment, jaringan, atau dependency eksternal.

Perbaiki hanya masalah yang berada dalam ruang lingkup fase ini dan tidak mengubah kontrak yang telah disetujui. Jika diperlukan perubahan desain lintas fase, hentikan dan laporkan.

## Deliverable

Simpan `./Freebuff/Report-LetX/Phase7.md` berisi test plan, skenario, hasil, bug yang ditemukan, perbaikan, regression test, dan keterbatasan.

## Kriteria selesai

Alur utama teruji, regression test lulus, dan semua test yang dilewati memiliki alasan. Berhenti dan tunggu persetujuan sebelum Phase 8.
