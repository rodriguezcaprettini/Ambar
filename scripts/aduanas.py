"""
Robot ADUANAS de Ámbar: lee las estadísticas de la Dirección General de Aduanas (DGA),
https://www.aduanas.gob.do/estadisticas/series-de-tiempo/ , y arma dos archivos:

  data/out/aduanas.json      series principales (régimen, capítulo, colecturía, destino económico,
                             acuerdos comerciales, balanza comercial y recaudación) + la biblioteca de
                             informes, boletines y estudios.
  data/out/aduanas_det.json  detalle (país de origen/destino, acuerdos por capítulo y por país,
                             destino económico por capítulo). La terminal lo baja solo cuando hace falta.

La página de la DGA se arma con el buscador de documentos de su sitio (Umbraco):
  /umbraco/api/searcher/getpageofdocuments?id=3442  → series de tiempo (Excel)
  /umbraco/api/searcher/getpageofdocuments?id=3443  → informes y boletines (PDF)
  /estadisticas/estudios/                           → estudios (PDF, en el HTML)

Los Excel traen valores FOB en dólares (aunque el título dice «millones») y la recaudación en pesos;
aquí se pasan a millones (MM USD y MM DOP).

Uso: python scripts/aduanas.py [--no-subir] [--forzar] [--local DIR]
"""
import datetime, gzip, hashlib, html, io, json, os, re, sys, unicodedata
import requests, openpyxl

B = "https://www.aduanas.gob.do"
UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
VER = 1
MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}



def periodo_de(nombre):
    """Periodo que cubre un archivo según su nombre: («ENE-2019», «2019-01») o («2019», «2019»)."""
    t = sin(urllib.parse.unquote(nombre))
    ys = re.findall(r"(?:19|20)\d\d", t)
    if not ys: return "", ""
    y = ys[-1]
    ms = [MESES[w] for w in re.findall("|".join(sorted(MESES, key=len, reverse=True)), t)]
    if ms: return f"{MM[ms[-1] - 1]}-{y}", f"{y}-{ms[-1]:02d}"
    return y, y

def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def limpio(s):
    s = str(s or "").replace("_x000D_", " ").replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s).strip().lstrip("-").strip()
    return s.rstrip(".").strip()


def titulo(s):
    """MAYÚSCULAS → Tipo título (las siglas cortas se quedan)."""
    if s != s.upper(): return s
    P = []
    for w in s.lower().split(" "):
        P.append(w.upper() if w in ("zf", "eeuu", "ee.uu.", "rd") else w if w in ("de", "del", "la", "las", "los", "y", "e", "en", "por", "a") and P else w[:1].upper() + w[1:])
    return " ".join(P)


def num(v):
    if v is None or isinstance(v, str) and not v.strip(): return None
    try: return float(v)
    except (TypeError, ValueError): return None


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")[:28]


# ---------------------------------------------------------------------------------- lectura de Excel
def leer_excel(datos):
    """Devuelve (filas, periodos): filas = [(claves..., [valores por periodo])]."""
    ws = openpyxl.load_workbook(io.BytesIO(datos), read_only=True, data_only=True).worksheets[0]
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    fin = None
    for r in R[:6]:
        for c in r:
            m = re.search(r"-\s*([a-z]+)\s+((?:19|20)\d\d)", sin(c))
            if m and m.group(1) in MESES: fin = f"{m.group(2)}-{MESES[m.group(1)]:02d}"
    hm = next(i for i, r in enumerate(R) if sum(sin(c) in MESES for c in r) >= 6)
    hy = next(i for i in range(hm - 1, -1, -1) if any(isinstance(c, (int, float)) and 1990 < c < 2100 for c in R[i]))
    cols, y = [], None
    for j, c in enumerate(R[hm]):
        yy = R[hy][j] if j < len(R[hy]) else None
        if isinstance(yy, (int, float)) and 1990 < yy < 2100: y = int(yy)
        if sin(c) in MESES and y:
            p = f"{y}-{MESES[sin(c)]:02d}"
            if not fin or p <= fin: cols.append((j, p))
    k = min(j for j, _ in cols)
    k = max(1, k)
    filas, prev = [], [None] * k
    for r in R[hm + 1:]:
        r = r + [None] * (max(j for j, _ in cols) + 1 - len(r))
        cl = [r[i] for i in range(k)]
        t0 = sin(next((c for c in cl if c not in (None, "")), ""))
        if re.match(r"^(datos estad|data prelim|fuente|\*|nota)", t0): break
        v = [num(r[j]) for j, _ in cols]
        if all(x is None for x in v): continue
        # las celdas combinadas vienen vacías: se rellenan con la fila de arriba
        cl = [limpio(c) if c not in (None, "") else None for c in cl]
        for i in range(k):
            if cl[i] is None and i < k - 1: cl[i] = prev[i]
        prev = cl[:]
        filas.append((cl, v))
    return filas, [p for _, p in cols]


