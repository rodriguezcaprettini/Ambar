"""
Robot SECTOR TURISMO de Ámbar: lee la página del Banco Central
(https://www.bancentral.gov.do/a/d/2537-sector-turismo) y arma data/out/turismo.json.
Series: llegada de pasajeros vía aérea (residentes y no residentes, dominicanos y extranjeros),
llegadas de no residentes por aeropuerto y por país de residencia, cruceros por puerto,
gasto diario y estadía promedio, habitaciones, ocupación hotelera, ingresos por turismo y empleos.
Uso: python scripts/turismo.py [--no-subir] [--forzar]
"""
import gzip, hashlib, io, json, os, re, sys, time, unicodedata
import pandas as pd, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
OUT = "data/out/turismo.json"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MES3 = {m[:3]: i + 1 for i, m in enumerate(MESES)}
MES3["set"] = 9
URL, MOD = {}, {}
AN0 = 2012   # primer año que se baja de los archivos anuales (aeropuertos, residencia, cruceros)


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def num(v):
    if isinstance(v, str):
        v = v.strip().replace(",", "")
        if v in ("", "-", "n.d.", "nd", "…", "--"): return None
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def nombre(t):
    t = " ".join(str(t).replace("\xa0", " ").split()).strip(" -:*")
    t = re.sub(r"\s*\d/\s*$", "", t).strip()
    if t.isupper():
        t = t.title().replace("America", "América").replace(" De ", " de ").replace(" Del ", " del ").replace(" Y ", " y ").replace(" La ", " La ")
    return t


def bajar(nom):
    u = URL.get(nom)
    if not u: raise RuntimeError(f"no está en la página: {nom}")
    r = requests.get(u, params={"v": time.time_ns()}, headers={**UA, "Cache-Control": "no-cache"}, timeout=120)
    r.raise_for_status()
    MOD[nom] = r.headers.get("last-modified")
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)


def serie(sid, n, u, lv, vals, dec=0):
    p = sorted(k for k, v in vals.items() if v is not None)
    if not p: return None
    return {"id": sid, "n": n, "u": u, "lv": lv, "p": p, "v": [round(vals[k], dec) if dec else round(vals[k]) for k in p]}


def grupo(gid, n, f, F, meds, dm="niv", defs=None):
    S = [s for s in F if s]
    for j, s in enumerate(S): s["id"] = f"{gid}_{j}"
    return {"id": gid, "n": n, "f": f, "series": S, "meds": meds, "dm": dm, "def": defs or [S[0]["id"]]}


# ---------- llegadas mensuales 1978/1993 – hoy (lleg_total.xls) ----------
def mensual_hoja(df, col):
    out, ano = {}, None
    for i in range(df.shape[0]):
        a = str(df.iat[i, 0]).strip().replace(".0", "")
        if re.fullmatch(r"(19|20)\d\d\*?", a): ano = int(a[:4]); continue
        m = MES3.get(sin(a)[:3]) if ano and sin(a)[:3] in MES3 and len(sin(a)) >= 4 else None
        if m:
            v = num(df.iat[i, col])
            if v is not None: out[f"{ano}-{m:02d}"] = v
    return out


def llegadas():
    H = bajar("lleg_total.xls")
    hs = {sin(k): v for k, v in H.items()}
    nr = next(v for k, v in hs.items() if k.startswith("no residentes"))
    re_ = next(v for k, v in hs.items() if k.startswith("residentes"))
    tot = next(v for k, v in hs.items() if k.startswith("llegada total"))
    F = [serie("", "Llegada total de pasajeros vía aérea", "pasajeros", 0, mensual_hoja(tot, 1)),
         serie("", "No residentes", "pasajeros", 1, mensual_hoja(nr, 1)),
         serie("", "Extranjeros no residentes", "pasajeros", 2, mensual_hoja(nr, 13)),
         serie("", "Dominicanos no residentes", "pasajeros", 2, mensual_hoja(nr, 7)),
         serie("", "Residentes", "pasajeros", 1, mensual_hoja(re_, 1)),
         serie("", "Dominicanos residentes", "pasajeros", 2, mensual_hoja(re_, 7)),
         serie("", "Extranjeros residentes", "pasajeros", 2, mensual_hoja(re_, 13))]
    return grupo("lleg", "Llegada de pasajeros vía aérea (mensual)", "m", F, ["niv", "yoy", "ytd", "s12"], defs=None)


