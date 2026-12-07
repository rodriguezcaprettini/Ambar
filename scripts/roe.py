"""
Registro de Oferta de Edificaciones (ROE) de la Oficina Nacional de Estadística (ONE) · Gran Santo Domingo.

Dos fuentes, que NO se mezclan en una misma serie:
  1. Bases de datos publicadas por la ONE (una por edición, 2021-2 en adelante). El propietario las baja a mano
     y las deja en la bandeja de Supabase incoming/one/roe/ (la web de la ONE bloquea a los robots y esa
     barrera no se salta). De aquí salen obras, metros cuadrados y unidades por municipio.
  2. Precio promedio de oferta por m² de apartamentos, por municipio y por barrio: solo aparece en los
     informes en PDF, dentro de gráficos que son imágenes. Se transcribe a mano en
     scripts/datos/roe_precios.json, con la página y el gráfico de cada edición.

Convenciones (aprobadas por el propietario):
  - Cada base es un registro acumulado. «Obras en curso» = estado En plano, En ejecución o Paralizada: es la
    única definición que se puede calcular igual en todas las ediciones.
  - «Obras nuevas» = las que la propia base marca como levantadas por primera vez en esa edición.
  - 2021-2 cubre 5 municipios; desde 2022-1 son 8. El total de 2021-2 no es comparable.
  - Destino: una sola letra → su categoría; más de una letra → «Mixto» (no se reparte).
  - Ventas, oferta y precio de apartamentos solo existen en las bases 2021-2 a 2023-1; después quedan vacíos.
  - El período de cada edición es el mes del levantamiento: -1 = abril, -2 = octubre.

Para no gastar transferencia de Supabase, el cálculo se guarda en estado/roe_calc.json.gz junto con la lista
de archivos de la bandeja; solo se vuelven a bajar las bases cuando esa lista cambia.

Prueba: python scripts/roe.py   (necesita SUPABASE_URL y SUPABASE_SERVICE_KEY)
"""
import gzip, io, json, os, re, sys, unicodedata

FTE = "Oficina Nacional de Estadística (ONE) · Registro de Oferta de Edificaciones (ROE)"
FICHA = "https://www.one.gob.do/datos-y-estadisticas/temas/estadisticas-economicas/estadisticas-de-la-construccion/"
BANDEJA = "incoming/one/roe"
CACHE = "estado/roe_calc.json.gz"
VERSION = 3   # súbelo si cambia el cálculo, para invalidar la copia guardada
MUNS = ["Santo Domingo de Guzmán", "Santo Domingo Este", "Santo Domingo Norte", "Santo Domingo Oeste",
        "Los Alcarrizos", "Boca Chica", "Pedro Brand", "San Antonio de Guerra"]
MCOD = {101: MUNS[0], 3201: MUNS[1], 3203: MUNS[2], 3202: MUNS[3], 3206: MUNS[4], 3204: MUNS[5], 3207: MUNS[6], 3205: MUNS[7],
        11: MUNS[0], 321: MUNS[1], 323: MUNS[2], 322: MUNS[3], 326: MUNS[4], 324: MUNS[5], 327: MUNS[6], 325: MUNS[7]}
ESTADOS = ["En ejecución", "Paralizada", "En plano", "Culminada", "Abandonada", "No localizada"]
ECOD = {1: "En plano", 2: "En ejecución", 3: "Paralizada", 4: "Abandonada", 5: "No localizada",
        6: "Culminada", 7: "Culminada", 8: "Culminada", 9: "Culminada"}
