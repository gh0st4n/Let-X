#!/usr/bin/env python3
import sys
import json
import re
import urllib.request
import urllib.error
from pathlib import Path
from letx.src.config import DB_DIR, CONFIG_DIR, CATEGORIES

def ensure_dirs():
    """Memastikan direktori konfigurasi dan kategori sudah tersedia."""
    DB_DIR.mkdir(parents=True, exist_ok=True)
    for cat in CATEGORIES:
        (CONFIG_DIR / cat).mkdir(parents=True, exist_ok=True)

def fetch_url(url):
    """Mengambil data dari URL."""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'LetX/1.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.read().decode('utf-8')
    except urllib.error.URLError as e:
        print(f"[ERROR]: Failed to retrieve data from {url}\n   Details: {e.reason}")
        sys.exit(1)

def load_json(filename):
    """Memuat file JSON dari cache lokal."""
    filepath = DB_DIR / filename
    if not filepath.exists():
        print(f"⚠ Database '{filename}' not found. Run 'letx update' first.")
        sys.exit(1)
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # Membersihkan key yang memiliki spasi di akhir
            return [{k.strip(): v.strip() if isinstance(v, str) else v for k, v in item.items()} for item in data]
    except json.JSONDecodeError:
        print(f"[ERROR]: File {filename} Broken or Invalid.")
        sys.exit(1)

def find_package(pkg_name):
    """Mengambil metadata paket dari packages.json."""
    packages = load_json("packages.json")
    for pkg in packages:
        if pkg.get("name") == pkg_name:
            return pkg
    return None

def parse_template(content):
    """Mengekstrak variabel dari file template Void Linux."""
    data = {}
    fields = ['revision', 'build_style', 'hostmakedepends', 'makedepends', 'depends', 'license']
    for field in fields:
        pattern = rf'^{field}\s*=\s*(.*?)(?=\n[a-z_]+\s*=|$)'
        match = re.search(pattern, content, re.MULTILINE | re.DOTALL | re.IGNORECASE)
        if match:
            val = match.group(1).strip()
            # Menghapus tanda kutip jika ada
            if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                val = val[1:-1]
            data[field] = val
        else:
            data[field] = "N/A"
    return data

def format_dependencies(dep_string):
    """Memformat string dependensi menjadi grid 4 kolom."""
    if not dep_string or dep_string == "N/A":
        return "N/A"
    
    deps = [d.strip() for d in dep_string.replace('\n', ' ').split() if d.strip()]
    if not deps:
        return "N/A"
    
    result = []
    for i in range(0, len(deps), 4):
        chunk = deps[i:i+4]
        chunk += [""] * (4 - len(chunk))
        line = f"-) {chunk[0]:<20} -) {chunk[1]:<20} -) {chunk[2]:<20} -) {chunk[3]:<20}"
        result.append(line.rstrip())
    return "\n".join(result)

def download_github_dir(api_url, dest_dir):
    """Mengunduh semua file dan folder dari direktori GitHub secara rekursif via API."""
    try:
        req = urllib.request.Request(api_url, headers={'User-Agent': 'LetX/1.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            items = json.loads(response.read().decode('utf-8'))
        
        # Jika API mengembalikan objek tunggal (bukan list), bungkus ke dalam list
        if isinstance(items, dict):
            items = [items]

        for item in items:
            if item['type'] == 'file':
                file_url = item['download_url']
                content = fetch_url(file_url)
                file_path = dest_dir / item['name']
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            elif item['type'] == 'dir':
                sub_dir = dest_dir / item['name']
                sub_dir.mkdir(parents=True, exist_ok=True)
                # Rekursif untuk sub-folder (misal: files/, patches/)
                download_github_dir(item['url'], sub_dir)
                
    except urllib.error.HTTPError as e:
        print(f"[ERROR]: Failed to fetch data from GitHub API: {api_url}")
        print(f"   Details: {e.reason}")
        print("💡 Tip: If you hit the rate limit (60 req/hr), try again later.")
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"[ERROR]: Connection failed while downloading folder: {e.reason}")
        sys.exit(1)