# ---------- archivos anuales con meses en columnas ----------
def anuales(prefijo):
    """Devuelve {año: hoja} de los archivos <prefijo>_AAAA.xls desde AN0."""
    R = {}
    for nom in URL:
        m = re.fullmatch(prefijo + r"_((19|20)\d\d)\.xlsx?", nom)
        if m and int(m.group(1)) >= AN0:
            try: R[int(m.group(1))] = list(bajar(nom).values())[0]
            except Exception as e: print(nom, "no se pudo leer:", e)
    return R


def cols_mes(df, hasta=12):
    for i in range(min(12, df.shape[0])):
        C = {c: MES3.get(sin(df.iat[i, c]).strip(".")[:3]) for c in range(df.shape[1])}
        C = {c: m for c, m in C.items() if m}
        if len(C) >= hasta: return i, C
    raise RuntimeError("no encontré la fila de meses")


def col_lab(df):
    """Columna de las etiquetas (en los archivos viejos es la segunda)."""
    for c in range(min(3, df.shape[1])):
        if any(sin(v).startswith("total") for v in df.iloc[:15, c] if isinstance(v, str)): return c
    return 0


def aeropuertos():
    A = anuales("lleg_total")
    if not A: raise RuntimeError("sin archivos por aeropuerto")
    T, NR = {}, {}
    for ano, df in sorted(A.items()):
        h, C = cols_mes(df)
        blo = None
        vivos = None
        lc = col_lab(df)
        for i in range(h + 1, df.shape[0]):
            lab = df.iat[i, lc]
            if pd.isna(lab): continue
            t = sin(lab)
            if re.match(r"(total pasajeros|no residentes|residentes|dominicanos|extranjeros|total)\b", t):
                blo = "tot" if t.startswith("total") else "nr" if t.startswith("no residentes") else None
                if blo == "tot": vivos = {m for c, m in C.items() if (num(df.iat[i, c]) or 0) > 0}
                if blo is None: continue
                n = "Total"
            else:
                if blo is None: continue
                n = nombre(lab)
                n = {"las americas": "Las Américas", "maria montez": "María Montez", "el catey, samana": "El Catey (Samaná)", "el catey (samana)": "El Catey (Samaná)", "la isabela": "La Isabela"}.get(sin(n), n)
            D = T if blo == "tot" else NR
            for c, m in C.items():
                v = num(df.iat[i, c])
                if v is not None and (vivos is None or m in vivos): D.setdefault(n, {})[f"{ano}-{m:02d}"] = v
    orden = lambda D: ["Total"] + sorted((k for k in D if k != "Total"), key=lambda k: -sum(D[k].values()))
    F = [serie("", "No residentes · todos los aeropuertos" if k == "Total" else k, "pasajeros", 0 if k == "Total" else 1, NR[k]) for k in orden(NR)]
    G1 = grupo("aerop", "Llegada de no residentes por aeropuerto (mensual)", "m", F, ["niv", "yoy", "ytd", "s12"])
    F = [serie("", "Total de pasajeros · todos los aeropuertos" if k == "Total" else k, "pasajeros", 0 if k == "Total" else 1, T[k]) for k in orden(T)]
    G2 = grupo("aerot", "Llegada total de pasajeros por aeropuerto (mensual)", "m", F, ["niv", "yoy", "ytd", "s12"])
    return [G1, G2]