CURSO = ("En plano", "En ejecución", "Paralizada")
DESTINOS = ["Apartamentos", "Casas", "Comercio", "Oficinas", "Mixto", "Otros"]
COLS = {
    "prov": [r"^pprovi$"], "munc": [r"^(pmunic|idmuni|muni)$"], "munn": [r"^nom_muni$"],
    "estado": [r"^(p201|i4|estado de la obra:?)$"],
    "dest": [r"^(p603|vi3)$", r"^destino o uso de la obra"],
    "nueva": [r"^(pobra|tipooid|obra_nueva)$", r"^la obra es"], "estudio": [r"^estudio$"],
    "m2t": [r"^(p608|p608_f|p608_final|vi8)$", r"cuantos metros cuadrados \(m2\) de construccion total"],
    "m2v": [r"^(p609|p609_f|p609_final|vi9)$", r"cuantos metros cuadrados \(m2\) vendibles"],
    "uapto": [r"^(p701|vii1)$", r"^total de unidades de apartamentos$"],
    "ucasa": [r"^(p801|viii1)$", r"^total de unidades de casas$"],
    "ofi": [r"^(ofer_inm|oferta_inm)$"], "off": [r"^(ofer_fut|oferta_fut)$"], "ven": [r"^edif_sep$"],
    "noc": [r"^edif_no_com$"], "sinf": [r"^sin_inf$"],
    "ofiu": [r"^oferta_inm_unid$"], "offu": [r"^oferta_fut_unid$"], "venu": [r"^edif_sep_unid$"],
    "precio": [r"^preciom2_apto$"],
}


