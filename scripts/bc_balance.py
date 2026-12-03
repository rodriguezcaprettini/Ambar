"""
Balance general del Banco Central de la República Dominicana (estados financieros del BCRD).
Fuente: https://www.bancentral.gov.do/a/d/2564-balance-general
Cada año es un PDF de una página con una columna por mes (valores en RD$). Se lee con pdfplumber.
Los años cerrados se guardan en un caché (estado/bcbal.json.gz) y solo se vuelve a bajar el año en curso.
Lo usa monetario.py, que lo publica dentro de monetario.json (MACRO · Sector monetario y financiero).
"""
import gzip, io, json, os, re, unicodedata, datetime
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
PAG = "2564-balance-general"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
NUM = re.compile(r"^\(?-?[\d,]+\.\d+\)?$")
SUBT = {"activos internacionales": "Total activos internacionales", "activos internos": "Total activos internos",
        "emision monetaria": "Total emisión monetaria"}


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def canon(n):
    t = sin(n).replace("o r o", "oro")
    t = re.sub(r"[-–(]\s*neto\)?|\bneto\b|\bsubsidiaria\b|\(neto\)", " ", t)
    t = re.sub(r"\bestados unidos\b", "eua", t).replace("fondo en administracion", "fondos en administracion")
    t = t.replace("cuenta por recibir", "cuentas por recibir").replace("propiedad, planta y equipos", "propiedad, mobiliario y equipos")
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    # el BCRD cambió algunos nombres con los años: una sola serie por concepto
    for pat, k in ((r"^billetes y monedas.*circulacion$", "billetes y monedas en circulacion"),
                   (r"^aportes en (oro o )?divisas en instituciones internacionales$", "aportes en divisas en instituciones internacionales"),
                   (r"^resultado .*(anterior|anteriores|contable \d{4})$", "resultado del ejercicio ano anterior"),
                   (r"^resultado (operacional )?del (ejercicio|periodo actual)$|^resultado del periodo actual$", "resultado del ejercicio"),
                   (r"^cuentas de orden( y contingentes)?$", "cuentas de orden y contingentes"),
                   (r"^depositos a la vista y para encaje legal en moneda nacion", "depositos a la vista y para encaje legal en moneda nacional")):
        if re.search(pat, t): return k
    return t


def valor(tok):
    if tok in ("-", "–"): return 0.0
    neg = tok.startswith("(") or tok.startswith("-")
    x = float(tok.strip("()").replace(",", "").lstrip("-"))
    return -x if neg else x


def leer_pdf(data, anio):
    import pdfplumber
    filas = []  # (clave, nombre, nivel, {periodo: MM DOP})
    with pdfplumber.open(io.BytesIO(data)) as P:
        txt = "\n".join((pg.extract_text() or "") for pg in P.pages)
    meses = None
    top = None
    for ln in txt.splitlines():
        s = sin(ln)
        if meses is None:
            if os.environ.get("BCB_DEBUG") and anio in ("2003", "2018") : print("ENC", anio, ln[:140])
            ms = [m for m in s.split() if m in MESES]
            if len(ms) >= 1 and s.split()[0] in MESES: meses = [MESES.index(m) + 1 for m in ms]
            continue
        # números partidos por un espacio en el PDF («2 7,000.00» es 27,000.00)
        ln = re.sub(r"(?<![.\d])(\d) (\d[\d,]*\.\d\d)\b", r"\1\2", ln)
        tok = ln.split()
        k = 0
        while k < len(tok) and k < len(meses) and (NUM.match(tok[-1 - k]) or tok[-1 - k] in ("-", "–")): k += 1
        if k < len(meses):
            if os.environ.get("BCB_DEBUG") and re.search(r"\d,\d\d\d", ln): print("SALTA", anio, k, len(meses), ln[:140])
            h = s.rstrip(":").strip()
            if ln.strip().endswith(":") and ln.strip()[:-1].isupper() and h in SUBT: top = h
            continue
        nums, lab = tok[len(tok) - len(meses):], " ".join(tok[:len(tok) - len(meses)]).strip()
        if not lab:
            if not top: continue
            lab, nv = SUBT[top], 0
        else:
            nv = 0 if lab.isupper() else 1
            if lab.isupper(): lab = lab[:1] + lab[1:].lower()
            lab = re.sub(r"\bO r o\b", "Oro", lab)
        v = {}
        for m, t in zip(meses, nums):
            try: v[f"{anio}-{m:02d}"] = round(valor(t) / 1e6, 2)
            except ValueError: pass
        if not any(v.values()): continue
        filas.append((canon(lab), lab, nv, v))
    return filas