def residencia():
    A = anuales("lleg_residencia")
    if not A: raise RuntimeError("sin archivos por residencia")
    D, orden, reg, NOMS = {}, [], "", {}
    for ano, df in sorted(A.items()):
        h, C = cols_mes(df)
        vivos, ini = None, False
        lc = col_lab(df)
        for i in range(h + 1, df.shape[0]):
            lab = df.iat[i, lc]
            if pd.isna(lab): continue
            t = sin(lab)
            if vivos is None and t == "total":
                vivos = {m for c, m in C.items() if (num(df.iat[i, c]) or 0) > 0}; continue
            if t.startswith(("america del norte", "norteamerica")): ini = True
            if not ini: continue
            if t.startswith(("llegada", "* cifras", "fuente", "total", "nota")) or ("aeropuerto" in t and not str(lab).startswith(" ")): break
            sub = str(lab).startswith(" ") or not str(lab).strip().isupper()
            n = nombre(lab)
            if not sub: reg = n; clave, lv = n, 0
            else: clave, lv = (f"{n} · {reg}" if sin(n).startswith(("otros", "resto")) else n), 1
            kk = {"inglaterra": "reino unido"}.get(sin(clave), sin(clave))
            if kk not in D: D[kk] = {}; orden.append((kk, lv))
            NOMS[kk] = "Reino Unido" if kk == "reino unido" else clave
            for c, m in C.items():
                v = num(df.iat[i, c])
                if v is not None and m in (vivos or set(C.values())): D[kk][f"{ano}-{m:02d}"] = v
    F = [serie("", NOMS[k], "pasajeros", lv, D[k]) for k, lv in orden]
    G = grupo("resid", "Llegada de extranjeros no residentes por país de residencia (mensual)", "m", F, ["niv", "yoy", "ytd", "s12"])
    us = next((s["id"] for s in G["series"] if sin(s["n"]).startswith("estados unidos")), None)
    ca = next((s["id"] for s in G["series"] if sin(s["n"]).startswith("canada")), None)
    G["def"] = [x for x in (us, ca) if x] or G["def"]
    return G


def cruceros():
    H = {}
    for nom in URL:
        if re.fullmatch(r"lleg_maritima_(19|20)\d\d-(19|20)\d\d\.xlsx?", nom):
            for k, df in bajar(nom).items():
                if re.fullmatch(r"\s*(19|20)\d\d\s*", str(k)) and int(str(k).strip()) >= AN0: H[int(str(k).strip())] = df
    for nom in URL:
        m = re.fullmatch(r"lleg_maritima_mensual_((19|20)\d\d)\.xlsx?", nom)
        if m: H[int(m.group(1))] = list(bajar(nom).values())[0]
    if not H: raise RuntimeError("sin archivos de cruceros")
    P, B, orden = {}, {}, []
    for ano, df in sorted(H.items()):
        h, C = cols_mes(df)
        # cada mes ocupa dos columnas: buques y pasajeros
        cp = {}
        for c, m in C.items():
            for cc in (c, c + 1):
                if cc < df.shape[1] and "pasaj" in sin(df.iat[h + 1, cc]): cp[m] = cc
            if m not in cp and c + 1 < df.shape[1]: cp[m] = c + 1
        cb = {m: c for c, m in C.items()}
        tot = next((i for i in range(h + 1, df.shape[0]) if sin(df.iat[i, 0]) == "total"), None)
        vivos = {m for m, c in cb.items() if tot is not None and (num(df.iat[tot, c]) or 0) > 0}
        for i in range(h + 2, df.shape[0]):
            lab = df.iat[i, 0]
            if pd.isna(lab) or str(lab).startswith(" "): continue
            t = sin(lab)
            if t.startswith(("fuente", "cifras", "*", "nota")): break
            n = "Total" if t == "total" else nombre(lab)
            n = {"Samana": "Samaná", "Pedernales (Cabo Rojo)": "Pedernales (Cabo Rojo)"}.get(n, n)
            if n not in P: P[n] = {}; orden.append(n)
            for m in vivos:
                v = num(df.iat[i, cp[m]])
                if v is not None: P[n][f"{ano}-{m:02d}"] = v
                if n == "Total":
                    b = num(df.iat[i, cb[m]])
                    if b is not None: B[f"{ano}-{m:02d}"] = b
    ks = ["Total"] + sorted((k for k in orden if k != "Total" and sum(P[k].values()) > 0), key=lambda k: -sum(P[k].values()))
    F = [serie("", "Pasajeros de cruceros · todos los puertos" if k == "Total" else k, "pasajeros", 0 if k == "Total" else 1, P[k]) for k in ks]
    F.append(serie("", "Buques de crucero llegados", "buques", 0, B))
    return grupo("cruc", "Llegada de pasajeros por vía marítima (cruceros, mensual)", "m", F, ["niv", "yoy", "ytd", "s12"])


