"""
Registro de publicaciones: cada robot, al terminar, anota en la tabla public.publicaciones el último periodo
que encontró de cada conjunto de datos (BVRD y Banco Central). La clave (conjunto, periodo) es única, así que
cada dato nuevo se anota una sola vez, con la hora en que el robot lo vio por primera vez.
Uso: python scripts/publicar.py   (lee lo que haya en data/out: data.json, fx.json, macro.json)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import supa

BC = "Banco Central"
EV = []


def ult(rows, col=None):
    """Último periodo con dato (las filas empiezan con la fecha)."""
    for r in reversed(rows or []):
        if col is None or (len(r) > col and r[col] is not None): return r[0]
    return None


def poner(fuente, conjunto, titulo, periodo, ruta):
    import datetime
    if periodo and str(periodo)[:7] < (datetime.date.today() - datetime.timedelta(days=400)).isoformat()[:7]:
        return  # serie que el Banco Central ya no actualiza (p. ej. derivados): no se anuncia
    if periodo: EV.append({"fuente": fuente, "conjunto": conjunto, "titulo": titulo, "periodo": str(periodo), "ruta": ruta})


def leer(f):
    p = os.path.join("data/out", f)
    if not os.path.exists(p): return None
    try: return json.load(open(p, encoding="utf-8"))
    except Exception as e: print(f, "no se pudo leer:", e); return None


d = leer("data.json")
if d and d.get("D", {}).get("fecha"):
    poner("BVRD", "bvrd_boletin", "Boletín consolidado de la BVRD (sesión)", d["D"]["fecha"], "mercado")
fx = leer("fx.json")
if fx:
    poner(BC, "fx_ref", "Tasa de cambio de referencia USD/DOP", ult(fx.get("ref"), 2), "fx:ref")
    poner(BC, "fx_prom", "Tasas promedio de compra y venta (entidades y agentes)", ult(fx.get("ef"), 2), "fx:prom")
    poner(BC, "fx_otras", "Tasas de otras monedas", ult(fx.get("otras", {}).get("rows")), "fx:otr")
    poner(BC, "fx_sondeo", "Sondeo de cotizaciones (dólar y euro)", max([ult(v) for v in fx.get("sondeo", {}).values() if v] or [None]), "fx:son")
    poner(BC, "fx_der", "Mercado de derivados cambiarios", ult(fx.get("der")), "fx:der")
    poner(BC, "fx_vol", "Volatilidad cambiaria", max([ult(v.get("rows")) for v in fx.get("vol", {}).values() if v.get("rows")] or [None]), "fx:vol")
    poner(BC, "fx_volumen", "Volumen de operaciones cambiarias (mensual)", ult(fx.get("volumen", {}).get("rows")), "fx:volu")
mc = leer("macro.json")
if mc:
    F, s = mc["fechas"], mc["series"]
    def mes(k): return next((F[i] for i in range(len(F) - 1, -1, -1) if s.get(k) and s[k][i] is not None), None)
    poner(BC, "ipc", "Índice de Precios al Consumidor (inflación)", mes("gen"), "macro:inf")
    poner(BC, "ipc_sub", "IPC subyacente", mes("sub"), "macro:inf")
    poner(BC, "ipc_art", "IPC por artículos", (mc.get("art", {}).get("fechas") or [None])[-1], "macro:inf")

sr = leer("sreal.json")
if sr:
    G = {g["id"]: g for g in sr.get("grupos", [])}
    def ultimo(gid, sid):
        s = next((x for x in G.get(gid, {}).get("series", []) if x["id"] == sid), None)
        return s["p"][-1] if s and s.get("p") else None
    t = lambda p: f"T{(int(p[5:7]) + 2) // 3} {p[:4]}" if p else None   # trimestre: mes inicial -> "T2 2026"
    a = lambda p: f"Año {p[:4]}" if p else None
    poner(BC, "sr_imae", "Indicador Mensual de Actividad Económica (IMAE)", ultimo("imae", "imae_o"), "macro:real")
    poner(BC, "sr_pib", "PIB trimestral (cuentas nacionales)", t(ultimo("pib", "pib_o")), "macro:real")
    poner(BC, "sr_usd", "PIB anual en dólares y per cápita", a(ultimo("usd", "usd_pcu")), "macro:real")
    poner(BC, "sr_fbkf", "Formación bruta de capital fijo", a(ultimo("fbkf", "fbkf0")), "macro:real")

fs = leer("fiscal.json")
if fs:
    G = {g["id"]: g for g in fs.get("grupos", [])}
    def ult(gid, sid):
        s = next((x for x in G.get(gid, {}).get("series", []) if x["id"] == sid), None)
        return s["p"][-1] if s and s.get("p") else None
    poner(BC, "fs_gc", "Operaciones del Gobierno Central (mensual)", ult("gc", "gc_1"), "macro:fiscal")
    poner(BC, "fs_spnf", "Balance del sector público no financiero (mensual)", ult("spnf", "spnf_NLB"), "macro:fiscal")
    p = ult("gcp", "gcp_1")
    poner(BC, "fs_anual", "Operaciones fiscales anuales y en % del PIB", f"Año {p[:4]}" if p else None, "macro:fiscal")

ex = leer("externo.json")
if ex:
    G = {g["id"]: g for g in ex.get("grupos", [])}
    def ul(gid):
        s = (G.get(gid) or {}).get("series") or []
        return s[0]["p"][-1] if s and s[0].get("p") else None
    mes = lambda p: p and f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(p[5:7])-1]}-{p[:4]}"
    tri = lambda p: p and f"T{(int(p[5:7]) - 1) // 3 + 1} {p[:4]}"
    poner(BC, "ex_bop", "Balanza de pagos (trimestral)", tri(ul("bop")), "macro:externo")
    poner(BC, "ex_rem", "Remesas familiares recibidas", mes(ul("rem")), "macro:externo")
    poner(BC, "ex_res", "Reservas internacionales", mes(ul("res")), "macro:externo")

mn = leer("monetario.json")
if mn:
    G = {g["id"]: g for g in mn.get("grupos", [])}
    def um(gid):
        s = (G.get(gid) or {}).get("series") or []
        return s[0]["p"][-1] if s and s[0].get("p") else None
    mes = lambda p: p and f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(p[5:7])-1]}-{p[:4]}"
    poner(BC, "mn_agr", "Agregados monetarios (M1, M2, M3)", mes(um("agr")), "macro:monet")
    poner(BC, "mn_cred", "Crédito al sector privado por destino", mes(um("cred")), "macro:monet")
    poner(BC, "mn_tasas", "Tasas de interés bancarias", mes(um("tpas")), "macro:monet")

tu = leer("turismo.json")
if tu:
    G = {g["id"]: g for g in tu.get("grupos", [])}
    def ut(gid):
        s = (G.get(gid) or {}).get("series") or []
        return s[0]["p"][-1] if s and s[0].get("p") else None
    mes = lambda p: p and f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(p[5:7])-1]}-{p[:4]}"
    tri = lambda p: p and f"T{(int(p[5:7]) - 1) // 3 + 1} {p[:4]}"
    poner(BC, "tu_lleg", "Llegada de visitantes (flujo turístico)", mes(ut("lleg")), "macro:turismo")
    poner(BC, "tu_cruc", "Llegada de cruceros", mes(ut("cruc")), "macro:turismo")
    poner(BC, "tu_ing", "Ingresos por turismo y ocupación hotelera", tri(ut("ingq")), "macro:turismo")

tb = leer("trabajo.json")
if tb:
    G = {g["id"]: g for g in tb.get("grupos", [])}
    s = ((G.get("tasas") or {}).get("series") or [None])[0]
    if s and s.get("p"): poner(BC, "tr_encft", "Mercado de trabajo (ENCFT): desempleo, participación y ocupados", f"T{(int(s['p'][-1][5:7]) - 1) // 3 + 1} {s['p'][-1][:4]}", "macro:trabajo")

pg = leer("pagos.json")
if pg:
    G = {g["id"]: g for g in pg.get("grupos", [])}
    def upg(gid):
        s = (G.get(gid) or {}).get("series") or []
        return max((x["p"][-1] for x in s if x.get("p")), default=None)
    mes = lambda p: p and f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(p[5:7])-1]}-{p[:4]}"
    poner(BC, "pg_lbtr", "Sistema de pagos: LBTR y pagos al instante", mes(upg("lbtr_prom")), "macro:pagos")
    poner(BC, "pg_tarj", "Pagos con tarjetas, cajeros y puntos de venta", mes(upg("pos_ops")), "macro:pagos")

vv = leer("viviendas.json")
if vv:
    s = ((vv.get("grupos") or [{}])[0].get("series") or [None])[-1]
    if s and s.get("p"):
        poner("MIVHED", "vv_est", "Viviendas: soluciones habitacionales, familias y personas (MIVHED)",
              f"T{(int(s['p'][-1][5:7]) - 1) // 3 + 1} {s['p'][-1][:4]}", "viv")

ad = leer("aduanas.json")
if ad and ad.get("ultimo"):
    u = ad["ultimo"]
    poner("Dirección General de Aduanas", "ad_est", "Aduanas: importaciones, exportaciones y recaudación (DGA)",
          f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(u[5:7])-1]}-{u[:4]}", "adu")

pn = leer("sipen.json")
if pn and pn.get("ultimo"):
    u = pn["ultimo"]
    poner("Superintendencia de Pensiones", "pn_est", "Pensiones: afiliados, patrimonio y cartera de los fondos (SIPEN)",
          f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(u[5:7])-1]}-{u[:4]}", "pen")

hc = leer("hacienda.json")
if hc and hc.get("ultimo"):
    u = hc["ultimo"]
    poner("Ministerio de Hacienda y Economía", "hc_est", "Finanzas públicas: ingresos, gastos y resultado del Gobierno Central (Hacienda)",
          f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(u[5:7])-1]}-{u[:4]}", "hac")

dg = leer("dgii.json")
if dg and dg.get("ultimo"):
    u = dg["ultimo"]
    poner("Dirección General de Impuestos Internos", "dg_est", "Impuestos Internos: recaudación, ITBIS, hidrocarburos y vehículos (DGII)",
          f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(u[5:7])-1]}-{u[:4]}", "dgii")

bk = leer("banca.json")
if bk and bk.get("ultimo"):
    u = bk["ultimo"]
    poner("Superintendencia de Bancos", "sb_est", "Sistema financiero: cartera, depósitos, morosidad y solvencia (SB)",
          f"{['ENE','FEB','MAR','ABR','MAY','JUN','JUL','AGO','SEP','OCT','NOV','DIC'][int(u[5:7])-1]}-{u[:4]}", "banca")

if not EV:
    print("Nada que registrar."); sys.exit(0)
r = supa.rest("POST", "publicaciones?on_conflict=conjunto,periodo", json=EV,
              extra={"Prefer": "resolution=ignore-duplicates,return=representation", "content-type": "application/json"})
if r.status_code >= 300:
    print("Error registrando publicaciones:", r.status_code, r.text[:300]); sys.exit(0)
nuevos = r.json() if r.text else []
print(f"{len(EV)} conjuntos revisados · {len(nuevos)} publicaciones nuevas:", [(n['conjunto'], n['periodo']) for n in nuevos])