def sin(s):
    s = unicodedata.normalize("NFKD", str(s if s is not None else "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def clave(s): return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")


def num(v):
    try:
        x = float(v)
        return x if x == x else None
    except (TypeError, ValueError): return None


def periodo(ed): return f"{ed[:4]}-{'04' if ed.endswith('1') else '10'}"


def edicion(nombre, df, C):
    m = re.search(r"(20\d\d)-([12])(?!\d)", nombre)
    if m: return f"{m.group(1)}-{m.group(2)}"
    m = re.search(r"roe-(20\d\d)(?!\d)", nombre)   # «…-2024» a secas
    E = set()
    if C.get("estudio"):
        for v in df[C["estudio"]].dropna().astype(str):
            v = v.strip()
            a = re.fullmatch(r"(\d\d)([12])(\.0)?", v)
            if a: E.add(f"20{a.group(1)}-{a.group(2)}"); continue
            a = re.match(r"(abril|mayo|octubre) (20\d\d)", sin(v))
            if a: E.add(f"{a.group(2)}-{'2' if a.group(1) == 'octubre' else '1'}")
    return max(E) if E else None


def leer_base(nombre, b):
    """Una base → (edición, lista de obras homologadas, diagnóstico)."""
    import pandas as pd
    motor = "xlrd" if b[:4] == b"\xd0\xcf\x11\xe0" else "openpyxl"
    hojas = pd.read_excel(io.BytesIO(b), sheet_name=None, engine=motor)
    h = max((k for k in hojas if not re.search(r"etiquet|variab|diccion", k, re.I)), key=lambda k: len(hojas[k]))
    df = hojas[h]
    N = {c: sin(c) for c in df.columns}
    C = {}
    for k, pats in COLS.items():
        C[k] = next((c for p in pats for c in df.columns if re.search(p, N[c])), None)
    ed = edicion(nombre, df, C)
    falta = [k for k in ("estado", "dest", "m2t", "m2v", "uapto", "ucasa") if not C[k]]
    if not ed or falta or not (C["munn"] or C["munc"]):
        raise RuntimeError(f"ROE: no se reconoce la base {nombre} (edición {ed}, faltan {falta})")
    cod_ed = ed[2:4] + ed[-1]
    L = []
    for r in df.to_dict("records"):
        g = lambda k: r.get(C[k]) if C[k] else None
        # municipio
        mun = None
        v = g("munn")
        if v is not None and str(v).strip() and str(v) != "nan":
            mun = next((m for m in MUNS if sin(m) == sin(v)), None) or MCOD.get(int(num(v)) if num(v) is not None else -1)
        if not mun and C["munc"]:
            pc, mc = num(g("prov")), num(g("munc"))
            if pc is not None and mc is not None: mun = MCOD.get(int(pc) * 100 + int(mc))
        # estado
        v = g("estado"); e = None
        if num(v) is not None: e = ECOD.get(int(num(v)))
        else:
            t = sin(v)
            e = ("En plano" if "plano" in t else "En ejecución" if "ejecuc" in t else "Paralizada" if "paraliz" in t else
                 "Culminada" if "culmin" in t or "termin" in t else "Abandonada" if "abandon" in t else
                 "No localizada" if "localiz" in t else None)
        # destino
        t = str(g("dest") if g("dest") is not None else "").strip()
        if re.fullmatch(r"[A-GX]+", t):
            d = "Mixto" if len(t) > 1 else {"A": "Apartamentos", "B": "Casas", "C": "Oficinas", "D": "Comercio"}.get(t, "Otros")
        else:
            s = sin(t)
            d = ("Apartamentos" if "multifamiliar" in s or "apartamento" in s else "Casas" if "unifamiliar" in s or "casa" in s else
                 "Comercio" if "comercio" in s else "Oficinas" if "oficina" in s else None if not s or s == "nan" else "Otros")
        # nueva
        v = g("nueva"); nv = None
        if v is not None and str(v) != "nan":
            nv = (int(num(v)) == 1) if num(v) is not None else ("nueva" in sin(v))
        elif C["estudio"]:
            s = sin(g("estudio")); nv = s in (cod_ed, cod_ed + ".0")
        o = {"mun": mun, "est": e, "dest": d, "nueva": bool(nv)}
        for k in ("m2t", "m2v", "uapto", "ucasa", "ofi", "off", "ven", "noc", "sinf", "ofiu", "offu", "venu", "precio"):
            o[k] = num(g(k))
        L.append(o)
    diag = {"hoja": h, "filas": len(L), "sin_mun": sum(1 for o in L if not o["mun"]), "sin_estado": sum(1 for o in L if not o["est"]),
            "sin_destino": sum(1 for o in L if not o["dest"]), "cols": {k: str(v)[:40] for k, v in C.items() if v}}
    return ed, L, diag


def resumen(ed, L):
    """Obras de una edición → totales por municipio (y «tot» = los municipios cubiertos en esa edición)."""
    R = {}
    tiene = lambda k: any(o[k] is not None for o in L)
    for o in L:
        for m in (o["mun"], "tot"):
            if not m: continue
            x = R.setdefault(m, {"reg": 0, "curso": 0, "nuevas": 0, "est": {}, "dest": {}, "m2t": 0.0, "m2v": 0.0, "uapto": 0.0, "ucasa": 0.0,
                                 "ofi": 0.0, "off": 0.0, "ven": 0.0, "noc": 0.0, "sinf": 0.0, "ofiu": 0.0, "offu": 0.0, "venu": 0.0, "pr": []})
            x["reg"] += 1
            if o["est"]: x["est"][o["est"]] = x["est"].get(o["est"], 0) + 1
            if o["nueva"]: x["nuevas"] += 1
            if o["est"] in CURSO:
                x["curso"] += 1
                if o["dest"]: x["dest"][o["dest"]] = x["dest"].get(o["dest"], 0) + 1
                for k in ("m2t", "m2v", "uapto", "ucasa", "ofi", "off", "ven", "noc", "sinf", "ofiu", "offu", "venu"):
                    if o[k] is not None and o[k] > 0: x[k] += o[k]
            if o["precio"] is not None and o["precio"] > 0 and o["est"] and o["est"] != "En plano": x["pr"].append(o["precio"])
    for x in R.values():
        x["pm2"] = round(sum(x["pr"]) / len(x["pr"])) if len(x["pr"]) >= 5 else None
        x["pn"] = len(x["pr"]); del x["pr"]
        for k in ("m2t", "m2v", "uapto", "ucasa", "ofi", "off", "ven", "noc", "sinf", "ofiu", "offu", "venu"): x[k] = round(x[k])
    return {"mun": R, "tiene": {k: tiene(k) for k in ("ofi", "off", "ven", "noc", "sinf", "ofiu", "offu", "venu", "precio")},
            "cubre": sorted(m for m in R if m != "tot")}


def calcular(supa, verbose=False):
    r = supa.pedir("POST", f"object/list/{supa.BUCKET}", json={"prefix": BANDEJA, "limit": 200}, extra={"content-type": "application/json"})
    nombres = sorted(o["name"] for o in r.json() if re.search(r"\.xlsx?$", o["name"], re.I) and "diccionario" not in o["name"])
    pdfs = sorted(o["name"] for o in r.json() if o["name"].lower().endswith(".pdf"))
    llave = {"v": VERSION, "archivos": nombres}
    try:
        c = json.loads(gzip.decompress(supa.pedir("GET", f"object/authenticated/{supa.BUCKET}/{CACHE}").content))
        if c.get("llave") == llave:
            print("ROE: bandeja sin cambios, se usa el cálculo guardado"); c["pdfs"] = pdfs; return c
    except Exception: pass
    E, D = {}, {}
    for n in nombres:
        b = supa.pedir("GET", f"object/authenticated/{supa.BUCKET}/{BANDEJA}/{n}").content
        ed, L, diag = leer_base(n, b)
        E[ed] = resumen(ed, L); D[ed] = dict(diag, archivo=n)
        if verbose: print("ROE", ed, json.dumps(diag, ensure_ascii=False)[:900])
    c = {"llave": llave, "ed": E, "diag": D, "pdfs": pdfs}
    tmp = "data/roe_calc.json.gz"; os.makedirs("data", exist_ok=True)
    open(tmp, "wb").write(gzip.compress(json.dumps(c, ensure_ascii=False, separators=(",", ":")).encode(), 9))
    try: supa.subir_archivo(tmp, CACHE)
    except Exception as e: print("ROE: no se pudo guardar el cálculo:", e)
    return c


def precios():
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "roe_precios.json"), encoding="utf-8"))


