"""
Robot BANCA de Ámbar: lee la API de Estadísticas del Sistema Financiero v2 de la Superintendencia de
Bancos (https://desarrollador.sb.gob.do, plan «Analista», clave en el secreto SB_API_KEY) y arma cuatro
archivos de series mensuales desde 2012, para que el navegador baje solo lo que se abre:

  banca.json.gz      indicadores del sistema, balance, estado de resultados completo, cartera y captaciones
  banca_ent.json.gz  balance y resultados por entidad, sucursales de subagentes por entidad
  banca_ind.json.gz  los indicadores financieros que publica la SB, por entidad
  banca_det.json.gz  cartera por riesgo, provincia, región, género y facilidad; captaciones por provincia,
                     persona y sector del depositante; inversiones; morosidad estresada; provisiones;
                     solvencia por componentes; operaciones de subagentes bancarios

Se usan solo consultas ya agregadas por entidad (no los microdatos por préstamo). La historia se baja por
años y por «familias» de consultas, guardando el avance después de cada tramo; si una corrida se queda sin
tiempo, la siguiente sigue donde quedó. Antes de bajar nada se compara el último mes publicado con un
archivo diminuto de estado (estado/banca_ult.txt), así que una corrida sin mes nuevo cuesta 1 consulta y
casi nada de egress. El cortafuegos de la SB rechaza el agente genérico de python-requests: las llamadas
se identifican abiertamente como Ámbar.

Uso: python scripts/banca.py [--no-subir] [--forzar] [--completo]
"""
import datetime, gzip, hashlib, json, os, re, sys, time, unicodedata
from collections import defaultdict
import requests

API = "https://apis.sb.gob.do/estadisticas/v2/"
INICIO = "2012-01"
SUB_INICIO = "2024-01"  # subagentes: más de 400 mil filas por mes; se guarda desde 2024
VER = 2
TIPOS = {"BM": "Bancos múltiples", "BAyC": "Bancos de ahorro y crédito", "AAyP": "Asociaciones de ahorros y préstamos",
         "CC": "Corporaciones de crédito"}
CORTO = {"BM": "BM", "BAyC": "BAC", "AAyP": "AAyP", "CC": "CC"}
FAM = ["base", "ext", "sub"]
S = requests.Session()
S.headers.update({"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
LLAMADAS = [0]
TOPE = [float("inf")]


def sin(s):
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")[:40]


def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def cap1(s):
    s = re.sub(r"^[a-z]\)\s*", "", str(s or "").strip())
    return s[:1].upper() + s[1:].lower() if s.isupper() else s


PROV = {"san pedro de macoris": "San Pedro de Macorís", "samana": "Samaná", "maria trinidad sanchez": "María Trinidad Sánchez", "sanchez ramirez": "Sánchez Ramírez",
        "monsenor nouel": "Monseñor Nouel", "san jose de ocoa": "San José de Ocoa", "elias pina": "Elías Piña", "bahoruco": "Bahoruco", "dajabon": "Dajabón",
        "barahona": "Barahona", "san cristobal": "San Cristóbal", "monte plata": "Monte Plata", "independencia": "Independencia", "santiago rodriguez": "Santiago Rodríguez"}


def prov(s):
    s = str(s or "").strip()
    if not s: return "Sin provincia"
    k = sin(s)
    if k in PROV: return PROV[k]
    return " ".join(w if w in ("de", "del", "la", "el") and i else w.capitalize() for i, w in enumerate(s.lower().split()))


def bajar(ruta, **q):
    q = {k: v for k, v in q.items() if v}
    out, pag = [], 1
    while True:
        if time.time() > TOPE[0]: raise TimeoutError("se pasó del tiempo máximo de la corrida")
        for intento in range(4):
            try:
                r = S.get(API + ruta, params={**q, "registros": 5000, "paginas": pag}, timeout=(20, 150))
                LLAMADAS[0] += 1
                if r.status_code == 429: time.sleep(20 * (intento + 1)); continue
                if r.status_code >= 500: time.sleep(5 * (intento + 1)); continue
                break
            except requests.RequestException:
                time.sleep(5 * (intento + 1))
        else:
            raise RuntimeError(f"{ruta}: sin respuesta")
        if r.status_code == 404: return out
        try: d = r.json()
        except ValueError: raise RuntimeError(f"{ruta}: respuesta no válida ({r.status_code})")
        if isinstance(d, dict):
            m = str(d.get("Message") or d.get("message") or "") or f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:300]}"
            if "tipo de entidad incorrecto" in m or "No se ha encontrado" in m: return out
            raise RuntimeError(f"{ruta}: {m}")
        out += d
        info = json.loads(r.headers.get("x-pagination") or "{}")
        if not info.get("HasNext") or not d: return out
        pag += 1
        time.sleep(0.6)  # 120 llamadas/minuto en el plan Analista


