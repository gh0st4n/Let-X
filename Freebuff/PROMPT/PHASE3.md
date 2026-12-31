# Phase 3 — CLI Restructuring

## Tujuan

Merapikan antarmuka command-line Let-X agar konsisten, dapat diprediksi, memiliki help yang jelas, dan terhubung dengan backend melalui batas tanggung jawab yang aman.

## Prasyarat

Baca master plan dan laporan Phase 1–2. Gunakan struktur serta keputusan aktual proyek, bukan asumsi.

## Target command

Pertahankan ejaan dan kapitalisasi command berikut sesuai kontrak proyek:

| Opsi | Fungsi yang dituju |
|---|---|
| `-g`, `--get` | Mengambil atau menyiapkan paket/template sesuai sumber dan mode yang ditentukan. |
| `-s`, `--search` | Mencari paket pada sumber yang dikonfigurasi. |
| `-Sy`, `--Sync` | Sinkronisasi metadata/index repository. |
| `-i`, `--info` | Menampilkan informasi paket dan sumbernya. |
| `-l`, `--list` | Menampilkan paket atau repository sesuai argumen. |
| `-xs`, `--xbps-src` | Meneruskan operasi yang didukung ke `xbps-src`. |
| `-v`, `--version` | Menampilkan versi Let-X. |
| `-h`, `--help` | Menampilkan bantuan. |

Jika implementasi aktual atau hasil audit menunjukkan konflik sintaks, dokumentasikan dan ajukan solusi yang kompatibel sebelum mengubah kontrak command.

## Ruang lingkup

1. Audit ulang entry point CLI dan alur dispatch.
2. Tetapkan parser dan struktur subcommand/option yang konsisten.
3. Pisahkan parsing argumen, business logic, dan output.
4. Terapkan exit code yang konsisten.
5. Sediakan pesan error dan help yang informatif.
6. Pertahankan kompatibilitas command lama jika memungkinkan.
7. Hubungkan konfigurasi dari Phase 2.
8. Pastikan opsi `-xs/--xbps-src` meneruskan argumen secara aman.

## Keamanan subprocess

- Gunakan pemanggilan subprocess berbasis argument list, bukan shell string yang dirangkai dari input pengguna.
- Jangan menggunakan `shell=True` kecuali ada alasan kuat, analisis risiko, dan pembatasan input.
- Validasi executable dan backend path.
- Jangan menjalankan command destruktif secara implisit.
- Jangan mengklaim build atau instalasi berhasil sebelum subprocess selesai dan exit code diperiksa.
- Tampilkan output error yang berguna tanpa menyembunyikan kegagalan.

## Pengujian

Tambahkan test untuk:
- help dan version;
- setiap opsi utama;
- argumen hilang atau tidak valid;
- kombinasi opsi yang konflik;
- exit code;
- subprocess mock;
- path backend tidak tersedia;
- penerusan argumen `xbps-src` yang mengandung spasi atau karakter khusus.

Jangan menjalankan build paket.

## Deliverable

Simpan `./Freebuff/Report-LetX/Phase3.md` berisi command contract, perubahan, kompatibilitas, keamanan subprocess, hasil test, dan isu tersisa.

## Kriteria selesai

Command yang ditetapkan dapat diparse dan diarahkan dengan konsisten, error/exit code terdefinisi, serta test CLI lulus. Berhenti dan tunggu persetujuan sebelum Phase 4.
