"""
Robot SISTEMAS DE PAGO de Ámbar: lee las estadísticas del SIPARD del Banco Central
(https://www.bancentral.gov.do/a/d/5004-estadisticas-sipard) y arma data/out/pagos.json.
Series mensuales: LBTR (promedio diario, por tipo de operación y de entidad, cantidad de operaciones),
pagos al instante, cheques, compensación de bajo valor, débitos y créditos directos, cajeros (ATM),
puntos de venta (POS), tarjetas, internet y teléfono, pagos móviles y cuentas de pago electrónico.
Uso: python scripts/pagos.py [--no-subir] [--forzar]
"""
import gzip, hashlib, io, json, os, re, sys, unicodedata
import pandas as pd, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista, UA

OUT = "data/out/pagos.json"
PAG = "5004-estadisticas-sipard"
VER = 1
MES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12}
URL, MOD = {}, {}

FLUJO = ["niv", "yoy", "ytd", "s12"]
SALDO = ["niv", "yoy", "pop"]
# (id, archivo, hoja (texto que contiene el nombre, o índice), nombre del grupo, medidas)
GRUPOS = [
    ("lbtr_prom", "promedio_pagos.xlsx", 0, "LBTR: promedio diario de pagos liquidados", SALDO),
    ("lbtr_tipo", "por_tipo_operacion.xlsx", "RD$", "LBTR: pagos liquidados por tipo de operación (cuentas en RD$)", FLUJO),
    ("lbtr_tipo_us", "por_tipo_operacion.xlsx", "US$", "LBTR: pagos liquidados por tipo de operación (cuentas en US$)", FLUJO),
    ("lbtr_ent", "por_tipo_entidad.xlsx", "RD$", "LBTR: pagos liquidados por tipo de entidad (cuentas en RD$)", FLUJO),
    ("lbtr_ent_us", "por_tipo_entidad.xlsx", "US$", "LBTR: pagos liquidados por tipo de entidad (cuentas en US$)", FLUJO),
    ("lbtr_vol", "volumen_operaciones.xlsx", 0, "LBTR: cantidad de operaciones liquidadas", FLUJO),
    ("instante", "pagos_al_instante.xlsx", "RD$", "Pagos al Instante BCRD por rango de monto (RD$)", FLUJO),
    ("instante_us", "pagos_al_instante.xlsx", "US$", "Pagos al Instante BCRD por rango de monto (US$)", FLUJO),
    ("cheq_comp", "montos_presentados_cheques.xlsx", 0, "Cheques presentados en la Cámara de Compensación", FLUJO),
    ("bajo_valor", "montos_liquidados_camara_compensacion.xlsx", 0, "Liquidaciones de sistemas de pago de bajo valor", FLUJO),
    ("cheques", "cheques.xlsx", 0, "Cheques pagados y devueltos (entidades financieras)", FLUJO),
    ("debcred", "debitos_creditos_directos.xlsx", 0, "Débitos y créditos directos", FLUJO),
    ("atm_ops", "cajeros_automaticos.xlsx", 0, "Operaciones en cajeros automáticos (ATM)", FLUJO),
    ("pos_ops", "puntos_de_venta.xlsx", 0, "Operaciones en puntos de venta (POS)", FLUJO),
    ("internet", "pagos_via_internet.xlsx", 0, "Pagos con tarjetas vía internet", FLUJO),
    ("telefono", "pagos_via_telefono.xlsx", 0, "Pagos con tarjetas vía telefónica", FLUJO),
    ("moviles", "pagos_moviles.xlsx", 0, "Pagos móviles: transacciones", FLUJO),
    ("pe_trans", "Transacciones_con_Cuentas_Pago_Electronico.xlsx", 0, "Cuentas de pago electrónico: transacciones", FLUJO),
    ("tarjetas", "tarjetas_vigentes_activas.xlsx", 0, "Tarjetas vigentes y activas", SALDO),
    ("billeteras", "Cantidad_de_Tarjetas_en_Billeteras_Digitales.xlsx", 0, "Tarjetas en billeteras digitales", SALDO),
    ("ib_users", "usuarios_internet_banking.xlsx", 0, "Usuarios de internet banking", SALDO),
    ("mov_users", "usuarios_pagos_moviles.xlsx", 0, "Pagos móviles: usuarios", SALDO),
    ("pe_cuentas", "Cantidad_Cuenta_Pago_Electronico.xlsx", 0, "Cuentas de pago electrónico: cantidad", SALDO),
    ("atm_cant", "cantidad_cajeros_automaticos.xlsx", 0, "Cajeros automáticos por zona geográfica", SALDO),
    ("pos_term", "terminales_puntos_de_venta.xlsx", 0, "Terminales de puntos de venta (POS)", SALDO),
    ("pos_tipo", "terminales_pos_por_tipo.xlsx", 0, "Terminales POS por tipo (físicos y virtuales)", SALDO),
    ("pos_reg", "terminales_pos_por_region.xlsx", 0, "Terminales POS por zona geográfica", SALDO),
]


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


