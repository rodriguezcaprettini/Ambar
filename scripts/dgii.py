"""
Robot DGII de Ámbar: lee las estadísticas de la Dirección General de Impuestos Internos,
https://dgii.gov.do/estadisticas/Paginas/default.aspx , y arma data/out/dgii.json con:

  · Recaudación mensual por impuesto (2020 en adelante; cierre de diciembre de cada año + el último informe)
  · Recaudación de ITBIS, operaciones totales y operaciones gravadas por actividad económica (2007 en adelante)
  · Alcoholes y tabaco: litros de alcohol absoluto y operaciones gravadas por producto (2008 en adelante)
  · Hidrocarburos: volumen gravado por tipo de combustible (2011 en adelante)
  · Parque vehicular: vehículos de nuevo ingreso y parque total por tipo (2019 en adelante)
  · Tasa del dólar para la contribución de salida (semanal → promedio mensual) y tasa efectiva de tributación
  · Biblioteca con todos los PDF y archivos de la sección de estadísticas

Las páginas de la DGII son SharePoint sin buscador: se leen los enlaces de cada página. Los Excel vienen
dentro de ZIP. Los montos de recaudación vienen en pesos (aunque el título diga «millones»): aquí se pasan a
millones de pesos (MM DOP).

El robot MACRO corre cada 15 minutos; la DGII publica una vez al mes, así que este robot revisa como mucho
cada 6 horas y solo baja los ZIP si cambió la lista de archivos.

Uso: python scripts/dgii.py [--no-subir] [--forzar] [--local DIR]
"""
import datetime, gzip, hashlib, html, io, json, os, re, sys, unicodedata, urllib.parse, zipfile
import requests, openpyxl

B = "https://dgii.gov.do"
UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
VER = 1
PAGINAS = [
    ("Informes de recaudación", "/estadisticas/informeRecaudacionMensual/Paginas/default.aspx"),
    ("Operaciones y recaudación de ITBIS", "/estadisticas/Operaciones-Recaudaciones-ITBIS/Paginas/default.aspx"),
    ("Alcoholes y tabaco", "/estadisticas/alcoholesTabacos/Paginas/default.aspx"),
    ("Hidrocarburos", "/estadisticas/hidrocarburos/Paginas/default.aspx"),
    ("Parque vehicular", "/estadisticas/parqueVehicular/Paginas/default.aspx"),
    ("Tasas de cambio", "/estadisticas/tasaCambio/Paginas/default.aspx"),
    ("Boletines estadísticos", "/estadisticas/boletinesEstadisticos/Paginas/default2.aspx"),
    ("Boletín MIPYMES", "/estadisticas/Paginas/est-boletinmipymes.aspx"),
    ("Estadísticas de contribuyentes", "/estadisticas/Paginas/Estadisticas-Contribuyentes.aspx"),
    ("Informes RST", "/estadisticas/Informes-RST/Paginas/default.aspx"),
    ("Ingresos", "/estadisticas/Ingresos/Paginas/default.aspx"),
]
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")


def num(v):
    if v is None or isinstance(v, str): return None
    try: return float(v)
    except (TypeError, ValueError): return None


def limpio(s):
    s = re.sub(r"\s+", " ", str(s or "").replace("\xa0", " ")).strip()
    s = re.sub(r"^[-–]\s*", "", s).strip()
    s = re.sub(r"\d/$", "", s).strip()
    return s.rstrip("*").strip()


def anio(c):
    if isinstance(c, (int, float)) and 1990 < c < 2100: return int(c)
    m = re.match(r"^\s*(?:a[nñ]o\s*)?((?:19|20)\d\d)(?!\d{2})", str(c or ""), re.I)
    return int(m.group(1)) if m and len(str(c)) < 20 else None