# ---------------------------------------------------------------------------------- construcción
def serie(sid, n, u, lv, P, v, div, dec):
    v = [None if x is None else round(x / div, dec) for x in v]
    while v and v[-1] is None: v.pop()
    i = 0
    while i < len(v) and v[i] is None: i += 1
    return {"id": sid[:60], "n": n, "u": u, "lv": lv, "p0": P[i] if i < len(P) else P[0], "v": v[i:]}


def suma(L):
    return [None if all(x is None for x in col) else sum(x or 0 for x in col) for col in zip(*L)]


def grupo(gid, n, S, df=None, busca=False):
    S = [s for s in S if s["v"]]
    g = {"id": gid, "n": n, "f": "m", "series": S, "meds": ["niv", "yoy", "pop", "ytd", "s12"], "dm": "niv",
         "def": df or [S[0]["id"]] if S else []}
    if busca or len(S) > 40: g["busca"] = 1
    return g


def plano(pre, nom, filas, P, total=None, siglas=False):
    """Una sola dimensión (régimen, acuerdo): una serie por fila; la fila «Total» va primero."""
    S, tot = [], None
    for cl, v in filas:
        n = (cl[-1] or "") if siglas else titulo(cl[-1] or "")
        if not n: continue
        if sin(n).startswith("total"): tot = v; continue
        S.append(serie(f"{pre}_{slug(n)}", n, "MM USD", 1, P, v, 1e6, 3))
    t = tot or suma([v for _, v in filas if not sin(_[-1] or "").startswith("total")])
    S.insert(0, serie(f"{pre}_tot", total or "Total", "MM USD", 0, P, t, 1e6, 3))
    return S


def capitulos(pre, filas, P):
    S = []
    for cl, v in filas:
        cod, d = (cl + [None])[:2]
        if not d or sin(cod).startswith("total"): continue
        S.append(serie(f"{pre}_{slug(cod)}", f"{cod} · {d}", "MM USD", 1, P, v, 1e6, 3))
    S.insert(0, serie(f"{pre}_tot", "Total de capítulos", "MM USD", 0, P, suma([v for _, v in filas if not sin(_[0] or "").startswith("total")]), 1e6, 3))
    return S


def dos_niveles(pre, filas, P, a=0, b=1, solo_total=False):
    """Primer nivel = total por la dimensión A (suma o fila «Total A»), segundo nivel = detalle B."""
    orden, H, T = [], {}, {}
    for cl, v in filas:
        A, Bn = cl[a], cl[b]
        if not A: continue
        m = re.match(r"(?i)^total\s+(.+)$", A)
        if m: T[sin(m.group(1))] = v; continue
        if not Bn: continue
        if A not in H: H[A] = []; orden.append(A)
        H[A].append((Bn, v))
    S = []
    for A in orden:
        t = T.get(sin(A)) or suma([v for _, v in H[A]])
        S.append(serie(f"{pre}_{slug(A)}", titulo(A), "MM USD", 0, P, t, 1e6, 3))
        if solo_total: continue
        for Bn, v in H[A]:
            S.append(serie(f"{pre}_{slug(A)[:12]}_{slug(Bn)}", titulo(Bn), "MM USD", 1, P, v, 1e6, 3))
    return S


def paises(pre, filas, P):
    """Régimen · región · país → se suman los regímenes: región (nivel 0) y país (nivel 1)."""
    reg, pais, orden = {}, {}, []
    for cl, v in filas:
        _, r, p = (cl + [None, None])[:3]
        if not r or not p or sin(r).startswith("total") or sin(p).startswith("total"): continue
        if r not in reg: reg[r] = []; orden.append(r)
        reg[r].append(v)
        pais.setdefault((r, p), []).append(v)
    S = [serie(f"{pre}_tot", "Total mundial", "MM USD", 0, P, suma([suma(x) for x in reg.values()]), 1e6, 3)]
    for r in sorted(orden, key=sin):
        S.append(serie(f"{pre}_{slug(r)}", titulo(r), "MM USD", 0, P, suma(reg[r]), 1e6, 3))
        for (rr, p) in sorted([k for k in pais if k[0] == r], key=lambda k: sin(k[1])):
            S.append(serie(f"{pre}_{slug(r)[:10]}_{slug(p)}", titulo(p), "MM USD", 1, P, suma(pais[(rr, p)]), 1e6, 3))
    return S


