# Panduan Pengguna Let-X

Let-X adalah alat CLI (Command Line Interface) ringan yang dirancang sebagai pembantu untuk Void User Repository (VUR). Alat ini memungkinkan kamu untuk mencari paket, melihat informasi detail, dan mengunduh template build paket langsung dari repositori VUR.

## Gambaran Alur Kerja (Workflow)

Memahami cara kerja Let-X akan membantumu menggunakan alat ini secara efisien. Berikut adalah alur kerja umum dari terminalmu:

```text
  [ Pengguna ]
       │
       ├─▶ 1. letx update          ──▶ Mengunduh database JSON terbaru ke ~/.config/letx/db/
       │
       ├─▶ 2. letx search <query>  ──▶ Mencari di database LOKAL (offline, sangat cepat).
       │
       ├─▶ 3. letx info <pkg>      ──▶ Menampilkan detail paket. 
       │                               (Otomatis mengunduh template jika belum ada)
       │
       └─▶ 4. letx get <pkg>       ──▶ Terhubung ke GitHub API. 
                                       Mengunduh template + semua folder pendukung 
                                       (seperti files/, patches/, INSTALL) secara rekursif.
```

## Referensi Cepat Perintah (Cheat Sheet)

Berikut adalah referensi cepat untuk semua perintah yang tersedia:

| Perintah | Deskripsi | Butuh Internet? |
| :--- | :--- | :---: |
| `letx update` | Sinkronisasi database JSON lokal dengan repositori VUR. | ✅ Ya |
| `letx search <query>` | Mencari paket berdasarkan nama, deskripsi, atau kategori. | ❌ Tidak (Pakai cache lokal) |
| `letx info <package>` | Menampilkan metadata detail dan dependensi. | ⚠️ Hanya jika template belum ada |
| `letx get <package>` | Mengunduh template dan file pendukung ke config lokal. | ✅ Ya |
| `letx update <package>` | Memperbarui template dan file paket tertentu. | ✅ Ya |

## Penggunaan Detail

### 1. Perbarui Database
Sebelum menggunakan fitur lain untuk pertama kali, kamu harus menyinkronkan database lokal.
```bash
letx update
```
**Apa yang terjadi?**
Alat ini mengambil file `packages.json`, `search.json`, `index.json`, dan `categories.json` dari repositori VUR dan menyimpannya di `~/.config/letx/db/`. Ini memungkinkan perintah `letx search` berjalan instan tanpa koneksi internet.

### 2. Mencari Paket
Cari paket berdasarkan nama, deskripsi, atau kategori.
```bash
letx search browser
```
**Apa yang terjadi?**
Alat ini memindai file `packages.json` lokal. Tidak ada request jaringan yang dilakukan, sehingga prosesnya sangat cepat.

### 3. Menampilkan Informasi Paket
Menampilkan informasi detail tentang paket tertentu, termasuk dependensi dan build style.
```bash
letx info zen-browser
```
**Apa yang terjadi?**
Alat ini mencari template di direktori lokalmu (`~/.config/letx/extra/zen-browser/template`). 
*   **Jika ditemukan:** Alat ini akan mem-parsing file dan menampilkan informasinya.
*   **Jika tidak ditemukan:** Alat ini akan otomatis memicu `letx get zen-browser` di latar belakang untuk mengunduhnya terlebih dahulu, lalu menampilkan informasinya.

### 4. Mengunduh Paket (Get)
Mengunduh template build beserta seluruh file pendukungnya (seperti `files/`, `patches/`, atau skrip `INSTALL`).
```bash
letx get discord
```
**Apa yang terjadi?**
Alat ini terhubung ke GitHub API. Alat ini akan membaca isi folder `extra/discord` di repositori VUR dan mengunduh semuanya secara rekursif ke dalam `~/.config/letx/extra/discord/`.

> ⚠️ **Catatan tentang Batas API:** Karena perintah ini menggunakan GitHub API tanpa autentikasi untuk menelusuri folder, kamu dibatasi hingga **60 request per jam**. Jika kamu mencapai batas tersebut, tunggu beberapa saat sebelum mengunduh paket lagi.

### 5. Memperbarui Paket Tertentu
Jika maintainer merilis revisi baru untuk paket yang sudah kamu miliki, kamu bisa memperbarui paket itu saja tanpa mengunduh ulang seluruh database.
```bash
letx update discord
```
**Apa yang terjadi?**
Alat ini melakukan tindakan yang sama persis seperti `letx get discord`, yaitu mengunduh ulang folder dan menimpa file lama dengan versi terbaru dari repositori.

## Direktori Konfigurasi

Let-X menyimpan database dan paket yang diunduh di direktori home kamu:

```text
~/.config/letx/
├── db/                  # Cache database JSON lokal
│   ├── packages.json
│   └── ... 
├── core/                # Paket terunduh untuk kategori 'core'
├── extra/               # Paket terunduh untuk kategori 'extra'
│   └── discord/
│       ├── template     # Template build
│       ├── files/       # File pendukung (jika ada)
│       └── patches/     # Patch (jika ada)
└── multilib/            # Paket terunduh untuk kategori 'multilib'
```

## Uninstalasi

Untuk menghapus Let-X dari sistemmu:
```bash
./setup.sh --uninstall
```

Jika kamu juga ingin menghapus database dan template yang sudah diunduh (`~/.config/letx`), gunakan:
```bash
./setup.sh --uninstall --clean-config
```

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>