"""
Ámbar · Descarga del Boletín Consolidado de la BVRD con el Chrome NORMAL del propietario.

Qué hace (lo mismo que haces tú a mano, a horas fijas):
  1. Abre la URL oficial del Excel en tu Chrome de siempre (tu perfil, sin Selenium, sin modo oculto).
  2. Espera a que el archivo aparezca en Descargas y comprueba que es un Excel real (no una página de bloqueo).
  3. Lo sube SOLO a la bandeja de Supabase: incoming/bvrd/<nombre>-<sha16>.xlsx
     El robot de producción (diario.yml) lo procesa y publica; esta PC no toca el estado ni los JSON.

Límites (regla de acceso de Ámbar):
  - Una sola apertura de la URL por media hora, solo en días hábiles. Sin reintentos en bucle.
  - Si Cloudflare muestra un desafío, NO se resuelve: se registra en el log y la pestaña queda para ti.
  - No se ocultan señales de automatización, no se cambia el User-Agent, no se usan proxies.

Horario (hora de RD, lunes a viernes; el Programador de tareas lo llama cada 15 min y este script decide):
  - Búsqueda: cada 30 min de 12:00 a 16:00 y luego cada hora de 17:00 a 21:00 (14 intentos máximo)
    hasta encontrar el boletín del día.
  - Al encontrarlo: 2 revisiones más (los 2 horarios siguientes) por si la BVRD lo corrige.
  - Definitivo: cuenta como DEFINITIVO si se descargó a partir de las 4:00 pm RD; por eso, si se encontró y
    revisó antes, se hace UNA última descarga a las 16:00.

Uso: .\\.venv\\Scripts\\pythonw.exe .\\herramientas\\descarga_navegador.py   (desde la raíz del repo)
     agrega --ahora para probar en este momento con el boletín de hoy (o --ahora 2026-11-27).
"""
import datetime as dt, glob, hashlib, json, os, shutil, subprocess, sys, time
from zoneinfo import ZoneInfo

RD = ZoneInfo("America/Santo_Domingo")
BASE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "AmbarTasker")
ESTADO = os.path.join(BASE, "descarga_estado.json")
LOG = os.path.join(BASE, "descarga_navegador.log")
ARCHIVO = os.path.join(BASE, "boletines")                     # copia local de cada Excel descargado
DESCARGAS = os.path.join(os.path.expanduser("~"), "Downloads")
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
          os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe")]
# Horarios de intento (hora RD): cada 30 min de 12:00 a 16:00, luego cada hora hasta las 21:00
HORARIOS = [dt.time(h, m) for h in range(12, 16) for m in (0, 30)] + [dt.time(h, 0) for h in range(16, 22)]
TOLERANCIA_MIN = 15             # la tarea corre cada 15 min: el horario vale hasta 15 min después
REVISIONES_EXTRA = 2            # revisiones después de encontrar el boletín
HORA_DEFINITIVO = 16            # 4:00 pm RD; debe coincidir con HORA_FINAL de scripts/boletin.py
ESPERA_SEG = 120        # tiempo máximo esperando que Chrome termine la descarga

def log(m):
    linea = f"{dt.datetime.now(RD):%Y-%m-%d %H:%M:%S} RD  {m}"
    print(linea)
    with open(LOG, "a", encoding="utf-8") as fh: fh.write(linea + "\n")

