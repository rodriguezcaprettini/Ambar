"""
Robot BANCA de Ámbar: lee la API de Estadísticas del Sistema Financiero v2 de la Superintendencia de
Bancos (https://desarrollador.sb.gob.do, plan «Analista», clave en el secreto SB_API_KEY) y arma
data/out/banca.json con series mensuales desde 2012:

  · Indicadores principales del sistema (activos, cartera, solvencia, morosidad, ROA, tasas, margen)
  · Balance agregado (activos, cartera, inversiones, depósitos, patrimonio…) y utilidades
  · Cartera de créditos por tipo, moneda, sector económico y tipo de entidad; tasa y morosidad por tipo
  · Captaciones por instrumento y por moneda; tasa promedio ponderada en pesos
  · Por entidad: activos, cartera, depósitos, patrimonio, utilidad, ROE, ROA, morosidad, solvencia,
    eficiencia y liquidez

Se usan solo las consultas ya agregadas por entidad (no las de microdatos por préstamo, que pasan de
100 mil filas por mes). La primera corrida baja toda la historia; después solo los últimos 3 meses.
El cortafuegos de la SB rechaza el agente genérico de python-requests, así que las llamadas se
identifican abiertamente como Ámbar.

Uso: python scripts/banca.py [--no-subir] [--forzar] [--completo]
"""
import datetime, gzip, hashlib, json, os, re, sys, time, unicodedata
from collections import defaultdict
import requests

OUT = "data/out/banca.json"
API = "https://apis.sb.gob.do/estadisticas/v2/"
INICIO = "2012-01"
TIPOS = {"BM": "Bancos múltiples", "BAyC": "Bancos de ahorro y crédito", "AAyP": "Asociaciones de ahorros y préstamos",
         "CC": "Corporaciones de crédito"}
CORTO = {"BM": "BM", "BAyC": "BAC", "AAyP": "AAyP", "CC": "CC"}
IND = [("roe", "ROE (Rentabilidad del Patrimonio)", "ROE (rentabilidad del patrimonio)"),
       ("roa", "ROA (Rentabilidad de los Activos)", "ROA (rentabilidad de los activos)"),
       ("mor", "Índice de Morosidad", "Índice de morosidad"),
       ("sol", "Índice de Solvencia", "Índice de solvencia"),
       ("efi", "Indicador de Eficiencia", "Indicador de eficiencia"),
       ("liq", "Disponibilidades / Depósitos del Público", "Liquidez: disponibilidades / depósitos del público")]
