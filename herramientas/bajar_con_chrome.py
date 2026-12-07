"""
Ámbar · Baja un archivo oficial con el Chrome NORMAL del propietario y lo sube a la bandeja de Supabase.
Misma estrategia que la descarga del boletín BVRD: Chrome abre el enlace directo, el archivo cae en Descargas,
el script lo verifica (que sea Excel/PDF real y no una página de bloqueo) y lo sube a incoming/<carpeta>/.

No resuelve verificaciones: si el sitio muestra "Verify you are human", el script no sube nada y lo avisa;
la marcas tú en la pestaña y vuelves a correr el comando.

Uso (desde la raíz del repo):
  .\\.venv\\Scripts\\python.exe herramientas\\bajar_con_chrome.py <URL> <carpeta en la bandeja>
  ej.: ... https://www.one.gob.do/media/rapbkjst/base-de-datos-del-roe-2026-1.xlsx one/roe
"""
import glob, hashlib, os, shutil, subprocess, sys, time, urllib.parse as U

BASE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "AmbarTasker")
DESCARGAS = os.path.join(os.path.expanduser("~"), "Downloads")
GUARDADOS = os.path.join(BASE, "archivos")
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
          os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe")]
# Firmas válidas por extensión (algunos ".xls" oficiales son en realidad .xlsx, por eso se aceptan ambas)
FIRMAS = {".xlsx": (b"PK",), ".xlsm": (b"PK",), ".zip": (b"PK",), ".docx": (b"PK",), ".pdf": (b"%PDF",),
          ".xls": (b"\xd0\xcf\x11\xe0", b"PK"), ".sav": (b"$FL2", b"$FL3"), ".csv": None}
ESPERA_SEG = 180


def cargar_env():
    for linea in open(os.path.join(BASE, ".env"), encoding="utf-8-sig"):
        linea = linea.strip()
        if "=" in linea and not linea.startswith("#"):
            k, v = linea.split("=", 1); k = k.strip().removeprefix("export ").strip()
            if k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY"): os.environ.setdefault(k, v.strip().strip('"').strip("'"))


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    url, carpeta = sys.argv[1], sys.argv[2].strip("/")
    nombre = U.unquote(U.urlparse(url).path.rsplit("/", 1)[-1])
    raiz, ext = os.path.splitext(nombre)
    if ext.lower() not in FIRMAS:
        raise SystemExit(f"Extensión no prevista: {ext}")
    if not os.path.exists("scripts/supa.py"):
        raise SystemExit("Ejecuta desde la raíz del repositorio (C:\\Users\\rodri\\Downloads\\Ambar_repo).")
    chrome = next((c for c in CHROME if os.path.exists(c)), None)
    if not chrome:
        raise SystemExit("No encuentro chrome.exe")

    desde = time.time()
    print(f"Abriendo en Chrome: {url}")
    subprocess.Popen([chrome, url])
    patron = os.path.join(DESCARGAS, f"{glob.escape(raiz)}*{ext}")
    archivo = None
    limite = time.time() + ESPERA_SEG
    while time.time() < limite:
        nuevos = [f for f in glob.glob(patron) if os.path.getmtime(f) >= desde - 2]
        if nuevos and not glob.glob(os.path.join(DESCARGAS, "*.crdownload")):
            archivo = max(nuevos, key=os.path.getmtime); time.sleep(2); break
        time.sleep(3)
    if not archivo:
        raise SystemExit(f"No apareció {nombre} en Descargas en {ESPERA_SEG}s. Si Chrome muestra 'Verify you are human', "
                         "márcalo tú en esa pestaña y vuelve a correr el comando. No se subió nada.")

    datos = open(archivo, "rb").read()
    firma = FIRMAS[ext.lower()]
    if firma and not datos.startswith(firma):  # firma = tupla de prefijos válidos
        raise SystemExit(f"{os.path.basename(archivo)} no es un {ext} válido (¿página de bloqueo?). No se subió nada.")
    h = hashlib.sha256(datos).hexdigest()[:16]
    destino_nombre = f"{raiz}-{h}{ext}"
    os.makedirs(GUARDADOS, exist_ok=True)
    local = os.path.join(GUARDADOS, destino_nombre)
    shutil.move(archivo, local)

    cargar_env(); sys.path.insert(0, os.path.join(os.getcwd(), "scripts"))
    import supa
    remoto = f"incoming/{carpeta}/{destino_nombre}"
    supa.subir_archivo(local, remoto)
    print(f"Listo: {len(datos):,} bytes · huella {h} · subido a Supabase {remoto} · copia local en {local}")


if __name__ == "__main__":
    main()