def limpio(t):
    t = " ".join(str(t).replace("\xa0", " ").split())
    t = re.sub(r"\s*(/\d+|\*+|\(\d\))\s*", " ", t).strip(" :-")
    if t.isupper() and len(t) > 3: t = t.capitalize()
    return t


def bajar(nom):
    u = URL.get(nom)
    if not u: raise RuntimeError(f"no está en la página: {nom}")
    r = requests.get(u, headers={**UA, "Cache-Control": "no-cache"}, timeout=120)
    r.raise_for_status()
    MOD[nom] = r.headers.get("last-modified")
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)


def es_mes(c):
    s = sin(c)
    m = re.fullmatch(r"([a-z]{3})[a-z]*\.?\s*(\d{2}|\d{4})?\*?", s)
    if not m or m.group(1) not in MES: return None
    a = m.group(2)
    return MES[m.group(1)], (int(a) + 2000 if a and len(a) == 2 else int(a) if a else None)


def es_ano(c):
    s = str(c).strip()
    m = re.match(r"^((19|20)\d\d)(\.0)?\s*(/\s*\d+|\*+)?\s*$", s)
    return int(m.group(1)) if m else None


def unidad_titulo(txt):
    s = sin(txt)
    if "millones" in s or "mm" in s.split():
        return "MM USD" if "us$" in s or "dolar" in s else "MM EUR" if "eu" in s and "euro" in s or "eu$" in s else "MM DOP"
    if "valor en rd$" in s or "(rd$)" in s: return "DOP"
    return None


def unidad(et, titulo):
    s, t = sin(et), sin(titulo)
    if re.search(r"\bvalor\b|importe|monto|absoluto", s): dinero = True
    elif re.search(r"volumen|cantidad|numero", s): dinero = False
    elif re.search(r"numero de operaciones|cantidad|usuarios|terminales|tarjetas vigentes|tarjetas en billeteras", t): dinero = False
    elif re.search(r"millones|valor|rd\$|us\$", t): dinero = True
    else: dinero = False
    if not dinero: return "unidades"
    def mon(x):
        if re.search(r"us\$|dolar", x): return "USD"
        if re.search(r"eu\$|eur\$|euro", x): return "EUR"
        if re.search(r"rd\$|pesos", x): return "DOP"
        return None
    m = mon(s) or ("DOP" if re.search(r"rd\$|pesos", t) else mon(t)) or "DOP"
    return ("MM " if "millones" in s + " " + t or "millon" in t else "") + m