def cargar_estado():
    try: return json.load(open(ESTADO, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        # 26 y 27 de noviembre ya se recuperaron y procesaron a mano: no se vuelven a bajar
        ya = {"sha": "recuperado", "nombre": "", "cuando": "manual", "definitivo": True}
        return {"slots": {}, "subidos": {"2026-11-26": dict(ya), "2026-11-27": dict(ya)}}

def guardar_estado(e):
    json.dump(e, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def cargar_env():
    for linea in open(os.path.join(BASE, ".env"), encoding="utf-8-sig"):
        linea = linea.strip()
        if "=" in linea and not linea.startswith("#"):
            k, v = linea.split("=", 1); k = k.strip().removeprefix("export ").strip()
            if k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY"): os.environ.setdefault(k, v.strip().strip('"').strip("'"))

def que_toca(ahora, estado):
    """Devuelve (fecha_boletin, etiqueta, clave_cuarto) si en este cuarto de hora toca abrir la URL; si no, None."""
    if ahora.weekday() >= 5: return None
    cuarto = next((ahora.replace(hour=h.hour, minute=h.minute, second=0, microsecond=0) for h in HORARIOS
                   if dt.timedelta(0) <= ahora - ahora.replace(hour=h.hour, minute=h.minute, second=0, microsecond=0)
                   < dt.timedelta(minutes=TOLERANCIA_MIN)), None)
    if cuarto is None: return None
    clave = f"{cuarto:%Y-%m-%d %H:%M}"
    if clave in estado["slots"]: return None  # ya se intentó en este horario
    s = estado["subidos"].get(ahora.date().isoformat(), {})
    if not s.get("sha"):
        etiqueta = "búsqueda"
    elif s.get("revisiones", 0) < REVISIONES_EXTRA:
        etiqueta = f"revisión {s.get('revisiones', 0) + 1} de {REVISIONES_EXTRA}"
    elif cuarto.hour >= HORA_DEFINITIVO and not s.get("definitivo"):
        etiqueta = "confirmación definitiva (4 pm)"
    else:
        return None  # ya encontrado, revisado y definitivo: nada más por hoy
    return ahora.date(), etiqueta, clave

def chrome():
    for c in CHROME:
        if os.path.exists(c): return c
    raise SystemExit("No encuentro chrome.exe")

def esperar_archivo(fecha, desde):
    patron = os.path.join(DESCARGAS, f"{fecha:%d-%m-%Y}-Boletin*.xlsx")
    limite = time.time() + ESPERA_SEG
    while time.time() < limite:
        nuevos = [f for f in glob.glob(patron) if os.path.getmtime(f) >= desde - 2]
        # Chrome escribe primero un .crdownload; el .xlsx aparece cuando termina
        if nuevos and not glob.glob(os.path.join(DESCARGAS, "*.crdownload")):
            f = max(nuevos, key=os.path.getmtime); time.sleep(2); return f
        time.sleep(3)
    return None

def intentar(fecha, etiqueta, supa, boletin):
    for url in boletin.urls(fecha):  # normalmente una sola URL (en septiembre, dos grafías del mes)
        desde = time.time()
        log(f"{fecha} ({etiqueta}): abriendo en Chrome {url}")
        subprocess.Popen([chrome(), url])
        f = esperar_archivo(fecha, desde)
        if not f: continue
        datos = open(f, "rb").read()
        if datos[:2] != b"PK":
            log(f"{fecha}: {os.path.basename(f)} no es un Excel (¿página de bloqueo?). No se sube."); return None
        h = hashlib.sha256(datos).hexdigest()[:16]
        nombre = f"{fecha:%d-%m-%Y}-Boletin+BVRD+Consolidado+excel-{h}.xlsx"
        os.makedirs(ARCHIVO, exist_ok=True)
        local = os.path.join(ARCHIVO, nombre); shutil.move(f, local)   # deja Descargas limpia (evita "(1)")
        return local, nombre, h
    log(f"{fecha} ({etiqueta}): no apareció ningún Excel en {ESPERA_SEG}s. Posibles causas: aún no publicado, "
        f"día feriado o desafío de Cloudflare en la pestaña. No se reintenta hasta el próximo horario.")
    return None

def main():
    os.makedirs(BASE, exist_ok=True)
    if not os.path.exists("scripts/boletin.py"):
        raise SystemExit("Ejecuta desde la raíz del repositorio (C:\\Users\\rodri\\Downloads\\Ambar_repo).")
    estado = cargar_estado(); ahora = dt.datetime.now(RD)
    if "--ahora" in sys.argv:
        i = sys.argv.index("--ahora")
        fecha = dt.date.fromisoformat(sys.argv[i + 1]) if len(sys.argv) > i + 1 else ahora.date()
        toca = (fecha, "prueba manual", None)
    else:
        toca = que_toca(ahora, estado)
    if not toca: return  # fuera de horario: no hace nada (ni escribe en el log)
    fecha, etiqueta, clave = toca
    if clave: estado["slots"][clave] = "intentado"; guardar_estado(estado)  # un solo intento por horario

    cargar_env(); sys.path.insert(0, os.path.join(os.getcwd(), "scripts"))
    import supa, boletin
    r = intentar(fecha, etiqueta, supa, boletin)
    if not r:
        if clave: estado["slots"][clave] = "sin archivo"; guardar_estado(estado)
        return
    local, nombre, h = r
    previo = estado["subidos"].get(fecha.isoformat(), {})
    definitivo = ahora.date() > fecha or ahora.hour >= boletin.HORA_FINAL
    if previo.get("sha") == h and (previo.get("definitivo") or not definitivo):
        log(f"{fecha}: mismo archivo que el ya subido ({h}); no se vuelve a subir.")
    else:
        # Si es el mismo archivo pero ahora es la descarga definitiva, se re-sube igual: así Supabase
        # registra la hora nueva (updated_at) y el robot puede marcar el día como DEFINITIVO.
        supa.subir_archivo(local, boletin.BANDEJA + nombre)
        log(f"{fecha}: subido a Supabase {boletin.BANDEJA}{nombre} ({os.path.getsize(local):,} B)")
    estado["subidos"][fecha.isoformat()] = {"sha": h, "nombre": nombre, "cuando": f"{ahora:%Y-%m-%d %H:%M}",
                                           "primera_vez": previo.get("primera_vez", f"{ahora:%Y-%m-%d %H:%M}"),
                                           "revisiones": previo.get("revisiones", -1) + 1 if previo.get("sha") else 0,
                                           "cambios": previo.get("cambios", 0) + (1 if previo.get("sha") and previo["sha"] != h else 0),
                                           "definitivo": definitivo or previo.get("definitivo", False)}
    if clave: estado["slots"][clave] = f"subido {h}"
    # Limpia horarios de más de 30 días
    corte = (ahora.date() - dt.timedelta(days=30)).isoformat()
    estado["slots"] = {k: v for k, v in estado["slots"].items() if k[:10] >= corte}
    guardar_estado(estado)

if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0): log(f"ERROR: {e.code}")
        raise
    except Exception as e:
        log(f"ERROR inesperado: {type(e).__name__}: {e}"); raise
