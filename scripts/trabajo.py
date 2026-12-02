"""
Robot MERCADO DE TRABAJO de Ámbar: lee la Encuesta Nacional Continua de Fuerza de Trabajo (ENCFT)
del Banco Central (https://www.bancentral.gov.do/a/d/2541-encuesta-continua-encft) y arma
data/out/trabajo.json. Series trimestrales desde 2014: tasas (participación, ocupación, desocupación
SU1–SU4, informalidad), población por condición de actividad, ocupados por rama, categoría y nivel
educativo, por sexo; y tasas anuales por región. Los archivos de la ENFT anterior (2000–2016,
https://www.bancentral.gov.do/a/d/2540-...) se listan en Archivos.
Uso: python scripts/trabajo.py [--no-subir] [--forzar]
"""
import gzip, hashlib, io, json, os, re, sys, time, unicodedata
import pandas as pd, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
OUT = "data/out/trabajo.json"
PAG = ["2541-encuesta-continua-encft", "2540-mercado-de-trabajo-enft-con-poblacion-ajustada-por-zona-y-regiones"]
URL, MOD = {}, {}
ROM = {"i": 1, "ii": 2, "iii": 3, "iv": 4}
VER = 2   # súbelo cuando cambie lo que el robot extrae, para que vuelva a leer aunque el Banco Central no haya publicado nada nuevo


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def num(v):
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def limpio(t):
    t = " ".join(str(t).replace("\n", " ").split())
    t = re.sub(r"\s*\d/\s*$", "", t)
    t = re.sub(r"\s*/\d\s*$", "", t)
    t = re.sub(r"\s+\d/(?=\s|$)", "", t).strip()
    t = t.replace("Agrícultura", "Agricultura")
    m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", t)
    if m: return f"{m.group(1)} a {m.group(2)} años"
    m = re.fullmatch(r"(\d+)\s*y\s*m[aá]s", t)
    return f"{m.group(1)} años y más" if m else t


def bajar(nom):
    u = URL.get(nom)
    if not u: raise RuntimeError(f"no está en la página: {nom}")
    r = requests.get(u, params={"v": time.time_ns()}, headers={**UA, "Cache-Control": "no-cache"}, timeout=120)
    r.raise_for_status()
    MOD[nom] = r.headers.get("last-modified")
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)


def trim(v):
    m = re.match(r"\s*(iv|iii|ii|i)\b", sin(v))
    return ROM[m.group(1)] if m else None


def per(a, q): return f"{a}-{(q - 1) * 3 + 1:02d}"


def serie(n, u, lv, vals, dec=2):
    p = sorted(k for k, v in vals.items() if v is not None)
    if not p: return None
    return {"id": "", "n": n, "u": u, "lv": lv, "p": p, "v": [round(vals[k], dec) for k in p]}


def grupo(gid, n, f, F, meds, defs=None):
    S = [s for s in F if s]
    if not S: raise RuntimeError(f"{gid}: sin series")
    for j, s in enumerate(S): s["id"] = f"{gid}_{j}"
    return {"id": gid, "n": n, "f": f, "series": S, "meds": meds, "dm": "niv", "def": [S[i]["id"] for i in (defs or [0]) if i < len(S)]}


# ---------- hoja ancha: filas = indicadores, columnas = trimestres (00_Indicadores) ----------
def ancha(df):
    """Devuelve {etiqueta: {periodo: valor}} y el orden, para cada bloque con fila de años + fila de trimestres."""
    R, orden = {}, []
    cols = None
    for i in range(df.shape[0]):
        fila = [df.iat[i, c] for c in range(df.shape[1])]
        anos = [num(v) for v in fila[1:]]
        if sum(1 for a in anos if a and 1990 < a < 2100) >= 2 and i + 1 < df.shape[0]:
            cols, a = {}, None
            for c in range(1, df.shape[1]):
                y = num(df.iat[i, c])
                if y and 1990 < y < 2100: a = int(y)
                q = trim(df.iat[i + 1, c])
                if a and q: cols[c] = per(a, q)
            continue
        if not cols or pd.isna(fila[0]): continue
        lab = limpio(fila[0])
        if sin(lab).startswith(("fuente", "nota")) or re.match(r"^\d/", lab): continue
        vals = {p: num(df.iat[i, c]) for c, p in cols.items()}
        if sum(v is not None for v in vals.values()) < 3: continue
        k = lab if lab not in R else lab + " (tasa)"
        R[k] = vals; orden.append(k)
    return R, orden


