#!/usr/bin/env python3
from letx.src.config import BASE_URL, DB_DIR, JSON_FILES, CONFIG_DIR, API_URL
from letx.src.utility import (
    ensure_dirs, fetch_url, load_json, find_package, 
    parse_template, format_dependencies, download_github_dir
)

def cmd_update_db():
    """Fungsi: letx update (Memperbarui database JSON)"""
    print("🗘 Updating VUR database...")
    ensure_dirs()
    for filename in JSON_FILES:
        url = f"{BASE_URL}/{filename}"
        print(f"   ⤓ Downloading {filename}...")
        content = fetch_url(url)
        with open(DB_DIR / filename, 'w', encoding='utf-8') as f:
            f.write(content)
    print("✔ Database successfully updated!")

def cmd_update_pkg(pkg_name):
    """Fungsi: letx update <pkg_name> (Memperbarui paket template dan file terkait)"""
    pkg = find_package(pkg_name)
    if not pkg:
        print(f"✗ Package '{pkg_name}' not found in the database")
        return
    
    path = pkg.get("path")
    api_url = f"{API_URL}/{path}"
    local_dir = CONFIG_DIR / path
    
    local_dir.mkdir(parents=True, exist_ok=True)
    print(f"🗘 Updating package '{pkg_name}' (fetching template, files & patches)...")
    
    # Memanggil fungsi rekursif untuk mengunduh semua isi folder
    download_github_dir(api_url, local_dir)
    
    print(f"✔ Package '{pkg_name}' has been successfully updated at: {local_dir}")

def cmd_get(pkg_name):
    """Fungsi: letx get <pkg_name> (Mengambil file dan template paket)"""
    cmd_update_pkg(pkg_name)

def cmd_search(query):
    """Fungsi: letx search <query> (Mencari berdasarkan nama, deskripsi, atau kategori)"""
    packages = load_json("packages.json")
    query = query.lower()
    results = []
    
    for pkg in packages:
        name = pkg.get("name", "").lower()
        desc = pkg.get("description", "").lower()
        cat = pkg.get("category", "").lower()
        if query in name or query in desc or query in cat:
            results.append(pkg)
            
    if not results:
        print(f"🔍︎ No packages match '{query}'.")
        return
        
    print(f"🔍︎ Found {len(results)} package(s) for '{query}':\n")
    print(f"{'PACKAGE NAME':<30} | {'CATEGORY':<10} | {'DESCRIPTION'}")
    print("-" * 80)
    for pkg in results[:20]:
        name = pkg.get("name")
        cat = pkg.get("category")
        desc = pkg.get("description")
        desc = desc[:45] + "..." if len(desc) > 45 else desc
        print(f"{name:<30} | {cat:<10} | {desc}")
        
    if len(results) > 20:
        print(f"\n... and {len(results) - 20} other packages.")

def cmd_info(pkg_name):
    """Fungsi: letx info <pkg_name> (Menampilkan informasi detail paket)"""
    pkg = find_package(pkg_name)
    if not pkg:
        print(f"✗ Package '{pkg_name}' not found in database.")
        return
        
    path = pkg.get("path")
    local_pkg_dir = CONFIG_DIR / path
    local_template = local_pkg_dir / "template"
    
    # Memeriksa apakah folder paket sudah ada secara keseluruhan
    if not local_pkg_dir.exists() or not local_template.exists():
        print(f" Local package files not found. Downloading '{pkg_name}' first...")
        cmd_get(pkg_name)
        
    try:
        with open(local_template, 'r', encoding='utf-8') as f:
            template_data = parse_template(f.read())
    except FileNotFoundError:
        print(f"✗ Failed to read template at {local_template}")
        return
        
    archs = ", ".join(pkg.get("archs", []))
    
    print(f"Name Package    : {pkg.get('name')}")
    print(f"Version         : {pkg.get('version')}")
    print(f"Revision        : {template_data.get('revision', 'N/A')}")
    print(f"Archs           : {archs}")
    print(f"Description     : {pkg.get('description')}")
    print(f"Maintainer      : {pkg.get('maintainer')}")
    print(f"Distributor     : {pkg.get('distributor')}")
    print(f"License         : {template_data.get('license')}")
    print(f"Homepage        : {pkg.get('homepage')}")
    print(f"Build Style     : {template_data.get('build_style', 'N/A')}")
    print("Hostmakedepends :")
    print(format_dependencies(template_data.get('hostmakedepends', '')))
    print("Makedepends     :")
    print(format_dependencies(template_data.get('makedepends', '')))
    print("Depends         :")
    print(format_dependencies(template_data.get('depends', '')))