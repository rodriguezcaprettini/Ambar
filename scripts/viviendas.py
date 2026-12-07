"""
Robot VIVIENDAS de Ámbar: lee las Estadísticas Institucionales del Ministerio de la Vivienda,
Hábitat y Edificaciones (MIVHED), https://mivhed.gob.do/transparencia/estadisticas-institucionales/
y arma data/out/viviendas.json.

Cada trimestre el MIVHED publica un cuadro de «Asistencia a familias vulnerables y mejoramiento
habitacional» con tres programas (viviendas reparadas, viviendas construidas nuevas y pisos de tierra
cambiados por cemento), y para cada uno: soluciones habitacionales terminadas, familias beneficiadas y
personas favorecidas. Aquí se juntan todos los trimestres publicados (2022 en adelante) en series.

Uso: python scripts/viviendas.py [--no-subir] [--forzar]
"""
import datetime, gzip, hashlib, io, json, os, re, sys, unicodedata
import requests, openpyxl
from bs4 import BeautifulSoup

OUT = "data/out/viviendas.json"
BASE = "https://mivhed.gob.do/transparencia/estadisticas-institucionales/"
UA = {"User-Agent": "Mozilla/5.0 (Ambar; +https://rodriguezcaprettini.github.io/Ambar/)"}
VER = 1
MES = {"enero": 1, "abril": 4, "julio": 7, "octubre": 10, "ene": 1, "abr": 4, "jul": 7, "oct": 10}

# (clave interna, nombre de la serie)
ITEMS = [("rep", "Viviendas reparadas"), ("nue", "Viviendas construidas nuevas"),
         ("mej", "Mejoramiento de viviendas (subtotal)"), ("pis", "Pisos de tierra cambiados por pisos de cemento"),
         ("tot", "Total general")]
MEDIDAS = [("sol", "Soluciones habitacionales terminadas", "unidades")]
# «Familias beneficiadas» y «Personas favorecidas» no se publican como series: en los cuadros del MIVHED cada
# solución es una familia y las personas son siempre 3.17 por solución (una estimación, no un conteo)


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def num(v):
    if v is None or str(v).strip() in ("", "-"): return None
    try: return float(str(v).replace(",", ""))
    except ValueError: return None


def paginas():
    hoy = datetime.date.today().year
    P = [BASE] + [f"{BASE}estadisticas-institucionales-{y}/" for y in range(2020, hoy + 1)]
    vistos, F = set(), []
    for u in P:
        try:
            r = requests.get(u, headers=UA, timeout=60)
            if r.status_code != 200: continue
        except Exception as e:
            print("No se pudo abrir", u, e); continue
        s = BeautifulSoup(r.text, "html.parser")
        for a in s.find_all("a", href=True):
            h = a["href"]
            if not re.search(r"\.(xlsx?|pdf)$", h, re.I): continue
            h = h if h.startswith("http") else "https://mivhed.gob.do" + h
            if h in vistos: continue
            vistos.add(h); F.append(h)
    return F


def trimestre(txt):
    t = sin(txt)
    m = re.search(r"(enero|abril|julio|octubre|ene|abr|jul|oct)\W.{0,25}?((?:19|20)\d\d)", t)
    if not m: return None
    return f"{m.group(2)}-{MES[m.group(1)]:02d}"


def leer(u):
    wb = openpyxl.load_workbook(io.BytesIO(requests.get(u, headers=UA, timeout=90).content), data_only=True)
    ws = wb.worksheets[0]
    filas = [[c for c in r if c is not None and str(c).strip() != ""] for r in ws.iter_rows(values_only=True)]
    filas = [f for f in filas if f]
    q = None
    for f in filas[:8]:
        if "trimestre" in sin(f[0]): q = trimestre(f[0])
    q = q or trimestre(ws.title) or trimestre(u.split("/")[-1])
    if not q: return None, None
    R, sec = {}, None
    for f in filas:
        e = sin(f[0]).lstrip("- ").strip()
        v = [num(x) for x in f[1:4]]
        if e.startswith("mejoramiento de viviendas"): sec = "mej"; continue
        if e.startswith("cambio de piso"): sec = "pis"; continue
        clave = None
        if e.startswith("viviendas reparadas"): clave = "rep"
        elif e.startswith("viviendas construidas"): clave = "nue"
        elif e.startswith("pisos de tierra"): clave = "pis"
        elif e.startswith("sub") and sec == "mej": clave = "mej"
        elif e.startswith("total general"): clave = "tot"
        if clave and clave not in R:
            R[clave] = (v + [None, None, None])[:3]
    for k in ("rep", "nue", "pis"):  # programa sin cifras en el trimestre = 0
        R.setdefault(k, [0, 0, 0])
        R[k] = [x if x is not None else 0 for x in R[k]]
    # subtotal y total se calculan siempre como suma de los programas: algunos cuadros publicados
    # traen el subtotal copiado de otro trimestre (p. ej. familias, abril-junio 2026)
    R["mej"] = [R["rep"][i] + R["nue"][i] for i in range(3)]
    R["tot"] = [R["mej"][i] + R["pis"][i] for i in range(3)]
    return q, R