# ---------- hoja larga: col0 año, col1 trimestre, columnas = categorías ----------
def larga(df, desde=2):
    h = None
    for i in range(min(15, df.shape[0])):
        if sin(df.iat[i, 0]) in ("trimestre", "trimestres", "ano", "anos", "periodo"): h = i; break
    if h is None: raise RuntimeError("no encontré el encabezado")
    nom = {}
    for c in range(desde, df.shape[1]):
        t = next((df.iat[r, c] for r in (h + 1, h) if isinstance(df.iat[r, c], str) and df.iat[r, c].strip()), None)
        if t: nom[c] = "Total" if sin(t) == "total" else limpio(t)
    R = {n: {} for n in nom.values()}
    a = None
    for i in range(h + 1, df.shape[0]):
        y = num(df.iat[i, 0])
        if y and 1990 < y < 2100: a = int(y)
        q = trim(df.iat[i, 1])
        if not (a and q): continue
        for c, n in nom.items():
            v = num(df.iat[i, c])
            if v is not None: R[n][per(a, q)] = v
    return R, list(nom.values())


def sexo_hoja(H, clave):
    for k, v in H.items():
        if clave in sin(k): return v
    return None


def tasas_y_pob():
    H = bajar("00_Indicadores.xlsx")
    T, o = ancha(H["Indicadores"])
    M, _ = ancha(sexo_hoja(H, "masculin")) if sexo_hoja(H, "masculin") is not None else ({}, [])
    Fm, _ = ancha(sexo_hoja(H, "femenin")) if sexo_hoja(H, "femenin") is not None else ({}, [])
    tas = [k for k in o if max(v for v in T[k].values() if v is not None) <= 100]
    lev = [k for k in o if k not in tas]
    nomb = {"Total Global de Participación": "Tasa global de participación", "SU1: Tasa de Desocupación": "Tasa de desocupación (SU1)", "Tasa de Ocupación": "Tasa de ocupación", "Tasa de Inactividad": "Tasa de inactividad",
            "Sector Formal (tasa)": "Ocupados en el sector formal (% de ocupados)", "Sector Informal (tasa)": "Ocupados en el sector informal (% de ocupados)",
            "Ocupación Formal": "Tasa de ocupación formal (% de ocupados)", "Ocupación Informal": "Tasa de informalidad (% de ocupados)"}
    sub = lambda k: 1 if re.match(r"(su[234]|tasa de cesantia|tasa de nuevos|tasa de desocupacion \(abiertos)", sin(k)) else 0
    F = [serie(nomb.get(k, k), "%", sub(k), T[k]) for k in tas]
    for etq, D in (("hombres", M), ("mujeres", Fm)):
        for k in ("SU1: Tasa de Desocupación", "Total Global de Participación", "Tasa de Ocupación", "Ocupación Informal"):
            if k in D: F.append(serie(f"{nomb.get(k, k)} · {etq}", "%", 1, D[k]))
    orden_def = [i for i, s in enumerate([x for x in F if x]) if s["n"] in ("Tasa de desocupación (SU1)", "Tasa global de participación")]
    G1 = grupo("tasas", "Indicadores del mercado de trabajo (trimestral, %)", "q", F, ["niv", "dif"], orden_def or [0])
    hijos = {"Subocupados por horas", "Sector Formal", "Sector Informal", "Servicio Doméstico", "Ocupados Formales", "Ocupados Informales", "Cesantes", "Nuevos",
             "Buscaron y no están disponibles", "No buscaron y están disponibles", "Empleo Formal (con seguridad social)", "Empleo Informal (sin seguridad social)"}
    lv = lambda k: 0 if k in ("Población Total",) else 2 if k in hijos else 1
    F = [serie(k, "personas", lv(k), T[k], 0) for k in lev]
    for etq, D in (("hombres", M), ("mujeres", Fm)):
        for k in ("Ocupados", "Desocupados Abiertos", "Fuerza de Trabajo (PEA)"):
            if k in D: F.append(serie(f"{k} · {etq}", "personas", 1, D[k], 0))
    oc = next((i for i, s in enumerate([x for x in F if x]) if s["n"] == "Ocupados"), 0)
    G2 = grupo("pob", "Población por condición de actividad (trimestral, personas)", "q", F, ["niv", "yoy", "dif"], [oc])
    return [G1, G2]