def hoja(df):
    """Lee una hoja con bloque anual y bloque mensual. Devuelve [(etiqueta, unidad, {AAAA-MM: valor})]."""
    R = [[df.iat[i, j] for j in range(df.shape[1])] for i in range(df.shape[0])]
    txt = lambda v: "" if v is None or (isinstance(v, float) and v != v) else str(v).strip()
    # fila de encabezado (Período / Fecha / Indicador)
    ip = next((i for i, r in enumerate(R[:20]) if any(sin(txt(c)) in ("periodo", "fecha", "indicador") for c in r)), None)
    if ip is None: raise RuntimeError("sin fila de encabezado")
    titulo = " ".join(txt(c) for r in R[:ip] for c in r if txt(c))
    # filas mensuales y columna donde empiezan los datos
    filas, ano, c0, ult, nuevo = [], None, None, 0, False
    for i in range(ip + 1, len(R)):
        r = R[i]
        k = next((j for j in range(min(4, len(r))) if es_mes(txt(r[j]))), None)
        for j in range(min(4, len(r))):
            a = es_ano(txt(r[j]))
            if a and (k is None or j < k): ano = a; nuevo = True
        if k is None:
            continue
        m, a2 = es_mes(txt(r[k]))
        if nuevo: pass                      # el año escrito en su propia fila manda (el BCRD a veces repite el sufijo viejo)
        elif a2: ano = a2
        elif ano and m < ult: ano += 1
        nuevo = False
        ult = m
        if not ano: continue
        filas.append((f"{ano:04d}-{m:02d}", i, k))
        c0 = k + 1 if c0 is None else min(c0, k + 1)
    if not filas: raise RuntimeError("sin filas mensuales")
    i1 = min(i for _, i, _ in filas)
    # primera fila de datos (anual o mensual) para cerrar el encabezado
    idat = next((i for i in range(ip + 1, i1 + 1) if any(num(R[i][j]) is not None for j in range(c0, len(R[i]))) and
                 (any(es_ano(txt(R[i][j])) or sin(txt(R[i][j])).startswith("anual") for j in range(c0)))), i1)
    H = R[ip:idat]
    titulo = titulo + " " + " ".join(txt(c) for r in R[ip:idat] for c in r if txt(c) and re.search(r"[a-z]", sin(txt(c))))
    ncol = max(len(r) for r in R)
    cols = [j for j in range(c0, ncol) if any(num(R[i][j]) is not None for _, i, _ in filas)]
    # etiquetas: niveles superiores se arrastran a la derecha; el último nivel no
    def crudo(r, j):
        t = txt(R[r][j]) if j < len(R[r]) else ""
        if t and num(t) is not None and not re.search(r"[a-z]", sin(t)): t = ""
        return "" if sin(t) in ("periodo", "fecha") else t
    niveles = []
    for li, r in enumerate(range(ip, idat)):
        fila, act = {}, ""
        for j in range(c0, ncol):
            t = crudo(r, j)
            if t: act = limpio(t)
            elif any(crudo(rr, j) for rr in range(ip, r)): act = ""   # empieza otro grupo arriba: no se arrastra
            fila[j] = act
        niveles.append(fila)
    hojas_ = []
    for j in cols:
        partes = []
        for li, f in enumerate(niveles):
            t = f[j]
            if li == len(niveles) - 1:
                t = limpio(crudo(ip + li, j))
            if t and (not partes or partes[-1] != t): partes.append(t)
        hojas_.append((j, partes))
    ult_grupo = ""
    for k, (j, partes) in enumerate(hojas_):
        if partes and re.fullmatch(r"total", sin(partes[0])) and ult_grupo:
            hojas_[k] = (j, [ult_grupo] + partes)
        elif partes and not sin(partes[0]).startswith("total"):
            ult_grupo = partes[0]
    out, vistos = [], {}
    for j, partes in hojas_:
        et = " · ".join(partes) or f"Columna {j}"
        if et in vistos:
            vistos[et] += 1; et = f"{et} ({vistos[et]})"
        else: vistos[et] = 1
        s = sin(et)
        u = unidad(et, titulo)
        vals = {}
        for p, i, _ in filas:
            v = num(R[i][j]) if j < len(R[i]) else None
            vals[p] = v
        # meses futuros en cero: se descartan
        for p, i, _ in filas:
            if all((num(R[i][jj]) or 0) == 0 for jj in cols if jj < len(R[i])): vals[p] = None
        if u == "DOP":   # montos en pesos: se pasan a millones para que se lean igual que el resto
            u = "MM DOP"; vals = {p: (None if v is None else v / 1e6) for p, v in vals.items()}
        P = sorted(p for p, v in vals.items() if v is not None)
        if len(P) < 3: continue
        dec = 0 if u == "unidades" else 2
        out.append({"n": et, "u": u, "lv": 0, "p": P, "v": [round(vals[p], dec) if dec else round(vals[p]) for p in P]})
    return out