# ---------------------------------------------------------------------------------- lectores de hojas
def hoja_meses(ws):
    """Cuadro con filas = conceptos y columnas = meses (encabezado de año arriba). Devuelve
    [(claves, {periodo: valor})] con las celdas combinadas de las claves rellenadas hacia abajo."""
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    try: hm = next(i for i, r in enumerate(R) if sum(sin(c) in MESES for c in r) >= 3)
    except StopIteration: return []
    cols, y = [], None
    for i in range(hm - 1, max(-1, hm - 4), -1):
        if any(anio(c) for c in R[i]): hy = i; break
    else: hy = None
    if hy is None:
        for r in R[:hm]:
            for c in r:
                m = re.search(r"\b((?:19|20)\d\d)\b", str(c or ""))
                if m: y = int(m.group(1))
    for j, c in enumerate(R[hm]):
        if hy is not None and j < len(R[hy]) and anio(R[hy][j]): y = anio(R[hy][j])
        if sin(c) in MESES and y: cols.append((j, f"{y}-{MESES[sin(c)]:02d}"))
    if not cols: return []
    k0 = min(j for j, _ in cols)
    out, prev = [], [None] * k0
    for r in R[hm + 1:]:
        r = r + [None] * (max(j for j, _ in cols) + 1 - len(r))
        cl = [str(r[i]) if r[i] not in (None, "") and not isinstance(r[i], (int, float)) else None for i in range(k0)]
        txt = " ".join(c for c in cl if c)
        if re.match(r"^(nota|fuente|dato|\*|\d/|cifras|elaborado|a/)", sin(txt)): break
        v = {p: num(r[j]) for j, p in cols}
        if not txt or all(x is None for x in v.values()): continue
        for i in range(k0):
            if cl[i] is None and any(cl[i + 1:]): cl[i] = prev[i]
        prev = cl[:]
        out.append(([c for c in cl if c], v, txt, r))
    return out


def hoja_anios(ws):
    """Cuadro con filas = meses y columnas = años (alcoholes y tabaco)."""
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    hy = next(i for i, r in enumerate(R) if sum(1 for c in r if anio(c)) >= 5)
    cols = [(j, anio(c)) for j, c in enumerate(R[hy]) if anio(c)]
    D = {}
    for r in R[hy + 1:]:
        mes = next((sin(c) for c in r if sin(c) in MESES), None)
        if not mes: continue
        for j, y in cols:
            v = num(r[j]) if j < len(r) else None
            if v is not None: D[f"{y}-{MESES[mes]:02d}"] = v
    return D


# ---------------------------------------------------------------------------------- series
def serie(sid, n, u, lv, D, div=1, dec=2):
    P = sorted(p for p, v in D.items() if v is not None)
    if not P: return None
    y, m = map(int, P[0].split("-")); v = []
    fin = P[-1]
    while f"{y}-{m:02d}" <= fin:
        x = D.get(f"{y}-{m:02d}")
        v.append(None if x is None else round(x / div, dec))
        m += 1
        if m > 12: m = 1; y += 1
    return {"id": sid[:64], "n": n, "u": u, "lv": lv, "p0": P[0], "v": v}


def grupo(gid, n, S, df=None, f="m"):
    S = [s for s in S if s and s["v"]]
    g = {"id": gid, "n": n, "f": f, "series": S, "dm": "niv",
         "meds": ["niv", "yoy", "pop", "ytd", "s12"] if f == "m" else ["niv", "yoy"], "def": df or ([S[0]["id"]] if S else [])}
    if len(S) > 30: g["busca"] = 1
    return g


def nivel(crudo):
    """Nivel en el árbol según el formato de la DGII: MAYÚSCULAS = 0, sin guion = 1, con guion = 2."""
    t = str(crudo or "")
    lt = limpio(t)
    if lt and lt == lt.upper() and re.search(r"[A-Z]{4}", lt): return 0
    return 2 if re.match(r"^\s*[-–]", t) else 1


# ---------------------------------------------------------------------------------- descarga
class Fuente:
    def __init__(self, local=None):
        self.local = local

    def pagina(self, ruta):
        if self.local:
            p = os.path.join(self.local, "pag_" + slug(ruta) + ".html")
            return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        r = requests.get(B + ruta, headers=UA, timeout=90); r.raise_for_status()
        return r.text

    def zip_xlsx(self, ruta):
        """Baja un ZIP de la DGII y devuelve los libros de Excel que trae."""
        if self.local:
            p = os.path.join(self.local, re.sub(r"[^A-Za-z0-9.-]", "_", ruta.split("/estadisticas/")[1]))
            if not os.path.exists(p): return []
            data = open(p, "rb").read()
        else:
            r = requests.get(B + urllib.parse.quote(ruta), headers=UA, timeout=180); r.raise_for_status()
            data = r.content
        z = zipfile.ZipFile(io.BytesIO(data))
        L = []
        for i in z.infolist():
            if i.filename.lower().endswith(".xlsx"):
                try: L.append(openpyxl.load_workbook(io.BytesIO(z.read(i)), read_only=True, data_only=True))
                except Exception as e: print("No se pudo abrir", i.filename, e)
        return L