def apertura(nom, gid, titulo, extra=None):
    H = bajar(nom)
    hs = list(H.items())
    T, o = larga(hs[0][1])
    F = [serie("Total de ocupados" if k == "Total" else k, "personas", 0 if k == "Total" else 1, T[k], 0) for k in o if T[k]]
    for k, df in hs[1:]:
        etq = "hombres" if "masculin" in sin(k) else "mujeres" if "femenin" in sin(k) else None
        if not etq: continue
        D, od = larga(df)
        F += [serie(f"{'Total de ocupados' if x == 'Total' else x} · {etq}", "personas", 2, D[x], 0) for x in od if D[x]]
    return grupo(gid, titulo, "q", F, ["niv", "yoy", "dif"], [1, 2, 3, 4])


def regiones():
    df = bajar("00_Indicadores.xlsx")["Regiones"]
    R, ano, cols = {}, None, None
    for i in range(df.shape[0]):
        a = num(df.iat[i, 0])
        if a and 1990 < a < 2100 and all(pd.isna(df.iat[i, c]) for c in range(1, df.shape[1])): ano = int(a); continue
        if sin(df.iat[i, 0]) == "indicador":
            cols = {c: limpio(df.iat[i, c]).replace("Región ", "").replace(" o Metropolitana", "").replace(" o Cibao", "") for c in range(1, df.shape[1]) if isinstance(df.iat[i, c], str)}
            continue
        if not (ano and cols) or pd.isna(df.iat[i, 0]): continue
        lab = limpio(df.iat[i, 0])
        if sin(lab).startswith(("fuente", "nota")) or re.match(r"^\d/", lab): continue
        lab = {"Total Global de Participación": "Tasa global de participación", "SU1: Tasa de Desocupación": "Tasa de desocupación (SU1)", "Tasa de Ocupación": "Tasa de ocupación", "Tasa de Inactividad": "Tasa de inactividad"}.get(lab, lab)
        for c, rg in cols.items():
            v = num(df.iat[i, c])
            if v is not None: R.setdefault((lab, rg), {})[f"{ano}-01"] = v
    ind = list(dict.fromkeys(k[0] for k in R))
    F = []
    for ix in ind:
        for rg in dict.fromkeys(k[1] for k in R):
            if (ix, rg) in R: F.append(serie(f"{ix} · {rg}", "%", 0 if rg == "Total País" else 1, R[(ix, rg)]))
    G = grupo("reg", "Indicadores por región (anual, %)", "a", F, ["niv", "dif"])
    G["def"] = [s["id"] for s in G["series"] if s["n"].startswith("Tasa de desocupación (SU1)")][:5] or G["def"]
    return G


# ---------- ingresos y horas por deciles (archivos 3_x: un bloque por trimestre, uno debajo de otro) ----------
MESQ = {"enero": 1, "abril": 2, "julio": 3, "octubre": 4}
DIMS = [("rama", "rama de actividad"), ("ocup", "grupo ocupacional"), ("cat", "categoría ocupacional"), ("edad", "tramos de edad"), ("edu", "nivel educativo")]


def deciles(nom):
    df = list(bajar(nom).values())[0]
    I, Hh, D, orden = {}, {}, {}, []
    p, sec = None, None
    for i in range(df.shape[0]):
        a = df.iat[i, 0]
        if pd.isna(a): continue
        t = sin(a)
        m = re.match(r"trimestre:\s*(\w+)\s+(\d{4})", t)
        if m and m.group(1) in MESQ: p = per(int(m.group(2)), MESQ[m.group(1)]); sec = "n"; continue
        if not p: continue
        if t.startswith("ingresos por hora"): sec = "i"; lab = "Total"
        elif t.startswith("horas trabajadas"): sec = "h"; lab = "Total"
        elif t.startswith(("fuente", "nota")) or re.match(r"^\d/", str(a).strip()): continue
        else: lab = "Total" if t == "total" else limpio(a)
        v = num(df.iat[i, 1])
        if v is None: continue
        if lab not in orden: orden.append(lab)
        if sec == "i": I.setdefault(lab, {})[p] = v
        elif sec == "h": Hh.setdefault(lab, {})[p] = v
        if lab == "Total" and sec in ("i", "h"):
            for d in range(1, 11):
                x = num(df.iat[i, 1 + d])
                if x is not None: D.setdefault((sec, d), {})[p] = x
    return I, Hh, D, orden