def elegir(X, sel):
    names = list(X.keys())
    if isinstance(sel, int): return X[names[sel]]
    n = next((k for k in names if sel.lower() in k.lower() and "trimes" not in k.lower()), None)
    if n is None: raise RuntimeError(f"sin hoja {sel}")
    return X[n]


def main():
    subir = "--no-subir" not in sys.argv
    A = lista(PAG)
    for x in A:
        URL[re.sub(r"%5C|\\", "/", x["u"].split("?")[0]).split("/")[-1]] = x["u"]
    usados = sorted({f for _, f, _, _, _ in GRUPOS})
    supa = None
    if subir:
        import supa
        prev = {}
        if supa.bajar_archivo("estado/pagos_mod.json", "data/pagos_mod.json"):
            try: prev = json.load(open("data/pagos_mod.json"))
            except Exception: prev = {}
        ahora = {}
        for f in usados:
            try: ahora[f] = requests.head(URL[f], headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
            except Exception: ahora[f] = None
        if prev.get("_v") == VER and all(ahora.get(f) and prev.get(f) == ahora.get(f) for f in usados) and "--forzar" not in sys.argv:
            print("Sistemas de pago: ningún archivo cambió en el Banco Central."); return
    G, cache = [], {}
    for gid, f, sel, nom, meds in GRUPOS:
        try:
            if f not in cache: cache[f] = bajar(f)
            S = hoja(elegir(cache[f], sel))
            for j, s in enumerate(S): s["id"] = f"{gid}_{j}"
            tot = next((s["id"] for s in reversed(S) if "total" in sin(s["n"]) and s["u"] != "unidades"), None) or \
                  next((s["id"] for s in reversed(S) if "total" in sin(s["n"])), None) or S[-1]["id"]
            G.append({"id": gid, "n": nom, "f": "m", "series": S, "meds": meds, "dm": "niv", "def": [tot]})
        except Exception as e:
            print(f"{gid}: no se pudo leer ({e})")
    for g in G:
        s0 = g["series"][0] if g["series"] else None
        print(g["id"], len(g["series"]), "series", (s0["p"][0] + " → " + s0["p"][-1]) if s0 else "")
        for s in g["series"][:30]: print("   ", s["id"], "|", s["n"][:90], "|", s["u"], "|", s["p"][-1], s["v"][-1])
    if not G: raise SystemExit("No se pudo leer ningún archivo de sistemas de pago.")
    M = {"fuente": "Banco Central de la República Dominicana · Estadísticas del Sistema de Pagos y Liquidación de Valores (SIPARD)",
         "titulo": "Sistemas de pago", "grupos": G, "archivos": A}
    M["hash"] = hashlib.sha1(json.dumps({"grupos": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("pagos.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if not subir: return
    MOD["_v"] = VER
    json.dump(MOD, open("data/pagos_mod.json", "w"))
    supa.subir_archivo("data/pagos_mod.json", "estado/pagos_mod.json")
    anterior = None
    if supa.bajar_archivo("estado/pagos_hash.txt", "data/pagos_hash.txt"): anterior = open("data/pagos_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Sistemas de pago."); return
    supa.subir_archivo(OUT + ".gz", "pagos.json.gz")
    open("data/pagos_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/pagos_hash.txt", "estado/pagos_hash.txt")
    print("Subido pagos.json (datos nuevos).")


if __name__ == "__main__":
    main()