def enlaces(txt):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+\.(?:pdf|zip|xlsx?|csv))"[^>]*>(.*?)</a>', txt, re.I | re.S):
        h = html.unescape(m.group(1))
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", m.group(2))).strip()
        if h.startswith("http") and "dgii.gov.do" not in h: continue
        h = re.sub(r"^https?://(www\.)?dgii\.gov\.do", "", h)
        out.append((h, t))
    return out


# ---------------------------------------------------------------------------------- bloques
def recaudacion(F, L):
    """Recaudación mensual por impuesto: cierre de diciembre de cada año + el informe más reciente."""
    zips = [h for h, _ in L if h.lower().endswith(".zip") and "/informeRecaudacionMensual/" in h]
    por_anio = {}
    for h in zips:
        y = re.search(r"/Documents/(\d{4})/", h)
        if not y: continue
        y = int(y.group(1))
        n = sin(urllib.parse.unquote(h.rsplit("/", 1)[-1]))
        mes = max([MESES[w] for w in re.findall(r"[a-z]+", n) if w in MESES] or [0])
        if mes and (y not in por_anio or mes > por_anio[y][0]): por_anio[y] = (mes, h)
    D, nom, lv, orden, padre = {}, {}, {}, [], {}
    for y in sorted(por_anio):
        for wb in F.zip_xlsx(por_anio[y][1]):
            ws = next((w for w in wb.worksheets if re.search(r"recaud.*mensual", sin(w.title))), None)
            if not ws: continue
            p0 = None
            for cl, v, txt, crudo in hoja_meses(ws):
                n = limpio(cl[-1])
                if not n: continue
                l = nivel(cl[-1])
                if l == 0: p0 = n
                if sin(n) == "total": l, p0 = 0, None
                sid = "rec_" + (slug(n) if l == 0 or sin(n) == "total" else slug(p0 or "")[:10] + "_" + slug(n))
                if sid not in D: D[sid] = {}; orden.append(sid); nom[sid] = n; lv[sid] = l
                for p, x in v.items():
                    if x is not None and p.startswith(str(y)): D[sid][p] = x
    if not D: return None
    vacios = {p for p, x in D.get("rec_total", {}).items() if not x}
    for k in D: D[k] = {p: x for p, x in D[k].items() if p not in vacios}
    S = [serie(s, nom[s] if nom[s] != "TOTAL" else "Total recaudado por la DGII", "MM DOP", lv[s], D[s], 1e6, 2) for s in orden]
    tot = [s for s in S if s and s["id"] == "rec_total"]
    S = tot + [s for s in S if s and s["id"] != "rec_total"]
    for s in S:
        if s["n"] == s["n"].upper() and len(s["n"]) > 4: s["n"] = s["n"][:1] + s["n"][1:].lower()
    return grupo("rec", "Recaudación de la DGII por impuesto (MM DOP)", S, ["rec_total"])


def itbis(F, L):
    G = []
    for clave, pat, nom in (("itbis_rec", "/Recaudacion ITBIS/", "Recaudación de ITBIS por actividad económica (MM DOP)"),
                            ("itbis_tot", "/Operaciones Totales/", "Operaciones totales declaradas en el ITBIS por actividad (MM DOP)"),
                            ("itbis_grav", "/Operaciones Gravadas/", "Operaciones gravadas con ITBIS por actividad (MM DOP)")):
        D, nomb, lv, orden, sec = {}, {}, {}, [], None
        for h in sorted(h for h, _ in L if pat in h and h.lower().endswith(".zip")):
            for wb in F.zip_xlsx(h):
                for ws in wb.worksheets:
                    if not anio(ws.title): continue
                    sec = None
                    for cl, v, txt, crudo in hoja_meses(ws):
                        n = limpio(cl[-1])
                        if not n: continue
                        if n in ("Agropecuaria", "Industrias", "Servicios"): sec, l = n, 0
                        elif sin(n) == "total": l, sec = 0, None
                        elif n in ("Manufactura", "Comercio") : l = 1
                        else: l = 2 if (sec == "Industrias" and n not in ("Construcción", "Explotación de Minas y Canteras")) or n.startswith("Comercio ") else 1
                        sid = f"{clave}_" + slug(n)[:40]
                        if sid not in D: D[sid] = {}; orden.append(sid); nomb[sid] = n; lv[sid] = l
                        for p, x in v.items():
                            if x is not None: D[sid][p] = x
        if not D: continue
        S = [serie(s, nomb[s] if sin(nomb[s]) != "total" else "Total", "MM DOP", lv[s], D[s], 1e6, 2) for s in orden]
        t = [s for s in S if s and s["id"].endswith("_total")]
        G.append(grupo(clave, nom, t + [s for s in S if s and not s["id"].endswith("_total")], [t[0]["id"]] if t else None))
    return G