S = requests.Session()
S.headers.update({"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
LLAMADAS = [0]
TOPE = [float("inf")]  # hora límite absoluta: ninguna consulta empieza después de esto


def sin(s):
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()


def bajar(ruta, **q):
    """Todas las páginas de una consulta (5000 filas por página)."""
    q = {k: v for k, v in q.items() if v}
    out, pag = [], 1
    while True:
        if time.time() > TOPE[0]: raise TimeoutError("se pasó del tiempo máximo de la corrida")
        for intento in range(4):
            try:
                r = S.get(API + ruta, params={**q, "registros": 5000, "paginas": pag}, timeout=(20, 120))
                LLAMADAS[0] += 1
                if r.status_code == 429: time.sleep(20 * (intento + 1)); continue
                if r.status_code >= 500: time.sleep(5 * (intento + 1)); continue
                break
            except requests.RequestException:
                time.sleep(5 * (intento + 1))
        else:
            raise RuntimeError(f"{ruta}: sin respuesta")
        try: d = r.json()
        except ValueError: raise RuntimeError(f"{ruta}: respuesta no válida ({r.status_code})")
        if isinstance(d, dict):
            if "tipo de entidad incorrecto" in str(d.get("Message", "")): return out
            raise RuntimeError(f"{ruta}: {d.get('Message')}")
        out += d
        info = json.loads(r.headers.get("x-pagination") or "{}")
        if not info.get("HasNext") or not d: return out
        if info.get("CurrentPage") == pag - 1:  # el parámetro de página no avanzó: evitar bucle
            raise RuntimeError(f"{ruta}: la paginación no avanza")
        pag += 1
        time.sleep(0.6)  # 120 llamadas/minuto en el plan Analista


def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def main():
    K = os.environ.get("SB_API_KEY")
    if not K: raise SystemExit("Falta SB_API_KEY.")
    S.headers["Ocp-Apim-Subscription-Key"] = K
    subir = "--no-subir" not in sys.argv
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
    os.makedirs("data/out", exist_ok=True)

    # 1) ¿hay mes nuevo? (una sola llamada, sin tipo de entidad)
    pr = bajar("indicadores/principales", periodoInicial=INICIO)
    ult = max(x["periodo"] for x in pr)
    C = None
    if subir and "--completo" not in sys.argv and supa.bajar_archivo("estado/banca_cache.json.gz", "data/banca_cache.json.gz"):
        try: C = json.loads(gzip.decompress(open("data/banca_cache.json.gz", "rb").read()))
        except Exception: C = None
    if not C: C = {"A": {}, "ent": {}, "ult": None, "anos": []}
    C.setdefault("anos", [])
    anos = [str(y) for y in range(int(INICIO[:4]), int(ult[:4]) + 1)]
    faltan = [y for y in anos if y not in C["anos"]]
    if C.get("ult") == ult and not faltan and "--forzar" not in sys.argv:
        print("Banca: sin mes nuevo en la Superintendencia (último", ult + ")."); return
    # tramos: los años que faltan de la historia y, si ya está completa, los últimos 3 meses
    y, m = map(int, ult.split("-")); m -= 3
    while m < 1: m += 12; y -= 1
    reciente = (max(INICIO, f"{y}-{m:02d}"), ult)
    tramos = [(f"{a}-01", min(f"{a}-12", ult)) for a in sorted(faltan, reverse=True)]
    if C.get("ult") != ult: tramos = [reciente] + tramos
    LIM = time.time() + 60 * float(os.environ.get("BANCA_MIN", "12"))
    TOPE[0] = LIM + 8 * 60
    ENT = C.get("ent", {})
    H = C["A"]

    for x in pr:  # indicadores principales: siempre la serie completa (una sola llamada)
        p = x["periodo"]
        if num(x.get("activos")): H.setdefault("sis|activos", {})[p] = round(num(x["activos"]) / 1e6, 4)
        if num(x.get("montoCarteraCredito")) is not None: H.setdefault("sis|cartera", {})[p] = round(num(x["montoCarteraCredito"]), 4)
        for k in ("solvencia", "morosidad", "roa", "tasaActiva", "tasaPasiva", "margen"):
            v = num(x.get(k))
            if v: H.setdefault("sis|" + k, {})[p] = round(v, 4)  # la SB publica 0 cuando aún no tiene el dato
            else: H.get("sis|" + k, {}).pop(p, None)

    def tramo(desde, hasta):
        A = defaultdict(dict)
        def suma(g, s, p, v):
            if v is None: return
            d = A[g + "|" + s]; d[p] = d.get(p, 0) + v
        def pon(g, s, p, v):
            if v is not None: A[g + "|" + s][p] = v
        W = defaultdict(lambda: defaultdict(float))
        q = dict(periodoInicial=desde, periodoFinal=hasta)
        for t in TIPOS:
            def ent(e):
                if e and e != "TODOS": ENT[e] = t
                return e
            for x in bajar("estados/situacion/eif", tipoEntidad=t, **q):
                e, p, v = ent(x.get("entidad")), x["periodo"], num(x.get("valor"))
                if e == "TODOS" or v is None: continue
                c1, c2, c3 = x.get("conceptoNivel1"), x.get("conceptoNivel2"), x.get("conceptoNivel3")
                if c3 != "TODOS" or c1 in ("Cuentas de orden", "Cuentas contingentes"): continue
                v /= 1e6
                suma("bal", c1 if c2 == "TODOS" else c1 + " · " + c2, p, v)
                if c2 == "TODOS" and c1 in ("Activos", "Patrimonio", "Pasivos"): suma("e_" + c1[:3].lower(), e, p, v)
                if c1 == "Pasivos" and c2 == "Depósitos del público": suma("e_dep", e, p, v)
            for x in bajar("estados/resultados/eif", tipoEntidad=t, **q):
                e, p, v = ent(x.get("entidad")), x["periodo"], num(x.get("valor"))
                if e == "TODOS" or v is None or x.get("conceptoNivel1") != "Resultado del ejercicio": continue
                niv = [x.get(f"conceptoNivel{i}") for i in range(2, 8)]
                if any(n != "TODOS" for n in niv[1:]): continue
                v /= 1e6
                if niv[0] == "TODOS": suma("res", "Utilidad neta", p, v); suma("e_uti", e, p, v)
                elif niv[0] == "Resultado antes del impuesto": suma("res", "Utilidad antes de impuesto", p, v)
                elif niv[0] == "Impuesto sobre la renta": suma("res", "Impuesto sobre la renta", p, v)
            for x in bajar("carteras/creditos/tipo", tipoEntidad=t, **q):
                e, p = ent(x.get("entidad")), x["periodo"]
                d = num(x.get("deuda")) or 0
                if e == "TODOS": continue
                tc = x.get("tipoCartera") or "Otros"
                tc = {"Créditos Hipotecarios": "Créditos hipotecarios", "Tarjetas de créditos": "Tarjetas de crédito"}.get(tc, tc)
                for s in (tc, "Total"):
                    suma("car_tipo", s, p, d / 1e6)
                    W["tas|" + s][p] += num(x.get("tasaPorDeuda")) or 0
                    W["dt|" + s][p] += d
                    W["ven|" + s][p] += num(x.get("deudaVencida")) or 0
                suma("car_ent", TIPOS[t], p, d / 1e6)
                suma("e_car", e, p, d / 1e6)
            for x in bajar("carteras/creditos/moneda", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                suma("car_mon", x.get("tipoMoneda") or "Otra", x["periodo"], (num(x.get("deuda")) or 0) / 1e6)
            for x in bajar("carteras/creditos/sectores-economicos", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                s = re.sub(r"^[A-Z0-9]{1,2}\s*-\s*", "", x.get("sectorEconomico") or "").strip()
                s = "No aplica / sin sector" if not s or sin(s) == "no aplica" else s[:1] + s[1:].lower()
                suma("car_sec", s, x["periodo"], (num(x.get("deuda")) or 0) / 1e6)
            for x in bajar("captaciones/moneda", tipoEntidad=t, **q):
                if x.get("entidad") == "TODOS": continue
                p, b = x["periodo"], num(x.get("balance")) or 0
                ins = (x.get("instrumentoCaptacion") or "Otros").capitalize()
                dv = {"PESO DOMINICANO": "Pesos dominicanos", "DÓLAR ESTADOUNIDENSE": "Dólares estadounidenses", "EURO": "Euros"}.get(x.get("divisa"), (x.get("divisa") or "Otra").capitalize())
                suma("cap", ins, p, b / 1e6); suma("cap", "Total", p, b / 1e6); suma("cap_mon", dv, p, b / 1e6)
                if dv == "Pesos dominicanos":
                    W["ctas|" + ins][p] += num(x.get("tasaPrimedioPonderadoPorBalance")) or 0
                    W["cbal|" + ins][p] += b
            noms = {nom: k for k, nom, _ in IND}
            for x in bajar("indicadores/financieros", tipoEntidad=t, **q):
                e = ent(x.get("entidad"))
                if e == "TODOS" or x.get("indicador") not in noms: continue
                pon("e_" + noms[x["indicador"]], e, x["periodo"], num(x.get("valor")))
        for s in {k.split("|", 1)[1] for k in W if k.startswith("dt|")}:
            for p, d in W["dt|" + s].items():
                if d: pon("car_tasa", s, p, W["tas|" + s][p] / d); pon("car_mora", s, p, 100 * W["ven|" + s][p] / d)
        for s in {k.split("|", 1)[1] for k in W if k.startswith("cbal|")}:
            for p, b in W["cbal|" + s].items():
                if b > 0: pon("cap_tasa", s, p, W["ctas|" + s][p] / b)
        return A

    def guardar():
        C.update({"A": H, "ent": ENT})
        open("data/banca_cache.json.gz", "wb").write(gzip.compress(json.dumps(C, separators=(",", ":")).encode(), 9))
        if subir: supa.subir_archivo("data/banca_cache.json.gz", "estado/banca_cache.json.gz")

    hecho_reciente = False
    for a, b in tramos:
        if time.time() > LIM:
            print("Banca: se acabó el tiempo de esta corrida; sigue en la próxima."); break
        t0 = time.time()
        try: A = tramo(a, b)
        except Exception as e:
            print(f"Banca: el tramo {a}..{b} no terminó ({e}); se guarda lo avanzado y sigue en la próxima.", flush=True); break
        for k in [k for k in H if not k.startswith("sis|")]:
            for p in [p for p in H[k] if a <= p <= b]: del H[k][p]
        for k, d in A.items():
            H.setdefault(k, {}).update({p: round(v, 4) for p, v in d.items()})
        if a[:4] == b[:4] and a.endswith("-01") and (b.endswith("-12") or b == ult) and a[:4] not in C["anos"]:
            C["anos"].append(a[:4])
        if (a, b) == reciente: hecho_reciente = True
        print(f"Banca: tramo {a}..{b} listo en {time.time() - t0:.0f} s · llamadas {LLAMADAS[0]}", flush=True)
        guardar()
    if hecho_reciente and all(y in C["anos"] for y in anos): C["ult"] = ult
    faltan = [y for y in anos if y not in C["anos"]]
    guardar()
    if faltan: print("Banca: años pendientes de la historia:", ", ".join(faltan))

    # 3) Grupos para la terminal
    P = sorted({p for d in H.values() for p in d})
    def serie(gid, s, n, u, lv=0):
        d = H.get(gid + "|" + s, {})
        ps = [p for p in P if p in d]
        return {"id": f"{gid}_" + re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")[:40], "n": n, "u": u, "lv": lv, "p": ps, "v": [d[p] for p in ps]} if ps else None
    def claves(gid): return sorted(k.split("|", 1)[1] for k in H if k.startswith(gid + "|"))
    def ultimo(gid, s):
        d = H.get(gid + "|" + s, {}); return d[max(d)] if d else 0
    G = []
    def grupo(gid, n, S0, meds, dm="niv", dflt=None):
        S0 = [s for s in S0 if s]
        if not S0: return
        G.append({"id": gid, "n": n, "f": "m", "series": S0, "meds": meds, "dm": dm, "def": dflt or [S0[0]["id"]]})
    STK, PCT = ["niv", "yoy", "pop"], ["niv", "dif"]
    sis = [("activos", "Activos totales", "MM DOP"), ("cartera", "Cartera de créditos", "MM DOP"), ("solvencia", "Índice de solvencia", "%"),
           ("morosidad", "Índice de morosidad", "%"), ("roa", "ROA (rentabilidad de los activos)", "%"), ("tasaActiva", "Tasa activa promedio ponderada", "%"),
           ("tasaPasiva", "Tasa pasiva promedio ponderada", "%"), ("margen", "Margen de intermediación (activa − pasiva)", "p.p.")]
    for k, n, u in sis:
        grupo("sis_" + k, n + " · sistema financiero", [serie("sis", k, n, u)], STK if u == "MM DOP" else PCT)
    orden = lambda gid, ks: sorted(ks, key=lambda s: (s == "Total", -ultimo(gid, s)))
    bal = claves("bal")
    grupo("bal", "Balance del sistema financiero (MM DOP)",
          [serie("bal", s, s.replace("Activos · ", "").replace("Pasivos · ", "").replace("Patrimonio · ", ""), "MM DOP",
                 0 if " · " not in s else 1) for s in sorted(bal, key=lambda s: ({"Activos": 0, "Pasivos": 1, "Patrimonio": 2}.get(s.split(" · ")[0], 3), " · " in s, -ultimo("bal", s)))], STK)
    grupo("res", "Utilidades del sistema financiero (acumuladas en el año, MM DOP)",
          [serie("res", s, s, "MM DOP") for s in ("Utilidad neta", "Utilidad antes de impuesto", "Impuesto sobre la renta")], ["niv", "yoy"])
    grupo("car_tipo", "Cartera de créditos por tipo (MM DOP)",
          [serie("car_tipo", "Total", "Total", "MM DOP")] + [serie("car_tipo", s, s, "MM DOP", 1) for s in orden("car_tipo", claves("car_tipo")) if s != "Total"], STK)
    grupo("car_tasa", "Tasa promedio ponderada de la cartera por tipo (%)",
          [serie("car_tasa", "Total", "Total", "%")] + [serie("car_tasa", s, s, "%", 1) for s in claves("car_tasa") if s != "Total"], PCT)
    grupo("car_mora", "Cartera vencida / cartera total, por tipo (%)",
          [serie("car_mora", "Total", "Total", "%")] + [serie("car_mora", s, s, "%", 1) for s in claves("car_mora") if s != "Total"], PCT)
    grupo("car_mon", "Cartera de créditos por moneda (MM DOP)", [serie("car_mon", s, s, "MM DOP") for s in orden("car_mon", claves("car_mon"))], STK)
    grupo("car_sec", "Cartera de créditos por sector económico (MM DOP)", [serie("car_sec", s, s, "MM DOP") for s in orden("car_sec", claves("car_sec"))], STK)
    grupo("car_ent", "Cartera de créditos por tipo de entidad (MM DOP)", [serie("car_ent", s, s, "MM DOP") for s in orden("car_ent", claves("car_ent"))], STK)
    grupo("cap", "Captaciones por instrumento (MM DOP)",
          [serie("cap", "Total", "Total", "MM DOP")] + [serie("cap", s, s, "MM DOP", 1) for s in orden("cap", claves("cap")) if s != "Total"], STK)
    grupo("cap_mon", "Captaciones por moneda (MM DOP equivalentes)", [serie("cap_mon", s, s, "MM DOP") for s in orden("cap_mon", claves("cap_mon"))], STK)
    grupo("cap_tasa", "Tasa promedio ponderada de las captaciones en pesos por instrumento (%)",
          [serie("cap_tasa", s, s, "%") for s in sorted(claves("cap_tasa"), key=lambda s: -ultimo("cap", s))], PCT)
    EN = [("act", "Activos por entidad (MM DOP)", "MM DOP", STK), ("car", "Cartera de créditos por entidad (MM DOP)", "MM DOP", STK),
          ("dep", "Depósitos del público por entidad (MM DOP)", "MM DOP", STK), ("pat", "Patrimonio por entidad (MM DOP)", "MM DOP", STK),
          ("uti", "Utilidad neta por entidad (acumulada en el año, MM DOP)", "MM DOP", ["niv", "yoy"])] + \
         [(k, nom2 + " por entidad (%)", "%", PCT) for k, _, nom2 in IND]
    vivas = {e for e in ENT if H.get("e_act|" + e) and max(H["e_act|" + e]) >= P[-1][:4] + "-01"} if P else set()
    for k, n, u, meds in EN:
        ks = [e for e in claves("e_" + k)]
        ks.sort(key=lambda e: (e not in vivas, -(ultimo("e_act", e) or 0)))
        grupo("ent_" + k, n, [serie("e_" + k, e, f"{e} ({CORTO.get(ENT.get(e), '')})".replace(" ()", ""), u) for e in ks], meds,
              dflt=None)
        if G and G[-1]["id"] == "ent_" + k: G[-1]["def"] = [s["id"] for s in G[-1]["series"][:5]]
    for g in G:
        s0 = g["series"][0]
        print(f"{g['id']:10} {len(g['series']):3} series · {s0['p'][0]}→{s0['p'][-1]} · {s0['n'][:40]} = {s0['v'][-1]:,.2f}")
    M = {"fuente": "Superintendencia de Bancos de la República Dominicana · API de Estadísticas del Sistema Financiero v2",
         "titulo": "Sistema financiero", "grupos": G, "ultimo": ult, "pendientes": faltan,
         "tipos": TIPOS, "entidades": {e: TIPOS[t] for e, t in sorted(ENT.items())},
         "archivos": [{"g": "Superintendencia de Bancos", "t": "Portal de APIs (documentación y registro)", "p": "", "u": "https://desarrollador.sb.gob.do/", "x": "web"},
                      {"g": "Superintendencia de Bancos", "t": "SIMBAD · estadísticas del sistema financiero", "p": "", "u": "https://simbad.sb.gob.do/", "x": "web"}]}
    M["hash"] = hashlib.sha1(json.dumps(G, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("banca.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB · llamadas", LLAMADAS[0])
    if not subir: return
    anterior = None
    if supa.bajar_archivo("estado/banca_hash.txt", "data/banca_hash.txt"): anterior = open("data/banca_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv: print("Sin cambios en Banca."); return
    supa.subir_archivo(OUT + ".gz", "banca.json.gz")
    open("data/banca_hash.txt", "w").write(M["hash"]); supa.subir_archivo("data/banca_hash.txt", "estado/banca_hash.txt")
    print("Subido banca.json.")


if __name__ == "__main__":
    main()
