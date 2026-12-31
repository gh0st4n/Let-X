# Let-X — Audit & Development Reports

Direktori ini menyimpan laporan hasil audit, riset, pengujian, dan evaluasi selama pengembangan Let-X.

## Tujuan

Laporan menjadi catatan teknis yang dapat ditelusuri untuk:
- mendokumentasikan kondisi aktual source code dan backend;
- mencatat temuan, bukti, dampak, serta tingkat prioritas;
- membandingkan kondisi sebelum dan sesudah implementasi;
- menjadi dasar keputusan sebelum berpindah ke fase berikutnya.

## Struktur

```text
Freebuff/
└── Report/
    ├── README.md
    ├── Phase1.md
    ├── Phase2.md
    ├── Phase3.md
    ├── Phase4.md
    ├── Phase5.md
    ├── Phase6.md
    ├── Phase7.md
    └── Phase8.md
```

File laporan fase dibuat ketika fase terkait selesai. Jangan membuat laporan seolah-olah pekerjaan telah dilakukan apabila belum ada pemeriksaan atau bukti yang mendukungnya.

## Standar laporan

Setiap laporan fase sebaiknya memuat:

1. **Ringkasan** — tujuan dan hasil utama fase.
2. **Ruang lingkup** — bagian proyek yang diperiksa atau diubah.
3. **Kondisi awal** — keadaan sebelum pekerjaan.
4. **Pekerjaan** — langkah yang benar-benar dilakukan.
5. **Temuan dan keputusan** — alasan teknis di balik keputusan.
6. **Bukti** — path file, nama fungsi/kelas, output perintah, atau hasil pengujian.
7. **Masalah dan risiko** — dampak serta tingkat prioritas.
8. **Pengujian** — perintah, lingkungan, hasil, dan batasan pengujian.
9. **File berubah** — daftar file yang dibuat, diubah, atau dihapus.
10. **Status fase** — selesai, selesai dengan catatan, atau terblokir.
11. **Rekomendasi berikutnya** — pekerjaan yang diperlukan pada fase selanjutnya.

## Tingkat prioritas

| Level | Makna |
|---|---|
| CRITICAL | Menghentikan fungsi inti, merusak data, atau menimbulkan risiko keamanan serius. |
| HIGH | Mengganggu alur utama atau menyebabkan hasil tidak dapat diandalkan. |
| MEDIUM | Masalah terbatas yang perlu ditangani, tetapi tidak menghentikan fungsi utama. |
| LOW | Perbaikan minor, kualitas kode, atau dokumentasi. |

## Aturan bukti dan akurasi

- Gunakan source code aktual sebagai sumber utama.
- Sertakan path relatif dari root proyek dan nomor baris jika tersedia.
- Bedakan fakta yang sudah diverifikasi, dugaan, dan rekomendasi.
- Jangan mengarang hasil build, test, atau output terminal.
- Catat versi, platform, dan kondisi lingkungan jika memengaruhi hasil.
- Jika suatu bagian tidak dapat diperiksa, tulis keterbatasannya secara eksplisit.

## Ketentuan backend

Root backend `void-packages` adalah:

```text
./letx/backend/
```

Jangan mendokumentasikannya sebagai `./letx/backend/void-packages/`.

Perubahan terhadap backend harus mempertahankan komponen inti `xbps-src`, metadata, konfigurasi, serta kebutuhan bootstrap yang memang diperlukan. Jangan menghapus template atau metadata hanya berdasarkan nama atau asumsi. Verifikasi ketergantungan dan fungsi aktualnya terlebih dahulu.

## Alur penggunaan

1. Jalankan prompt fase yang sesuai dari `../PROMPT/`.
2. Simpan laporan fase ke direktori ini dengan nama `PhaseN.md`.
3. Periksa bukti, daftar perubahan, dan hasil pengujian.
4. Lakukan review sebelum menyetujui fase berikutnya.

Laporan tidak otomatis berarti fase telah disetujui. Persetujuan tetap diberikan secara eksplisit oleh maintainer.
