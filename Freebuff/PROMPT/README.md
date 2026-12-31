# Let-X — Phase Prompts

Direktori ini berisi prompt kerja terstruktur untuk pengembangan Let-X dalam delapan fase.

## Daftar fase

| File | Fase | Fokus |
|---|---|---|
| `PHASE1.md` | Project Audit | Audit kondisi aktual proyek tanpa mengubah source code. |
| `PHASE2.md` | Configuration Management | Merancang dan merapikan konfigurasi TOML. |
| `PHASE3.md` | CLI Restructuring | Menata CLI dan kontrak perintah Let-X. |
| `PHASE4.md` | Repository Management | Mengelola VUR, repositori resmi Void, dan repositori eksternal. |
| `PHASE5.md` | XBPS-SRC Backend Integration | Mengintegrasikan backend `xbps-src` secara aman. |
| `PHASE6.md` | Dependency Resolver | Menyusun resolusi paket binary dan source template. |
| `PHASE7.md` | Integration Testing | Menguji alur lintas komponen dan kasus nyata. |
| `PHASE8.md` | Documentation & Final Audit | Menyelesaikan dokumentasi dan audit akhir. |

## Cara menggunakan

1. Pastikan working directory berada di root proyek Let-X.
2. Baca `LetX.md` sebagai master plan jika file tersebut tersedia.
3. Baca prompt fase yang akan dijalankan.
4. Jalankan hanya satu fase dalam satu waktu.
5. Simpan laporan ke `../Report/PhaseN.md`.
6. Tinjau hasil dan berikan persetujuan sebelum melanjutkan ke fase berikutnya.

## Kontrak proyek

- Jangan menebak struktur proyek. Periksa filesystem aktual.
- Root backend `void-packages` adalah `./letx/backend/`.
- `./Freebuff/` adalah direktori referensi dan prompt; jangan menganggap semua isinya sebagai source code.
- Jangan mengganti atau menghapus perilaku yang sudah bekerja tanpa alasan dan bukti.
- Jangan menambahkan dependency tanpa kebutuhan yang jelas dan persetujuan yang sesuai.
- Jangan menjalankan build paket atau mengubah sistem host kecuali fase dan persetujuan secara eksplisit mengizinkannya.
- Jangan menandai pekerjaan berhasil sebelum hasilnya diverifikasi.
- Pertahankan kompatibilitas dengan Void Linux dan mekanisme asli XBPS/`xbps-src`.

## Kebijakan pelaksanaan

Setiap fase memiliki batasan dan deliverable sendiri. Jangan mengerjakan fase berikutnya secara diam-diam. Jika ada blocker, konflik desain, atau keputusan yang membutuhkan persetujuan, hentikan pekerjaan pada titik tersebut dan laporkan.

## Konvensi laporan

Simpan laporan sebagai:

```text
./Freebuff/Report/Phase1.md
./Freebuff/Report/Phase2.md
...
./Freebuff/Report/Phase8.md
```

Laporan harus menyebutkan bukti, file yang terdampak, pengujian, keterbatasan, dan status fase. Jangan membuat laporan yang hanya berisi klaim umum.
