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
import csv, datetime, gzip, hashlib, io, json, os, re, sys, unicodedata
import requests, openpyxl

UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
VER = 2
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


# ------------------------------------------------------------------------------------------- biblioteca
def biblioteca():
    A = []
    try:
        t = S.get("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/", timeout=60).text
        for h in sorted(set(re.findall(r'href=["\']([^"\']+\.pdf)["\']', t, re.I))):
            if h.startswith("/"): h = "https://micm.gob.do" + h
            nm = re.sub(r"[-_]+", " ", h.rsplit("/", 1)[1][:-4]).strip()
            m = re.search(r"(\d{4})/(\d\d)/", h)
            yk = f"{m.group(1)}-{m.group(2)}" if m else ""
            A.append({"g": "Avisos semanales de precios de combustibles", "t": nm, "p": f"{MM[int(yk[5:]) - 1]}-{yk[:4]}" if yk else "",
                      "y": yk[:4], "yk": yk, "u": h, "x": "pdf"})
    except Exception as e: print("Biblioteca (avisos):", e)
    try:
        t = S.get("https://industriasrd.micm.gob.do/", timeout=60).text
        for h in sorted(set(re.findall(r'href="(https?://industriasrd\.micm\.gob\.do/wp-content/uploads/[^"]+\.pdf)"', t))):
            nm = re.sub(r"[-_]+", " ", h.rsplit("/", 1)[1][:-4]).strip()
            m = re.search(r"/(\d{4})/(\d\d)/", h); yk = f"{m.group(1)}-{m.group(2)}" if m else ""
            A.append({"g": "Estudios de la industria", "t": nm, "p": f"{MM[int(yk[5:]) - 1]}-{yk[:4]}" if yk else "", "y": yk[:4], "yk": yk, "u": h, "x": "pdf"})
    except Exception as e: print("Biblioteca (industria):", e)
    return A


def main():
    subir = "--no-subir" not in sys.argv
    R = recursos()
    print("Conjuntos del MICM en datos.gob.do:", ", ".join(sorted(R)))
    G, sem, ult = [], {}, ""
    try:
        g, sem, ult = combustibles(R); G.append(g)
    except Exception as e:
        import traceback; traceback.print_exc(); print("Falló combustibles:", e)
    for f in (alimentos, estaciones):
        try: G += f(R)
        except Exception as e:
            import traceback; traceback.print_exc(); print("Falló", f.__name__, e)
    if not G: raise SystemExit("No se pudo leer ninguna serie del MICM.")
    for g in G: print(g["id"], len(g["series"]), "series ·", g["series"][0]["p"][0] if g["series"] else "", "→", g["series"][0]["p"][-1] if g["series"] else "")
    A = biblioteca(); A.sort(key=lambda a: (a["g"], a["yk"], a["t"]), reverse=True)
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