def alcoholes(F, L):
    G = []
    for clave, pat, nom, u, div in (("alc_lit", "/alcoholesTabacos/Documents/", "Alcoholes y tabaco: cantidades declaradas", None, 1),
                                    ("alc_op", "/alcoholesTabacos/Operaciones gravadas/", "Alcoholes y tabaco: operaciones gravadas (MM DOP)", "MM DOP", 1e6)):
        S = []
        for h in sorted(h for h, _ in L if pat in h and h.lower().endswith(".zip")):
            prod = re.sub(r"^EST-", "", urllib.parse.unquote(h.rsplit("/", 1)[-1])[:-4])
            prod = {"Alcohol": "Alcohol etílico", "Vinos": "Vino"}.get(prod, prod)
            for wb in F.zip_xlsx(h):
                D = hoja_anios(wb.worksheets[0])
                if not D: continue
                cab = " ".join(sin(c) for r in list(wb.worksheets[0].iter_rows(max_row=20, values_only=True)) for c in r if isinstance(c, str))
                if clave == "alc_op": div = 1e3 if "miles de rd" in cab else 1e6
                if clave == "alc_lit":
                    uu, dv, n = ("miles de unidades", 1e3, prod) if prod == "Cigarrillos" else ("miles de litros", 1e3, prod + " (litros de alcohol absoluto)")
                else: uu, dv, n = u, div, prod
                S.append(serie(f"{clave}_{slug(prod)}", n, uu, 1, D, dv, 2))
        if S: G.append(grupo(clave, nom, S, [s["id"] for s in S if s and "cerveza" in s["id"]] or None))
    return G


CANON = [(r"gasolina premium", "Gasolina premium"), (r"gasolina regular", "Gasolina regular"),
         (r"gasoil (optimo|premium)", "Gasoil óptimo y premium"), (r"gasoil regular$", "Gasoil regular"),
         (r"gasoil.*egp", "Gasoil para generación eléctrica"), (r"fuel oil.*egp", "Fuel oil para generación eléctrica"),
         (r"fuel oil", "Fuel oil"), (r"gas licuado|glp", "Gas licuado de petróleo (GLP)"), (r"gas natural", "Gas natural (miles de MMBTU)"),
         (r"avtur", "Avtur (combustible de aviones)"), (r"avgas", "Avgas"), (r"keros", "Kerosene"), (r"carbon", "Carbón mineral"),
         (r"butano", "Gas butano")]


def hidrocarburos(F, L):
    D = {}
    for h in sorted(h for h, _ in L if "/hidrocarburos/" in h and h.lower().endswith(".zip")):
        for wb in F.zip_xlsx(h):
            ws = wb.worksheets[0] if len(wb.worksheets) == 1 else next((w for w in wb.worksheets if "ad-valorem" in sin(w.title) or "advalorem" in sin(w.title)), wb.worksheets[0])
            for cl, v, txt, crudo in hoja_meses(ws):
                t = sin(" ".join(cl))
                if "exento" in t or "total" in sin(cl[-1]): continue
                n = sin(limpio(cl[-1]))
                c = next((cn for pat, cn in CANON if re.search(pat, n)), None)
                if not c: continue
                for p, x in v.items():
                    if x is None: continue
                    D.setdefault(c, {}); D[c][p] = D[c].get(p, 0) + x
    if not D: return None
    S = []
    orden = [cn for _, cn in CANON]
    tot = {}
    for c in orden:
        if c not in D or c.startswith("Gas natural"): continue
        for p, x in D[c].items(): tot[p] = tot.get(p, 0) + x
    S.append(serie("hid_total", "Total de combustibles líquidos y GLP", "MM galones", 0, tot, 1e6, 3))
    for c in sorted(set(orden), key=orden.index):
        if c in D:
            gn = c.startswith("Gas natural")
            S.append(serie("hid_" + slug(c)[:30], c, "miles de MMBTU" if gn else "MM galones", 1, D[c], 1e3 if gn else 1e6, 3))
    return grupo("hid", "Hidrocarburos: volumen gravado por tipo de combustible", S, ["hid_gasolina_premium", "hid_gasolina_regular", "hid_gasoil_regular"])


