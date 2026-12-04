"""
Robot HACIENDA de Ámbar: finanzas públicas a partir de fuentes abiertas del Ministerio de Hacienda y Economía.

  · Ministerio de Hacienda, Estadísticas fiscales (https://www.hacienda.gob.do/estadisticas-fiscales/):
    Estado de Operaciones del Sector Público No Financiero (MEFP 2014), mensual desde 2000, en millones de RD$:
    ingresos, gastos, resultado, financiamiento (emisiones y amortizaciones de deuda interna y externa).
  · DIGEPRES, Estadísticas (https://digepres.gob.do/ingresos/ , /gastos/ , /balance-2/):
    ejecución mensual del Gobierno Central: balance, ingresos por clasificación económica y por entidad
    recaudadora, gastos por clasificación económica, funcional e institucional. Vienen en pesos: se pasan a MM DOP.
  · Biblioteca: informes de ejecución presupuestaria (DIGEPRES) y archivos de Estadísticas fiscales (Hacienda).

La Dirección General de Crédito Público (creditopublico.gob.do) tiene una verificación de Cloudflare: este robot
NO la intenta saltar. El financiamiento (emisiones y amortizaciones) sale del Estado de Operaciones de Hacienda.

El robot MACRO corre cada hora; estas fuentes publican una vez al mes: se revisan como mucho cada 6 horas y solo
se bajan los Excel si cambió la lista de archivos.

Uso: python scripts/hacienda.py [--no-subir] [--forzar] [--local DIR]
"""
import datetime, gzip, hashlib, html, io, json, os, re, sys, unicodedata
import requests, openpyxl

UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
VER = 2
MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
PAGINAS = {
    "hac": "https://www.hacienda.gob.do/estadisticas-fiscales/",
    "ing": "https://digepres.gob.do/ingresos/",
    "gas": "https://digepres.gob.do/gastos/",
    "bal": "https://digepres.gob.do/balance-2/",
}
INFORMES = "https://digepres.gob.do/ejecucion-presupuestaria-{y}/"
ARCH = {  # grupo → (página, patrón del nombre del Excel)
    "eo": ("hac", r"estado-de-operaciones-mensual"),
    "bal": ("bal", r"Balance-Mensual"),
    "ing_eco": ("ing", r"INGRESOS-AC-CLASIFICACION-ECONOMICA-MENSUAL"),
    "ing_rec": ("ing", r"INGRESOS-AC-RECAUDADORA-MENSUAL"),
    "gas_eco": ("gas", r"Gasto.{0,6}Adm.{0,8}Central.{0,6}Clasificacion.Economica.Mensual"),
    "gas_fun": ("gas", r"Gasto.{0,6}Adm.{0,8}Central.{0,6}Clasificacion.Funcional.Mensual"),
    "gas_ins": ("gas", r"Gasto.{0,6}Adm.{0,8}Central.{0,3}Clasificacion.Institucional.Mensual"),
}


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def slug(s): return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")


def num(v):
    if v is None or isinstance(v, str) or isinstance(v, bool): return None
    try: return float(v)
    except (TypeError, ValueError): return None


def anio(c):
    m = re.match(r"^\s*(?:a[nñ]o\s*)?((?:19|20)\d\d)(?!\d{2})", str(c or ""), re.I)
    return int(m.group(1)) if m and len(str(c)) < 24 else None


def bonito(n):
    n = re.sub(r"\s+", " ", str(n or "")).strip().strip(":").strip()
    n = re.sub(r"\s*\d/$", "", n).strip()
    if n == n.upper() and re.search(r"[A-ZÁÉÍÓÚÑ]{4}", n):
        P = []
        for i, w in enumerate(n.lower().split(" ")):
            P.append(w if i and w in ("de", "del", "la", "las", "los", "el", "y", "e", "en", "a", "al", "por", "para", "con", "sin", "sobre", "o")
                     else w.upper() if w in ("itbis", "ii", "iii", "iv", "rd$", "spnf", "cdeee", "ipi", "ffaa") else w[:1].upper() + w[1:])
        n = " ".join(P)
    return n


