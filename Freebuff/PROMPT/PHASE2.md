# Phase 2 — Configuration Management

## Tujuan

Merapikan dan membangun sistem konfigurasi Let-X yang konsisten, tervalidasi, mudah dipelihara, dan kompatibel dengan implementasi aktual yang ditemukan pada Phase 1.

## Prasyarat

- Baca `./Freebuff/LetX.md` jika tersedia.
- Baca `./Freebuff/Report/Phase1.md`.
- Ikuti keputusan arsitektur dan blocker dari Phase 1.
- Jangan mengasumsikan struktur modul; gunakan hasil audit.

## Ruang lingkup

1. Tentukan satu sumber konfigurasi utama, dengan target default:
   `~/.config/letx/letx.conf`.
2. Gunakan TOML jika sesuai dengan keputusan master plan dan dependency proyek.
3. Definisikan schema konfigurasi, default, tipe data, nilai wajib, dan validasi.
4. Atur path proyek, cache, database, backend, dan direktori template.
5. Atur prioritas repository resmi Void, VUR, serta repository eksternal.
6. Atur opsi XBPS-SRC yang memang dibutuhkan Let-X.
7. Atur kategori VUR seperti `core`, `extra`, dan `multilib` apabila didukung implementasi aktual.
8. Sediakan penanganan konfigurasi hilang, rusak, versi schema berbeda, dan field tidak dikenal.
9. Tentukan perilaku inisialisasi konfigurasi dan migrasi tanpa menghapus konfigurasi pengguna.
10. Pastikan nilai seperti `AUTO-DETECT` diselesaikan oleh kode menjadi path aktual; jangan meneruskannya sebagai path literal ke subprocess.

## Persyaratan desain

- Hindari konfigurasi duplikat dan sumber nilai yang saling bertentangan.
- Pisahkan default internal dari nilai yang ditetapkan pengguna.
- Gunakan path absolut hasil resolusi saat menjalankan proses eksternal.
- Validasi repository URL, path, boolean, list, dan nilai enum.
- Jangan menyimpan secret atau credential secara plaintext tanpa kebutuhan dan desain keamanan.
- Error harus menyebut field dan solusi yang relevan tanpa membocorkan data sensitif.
- Jaga backward compatibility atau sediakan migrasi yang eksplisit.

## Implementasi

1. Petakan seluruh pembaca/penulis konfigurasi yang ditemukan pada Phase 1.
2. Tentukan API konfigurasi yang digunakan modul lain.
3. Implementasikan perubahan sekecil mungkin sesuai arsitektur.
4. Perbarui contoh konfigurasi dan dokumentasi.
5. Tambahkan test untuk default, validasi, file hilang/rusak, path relatif, serta migrasi.
6. Pastikan modul tidak membaca konfigurasi dengan cara berbeda-beda.

Jangan mengubah fitur repository, dependency resolver, atau CLI di luar kebutuhan integrasi konfigurasi.

## Pengujian

Jalankan test yang relevan dan aman. Jangan melakukan build paket atau mengubah host. Catat perintah dan output ringkas, termasuk test yang tidak dapat dijalankan.

## Deliverable

Simpan laporan ke `./Freebuff/Report-LetX/Phase2.md`, mencakup:
- desain schema dan alasan;
- file yang berubah;
- API konfigurasi;
- validasi dan perilaku error;
- kompatibilitas/migrasi;
- test dan hasil;
- risiko tersisa.

## Kriteria selesai

Konfigurasi memiliki satu alur baca yang konsisten, default yang dapat diprediksi, validasi yang memadai, serta test yang relevan. Berhenti setelah laporan dan verifikasi; tunggu persetujuan sebelum Phase 3.
