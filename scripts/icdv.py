"""
Índice de Costos Directos de la Construcción de Viviendas (ICDV) de la Oficina Nacional de Estadística (ONE).

La ONE lo calcula cada mes (base octubre 2009 = 100) para cuatro tipos de vivienda; ACOPROVI (Asociación Dominicana de
Constructores y Promotores de Viviendas) publica el Excel completo en https://acoprovi.org/ con el índice general por
tipo y el detalle por grupo de costo (mano de obra, materiales, herramientas y subcontratos).
Este módulo lo lee y devuelve grupos de series para la sección VIV (lo llama viviendas.py).
"""
import io, json, re, unicodedata
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
SITIO = "https://acoprovi.org/"
MES = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
MES["setiembre"] = 9
TIPOS = [("u1", "Unifamiliar de un nivel"), ("u2", "Unifamiliar de dos niveles"),
         ("m4", "Multifamiliar de cuatro niveles"), ("m8", "Multifamiliar de ocho o más niveles")]
FTE = "Oficina Nacional de Estadística (ONE) · ICDV, publicado por ACOPROVI"

NOTA_G = "Así lo publica la ONE: la mano de obra se mueve por escalones porque sigue tarifas que se ajustan cada cierto tiempo (entre ajustes el índice queda igual durante meses o años), y algunos materiales y subcontratos pasan meses sin cambio de precio. El detalle por grupo figura en el archivo como «índice en etapa de prueba». No se muestran los grupos que nunca han cambiado."

def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())

def enlace(S):
    h = S.get(SITIO, timeout=40).text
    L = re.findall(r'href="([^"]+\.xlsx?)"', h, re.I)
    L = [u for u in L if re.search(r"icdv", u, re.I)]
    if not L: raise RuntimeError("ACOPROVI: no aparece el Excel del ICDV")
    return L[0]

def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

def anio(v):
    if isinstance(v, (int, float)) and 2005 <= v <= 2100: return int(v)
    m = re.fullmatch(r"\s*(20\d\d)\s*", str(v))
    return int(m.group(1)) if m else None

def general(sh):
    """Hoja principal: Año | Mes | cuatro índices."""
    P, V, y = [], [[], [], [], []], None
    for r in range(sh.nrows):
        row = sh.row_values(r)
        if "base octubre 2009" in sin(row[0]) and len([x for x in row if num(x) is not None]) >= 4:
            vals = [x for x in row if num(x) is not None][:4]; P.append("2009-10")
            for i in range(4): V[i].append(round(vals[i], 2))
            continue
        j = next((i for i, c in enumerate(row[:4]) if sin(c) in MES), None)
        if j is None: continue
        for c in row[:j]:
            if anio(c): y = anio(c)
        vals = [num(x) for x in row[j + 1:j + 5]]
        if y is None or any(x is None for x in vals): continue
        P.append(f"{y}-{MES[sin(row[j])]:02d}")
        for i in range(4): V[i].append(round(vals[i], 2))
    return P, V

def por_grupo(sh):
    """Hojas por tipo: filas = grupo de costo, columnas = meses (fila de años + fila de meses)."""
    rm = next((r for r in range(sh.nrows) if sum(1 for c in sh.row_values(r) if sin(c) in MES) >= 6), None)
    if rm is None: return [], []
    meses, anios = sh.row_values(rm), sh.row_values(rm - 1)
    cols, y = [], None
    for c in range(len(meses)):
        if c < len(anios) and anio(anios[c]): y = anio(anios[c])
        if sin(meses[c]) in MES and y: cols.append((c, f"{y}-{MES[sin(meses[c])]:02d}"))
    P = [p for _, p in cols]
    if P != sorted(set(P)): return [], []                                     # periodos repetidos o desordenados: no se usa
    F = []
    for r in range(rm + 1, sh.nrows):
        row = sh.row_values(r); n = str(row[0]).strip()
        if not n or n.startswith("(") or sin(n).startswith(("nota", "fuente")): continue
        v = [num(row[c]) if c < len(row) else None for c, _ in cols]
        if sum(x is not None for x in v) < len(v) * 0.5: continue
        if len({x for x in v if x is not None}) <= 1: continue             # nunca cambia (p. ej. «Sobre costo salarial», siempre 100): no aporta
        F.append((n, [round(x, 2) if x is not None else None for x in v]))
    return P, F

# Organización de los grupos de costo (los nombres vienen tal cual del Excel; se limpian para mostrarlos)
CATS = [("mo", "Mano de obra"), ("mg", "Materiales: obra gris"), ("mt", "Materiales: terminaciones"),
        ("mi", "Materiales: instalaciones eléctricas y sanitarias"), ("eq", "Maquinaria, herramientas y combustibles"),
        ("sub", "Subcontratos")]

def categoria(n):
    t = sin(n)
    if t.startswith("m/o"): return "mo"
    if t.startswith("sub-contrat") or t.startswith("sub contrat"): return "sub"
    if re.search(r"maquinari|herramienta|combustible", t): return "eq"
    if re.search(r"piso|ceramic|pintura|piedra|marmol", t): return "mt"
    if re.search(r"electric|hidrosanit|tuberia|pvc|ascensor|generador", t): return "mi"
    return "mg"