def trimestres(df, cols):
    """Filas: año (valor anual) y luego t1..t4. cols: {col: (nombre, unidad, dec)}."""
    Q = {c: {} for c in cols}
    ano = None
    for i in range(df.shape[0]):
        a = str(df.iat[i, 0]).strip().replace(".0", "")
        if re.fullmatch(r"(19|20)\d\d\*?", a): ano = int(a[:4]); continue
        m = re.fullmatch(r"t\s*([1-4])", sin(a))
        if ano and m:
            for c in cols:
                v = num(df.iat[i, c])
                if v is not None and v > 0: Q[c][f"{ano}-{(int(m.group(1)) - 1) * 3 + 1:02d}"] = v
    return Q


def gasto():
    G1 = trimestres(list(bajar("turismo_gasto_estadia.xls").values())[0], [1, 2])
    G2 = trimestres(list(bajar("turismo_gasto_estadia_dom_no_res.xls").values())[0], [1, 2])
    G3 = trimestres(list(bajar("turismo_gasto_estadia_dom_res.xls").values())[0], [1, 2])
    gas = grupo("gasto", "Gasto promedio de los visitantes (trimestral, US$)", "q", [
        serie("", "Gasto diario promedio · extranjeros no residentes", "USD", 0, G1[1], 2),
        serie("", "Gasto por estadía · dominicanos no residentes", "USD", 0, G2[1], 2),
        serie("", "Gasto por estadía · dominicanos residentes", "USD", 0, G3[1], 2)], ["niv", "yoy"])
    est = grupo("estadia", "Estadía promedio de los visitantes (trimestral, noches)", "q", [
        serie("", "Estadía promedio · extranjeros no residentes", "noches", 0, G1[2], 2),
        serie("", "Estadía promedio · dominicanos no residentes", "noches", 0, G2[2], 2),
        serie("", "Estadía promedio · dominicanos residentes", "noches", 0, G3[2], 2)], ["niv", "yoy"])
    return [gas, est]