def vehiculos(F, L):
    N, T = {}, {}
    for h in sorted(h for h, _ in L if "Recurrente" in h and h.lower().endswith(".zip")):
        for wb in F.zip_xlsx(h):
            for ws, Dd in ((wb.worksheets[0], N), (wb.worksheets[1] if len(wb.worksheets) > 1 else None, T)):
                if ws is None: continue
                for cl, v, txt, crudo in hoja_meses(ws):
                    n = limpio(cl[-1])
                    if not n: continue
                    n = "Total" if sin(n) == "total" else n
                    for p, x in v.items():
                        if x is not None: Dd.setdefault(n, {})[p] = x
    G = []
    for gid, nom, Dd in (("veh_nue", "Vehículos de nuevo ingreso por tipo (unidades)", N), ("veh_par", "Parque vehicular por tipo (unidades)", T)):
        if not Dd: continue
        S = [serie(f"{gid}_total", "Total", "unidades", 0, Dd.get("Total", {}), 1, 0)] + \
            [serie(f"{gid}_{slug(n)[:30]}", n, "unidades", 1, Dd[n], 1, 0) for n in sorted(Dd, key=sin) if n != "Total"]
        g = grupo(gid, nom, S, [f"{gid}_total"])
        if gid == "veh_par": g["meds"] = ["niv", "yoy", "pop"]
        G.append(g)
    return G


def tcs(F, L):
    h = next((h for h, _ in L if "HistoricoTCS" in h), None)
    if not h: return None
    D, C = {}, {}
    for wb in F.zip_xlsx(h):
        for r in wb.worksheets[0].iter_rows(values_only=True):
            if isinstance(r[0], datetime.datetime) and num(r[2]) is not None:
                p = r[0].strftime("%Y-%m"); D[p] = D.get(p, 0) + r[2]; C[p] = C.get(p, 0) + 1
    if not D: return None
    M = {p: D[p] / C[p] for p in D}
    g = grupo("tcs", "Tasa del dólar para la contribución de salida (DOP por USD, promedio del mes)", [serie("tcs_usd", "Tasa del dólar (contribución de salida)", "DOP por USD", 0, M, 1, 2)])
    g["meds"] = ["niv", "yoy", "pop"]
    return g


def tet(F, L):
    h = next((h for h, _ in L if "/Tasa Efectiva" in h or "TET" in h.rsplit("/", 1)[-1]), None)
    if not h: return None
    S = []
    for wb in F.zip_xlsx(h):
        R = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
        hy = next((i for i, r in enumerate(R) if sum(1 for c in r if anio(c)) >= 4), None)
        if hy is None: continue
        cols = [(j, anio(c)) for j, c in enumerate(R[hy]) if anio(c)]
        sec = None
        for r in R[hy + 1:]:
            n = limpio(r[0])
            if not n or re.match(r"^(nota|fuente)", sin(n)): continue
            D = {f"{y}-12": num(r[j]) * 100 for j, y in cols if j < len(r) and num(r[j]) is not None}
            if not D: continue
            if n in ("Agropecuaria", "Industrias", "Servicios") or sin(n).startswith("total"): l = 0
            else: l = 1
            s = serie("tet_" + slug(n)[:40], n, "%", l, D, 1, 2)
            if s:
                y0 = int(s["p0"][:4]); s["v"] = [x for i, x in enumerate(s["v"]) if i % 12 == 0]
                S.append(s)
    for s in S: s["p0"] = s["p0"]
    return grupo("tet", "Tasa efectiva de tributación por actividad económica (%, anual)", S, f="a") if S else None


def anual(G):
    """Los grupos anuales guardan un valor por año: el lector de la terminal los expande con p0 mes a mes,
    así que aquí se pasan a la lista completa de periodos."""
    for s in G["series"]:
        y = int(s["p0"][:4]); s["p"] = [f"{y + i}-12" for i in range(len(s["v"]))]
        s["p"], s["v"] = [p for p, x in zip(s["p"], s["v"]) if x is not None], [x for x in s["v"] if x is not None]
        del s["p0"]
    return G


