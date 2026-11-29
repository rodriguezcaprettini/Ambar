"""
Ámbar · Publicación SELECTIVA de los 9 objetos recuperados (sesiones 2026-11-26 y 2026-11-27).

Uso (desde la raíz del repositorio, con el .venv):
  python publicar_selectivo.py                -> SOLO VERIFICA (no sube nada). Respaldo fresco + validaciones.
  python publicar_selectivo.py --publicar     -> verifica; si todo pasa, sube los 9 y comprueba SHA256 uno por uno.

Reglas:
- Lee las credenciales de %LOCALAPPDATA%\\AmbarTasker\\.env sin imprimirlas.
- Respalda la versión remota de cada objeto ANTES de tocar nada.
- Aborta si alguna validación falla (p. ej. si el archivo local perdería fechas que hoy están en Supabase).
- Aborta si un objeto remoto cambió entre la verificación y la subida.
- Sube data.json al final, para que la terminal no lea un índice que apunte a datos aún no subidos.
"""
import datetime as dt, hashlib, io, json, os, sys
from collections import Counter

FECHAS_NUEVAS = {"2026-11-26", "2026-11-27"}
# Conteos esperados según la auditoría local del 26–27 de noviembre
ESPERADO = {
    "data/operaciones.csv": {"2026-11-26": 49, "2026-11-27": 15},
    "data/precios.csv":     {"2026-11-26": 18, "2026-11-27": 10},
    "data/primario.csv":    {"2026-11-27": 1},
    "data/puestos.csv":     {"2026-11-26": 95, "2026-11-27": 95},
}
# Orden de subida: estado primero, mensual después, data.json al final
OBJETOS = [
    ("data/descargas.json",      "estado/descargas.json"),
    ("data/emisiones.csv",       "estado/emisiones.csv"),
    ("data/emisiones_fecha.txt", "estado/emisiones_fecha.txt"),
    ("data/operaciones.csv",     "estado/operaciones.csv"),
    ("data/precios.csv",         "estado/precios.csv"),
    ("data/primario.csv",        "estado/primario.csv"),
    ("data/puestos.csv",         "estado/puestos.csv"),
    ("data/out/ops/2026-11.json", "ops/2026-11.json"),
    ("data/out/data.json",       "data.json"),
]

FALLOS, AVISOS = [], []
def fallo(m): FALLOS.append(m); print("  [FALLO] " + m)
def aviso(m): AVISOS.append(m); print("  [AVISO] " + m)
def ok(m): print("  [OK]    " + m)
def sha(b): return hashlib.sha256(b).hexdigest()

def cargar_env():
    ruta = os.path.join(os.environ.get("LOCALAPPDATA", ""), "AmbarTasker", ".env")
    if not os.path.exists(ruta):
        raise SystemExit(f"No encuentro {ruta}")
    for linea in open(ruta, encoding="utf-8-sig"):
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea: continue
        k, v = linea.split("=", 1)
        k = k.strip().removeprefix("export ").strip()
        v = v.strip().strip('"').strip("'")
        if k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY") and not os.environ.get(k):
            os.environ[k] = v
    if not os.environ.get("SUPABASE_URL") or not os.environ.get("SUPABASE_SERVICE_KEY"):
        raise SystemExit("El .env no tiene SUPABASE_URL y SUPABASE_SERVICE_KEY.")

def importar_supa():
    sys.path.insert(0, os.path.join(os.getcwd(), "scripts"))
    import supa  # usa las mismas funciones (y cabeceras) que el robot de producción
    return supa

def bajar_bytes(supa, remoto):
    r = supa.pedir("GET", f"object/authenticated/{supa.BUCKET}/{remoto}")
    if r.status_code == 200: return r.content
    if r.status_code in (400, 404): return None
    raise SystemExit(f"Error bajando {remoto}: {r.status_code} {r.text[:200]}")

# ---------------------------------------------------------------- validaciones
def conteo_fechas_csv(b):
    import pandas as pd
    df = pd.read_csv(io.BytesIO(b), dtype=str)
    return df, Counter(df["fecha"]) if "fecha" in df else None

