"""
Robot SECTOR REAL de Ámbar: lee la página de Sector real del Banco Central
(https://www.bancentral.gov.do/a/d/2533-sector-real), procesa las series vigentes (año de referencia 2018)
y arma data/out/sreal.json para MACRO → Sector real. Guarda niveles e índices; las variaciones se calculan en la terminal.
También guarda la lista completa de archivos de la página (todas las referencias) para la pestaña Archivos.
Uso: python scripts/sector_real.py [--no-subir]
"""
import gzip, hashlib, io, json, os, re, sys, time, unicodedata
import pandas as pd, requests

PAG = "https://www.bancentral.gov.do/a/CustomView/2533-sector-real"
B = "https://cdn.bancentral.gov.do/documents/estadisticas/sector-real/documents/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
OUT = "data/out/sreal.json"
MES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
ROM = {"i": 1, "ii": 2, "iii": 3, "iv": 4}
TRI = {"e-m": 1, "a-j": 2, "j-s": 3, "o-d": 4}
MOD = {}


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def num(v, d=6):
    try:
        x = float(v)
        return None if x != x else round(x, d)
    except (TypeError, ValueError):
        return None


def anio(v):
    m = re.match(r"^\s*((?:19|20)\d\d)(?:\.0)?\b", str(v)) if pd.notna(v) else None
    return int(m.group(1)) if m else None


def hojas(f):
    r = requests.get(B + f, params={"v": time.time_ns()}, headers={**UA, "Cache-Control": "no-cache", "Pragma": "no-cache"}, timeout=120)
    r.raise_for_status()
    MOD[f] = r.headers.get("last-modified")
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)


def serie(sid, nombre, unidad, puntos, nivel=0):
    """puntos: {(año, mes): valor} con mes = mes del periodo (trimestres: mes inicial; años: 1)."""
    pts = {k: v for k, v in puntos.items() if v is not None}
    if not pts: return None
    claves = sorted(pts)
    return {"id": sid, "n": nombre, "u": unidad, "lv": nivel, "p": [f"{a:04d}-{m:02d}" for a, m in claves], "v": [pts[k] for k in claves]}


def imae(df):
    out, pend, ult = {}, [], None
    for i in range(len(df)):
        c0, c1 = df.iat[i, 0], df.iat[i, 1]
        t0 = sin(c0) if pd.notna(c0) else ""
        a0 = anio(c0)
        if t0.startswith("promedio"):
            y = int(re.search(r"(19|20)\d\d", t0).group(0))
            for mm, v in pend: out[(y, mm)] = v
            pend, ult = [], y
            continue
        mm = MES.get(sin(c1)) if pd.notna(c1) else None
        if mm and num(df.iat[i, 2]) is not None:
            v = [num(df.iat[i, c]) for c in (2, 6, 11)]
            if a0: ult = a0 - 1
            pend.append((mm, v))
            if a0:  # año explícito en la fila (año en curso, sin "Promedio" todavía)
                pass
    y = (ult or 0) + 1
    for mm, v in pend: out[(y, mm)] = v
    return out


def trimestral_romano(df, cols, cierre="promedio"):
    """Filas I..IV y luego una fila de cierre con el año ('Promedio AAAA' o 'AAAA (p)')."""
    out, pend, ult = {}, [], None
    for i in range(len(df)):
        c0 = df.iat[i, 0]
        if pd.isna(c0): continue
        t0 = sin(c0)
        q = ROM.get(t0)
        if q:
            if num(df.iat[i, cols[0]]) is not None: pend.append((q, [num(df.iat[i, c]) for c in cols]))
            continue
        m = re.search(r"(19|20)\d\d", t0)
        y = int(m.group(0)) if m and (t0.startswith("promedio") or anio(t0)) else None
        if y and pend:
            for qq, v in pend: out[(y, qq * 3 - 2)] = v
            pend, ult = [], y
    if pend and ult:
        for qq, v in pend: out[(ult + 1, qq * 3 - 2)] = v
    return out


def matriz_trimestral(df):
    """Hojas PIB$_Trim / PIBK_Trim: fila con años, fila con E-M/A-J/J-S/O-D, luego filas por componente (primer bloque)."""
    h = next(i for i in range(4, 15) if sum(1 for c in range(1, df.shape[1]) if anio(df.iat[i, c])) >= 2)
    cmap, y = {}, None
    for c in range(1, df.shape[1]):
        y = anio(df.iat[h, c]) or y
        q = TRI.get(sin(df.iat[h + 1, c])) if pd.notna(df.iat[h + 1, c]) else None
        if y and q: cmap[c] = (y, q * 3 - 2)
    filas, empezo = [], False
    for i in range(h + 2, len(df)):
        lab = df.iat[i, 0]
        vals = {cmap[c]: num(df.iat[i, c]) for c in cmap}
        tiene = any(v is not None for v in vals.values())
        if pd.isna(lab) or not str(lab).strip():
            if empezo and not tiene: break
            continue
        if not tiene:
            continue  # componente sin dato en esta hoja (p. ej. formación bruta de capital en volumen)
        empezo = True
        filas.append((" ".join(str(lab).replace("\n", " ").split()), vals))
    return filas