def grupos(supa=None, calc=None):
    if calc is None:
        if supa is None:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import supa
        calc = calcular(supa)
    E = calc["ed"]; EDS = sorted(E); P = [periodo(e) for e in EDS]
    if not EDS: raise RuntimeError("ROE: la bandeja no tiene bases")
    nota_base = ("Calculado por Ámbar sobre las bases de datos del ROE que publica la ONE (una por edición; el dato es del mes del "
                 "levantamiento: abril = edición 1, octubre = edición 2). Cada base es un registro acumulado de obras del Gran Santo Domingo. "
                 "«Obras en curso» son las que están en plano, en ejecución o paralizadas. La edición 2021-2 cubre 5 municipios y las "
                 "siguientes 8: el total de 2021-2 no es comparable. La ONE cambió el formato de la base en 2023-2 y los metros "
                 "cuadrados y unidades bajan de escala desde esa edición; no se empalma.")
    mun = lambda e, m: E[e]["mun"].get(m)
    def por_mun(gid, nom, u, f, cond=lambda e: True):
        S = [{"id": gid + "_tot", "n": "Gran Santo Domingo (municipios cubiertos)", "u": u, "lv": 0, "p": P,
              "v": [f(mun(e, "tot")) if cond(e) and mun(e, "tot") else None for e in EDS]}]
        for m in MUNS:
            S.append({"id": gid + "_" + clave(m), "n": m, "u": u, "lv": 1, "p": P, "v": [f(mun(e, m)) if cond(e) and mun(e, m) else None for e in EDS]})
        return {"id": gid, "n": nom, "f": "m", "series": S, "meds": ["niv", "yoy"], "dm": "niv", "def": [gid + "_tot"], "fte": FTE, "url": FICHA, "nota": nota_base}
    G = []
    # 1. obras por estado (región)
    S = [{"id": "roe_est_tot", "n": "Obras registradas", "u": "obras", "lv": 0, "p": P, "v": [mun(e, "tot")["reg"] for e in EDS]}]
    for s in ESTADOS:
        S.append({"id": "roe_est_" + clave(s), "n": s, "u": "obras", "lv": 1, "p": P, "v": [mun(e, "tot")["est"].get(s) for e in EDS]})
    G.append({"id": "roe_est", "n": "ROE · Obras registradas por estado, Gran Santo Domingo (semestral)", "f": "m", "series": S, "meds": ["niv", "yoy"], "dm": "niv",
              "def": ["roe_est_en_ejecucion", "roe_est_paralizada"], "fte": FTE, "url": FICHA,
              "nota": nota_base + " «Culminada» reúne las categorías de obra terminada de las ediciones 2021-2 a 2022-2. «Abandonada» y «No localizada» solo existen desde 2023-2."})
    G.append(por_mun("roe_obr", "ROE · Obras en curso, por municipio (semestral)", "obras", lambda x: x["curso"]))
    G.append(por_mun("roe_nue", "ROE · Obras nuevas levantadas en la edición, por municipio (semestral)", "obras", lambda x: x["nuevas"]))
    S = [{"id": "roe_des_" + clave(d), "n": d, "u": "obras", "lv": 0, "p": P, "v": [mun(e, "tot")["dest"].get(d) for e in EDS]} for d in DESTINOS]
    G.append({"id": "roe_des", "n": "ROE · Obras en curso por destino, Gran Santo Domingo (semestral)", "f": "m", "series": S, "meds": ["niv", "yoy"], "dm": "niv",
              "def": ["roe_des_apartamentos", "roe_des_casas"], "fte": FTE, "url": FICHA,
              "nota": nota_base + " Una obra con más de un uso (por ejemplo apartamentos y comercio) se cuenta como «Mixto»."})
    G.append(por_mun("roe_m2", "ROE · Metros cuadrados de construcción de las obras en curso, por municipio (semestral)", "m²", lambda x: x["m2t"]))
    G.append(por_mun("roe_m2v", "ROE · Metros cuadrados vendibles de las obras en curso, por municipio (semestral)", "m²", lambda x: x["m2v"]))
    G.append(por_mun("roe_uap", "ROE · Unidades de apartamentos en obras en curso, por municipio (semestral)", "unidades", lambda x: x["uapto"]))
    G.append(por_mun("roe_uca", "ROE · Unidades de casas en obras en curso, por municipio (semestral)", "unidades", lambda x: x["ucasa"]))
    # 2. ventas y oferta (solo donde la base las trae)
    nota_of = nota_base + " La ONE dejó de publicar estas columnas en la base desde la edición 2023-2; las ediciones posteriores quedan vacías."
    for gid, nom, u, KS in (("roe_ofm", "ROE · Área vendible de las obras en curso según su condición de venta, Gran Santo Domingo (semestral)", "m²",
                             (("ven", "Vendida, separada o reservada"), ("ofi", "Oferta inmediata"), ("off", "Oferta futura"), ("noc", "No comercializable (uso propio o alquiler)"), ("sinf", "Sin información"))),
                            ("roe_ofu", "ROE · Unidades de las obras en curso según su condición de venta, Gran Santo Domingo (semestral)", "unidades",
                             (("venu", "Vendidas, separadas o reservadas"), ("ofiu", "Oferta inmediata"), ("offu", "Oferta futura")))):
        S = [{"id": f"{gid}_{k}", "n": n, "u": u, "lv": 0, "p": P, "v": [mun(e, "tot")[k] if E[e]["tiene"].get(k) else None for e in EDS]} for k, n in KS]
        G.append({"id": gid, "n": nom, "f": "m", "series": S, "meds": ["niv", "yoy"], "dm": "niv", "def": [S[0]["id"], S[1]["id"]], "fte": FTE, "url": FICHA, "nota": nota_of})
    g = por_mun("roe_pmb", "ROE · Precio de oferta por m² de apartamentos calculado sobre la base, por municipio (2022-1 y 2023-1)", "DOP por m²",
                lambda x: x["pm2"], cond=lambda e: E[e]["tiene"].get("precio"))
    g["nota"] = ("Cálculo propio de Ámbar: promedio simple del precio por m² de apartamentos de cada obra (columna Preciom2_APTO de la base), sin obras en plano, "
                 "con 5 o más obras por municipio. La base solo trae esa columna en las ediciones 2022-1 y 2023-1. No es el dato publicado por la ONE y no se "
                 "empalma con la serie de los informes.")
    if any(v is not None for s in g["series"] for v in s["v"]): G.append(g)
    # 3. precios publicados en los informes (transcritos)
    PR = precios(); PE = sorted(PR["ediciones"]); PP = [periodo(e) for e in PE]
    nota_pr = ("Precio promedio de oferta por metro cuadrado de apartamentos, publicado por la ONE en los informes del ROE (no es precio de cierre de venta). "
               "Los informes lo traen dentro de gráficos y mapas que son imágenes: Ámbar lo transcribe a mano, con esta referencia por edición: "
               + "; ".join(f"{e}: {PR['ediciones'][e]['mun']['fuente']} y {PR['ediciones'][e]['bar']['fuente']}" for e in PE)
               + ". Se excluyen obras en planos. Desde 2026-1 la ONE exige 5 o más obras únicas en oferta con precio válido. Los informes anteriores a 2023-2 no traen este dato.")
    S = [{"id": "roe_pmm_gen", "n": "Promedio general (cuando el informe lo publica)", "u": "DOP por m²", "lv": 0, "p": PP, "v": [PR["ediciones"][e].get("general") for e in PE]}]
    for m in MUNS:
        S.append({"id": "roe_pmm_" + clave(m), "n": m, "u": "DOP por m²", "lv": 1, "p": PP, "v": [PR["ediciones"][e]["mun"]["v"].get(m) for e in PE]})
    G.append({"id": "roe_pmm", "n": "ROE · Precio de oferta por m² de apartamentos, por municipio (semestral, informes de la ONE)", "f": "m", "series": S, "meds": ["niv", "yoy"],
              "dm": "niv", "def": ["roe_pmm_santo_domingo_de_guzman", "roe_pmm_santo_domingo_este"], "fte": FTE + " · informes de resultados", "url": FICHA, "nota": nota_pr})
    B = sorted({b for e in PE for b in PR["ediciones"][e]["bar"]["v"]},
               key=lambda b: (-sum(1 for e in PE if PR["ediciones"][e]["bar"]["v"].get(b)), -max(PR["ediciones"][e]["bar"]["v"].get(b) or 0 for e in PE)))
    S = [{"id": "roe_pmr_" + clave(b), "n": b, "u": "DOP por m²", "lv": 0, "p": PP, "v": [PR["ediciones"][e]["bar"]["v"].get(b) for e in PE]} for b in B]
    G.append({"id": "roe_pmr", "n": "ROE · Precio de oferta por m² de apartamentos, por barrio (semestral, informes de la ONE)", "f": "m", "series": S, "meds": ["niv", "yoy"],
              "dm": "niv", "def": ["roe_pmr_piantini", "roe_pmr_ensanche_naco", "roe_pmr_la_esperilla"], "fte": FTE + " · informes de resultados", "url": FICHA,
              "nota": nota_pr + " Cada informe solo lista unos 20 barrios con 5 o más obras: un barrio sin valor en una edición no salió en esa lista."})
    A = [{"g": "Registro de Oferta de Edificaciones · ONE", "t": f"Informe de resultados ROE {e}", "p": e, "u": PR["ediciones"][e]["url"], "x": "pdf"} for e in reversed(PE)]
    BAR = {"eds": PE, "p": PP, "bar": {b: [PR["ediciones"][e]["bar"]["v"].get(b) for e in PE] for b in B},
           "dn": [b for b in B if b in PR.get("distrito_nacional", [])],
           "fte": {e: PR["ediciones"][e]["bar"]["fuente"] for e in PE}, "url": {e: PR["ediciones"][e]["url"] for e in PE}}
    INFO = {"ediciones": EDS, "desde": EDS[0], "hasta": EDS[-1], "precios": PE, "informes": len(calc.get("pdfs") or [])}
    return G, A, INFO, BAR


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import supa
    c = calcular(supa, verbose=True)
    G, A, I, BAR = grupos(calc=c)
    print(I)
    for g in G:
        print("\n##", g["id"], g["n"]); print("   ", g["series"][0]["p"])
        for s in g["series"][:9]: print("   ", s["n"][:34].ljust(34), s["v"])
    print(len(json.dumps([G, BAR])) // 1024, "KB")