def validar_csv(local, lb, rb):
    import pandas as pd
    dl, cl = conteo_fechas_csv(lb)
    dr, cr = conteo_fechas_csv(rb) if rb is not None else (pd.DataFrame(), Counter())
    if cl is None:  # emisiones.csv: no tiene fecha
        ok(f"{local}: {len(dl)} filas locales vs {len(dr)} remotas (catálogo, se reemplaza completo)")
        return
    perdidas = sorted(set(cr) - set(cl))
    if perdidas: fallo(f"{local}: el local NO tiene {len(perdidas)} fechas que sí están en Supabase: {perdidas[:10]}")
    distintas = sorted(d for d in set(cr) & set(cl) if cr[d] != cl[d] and d not in FECHAS_NUEVAS)
    if distintas: fallo(f"{local}: filas distintas en fechas viejas: " + ", ".join(f"{d} remoto {cr[d]} / local {cl[d]}" for d in distintas[:10]))
    extra = sorted(set(cl) - set(cr) - FECHAS_NUEVAS)
    if extra: aviso(f"{local}: el local trae fechas nuevas además del 26/27: {extra[:10]}")
    for d, n in ESPERADO.get(local, {}).items():
        (ok if cl.get(d, 0) == n else fallo)(f"{local}: {d} = {cl.get(d, 0)} filas (esperado {n}; remoto {cr.get(d, 0)})")
    if local.endswith("operaciones.csv") and dl["id"].duplicated().any():
        fallo(f"{local}: hay IDs de operación duplicados")
    if local.endswith("precios.csv") and dl.duplicated(["fecha", "isin"]).any():
        fallo(f"{local}: hay precios duplicados por fecha e ISIN")
    if not perdidas and not distintas:
        ok(f"{local}: {len(dl)} filas locales vs {len(dr)} remotas; ninguna fecha vieja cambia")

def validar_descargas(lb, rb):
    L = json.loads(lb); R = json.loads(rb) if rb else {}
    faltan = sorted(set(R) - set(L))
    if faltan: fallo(f"descargas.json: el local no tiene {faltan}")
    cambian = sorted(k for k in set(R) & set(L) if R[k] != L[k] and k not in FECHAS_NUEVAS)
    if cambian: fallo(f"descargas.json: cambian registros viejos: {cambian}")
    for d in sorted(FECHAS_NUEVAS):
        v = L.get(d)
        (ok if v and v.get("final") else fallo)(f"descargas.json: {d} local = {v}; remoto = {R.get(d)}")

def validar_emisiones_fecha(lb, rb):
    l = lb.decode().strip(); r = rb.decode().strip() if rb else ""
    (ok if l == "2026-11-27" and l >= r else fallo)(f"emisiones_fecha.txt: local {l} / remoto {r or '-'}")

def validar_ops_mes(lb, rb):
    def por_fecha(b):
        J = json.loads(b); i = J["cols"].index("fecha"); return Counter(x[i] for x in J["rows"])
    cl = por_fecha(lb); cr = por_fecha(rb) if rb else Counter()
    perdidas = sorted(set(cr) - set(cl))
    if perdidas: fallo(f"ops/2026-11.json: se perderían {perdidas}")
    for d, n in ESPERADO["data/operaciones.csv"].items():
        (ok if cl.get(d, 0) == n else fallo)(f"ops/2026-11.json: {d} = {cl.get(d, 0)} (esperado {n}; remoto {cr.get(d, 0)})")

def validar_data_json(lb, rb):
    L = json.loads(lb)["D"]; R = json.loads(rb)["D"] if rb else {"fechas": [], "fecha": "-"}
    perdidas = sorted(set(R["fechas"]) - set(L["fechas"]))
    if perdidas: fallo(f"data.json: se perderían sesiones {perdidas[:10]}")
    (ok if L["fecha"] == "2026-11-27" else fallo)(f"data.json: última sesión local {L['fecha']} / remota {R['fecha']}")
    for d in sorted(FECHAS_NUEVAS):
        (ok if d in L["fechas"] else fallo)(f"data.json: sesión {d} {'presente' if d in L['fechas'] else 'AUSENTE'} en local; "
                                             f"{'presente' if d in R['fechas'] else 'ausente'} en remoto")
    malos = FECHAS_NUEVAS & set(L.get("prelim", {}))
    if malos: fallo(f"data.json: {sorted(malos)} figuran como PRELIMINARES")
    ok(f"data.json: {len(L['fechas'])} sesiones locales vs {len(R['fechas'])} remotas")

