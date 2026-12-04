"""
Robot MICM de Ámbar: datos abiertos del Ministerio de Industria, Comercio y Mipymes,
publicados en https://datos.gob.do (organización ministerio-de-industria-comercio-y-mipymes).

  · Precios oficiales de los combustibles (aviso semanal, desde enero de 2010).
  · Precios promedio de alimentos en mercados populares y en colmados (monitoreo semanal, desde agosto de 2023).
  · Estaciones de expendio de combustibles registradas (por provincia, región y tipo).
  · Biblioteca: avisos semanales de precios (PDF) y estudios publicados en el portal.

Las series se guardan con su frecuencia original: semanal (p = fecha de inicio de la semana o del levantamiento).
La última semana publicada se guarda también aparte («semana») para las tarjetas.

Uso: python scripts/micm.py [--no-subir] [--forzar]
"""
import csv, datetime, gzip, hashlib, io, json, os, re, sys, time, unicodedata
import requests, openpyxl

UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
VER = 4
API = "https://datos.gob.do/api/3/action/package_search?fq=organization:ministerio-de-industria-comercio-y-mipymes&rows=100"
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
S = requests.Session(); S.headers.update(UA)


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def slug(s): return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")


def num(x):
    if x is None: return None
    if isinstance(x, (int, float)): return float(x)
    t = str(x).strip().replace("RD$", "").replace("$", "").replace(" ", "")
    if not t or t in ("-", "N/D", "n/d"): return None
    if "," in t and "." in t: t = t.replace(",", "")
    elif "," in t: t = t.replace(",", ".")
    try: return float(t)
    except ValueError: return None


def mensual(sid, n, u, lv, W, dec=2):
    """W: {fecha 'YYYY-MM-DD': valor} semanal → serie mensual (promedio de las semanas que empiezan en el mes)."""
    B = {}
    for f, v in W.items():
        if v is None: continue
        B.setdefault(f[:7], []).append(v)
    if not B: return None
    P = sorted(B)
    return {"id": sid[:64], "n": n, "u": u, "lv": lv, "p": P, "v": [round(sum(B[p]) / len(B[p]), dec) for p in P]}


def semanal(sid, n, u, lv, W, dec=2):
    """W: {fecha 'YYYY-MM-DD': valor} → serie semanal tal como se publica (p = fecha de inicio de la semana)."""
    P = sorted(f for f, v in W.items() if v is not None)
    if not P: return None
    return {"id": sid[:64], "n": n, "u": u, "lv": lv, "p": P, "v": [round(W[f], dec) for f in P]}


def grupo(gid, n, Ss, meds=None, nota=None, f="w"):
    Ss = [s for s in Ss if s and s["v"]]
    g = {"id": gid, "n": n, "f": f, "series": Ss, "dm": "niv", "meds": meds or ["niv", "yoy", "pop"], "def": [s["id"] for s in Ss[:3]]}
    if len(Ss) > 30: g["busca"] = 1
    if nota: g["nota"] = nota
    return g


def recursos():
    R = {}
    for p in S.get(API, timeout=60).json()["result"]["results"]:
        for r in p["resources"]:
            R.setdefault(p["name"], []).append((str(r.get("format") or "").upper(), r["url"]))
    return R


def bajar(u):
    r = S.get(u.replace(" ", "%20"), timeout=120)
    r.raise_for_status()
    return r.content


# ------------------------------------------------------------------------------------------ combustibles
NOMBRE = {"gasolina premium": "Gasolina premium", "gasolina regular": "Gasolina regular", "gasoil regular": "Gasoil regular",
          "gasoil premium": "Gasoil premium", "gasoil optimo": "Gasoil óptimo", "avtur": "Avtur (combustible de aviación)",
          "kerosene": "Kerosene", "fuel oil": "Fuel oil", "glp": "Gas licuado de petróleo (GLP)"}
PRINC = ["gasolina premium", "gasolina regular", "gasoil optimo", "gasoil regular", "glp"]


def nomvar(k):
    """«FUEL OIL  1% AZUFRE (FO6, 1%S) (EGP-C (INTERC)» → «Fuel oil 1% azufre · generadoras EGP-C · interconectadas»."""
    t = sin(k)
    base = next((NOMBRE[b] for b in sorted(NOMBRE, key=len, reverse=True) if t.startswith(b)), k.title())
    if "1% azufre" in t: base += " 1% azufre"
    if "egp-c" in t: base += " · generadoras EGP-C"
    if "egp-t" in t: base += " · generadoras EGP-T"
    if "no interc" in t: base += " · sistema no interconectado"
    elif "interc" in t: base += " · sistema interconectado"
    return base