def indicadores():
    df = list(bajar("turismo_valor.xlsx").values())[0]
    A = {k: {} for k in range(1, 7)}
    Q = {"ing": {}, "ocu": {}, "hab": {}}
    modo, ano, prev = None, None, {}
    for i in range(df.shape[0]):
        a = sin(df.iat[i, 0])
        if a.startswith("anual"): modo = "a"; continue
        if a.startswith("trimestral"): modo = "q"; continue
        y = re.fullmatch(r"((19|20)\d\d)\*?", str(df.iat[i, 0]).strip().replace(".0", ""))
        if modo == "a" and y:
            for c in A:
                v = num(df.iat[i, c])
                if v is not None: A[c][f"{y.group(1)}-01"] = v
        elif modo == "q":
            if y: ano = int(y.group(1)); prev = {}; continue
            m = re.fullmatch(r"ene\s*-\s*(mar|jun|sep|dic)", a)
            if ano and m:
                k = {"mar": 1, "jun": 2, "sep": 3, "dic": 4}[m.group(1)]
                p = f"{ano}-{(k - 1) * 3 + 1:02d}"
                ing, ocu, hab = num(df.iat[i, 3]), num(df.iat[i, 2]), num(df.iat[i, 1])
                if ing is not None:
                    if k == 1: Q["ing"][p] = ing
                    elif prev.get("ing") is not None: Q["ing"][p] = ing - prev["ing"]
                if ocu is not None:
                    if k == 1: Q["ocu"][p] = ocu
                    elif prev.get("ocu") is not None: Q["ocu"][p] = k * ocu - (k - 1) * prev["ocu"]
                if hab is not None: Q["hab"][p] = hab
                prev = {"ing": ing, "ocu": ocu}
    for y in list(A[3]):   # el cuadro anual a veces trae un dato parcial: si hay los 4 trimestres, manda su suma
        yy = int(y[:4]); qs = [Q["ing"].get(f"{yy}-{m:02d}") for m in (1, 4, 7, 10)]
        if all(v is not None for v in qs):
            t = round(sum(qs), 1)
            if abs(t - A[3][y]) > 1: print(f"Ingresos {yy}: el cuadro anual dice {A[3][y]}, la suma de trimestres da {t}; uso {t}"); A[3][y] = t
    ga = grupo("ind", "Indicadores anuales del turismo: habitaciones, ocupación, ingresos y empleos", "a", [
        serie("", "Ingresos por turismo", "MM USD", 0, A[3], 1),
        serie("", "Tasa de ocupación hotelera", "%", 0, A[2], 1),
        serie("", "Habitaciones hoteleras", "habitaciones", 0, A[1]),
        serie("", "Empleos en hoteles, bares y restaurantes · total", "personas", 0, A[4]),
        serie("", "Empleos directos", "personas", 1, A[5]),
        serie("", "Empleos indirectos", "personas", 1, A[6])], ["niv", "yoy"])
    gq = grupo("ingq", "Ingresos por turismo (trimestral, MM USD)", "q", [serie("", "Ingresos por turismo", "MM USD", 0, Q["ing"], 1)], ["niv", "yoy", "ytd", "s4"])
    go = grupo("ocu", "Ocupación hotelera y habitaciones (trimestral)", "q", [
        serie("", "Tasa de ocupación hotelera (promedio del trimestre)", "%", 0, {p: v for p, v in Q["ocu"].items() if 0 < v <= 100}, 1),
        serie("", "Habitaciones hoteleras", "habitaciones", 0, Q["hab"])], ["niv", "yoy"])
    return [ga, gq, go]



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
    A = lista("2537-sector-turismo")
    for x in A:
        URL[re.sub(r"%5C|\\", "/", x["u"].split("?")[0]).split("/")[-1]] = x["u"]
    CLAVE = ["lleg_total.xls", "turismo_valor.xlsx", "turismo_gasto_estadia.xls"]
    if subir:
        import supa
        prev = {}
        if supa.bajar_archivo("estado/turismo_mod.json", "data/turismo_mod.json"):
            try: prev = json.load(open("data/turismo_mod.json"))
            except Exception: prev = {}
        ahora = {}
        for f in CLAVE + [n for n in URL if re.search(r"(2026|mensual)", n)]:
            try: ahora[f] = requests.head(URL[f], params={"v": time.time_ns()}, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
            except Exception: ahora[f] = None
        GONE, ahora["_one"] = one(["pas"], ["g_pasajeros"])
        if prev and all(ahora.get(f) and ahora[f] == prev.get(f) for f in ahora) and "--forzar" not in sys.argv:
            print("Sector turismo: ningún archivo cambió en el Banco Central."); return
    G = []
    def intenta(k, fn):
        try:
            r = fn()
            G.extend(r if isinstance(r, list) else [r])
        except Exception as e: print(f"{k}: no se pudo leer ({e})")
    intenta("lleg", llegadas)
    intenta("aerop", aeropuertos)
    intenta("resid", residencia)
    intenta("cruc", cruceros)
    intenta("gasto", gasto)
    intenta("ind", indicadores)
    for g in G:
        s0 = g["series"][0] if g["series"] else None
        print(g["id"], g["f"], len(g["series"]), "series", (s0["p"][0] + " → " + s0["p"][-1]) if s0 else "")
        for s in g["series"][:40]: print("   ", "  " * s["lv"], s["id"], "|", s["n"][:70], "|", s["u"], "|", s["p"][-1], s["v"][-1])
    if not G: raise SystemExit("No se pudo leer ningún archivo del sector turismo.")
    if not subir: GONE, _ = one(["pas"], ["g_pasajeros"])
    else: MOD["_one"] = ahora.get("_one")
    G += GONE  # llegada de pasajeros por residencia, nacionalidad y sexo (ONE, anual)
    M = {"fuente": "Banco Central de la República Dominicana · Sector turismo (con datos del Ministerio de Turismo, Dirección General de Migración, Autoridad Portuaria y ASONAHORES)",
         "titulo": "Sector turismo", "grupos": G, "archivos": A}
    M["hash"] = hashlib.sha1(json.dumps({"grupos": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["mod"] = {k: v for k, v in MOD.items()}
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("turismo.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if not subir: return
    json.dump(MOD, open("data/turismo_mod.json", "w"))
    supa.subir_archivo("data/turismo_mod.json", "estado/turismo_mod.json")
    anterior = None
    if supa.bajar_archivo("estado/turismo_hash.txt", "data/turismo_hash.txt"): anterior = open("data/turismo_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Sector turismo."); return
    supa.subir_archivo(OUT + ".gz", "turismo.json.gz")
    open("data/turismo_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/turismo_hash.txt", "estado/turismo_hash.txt")
    print("Subido turismo.json (datos nuevos).")


if __name__ == "__main__":
    main()