def limpia(n):
    t = re.sub(r"\s+", " ", n).strip()
    t = re.sub(r"^M/O\s*", "", t)
    t = re.sub(r"^(Materiales|Sub-?Contratos?)\s*-?\s*", "", t, flags=re.I)
    t = re.sub(r"PVC2$", "PVC", t).replace("Piezas PVC", "piezas de PVC")
    t = re.sub(r"^El[eé]ctricos?\s*-\s*", "Eléctricos: ", t)
    t = re.sub(r"^Instalaciones Hidrosanitarias\s*-\s*", "Instalaciones hidrosanitarias: ", t)
    return t[:1].upper() + t[1:].lower().replace("pvc", "PVC")

def grupos():
    import xlrd
    S = requests.Session(); S.headers.update(UA)
    u = enlace(S)
    wb = xlrd.open_workbook(file_contents=S.get(u, timeout=90).content)
    hojas = wb.sheets()
    P, V = general(hojas[0])
    if len(P) < 100: raise RuntimeError(f"ICDV: solo {len(P)} meses leídos")
    nota = "Base octubre 2009 = 100. Mide el costo directo de construir (mano de obra, materiales, herramientas y subcontratos); no incluye terreno, costos indirectos ni margen del promotor."
    G = [{"id": "icdv", "n": "ICDV: costo directo de construcción de viviendas, por tipo (índice)", "f": "m",
          "series": [{"id": f"icdv_{k}", "n": n, "u": "índice", "lv": 0, "p": P, "v": V[i]} for i, (k, n) in enumerate(TIPOS)],
          "meds": ["niv", "yoy", "pop"], "dm": "yoy", "def": [f"icdv_{k}" for k, _ in TIPOS], "fte": FTE, "url": SITIO, "nota": nota}]
    # Detalle por grupo de costo: un grupo por categoría y tipo de vivienda. El tipo multifamiliar de 8+ niveles
    # (el más completo) es la vista base («icdv_mo»); los demás tipos son variantes («icdv_mo_u1», …).
    for (k, tn), sh in zip(TIPOS, hojas[1:5]):
        Pg, F = por_grupo(sh)
        if not F: continue
        suf = "" if k == "m8" else "_" + k
        for c, cn in CATS:
            Ss = [{"id": f"icdv_{c}{suf}_" + re.sub(r"[^a-z0-9]+", "_", sin(limpia(g))).strip("_"), "n": limpia(g), "u": "índice",
                   "lv": 0, "p": Pg, "v": v} for g, v in F if categoria(g) == c]
            if not Ss: continue
            G.append({"id": f"icdv_{c}{suf}", "n": f"ICDV · {cn} · {tn} (índice)", "f": "m", "series": Ss, "tipo": tn,
                      "meds": ["niv", "yoy", "pop"], "dm": "niv", "def": [s["id"] for s in Ss[:4]], "fte": FTE, "url": SITIO,
                      "nota": nota + " " + NOTA_G})
    return G, u

def archivos():
    """Excel del ICDV publicados por ACOPROVI: el vigente (portada) y los que guarda su biblioteca de medios."""
    S = requests.Session(); S.headers.update(UA)
    vistos, A = set(), []
    def add(u, fecha):
        if u in vistos: return
        vistos.add(u); nom = requests.utils.unquote(u.rsplit("/", 1)[-1])
        x = nom.rsplit(".", 1)[-1].lower()
        m = re.search(r"(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)\W*(20\d\d)", sin(nom.replace("-", " ")))
        per = f"{m.group(1).capitalize()} {m.group(2)}" if m else fecha[:7]
        A.append({"g": "Costos de construcción (ICDV) · ONE, publicado por ACOPROVI", "t": f"ICDV · {per} · índice general y por grupo de costo, cuatro tipos de vivienda",
                  "p": per, "u": u, "x": x, "f": fecha})
    try: add(enlace(S), "9999")
    except Exception as e: print("ICDV vigente no disponible:", e)
    for mt in ("application/vnd.ms-excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/pdf"):
        for pg in range(1, 6):
            try:
                r = S.get(f"{SITIO}wp-json/wp/v2/media?mime_type={mt}&per_page=100&page={pg}", timeout=40)
                if r.status_code != 200: break
                J = r.json()
            except Exception: break
            if not J: break
            for m in J:
                u = m.get("source_url") or ""
                if re.search(r"icdv|costos?-directos", sin(u)): add(u, m.get("date", "")[:10])
    A.sort(key=lambda a: a["f"], reverse=True)
    for a in A: a.pop("f", None)
    # Boletines mensuales e informes anuales de la ONE: lista de enlaces mantenida a mano (scripts/icdv_boletines.json),
    # porque one.gob.do bloquea robots; los enlaces se abren en el navegador del usuario
    try:
        import os
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icdv_boletines.json")
        A += json.load(open(f, encoding="utf-8"))["archivos"]
    except Exception as e: print("Boletines del ICDV no disponibles:", e)
    return A

if __name__ == "__main__":
    G, u = grupos()
    print(u)
    for g in G: print(g["id"], len(g["series"]), [s["n"] for s in g["series"]])
    for a in archivos(): print(a)
