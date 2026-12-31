# Phase 4 — Repository Management

## Tujuan

Membangun pengelolaan sumber paket yang terstruktur untuk repository binary resmi Void, VUR, dan repository eksternal, dengan prioritas dan format adapter yang jelas.

## Prasyarat

Baca master plan dan laporan Phase 1–3. Gunakan API konfigurasi dan CLI yang sudah disepakati.

## Sumber repository

1. Repository binary resmi Void Linux.
2. VUR, termasuk kategori yang didukung seperti `core`, `extra`, dan `multilib`.
3. Repository eksternal yang tercantum dalam konfigurasi.

Contoh sumber eksternal yang pernah menjadi referensi:
- `https://github.com/oSoWoSo/oco`
- `https://github.com/Event-Horizon-VL/blackhole-vl`
- `https://github.com/lazylinuxos/lazy-repo`

Periksa struktur dan status aktual setiap sumber sebelum mengimplementasikan adapter. Jangan menganggap format, branch, metadata, atau ketersediaan repository selalu sama.

## Ruang lingkup

1. Definisikan interface repository umum.
2. Implementasikan adapter per format sumber yang benar-benar didukung.
3. Ambil dan perbarui metadata/index dengan penanganan kegagalan jaringan.
4. Terapkan cache, timeout, retry terbatas, dan validasi data.
5. Dukung prioritas dan deduplikasi hasil.
6. Simpan asal paket secara eksplisit: official, VUR, atau external repository.
7. Bedakan paket binary yang dapat dipasang dari source template yang perlu diproses lebih lanjut.
8. Tangani nama paket yang sama dari beberapa sumber dengan aturan prioritas transparan.
9. Jangan mempercayai metadata eksternal tanpa validasi.

## Prioritas pencarian

Gunakan prioritas yang ditetapkan konfigurasi. Default yang diusulkan untuk dievaluasi adalah:
1. repository binary resmi Void untuk ketersediaan paket binary;
2. VUR untuk source template;
3. repository eksternal berdasarkan urutan konfigurasi.

Jangan menyamakan pencarian binary dan pencarian source template. Jika hasil ditemukan di beberapa jenis sumber, tampilkan jenis dan asalnya.

## Keamanan dan keandalan

- Validasi URL dan path hasil download.
- Cegah path traversal saat mengekstrak atau menyalin konten.
- Hindari mengeksekusi kode dari metadata repository.
- Gunakan update atomik agar cache/index tidak setengah tertulis.
- Jangan menghapus data repository lama sebelum update baru tervalidasi.
- Tangani offline, timeout, HTTP error, format rusak, dan repository tidak tersedia.

## Pengujian

Gunakan fixture lokal atau mock jaringan untuk menguji:
- setiap adapter;
- metadata invalid;
- repository tidak tersedia;
- duplicate package;
- prioritas sumber;
- cache dan refresh;
- perbedaan binary package vs source template.

Jangan melakukan instalasi paket atau build.

## Deliverable

Simpan `./Freebuff/Report-LetX/Phase4.md` berisi desain adapter, sumber yang benar-benar didukung, aturan prioritas, format metadata, cache, keamanan, test, dan keterbatasan.

## Kriteria selesai

Let-X dapat mengidentifikasi dan mencari sumber paket secara konsisten serta membedakan binary package dari source template. Berhenti dan tunggu persetujuan sebelum Phase 5.