def main():
    subir = "--no-subir" not in sys.argv
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
        if "--forzar" not in sys.argv and supa.bajar_archivo("estado/dgii_ult.txt", "data/dgii_ult.txt"):
            u = open("data/dgii_ult.txt").read().strip().split("|")[0]
            if (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(u)).total_seconds() < 6 * 3600:
                print("DGII revisada hace menos de 6 horas."); return
    F = Fuente(local)
    A, L = [], []
    for sec, ruta in PAGINAS:
        try: txt = F.pagina(ruta)
        except Exception as e: print("No se pudo abrir", ruta, e); continue
        for h, t in enlaces(txt):
            if h in {x for x, _ in L}: continue
            L.append((h, t))
            nombre = urllib.parse.unquote(h.rsplit("/", 1)[-1])
            ext = nombre.rsplit(".", 1)[-1].lower()
            ys = re.findall(r"(?:19|20)\d\d", nombre)
            fm = re.search(r"Modificado:\s*(\d{1,2})/(\d{1,2})/(\d{4})", t)
            t = re.split(r"\s+Modificado:", t)[0].strip()
            t = re.split(r"\s+A[nñ]o:", t)[0].strip()
            if "/1Dlar/" in h: t = "Dólar · " + t
            elif "/2Euro/" in h: t = "Euro · " + t
            A.append({"_k": f"{fm.group(3)}-{int(fm.group(2)):02d}-{int(fm.group(1)):02d}" if fm else (ys[-1] if ys else ""), "g": sec, "t": (t if len(t) > 3 and not re.match(r"^(descargar|ver|pdf|zip|excel)$", sin(t)) else re.sub(r"[_-]+", " ", nombre.rsplit(".", 1)[0])).strip(),
                      "p": f"{int(fm.group(1)):02d}-{MM[int(fm.group(2)) - 1]}-{fm.group(3)}" if fm else (ys[-1] if ys else ""), "u": B + urllib.parse.quote(h), "x": ext})
    print("Enlaces encontrados:", len(L))
    huella = hashlib.sha1(json.dumps(sorted(L)).encode()).hexdigest()
    if subir:
        open("data/dgii_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat())
        supa.subir_archivo("data/dgii_ult.txt", "estado/dgii_ult.txt")
        ant = open("data/dgii_lista.txt").read().strip() if supa.bajar_archivo("estado/dgii_lista.txt", "data/dgii_lista.txt") else None
        if ant == huella and "--forzar" not in sys.argv:
            print("La lista de archivos de la DGII no cambió."); return
    G = []
    for f in (recaudacion, itbis, alcoholes, hidrocarburos, vehiculos, tcs, tet):
        try:
            r = f(F, L)
            for g in (r if isinstance(r, list) else [r]):
                if g and g["series"]: G.append(anual(g) if g["f"] == "a" else g)
        except Exception as e:
            import traceback; traceback.print_exc(); print("Falló", f.__name__, e)
    for g in G:
        s = g["series"][0]
        print(g["id"], len(g["series"]), "series", s.get("p0") or s["p"][0], len(s["v"]))
    if not G: raise SystemExit("No se pudo leer ninguna serie de la DGII.")
    def fin(s):
        if "p" in s: return s["p"][-1]
        y, m = map(int, s["p0"].split("-")); m += len(s["v"]) - 1
        return f"{y + (m - 1) // 12}-{(m - 1) % 12 + 1:02d}"
    ult = max(fin(s) for g in G if g["id"] == "rec" for s in g["series"][:1]) if any(g["id"] == "rec" for g in G) else None
    A.sort(key=lambda a: (a["g"], a["_k"], a["t"]), reverse=True)
    for a in A: a.pop("_k", None)
    M = {"fuente": "Dirección General de Impuestos Internos (DGII) · Estadísticas", "titulo": "DGII", "ver": VER, "compacto": 1,
         "grupos": G, "archivos": A, "ultimo": ult}
    M["hash"] = hashlib.sha1(json.dumps({"g": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open("data/out/dgii.json", "wb").write(crudo)
    open("data/out/dgii.json.gz", "wb").write(gzip.compress(crudo, 9))
    print("dgii.json", len(crudo) // 1024, "KB ·", len(gzip.compress(crudo, 9)) // 1024, "KB comprimido · biblioteca:", len(A))
    if not subir: return
    ant = open("data/dgii_hash.txt").read().strip() if supa.bajar_archivo("estado/dgii_hash.txt", "data/dgii_hash.txt") else None
    if ant != M["hash"] or "--forzar" in sys.argv:
        supa.subir_archivo("data/out/dgii.json.gz", "dgii.json.gz")
        open("data/dgii_hash.txt", "w").write(M["hash"]); supa.subir_archivo("data/dgii_hash.txt", "estado/dgii_hash.txt")
        print("Subido dgii.json (datos nuevos).")
    else: print("Sin cambios en DGII.")
    open("data/dgii_lista.txt", "w").write(huella); supa.subir_archivo("data/dgii_lista.txt", "estado/dgii_lista.txt")


if __name__ == "__main__":
    main()