def periodo_de(nombre):
    t = sin(nombre)
    ys = re.findall(r"(?:19|20)\d\d", t)
    if not ys: return "", ""
    ms = [MESES[w] for w in re.findall("|".join(sorted(MESES, key=len, reverse=True)), t)]
    if ms: return f"{MM[ms[-1] - 1]}-{ys[-1]}", f"{ys[-1]}-{ms[-1]:02d}"
    return ys[-1], ys[-1]


def serie(sid, n, u, lv, D, div=1, dec=2):
    P = sorted(p for p, v in D.items() if v is not None)
    if not P: return None
    y, m = map(int, P[0].split("-")); v = []
    while f"{y}-{m:02d}" <= P[-1]:
        x = D.get(f"{y}-{m:02d}")
        v.append(None if x is None else round(x / div, dec))
        m += 1
        if m > 12: m = 1; y += 1
    return {"id": sid[:64], "n": n, "u": u, "lv": lv, "p0": P[0], "v": v}


def fin(s):
    y, m = map(int, s["p0"].split("-")); m += len(s["v"]) - 1
    return f"{y + (m - 1) // 12}-{(m - 1) % 12 + 1:02d}"


def recorta(S):
    """Los Excel de la DIGEPRES traen los meses que faltan del año en cero: se cortan en el último mes con datos."""
    if not S: return S
    ref = S[0]
    y, m = map(int, ref["p0"].split("-")); P = []
    for _ in ref["v"]:
        P.append(f"{y}-{m:02d}"); m += 1
        if m > 12: m = 1; y += 1
    ult = max((p for p, v in zip(P, ref["v"]) if v), default=None)
    if not ult: return S
    for s in S:
        y, m = map(int, s["p0"].split("-"))
        k = (int(ult[:4]) - y) * 12 + int(ult[5:7]) - m + 1
        s["v"] = s["v"][:max(0, k)]
        while s["v"] and s["v"][-1] is None: s["v"].pop()
    return S


def grupo(gid, n, S, df=None):
    S = recorta([s for s in S if s and s["v"]])
    S = [s for s in S if s["v"]]
    ult = max((fin(s) for s in S), default="")
    for s in S:
        f = fin(s)
        if f[:4] < ult[:4] and not s["n"].endswith(")"): s["n"] += f" (hasta {f[:4]})"
    g = {"id": gid, "n": n, "f": "m", "series": S, "dm": "niv", "meds": ["niv", "yoy", "pop", "ytd", "s12"],
         "def": [x for x in (df or []) if any(s["id"] == x for s in S)] or ([S[0]["id"]] if S else [])}
    if len(S) > 30: g["busca"] = 1
    return g


# ---------------------------------------------------------------------------------- Hacienda: Estado de Operaciones
def estado_operaciones(wb):
    ws = wb.worksheets[0]
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    hm = next(i for i, r in enumerate(R) if sum(sin(c) in MESES for c in r) >= 6)
    hy = next(i for i in range(hm - 1, -1, -1) if sum(1 for c in R[i] if anio(c)) >= 3)
    cols, y = [], None
    for j, c in enumerate(R[hm]):
        if j < len(R[hy]) and anio(R[hy][j]): y = anio(R[hy][j])
        if sin(c) in MESES and y: cols.append((j, f"{y}-{MESES[sin(c)]:02d}"))
    sec, out, usados = "gc", [], set()
    for r in R[hm + 1:]:
        cod, nom = r[0], r[1]
        if not nom: continue
        t = sin(nom)
        if t.startswith(("1/", "2/", "3/", "4/", "5/", "6/", "7/", "8/", "nota", "*cifras", "fuente", "fecha de")): break
        if "resto del sector publico" in t: sec = "rs"; continue
        if t.startswith("sector publico no financiero"): sec = "sp"; continue
        D = {p: num(r[j]) for j, p in cols if j < len(r)}
        if all(v is None for v in D.values()): continue
        c = str(cod).strip() if cod not in (None, "") else ""
        if re.match(r"^\d+$", c): lv = min(3, len(c) - 1); k = c
        elif "de los cuales" in t: lv = 3; k = "dlc_" + slug(nom)[:30]
        else: lv = 0; k = (slug(c) + "_" if c else "") + slug(nom)[:30]
        if sec != "gc" and lv == 0 and not c: lv = 0
        sid = f"eo_{sec}_{k}"
        while sid in usados: sid += "_b"
        usados.add(sid)
        n = bonito(nom)
        if sec == "rs": n += " · resto del SPNF"
        elif sec == "sp": n += " · SPNF"
        out.append(serie(sid, n, "MM DOP", lv, D, 1, 2))
    return out