def combustibles(R):
    u = next((x for f, x in R.get("precios-de-los-combustibles", []) if f == "CSV"), None)
    if not u: raise RuntimeError("no aparece el CSV de precios de combustibles en datos.gob.do")
    t = bajar(u).decode("latin-1")
    filas = list(csv.reader(io.StringIO(t), delimiter=";"))
    cab = [re.sub(r"\s+", " ", c).strip() for c in filas[0]]
    W, semanas = {}, []
    for r in filas[1:]:
        if len(r) < 6 or not r[3].strip().isdigit(): continue
        mes = MESES.get(sin(r[2]))
        if not mes: continue
        y = int(r[3]); d0 = int(num(r[0]) or 1)
        try: f = datetime.date(y, mes, d0)
        except ValueError: continue
        d1 = int(num(r[1]) or d0)
        # la semana puede cruzar de mes (p. ej. 27 al 2): el mes del aviso es el del día inicial
        semanas.append(f)
        for j in range(4, min(len(r), len(cab))):
            v = num(r[j])
            if v is None or v <= 0: continue  # 0 = producto sin precio esa semana, no un precio de cero
            W.setdefault(cab[j], {})[f.isoformat()] = v
    if not W: raise RuntimeError("el CSV de combustibles no trae datos")
    Ss, sem = [], {}
    orden = lambda k: (next((i for i, p in enumerate(PRINC) if sin(k) == p), 99), sin(k))
    for k in sorted(W, key=orden):
        base = NOMBRE.get(sin(k))
        n = base or nomvar(k)
        s = semanal("cmb_" + slug(k), n, "DOP por galón", 0 if base else 1, W[k])
        if s: Ss.append(s)
        ult = sorted(W[k].items())
        if ult and base and ult[-1][0] >= (datetime.date.today() - datetime.timedelta(days=120)).isoformat():
            sem[s["id"]] = {"n": n, "v": ult[-1][1], "f": ult[-1][0], "a": ult[-2][1] if len(ult) > 1 else None,
                            "y": next((v for f_, v in reversed(ult) if f_ <= (datetime.date.fromisoformat(ult[-1][0]) - datetime.timedelta(days=364)).isoformat()), None)}
    ult = max(semanas)
    return grupo("cmb_precios", "Precios oficiales de los combustibles (DOP por galón)", Ss, ["niv", "yoy", "pop"],
                 "Precio oficial al público fijado cada semana por el MICM; cada dato es la semana que empieza en esa fecha."), sem, ult.isoformat()


# ------------------------------------------------------------------------------------ precios de alimentos
def tabla_precios(filas, gid, titulo, fuente):
    """Filas: [orden, producto, unidad, fecha1, fecha2, …]; la primera fila con fechas es el encabezado."""
    hi = next((i for i, r in enumerate(filas[:10]) if sum(1 for c in r if fecha(c)) >= 3), None)
    if hi is None: raise RuntimeError(f"{titulo}: no se encontró la fila de fechas")
    cols = [(j, fecha(c)) for j, c in enumerate(filas[hi]) if fecha(c)]
    j0 = min(j for j, _ in cols)
    Ss = []
    for r in filas[hi + 1:]:
        if len(r) <= j0: continue
        prod = re.sub(r"\s+", " ", str(r[1] or "")).strip()
        uni = re.sub(r"\s+", " ", str(r[2] or "")).strip() if j0 > 2 else ""
        if not prod or sin(prod).startswith(("fuente", "nota", "total")): continue
        W = {}
        for j, f in cols:
            v = num(r[j]) if j < len(r) else None
            if v and v > 0: W[f] = v
        n = prod + (f" ({uni.lower()})" if uni else "")
        s = semanal(f"{gid}_{slug(prod)[:40]}_{slug(uni)[:12]}", n, "DOP por unidad", 1, W)
        if s: Ss.append(s)
    return grupo(gid, titulo, Ss, ["niv", "yoy", "pop"], f"{fuente} Cada dato es la fecha del levantamiento.")