def main():
    subir = "--no-subir" not in sys.argv
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
    F = paginas()
    xl = [u for u in F if u.lower().endswith(".xlsx") and "311" not in u]
    print("Archivos Excel encontrados:", len(xl))
    D, NOTAS = {}, []
    # primero las versiones «data cruda», luego las formateadas (que tienen prioridad si ambas existen)
    for u in sorted(xl, key=lambda x: 0 if "data" in x.lower() else 1):
        try: q, R = leer(u)
        except Exception as e:
            print("No se pudo leer", u, e); continue
        if q: D[q] = (R, u)
    if not D: raise SystemExit("No se pudo leer ningún cuadro del MIVHED.")
    P = sorted(D)
    # Corrección documentada: en algunos trimestres la columna de familias repite la de personas
    # (familias = personas ≠ soluciones). En el resto del historial cada solución = una familia.
    for q in P:
        R = D[q][0]
        for k in ("rep", "nue", "pis"):
            s, f, p = R[k]
            if s is not None and f is not None and p is not None and f != s and abs(f - p) < 1e-6 and f > s:
                R[k][1] = s
                NOTAS.append(q)
        R["mej"] = [R["rep"][i] + R["nue"][i] for i in range(3)]
        R["tot"] = [R["mej"][i] + R["pis"][i] for i in range(3)]
    NOTAS = sorted(set(NOTAS))
    G = []
    for mid, mnom, u in MEDIDAS:
        j = {"sol": 0, "fam": 1, "per": 2}[mid]  # columna del cuadro (soluciones, familias, personas)
        S = []
        for k, n in ITEMS:
            v = [D[q][0].get(k, [None] * 3)[j] for q in P]
            v = [round(x) if x is not None else None for x in v]
            S.append({"id": f"viv_{mid}_{k}", "n": n, "u": u, "lv": 1 if k in ("rep", "nue") else 0, "p": P, "v": v})
        G.append({"id": f"viv_{mid}", "n": f"{mnom} por programa (trimestral)", "f": "q", "series": S,
                  "meds": ["niv", "yoy"], "dm": "niv", "def": [f"viv_{mid}_tot"]})
    for g in G:
        print(g["id"], P[0], "→", P[-1], [(s["n"][:20], s["v"][-1]) for s in g["series"]])
    A = []
    for u in F:
        nom = u.split("/")[-1]
        q = trimestre(nom.replace("_", " ").replace("-", " ").replace(".", " "))
        x = nom.rsplit(".", 1)[-1].lower()
        t = ("Sistema 311: quejas y reclamaciones" if "311" in nom else
             "Data cruda" if re.search(r"data", nom, re.I) else "Estadísticas") + \
            " · Asistencia a familias vulnerables y mejoramiento habitacional"
        tq = f"T{(int(q[5:7]) - 1) // 3 + 1} {q[:4]}" if q else ""
        A.append({"g": "Estadísticas institucionales " + (q[:4] if q else ""), "t": (tq + " · " if tq else "") + t,
                  "p": tq, "u": u, "x": x})
    A.sort(key=lambda a: (a["g"], a["p"]), reverse=True)
    # Costos de construcción (ICDV de la ONE, Excel publicado por ACOPROVI)
    ICDV_U = None
    try:
        import icdv
        GI, ICDV_U = icdv.grupos()
        G = GI + G
        A = icdv.archivos() + A
        print("ICDV:", len(GI), "grupos ·", GI[0]["series"][0]["p"][0], "→", GI[0]["series"][0]["p"][-1])
    except Exception as e: print("ICDV no disponible:", e)
    # Licencias de construcción (MIVHED, datos abiertos)
    LIC_SEC, LIC_INFO = [], None
    try:
        import licencias
        GL, LIC_SEC, AL, LIC_INFO = licencias.grupos()
        G = G + GL
        A = A + AL
        print("Licencias:", LIC_INFO, "·", len(LIC_SEC), "barrios")
    except Exception as e: print("Licencias no disponibles:", e)
    # Oferta de edificaciones (ROE de la ONE): bases de la bandeja de Supabase + precios transcritos de los informes
    ROE_BAR, ROE_INFO = None, None
    try:
        import roe
        GR, AR, ROE_INFO, ROE_BAR = roe.grupos(supa if subir else None)
        G = G + GR
        A = A + AR
        print("ROE:", ROE_INFO)
    except Exception as e: print("ROE no disponible:", e)
    M = {"fuente": "Ministerio de la Vivienda, Hábitat y Edificaciones (MIVHED) · Estadísticas institucionales",
         "titulo": "Vivienda e inmobiliario", "grupos": G, "archivos": A, "notas": []}
    if ICDV_U: M["icdv_url"] = ICDV_U
    if LIC_INFO: M["lic_sec"] = LIC_SEC; M["lic_info"] = LIC_INFO
    if ROE_INFO: M["roe_bar"] = ROE_BAR; M["roe_info"] = ROE_INFO
    M["hash"] = hashlib.sha1(json.dumps({"grupos": G, "a": A, "icdv": ICDV_U, "lic": LIC_SEC, "roe": ROE_BAR}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("viviendas.json", len(crudo) // 1024, "KB · trimestres corregidos (familias):", NOTAS)
    if not subir: return
    anterior = None
    if supa.bajar_archivo("estado/viviendas_hash.txt", "data/viviendas_hash.txt"):
        anterior = open("data/viviendas_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Viviendas."); return
    supa.subir_archivo(OUT + ".gz", "viviendas.json.gz")
    open("data/viviendas_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/viviendas_hash.txt", "estado/viviendas_hash.txt")
    print("Subido viviendas.json (datos nuevos).")


if __name__ == "__main__":
    main()