def tramo(desde, hasta, fams, ENT):
    """Baja un tramo de meses para las familias pedidas y devuelve A[clave][periodo] = valor."""
    A = defaultdict(dict)
    W = defaultdict(lambda: defaultdict(float))
    U = {}  # valores únicos por (entidad, clave, periodo) para no sumar dos veces filas repetidas

    def suma(k, p, v):
        if v is not None: A[k][p] = A[k].get(p, 0) + v

    def pon(k, p, v):
        if v is not None: A[k][p] = v

    def unico(e, k, p, v):
        if v is None or (e, k, p) in U: return
        U[(e, k, p)] = 1; suma(k, p, v)

    q = dict(periodoInicial=desde, periodoFinal=hasta)
    for t in TIPOS:
        def ent(e):
            if e and e != "TODOS": ENT[e] = t
            return e
        if "base" in fams:
            for x in bajar("estados/situacion/eif", tipoEntidad=t, **q):
                e, p, v = ent(x.get("entidad")), x["periodo"], num(x.get("valor"))
                if e == "TODOS" or v is None: continue
                c1, c2, c3 = x.get("conceptoNivel1"), x.get("conceptoNivel2"), x.get("conceptoNivel3")
                if c3 != "TODOS" or c1 in ("Cuentas de orden", "Cuentas contingentes"): continue
                v /= 1e6
                suma("bal|" + (c1 if c2 == "TODOS" else c1 + " · " + c2), p, v)
                if c2 == "TODOS" and c1 in ("Activos", "Patrimonio", "Pasivos"): suma("e_" + c1[:3].lower() + "|" + e, p, v)
                # «Depósitos del público» (manual de contabilidad 2022) se llamaba «Obligaciones con el público» hasta dic-2021
                if c1 == "Pasivos" and c2 in ("Depósitos del público", "Obligaciones con el público"): suma("e_dep|" + e, p, v)
            for x in bajar("carteras/creditos/tipo", tipoEntidad=t, **q):
                e, p = ent(x.get("entidad")), x["periodo"]
                if e == "TODOS": continue
                d = num(x.get("deuda")) or 0
                tc = {"Créditos Hipotecarios": "Créditos hipotecarios", "Tarjetas de créditos": "Tarjetas de crédito"}.get(x.get("tipoCartera"), x.get("tipoCartera") or "Otros")
                for s in (tc, "Total"):
                    suma("car_tipo|" + s, p, d / 1e6)
                    W["tas|" + s][p] += num(x.get("tasaPorDeuda")) or 0
                    W["dt|" + s][p] += d
                    W["ven|" + s][p] += num(x.get("deudaVencida")) or 0
                suma("car_ent|" + TIPOS[t], p, d / 1e6)
                suma("e_car|" + e, p, d / 1e6)
            for x in bajar("carteras/creditos/moneda", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                suma("car_mon|" + (x.get("tipoMoneda") or "Otra"), x["periodo"], (num(x.get("deuda")) or 0) / 1e6)
            for x in bajar("carteras/creditos/sectores-economicos", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                s = re.sub(r"^[A-Z0-9]{1,2}\s*-\s*", "", x.get("sectorEconomico") or "").strip()
                s = "No aplica / sin sector" if not s or sin(s) == "no aplica" else s[:1] + s[1:].lower()
                suma("car_sec|" + s, x["periodo"], (num(x.get("deuda")) or 0) / 1e6)
            for x in bajar("captaciones/moneda", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                p, b = x["periodo"], num(x.get("balance")) or 0
                ins = (x.get("instrumentoCaptacion") or "Otros").capitalize()
                dv = {"PESO DOMINICANO": "Pesos dominicanos", "DÓLAR ESTADOUNIDENSE": "Dólares estadounidenses", "EURO": "Euros"}.get(x.get("divisa"), cap1(x.get("divisa") or "Otra"))
                suma("cap|" + ins, p, b / 1e6); suma("cap|Total", p, b / 1e6); suma("cap_mon|" + dv, p, b / 1e6)
                if dv == "Pesos dominicanos":
                    W["ctas|" + ins][p] += num(x.get("tasaPrimedioPonderadoPorBalance")) or 0
                    W["cbal|" + ins][p] += b
        if "ext" in fams:
            for x in bajar("estados/resultados/eif", tipoEntidad=t, **q):  # acumulado en el año
                e, p, v = ent(x.get("entidad")), x["periodo"], num(x.get("valor"))
                if e == "TODOS" or v is None: continue
                lv = [x.get(f"conceptoNivel{i}") for i in range(1, 8)]
                while lv and lv[-1] == "TODOS": lv.pop()
                ruta = []
                for n in lv:
                    if not ruta or ruta[-1] != n: ruta.append(n)
                if not ruta or ruta[0] != "Resultado del ejercicio": continue
                v /= 1e6
                unico(e, "res|" + " > ".join(ruta), p, v)
                k = {"Resultado del ejercicio": "e_uti", "Margen financiero bruto": "e_mfb", "Margen financiero neto": "e_mfn",
                     "Gastos operativos": "e_gop", "Comisiones por servicios": "e_com", "Provisiones para cartera de créditos": "e_pro",
                     "Ingresos financieros": "e_ifi", "Resultado antes del impuesto": "e_rai"}.get(ruta[-1])
                if k: unico(e, k + "|" + e, p, v)
            for x in bajar("indicadores/financieros", tipoEntidad=t, **q):
                e = ent(x.get("entidad"))
                if e == "TODOS" or x.get("tipoIndicador") == "Volumen": continue
                pon(f"ind|{x.get('tipoIndicador')}|{x.get('indicador')}|{x.get('unidad') or ''}|{e}", x["periodo"], num(x.get("valor")))
            for x in bajar("carteras/creditos/clasificacion-riesgo", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                suma("car_rie|" + (x.get("clasificacionRiesgo") or "Sin clasificar"), x["periodo"], (num(x.get("deuda")) or 0) / 1e6)
            for x in bajar("carteras/creditos/genero", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                g = {"Género femenino": "Mujeres", "Género masculino": "Hombres", "No aplica": "Empresas (no aplica)"}.get(x.get("genero"), x.get("genero") or "Otro")
                p, d = x["periodo"], num(x.get("deuda")) or 0
                suma("car_gen|" + g, p, d / 1e6); W["gt|" + g][p] += num(x.get("tasaPorDeuda")) or 0; W["gd|" + g][p] += d
            for x in bajar("carteras/creditos/facilidad", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                suma("car_fac|" + cap1(x.get("facilidad") or "Otra"), x["periodo"], (num(x.get("deuda")) or 0) / 1e6)
            for x in bajar("carteras/creditos/localidad", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                p, d = x["periodo"], (num(x.get("deuda")) or 0) / 1e6
                suma("car_prov|" + prov(x.get("provincia")), p, d)
                suma("car_reg|" + ((x.get("region") or "").replace("Región ", "") or "Sin región"), p, d)
            for x in bajar("captaciones/localidad", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                p, b = x["periodo"], (num(x.get("balance")) or 0) / 1e6
                suma("cap_prov|" + prov(x.get("provincia")), p, b)
                suma("cap_reg|" + ((x.get("region") or "").replace("Región ", "") or "Sin región"), p, b)
                suma("cap_per|" + {"Persona física": "Personas físicas", "Persona jurídica": "Personas jurídicas"}.get(x.get("persona"), x.get("persona") or "Otra"), p, b)
            for x in bajar("captaciones/sector-depositante", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                p, b = x["periodo"], (num(x.get("balance")) or 0) / 1e6
                for c in ("publicoPrivado", "residenteNoResidente", "financieroNoFinanciero"):
                    suma("cap_dep|" + cap1(x.get(c) or "Sin clasificar"), p, b)
            for x in bajar("carteras/creditos/inversiones", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS" or x.get("clasificacionCuentas") == "TODOS": continue
                p, v = x["periodo"], (num(x.get("valor")) or 0) / 1e6
                suma("inv_con|" + (x.get("contraparte") or "Sin clasificar").replace(" R. D.", ""), p, v)
                suma("inv_ins|" + (x.get("instrumentoMedio") or "Sin clasificar"), p, v)
                suma("inv_mon|" + cap1(x.get("moneda") or "Sin clasificar"), p, v)
            for x in bajar("indicadores/morosidad-estresada", tipoEntidad=t, **q):
                if x.get("entidad") != "TODOS": continue
                p = x["periodo"]
                for c, n in (("vencido", "Cartera vencida"), ("cobranza", "En cobranza judicial"), ("reestructuradoRea", "Reestructurada (REA)"),
                             ("reestructuradoTemporal", "Reestructurada temporal"), ("castigos", "Castigos"), ("adjudicado", "Bienes adjudicados"),
                             ("carteraTotal", "Cartera total")):
                    suma("mor_est|" + n, p, (num(x.get(c)) or 0) / 1e6)
            for x in bajar("indicadores/riesgo-credito", tipoEntidad=t, **q):
                if x.get("entidad") != "TODOS": continue
                p = x["periodo"]
                tc = {"Créditos Hipotecarios": "Créditos hipotecarios", "Tarjetas de créditos": "Tarjetas de crédito"}.get(x.get("tipoCartera"), x.get("tipoCartera") or "Otros")
                for s in (tc, "Total"):
                    suma("prov_req|" + s, p, (num(x.get("provisionesRequerida")) or 0) / 1e6)
                    W["pv|" + s][p] += num(x.get("deudaVencida")) or 0
                    W["pp|" + s][p] += num(x.get("provisionesRequerida")) or 0
            for x in bajar("solvencia/componentes", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS" or x.get("unidad") == "%": continue
                suma("solv|" + (x.get("componente") or "Otro"), x["periodo"], num(x.get("valor")))
            for x in bajar("subagentes/actividad-economica", tipoEntidad=t, **q):
                e = ent(x.get("entidad"))
                if e == "TODOS" or x.get("provincia") != "TODOS" or x.get("actividadEconomica") != "TODOS": continue
                v = num(x.get("cantidadSucursales"))
                unico(e, "e_suc|" + e, x["periodo"], v); unico(e, "sub_suc|Total", x["periodo"], v)
        if "sub" in fams and hasta >= SUB_INICIO:
            filas = bajar("subagentes/operaciones", tipoEntidad=t, periodoInicial=max(desde, SUB_INICIO), periodoFinal=hasta)
            hay_todos = {x["periodo"] for x in filas if x.get("actividadEconomica") == "TODOS"}
            for x in filas:  # si la SB trae filas «TODOS» por actividad, se usan solo esas (evita doble conteo)
                p = x["periodo"]
                if x.get("entidad") == "TODOS" or x.get("productoServicio") not in ("TODOS", None): continue
                if (x.get("actividadEconomica") == "TODOS") != (p in hay_todos): continue
                tt = x.get("tipoTransaccion") or "Otras"
                if tt == "TODOS": continue
                v, c = num(x.get("valorTransado")) or 0, num(x.get("cantidadTransacciones")) or 0
                suma("sub_val|" + tt, p, v / 1e6); suma("sub_can|" + tt, p, c / 1e3)
                if x.get("provincia") in ("TODOS", None, ""):
                    suma("sub_reg|" + (x.get("region") or "Sin región").capitalize(), p, v / 1e6)
    for s in {k.split("|", 1)[1] for k in W if k.startswith("dt|")}:
        for p, d in W["dt|" + s].items():
            if d: pon("car_tasa|" + s, p, W["tas|" + s][p] / d); pon("car_mora|" + s, p, 100 * W["ven|" + s][p] / d)
    for s in {k.split("|", 1)[1] for k in W if k.startswith("cbal|")}:
        for p, b in W["cbal|" + s].items():
            if b > 0: pon("cap_tasa|" + s, p, W["ctas|" + s][p] / b)
    for s in {k.split("|", 1)[1] for k in W if k.startswith("gd|")}:
        for p, d in W["gd|" + s].items():
            if d: pon("car_gen_tasa|" + s, p, W["gt|" + s][p] / d)
    for s in {k.split("|", 1)[1] for k in W if k.startswith("pv|")}:
        for p, v in W["pv|" + s].items():
            if v: pon("cobert|" + s, p, 100 * W["pp|" + s][p] / v)
    return A


def construir(H, ENT):
    """Arma los cuatro archivos para la terminal. Series compactas: p0 (primer mes) + v (mes a mes, null si falta)."""
    P = sorted({p for d in H.values() for p in d})
    def serie(k, n, u, lv=0, sid=None):
        d = H.get(k, {})
        ps = [p for p in P if d.get(p) is not None]
        if not ps: return None
        i0, i1 = P.index(ps[0]), P.index(ps[-1])
        return {"id": (sid or (k.split("|", 1)[0] + "_" + slug(k.split("|", 1)[1])))[:60], "n": n, "u": u, "lv": lv,
                "p0": P[i0], "v": [round(d[p], 4) if d.get(p) is not None else None for p in P[i0:i1 + 1]]}
    def claves(pre): return sorted(k[len(pre) + 1:] for k in H if k.startswith(pre + "|"))
    def ult_v(k):
        d = H.get(k, {}); return d[max(d)] if d else 0
    def orden(pre, ks, fijo=()):
        return sorted(ks, key=lambda s: (s not in fijo, fijo.index(s) if s in fijo else 0, -(ult_v(pre + "|" + s) or 0)))
    OUT = {"banca": [], "banca_ent": [], "banca_ind": [], "banca_det": []}
    def grupo(arch, gid, n, S0, meds, dflt=None, sub=None, nota=None):
        S0 = [s for s in S0 if s]
        if not S0: return
        g = {"id": gid, "n": n, "f": "m", "series": S0, "meds": meds, "dm": "niv", "def": dflt or [S0[0]["id"]]}
        if sub: g["sub"] = sub
        if nota: g["nota"] = nota
        OUT[arch].append(g)
    STK, PCT, FLU = ["niv", "yoy", "pop"], ["niv", "dif"], ["niv", "yoy"]
    def simple(arch, pre, n, u, meds, total=None, lv_resto=0, fijo=()):
        ks = orden(pre, claves(pre), fijo)
        S0 = ([serie(pre + "|" + total, total, u)] if total and total in ks else []) + [serie(pre + "|" + s, s, u, lv_resto if total else 0) for s in ks if s != total]
        grupo(arch, pre, n, S0, meds)
    # ---- principal ----
    for k, n, u in [("activos", "Activos totales", "MM DOP"), ("cartera", "Cartera de créditos", "MM DOP"), ("solvencia", "Índice de solvencia", "%"),
                    ("morosidad", "Índice de morosidad", "%"), ("roa", "ROA (rentabilidad de los activos)", "%"), ("tasaActiva", "Tasa activa promedio ponderada", "%"),
                    ("tasaPasiva", "Tasa pasiva promedio ponderada", "%"), ("margen", "Margen de intermediación (activa − pasiva)", "p.p.")]:
        grupo("banca", "sis_" + k, n + " · sistema financiero", [serie("sis|" + k, n, u, sid="sis_" + slug(k))], STK if u == "MM DOP" else PCT)
    # Manual de contabilidad 2022 de la SB: las cuentas cambiaron de nombre en ene-2022. Se une cada cuenta vieja con
    # su equivalente nueva para tener una sola serie desde 2012 (los periodos no se solapan).
    REN = {"Pasivos · Obligaciones con el público": "Pasivos · Depósitos del público",
           "Pasivos · Depósitos de instituciones financieras del paìs y del exterior": "Pasivos · Depósitos de entidades financieras del país y del exterior",
           "Pasivos · Obigaciones subordinadas": "Pasivos · Obligaciones asimilables de capital",
           "Pasivos · Valores en Circulación": "Pasivos · Valores en circulación",
           "Activos · Fondos disponibles": "Activos · Efectivo y equivalentes de efectivo",
           "Activos · Propiedad, muebles y equipos": "Activos · Propiedades, muebles y equipos, neto",
           "Activos · Inversiones en acciones": "Activos · Participaciones en otras sociedades",
           "Activos · Bienes recibidos en recuperaciòn de créditos": "Activos · Bienes recibidos en recuperación de crédito, neto",
           "Pasivos · Fondos Interbancarios": "Pasivos · Fondos interbancarios"}
    for viejo, nuevo in REN.items():
        a_, b_ = H.get("bal|" + viejo), H.get("bal|" + nuevo)
        if a_ is None: continue
        m_ = dict(a_); m_.update({p: v for p, v in (b_ or {}).items() if v is not None})
        H["bal|" + nuevo] = m_; del H["bal|" + viejo]
    bal = claves("bal")
    grupo("banca", "bal", "Balance del sistema financiero (MM DOP)",
          [serie("bal|" + s, s.split(" · ")[-1], "MM DOP", 0 if " · " not in s else 1) for s in
           sorted(bal, key=lambda s: ({"Activos": 0, "Pasivos": 1, "Patrimonio": 2}.get(s.split(" · ")[0], 3), s.split(" · ")[0], " · " in s, -ult_v("bal|" + s)))], STK,
          nota="En enero de 2022 entró en vigor el nuevo manual de contabilidad de la SB: varias cuentas cambiaron de nombre y Ámbar las une en una sola serie (p. ej. «Obligaciones con el público» → «Depósitos del público»). El manual también reclasificó parte de los valores en circulación (certificados) como depósitos del público, por eso esas dos series saltan en ene-2022. Para comparar sin ese salto, usa «Captaciones» (total).")
    res = set(claves("res"))
    if res:
        def dfs(pref):
            hijos = sorted([r for r in res if r.startswith(pref + " > ") and r.count(" > ") == pref.count(" > ") + 1], key=lambda r: -abs(ult_v("res|" + r) or 0))
            out = [pref]
            for h in hijos: out += dfs(h)
            return out
        arbol = dfs("Resultado del ejercicio") if "Resultado del ejercicio" in res else sorted(res)
        grupo("banca", "res", "Estado de resultados del sistema financiero (acumulado en el año, MM DOP)",
              [serie("res|" + r, ("Utilidad neta (resultado del ejercicio)" if r == "Resultado del ejercicio" else r.split(" > ")[-1]), "MM DOP",
                     min(r.count(" > "), 4), sid="res_" + hashlib.md5(r.encode()).hexdigest()[:8]) for r in arbol], FLU)
    simple("banca", "car_tipo", "Cartera de créditos por tipo (MM DOP)", "MM DOP", STK, "Total", 1)
    simple("banca", "car_tasa", "Tasa promedio ponderada de la cartera por tipo (%)", "%", PCT, "Total", 1)
    simple("banca", "car_mora", "Cartera vencida / cartera total, por tipo (%)", "%", PCT, "Total", 1)
    simple("banca", "car_mon", "Cartera de créditos por moneda (MM DOP)", "MM DOP", STK)
    simple("banca", "car_sec", "Cartera de créditos por sector económico (MM DOP)", "MM DOP", STK)
    simple("banca", "car_ent", "Cartera de créditos por tipo de entidad (MM DOP)", "MM DOP", STK)
    simple("banca", "cap", "Captaciones por instrumento (MM DOP)", "MM DOP", STK, "Total", 1)
    simple("banca", "cap_mon", "Captaciones por moneda (MM DOP equivalentes)", "MM DOP", STK)
    grupo("banca", "cap_tasa", "Tasa promedio ponderada de las captaciones en pesos por instrumento (%)",
          [serie("cap_tasa|" + s, s, "%") for s in sorted(claves("cap_tasa"), key=lambda s: -(ult_v("cap|" + s) or 0))], PCT)
    # ---- por entidad ----
    vivas = {e for e in ENT if H.get("e_act|" + e) and P and max(H["e_act|" + e]) >= P[-1][:4] + "-01"}
    def por_ent(arch, pre, n, u, meds, sub=None, gid=None):
        ks = sorted(claves(pre), key=lambda e: (e.split("|")[-1] not in vivas, -(ult_v("e_act|" + e.split("|")[-1]) or 0)))
        gid = gid or pre.replace("e_", "ent_")
        S0 = [serie(pre + "|" + e, f"{e.split('|')[-1]} ({CORTO.get(ENT.get(e.split('|')[-1]), '')})".replace(" ()", ""), u,
                    sid=gid + "_" + slug(e.split("|")[-1])) for e in ks]
        S0 = [s for s in S0 if s]
        if S0: grupo(arch, gid, n, S0, meds, dflt=[s["id"] for s in S0[:5]], sub=sub,
                     nota="Hasta dic-2021 la cuenta se llamaba «Obligaciones con el público»; desde ene-2022 (nuevo manual de contabilidad) incluye además certificados que antes iban en valores en circulación, por eso la serie salta ese mes." if pre == "e_dep" else None)
    for pre, n, meds in [("e_act", "Activos por entidad (MM DOP)", STK), ("e_car", "Cartera de créditos por entidad (MM DOP)", STK),
                         ("e_dep", "Depósitos del público por entidad (MM DOP)", STK), ("e_pat", "Patrimonio por entidad (MM DOP)", STK),
                         ("e_uti", "Utilidad neta por entidad (acumulada en el año, MM DOP)", FLU), ("e_rai", "Utilidad antes de impuesto por entidad (acumulada, MM DOP)", FLU),
                         ("e_ifi", "Ingresos financieros por entidad (acumulados, MM DOP)", FLU), ("e_mfb", "Margen financiero bruto por entidad (acumulado, MM DOP)", FLU),
                         ("e_mfn", "Margen financiero neto por entidad (acumulado, MM DOP)", FLU), ("e_com", "Comisiones por servicios por entidad (acumuladas, MM DOP)", FLU),
                         ("e_gop", "Gastos operativos por entidad (acumulados, MM DOP)", FLU), ("e_pro", "Provisiones para cartera por entidad (acumuladas, MM DOP)", FLU)]:
        por_ent("banca_ent", pre, n, "MM DOP", meds)
    por_ent("banca_ent", "e_suc", "Sucursales de subagentes bancarios por entidad", "unidades", STK)
    inds = {}
    for k in H:
        if k.startswith("ind|"):
            _, tipo, nom, uni, e = k.split("|", 4); inds[(tipo, nom, uni)] = 1
    for (tipo, nom, uni) in sorted(inds):
        u = "%" if uni == "%" else ("veces" if sin(uni) == "veces" else "MM DOP" if "MM" in uni else uni)
        por_ent("banca_ind", f"ind|{tipo}|{nom}|{uni}", f"{nom} ({uni})" if uni and uni != "%" else nom, u, PCT if u in ("%", "veces") else STK,
                sub=tipo, gid="ind_" + slug(nom)[:44])
    # ---- detalle ----
    tot = H.get("car_tipo|Total", {})
    for s in claves("car_rie"):
        for p, v in H["car_rie|" + s].items():
            if tot.get(p): H.setdefault("car_riep|" + s, {})[p] = 100 * v / tot[p]
    R6 = ("A", "B", "C", "D1", "D2", "E")
    simple("banca_det", "car_rie", "Cartera de créditos por clasificación de riesgo (MM DOP)", "MM DOP", STK, fijo=R6)
    simple("banca_det", "car_riep", "Cartera por clasificación de riesgo (% de la cartera)", "%", PCT, fijo=R6)
    simple("banca_det", "car_prov", "Cartera de créditos por provincia (MM DOP)", "MM DOP", STK)
    simple("banca_det", "car_reg", "Cartera de créditos por región (MM DOP)", "MM DOP", STK)
    simple("banca_det", "car_gen", "Cartera de créditos por género del deudor (MM DOP)", "MM DOP", STK)
    simple("banca_det", "car_gen_tasa", "Tasa promedio ponderada por género del deudor (%)", "%", PCT)
    simple("banca_det", "car_fac", "Cartera de créditos por tipo de facilidad (MM DOP)", "MM DOP", STK)
    simple("banca_det", "cap_prov", "Captaciones por provincia (MM DOP)", "MM DOP", STK)
    simple("banca_det", "cap_reg", "Captaciones por región (MM DOP)", "MM DOP", STK)
    simple("banca_det", "cap_per", "Captaciones por tipo de persona (MM DOP)", "MM DOP", STK)
    simple("banca_det", "cap_dep", "Captaciones por sector del depositante (MM DOP)", "MM DOP", STK)
    simple("banca_det", "inv_con", "Cartera de inversiones por contraparte (MM DOP)", "MM DOP", STK)
    simple("banca_det", "inv_ins", "Cartera de inversiones por instrumento (MM DOP)", "MM DOP", STK)
    simple("banca_det", "inv_mon", "Cartera de inversiones por moneda (MM DOP)", "MM DOP", STK)
    simple("banca_det", "mor_est", "Morosidad estresada: componentes (MM DOP)", "MM DOP", STK, "Cartera total", 1)
    simple("banca_det", "prov_req", "Provisiones requeridas por tipo de cartera (MM DOP)", "MM DOP", STK, "Total", 1)
    simple("banca_det", "cobert", "Cobertura: provisiones requeridas / cartera vencida (%)", "%", PCT, "Total", 1)
    simple("banca_det", "solv", "Solvencia: componentes del capital (MM DOP)", "MM DOP", STK)
    simple("banca_det", "sub_val", "Subagentes bancarios: valor de las operaciones por tipo (MM DOP)", "MM DOP", STK)
    simple("banca_det", "sub_can", "Subagentes bancarios: cantidad de operaciones por tipo (miles)", "miles", STK)
    simple("banca_det", "sub_reg", "Subagentes bancarios: valor de las operaciones por región (MM DOP)", "MM DOP", STK)
    simple("banca_det", "sub_suc", "Subagentes bancarios: sucursales", "unidades", STK)
    return OUT


def main():
    K = os.environ.get("SB_API_KEY")
    if not K: raise SystemExit("Falta SB_API_KEY.")
    S.headers["Ocp-Apim-Subscription-Key"] = K
    subir = "--no-subir" not in sys.argv
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if subir: import supa
    os.makedirs("data/out", exist_ok=True)
    pr = None
    for i in range(3):
        try: pr = bajar("indicadores/principales", periodoInicial=INICIO); break
        except RuntimeError as e:
            print("Aviso: la API de la Superintendencia no respondió bien:", e, "· reintento", i + 1); time.sleep(60)
    if not pr:
        print("Banca: la API de la Superintendencia no está disponible ahora; se conserva la data anterior."); return
    ult = max(x["periodo"] for x in pr)
    marca = f"{ult}|v{VER}"
    # 1) estado diminuto: si el último mes y la versión coinciden, no se baja nada más (casi cero egress)
    if subir and "--forzar" not in sys.argv and "--completo" not in sys.argv and supa.bajar_archivo("estado/banca_ult.txt", "data/banca_ult.txt"):
        if open("data/banca_ult.txt").read().strip() == marca:
            print("Banca: sin mes nuevo en la Superintendencia (último", ult + ")."); return
    C = None
    if subir and "--completo" not in sys.argv and supa.bajar_archivo("estado/banca_cache.json.gz", "data/banca_cache.json.gz"):
        try: C = json.loads(gzip.decompress(open("data/banca_cache.json.gz", "rb").read()))
        except Exception: C = None
    C = C or {}
    # "sub" (subagentes bancarios) es la consulta más lenta de la API de la SB: si un tramo se pasa del tiempo
    # 3 corridas seguidas, se deja de pedir (y se avisa) para no repetir la misma corrida de 55 minutos sin fin
    # ni bajar el caché de 4 MB cada vez. Se reactiva con --completo o borrando "sin_sub" del caché.
    SUBMES = bool(os.environ.get("BANCA_SUB_MES"))  # corrida manual: subagentes mes por mes
    if C.get("sin_sub") and not SUBMES:
        globals()["FAM"] = [f for f in FAM if f != "sub"]
        print("Banca: subagentes desactivados (la API no responde a tiempo; ver estado/banca_cache).")
    H, ENT = C.get("A", {}), C.get("ent", {})
    anos = C.get("anos", {})
    if isinstance(anos, list): anos = {"base": anos}  # caché de la versión 1: lo bajado sirve para la familia base
    for f in FAM: anos.setdefault(f, [])
    if C.get("v") != VER: C["ult"] = None  # versión nueva: rehacer los meses recientes con todas las consultas
    TODOS_A = [str(y) for y in range(int(INICIO[:4]), int(ult[:4]) + 1)]
    if not C.get("rehacer_dep"):  # depósitos por entidad antes de 2022 (nombre viejo de la cuenta): rebajar la familia base 2012–2021
        anos["base"] = [a for a in anos.get("base", []) if a >= "2022"]; C["rehacer_dep"] = 1
    SUBY = [y for y in TODOS_A if y >= SUB_INICIO[:4]]
    y, m = map(int, ult.split("-")); m -= 3
    while m < 1: m += 12; y -= 1
    reciente = (max(INICIO, f"{y}-{m:02d}"), ult)
    rec = C.get("rec") if (C.get("rec") or {}).get("ult") == ult else {"ult": ult, "fams": []}
    tramos = [] if C.get("ult") == ult else [(reciente, set(FAM) - set(rec["fams"]))]
    tramos = [t for t in tramos if t[1]]
    trim = C.setdefault("trim", [])  # trimestres de la historia de "ext" ya bajados (p. ej. "2025-07")
    for a in sorted(TODOS_A, reverse=True):
        fams = {f for f in FAM if a not in anos[f] and (f != "sub" or a in SUBY)}
        if "ext" in fams:
            # la historia de "ext" va por trimestres: un año entero de consultas por localidad no responde a tiempo
            fams.discard("ext")
            for q in (10, 7, 4, 1):
                d = f"{a}-{q:02d}"
                if d > ult or d in trim: continue
                tramos.append(((d, min(f"{a}-{q + 2:02d}", ult)), {"ext"}))
        if fams: tramos.append(((f"{a}-01", min(f"{a}-12", ult)), fams))
    LIM = time.time() + 60 * float(os.environ.get("BANCA_MIN", "12"))
    TOPE[0] = LIM + 8 * 60

    for x in pr:  # indicadores principales: la serie completa en una sola llamada
        p = x["periodo"]
        if num(x.get("activos")): H.setdefault("sis|activos", {})[p] = round(num(x["activos"]) / 1e6, 4)
        if num(x.get("montoCarteraCredito")) is not None: H.setdefault("sis|cartera", {})[p] = round(num(x["montoCarteraCredito"]), 4)
        for k in ("solvencia", "morosidad", "roa", "tasaActiva", "tasaPasiva", "margen"):
            v = num(x.get(k))
            if v: H.setdefault("sis|" + k, {})[p] = round(v, 4)  # la SB publica 0 cuando aún no tiene el dato
            else: H.get("sis|" + k, {}).pop(p, None)
    for k in [k for k in H if k.startswith(("e_roe|", "e_roa|", "e_mor|", "e_sol|", "e_efi|", "e_liq|", "res|Utilidad"))]:
        del H[k]  # claves de la versión 1 que ahora vienen en los indicadores y el estado de resultados completos

    def guardar():
        C.update({"A": H, "ent": ENT, "anos": anos, "v": VER})
        open("data/banca_cache.json.gz", "wb").write(gzip.compress(json.dumps(C, separators=(",", ":")).encode(), 9))
        if subir: supa.subir_archivo("data/banca_cache.json.gz", "estado/banca_cache.json.gz")

    BASE = ("bal|", "car_tipo|", "car_mon|", "car_sec|", "car_ent|", "car_tasa|", "car_mora|", "cap|", "cap_mon|", "cap_tasa|", "e_act|", "e_pas|", "e_pat|", "e_dep|", "e_car|")
    def familia(k):
        if k.startswith("sis|"): return None
        if k.startswith(BASE): return "base"
        if k.startswith(("sub_val|", "sub_can|", "sub_reg|")): return "sub"
        return "ext"
    solo = set((os.environ.get("BANCA_FAM") or ",".join(FAM)).split(","))  # para pruebas: limitar familias
    tramos = [((a, b), {f}) for (a, b), fs in tramos for f in FAM if f in fs and f in solo]
    # Prioridad: primero base y ext (recientes e historia), al final "sub" (subagentes), que es la consulta
    # más lenta de la API: si va primero se come la corrida entera y la historia de ext nunca avanza.
    PRI = {"base": 0, "ext": 1, "sub": 2}
    tramos.sort(key=lambda t: (PRI.get(next(iter(t[1])), 9), t[0] != reciente, [-int(c) for c in t[0][0].replace("-", "")[:6]]))
    if SUBMES:
        # cada mes es una consulta aparte: más llamadas, pero cada una responde dentro del tiempo
        hechos_m = set(C.setdefault("sub_mes", []))
        tramos = [((p, p), {"sub"}) for y in sorted(SUBY, reverse=True) if y not in anos["sub"]
                  for p in [f"{y}-{m:02d}" for m in range(12, 0, -1)] if SUB_INICIO <= p <= ult and p not in hechos_m]
        print("Banca: subagentes mes por mes, pendientes", len(tramos), flush=True)
    reciente_ok = set()
    for (a, b), fams in tramos:
        if time.time() > LIM:
            print("Banca: se acabó el tiempo de esta corrida; sigue en la próxima.", flush=True); break
        t0 = time.time()
        try: A = tramo(a, b, fams, ENT)
        except TimeoutError as e:
            print(f"Banca: el tramo {a}..{b} {sorted(fams)} no terminó ({e}); se guarda lo avanzado.", flush=True)
            if "sub" in fams:
                F = C.setdefault("fallos_sub", 0) + 1; C["fallos_sub"] = F
                if F >= 3:
                    C["sin_sub"] = True; globals()["FAM"] = [f for f in FAM if f != "sub"]
                    print("Banca: subagentes no responden a tiempo en 3 corridas; se dejan de pedir.", flush=True)
            break
        except Exception as e:
            print(f"Banca: el tramo {a}..{b} {sorted(fams)} falló ({e}); se reintenta en la próxima corrida.", flush=True); continue
        for k in list(H):
            if familia(k) in fams:
                for p in [p for p in H[k] if a <= p <= b]: del H[k][p]
        for k, d in A.items():
            H.setdefault(k, {}).update({p: round(v, 4) for p, v in d.items() if v is not None})
        if a.endswith("-01") and a[:4] == b[:4] and (b.endswith("-12") or b == ult):
            for f in fams:
                if a[:4] not in anos[f]: anos[f].append(a[:4])
        if fams == {"ext"} and (a, b) != reciente and a[5:7] in ("01", "04", "07", "10"):
            if a not in trim: trim.append(a)
            y = a[:4]
            if all(f"{y}-{q:02d}" in trim or f"{y}-{q:02d}" > ult for q in (1, 4, 7, 10)) and y not in anos["ext"]: anos["ext"].append(y)
        if SUBMES and fams == {"sub"} and a == b:
            C["sub_mes"] = sorted(set(C.get("sub_mes", [])) | {a}); C["fallos_sub"] = 0; C.pop("sin_sub", None)
            y = a[:4]
            if all(f"{y}-{m:02d}" in C["sub_mes"] or f"{y}-{m:02d}" > ult for m in range(1, 13)) and y not in anos["sub"]: anos["sub"].append(y)
            if all(p in C["sub_mes"] for p in [reciente[0], reciente[1]]):
                rec["fams"] = sorted(set(rec["fams"]) | {"sub"}); C["rec"] = rec
        if (a, b) == reciente:
            reciente_ok |= fams; rec["fams"] = sorted(set(rec["fams"]) | fams); C["rec"] = rec
        print(f"Banca: tramo {a}..{b} {sorted(fams)} listo en {time.time() - t0:.0f} s · llamadas {LLAMADAS[0]}", flush=True)
        guardar()
    pend = {f: [y for y in (SUBY if f == "sub" else TODOS_A) if y not in anos[f]] for f in FAM}
    completo = not any(pend.values())
    hecho_reciente = set(rec["fams"]) >= set(FAM)
    if completo and (hecho_reciente or C.get("ult") == ult): C["ult"] = ult
    guardar()
    if not completo: print("Banca: pendientes de la historia:", {f: v for f, v in pend.items() if v})

    OUT = construir(H, ENT)
    hechos = []
    for arch, G in OUT.items():
        print(f"  {arch}: {len(G)} grupos, {sum(len(g['series']) for g in G)} series")
        M = {"fuente": "Superintendencia de Bancos de la República Dominicana · API de Estadísticas del Sistema Financiero v2",
             "titulo": "Sistema financiero", "grupos": G, "ultimo": ult, "pendientes": {f: v for f, v in pend.items() if v},
             "tipos": TIPOS, "compacto": 1}
        if arch == "banca":
            M["entidades"] = {e: TIPOS[t] for e, t in sorted(ENT.items())}
            M["archivos"] = [{"g": "Superintendencia de Bancos", "t": "Portal de APIs (documentación y registro)", "p": "", "u": "https://desarrollador.sb.gob.do/", "x": "web"},
                             {"g": "Superintendencia de Bancos", "t": "SIMBAD · estadísticas del sistema financiero", "p": "", "u": "https://simbad.sb.gob.do/", "x": "web"}]
        M["hash"] = hashlib.sha1(json.dumps(G, sort_keys=True).encode()).hexdigest()
        M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
        crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
        out = f"data/out/{arch}.json"
        open(out, "wb").write(crudo); open(out + ".gz", "wb").write(gzip.compress(crudo, 9))
        print(f"  {arch}.json {len(crudo) // 1024} KB · comprimido {os.path.getsize(out + '.gz') // 1024} KB")
        hechos.append((arch, M["hash"]))
    print("Llamadas a la API:", LLAMADAS[0])
    if not subir: return
    prev = {}
    if supa.bajar_archivo("estado/banca_hash.json", "data/banca_hash.json"):
        try: prev = json.load(open("data/banca_hash.json"))
        except Exception: prev = {}
    for arch, h in hechos:
        if prev.get(arch) != h or "--forzar" in sys.argv:
            supa.subir_archivo(f"data/out/{arch}.json.gz", f"{arch}.json.gz"); prev[arch] = h; print("Subido", arch)
    json.dump(prev, open("data/banca_hash.json", "w")); supa.subir_archivo("data/banca_hash.json", "estado/banca_hash.json")
    # la marca "sin mes nuevo" solo se escribe con la historia completa; si no, la próxima corrida seguiría parada
    if C.get("ult") == ult and completo:
        open("data/banca_ult.txt", "w").write(marca); supa.subir_archivo("data/banca_ult.txt", "estado/banca_ult.txt")


if __name__ == "__main__":
    main()