# ---------------------------------------------------------------------------------- DIGEPRES: una hoja por año
def codigo(txt):
    """«2.1.2.1 - Remuneraciones» / «2121 - REMUNERACIONES» → ('2121', 'Remuneraciones', 3)."""
    m = re.match(r"^\s*([\d.]+)\s*-\s*(.+)$", str(txt or ""))
    if not m: return None, str(txt or "").strip(), 0
    c = m.group(1).strip(".")
    seg = c.split(".") if "." in c else None
    norm = "".join(seg) if seg else c
    lv = (len(seg) - 1) if seg else max(0, len(c) - 1)
    return norm, m.group(2).strip(), min(lv, 4)


def hoja_digepres(ws, y):
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    try: hm = next(i for i, r in enumerate(R) if sum(sin(c) in MESES for c in r) >= 3)
    except StopIteration: return []
    cols = [(j, f"{y}-{MESES[sin(c)]:02d}") for j, c in enumerate(R[hm]) if sin(c) in MESES]
    filas = []
    for r in R[hm + 1:]:
        txt = next((c for c in r[:4] if isinstance(c, str) and c.strip()), None)
        if not txt: continue
        t = sin(txt)
        if t.startswith(("fuente", "nota", "*", "1.", "2.", "3.")) and not re.match(r"^\d[\d.]*\s*-", txt.strip()): break
        # código y nombre pueden venir en columnas separadas (CODIGO | DENOMINACION)
        i = r.index(txt)
        if re.match(r"^\s*\d+\s*$", txt) and i + 1 < len(r) and isinstance(r[i + 1], str):
            txt = f"{txt.strip()} - {r[i + 1]}"
        D = {p: num(r[j]) for j, p in cols if j < len(r)}
        if all(v is None for v in D.values()): continue
        filas.append((txt, D))
    return filas


def libro_digepres(wb, gid, solo_capitulos=False):
    """Une las hojas de todos los años: la clave es el código normalizado (los nombres cambian con los años)."""
    D, nom, lv, orden, anios = {}, {}, {}, [], []
    hojas = []
    for ws in wb.worksheets:
        y = anio(ws.title)
        if not y: continue
        if re.search(r"\bsin\b", sin(ws.title)): continue  # «2017 sin calamidad»: vale la versión «con»
        hojas.append((y, ws))
    for y, ws in sorted(hojas, key=lambda t: t[0]):
        for txt, V in hoja_digepres(ws, y):
            c, n, l = codigo(txt)
            if solo_capitulos:
                if not c or not re.match(r"^0[1-9]\d\d$", c): continue
                l = 1
            if c is not None and not solo_capitulos:
                if gid == "ing_rec": l = 1 if re.match(r"^\d{4}$", c) else 2
                elif l > 3: continue  # más detalle que eso no se empata entre clasificadores de distintos años
            if c is None:
                if sin(n).startswith("total"): k, l = "total", 0
                else: k, l = slug(n)[:34], 0
            else: k = c
            sid = f"{gid}_{k}"
            if sid not in D: D[sid] = {}; orden.append(sid)
            nom[sid], lv[sid] = bonito(n), l
            for p, v in V.items():
                if v is not None: D[sid][p] = v
    # pesos → millones (comprobando la magnitud: algunas hojas viejas ya vienen en millones)
    S = []
    for sid in orden:
        vals = sorted(abs(v) for v in D[sid].values() if v)
        S.append(serie(sid, nom[sid], "MM DOP", lv[sid], D[sid], 1e6, 2))
    tot = [s for s in S if s and s["id"].endswith("_total")]
    return tot + [s for s in S if s and not s["id"].endswith("_total")]