NIV0 = {"agropecuario", "industrias", "servicios", "valor agregado", "impuestos a la produccion netos de subsidios", "producto interno bruto",
        "consumo final", "formacion bruta de capital", "exportaciones", "importaciones"}
NIV2 = {"industrias de alimentos", "elaboracion de bebidas y productos de tabaco", "otras manufacturas", "enseñanza de mercado", "ensenanza de mercado",
        "ensenanza no de mercado", "salud de mercado", "salud no de mercado"}


def nivel(n):
    s = sin(n)
    if s in NIV0: return 0
    if s in NIV2 or s.startswith("fabricacion de productos de la refinacion"): return 2
    return 1


def grupo_matriz(f, gid_n, gid_v, prefijo, nom_n, nom_v):
    X = hojas(f)
    hn = next(k for k in X if k.replace(" ", "").lower() in ("pib$_trim",))
    hv = next(k for k in X if k.replace(" ", "").lower() in ("pibk_trim",))
    G = []
    for hoja, gid, nom, u in ((hn, gid_n, nom_n, "MM DOP"), (hv, gid_v, nom_v, "índice")):
        S = []
        for j, (lab, vals) in enumerate(matriz_trimestral(X[hoja])):
            s = serie(f"{prefijo}{'n' if u == 'MM DOP' else 'v'}{j:02d}", lab, u, vals, nivel(lab))
            if s: S.append(s)
        G.append({"id": gid, "n": nom, "f": "q", "series": S})
    return G


def archivos():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from bcrd_archivos import lista
    return lista("2533-sector-real")


ARCH = ["imae_2018.xlsx", "pib_2018.xlsx", "pib_deflactor_2018.xlsx", "pib_origen_retro_2018.xlsx", "pib_origen_retro_2018_2007.xlsx",
        "pib_gasto_retro_2018.xlsx", "pib_dolares_2018.xls", "fbkf_2018.xlsx"]


def fechas_servidor():
    """Fecha de modificación de cada archivo en el servidor del Banco Central (sin descargarlo)."""
    out = {}
    for f in ARCH:
        try:
            r = requests.head(B + f, params={"v": time.time_ns()}, headers={**UA, "Cache-Control": "no-cache"}, timeout=30, allow_redirects=True)
            out[f] = r.headers.get("last-modified") if r.ok else None
        except Exception:
            out[f] = None
    return out