def recaudacion(filas, P):
    S = []
    for cl, v in filas:
        crudo = str(cl[0] or "")
        n = limpio(crudo)
        if not n: continue
        hijo = bool(re.match(r"^\s*-", str(crudo))) or n != n.upper()
        n2 = titulo(n) if not hijo else n
        S.append(serie(f"rec_{slug(n)}", n2 if sin(n) != "total" else "Total recaudado", "MM DOP", 1 if hijo else 0, P, v, 1e6, 2))
    tot = [s for s in S if s["id"] == "rec_total"]
    S = tot + [s for s in S if s["id"] != "rec_total"]
    seen, U = set(), []
    for s in S:
        if s["id"] in seen: s["id"] = s["id"] + "_2"
        seen.add(s["id"]); U.append(s)
    return U


def restar(a, b, P):
    """Balanza = exportaciones − importaciones, alineando por periodo."""
    def mapa(s):
        y, m = map(int, s["p0"].split("-")); D = {}
        for x in s["v"]:
            D[f"{y}-{m:02d}"] = x; m += 1
            if m > 12: m = 1; y += 1
        return D
    A, Bm = mapa(a), mapa(b)
    return [None if A.get(p) is None or Bm.get(p) is None else round(A[p] - Bm[p], 3) for p in P]


# ---------------------------------------------------------------------------------- descarga
def api(pid):
    r = requests.get(B + "/umbraco/api/searcher/getpageofdocuments", headers=UA, timeout=90,
                     params={"id": pid, "year": "", "month": "", "category": "", "name": ""})
    r.raise_for_status()
    return r.json()


def fecha_doc(d):
    t = (d.get("documentDateTime") or "")[:10]
    return t if re.match(r"\d{4}-\d{2}-\d{2}", t) else ""


def estudios(local=None):
    if local: s = open(os.path.join(local, "estudios.html"), encoding="utf-8").read()
    else:
        r = requests.get(B + "/estadisticas/estudios/", headers=UA, timeout=90)
        r.raise_for_status(); s = r.text
    A = []
    for m in re.finditer(r'href="(/media/[^"]+\.pdf)"', s, re.I):
        txt = html.unescape(re.sub(r"<[^>]+>|\s+", " ", s[max(0, m.start() - 700):m.start()]))
        f = re.search(r"(\w+, \d{1,2} de \w+ de \d{4}) / Archivo PDF", txt)
        antes = txt[:f.start()] if f else txt
        tt = re.split(r"\s{2,}", antes.strip())
        t = (tt[-1] if tt else "").strip() or m.group(1).split("/")[-1]
        A.append({"g": "Estudios", "t": t[:1].upper() + t[1:].lower() if t.isupper() else t, "p": _iso(f.group(1)) if f else "", "u": B + m.group(1), "x": "pdf"})
    return A


def _iso(t):
    m = re.search(r"(\d{1,2}) de (\w+) de (\d{4})", sin(t))
    return f"{m.group(3)}-{MESES.get(m.group(2), 1):02d}-{int(m.group(1)):02d}" if m else ""


def ult_h(supa):
    """Huella de la lista de documentos de la corrida que sí procesó los Excel."""
    if supa.bajar_archivo("estado/aduanas_lista.txt", "data/adu_lista.txt"):
        return open("data/adu_lista.txt").read().strip()
    return None


