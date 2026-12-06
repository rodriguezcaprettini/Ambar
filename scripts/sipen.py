"""
Robot SIPEN de Ámbar: pensiones a partir de la sección de estadísticas de la Superintendencia de Pensiones,
https://sipen.gob.do/estadisticas

  · Estadística previsional (nueva metodología, desde 2003): afiliados, cotizantes, recaudación, patrimonio,
    rentabilidad, salario cotizable, traspasos, beneficios y afiliados fallecidos; por AFP, sexo, edad, etc.
  · Fondos de pensiones (un libro por año, desde 2022): cartera por tipo de instrumento con su tasa promedio
    ponderada, por calificación de riesgo y por plazo, y duración del portafolio.
  · Biblioteca: boletines trimestrales, resúmenes estadísticos y archivos de estadística.

La SIPEN publica una vez al mes: se revisa como mucho cada 6 horas y solo se bajan los Excel si cambió la lista.

Uso: python scripts/sipen.py [--no-subir] [--forzar]
"""
import datetime, gzip, hashlib, html, io, json, os, re, sys, unicodedata
import requests, openpyxl

B = "https://sipen.gob.do"
UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
VER = 5
MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
PREV = "/estadisticas/estadisticas-previsional/estadistica-previsional-en-excel-y-pdf/estadistica-previsional-nueva-metodologia"
FONDOS = "/estadisticas/estadisticas-de-patrimonio-y-fondos-de-pensiones/fondos-de-pensiones"
EEFF = ["/estadisticas/estadisticas-e-informaciones-de-las-afp/estados-financieros-afp",
        "/estadisticas/estadisticas-de-patrimonio-y-fondos-de-pensiones/estados-financieros-fondos-de-pensiones"]
ENTIDADES = [("aps", "AFP APS"), ("atlantico", "AFP Atlántico"), ("crecer", "AFP Crecer"), ("jmmb", "AFP JMMB-BDI"),
             ("popular", "AFP Popular"), ("romana", "AFP Romana"), ("siembra", "AFP Siembra"),
             ("solidaridad", "Fondo de Solidaridad Social"), ("banco central", "Fondo de reparto Banco Central"),
             ("reparto", "Fondo de reparto Banco de Reservas"), ("inabima", "INABIMA"), ("reservas", "AFP Reservas"), ("resevas", "AFP Reservas")]
BIBLIO = ["/publicaciones/boletines-trimestrales", "/estadisticas/resumenes-estadisticos",
          "/estadisticas/estadisticas-previsional/estadistica-previsional-en-excel-y-pdf/estadisticas-del-boletin"]


