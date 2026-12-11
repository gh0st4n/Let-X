# Panduan Pengembang Let-X

Dokumen ini memberikan gambaran teknis tentang *source code* Let-X bagi pengembang yang ingin memahami arsitektur, berkontribusi pada proyek, atau memodifikasi alat ini.

## Arsitektur & Alur Data

Let-X dirancang dengan arsitektur modular, memisahkan antarmuka CLI, logika perintah, dan utilitas tingkat rendah. Berikut adalah alur sebuah perintah di dalam sistem:

```text
  [ Input Pengguna ]
       │
       ▼
 ┌─────────────┐
 │   main.py   │  ◀── Mendefinisikan argumen CLI (argparse) & mengarahkan ke perintah.
 └─────────────┘
       │
       ▼
 ┌─────────────┐
 │   cmd.py    │  ◀── Logika bisnis (misal: cek apakah paket ada, picu unduhan).
 └─────────────┘
       │
       ├──▶ ┌──────────────┐
       │    │  config.py   │  ◀── Konstanta (URL, path lokal).
       │    └──────────────┘
       │
       ▼
 ┌─────────────┐
 │ utility.py  │  ◀── Pekerjaan berat: Request jaringan, Parsing Regex, File I/O.
 └────────���────┘
       │
       ├──▶ [ Filesystem Lokal ] (~/.config/letx/)
       └──▶ [ GitHub API / Raw URLs ]
```

## Rincian Modul

| File | Peran | Fungsi Utama |
| :--- | :--- | :--- |
| `main.py` | **Entry Point CLI**. Mem-parsing argumen dan mengarahkan ke perintah yang tepat. | `main()` |
| `cmd.py` | **Logika Perintah**. Menangani alur `get`, `search`, `update`, dan `info`. | `cmd_get()`, `cmd_info()`, `cmd_update_pkg()` |
| `utility.py` | **Utilitas Inti**. Menangani request API, memuat JSON, dan mem-parsing template. | `fetch_url()`, `download_github_dir()`, `parse_template()` |
| `config.py` | **Konfigurasi**. Menyimpan URL dasar dan konstanta path lokal. | `BASE_URL`, `API_URL`, `CONFIG_DIR` |

## Deep Dive: Pengunduh Rekursif

Bagian paling kompleks dari Let-X adalah cara mengunduh paket. Paket Void Linux sering kali terdiri dari file `template` dan beberapa sub-direktori (seperti `files/` dan `patches/`). 

Karena `raw.githubusercontent.com` tidak bisa menampilkan isi direktori, Let-X menggunakan **GitHub Contents API** (`api.github.com`). 

Berikut adalah alur fungsi `download_github_dir()` di `utility.py`:

1. Fungsi mengirim request GET ke API untuk path tertentu (misal: `extra/discord`).
2. API mengembalikan array JSON berisi item-item.
3. Skrip melakukan *looping* pada setiap item:
   - Jika `type == "file"`, skrip mengunduh konten mentah dan menyimpannya secara lokal.
   - Jika `type == "dir"`, skrip membuat direktori lokal dan **memanggil dirinya sendiri secara rekursif** menggunakan URL API direktori tersebut.

## Batas Akses GitHub API (Rate Limit)

Karena `download_github_dir()` menggunakan **GitHub API tanpa autentikasi**, kamu tunduk pada batas akses ketat sebesar **60 request per jam** per alamat IP.

*   Mengunduh paket sederhana (hanya template) = ~1-2 request.
*   Mengunduh paket kompleks (dengan `files/` dan `patches/`) = ~5-10 request.

Jika batas API terlampaui, GitHub akan mengembalikan error `403 Forbidden`, dan Let-X akan berhenti. Jika kamu sedang mengembangkan secara lokal dan melakukan pengujian intensif, kamu mungkin akan mencapai batas ini dengan cepat.

> **Tips untuk Pengembang:** Jika kamu perlu melewati batas akses selama pengembangan, kamu bisa membuat GitHub Personal Access Token (PAT) sementara dan memodifikasi `API_URL` di `config.py` untuk menyertakan tokenmu (misal: `https://api.github.com/repos/...?access_token=TOKEN_KAMU`). **Jangan pernah melakukan commit tokenmu ke repositori publik.**

## Struktur Proyek

```text
letx/
├── letx/
│   ├── __init__.py
│   ├── main.py          # Entry point CLI
│   └── src/
│       ├── __init__.py
│       ├── config.py    # Konstanta
│       ├── cmd.py       # Logika perintah
│       └── utility.py   # Fungsi pembantu
├── tests/               # Suite pytest
├── vdocs/               # Dokumentasi
├── pyproject.toml       # Konfigurasi build
└── setup.sh             # Skrip instalasi
```

## Setup Pengembangan & Pengujian

Kami merekomendasikan penggunaan [`uv`](https://docs.astral.sh/uv/) untuk lingkungan pengembangan yang cepat dan terisolasi.

1. **Clone repositori:**
   ```bash
   git clone https://github.com/T4n-Labs/letx.git
   cd letx
   ```

2. **Sinkronkan dependensi pengembangan:**
   ```bash
   uv sync --extra dev
   ```

3. **Jalankan suite pengujian:**
   Let-X menggunakan `pytest`. Semua fitur baru atau perbaikan bug wajib menyertakan pengujian.
   ```bash
   uv run pytest tests/ -v
   ```

4. **Jalankan secara langsung tanpa menginstal:**
   ```bash
   uv run letx --help
   ```

## Panduan Kontribusi

1. Lakukan *fork* pada repositori.
2. Buat *branch* baru untuk fitur atau perbaikan bug kamu:
   ```bash
   git checkout -b fitur/nama-fitur-kamu
   ```
3. Lakukan *commit* pada perubahanmu dengan pesan yang jelas.
4. *Push* ke *branch* kamu dan buka *Pull Request*.

Pastikan kodemu lolos semua pengujian (`pytest`) dan mengikuti gaya penulisan yang sudah ada (Bahasa Inggris untuk output CLI, Bahasa Indonesia untuk komentar/docstring) sebelum mengirimkannya.

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>