def main():
    subir = "--no-subir" not in sys.argv
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
    # El robot MACRO corre cada 15 minutos: Aduanas publica una vez al mes, así que se revisa como
    # mucho cada 3 horas y solo se bajan los Excel si cambió la lista de documentos.
    if subir and not local and "--forzar" not in sys.argv:
        ult = None
        if supa.bajar_archivo("estado/aduanas_ult.txt", "data/adu_ult.txt"):
            ult = open("data/adu_ult.txt").read().strip()
        ahora_ = datetime.datetime.now(datetime.timezone.utc)
        if ult and (ahora_ - datetime.datetime.fromisoformat(ult.split("|")[0])).total_seconds() < 3 * 3600:
            print("Aduanas revisado hace menos de 3 horas."); return
    if local:
        D = json.load(open(os.path.join(local, "adu.json")))
        series_docs, info_docs = D["doc3442"], D["doc3443"]
    else:
        series_docs, info_docs = api(3442), api(3443)
    huella = hashlib.sha1(json.dumps([[d["documentFile"], d.get("documentDateTime")] for c in series_docs + info_docs for d in c["documents"]]).encode()).hexdigest()
    if subir and not local:
        open("data/adu_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat() + "|" + huella)
        supa.subir_archivo("data/adu_ult.txt", "estado/aduanas_ult.txt")
        if "--forzar" not in sys.argv and ult_h(supa) == huella:
            print("La lista de documentos de Aduanas no cambió."); return
    docs = {}
    for c in series_docs:
        for d in c["documents"]:
            n = sin(d["documentName"])
            docs.setdefault(c["categoryName"], []).append(d)
    def baja(cat, patron):
        L = [d for d in docs.get(cat, []) if re.search(patron, sin(d["documentName"]))]
        L.sort(key=lambda d: (d.get("documentDateTime") or "", d["documentFile"]), reverse=True)
        if not L: print("No se encontró", cat, patron); return None, None
        d = L[0]
        if local:
            ruta = os.path.join(local, os.path.basename(d["documentFile"]))
            if os.path.exists(ruta): return leer_excel(open(ruta, "rb").read()), d
        r = requests.get(B + d["documentFile"], headers=UA, timeout=180); r.raise_for_status()
        return leer_excel(r.content), d

    G, GD, usados = [], [], []
    def toma(cat, pat):
        (x, d) = baja(cat, pat)
        if d: usados.append(d)
        return x if x else (None, None)

    for tipo, cat, nom in (("imp", "Importaciones", "Importaciones"), ("exp", "Exportaciones", "Exportaciones")):
        f, P = toma(cat, r"por regimen")
        if f:
            G.append(grupo(f"{tipo}_reg", f"{nom} por régimen (MM USD FOB)", plano(f"{tipo}_reg", nom, f, P, f"Total de {nom.lower()}")))
        f, P = toma(cat, r"por capitulo") if tipo == "exp" else toma(cat, r"^importaciones por capitulo")
        if f: G.append(grupo(f"{tipo}_cap", f"{nom} por capítulo arancelario (MM USD FOB)", capitulos(f"{tipo}_cap", f, P), busca=True))
        f, P = toma(cat, r"colecturia")
        if f: G.append(grupo(f"{tipo}_col", f"{nom} por régimen y colecturía (MM USD FOB)", dos_niveles(f"{tipo}_col", f, P), busca=True))
        f, P = toma(cat, r"destino economico")
        if f:
            G.append(grupo(f"{tipo}_de", f"{nom} por destino económico (MM USD FOB)", dos_niveles(f"{tipo}_de", f, P, solo_total=True)))
            GD.append(grupo(f"{tipo}_dec", f"{nom} por destino económico y capítulo (MM USD FOB)", dos_niveles(f"{tipo}_dec", f, P), busca=True))
        f, P = toma(cat, r"pais")  if tipo == "exp" else toma(cat, r"pais de origen")
        if f: GD.append(grupo(f"{tipo}_pais", f"{nom} por región y país {'de destino' if tipo == 'exp' else 'de origen'} (MM USD FOB)", paises(f"{tipo}_pais", f, P), busca=True))
    f, P = toma("Importaciones", r"^importaciones por acuerdos comerciales enero")
    if f: G.append(grupo("imp_acu", "Importaciones por acuerdo comercial (MM USD FOB)", plano("imp_acu", "Importaciones", f, P, "Total con acuerdos comerciales", siglas=True)))
    f, P = toma("Importaciones", r"acuerdos comerciales por capitulo")
    if f: GD.append(grupo("imp_acuc", "Importaciones por acuerdo comercial y capítulo (MM USD FOB)", dos_niveles("imp_acuc", f, P, a=0, b=2), busca=True))
    f, P = toma("Importaciones", r"acuerdos comerciales por pais")
    if f: GD.append(grupo("imp_acup", "Importaciones por acuerdo comercial y país de origen (MM USD FOB)", dos_niveles("imp_acup", f, P), busca=True))
    f, P = toma("Recaudaciones", r"recaudaciones mensuales")
    if f: G.append(grupo("rec", "Recaudación de la DGA por impuesto (MM DOP)", recaudacion(f, P), df=["rec_total"]))

    # Balanza comercial a partir de los totales por régimen
    GG = {g["id"]: g for g in G}
    if "imp_reg" in GG and "exp_reg" in GG:
        e, i = GG["exp_reg"]["series"][0], GG["imp_reg"]["series"][0]
        y, m = map(int, min(e["p0"], i["p0"]).split("-")); P = []
        fin = max(e["p0"], i["p0"])
        n = max(len(e["v"]), len(i["v"])) + 24
        for _ in range(n):
            P.append(f"{y}-{m:02d}"); m += 1
            if m > 12: m = 1; y += 1
        s = restar(e, i, P)
        S = [dict(e, id="bal_exp", n="Exportaciones", lv=1), dict(i, id="bal_imp", n="Importaciones", lv=1),
             serie("bal_saldo", "Balanza comercial (exportaciones − importaciones)", "MM USD", 0, P, s, 1, 3)]
        G.insert(0, grupo("bal", "Balanza comercial de bienes según Aduanas (MM USD FOB)", [S[2], S[0], S[1]], df=["bal_exp", "bal_imp"]))

    for g in G + GD:
        u = g["series"][0] if g["series"] else None
        print(g["id"], len(g["series"]), "series", u and u["p0"], u and len(u["v"]))

    # Biblioteca: series de tiempo (Excel), informes y boletines (PDF), estudios (PDF)
    A = []
    for c in series_docs:
        for d in c["documents"]:
            A.append({"g": "Series de tiempo · " + c["categoryName"], "t": d["documentName"], "p": fecha_doc(d), "u": B + d["documentFile"], "x": "xlsx", **dict(zip(("y", "yk"), periodo_de(d["documentName"])))})
    for c in info_docs:
        for d in c["documents"]:
            f = d.get("documentFile") or (d.get("documentExternalLink") if (d.get("documentExternalLink") or "#") != "#" else None)
            if not f: continue
            A.append({"g": c["categoryName"], "t": d["documentName"], "p": fecha_doc(d), "u": f if f.startswith("http") else B + f, **dict(zip(("y", "yk"), periodo_de(d["documentName"]))), "x": (f.rsplit(".", 1)[-1] or "pdf").lower()[:4]})
    try:
        for e in estudios(local): A.append(e)
    except Exception as e:
        print("Estudios: no se pudo leer la página", e)
    A.sort(key=lambda a: (a["g"], a["p"]), reverse=True)
    MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
    for a in A:
        if re.match(r"\d{4}-\d{2}-\d{2}$", a["p"]): a["p"] = f"{a['p'][8:10]}-{MM[int(a['p'][5:7]) - 1]}-{a['p'][:4]}"
    print("Biblioteca:", len(A), "documentos")
    ahora = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    ult = max((s["p0"][:4] and _fin(s) for g in G for s in g["series"] if s["v"]), default=None)
    M = {"fuente": "Dirección General de Aduanas (DGA) · Estadísticas", "titulo": "Aduanas", "ver": VER, "compacto": 1,
         "grupos": G, "archivos": A, "ultimo": ult, "notas": [d["documentName"] for d in usados]}
    MD = {"fuente": M["fuente"], "titulo": "Aduanas · detalle", "ver": VER, "compacto": 1, "grupos": GD, "archivos": [], "ultimo": ult}
    os.makedirs("data/out", exist_ok=True)
    subidos = []
    for nombre, X in (("aduanas.json", M), ("aduanas_det.json", MD)):
        X["hash"] = hashlib.sha1(json.dumps({"g": X["grupos"], "a": X["archivos"]}, sort_keys=True).encode()).hexdigest()
        X["actualizado"] = ahora
        crudo = json.dumps(X, ensure_ascii=False, separators=(",", ":")).encode()
        open("data/out/" + nombre, "wb").write(crudo)
        open("data/out/" + nombre + ".gz", "wb").write(gzip.compress(crudo, 9))
        print(nombre, len(crudo) // 1024, "KB ·", len(gzip.compress(crudo, 9)) // 1024, "KB comprimido")
        if not subir: continue
        ant = None
        if supa.bajar_archivo(f"estado/{nombre}.hash", "data/adu_hash.txt"):
            ant = open("data/adu_hash.txt").read().strip()
        if ant == X["hash"] and "--forzar" not in sys.argv:
            print("Sin cambios en", nombre); continue
        supa.subir_archivo("data/out/" + nombre + ".gz", nombre + ".gz")
        open("data/adu_hash.txt", "w").write(X["hash"])
        supa.subir_archivo("data/adu_hash.txt", f"estado/{nombre}.hash")
        subidos.append(nombre)
    print("Subidos:", subidos or "nada")
    if subir and not local:
        open("data/adu_lista.txt", "w").write(huella)
        supa.subir_archivo("data/adu_lista.txt", "estado/aduanas_lista.txt")


def _fin(s):
    y, m = map(int, s["p0"].split("-")); m += len(s["v"]) - 1
    y += (m - 1) // 12; m = (m - 1) % 12 + 1
    return f"{y}-{m:02d}"


if __name__ == "__main__":
    main()