def balance(cache_path=None, subir=False):
    """Devuelve (grupo, archivos). cache_path: archivo local del caché; subir: sube el caché a Supabase."""
    from bcrd_archivos import lista
    A = lista(PAG)
    for a in A:
        a["g"] = "Balance general del Banco Central"
        if not a.get("p"): a["t"] = a["t"]
    C = {}
    if subir:
        import supa
        if supa.bajar_archivo("estado/bcbal.json.gz", "data/bcbal.json.gz"):
            try: C = json.loads(gzip.decompress(open("data/bcbal.json.gz", "rb").read()))
            except Exception: C = {}
    hoy = datetime.date.today().year
    docs = {}
    for a in A:
        m = re.search(r"balance_general((?:19|20)\d\d)?\.pdf", a["u"].split("?")[0], re.I)
        if m: docs[m.group(1) or "ultimo"] = a["u"]
    for y, u in sorted(docs.items()):
        if y != "ultimo" and y in C and int(y) < hoy - 0: continue
        try:
            r = requests.get(u, headers=UA, timeout=120); r.raise_for_status()
            if y == "ultimo":
                t = re.search(r"ENERO\s*-\s*\w+\s+((?:19|20)\d\d)", r.content.decode("latin-1", "ignore"))
            anio = y if y != "ultimo" else None
            if anio is None:
                import pdfplumber
                with pdfplumber.open(io.BytesIO(r.content)) as P:
                    mm = re.search(r"((?:19|20)\d\d)", P.pages[0].extract_text() or "")
                anio = mm.group(1) if mm else str(hoy)
            F = leer_pdf(r.content, anio)
            if F: C[anio] = F
            print(f"Balance BCRD {anio}: {len(F)} filas")
        except Exception as e:
            print("Balance BCRD", y, "no se pudo leer:", e)
    if subir and C:
        os.makedirs("data", exist_ok=True)
        open("data/bcbal.json.gz", "wb").write(gzip.compress(json.dumps(C, ensure_ascii=False).encode(), 9))
        supa.subir_archivo("data/bcbal.json.gz", "estado/bcbal.json.gz")
    if not C: return None, A
    # orden y nombres del año más reciente; series con toda la historia por clave canónica
    ult = max(C)
    orden, nom, niv, D = [], {}, {}, {}
    for y in sorted(C):
        for k, n, lv, v in C[y]:
            D.setdefault(k, {}).update(v); nom[k] = n; niv[k] = lv
            if k not in orden: orden.append(k)
    pos = {k: i for i, (k, *_r) in enumerate(C[ult])}
    o0 = {k: i for i, k in enumerate(orden)}
    orden.sort(key=lambda k: (pos.get(k, 10 ** 6), o0[k]))
    S = []
    for j, k in enumerate(orden):
        P = sorted(D[k])
        S.append({"id": f"bcbal_{re.sub(r'[^a-z0-9]+', '_', k)[:34]}", "n": nom[k], "u": "MM DOP", "lv": niv[k], "p": P, "v": [D[k][p] for p in P]})
    tot = next((s["id"] for s in S if canon(s["n"]) == "total activo"), S[0]["id"])
    g = {"id": "bcbal", "n": "Balance general del Banco Central (MM DOP)", "f": "m", "series": S, "meds": ["niv", "yoy", "pop"], "dm": "niv", "def": [tot]}
    return g, A