def one(claves, fns):
    """Grupos de la ONE (datos.gob.do) que se publican en esta sección, y su firma para saber si cambiaron."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import one_datos
        G = [g for f in fns for g in getattr(one_datos, f)()]
        return G, one_datos.huella(claves)
    except Exception as e:
        print("Datos de la ONE no disponibles:", e)
        return [], None


def main():
    subir = "--no-subir" not in sys.argv
    if subir:
        sys.path.insert(0, os.path.dirname(__file__))
        import supa
        previas = {}
        if supa.bajar_archivo("estado/sreal_mod.json", "data/sreal_mod.json"):
            try: previas = json.load(open("data/sreal_mod.json"))
            except Exception: previas = {}
        ahora = fechas_servidor()
        GONE, HONE = one(["ener"], ["g_energia"])
        if previas.get("_v") == "2" and all(ahora.get(f) and ahora.get(f) == previas.get(f) for f in ARCH) and previas.get("_one") == HONE and "--forzar" not in sys.argv:
            print("Sector real: ningún archivo cambió en el Banco Central."); return
    G = []
    # IMAE mensual: original, desestacionalizado, tendencia-ciclo
    d = imae(next(iter(hojas("imae_2018.xlsx").values())))
    G.append({"id": "imae", "n": "Indicador Mensual de Actividad Económica (IMAE)", "f": "m", "series": [s for s in (
        serie("imae_o", "IMAE · serie original", "índice", {k: v[0] for k, v in d.items()}),
        serie("imae_d", "IMAE · serie desestacionalizada", "índice", {k: v[1] for k, v in d.items()}),
        serie("imae_t", "IMAE · tendencia-ciclo", "índice", {k: v[2] for k, v in d.items()})) if s]})
    # PIB trimestral real (índice encadenado), nominal y deflactor
    p = trimestral_romano(next(iter(hojas("pib_2018.xlsx").values())), (1, 3))
    df = trimestral_romano(next(iter(hojas("pib_deflactor_2018.xlsx").values())), (1, 3, 5))
    G.append({"id": "pib", "n": "Producto interno bruto trimestral", "f": "q", "series": [s for s in (
        serie("pib_o", "PIB real · serie original", "índice", {k: v[0] for k, v in p.items()}),
        serie("pib_d", "PIB real · serie desestacionalizada", "índice", {k: v[1] for k, v in p.items()}),
        serie("pib_n", "PIB nominal", "MM DOP", {k: v[1] for k, v in df.items()}),
        serie("pib_def", "Deflactor del PIB", "índice", {k: v[2] for k, v in df.items()})) if s]})
    # PIB por actividad (principales desde 1991; detallado desde 2007) y por el gasto (desde 1991)
    G += grupo_matriz("pib_origen_retro_2018.xlsx", "act91n", "act91v", "a91", "PIB por actividad · desde 1991 · precios corrientes", "PIB por actividad · desde 1991 · índice de volumen")
    G += grupo_matriz("pib_origen_retro_2018_2007.xlsx", "act07n", "act07v", "a07", "PIB por actividad · detallado desde 2007 · precios corrientes", "PIB por actividad · detallado desde 2007 · índice de volumen")
    G += grupo_matriz("pib_gasto_retro_2018.xlsx", "gasn", "gasv", "g", "PIB por el gasto · precios corrientes", "PIB por el gasto · índice de volumen")
    # PIB anual en dólares, per cápita y población
    x = next(iter(hojas("pib_dolares_2018.xls").values()))
    usd, empezo = {}, False
    for i in range(len(x)):
        y = anio(x.iat[i, 0])
        vals = [num(x.iat[i, c]) for c in range(1, 7)]
        if y and any(v is not None for v in vals):
            if empezo and (y, 1) in usd: break
            usd[(y, 1)] = vals; empezo = True
        elif empezo and not any(v is not None for v in vals): break
    NU = [("pob", "Población", "miles"), ("pibd", "PIB corriente", "MM DOP"), ("pcd", "PIB per cápita", "DOP"), ("pibu", "PIB corriente", "MM USD"), ("pcu", "PIB per cápita", "USD"), ("idx", "PIB real (índice encadenado)", "índice")]
    G.append({"id": "usd", "n": "PIB anual en dólares, per cápita y población", "f": "a", "series": [s for s in (serie("usd_" + k, n, u, {kk: vv[j] for kk, vv in usd.items()}) for j, (k, n, u) in enumerate(NU)) if s]})
    # Formación bruta de capital fijo por sector y tipo de bien (anual)
    x = next(iter(hojas("fbkf_2018.xlsx").values()))
    h = next(i for i in range(12) if sin(x.iat[i, 0]) == "ano")
    yc = {c: anio(x.iat[h, c]) for c in range(1, x.shape[1]) if anio(x.iat[h, c])}
    S = []
    for i in range(h + 1, len(x)):
        lab = x.iat[i, 0]
        if pd.isna(lab): continue
        t = sin(lab)
        if t.startswith(("tasas", "participacion", "*cifras")): break
        vals = {(yc[c], 1): num(x.iat[i, c]) for c in yc}
        if not any(v is not None for v in vals.values()): continue
        n = "Total" if t.startswith("valores corrientes") else re.sub(r"\s*\(.\)\s*|\s*1/\s*", " ", " ".join(str(lab).split())).strip()
        s = serie(f"fbkf{len(S)}", n, "MM DOP", vals, 0 if n == "Total" else 1)
        if s: S.append(s)
    G.append({"id": "fbkf", "n": "Formación bruta de capital fijo", "f": "a", "series": S})

    if not subir: GONE, HONE = one(["ener"], ["g_energia"])
    G += GONE  # generación eléctrica por tecnología (ONE)
    M = {"fuente": "Banco Central de la República Dominicana · Sector real (cuentas nacionales, año de referencia 2018)", "grupos": G}
    try: M["archivos"] = archivos()
    except Exception as e: print("No se pudo leer la lista de archivos:", e); M["archivos"] = []
    for g in G:
        print(g["id"], g["f"], len(g["series"]), "series", [(s["n"][:40], s["p"][0], s["p"][-1], len(s["v"])) for s in g["series"][:3]])
    print("archivos:", len(M["archivos"]))
    cuerpo = json.dumps(M, sort_keys=True).encode()
    M["hash"] = hashlib.sha1(cuerpo).hexdigest()
    M["mod"] = MOD
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("sreal.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if not subir: return
    json.dump({**MOD, "_v": "2", "_one": HONE}, open("data/sreal_mod.json", "w"))
    supa.subir_archivo("data/sreal_mod.json", "estado/sreal_mod.json")
    anterior = None
    if supa.bajar_archivo("estado/sreal_hash.txt", "data/sreal_hash.txt"): anterior = open("data/sreal_hash.txt").read().strip()
    if anterior == M["hash"]:
        print("Sin cambios en Sector real."); return
    supa.subir_archivo(OUT + ".gz", "sreal.json.gz")
    open("data/sreal_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/sreal_hash.txt", "estado/sreal_hash.txt")
    print("Subido sreal.json (datos nuevos).")


if __name__ == "__main__":
    main()