def fecha(c):
    if isinstance(c, datetime.datetime): return c.date().isoformat()
    if isinstance(c, datetime.date): return c.isoformat()
    t = str(c or "").strip()
    for fmt in ("%d-%b-%y", "%d-%b-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try: return datetime.datetime.strptime(t, fmt).date().isoformat()
        except ValueError: pass
    return None


def alimentos(R):
    G = []
    L = R.get("precios-justos", [])
    um = next((u for f, u in L if f == "XLSX" and "mercados" in u), None)
    if um:
        ws = openpyxl.load_workbook(io.BytesIO(bajar(um)), read_only=True, data_only=True).worksheets[0]
        G.append(tabla_precios([list(r) for r in ws.iter_rows(values_only=True)], "pal_mercados",
                               "Precios de alimentos en mercados populares (DOP)", "Monitoreo semanal de precios promedio del MICM en mercados populares."))
    uc = next((u for f, u in L if f == "XLSX" and "olmados" in u), None)
    if uc:
        ws = openpyxl.load_workbook(io.BytesIO(bajar(uc)), read_only=True, data_only=True).worksheets[0]
        G.append(tabla_precios([list(r) for r in ws.iter_rows(values_only=True)], "pal_colmados",
                               "Precios de alimentos en colmados (DOP)", "Monitoreo semanal de precios del MICM en colmados."))
    return G


# ------------------------------------------------------------------------------------------- estaciones
def estaciones(R):
    u = next((x for f, x in R.get("estaciones-registradas", []) if f == "CSV"), None)
    if not u: return []
    b = bajar(u)
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode("latin-1")
    rd = list(csv.DictReader(io.StringIO(t), delimiter=";" if t.split("\n")[0].count(";") > t.split("\n")[0].count(",") else ","))
    C = {}
    for r in rd:
        r = {sin(k): (v or "").strip() for k, v in r.items() if k}
        y = num(r.get("ano") or r.get("anio"))
        if not y or not r.get("nombre del establecimiento"): continue
        p = f"{int(y)}-12"
        for k in ("Total", "Tipo: " + r.get("tipo de combustible", ""), "Región: " + r.get("region", ""), "Provincia: " + r.get("provincia", "")):
            if k.endswith(": "): continue
            C.setdefault(k, {}); C[k][p] = C[k].get(p, 0) + 1
    Ss = []
    for k in sorted(C, key=lambda k: (0 if k == "Total" else 1 if k.startswith("Tipo") else 2 if k.startswith("Región") else 3, k)):
        P = sorted(C[k])
        Ss.append({"id": "est_" + slug(k)[:50], "n": k.replace("Tipo: Líquidos", "Combustibles líquidos").replace("Tipo: GLP", "GLP").replace("Región: ", "").replace("Provincia: ", ""),
                   "u": "estaciones", "lv": 0 if k == "Total" else 1, "p": P, "v": [C[k][p] for p in P]})
    g = {"id": "cmb_estaciones", "n": "Estaciones de expendio registradas en el año", "f": "a", "series": Ss, "dm": "niv",
         "meds": ["niv", "yoy"], "def": [Ss[0]["id"]] if Ss else [], "busca": 1,
         "nota": "Estaciones y envasadoras registradas en el MICM cada año (nuevos registros, no el total en operación)."}
    return [g] if Ss else []


# ------------------------------------------------------------------------------- avisos semanales (PDF)
AV_PAG = "https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/"
GN_PAG = "https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-gas-natural/"
COMP = [("ppi", "Precio de paridad de importación"), ("imp", "Impuesto Ley 112-00"), ("adv", "Impuesto ad valorem 16% (Ley 495-06)"),
        ("mdi", "Margen del distribuidor"), ("mde", "Margen del detallista"), ("tra", "Comisión de transporte"),
        ("ofi", "Precio oficial (antes de ajuste)"), ("aju", "Ajuste por resolución (subsidio)"), ("pag", "Precio a pagar por el público")]
MESN = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
NUMS = {"uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9}


M3 = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SEP": 9, "SEPT": 9, "OCT": 10, "NOV": 11, "DIC": 12}


def fecha_url(h):
    """«…CORTE-21-27-NOV-DE-2026.pdf» o «…CORTE-28-NOV-04-DIC-DE-2026.pdf» → fecha de inicio."""
    n = re.sub(r"[-_ .]+", "-", h.upper().rsplit("/", 1)[-1]).replace("-AL-", "-").replace("-DEL-", "-DE-")
    n = re.sub(r"ABRL", "ABR", n); n = re.sub(r"-(ENERO|FEBRERO|MARZO|ABRIL|MAYO|JUNIO|JULIO|AGOSTO|SEPTIEMBRE|OCTUBRE|NOVIEMBRE|DICIEMBRE)-", lambda m: "-" + m.group(1)[:3] + "-", n)
    g = re.search(r"GN-(\d{1,2})-(\d{1,2})-(\d{1,2})-(20\d\d)", n) or re.search(r"GN-(\d\d)(\d\d)-(\d\d)(\d\d)-(20\d\d)", n)
    if g:
        try:
            if len(g.groups()) == 4: return datetime.date(int(g.group(4)), int(g.group(3)) - (1 if int(g.group(2)) < int(g.group(1)) else 0) or 12, int(g.group(1))).isoformat()
            return datetime.date(int(g.group(5)), int(g.group(2)), int(g.group(1))).isoformat()
        except ValueError: pass
    m = re.search(r"(\d{1,2})-(?:DE-)?([A-Z]{3,4})-?(\d{1,2})-(?:DE-)?([A-Z]{3,4})-?(?:DE-)?(\d{4})", n)
    if m and m.group(2) in M3 and m.group(4) in M3:
        y = int(m.group(5)) - (1 if M3[m.group(2)] == 12 and M3[m.group(4)] == 1 else 0)
        if not 1 <= int(m.group(1)) <= 31: return None
        return datetime.date(y, M3[m.group(2)], int(m.group(1))).isoformat()
    m = re.search(r"(\d{1,2})-(\d{1,2})-(?:DE-)?([A-Z]{3,4})-?(?:DE-)?(\d{4})", n)
    if m and m.group(3) in M3:
        y, mm = int(m.group(4)), M3[m.group(3)]
        if int(m.group(2)) < int(m.group(1)): mm -= 1  # «27-02-FEB»: la semana empieza el mes anterior
        if mm == 0: mm, y = 12, y - 1
        return datetime.date(y, mm, int(m.group(1))).isoformat()
    return None


MAPAS = [  # orden de las columnas según la época del aviso; se elige el que cuadra (componentes = precio oficial)
    ["ppi", "imp", "adv", "mdi", "mde", "tra", "ofi", "aju", "pag", "var"],
    ["ppi", "imp", "i57", "adv", "mdi", "mde", "tra", "ofi", "aju", "pag", "var"],
    ["ppi", "imp", "adv", "mdi", "mde", "tra", "ofi", "aju", "bono", "pag", "var"],
    ["ppi", "imp", "i57", "adv", "mdi", "mde", "tra", "ofi", "aju", "bono", "pag", "var"],
    ["ppi", "imp", "adv", "mdi", "mde", "tra", "ofi", "aju", "pag"],
    ["ppi", "imp", "i57", "adv", "mdi", "mde", "tra", "ofi", "aju", "pag"],
    ["ppi", "imp", "i57", "adv", "mdi", "mde", "tra", "ofi", "var"],  # 2006–2014: sin ajuste por resolución
    ["ppi", "imp", "adv", "mdi", "mde", "tra", "ofi", "var"],
    ["ppi", "imp", "i57", "adv", "mdi", "mde", "tra", "ofi"],
    ["ppi", "imp", "adv", "mdi", "mde", "tra", "ofi"],
    ["ppi", "imp", "mdi", "mde", "tra", "ofi", "var"],  # 2001–2005: un solo impuesto, sin ad valorem
    ["ppi", "imp", "mdi", "mde", "tra", "ofi"],
]
SUMA = ("ppi", "imp", "i57", "adv", "mdi", "mde", "tra")


def numtok(t):
    t = t.strip()
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    if not re.match(r"^-?\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})$|^-?\d+[.,]\d{1,2}$", t): return None
    if re.match(r"^-?\d+,\d{1,2}$", t): t = t.replace(",", ".")
    elif "," in t and "." in t: t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
    try: v = float(t)
    except ValueError: return None
    return -v if neg else v


def fila(V):
    for M in MAPAS:
        if len(V) != len(M): continue
        v = dict(zip(M, V))
        if abs(sum(v.get(k, 0) for k in SUMA) - v["ofi"]) > 0.06: continue
        v.setdefault("aju", 0.0); v.setdefault("pag", v["ofi"]); v.setdefault("adv", 0.0)
        if abs(v["ofi"] + v["aju"] + v.get("bono", 0) - v["pag"]) > 0.06: continue
        if "i57" in v: v["imp"] = round(v["imp"] + v.pop("i57"), 2)  # Ley 557-05 (vigente hasta 2016): se suma al impuesto selectivo
        v.pop("bono", None); v.pop("var", None)
        return v
    return None


def aviso_pdf(b, h=""):
    """Lee un aviso semanal (todas las épocas: 2001–hoy). Las filas se arman por posición en la página, así sirven
    también los PDF con las columnas en bloques separados."""
    import pdfplumber
    P, texto = {}, []
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        for pg in pdf.pages:
            texto.append(pg.extract_text(x_tolerance=6) or "")
            W = pg.extract_words(x_tolerance=6, y_tolerance=2, keep_blank_chars=False)
            filas = []
            for w in sorted(W, key=lambda w: (w["top"], w["x0"])):
                if filas and abs(filas[-1][0] - w["top"]) <= 3: filas[-1][1].append(w)
                else: filas.append([w["top"], [w]])
            for _, ws in filas:
                ws.sort(key=lambda w: w["x0"])
                V = [numtok(w["text"]) for w in ws]
                nums = [v for v in V if v is not None]
                nombre = " ".join(w["text"] for w, v in zip(ws, V) if v is None and re.search(r"[A-Za-zÁÉÍÓÚáéíóú]", w["text"]))
                nombre = re.sub(r"\*+", "", nombre).strip()
                if len(nums) < 9 or not nombre or re.search(r"cilindro|tasa de cambio|factor", sin(nombre)): continue
                v = fila(nums)
                if v and nombre not in P: P[nombre] = v
    t = "\n".join(texto)
    f = fecha_texto(t) or fecha_url(h)
    if not f or not P: return None
    tc = re.search(r"Tasa de Cambio[^\n]*?RD\$\s*([\d.,]+)", t)
    return {"f": f, "tc": numtok(tc.group(1)) if tc else None, "p": P}


def fecha_texto(t):
    t = re.sub(r"\s+", " ", t)
    m = re.search(r"s[áa]bado\s+[a-záéíóúñ ]*\((\d{1,2})\)\s+(?:de\s+([a-záéíóú]+)\s+)?.{0,80}?\((\d{1,2})\)\s+de\s+([a-záéíóú]+)\s+de\s+[a-záéíóú ]+\((\d{4})\)", t, re.I)
    if not m:
        m = re.search(r"s[áa]bado\s+(\d{1,2})(?:\s+de\s+([a-záéíóú]+))?\s+(?:al\s+(?:d[íi]a\s+)?(?:viernes\s+)?(\d{1,2})\s+)?de\s+([a-záéíóú]+)\s+(?:del?\s+)?(?:a[ñn]o\s+)?(\d{4})", t, re.I)
    if not m: return None
    d0, mes0, mes1, y = int(m.group(1)), sin(m.group(2) or ""), sin(m.group(4)), int(m.group(5))
    mm = MESN.get(mes0) or MESN.get(mes1)
    if not mm: return None
    if not MESN.get(mes0) and m.group(3) and int(m.group(3)) < d0: mm = (MESN[mes1] - 2) % 12 + 1
    yy = y - 1 if (mm == 12 and MESN.get(mes1) == 1) else y
    try: return datetime.date(yy, mm, d0).isoformat()
    except ValueError: return None


B = "https://micm.gob.do"
SP = "https://mindustriard-my.sharepoint.com/personal/datos_micm_gob_do"
TOPE = [None]  # hora límite de la corrida para leer avisos viejos (se continúa en la próxima)
CMB_PAGS = [AV_PAG, AV_PAG + "avisos-semanales-de-precios-de-combustibles-2024/", AV_PAG + "avisos-semanales-de-precios-de-combustibles-2025/"]
GN_PAGS = [GN_PAG, GN_PAG + "avisos-de-precios-de-gas-natural-2024/", GN_PAG + "avisos-de-precios-de-gas-natural-2025/"]


def paginas(u, maxp=40):
    """Una página de listado y sus páginas siguientes (/page/2/, /page/3/ …): todos los archivos que enlazan."""
    out, vistos = [], set()
    while u and u not in vistos and len(vistos) < maxp:
        vistos.add(u)
        try: t = S.get(u, timeout=60).text
        except Exception as e: print("No se pudo abrir", u, e); break
        for h in re.findall(r'href=["\']([^"\'#]+\.(?:pdf|xlsx?|csv|docx?|zip|pptx?))["\']', t, re.I):
            h = h.replace("staging.micm.gob.do", "micm.gob.do")
            if h.startswith("/"): h = B + h
            if h not in out: out.append(h)
        nx = re.search(r'class="page-numbers next"[^>]*href="([^"]+)"|href="([^"]+)"[^>]*class="page-numbers next"', t)
        u = (nx.group(1) or nx.group(2)) if nx else None
    return out


def sp_archivos(enlace):
    """Carpeta pública de OneDrive del MICM (enlace compartido «cualquiera con el vínculo»): lista recursiva de archivos."""
    import urllib.parse
    s = requests.Session(); s.headers.update(UA)
    r = s.get(enlace, timeout=60)
    raiz = urllib.parse.parse_qs(urllib.parse.urlparse(r.url).query).get("id", [""])[0]
    if not raiz: return s, []
    out, pend = [], [raiz]
    J = {"Accept": "application/json;odata=nometadata"}
    while pend:
        f = urllib.parse.quote(pend.pop().replace("'", "''"))
        for x in s.get(f"{SP}/_api/web/GetFolderByServerRelativeUrl('{f}')/Files?$select=Name,ServerRelativeUrl", headers=J, timeout=60).json().get("value", []):
            out.append(x["ServerRelativeUrl"])
        pend += [d["ServerRelativeUrl"] for d in s.get(f"{SP}/_api/web/GetFolderByServerRelativeUrl('{f}')/Folders?$select=Name,ServerRelativeUrl", headers=J, timeout=60).json().get("value", []) if d["Name"] != "Forms"]
    return s, out


def es_gn(h): return bool(re.search(r"gas.?natural|[_\- /]gn[_\- /]|/gn ", sin(h)))


def avisos(previos, bib):
    """Avisos de combustibles: los del sitio (con sus páginas) y el archivo 2001–2023 en OneDrive. Se leen una vez y se guardan."""
    import urllib.parse
    A = dict(previos); hechos = set(A.get("_urls", [])) | set(A.get("_fallo", []))
    lista = []
    for u in CMB_PAGS:
        for h in paginas(u):
            if h.lower().endswith(".pdf") and not es_gn(h): lista.append((h, None))
    for u in GN_PAGS:
        for h in paginas(u):
            bib.append(entrada("Avisos semanales de precios de gas natural", h))
            if h.lower().endswith(".pdf"): lista.append((h, None))
    for h, _ in lista: bib.append(entrada("Avisos semanales de precios de combustibles", h))
    try:
        t = S.get(AV_PAG, timeout=60).text
        carpetas = re.findall(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>', t, re.S)
    except Exception: carpetas = []
    for enlace, txt in carpetas:
        y = re.search(r"(20\d\d)", re.sub(r"<[^>]+>", " ", txt))
        try: s, F = sp_archivos(enlace)
        except Exception as e: print("OneDrive:", e); continue
        for f in F:
            if not f.lower().endswith(".pdf"): continue
            gn = es_gn(f)
            nm = re.sub(r"[_]+", " ", f.rsplit("/", 1)[-1][:-4]).strip()
            yk = (y.group(1) + "-12") if y else ""
            bib.append({"g": "Avisos semanales de precios de gas natural" if gn else "Avisos semanales de precios de combustibles", "t": nm,
                        "p": yk[:4], "y": yk[:4], "yk": yk, "u": enlace, "x": "pdf", "sp": 1})
            lista.append(("sp:" + f, s))
    print("Avisos de combustibles encontrados:", len(lista), "· ya leídos o descartados:", len(hechos & {h for h, _ in lista}))
    n = 0
    for h, s in lista:
        if h in hechos: continue
        if TOPE[0] and time.time() > TOPE[0]: print("Se acabó el tiempo de esta corrida; se sigue en la próxima."); break
        gn = es_gn(h)
        try:
            b = s.get(f"{SP}/_api/web/GetFileByServerRelativeUrl('{urllib.parse.quote(h[3:])}')/$value", timeout=90).content if h.startswith("sp:") else bajar(h)
            r = aviso_gn(b, h) if gn else aviso_pdf(b, h)
        except Exception as e: r = None; print("Aviso no leído:", h[-70:], e)
        if r:
            dest = A.setdefault("gn", {}) if gn else A
            if r["f"] not in dest: dest[r["f"]] = r
        A.setdefault("_urls" if r else "_fallo", []).append(h); hechos.add(h); n += 1
    print("Avisos leídos en esta corrida:", n, "· semanas con desglose:", len([k for k in A if not k.startswith("_") and k != "gn"]), "· gas natural:", len(A.get("gn", {})))
    return A


def entrada(g, h):
    nm = re.sub(r"[-_]+", " ", h.rsplit("/", 1)[1].rsplit(".", 1)[0]).strip()
    m = re.search(r"/(\d{4})/(\d\d)/", h); yk = f"{m.group(1)}-{m.group(2)}" if m else ""
    f = fecha_url(h)
    if f: yk = f[:7]
    return {"g": g, "t": nm, "p": f"{MM[int(yk[5:]) - 1]}-{yk[:4]}" if yk else "", "y": yk[:4], "yk": yk, "u": h, "x": h.rsplit(".", 1)[-1].lower()[:4]}


GN_PART = [("ppi", "Precio de paridad de importación", r"paridad"), ("adv", "Ad valorem 16% sobre la paridad", r"ad.?valorem"),
           ("gal", "Gastos administrativos (Ley 112)", r"gastos admin|^gal"), ("sic", "Margen del operador SICOEX", r"sicoex"),
           ("mdg", "Margen de desarrollo del gas natural vehicular", r"desarrollo|mdgnv"), ("pro", "Margen de procesamiento mayorista", r"procesamiento"),
           ("dis", "Margen de distribución", r"distribuci"), ("tra", "Margen de transporte", r"transporte"), ("rep", "Repago de estaciones", r"repago"),
           ("det", "Margen del detallista", r"detallista"), ("pvp", "Precio de venta al público", r"venta al p")]
GN_TIPOS = [("gnc", "Gas natural comprimido (GNC)", "DOP por MMBtu"), ("gnl", "Gas natural licuado (GNL)", "DOP por MMBtu"),
            ("gas", "Gasoducto tradicional", "DOP por MMBtu"), ("m3", "Gas natural por metro cúbico", "DOP por m³")]


def aviso_gn(b, h=""):
    """Aviso semanal de gas natural: 11 partidas × 4 columnas (GNC, GNL, gasoducto en RD$/MMBtu y RD$/m³)."""
    import pdfplumber
    filas, texto = [], []
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        for pg in pdf.pages:
            texto.append(pg.extract_text(x_tolerance=6) or "")
            W = pg.extract_words(x_tolerance=6, y_tolerance=2)
            rows = []
            for w in sorted(W, key=lambda w: (w["top"], w["x0"])):
                if rows and abs(rows[-1][0] - w["top"]) <= 3: rows[-1][1].append(w)
                else: rows.append([w["top"], [w]])
            for _, ws in rows:
                ws.sort(key=lambda w: w["x0"])
                V = [numtok(w["text"]) for w in ws]
                nums = [v for v in V if v is not None]
                lab = " ".join(w["text"] for w, v in zip(ws, V) if v is None)
                if len(nums) == 4: filas.append((sin(lab), nums))
    P = {}
    if len(filas) >= 11:
        filas = filas[:11]
        for (k, _, rx), (lab, nums) in zip(GN_PART, filas): P[k] = nums
        tot = sum(P[k][0] for k, *_ in GN_PART[:-1])
        if abs(tot - P["pvp"][0]) > 0.5: P = {}
    t = "\n".join(texto)
    f = fecha_gn(t) or fecha_url(h)
    if not f or not P: return None
    tc = re.search(r"US\$\s*1\.00\s*=\s*RD\$\s*([\d.,]+)", t)
    return {"f": f, "tc": numtok(tc.group(1)) if tc else None, "p": P}


def fecha_gn(t):
    t = re.sub(r"\s+", " ", t)
    m = re.search(r"d[íi]a\s+[a-záéíóúñ ]*\((\d{1,2})\)\s+(?:de\s+([a-záéíóú]+)\s+)?al\s+[a-záéíóúñ ]*\((\d{1,2})\)\s+del\s+mes\s+de\s+([a-záéíóú]+),?\s+del\s+a[ñn]o\s+[a-záéíóúñ ]*\((\d{4})\)", t, re.I)
    if m:
        d0, mes0, d1, mes1, y = int(m.group(1)), sin(m.group(2) or ""), int(m.group(3)), sin(m.group(4)), int(m.group(5))
        mm = MESN.get(mes0) or MESN.get(mes1)
        if mm and not MESN.get(mes0) and d1 < d0: mm = (mm - 2) % 12 + 1
        if mm:
            try: return datetime.date(y - (1 if mm == 12 and MESN.get(mes1) == 1 else 0), mm, d0).isoformat()
            except ValueError: return None
    m = re.search(r"d[íi]a\s+(?:s[áa]bado\s+)?(\d{1,2})\s+de\s+([a-záéíóú]+),?\s+del?\s+(?:a[ñn]o\s+)?(\d{4})", t, re.I)
    if m and MESN.get(sin(m.group(2))):
        try: return datetime.date(int(m.group(3)), MESN[sin(m.group(2))], int(m.group(1))).isoformat()
        except ValueError: return None
    return fecha_texto(t)


def grupos_gn(GN):
    if not GN: return []
    G = []
    W = {}
    for f, a in GN.items():
        for k, *_ in GN_PART:
            for j, (tk, *_r) in enumerate(GN_TIPOS):
                if k in a["p"]: W.setdefault((tk, k), {})[f] = a["p"][k][j]
    Ss = [semanal(f"gn_pvp_{tk}", nt, u, 0, W[(tk, "pvp")]) for tk, nt, u in GN_TIPOS if (tk, "pvp") in W]
    G.append(grupo("gn_precios", "Precios oficiales del gas natural", Ss, ["niv", "yoy", "pop"],
                   "Precio de venta al público fijado cada semana por el MICM (aviso semanal de gas natural). GNC, GNL y gasoducto en pesos por millón de BTU; la última serie en pesos por metro cúbico."))
    for tk, nt, u in GN_TIPOS:
        Ss = [semanal(f"gnd_{tk}_{k}", nk, u, 0 if k == "pvp" else 1, W[(tk, k)]) for k, nk, _ in GN_PART if (tk, k) in W]
        G.append(grupo(f"gn_des_{tk}", f"Estructura del precio · {nt} ({u})", Ss, ["niv", "yoy", "pop"],
                       "Cada partida del precio según el aviso semanal de gas natural del MICM; las partidas suman el precio de venta al público."))
    return G


def nom_aviso(n):
    t = sin(n)
    if "glp" in t or "gas licuado" in t: return "Gas licuado de petróleo (GLP) · no subsidiado" if "no subsidiado" in t else "Gas licuado de petróleo (GLP)"
    return nomvar(t.replace("( inter. y no interconectado)", "").replace("(inter. y no interconectado)", "").replace("egp-c", "egp-c").strip())


def grupos_avisos(A):
    W = {}  # (combustible, componente) → {fecha: valor}
    tc = {}
    for f, a in A.items():
        if f.startswith("_"): continue
        if a.get("tc"): tc[f] = a["tc"]
        for n, v in a["p"].items():
            for k, _ in COMP:
                if k in v: W.setdefault((nom_aviso(n), k), {})[f] = v[k]
    if not W: return [], {}
    combs = sorted({c for c, _ in W}, key=lambda c: (next((i for i, p in enumerate(PRINC) if NOMBRE.get(p) == c), 99), c))
    G = []
    for k, nk in COMP:
        Ss = [semanal(f"av_{k}_{slug(c)[:44]}", c, "DOP por galón", 0 if c in NOMBRE.values() else 1, W[(c, k)]) for c in combs if (c, k) in W]
        G.append(grupo(f"cmb_av_{k}", f"{nk} por combustible (DOP por galón)", Ss, ["niv", "yoy", "pop"] if k not in ("aju",) else ["niv"],
                       "Desglose del precio según el aviso semanal del MICM (PDF). Ámbar acumula cada aviso desde que empezó a leerlos; el archivo histórico del MICM está en carpetas de OneDrive que no se leen automáticamente."))
    por = []
    for c in combs:
        Ss = [semanal(f"avc_{slug(c)[:40]}_{k}", nk, "DOP por galón", 0 if k in ("ofi", "pag") else 1, W[(c, k)]) for k, nk in COMP if (c, k) in W]
        por.append(grupo(f"cmb_des_{slug(c)[:40]}", f"Estructura del precio · {c} (DOP por galón)", Ss, ["niv", "yoy", "pop"],
                         "Cada componente del precio según el aviso semanal del MICM. Precio oficial = paridad + impuestos + márgenes + transporte; precio a pagar = oficial + ajuste."))
    if tc: G.append(grupo("cmb_av_tc", "Tasa de cambio usada en el aviso (DOP por USD)", [semanal("av_tc", "Tasa de cambio promedio del mercado bancario", "DOP por USD", 0, tc, 4)], ["niv", "yoy", "pop"]))
    ult = {}  # último precio a pagar por combustible, para alargar la serie del CSV
    for (c, k), D in W.items():
        if k == "pag": ult[c] = D
    return por + G, ult


# ------------------------------------------------------------------------------------------- mipymes
def mipymes(R):
    u = next((x for f, x in R.get("micro-pequenas-y-medianas-empresas-certificadas", []) if f == "CSV"), None)
    if not u: return []
    b = bajar(u)
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode("latin-1")
    sep = ";" if t.split("\n")[0].count(";") > t.split("\n")[0].count(",") else ","
    C = {}
    hoy = datetime.date.today()
    vig = {}
    for r in csv.DictReader(io.StringIO(t), delimiter=sep):
        r = {sin(k): (v or "").strip() for k, v in r.items() if k}
        fe = r.get("fecha emision", ""); cl = (r.get("clasificacion") or "").strip().capitalize()
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", fe)
        if not m or not cl: continue
        p = f"{m.group(3)}-12"  # el archivo mezcla día/mes y mes/día: solo se usa el año
        for k in ("Total", cl):
            C.setdefault(k, {}); C[k][p] = C[k].get(p, 0) + 1
        mv = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", r.get("fecha de vencimiento", ""))
        fv = None
        if mv:
            a_, b_, y_ = int(mv.group(1)), int(mv.group(2)), int(mv.group(3))
            for d_, m_ in ((a_, b_), (b_, a_)):
                try: fv = datetime.date(y_, m_, d_); break
                except ValueError: pass
        if fv and fv >= hoy:
            vig[cl] = vig.get(cl, 0) + 1; vig["Total"] = vig.get("Total", 0) + 1
    if not C: return []
    orden = {"Total": 0, "Micro": 1, "Pequena": 2, "Pequeña": 2, "Mediana": 3}
    Ss = []
    for k in sorted(C, key=lambda k: (orden.get(k, 9), k)):
        P = sorted(p for p in C[k] if p >= "2008-12")
        Ss.append({"id": "mip_" + slug(k), "n": ("Certificaciones emitidas · " + k.lower()) if k != "Total" else "Certificaciones Mipymes emitidas · total",
                   "u": "empresas", "lv": 0 if k == "Total" else 1, "p": P, "v": [C[k][p] for p in P]})
    g = {"id": "mip_cert", "n": "Certificaciones Mipymes emitidas en el año", "f": "a", "series": Ss, "dm": "niv", "meds": ["niv", "yoy"],
         "def": [s["id"] for s in Ss[:4]], "vig": vig,
         "nota": "Certificados de clasificación Mipymes emitidos por el MICM cada año (el certificado vence al año). El año en curso está incompleto."}
    return [g]


# ------------------------------------------------------------------------------------------- biblioteca
BIBLIO = [  # (grupo, página de listado)
    ("Memorias institucionales", B + "/memorias-institucionales/"),
    ("Importación de petróleo y derivados", B + "/direcciones/combustibles/estadisticas-institucionales/importacion-de-petroleo-y-derivados/"),
    ("Distribuidores e importadores de combustibles", B + "/direcciones/combustibles/estadisticas-institucionales/listados-distribuidores/"),
    ("Distribuidores e importadores de combustibles", B + "/direcciones/combustibles/estadisticas-institucionales/listados-mayoristas/"),
    ("El Monitor de Industria, Comercio y Mipymes", B + "/direcciones/analisis-economico/el-monitor-de-industria-comercio-y-mipymes/"),
    ("Otras publicaciones de análisis económico", B + "/direcciones/analisis-economico/otras-publicaciones/"),
    ("Documentos de comercio exterior", B + "/viceministerios/comercio-exterior/documentos-de-comercio-exterior/"),
    ("Documentos de integración comercial", B + "/direcciones/integracion-comercial/documentos-de-interes/"),
    ("Desarrollo industrial: boletines y documentos", B + "/viceministerios/desarrollo-industrial/otros-documentos/"),
    ("Ofertas exportables y proyectos", B + "/viceministerios/comercio-exterior/ofertas-exportables/"),
    ("Empresas clasificadas Mipymes", B + "/direcciones/comercio-interno/listado-de-empresas-clasificadas-mipymes/"),
    ("Estudios de la industria", "https://industriasrd.micm.gob.do/"),
    ("Estudios de la industria", "https://industriasrd.micm.gob.do/publicacionesind/estudios-e-informes/"),
]


def biblioteca(bib):
    A = list(bib)
    for g, pag in BIBLIO:
        try:
            for h in paginas(pag): A.append(entrada(g, h))
        except Exception as e: print("Biblioteca:", g, e)
    vistos, out = set(), []
    for a in A:  # sin duplicados (la misma URL o el mismo archivo en dos páginas)
        k = (a["g"], a["t"].lower()) if a.get("sp") else a["u"]
        if k in vistos: continue
        vistos.add(k); out.append(a)
    return out


def compactar(G):
    """Series semanales con semanas exactas: fecha inicial («w0») + un valor por semana (null si falta). Ahorra transferencia."""
    for g in G:
        for x in g["series"]:
            P = x.get("p") or []
            if not P or len(P[0]) != 10: continue
            d = [datetime.date.fromisoformat(f) for f in P]
            if not all((y - d[0]).days % 7 == 0 for y in d): continue
            k = {(y - d[0]).days // 7: v for y, v in zip(d, x["v"])}
            x["w0"] = P[0]; x["v"] = [k.get(i) for i in range(max(k) + 1)]; del x["p"]
            x.pop("av", None)


subir_estado = [False]


def main():
    subir = "--no-subir" not in sys.argv
    subir_estado[0] = subir
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    R = recursos()
    print("Conjuntos del MICM en datos.gob.do:", ", ".join(sorted(R)))
    G, sem, ult = [], {}, ""
    try:
        g, sem, ult = combustibles(R); G.append(g)
    except Exception as e:
        import traceback; traceback.print_exc(); print("Falló combustibles:", e)
    previos, BIB = {}, []
    if subir_estado[0]:
        import supa
        if supa.bajar_archivo("estado/micm_avisos.json.gz", "data/micm_avisos.json.gz"):
            previos = json.loads(gzip.decompress(open("data/micm_avisos.json.gz", "rb").read()))
    try:
        TOPE[0] = time.time() + 60 * float(os.environ.get("MICM_MIN", "9"))
        AV = avisos(previos, BIB)
        Gav, ultp = grupos_avisos({k: v for k, v in AV.items() if k != "gn"})
        Gav += grupos_gn(AV.get("gn", {}))
        G += Gav
        os.makedirs("data", exist_ok=True)
        open("data/micm_avisos.json.gz", "wb").write(gzip.compress(json.dumps(AV, ensure_ascii=False).encode(), 9))
        if subir_estado[0] and AV != previos: supa.subir_archivo("data/micm_avisos.json.gz", "estado/micm_avisos.json.gz")
        # el CSV de datos abiertos va con semanas de atraso: se completa con el precio a pagar de los avisos más recientes
        g0 = next((g for g in G if g["id"] == "cmb_precios"), None)
        if g0:
            for s_ in g0["series"]:
                D = ultp.get(s_["n"]) if s_["n"] in NOMBRE.values() else None
                if not D: continue
                for f, v in sorted(D.items()):
                    if f > s_["p"][-1]:
                        s_["p"].append(f); s_["v"].append(round(v, 2)); s_.setdefault("av", []).append(f)
                W_ = dict(zip(s_["p"], s_["v"]))
                P_ = s_["p"]
                if s_["id"] in sem and P_[-1] > sem[s_["id"]]["f"]:
                    f1 = P_[-1]; f0 = (datetime.date.fromisoformat(f1) - datetime.timedelta(days=364)).isoformat()
                    sem[s_["id"]] = {"n": s_["n"], "v": W_[f1], "f": f1, "a": W_[P_[-2]] if len(P_) > 1 else None,
                                     "y": next((W_[q] for q in reversed(P_) if q <= f0), None)}
            ult = max([ult] + [s_["p"][-1] for s_ in g0["series"] if s_["n"] in NOMBRE.values()])
            g0["nota"] += " Las semanas más recientes, que todavía no están en el archivo de datos abiertos, vienen del aviso semanal (PDF)."
    except Exception as e:
        import traceback; traceback.print_exc(); print("Falló avisos:", e)
    for f in (alimentos, estaciones, mipymes):
        try: G += f(R)
        except Exception as e:
            import traceback; traceback.print_exc(); print("Falló", f.__name__, e)
    if not G: raise SystemExit("No se pudo leer ninguna serie del MICM.")
    for g in G: print(g["id"], len(g["series"]), "series ·", g["series"][0]["p"][0] if g["series"] else "", "→", g["series"][0]["p"][-1] if g["series"] else "")
    compactar(G)
    A = biblioteca(BIB); A.sort(key=lambda a: (a["g"], a["yk"], a["t"]), reverse=True)
    M = {"fuente": "Ministerio de Industria, Comercio y Mipymes (MICM) · Datos abiertos", "titulo": "Industria y comercio", "ver": VER,
         "grupos": G, "archivos": A, "semana": {"f": ult, "s": sem}}
    M["hash"] = hashlib.sha1(json.dumps({"g": G, "a": A, "s": M["semana"]}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open("data/out/micm.json", "wb").write(crudo); open("data/out/micm.json.gz", "wb").write(gzip.compress(crudo, 9))
    print("micm.json", len(crudo) // 1024, "KB ·", len(gzip.compress(crudo, 9)) // 1024, "KB comprimido · biblioteca:", len(A))
    if not subir: return
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import supa
    ant = open("data/micm_hash.txt").read().strip() if supa.bajar_archivo("estado/micm_hash.txt", "data/micm_hash.txt") else None
    if ant != M["hash"] or "--forzar" in sys.argv:
        supa.subir_archivo("data/out/micm.json.gz", "micm.json.gz")
        open("data/micm_hash.txt", "w").write(M["hash"]); supa.subir_archivo("data/micm_hash.txt", "estado/micm_hash.txt")
        print("Subido micm.json (datos nuevos).")
    else: print("Sin cambios en el MICM.")


if __name__ == "__main__":
    main()