VALIDADOR = {
    "data/descargas.json": validar_descargas, "data/emisiones_fecha.txt": validar_emisiones_fecha,
    "data/out/ops/2026-11.json": validar_ops_mes, "data/out/data.json": validar_data_json,
}

# ---------------------------------------------------------------- principal
def main():
    publicar = "--publicar" in sys.argv
    if not os.path.exists("scripts/supa.py"):
        raise SystemExit("Ejecuta esto desde la raíz del repositorio (C:\\Users\\rodri\\Downloads\\Ambar_repo).")
    cargar_env(); supa = importar_supa()
    sello = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    resp = os.path.join(os.path.expanduser("~"), "Downloads", f"Ambar_backup_selectivo_{sello}")
    os.makedirs(resp, exist_ok=True)
    print(f"Modo: {'PUBLICAR' if publicar else 'SOLO VERIFICAR (no se sube nada)'}\nRespaldo: {resp}\n")

    estado = []
    for local, remoto in OBJETOS:
        if not os.path.exists(local):
            fallo(f"No existe el archivo local {local}"); continue
        lb = open(local, "rb").read(); rb = bajar_bytes(supa, remoto)
        if rb is not None:
            destino = os.path.join(resp, *remoto.split("/"))
            os.makedirs(os.path.dirname(destino), exist_ok=True); open(destino, "wb").write(rb)
        e = {"local": local, "remoto": remoto, "sha_local": sha(lb), "sha_remoto_antes": sha(rb) if rb is not None else None,
             "bytes_local": len(lb), "bytes_remoto": len(rb) if rb is not None else None}
        e["igual"] = e["sha_local"] == e["sha_remoto_antes"]
        print(f"{remoto}: local {e['sha_local'][:12]} ({len(lb):,} B) · remoto "
              f"{(e['sha_remoto_antes'] or 'NO EXISTE')[:12]} ({e['bytes_remoto'] or 0:,} B) · {'IDÉNTICO' if e['igual'] else 'DISTINTO'}")
        try:
            (VALIDADOR.get(local) or validar_csv)(*((local, lb, rb) if local not in VALIDADOR else (lb, rb)))
        except Exception as ex:
            fallo(f"{local}: no se pudo validar ({type(ex).__name__}: {ex})")
        estado.append(e)

    informe = {"cuando": sello, "modo": "publicar" if publicar else "verificar", "objetos": estado, "fallos": FALLOS, "avisos": AVISOS}
    def guardar():
        json.dump(informe, open(os.path.join(resp, "informe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"\nResumen: {len(FALLOS)} fallos, {len(AVISOS)} avisos, "
          f"{sum(e['igual'] for e in estado)} de {len(estado)} objetos ya idénticos en Supabase.")
    if FALLOS or len(estado) != len(OBJETOS):
        guardar(); raise SystemExit("ABORTADO: hay fallos. No se subió nada.")
    if not publicar:
        guardar(); print("Verificación limpia. Para subir: agrega --publicar"); return

    pendientes = [e for e in estado if not e["igual"]]
    # 1) Nadie tocó los objetos remotos desde la verificación
    for e in pendientes:
        rb = bajar_bytes(supa, e["remoto"])
        if (sha(rb) if rb is not None else None) != e["sha_remoto_antes"]:
            guardar(); raise SystemExit(f"ABORTADO: {e['remoto']} cambió en Supabase durante la verificación. No se subió nada.")
    # 2) Subida selectiva (data.json va al final por el orden de OBJETOS)
    for e in pendientes:
        supa.subir_archivo(e["local"], e["remoto"]); print(f"Subido {e['remoto']}")
    # 3) Verificación posterior: bajar cada uno y comparar SHA256
    malos = 0
    for e in estado:
        rb = bajar_bytes(supa, e["remoto"]); e["sha_remoto_despues"] = sha(rb) if rb is not None else None
        e["verificado"] = e["sha_remoto_despues"] == e["sha_local"]; malos += not e["verificado"]
        print(f"{'OK   ' if e['verificado'] else 'FALLO'} {e['remoto']}  {e['sha_remoto_despues']}")
    guardar()
    if malos: raise SystemExit(f"{malos} objetos NO coinciden tras la subida. Respaldo para revertir: {resp}")
    print(f"\nPublicación verificada: 9 de 9 objetos con SHA256 idéntico al local. Informe: {resp}\\informe.json")

if __name__ == "__main__":
    main()
