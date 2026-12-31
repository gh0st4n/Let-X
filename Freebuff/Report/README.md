# Freebuff — Let-X (VUR-Helper)

Freebuff adalah ruang kerja dokumentasi dan instruksi AI untuk mendukung analisis serta pengembangan **Let-X (VUR-Helper)**, sebuah helper package manager untuk Void Linux yang menggunakan ekosistem `xbps-src`.

Direktori ini memisahkan instruksi analisis (*prompt*) dari hasil analisis teknis (*report*). Keduanya saling melengkapi: prompt menjelaskan pekerjaan yang harus dilakukan, sedangkan report mendokumentasikan temuan dan rekomendasi yang dihasilkan.

## Struktur Direktori

```text
Freebuff/
├── README.md
├── PROMPT/
│   └── PROMPT.md
└── Report/
    └── REPORT.md
```

## Dokumen

| Lokasi | File | Fungsi |
|---|---|---|
| `PROMPT/` | [`PROMPT.md`](./PROMPT/PROMPT.md) | Instruksi untuk melakukan analisis mendalam terhadap `void-packages`, arsitektur `xbps-src`, dependensi, dan rancangan backend minimal Let-X. |
| `Report/` | [`REPORT.md`](./Report/REPORT.md) | Hasil analisis teknis beserta temuan, risiko, dan rekomendasi untuk membersihkan serta mengelola backend Let-X. |

## Tujuan

Freebuff digunakan untuk membantu merancang backend Let-X yang lebih bersih, ringan, dan mudah dipelihara tanpa menghilangkan komponen penting yang dibutuhkan oleh `xbps-src`.

Fokus pekerjaan meliputi:

- Memahami struktur repositori resmi `void-packages`.
- Memisahkan infrastruktur inti `xbps-src` dari template paket.
- Mengidentifikasi komponen yang wajib dipertahankan dan komponen yang berpotensi tidak diperlukan.
- Memahami proses penemuan template, build, serta resolusi dependensi.
- Menilai peran `common/shlibs` dan mekanisme shared-library dependency.
- Merancang integrasi template kustom sebagai backend Let-X.
- Menentukan strategi sinkronisasi dan pemeliharaan terhadap upstream Void Linux.

## Peran Setiap Dokumen

### 1. PROMPT — Instruksi Analisis

`PROMPT/PROMPT.md` berisi instruksi kerja untuk AI agar melakukan audit dan analisis teknis secara sistematis. Prompt mengarahkan analisis pada source code dan struktur repositori, bukan sekadar asumsi atau penjelasan umum.

Aturan penting dalam prompt:

- Tahap analisis harus dilakukan secara **read-only**.
- Jangan memodifikasi, menghapus, atau membuat file selama audit.
- Verifikasi temuan melalui source code dan struktur repositori.
- Bedakan fakta yang terkonfirmasi dari asumsi.
- Jelaskan konsekuensi teknis sebelum merekomendasikan penghapusan.
- Jangan mengarang perilaku XBPS atau `xbps-src`.

### 2. REPORT — Hasil Analisis

`Report/REPORT.md` berisi hasil riset dan analisis teknis repositori `void-packages`. Laporan tersebut menggunakan commit `fe508c3beef` sebagai baseline analisis dan disusun berdasarkan inspeksi read-only; proses build tidak dijalankan sebagai bagian dari analisis.

Laporan membahas struktur repositori, arsitektur `xbps-src`, dependency resolution, `common/shlibs`, komponen yang perlu dipertahankan, risiko pembersihan, serta rekomendasi backend minimal untuk Let-X.

## Temuan Penting

Beberapa kesimpulan utama yang perlu diperhatikan sebelum melakukan pembersihan backend:

- **Jangan mengosongkan `srcpkgs/` secara sembarangan.** Infrastruktur `xbps-src` memiliki referensi langsung ke sejumlah path di dalam direktori tersebut.
- Pertahankan `srcpkgs/base-files/` dan `srcpkgs/xbps-triggers/` karena keduanya digunakan oleh proses internal `xbps-src`.
- Jika Let-X masih membutuhkan source bootstrap, pertahankan `srcpkgs/base-chroot/` beserta seluruh closure paket yang diperlukan oleh konfigurasi `bootstrap=yes`.
- Pertahankan `common/shlibs` secara utuh pada tahap awal. Entri di dalamnya tidak selalu memiliki hubungan satu-ke-satu dengan template yang masih tersedia di `srcpkgs/`.
- Template eksternal yang ingin digunakan oleh `xbps-src` perlu dimaterialisasi atau ditempatkan sebagai direktori nyata di `srcpkgs/`; jangan mengandalkan symlink ke direktori template eksternal.
- Lakukan validasi pada fork Let-X sebelum menerapkan penghapusan atau perubahan struktur.

Temuan tersebut merupakan ringkasan. Detail teknis, path yang terlibat, bukti, konsekuensi, dan tingkat confidence dijelaskan di `Report/REPORT.md`.

## Alur Penggunaan

1. Baca `PROMPT/PROMPT.md` untuk memahami instruksi dan batasan analisis.
2. Jalankan analisis sesuai prompt dengan mode read-only.
3. Dokumentasikan hasilnya di `Report/REPORT.md`.
4. Tinjau bukti dan rekomendasi dalam laporan sebelum mengubah backend.
5. Setelah perubahan direncanakan atau diterapkan pada fork Let-X, lakukan pengujian untuk memastikan fungsi `xbps-src` tetap berjalan.

## Batasan dan Catatan

Dokumentasi ini menjadi dasar kerja dan pengambilan keputusan untuk proyek Let-X, bukan jaminan bahwa perubahan backend telah diuji. Analisis yang tercatat pada report mengacu pada baseline repositori yang disebutkan di dalamnya. Perubahan upstream setelah baseline tersebut perlu diperiksa kembali sebelum rekomendasi diterapkan.

**Prinsip utama:** bersihkan template yang tidak dibutuhkan tanpa merusak infrastruktur inti `xbps-src` dan mekanisme package management Void Linux.