def ingresos():
    GI, GH, vistos = [], [], {}
    decs = None
    for dim, ndim in DIMS:
        f = next((n for n in URL if re.match(r"3_\d_Deciles_", n) and {"rama": "Rama", "ocup": "Ocupacion", "cat": "Categoria", "edad": "Edad", "edu": "Educacion"}[dim] in n), None)
        if not f: continue
        try: I, Hh, D, orden = deciles(f)
        except Exception as e: print(f, "no se pudo leer:", e); continue
        if decs is None: decs = D
        if not GI:
            GI.append(serie("Ingreso promedio por hora · todos los ocupados", "RD$ por hora", 0, I.get("Total", {})))
            GH.append(serie("Horas trabajadas por semana · todos los ocupados", "horas", 0, Hh.get("Total", {})))
        for lab in orden:
            if lab == "Total": continue
            n = lab if lab not in vistos else f"{lab} ({ndim})"
            vistos[n] = 1
            if lab in I: GI.append(serie(f"{n}", "RD$ por hora", 1, I[lab]))
            if lab in Hh: GH.append(serie(f"{n}", "horas", 1, Hh[lab]))
    G = [grupo("ingh", "Ingreso promedio por hora de los ocupados (trimestral, RD$)", "q", GI, ["niv", "yoy"]),
         grupo("hrs", "Horas trabajadas por semana (trimestral, promedio)", "q", GH, ["niv", "dif"])]
    if decs:
        F = [serie(f"Decil {d} · ingreso promedio por hora", "RD$ por hora", 0, decs[("i", d)]) for d in range(1, 11) if ("i", d) in decs]
        F += [serie(f"Decil {d} · horas trabajadas por semana", "horas", 1, decs[("h", d)]) for d in range(1, 11) if ("h", d) in decs]
        G.append(grupo("decil", "Ingresos y horas por decil de ingreso (trimestral)", "q", F, ["niv", "yoy"], [0, 4, 9]))
    return G


# ---------- sector formal e informal (archivos 2_x: encabezado en dos niveles) ----------
def dos_niveles(df):
    h = next(i for i in range(min(15, df.shape[0])) if sin(df.iat[i, 0]) in ("trimestre", "trimestres"))
    sec, cols = None, {}
    for c in range(2, df.shape[1]):
        a = df.iat[h, c]
        if isinstance(a, str) and a.strip(): sec = "formal" if "formal" in sin(a) and "informal" not in sin(a) else "informal" if "informal" in sin(a) else None
        b = df.iat[h + 1, c]
        if sec and isinstance(b, str) and b.strip(): cols[c] = (sec, "Total" if sin(b) == "total" else limpio(b))
    R, a = {}, None
    for i in range(h + 2, df.shape[0]):
        y = num(df.iat[i, 0])
        if y and 1990 < y < 2100: a = int(y)
        q = trim(df.iat[i, 1])
        if not (a and q): continue
        for c, k in cols.items():
            v = num(df.iat[i, c])
            if v is not None: R.setdefault(k, {})[per(a, q)] = v
    return R, list(dict.fromkeys(k[1] for k in cols.values()))


def formal_informal():
    SH, LV, vistos = [], [], {}
    for dim, ndim in DIMS:
        f = next((n for n in URL if re.match(r"2_\d_Sectores_", n) and {"rama": "Rama", "ocup": "Ocupacion", "cat": "Categoria", "edad": "Edad", "edu": "Educacion"}[dim] in n), None)
        if not f: continue
        try: R, cats = dos_niveles(list(bajar(f).values())[0])
        except Exception as e: print(f, "no se pudo leer:", e); continue
        for c in cats:
            fo, inf = R.get(("formal", c), {}), R.get(("informal", c), {})
            if c == "Total":
                if not SH: SH.append(serie("En el sector informal · todos los ocupados", "%", 0, {p: inf[p] / (fo[p] + inf[p]) * 100 for p in inf if p in fo and fo[p] + inf[p] > 0}))
                continue
            n = c if c not in vistos else f"{c} ({ndim})"
            vistos[n] = 1
            sh = {p: inf[p] / (fo[p] + inf[p]) * 100 for p in inf if p in fo and fo[p] + inf[p] > 0}
            if sh: SH.append(serie(n, "%", 1, sh))
            if dim in ("rama", "cat"):
                LV.append(serie(f"{n} · sector formal", "personas", 0, fo, 0))
                LV.append(serie(f"{n} · sector informal", "personas", 1, inf, 0))
    G = [grupo("sinf", "Ocupados en el sector informal por rama, ocupación, categoría, edad y educación (% de cada grupo)", "q", SH, ["niv", "dif"], [0])]
    if LV: G.append(grupo("sfi", "Ocupados en el sector formal e informal por rama y categoría (trimestral, personas)", "q", LV, ["niv", "yoy", "dif"], [0, 1]))
    return G