def sin(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def slug(s): return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")


def num(v):
    if v is None or isinstance(v, (str, bool)): return None
    try: return float(v)
    except (TypeError, ValueError): return None


def limpio(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    s = re.sub(r"[¹²³⁴⁵⁶⁷⁸⁹]", "", s)
    return re.sub(r"([A-Za-zÁÉÍÓÚáéíóúñ])\d$", r"\1", s).rstrip("*").strip()  # quita llamadas de nota («Romana3», «León3*»)


def serie(sid, n, u, lv, D, mult=1, dec=2):
    P = sorted(p for p, v in D.items() if v is not None)
    if not P: return None
    y, m = map(int, P[0].split("-")); v = []
    while f"{y}-{m:02d}" <= P[-1]:
        x = D.get(f"{y}-{m:02d}")
        v.append(None if x is None else round(x * mult, dec))
        m += 1
        if m > 12: m = 1; y += 1
    return {"id": sid[:64], "n": n, "u": u, "lv": lv, "p0": P[0], "v": v}


def fin(s):
    y, m = map(int, s["p0"].split("-")); m += len(s["v"]) - 1
    return f"{y + (m - 1) // 12}-{(m - 1) % 12 + 1:02d}"


def grupo(gid, n, S, meds=None):
    S = [s for s in S if s and s["v"] and any(x for x in s["v"])]
    g = {"id": gid, "n": n, "f": "m", "series": S, "dm": "niv", "meds": meds or ["niv", "yoy", "pop"], "def": [S[0]["id"]] if S else []}
    if len(S) > 30: g["busca"] = 1
    return g


# ---------------------------------------------------------------------------------- estadística previsional
UNIDAD = [  # (patrón del título del archivo, unidad, multiplicador, decimales, medidas)
    (r"por (cotizante|afiliado)|per capita", "DOP", 1, 2, ["niv", "yoy", "pop"]),
    (r"patrimonio", "MM DOP", 1e-6, 2, ["niv", "yoy", "pop"]),
    (r"recaudaci", "MM DOP", 1e-6, 2, ["niv", "yoy", "pop", "ytd", "s12"]),
    (r"rentabilidad", "%", 100, 2, ["niv"]),
    (r"salario", "DOP", 1, 2, ["niv", "yoy", "pop"]),
    (r"traspaso|beneficio|fallecid", "personas", 1, 0, ["niv", "yoy", "pop", "ytd", "s12"]),
    (r".", "personas", 1, 0, ["niv", "yoy", "pop"]),
]


def hoja_fechas(ws):
    """Hojas con el mes en una columna (fechas) y una serie por columna; 1 o 2 filas de encabezado."""
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    i0 = next((i for i, r in enumerate(R) if any(isinstance(c, datetime.datetime) for c in r[:3])), None)
    if i0 is None: return []
    jf = next(j for j, c in enumerate(R[i0][:3]) if isinstance(c, datetime.datetime))
    cab = [R[i] for i in range(max(0, i0 - 3), i0)]
    ncol = max(len(r) for r in R[i0:i0 + 5])
    nombres = []
    for j in range(jf + 1, ncol):
        # el encabezado más cercano a los datos; los de arriba suelen ser grupos («Administradoras de Fondos…»)
        n = ""
        for r in reversed(cab):
            c = r[j] if j < len(r) else None
            if isinstance(c, (str, int, float)) and str(c).strip() and not re.match(r"^(administradoras|mes$|corte$|afp$)", sin(c)):
                n = limpio(c); break
        if re.match(r"^\d+(-\d+| y m)", n) and re.search(r"salario", " ".join(sin(c) for r in R[:i0] for c in r if isinstance(c, str))):
            n += " salarios mínimos"
        nombres.append(n)
    cols = {j: {} for j in range(jf + 1, ncol)}
    for r in R[i0:]:
        f = r[jf] if jf < len(r) else None
        if not isinstance(f, datetime.datetime): continue
        p = f.strftime("%Y-%m")
        for j in cols:
            v = num(r[j]) if j < len(r) else None
            if v is not None: cols[j][p] = v
    return [(nombres[j - jf - 1], D) for j, D in cols.items() if D and nombres[j - jf - 1]]


def previsional(S, L):
    G = []
    arch = [(h, t) for h, t in L if h.endswith(".xlsx")]
    ultimo = {}
    for h, t in arch:  # «31/10/2026  Afiliados  XLSX (0.09 MB)»: el más nuevo de cada título
        m = re.match(r"(\d\d)/(\d\d)/(\d{4})\s+(.+?)\s+XLSX", t)
        if not m: continue
        f = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"; tit = m.group(4).strip()
        if tit not in ultimo or f > ultimo[tit][0]: ultimo[tit] = (f, h)
    for tit, (f, h) in sorted(ultimo.items()):
        try: wb = openpyxl.load_workbook(io.BytesIO(S.get(h, timeout=120).content), read_only=True, data_only=True)
        except Exception as e: print("No se pudo leer", tit, e); continue
        u, mult, dec, meds = next((a, b, c, d) for pat, a, b, c, d in UNIDAD if re.search(pat, sin(tit)))
        for ws in wb.worksheets:
            if sin(ws.title).startswith("sheet") or "auto" in sin(ws.title): continue
            cols = hoja_fechas(ws)
            if not cols: continue
            u, mult, dec, meds = next((a, b, c, d) for pat, a, b, c, d in UNIDAD if re.search(pat, sin(tit + " " + ws.title)))
            gid = f"{slug(tit)[:10]}_{slug(ws.title)[:14]}".strip("_")
            Ss = []
            for i, (n, D) in enumerate(cols):
                uu, mm = (u, mult)
                if re.search(r"factura|cantidad|cotizantes|afiliados", sin(n)) and u == "MM DOP": uu, mm = "unidades", 1
                Ss.append(serie(f"{gid}_{slug(n)[:30] or i}", n, uu, 0 if i == 0 or re.search(r"total|sistema|promedio", sin(n)) else 1, D, mm, dec))
            if "monto" in sin(ws.title):
                for s_ in Ss:
                    if s_: s_["u"] = "DOP"
            Ss = sorted([s_ for s_ in Ss if s_], key=lambda s_: 0 if re.search(r"^(total|promedio)", sin(s_["n"])) else 1)
            for k_, s_ in enumerate(Ss): s_["lv"] = 0 if k_ == 0 or re.search(r"^(total|sub total|promedio)", sin(s_["n"])) else 1
            nom = f"{tit} · {ws.title.strip().capitalize()}" if len(wb.worksheets) > 1 else tit
            g = grupo(gid, nom, Ss, meds)
            if g["series"]: G.append(g); print(gid, len(g["series"]), "series", g["series"][0]["p0"], "→", fin(g["series"][0]))
    return G


# ---------------------------------------------------------------------------------- cartera de los fondos
def mes_de(ws_title, y):
    m = MESES.get(sin(ws_title))
    return f"{y}-{m:02d}" if m else None


def elegir(R, hi, cols):
    """Columnas por AFP con columnas de totales al final: si hay «TOTAL SISTEMA» se usa esa sola;
    si no, se suman las AFP sin las columnas de subtotales."""
    nh = next((i for i in range(hi - 1, max(-1, hi - 4), -1) if sum(1 for c in R[i][1:] if isinstance(c, str) and c.strip()) >= 2), None)
    if nh is None: return cols
    nombre = {}
    for j in cols:
        k = j
        while k > 0 and not (isinstance(R[nh][k] if k < len(R[nh]) else None, str) and R[nh][k].strip()): k -= 1
        nombre[j] = sin(R[nh][k]) if k < len(R[nh]) else ""
    tot = [j for j in cols if nombre[j] in ("total sistema", "total")]
    return tot[-1:] if tot else [j for j in cols if not nombre[j].startswith("total")]


NOMBRE_EMI = {}


def canon_emi(n):
    t = sin(n).replace("inverson", "inversion").replace("energeticas", "energeticas")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def cartera(S, libros):
    """libros: [(año, título, url)]. Suma las AFP para tener el total del sistema."""
    inst, tasa, cal, plazo, dur = {}, {}, {}, {}, {}
    emi, emi_n, afp = {}, {}, {}
    emi_ins, emi_fon = {}, {}  # emisor × instrumento y emisor × fondo
    for y, tit, h in sorted(libros):
        t = sin(tit)
        if not re.search(r"tasa de interes|calificacion|plazo|duracion|composicion mensual de cartera de inversiones", t): continue
        try: wb = openpyxl.load_workbook(io.BytesIO(S.get(h, timeout=120).content), read_only=True, data_only=True)
        except Exception as e: print("No se pudo leer", tit, y, e); continue
        if "duracion" in t:
            for ws in wb.worksheets:
                R = [list(r) for r in ws.iter_rows(values_only=True)]
                hm = next((i for i, r in enumerate(R) if sum(sin(c) in MESES for c in r) >= 6), None)
                if hm is None: continue
                cols = [(j, f"{y}-{MESES[sin(c)]:02d}") for j, c in enumerate(R[hm]) if sin(c) in MESES]
                for r in R[hm + 1:]:
                    n = limpio(r[0])
                    if not n or sin(n).startswith(("nota", "fuente", "*")): continue
                    for j, p in cols:
                        v = num(r[j]) if j < len(r) else None
                        if v is not None: dur.setdefault(n, {})[p] = v
            continue
        for ws in wb.worksheets:
            p = mes_de(ws.title, y)
            if not p: continue
            R = [list(r) for r in ws.iter_rows(values_only=True)]
            if "composicion" in t:
                hi = next((i for i, r in enumerate(R[:12]) if any(sin(c) == "total general" for c in r)), None)
                if hi is None: continue
                jt = next(j for j, c in enumerate(R[hi]) if sin(c) == "total general")
                for j, c in enumerate(R[hi]):  # total de cada AFP / fondo
                    if isinstance(c, str) and c.strip() and j >= 2: pass
                sector = emisor = None
                for r in R[hi + 2:]:
                    raw = r[0]
                    if not isinstance(raw, str) or not raw.strip(): continue
                    n = re.sub(r"\s+\d$", "", limpio(raw)); ind = len(raw) - len(raw.lstrip(" "))
                    if sin(n) in ("total", "sub total", "subtotal"):
                        if sin(n) == "total":
                            for j, c in enumerate(R[hi]):
                                if isinstance(c, str) and c.strip() and j >= 2:
                                    v = num(r[j]) if j < len(r) else None
                                    if v: afp.setdefault(limpio(c) if not limpio(c).isupper() else limpio(c).capitalize(), {})[p] = v
                        continue
                    if sin(n).startswith(("saldo cuenta", "nota", "1.", "fuente")): continue
                    v = num(r[jt]) if jt < len(r) else None
                    if v is None: continue
                    # el mismo emisor viene escrito de varias formas (Inversión/Inversion/Inversón): una sola serie por nombre canónico
                    if ind == 0: sector = canon_emi(n); k = ("s", sector)
                    elif ind <= 2:
                        k = ("e", sector, canon_emi(n)); emisor = k[2]
                        # cuánto de cada emisor tiene cada fondo (columna «valor mercado» de cada AFP o fondo)
                        for j, c in enumerate(R[hi]):
                            if isinstance(c, str) and c.strip() and 2 <= j < jt and not sin(c).startswith("total"):
                                vf = num(r[j]) if j < len(r) else None
                                if vf:
                                    fk = (sector, emisor, limpio(c).strip().title().replace("Jmmb Bdi", "JMMB-BDI").replace("Cci", "CCI").replace(" De ", " de ").replace("Fondo Banco", "Fondo Banco"))
                                    emi_fon.setdefault(fk, {}); emi_fon[fk][p] = emi_fon[fk].get(p, 0) + vf
                    else:
                        ik = (sector, emisor, canon_emi(n)); NOMBRE_EMI[ik[2]] = (p, n.strip())
                        emi_ins.setdefault(ik, {}); emi_ins[ik][p] = emi_ins[ik].get(p, 0) + v
                        continue
                    if os.environ.get("SIPEN_DEBUG") and "bonao" in sin(n): print("DEBUG", p, raw, r[jt], [c for c in r[1:jt] if c not in (None, "")][:12])
                    NOMBRE_EMI[k[-1]] = (p, n) if k[-1] not in NOMBRE_EMI or p >= NOMBRE_EMI[k[-1]][0] else NOMBRE_EMI[k[-1]]
                    emi.setdefault(k, {}); emi[k][p] = emi[k].get(p, 0) + v
                continue
            if "tasa de interes" in t:
                hi = next((i for i, r in enumerate(R) if sum(1 for c in r if sin(c) == "tipp") >= 2), None)
                if hi is None: continue
                pares = [j for j, c in enumerate(R[hi]) if sin(c) == "tipp" and j + 1 < len(R[hi]) and "rd" in sin(R[hi][j + 1])]
                pares = elegir(R, hi, pares)
                for r in R[hi + 1:]:
                    n = re.sub(r"\s+\d$", "", limpio(r[0]))
                    if not n or sin(n).startswith(("nota", "fuente", "total")): continue
                    m_, w_ = 0, 0
                    for j in pares:
                        a, b = num(r[j]), num(r[j + 1]) if j + 1 < len(r) else None
                        if b: m_ += b; w_ += b * (a or 0)
                    if m_:
                        inst.setdefault(n, {})[p] = inst.get(n, {}).get(p, 0) + m_
                        tasa.setdefault(n, {})[p] = w_ / m_ * 100
            elif "calificacion" in t:
                hi = next((i for i, r in enumerate(R) if sum(1 for c in r if "valor" in sin(c)) >= 2), None)
                if hi is None: continue
                cj = elegir(R, hi, [j for j, c in enumerate(R[hi]) if "valor" in sin(c)])
                for r in R[hi + 1:]:
                    n = limpio(r[0])
                    if not n or sin(n).startswith(("nota", "fuente")): continue
                    v = sum(num(r[j]) or 0 for j in cj if j < len(r))
                    if v: cal.setdefault("Total" if sin(n) == "total" else n, {})[p] = v
            elif "plazo" in t:
                hi = next((i for i, r in enumerate(R) if any(re.match(r"^\s*(<|>)?\s*\d", str(c or "")) for c in r[1:])), None)
                if hi is None: continue
                cj = [(j, limpio(c)) for j, c in enumerate(R[hi]) if c not in (None, "")]
                for r in R[hi + 1:]:
                    if sin(r[1] if len(r) > 1 else "").startswith("total"):
                        for j, n in cj:
                            v = num(r[j]) if j < len(r) else None
                            if v is not None: plazo.setdefault(n + " años", {})[p] = v
    G = []
    if inst:
        tot = {}
        for D in inst.values():
            for p, v in D.items(): tot[p] = tot.get(p, 0) + v
        Ss = [serie("car_inst_total", "Total invertido", "MM DOP", 0, tot, 1e-6, 1)] + \
             [serie("car_inst_" + slug(n)[:34], n, "MM DOP", 1, D, 1e-6, 1) for n, D in sorted(inst.items(), key=lambda x: -max(x[1].values()))]
        G.append(grupo("car_inst", "Cartera de los fondos de pensiones por tipo de instrumento (MM DOP)", Ss))
        G.append(grupo("car_tasa", "Tasa de interés promedio ponderada de la cartera por tipo de instrumento (%)",
                       [serie("car_tasa_" + slug(n)[:34], n, "%", 1, D, 1, 2) for n, D in sorted(inst.items(), key=lambda x: -max(x[1].values())) if n in tasa for D in [tasa[n]]], ["niv"]))
    if cal:
        G.append(grupo("car_cal", "Cartera de los fondos de pensiones por calificación de riesgo (MM DOP)",
                       [serie("car_cal_" + slug(n)[:20], n, "MM DOP", 0 if n == "Total" else 1, D, 1e-6, 1) for n, D in sorted(cal.items(), key=lambda x: (x[0] != "Total", x[0]))]))
    if plazo:
        Ss = [serie("car_plazo_" + slug(n)[:20], n, "MM DOP", 1, D, 1e-6, 1) for n, D in plazo.items() if max(D.values()) > 1000]
        G.append(grupo("car_plazo", "Cartera de los fondos de pensiones por plazo al vencimiento (MM DOP)", Ss))
    if emi:
        Ss, orden = [], [k for k in emi if k[0] == "s"]
        for ks in sorted(orden, key=lambda k: -max(emi[k].values())):
            Ss.append(serie("car_emi_" + slug(ks[1])[:28], NOMBRE_EMI.get(ks[1], ("", ks[1]))[1], "MM DOP", 0, emi[ks], 1e-6, 1))
            for ke in sorted([k for k in emi if k[0] == "e" and k[1] == ks[1]], key=lambda k: -max(emi[k].values())):
                Ss.append(serie("car_emi_" + slug(ks[1])[:8] + "_" + slug(ke[2])[:26] + "_" + hashlib.md5(ke[2].encode()).hexdigest()[:5], NOMBRE_EMI.get(ke[2], ("", ke[2]))[1], "MM DOP", 1, emi[ke], 1e-6, 1))
        G.append(grupo("car_emi", "Cartera de los fondos de pensiones por sector y emisor (MM DOP)", Ss))
        nom = lambda k: NOMBRE_EMI.get(k, ("", k))[1]
        orden_e = sorted([k for k in emi if k[0] == "e"], key=lambda k: -max(emi[k].values()))
        for gid, gn, D in (("car_emins", "Cartera por emisor y tipo de instrumento (MM DOP)", emi_ins),
                           ("car_emifon", "Cartera por emisor y fondo que la tiene (MM DOP)", emi_fon)):
            Ss = []
            for ke in orden_e:
                hijos = sorted([k for k in D if k[0] == ke[1] and k[1] == ke[2]], key=lambda k: -max(D[k].values()))
                if not hijos: continue
                Ss.append(serie(gid + "_" + slug(ke[2])[:24] + "_" + hashlib.md5(ke[2].encode()).hexdigest()[:5], nom(ke[2]), "MM DOP", 0, emi[ke], 1e-6, 1))
                for k in hijos:
                    hn = nom(k[2]) if gid == "car_emins" else k[2]
                    Ss.append(serie(gid + "_" + hashlib.md5("|".join(k).encode()).hexdigest()[:10], f"{nom(ke[2])} · {hn}", "MM DOP", 1, D[k], 1e-6, 1))
            if Ss: G.append(grupo(gid, gn, [x for x in Ss if x]))
    if afp:
        G.append(grupo("car_afp", "Cartera invertida por AFP y fondo (MM DOP)",
                       [serie("car_afp_" + slug(n)[:34], n, "MM DOP", 0 if n.lower().startswith("total") else 1, D, 1e-6, 1) for n, D in sorted(afp.items(), key=lambda x: (not x[0].lower().startswith("total general"), x[0].lower()))]))
    if dur:
        G.append(grupo("car_dur", "Duración del portafolio de los fondos de pensiones (años)",
                       [serie("car_dur_" + slug(n)[:30], n, "años", 0 if "cuentas" in sin(n) else 1, D, 1, 2) for n, D in dur.items()], ["niv"]))
    for g in G: print(g["id"], len(g["series"]), "series", g["series"][0]["p0"] if g["series"] else "")
    return G


# ---------------------------------------------------------------------------------- descarga
def enlaces(txt):
    m = re.search(r"<main.*?</main>", txt, re.S); txt = m.group(0) if m else txt
    out = []
    for a in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', txt, re.S):
        out.append((html.unescape(a.group(1)), re.sub(r"<[^>]+>|\s+", " ", html.unescape(a.group(2))).strip()))
    return out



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
    if subir:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import supa
        if "--forzar" not in sys.argv and supa.bajar_archivo("estado/sipen_ult.txt", "data/sipen_ult.txt"):
            u, _, v = open("data/sipen_ult.txt").read().strip().partition("|")
            if v == str(VER) and (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(u)).total_seconds() < 6 * 3600:
                print("SIPEN revisada hace menos de 6 horas."); return
    S = requests.Session(); S.headers.update(UA)
    pag = lambda r: enlaces(S.get(B + r if r.startswith("/") else r, timeout=90).text)
    Lprev = [(h, t) for h, t in pag(PREV) if "/descarga/" in h]
    anios = [h for h, t in pag(FONDOS) if re.search(r"fondos-de-pensiones-20\d\d$", h)]
    libros = []
    for h in sorted(set(anios)):
        y = int(re.search(r"(20\d\d)$", h).group(1))
        for hh, t in pag(h):
            if "/descarga/" in hh and hh.endswith(".xlsx"):
                m = re.match(r"\d\d/\d\d/\d{4}\s+(.+?)\s+XLSX", t)
                libros.append((y, m.group(1) if m else t, hh))
    A, vistos = [], set()
    def biblio(ruta, prof=0):
        for h, t in pag(ruta):
            if "/descarga/" in h and h not in vistos:
                vistos.add(h)
                m = re.match(r"(\d\d)/(\d\d)/(\d{4})\s+(.+?)\s+(PDF|XLSX|XLS|ZIP)", t)
                tit = m.group(4) if m else t
                yy, yk = (f"{MM[int(m.group(2)) - 1]}-{m.group(3)}", f"{m.group(3)}-{m.group(2)}") if m else ("", "")
                g = "Boletines trimestrales" if "boletines-trimestrales" in ruta else "Resúmenes estadísticos" if "resumenes" in ruta else "Estadísticas del boletín"
                A.append({"g": g, "t": tit, "p": yy, "y": yy, "yk": yk, "u": h, "x": h.rsplit(".", 1)[-1].lower()[:4]})
            elif prof == 0 and h.startswith(B + ruta + "/") and h not in vistos:
                vistos.add(h); biblio(h.replace(B, ""), 1)
    for r in BIBLIO:
        try: biblio(r)
        except Exception as e: print("Biblioteca:", r, e)
    # Estados financieros: un estante por entidad (cada AFP y cada fondo), con un botón por periodo
    def eeff(ruta, prof=0):
        try: L_ = pag(ruta)
        except Exception as e: print("EEFF:", ruta, e); return
        for h, t in L_:
            if "/descarga/" in h and h not in vistos:
                vistos.add(h)
                m = re.match(r"(\d\d)/(\d\d)/(\d{4})\s+(.+?)\s+(PDF|XLSX|XLS|ZIP)", t)
                tit = m.group(4) if m else t
                ent = next((e for k, e in ENTIDADES if k in sin(tit + " " + h.rsplit("/", 1)[-1].replace("-", " "))), "Otras entidades")
                clase = "auditados" if "auditad" in ruta else "mensuales"
                quien = "de la AFP" if "estados-financieros-afp" in ruta else "del fondo"
                mm = re.search(r"/(?:\d+-)?(" + "|".join(MESES) + r")-(\d{4})$", ruta.rstrip("/"))
                if mm: yy, yk = f"{MM[MESES[mm.group(1)] - 1]}-{mm.group(2)}", f"{mm.group(2)}-{MESES[mm.group(1)]:02d}"
                else:
                    ya = re.findall(r"(20\d\d)", ruta)
                    yy = yk = ya[-1] if ya else (m.group(3) if m else "")
                A.append({"g": f"Estados financieros · {ent}", "t": f"Estados financieros {clase} {quien}" + (f" · {tit}" if ent == "Otras entidades" else ""),
                          "p": yy, "y": yy, "yk": yk, "u": h, "x": h.rsplit(".", 1)[-1].lower()[:4]})
            elif prof < 4 and h.startswith(B + ruta + "/") and h not in vistos and "?" not in h:
                vistos.add(h); eeff(h.replace(B, ""), prof + 1)
    for r in EEFF: eeff(r)
    for h, t in Lprev:
        m = re.match(r"(\d\d)/(\d\d)/(\d{4})\s+(.+?)\s+(PDF|XLSX)", t)
        if m: A.append({"g": "Estadística previsional", "t": m.group(4), "p": f"{MM[int(m.group(2)) - 1]}-{m.group(3)}", "y": f"{MM[int(m.group(2)) - 1]}-{m.group(3)}", "yk": f"{m.group(3)}-{m.group(2)}", "u": h, "x": "xlsx"})
    for y, t, h in libros:
        A.append({"g": f"Fondos de pensiones · {y}", "t": t, "p": str(y), "y": str(y), "yk": str(y), "u": h, "x": "xlsx"})
    print("Previsional:", len(Lprev), "· libros de fondos:", len(libros), "· biblioteca:", len(A))
    GONE, HONE = one(["sdss"], ["g_sdss"])
    huella = hashlib.sha1(json.dumps([VER, sorted(Lprev), sorted(libros), sorted(a["u"] for a in A), HONE]).encode()).hexdigest()
    if subir:
        open("data/sipen_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat() + f"|{VER}")
        supa.subir_archivo("data/sipen_ult.txt", "estado/sipen_ult.txt")
        ant = open("data/sipen_lista.txt").read().strip() if supa.bajar_archivo("estado/sipen_lista.txt", "data/sipen_lista.txt") else None
        if ant == huella and "--forzar" not in sys.argv:
            print("La lista de archivos de la SIPEN no cambió."); return
    G = []
    for f, args in ((previsional, (S, Lprev)), (cartera, (S, libros))):
        try: G += f(*args)
        except Exception as e:
            import traceback; traceback.print_exc(); print("Falló", f.__name__, e)
    if not G: raise SystemExit("No se pudo leer ninguna serie de la SIPEN.")
    ult = max(fin(g["series"][0]) for g in G if g["series"])
    G += GONE  # afiliados al SDSS por régimen (ONE, anual); no cuenta para el último periodo de la SIPEN
    A.sort(key=lambda a: (a["g"], a["yk"], a["t"]), reverse=True)
    M = {"fuente": "Superintendencia de Pensiones (SIPEN) · Estadísticas", "titulo": "Pensiones", "ver": VER, "compacto": 1,
         "grupos": G, "archivos": A, "ultimo": ult}
    M["hash"] = hashlib.sha1(json.dumps({"g": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open("data/out/sipen.json", "wb").write(crudo)
    open("data/out/sipen.json.gz", "wb").write(gzip.compress(crudo, 9))
    print("sipen.json", len(crudo) // 1024, "KB ·", len(gzip.compress(crudo, 9)) // 1024, "KB comprimido")
    if not subir: return
    ant = open("data/sipen_hash.txt").read().strip() if supa.bajar_archivo("estado/sipen_hash.txt", "data/sipen_hash.txt") else None
    if ant != M["hash"] or "--forzar" in sys.argv:
        supa.subir_archivo("data/out/sipen.json.gz", "sipen.json.gz")
        open("data/sipen_hash.txt", "w").write(M["hash"]); supa.subir_archivo("data/sipen_hash.txt", "estado/sipen_hash.txt")
        print("Subido sipen.json (datos nuevos).")
    else: print("Sin cambios en SIPEN.")
    open("data/sipen_lista.txt", "w").write(huella); supa.subir_archivo("data/sipen_lista.txt", "estado/sipen_lista.txt")


if __name__ == "__main__":
    main()