def escala(S, ref):
    """Detecta años en millones en vez de pesos: si el año da 1e-6 veces la mediana, se corrige."""
    return S


# ---------------------------------------------------------------------------------- descarga
def enlaces(txt, base):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"#]+\.(?:xlsx?|pdf|zip))"[^>]*>(.*?)</a>', txt, re.I | re.S):
        h = html.unescape(m.group(1))
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", m.group(2))).strip()
        if not h.startswith("http"): h = base.rstrip("/") + "/" + h.lstrip("/")
        out.append((h, t))
    return out


def main():
    subir = "--no-subir" not in sys.argv
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
        if "--forzar" not in sys.argv and supa.bajar_archivo("estado/hacienda_ult.txt", "data/hac_ult.txt"):
            u = open("data/hac_ult.txt").read().strip()
            u, _, v = u.partition("|")
            if v == str(VER) and (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(u)).total_seconds() < 6 * 3600:
                print("Hacienda revisada hace menos de 6 horas."); return
    S = requests.Session(); S.headers.update(UA)
    def pagina(u):
        if local:
            p = os.path.join(local, "pag_" + slug(u) + ".html")
            return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        r = S.get(u, timeout=90); r.raise_for_status(); return r.text
    def bajar(u):
        if local: return open(os.path.join(local, slug(u.rsplit("/", 1)[-1])), "rb").read()
        r = S.get(u, timeout=180); r.raise_for_status(); return r.content

    L, A = {}, []
    for k, u in PAGINAS.items():
        try: L[k] = enlaces(pagina(u), "https://" + u.split("/")[2])
        except Exception as e: print("No se pudo abrir", u, e); L[k] = []
    hoy = datetime.date.today().year
    for y in range(2013, hoy + 1):
        try: L[f"inf{y}"] = enlaces(pagina(INFORMES.format(y=y) if y != 2017 else "https://digepres.gob.do/ejecucion-presupuestaria-2017-2/"), "https://digepres.gob.do")
        except Exception as e: L[f"inf{y}"] = []
    # biblioteca
    vistos = set()
    for k, lst in L.items():
        for h, t in lst:
            if h in vistos or re.search(r"Proyecto-de-Ley|Calendario-de-Programacion", h): continue
            vistos.add(h)
            nombre = h.rsplit("/", 1)[-1]
            g = ("Hacienda · Estadísticas fiscales" if k == "hac" else "DIGEPRES · Estadísticas de ingresos" if k == "ing"
                 else "DIGEPRES · Estadísticas de gastos" if k == "gas" else "DIGEPRES · Balance presupuestario" if k == "bal"
                 else "DIGEPRES · Informes de ejecución presupuestaria")
            yy, yk = periodo_de(nombre)
            tt = t if len(t) > 6 and not re.match(r"^(descargar|ver|pdf|excel|xlsx)$", sin(t)) else re.sub(r"[_-]+", " ", nombre.rsplit(".", 1)[0])
            A.append({"g": g, "t": tt.strip(), "p": yy, "y": yy, "yk": yk, "u": h, "x": nombre.rsplit(".", 1)[-1].lower()[:4]})
    print("Biblioteca:", len(A), "archivos")
    elegidos = {}
    for gid, (pg, pat) in ARCH.items():
        c = [h for h, _ in L.get(pg, []) if re.search(pat, h, re.I)]
        if c: elegidos[gid] = sorted(c)[-1]  # la carpeta de WordPress (año/mes) ordena: el último es el más nuevo
        else: print("No encontré el archivo de", gid)
    huella = hashlib.sha1(json.dumps([VER, elegidos, sorted(vistos)]).encode()).hexdigest()  # VER nueva = se rehace
    if subir:
        open("data/hac_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat() + f"|{VER}")
        supa.subir_archivo("data/hac_ult.txt", "estado/hacienda_ult.txt")
        ant = open("data/hac_lista.txt").read().strip() if supa.bajar_archivo("estado/hacienda_lista.txt", "data/hac_lista.txt") else None
        if ant == huella and "--forzar" not in sys.argv:
            print("La lista de archivos de Hacienda y DIGEPRES no cambió."); return

    G = []
    NOMBRES = {"eo": "Estado de operaciones del Gobierno Central y del SPNF (MM DOP)",
               "bal": "Balance presupuestario del Gobierno Central: ingresos, gastos y financiamiento (MM DOP)",
               "ing_eco": "Ingresos del Gobierno Central por clasificación económica (MM DOP)",
               "ing_rec": "Ingresos del Gobierno Central por entidad recaudadora (MM DOP)",
               "gas_eco": "Gasto del Gobierno Central por clasificación económica (MM DOP)",
               "gas_fun": "Gasto del Gobierno Central por función (MM DOP)",
               "gas_ins": "Gasto del Gobierno Central por institución (MM DOP)"}
    DEF = {"eo": ["eo_gc_1", "eo_gc_2"], "bal": [], "ing_eco": ["ing_eco_11"], "gas_eco": ["gas_eco_21", "gas_eco_22"]}
    for gid, u in elegidos.items():
        try:
            wb = openpyxl.load_workbook(io.BytesIO(bajar(u)), read_only=True, data_only=True)
            if gid == "eo": Ss = estado_operaciones(wb)
            else: Ss = libro_digepres(wb, gid, solo_capitulos=(gid in ("gas_ins", "ing_rec") and False) or gid == "gas_ins")
            g = grupo(gid, NOMBRES[gid], Ss, DEF.get(gid))
            if g["series"]: G.append(g)
            print(gid, len(g["series"]), "series", g["series"][0]["p0"] if g["series"] else "", "·", u.rsplit("/", 1)[-1])
        except Exception as e:
            import traceback; traceback.print_exc(); print("Falló", gid, e)
    if not G: raise SystemExit("No se pudo leer ninguna serie de Hacienda/DIGEPRES.")
    orden = ["eo", "bal", "ing_eco", "ing_rec", "gas_eco", "gas_fun", "gas_ins"]
    G.sort(key=lambda g: orden.index(g["id"]))
    ult = max(fin(s) for g in G for s in g["series"][:3])
    A.sort(key=lambda a: (a["g"], a["yk"], a["t"]), reverse=True)
    M = {"fuente": "Ministerio de Hacienda y Economía · DIGEPRES", "titulo": "Finanzas públicas", "ver": VER, "compacto": 1,
         "grupos": G, "archivos": A, "ultimo": ult}
    M["hash"] = hashlib.sha1(json.dumps({"g": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open("data/out/hacienda.json", "wb").write(crudo)
    open("data/out/hacienda.json.gz", "wb").write(gzip.compress(crudo, 9))
    print("hacienda.json", len(crudo) // 1024, "KB ·", len(gzip.compress(crudo, 9)) // 1024, "KB comprimido")
    if not subir: return
    ant = open("data/hac_hash.txt").read().strip() if supa.bajar_archivo("estado/hacienda_hash.txt", "data/hac_hash.txt") else None
    if ant != M["hash"] or "--forzar" in sys.argv:
        supa.subir_archivo("data/out/hacienda.json.gz", "hacienda.json.gz")
        open("data/hac_hash.txt", "w").write(M["hash"]); supa.subir_archivo("data/hac_hash.txt", "estado/hacienda_hash.txt")
        print("Subido hacienda.json (datos nuevos).")
    else: print("Sin cambios en Hacienda.")
    open("data/hac_lista.txt", "w").write(huella); supa.subir_archivo("data/hac_lista.txt", "estado/hacienda_lista.txt")


if __name__ == "__main__":
    main()