def main():
    subir = "--no-subir" not in sys.argv
    A = []
    for slug in PAG:
        try:
            L = lista(slug)
            for x in L: x["g"] = ("ENCFT · " if slug.startswith("2541") else "ENFT 2000–2016 · ") + x["g"]
            A += L
        except Exception as e: print(slug, "no se pudo listar:", e)
    for x in A: URL.setdefault(re.sub(r"%5C|\\", "/", x["u"].split("?")[0]).split("/")[-1], x["u"])
    CLAVE = ["00_Indicadores.xlsx", "1_1_Ocupados_Rama.xlsx"]
    if subir:
        import supa
        prev = {}
        if supa.bajar_archivo("estado/trabajo_mod.json", "data/trabajo_mod.json"):
            try: prev = json.load(open("data/trabajo_mod.json"))
            except Exception: prev = {}
        ahora = {}
        for f in CLAVE:
            try: ahora[f] = requests.head(URL[f], params={"v": time.time_ns()}, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
            except Exception: ahora[f] = None
        if prev and prev.get("_v") == VER and all(ahora.get(f) and ahora[f] == prev.get(f) for f in ahora) and "--forzar" not in sys.argv:
            print("Mercado de trabajo: ningún archivo cambió en el Banco Central."); return
    G = []
    def intenta(k, fn):
        try:
            r = fn(); G.extend(r if isinstance(r, list) else [r])
        except Exception as e: print(f"{k}: no se pudo leer ({e})")
    intenta("tasas", tasas_y_pob)
    intenta("rama", lambda: apertura("1_1_Ocupados_Rama.xlsx", "rama", "Ocupados por rama de actividad (trimestral, personas)"))
    intenta("cat", lambda: apertura("1_3_Ocupados_Categoria.xlsx", "cat", "Ocupados por categoría ocupacional (trimestral, personas)"))
    intenta("edu", lambda: apertura("1_5_Ocupados_Educacion.xlsx", "edu", "Ocupados por nivel educativo (trimestral, personas)"))
    intenta("edad", lambda: apertura("1_4_Ocupados_Edad.xlsx", "edad", "Ocupados por tramos de edad (trimestral, personas)"))
    intenta("ocup", lambda: apertura("1_2_Ocupados_Ocupacion.xlsx", "ocup", "Ocupados por grupo ocupacional (trimestral, personas)"))
    intenta("reg", regiones)
    intenta("ingh", ingresos)
    intenta("sinf", formal_informal)
    for g in G:
        s0 = g["series"][0]
        print(g["id"], g["f"], len(g["series"]), "series", s0["p"][0], "→", s0["p"][-1])
        for s in g["series"][:60]: print("   ", "  " * s["lv"], s["id"], "|", s["n"][:80], "|", s["u"], "|", s["p"][-1], s["v"][-1])
    if not G: raise SystemExit("No se pudo leer ningún archivo del mercado de trabajo.")
    M = {"fuente": "Banco Central de la República Dominicana · Encuesta Nacional Continua de Fuerza de Trabajo (ENCFT)",
         "titulo": "Mercado de trabajo", "grupos": G, "archivos": A}
    M["hash"] = hashlib.sha1(json.dumps({"grupos": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["mod"] = dict(MOD)
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("trabajo.json", len(crudo) // 1024, "KB")
    if not subir: return
    json.dump({**MOD, "_v": VER}, open("data/trabajo_mod.json", "w"))
    supa.subir_archivo("data/trabajo_mod.json", "estado/trabajo_mod.json")
    anterior = None
    if supa.bajar_archivo("estado/trabajo_hash.txt", "data/trabajo_hash.txt"): anterior = open("data/trabajo_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Mercado de trabajo."); return
    supa.subir_archivo(OUT + ".gz", "trabajo.json.gz")
    open("data/trabajo_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/trabajo_hash.txt", "estado/trabajo_hash.txt")
    print("Subido trabajo.json (datos nuevos).")


if __name__ == "__main__":
    main()
