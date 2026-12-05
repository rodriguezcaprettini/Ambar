"""
Títulos valores del Banco Central (sección «Subasta» / operaciones de mercado abierto).
Fuente: https://www.bancentral.gov.do/a/d/2598-subasta — archivos en cdn.bancentral.gov.do

  · Valores en circulación por tipo de inversionista: diciembre de cada año desde 2004 y cada mes del año en curso.
  · Repos a plazos del BCRD: operaciones diarias por plazo (7, 14, 21, 28 y 56 días) y balance vigente, desde 2022.
  · Plazo promedio de vencimiento de los valores del BC (meses), desde 2004, en las fechas que publica el BC.
  · Vencimientos semanales programados (perfil hacia adelante, por tipo de valor).
  · Tasas de los certificados de inversión por plazo, 1990–2009 (cada cambio de tasa).
  · Valores en circulación por plazo de colocación y plazo residual (foto del último corte): a la biblioteca.

Los resultados de cada subasta los carga la página desde un servicio interno del BC que no responde a robots
(403); no se fuerza. Lo usa monetario.py y se publica dentro de monetario.json (MACRO · Sector monetario).
"""
import datetime, io, re, unicodedata
import requests

UA = {"User-Agent": "Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B = "https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
ARCH = {"vci": B + "valores_circulacion.xlsx", "vcih": B + "valores_circulacion_serie_historica.xls",
        "repo": B + "Reporto-Plazos-BCRD.xlsx", "plazo": B + "valores_promedio_plazos.xlsx", "venc": B + "valores_vencimientos.xls",
        "tpz": B + "valores_inversionistas_tipodeplazos.xlsx", "ti": "https://cdn.bancentral.gov.do/documents/certificados_inversion_ti.xls",
        "sl": B + "Letras_bc_resultados.xlsx", "sn": B + "notas_resultados.xlsx", "sc": B + "Compra_de_titulos_resultados.xlsx",
        "sh": B + "Historico_Subastas_Notas.xlsx"}
SUB = {"sl": "Letras", "sn": "Notas", "sc": "Compra de valores"}
MESN = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9,
        "octubre": 10, "noviembre": 11, "diciembre": 12}
MM = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]


def sin(s): return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())


def slug(s): return re.sub(r"[^a-z0-9]+", "_", sin(s)).strip("_")


def num(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool): return float(v)
    try: return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError): return None


def filas(k):
    b = requests.get(ARCH[k], headers=UA, timeout=90).content
    if ARCH[k].endswith(".xls"):
        import xlrd
        wb = xlrd.open_workbook(file_contents=b)
        out = []
        for sh in wb.sheets():
            R = []
            for i in range(sh.nrows):
                r = []
                for j, c in enumerate(sh.row(i)):
                    v = c.value
                    if c.ctype == 3:  # fecha de Excel
                        try: v = datetime.datetime(*xlrd.xldate_as_tuple(v, wb.datemode))
                        except Exception: pass
                    r.append(None if v == "" else v)
                R.append(r)
            out.append((sh.name, R))
        return out
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(b), data_only=True)
    return [(ws.title, [list(r) for r in ws.iter_rows(values_only=True)]) for ws in wb.worksheets]


def serie(sid, n, u, lv, D, dec=2):
    P = sorted(p for p, v in D.items() if v is not None)
    if not P: return None
    return {"id": sid[:60], "n": n, "u": u, "lv": lv, "p": P, "v": [round(D[p], dec) for p in P]}


def grupo(gid, n, f, S, meds, nota=None, dflt=None):
    S = [s for s in S if s]
    g = {"id": gid, "n": n, "f": f, "series": S, "meds": meds, "dm": "niv", "def": dflt or [s["id"] for s in S[:1]]}
    if nota: g["nota"] = nota
    return g


# ---------------------------------------------------------------- valores en circulación por inversionista
def inversionistas():
    D, orden = {}, []
    for k in ("vcih", "vci"):
        for _, R in filas(k):
            hi = next((i for i, r in enumerate(R) if r and any(sin(c).startswith("tipo de inversionista") for c in r if isinstance(c, str))), None)
            if hi is None: continue
            jn = next(j for j, c in enumerate(R[hi]) if isinstance(c, str) and sin(c).startswith("tipo de inversionista"))
            anios, meses = R[hi], R[hi + 1]
            cols, y = [], None
            for j in range(jn + 1, len(anios)):
                a = num(anios[j]) if j < len(anios) else None
                if a and 1990 < a < 2100: y = int(a)
                m = MESN.get(sin(meses[j] if j < len(meses) else "").strip())
                if y and m: cols.append((j, f"{y}-{m:02d}"))
            for r in R[hi + 2:]:
                n = re.sub(r"\s+", " ", str(next((c for c in r[:jn + 2] if isinstance(c, str) and c.strip()), "") or "")).strip()
                if not n or n.startswith(("*", "Notas", "Nota")) or re.match(r"^\d\)|^\d/", n): continue
                n = re.sub(r"\s*\d/\s*$|\*+$", "", n).strip()
                tot = sin(n).startswith("total")
                if tot: n = "Total (valor de compra)"
                for j, p in cols:
                    v = num(r[j]) if j < len(r) else None
                    if v is None: continue
                    D.setdefault(n, {})[p] = v
                if n not in orden: orden.append(n)
    if not D: return None
    orden = ["Total (valor de compra)"] + [n for n in orden if n != "Total (valor de compra)"]
    S = [serie("vci_" + slug(n)[:40], n, "MM DOP", 0 if i == 0 or sin(n).startswith(("descuento", "prima")) else 1, D[n]) for i, n in enumerate(orden) if n in D]
    return grupo("vci", "Valores en circulación del Banco Central por tipo de inversionista (MM DOP)", "m", S, ["niv", "yoy"],
                 "El Banco Central publica el saldo a diciembre de cada año y, para el año en curso, cada mes (el último mes es el corte más reciente, no fin de mes). "
                 "«Total (valor de compra)» = valor a vencimiento menos descuentos más primas, como en los estados financieros del BC.",
                 [s["id"] for s in S[:6] if s])


# ---------------------------------------------------------------- repos a plazos
def repos():
    for _, R in filas("repo"):
        hi = next((i for i, r in enumerate(R) if r and any(sin(c).startswith("fecha de operacion") for c in r if c)), None)
        if hi is None: continue
        plz = next((R[i] for i in range(hi + 1, hi + 3) if R[i] and sum(1 for c in R[i] if num(c) in (7, 14, 21, 28, 56)) >= 3), None)
        if not plz: continue
        jp = [(j, int(num(c))) for j, c in enumerate(plz) if num(c) in (7, 14, 21, 28, 56)]
        jb = max(j for j, _ in jp) + 1
        D = {}
        for r in R[hi + 2:]:
            f = r[0] if r else None
            if not isinstance(f, datetime.datetime): continue
            p = f.date().isoformat()
            tot = 0
            for j, d in jp:
                v = num(r[j]) if j < len(r) else None
                if v is not None: D.setdefault(f"Operaciones a {d} días", {})[p] = v; tot += v
            D.setdefault("Operaciones del día (todos los plazos)", {})[p] = tot
            b = num(r[jb]) if jb < len(r) else None
            if b is not None: D.setdefault("Balance vigente", {})[p] = b
        orden = ["Balance vigente", "Operaciones del día (todos los plazos)"] + [f"Operaciones a {d} días" for _, d in jp]
        S = [serie("repo_" + slug(n)[:40], n, "MM DOP", 0 if i < 2 else 1, D[n]) for i, n in enumerate(orden) if n in D]
        bal = D.get("Balance vigente", {})
        act = [p for p, v in sorted(bal.items()) if v]
        nota = "Operaciones de reporto a plazo del BCRD por fecha de operación y plazo, y el balance vigente al cierre de cada día."
        if act and act[-1] < max(bal):
            f = datetime.date.fromisoformat(act[-1])
            nota += f" El balance vigente está en cero desde el {f.day:02d}-{MM[f.month - 1]}-{f.year}: el Banco Central no tiene repos a plazo activos desde entonces."
        g = grupo("repo", "Repos a plazos del Banco Central (MM DOP, diario)", "d", S, ["niv"], nota)
        g["nl"] = "Monto (MM DOP)"; g["rq"] = "all"
        return g
    return None


# ---------------------------------------------------------------- plazo promedio de vencimiento
def plazo_prom():
    D = {}
    for _, R in filas("plazo"):
        y = m = None
        for r in R:
            c = [x for x in r if x is not None]
            if len(c) < 2: continue
            v = num(c[-1])
            if v is None: continue
            if isinstance(c[0], (int, float)) and 1990 < c[0] < 2100: y = int(c[0]); c = c[1:]
            t = c[0]
            if isinstance(t, datetime.datetime): y, m, d = t.year, t.month, t.day
            elif isinstance(t, str):
                mm = re.search(r"(\d{1,2})?\s*(?:de\s+)?([A-Za-záéíóú]+)\s*(\d{4})?", t)
                if not mm or not MESN.get(sin(mm.group(2))): continue
                m = MESN[sin(mm.group(2))]; d = int(mm.group(1) or 1)
                if mm.group(3): y = int(mm.group(3))
            elif isinstance(t, (int, float)) and 1 <= t <= 31 and m: d = int(t)
            else: continue
            if not (y and m): continue
            try: D[datetime.date(y, m, d).isoformat()] = v
            except ValueError: pass
    if not D: return None
    g = grupo("plazo", "Plazo promedio de vencimiento de los valores del Banco Central (meses)", "d",
              [serie("plazo_prom", "Plazo promedio de vencimiento", "meses", 0, D)], ["niv"],
              "Desde mayo de 2008 el Banco Central presenta el plazo promedio de forma consolidada para todos sus instrumentos.")
    g["nl"] = "Meses"; return g


# ---------------------------------------------------------------- vencimientos programados
def vencimientos():
    for _, R in filas("venc"):
        hi = next((i for i, r in enumerate(R) if r and any(sin(c).startswith("desde") for c in r if isinstance(c, str))), None)
        if hi is None: continue
        cab = R[hi]
        jd = next(j for j, c in enumerate(cab) if sin(c).startswith("desde"))
        cols = [(j, re.sub(r"\s+", " ", str(c)).strip()) for j, c in enumerate(cab) if j > jd + 1 and c]
        D = {}
        for r in R[hi + 1:]:
            f = r[jd] if jd < len(r) else None
            if isinstance(f, (int, float)) and f > 30000: f = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=f)
            if not isinstance(f, datetime.datetime) or f.year > datetime.date.today().year + 40: continue  # el archivo trae alguna fecha imposible (año 3031)
            p = f.date().isoformat()
            for j, n in cols:
                v = num(r[j]) if j < len(r) else None
                if v: D.setdefault("Total" if sin(n) == "total" else n, {})[p] = v / 1e6
        if not D: continue
        orden = ["Total"] + [n for _, n in cols if n in D and sin(n) != "total"]
        corte = next((re.sub(r"\s+", " ", str(c)) for r in R[:hi] for c in r if isinstance(c, str) and re.search(r"(?i)^al ", c.strip())), "")
        S = [serie("venc_" + slug(n)[:40], n, "MM DOP", 0 if n == "Total" else 1, D[n]) for n in orden]
        return grupo("venc", "Vencimientos programados de los valores del Banco Central por semana (MM DOP)", "w", S, ["niv"],
                     f"Perfil de vencimientos semana a semana (lunes a domingo) según el saldo en circulación {corte.lower()}; cambia con cada colocación o redención.")
    return None


# ---------------------------------------------------------------- tasas de certificados 1990–2009
def tasas_ti():
    for _, R in filas("ti"):
        hp = next((i for i, r in enumerate(R) if r and sum(1 for c in r if isinstance(c, str) and re.search(r"d[ií]as|meses", c)) >= 5), None)
        if hp is None: continue
        sec = R[hp - 2] if hp >= 2 else []
        cols = []
        tipo = "Redención anticipada"
        for j, c in enumerate(R[hp]):
            if j < len(sec) and isinstance(sec[j], str) and "plazo fijo" in sin(sec[j]): tipo = "Plazo fijo"
            if isinstance(c, str) and re.search(r"d[ií]as|meses", c): cols.append((j, f"{tipo} · {c.strip()}"))
        # la cabecera de «Plazo fijo» empieza donde se repite «180 días»
        vistos, cols2 = set(), []
        for j, n in cols:
            pl = n.split(" · ")[1]
            t = "Plazo fijo" if pl in vistos or "Plazo fijo" in n else "Redención anticipada"
            vistos.add(pl); cols2.append((j, f"Certificados {('de redención anticipada' if t.startswith('Red') else 'a plazo fijo')} · {pl}"))
        D, y, m = {}, None, None
        for r in R[hp + 1:]:
            t = r[0] if r else None
            if not isinstance(t, str) or not t.strip() or sin(t).startswith("nota"): continue
            mm = re.match(r"\s*([A-Za-záéíóú]+)\s*,?\s*(\d{1,2}(?!\d))?\s*,?\s*(\d{4})?", t)
            if not mm or not MESN.get(sin(mm.group(1))): continue
            m = MESN[sin(mm.group(1))]; d = int(mm.group(2)) if mm.group(2) else 1
            yy = re.search(r"(19|20)\d\d", t)
            if yy: y = int(yy.group(0))
            if not y: continue
            try: p = datetime.date(y, m, d).isoformat()
            except ValueError: continue
            for j, n in cols2:
                v = num(r[j]) if j < len(r) else None
                if v is not None: D.setdefault(n, {})[p] = v
        S = [serie("ti_" + slug(n)[:44], n, "%", 0, D[n]) for _, n in cols2 if n in D]
        if S: return dict(grupo("ti", "Tasas de interés de los certificados de inversión del Banco Central, 1990–2009 (%)", "d", S, ["niv"],
                           "Cada dato es la fecha en que el Banco Central fijó una tasa nueva para ese plazo. Desde septiembre de 2009 se suspendieron las nuevas inversiones a plazo fijo.",
                           [s["id"] for s in S[:4]]), nl="Tasa (%)", rq="all")
    return None


# ---------------------------------------------------------------- historial de subastas
HIST_LETRAS = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "datos", "letras_resultados_historicos.txt")
MES_ES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}


def _fecha_txt(t):
    t = t.strip()
    m = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})$", t)
    if m:
        y = int(m.group(3)); y += 2000 if y < 100 else 0
        try: return datetime.date(y, int(m.group(2)), int(m.group(1)))
        except ValueError: return None
    m = re.match(r"^(\d{1,2}) de ([a-záéíóú]+) de (\d{4})$", sin(t))
    if m and MES_ES.get(m.group(2)): return datetime.date(int(m.group(3)), MES_ES[m.group(2)], int(m.group(1)))
    return None


def _nums(txt):
    txt = re.sub(r"(\d) ,(\d)", r"\1,\2", txt)
    out = []
    for tok in txt.split():
        t = tok.rstrip("%")
        if re.match(r"^-?[\d,]*\.?\d+$", t) and re.search(r"\d", t):
            try: out.append(float(t.replace(",", "")))
            except ValueError: pass
    return out


def letras_pdf(b, nombre=""):
    """Resultado de una subasta de letras en PDF (2011–hoy; el formato cambió varias veces)."""
    import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as pdf: t = "\n".join(pg.extract_text(x_tolerance=3) or "" for pg in pdf.pages)
    L = [l.strip() for l in t.split("\n") if l.strip()]
    fecha = next((d for d in (_fecha_txt(l) for l in L[:8]) if d), None)
    if not fecha:
        m = re.search(r"(\d{2})-(\d{2})-(\d{2,4})", nombre)
        if m:
            y = int(m.group(3)); y += 2000 if y < 100 else 0
            fecha = datetime.date(y, int(m.group(2)), int(m.group(1)))
    if not fecha: return None
    i_of = next((i for i, l in enumerate(L) if sin(l).startswith("ofertas")), len(L))
    conv = []
    for l in L[:i_of]:
        m = re.match(r"^(\d{1,3})(?: d[ií]as)? ([\d,]+\.\d+)$", l)
        if m: conv.append([int(m.group(1)), float(m.group(2).replace(",", ""))])
    X, tot = [], {}
    for k, l in enumerate(L[i_of:]):
        m = re.match(r"^(DO\w{10})?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\s+(\d{1,3})\b(.*)$", l)
        if m:
            n = _nums(m.group(4))
            big = any(v > 1e5 for v in n[:1] + n[2:3])
            esc = 1e6 if big else 1
            rec = n[0] / esc if n else 0
            sig = L[i_of + k + 1] if i_of + k + 1 < len(L) else ""
            des = "desierta" in sin(sig) or "desierta" in sin(l)
            x = {"isin": m.group(1) or "", "venc": (_fecha_txt(m.group(2)) or fecha).isoformat(), "dias": int(m.group(3)), "rec": rec, "adj": 0,
                 "pc": None, "rp": None, "rc": None, "ro": None, "des": des or len(n) < 6}
            if len(n) >= 6 and not des:
                x["adj"] = n[2] / esc; x["pc"] = n[3] / 100 if n[3] > 1.5 else n[3]
                ys = []
                for v in n[5:]:
                    if v < 30: ys.append(v)
                    else: break
                if not ys and n[4] < 30: ys = [n[4]]  # sin precio promedio de adjudicación
                if len(ys) >= 2: x["rc"], x["rp"] = ys[0], ys[1]
                elif ys: x["rp"] = ys[0]
            X.append(x)
        elif sin(l).startswith("total") and X:
            n = _nums(l)
            if len(n) >= 2:
                esc = 1e6 if n[0] > 1e5 else 1
                ys = [v for v in n[2:] if v < 30]
                tot = {"rec": n[0] / esc, "adj": n[1] / esc, "rp": ys[0] if ys else None}
    if not X: return None
    return {"f": fecha.isoformat(), "conv": conv, "x": X, "tot": tot}


VER = 2  # al subirla, monetario.py rehace los títulos del BC aunque el Banco Central no haya publicado nada nuevo


def pct(v):
    """El Excel guarda el rendimiento como fracción (0.1069 = 10.69%); en unas pocas filas viene dividido otra vez entre 100."""
    v *= 100
    return v * 100 if 0 < v < 1 else v


def notas_hist():
    """Histórico oficial de resultados de las subastas de notas (2008–hoy), un renglón por emisión y subasta."""
    for _, R in filas("sh"):
        h = next((i for i, r in enumerate(R) if any(isinstance(c, str) and "isin" in sin(c) for c in r)), None)
        if h is None: continue
        g = R[h - 1]
        ja = next((j for j, c in enumerate(g) if isinstance(c, str) and "adjudicadas" in sin(c)), None)
        jr = next((j for j, c in enumerate(g) if isinstance(c, str) and "rechazadas" in sin(c)), 999)
        cab = [sin(c) if isinstance(c, str) else "" for c in R[h]]
        col = lambda pat, a=0, b=999: next((j for j in range(a, min(b, len(cab))) if re.search(pat, cab[j])), None)
        ji, jf, jv, jd = col("isin"), col("fecha subasta"), col("fecha de vencimiento"), col("dias")
        jvr = col("valor nominal", 0, ja); jva = col("valor nominal", ja, jr); jpc = col("precio de corte", ja, jr)
        jrp = col("rendimiento", ja, jr)
        H = {}
        for r in R[h + 1:]:
            at = lambda j: r[j] if j is not None and j < len(r) else None
            isin, f = at(ji), at(jf)
            if not isinstance(isin, str) or not isinstance(f, datetime.datetime): continue
            v = at(jv); va = num(at(jva))
            x = {"isin": isin.strip(), "venc": v.date().isoformat() if isinstance(v, datetime.datetime) else str(v or ""), "dias": int(num(at(jd)) or 0),
                 "rec": (num(at(jvr)) or 0) / 1e6, "adj": (va or 0) / 1e6, "pc": num(at(jpc)), "rp": pct(num(at(jrp))) if num(at(jrp)) is not None and va else None,
                 "rc": None, "ro": None, "des": not va}
            k = f.date().isoformat()
            H.setdefault(k, {"f": k, "conv": [], "x": [], "tot": {}})["x"].append(x)
        return H
    return {}


def validar(r):
    """Los PDF viejos a veces salen con columnas corridas: se aceptan las filas solo si cuadran con los totales."""
    t, X = r.get("tot") or {}, r["x"]
    adj = sum(x["adj"] for x in X)
    ok_t = t.get("adj") is not None and t.get("rec") is not None and t["adj"] <= t["rec"] * 1.01 + 0.01 and (t.get("rp") is None or 0 < t["rp"] < 30)
    ok_x = all(x["adj"] <= x["rec"] + 0.01 for x in X) and all(x["rp"] is None or 0 < x["rp"] < 30 for x in X) and \
        (not ok_t or abs(adj - t["adj"]) <= max(1.0, 0.02 * t["adj"]))
    if ok_x: return r
    if ok_t: return {**r, "x": [], "solo_tot": 1}
    return None


def historial(prev, tope):
    """Completa el historial: notas desde el Excel oficial; letras leyendo cada PDF archivado (una vez)."""
    import time
    H = dict(prev or {})
    try:
        for f, r in notas_hist().items():
            act = H.setdefault("Notas", {}).get(f)
            if not act or not act.get("conv"): H["Notas"][f] = r if not act else {**r, "conv": act.get("conv", [])}
    except Exception as e: print("Histórico de notas:", e)
    hechos = set(H.get("_letras_pdf", []))
    try: lista = [l.strip() for l in open(HIST_LETRAS) if l.strip() and not l.startswith("#")]
    except Exception: lista = []
    n = 0
    for nom in lista:
        if nom in hechos: continue
        if time.time() > tope: print("Letras: se sigue en la próxima corrida."); break
        try:
            rq = requests.get(B + nom, headers=UA, timeout=60)
            r = letras_pdf(rq.content, nom) if rq.status_code == 200 and rq.content[:4] == b"%PDF" else None
        except Exception as e: r = None; print("Letras", nom, e)
        if r: r = validar(r)
        if r and r["f"] not in H.setdefault("Letras", {}): H["Letras"][r["f"]] = r
        H.setdefault("_letras_pdf", []).append(nom); hechos.add(nom); n += 1
    print("Subastas de letras leídas del archivo:", n, "· total letras:", len(H.get("Letras", {})), "· notas:", len(H.get("Notas", {})))
    return H


# ---------------------------------------------------------------- subastas (resultados)
def una_subasta(k):
    """Lee el Excel de resultados de la última subasta (el BC lo reemplaza en cada subasta)."""
    for _, R in filas(k):
        g = next((i for i, r in enumerate(R) if any(isinstance(c, str) and "ofertas adjudicadas" in sin(c) for c in r)), None)
        if g is None: continue
        fecha = next((c for r in R[:g] for c in r if isinstance(c, datetime.datetime)), None)
        if not fecha: continue
        conv = []
        for r in R[:g]:
            c = [x for x in r if x not in (None, "")]
            if len(c) == 2 and not isinstance(c[0], str) or (len(c) == 2 and isinstance(c[0], str) and re.match(r"^[\d,]+$", c[0])):
                d = num(str(c[0]).replace(",", "")) if not isinstance(c[0], datetime.datetime) else (c[0] - fecha).days
                m = num(c[1])
                if d and m and m < 1e6: conv.append([int(d), m])
        ja = next(j for j, c in enumerate(R[g]) if isinstance(c, str) and "ofertas adjudicadas" in sin(c))
        jr = next((j for j, c in enumerate(R[g]) if isinstance(c, str) and "ofertas rechazadas" in sin(c)), 999)
        h = R[g + 1]; sub = R[g + 2] if g + 2 < len(R) else []
        cab = lambda j: sin(h[j]) if j < len(h) and h[j] else ""
        sb = lambda j: sin(sub[j]) if j < len(sub) and sub[j] else ""
        rng = lambda a, b: range(a, min(b, len(h)))
        vr = next((j for j in rng(0, ja) if "valor nominal" in cab(j)), None)
        va = next((j for j in rng(ja, jr) if "valor nominal" in cab(j)), None)
        pc = next((j for j in rng(ja, jr) if "precio de corte" in cab(j)), None)
        rc = next((j for j in rng(ja, jr) if "rendimiento de corte" in cab(j)), None)
        rp = next((j for j in rng(ja, jr) if "rendimiento" in cab(j) and "promedio" in cab(j)), None)
        if rp is None: rp = next((j for j in rng(ja, jr) if "rendimiento" in cab(j) and "promedio" in sb(j)), None)
        ro = next((j for j in rng(0, ja) if "rendimiento" in cab(j)), None)
        di = next((j for j in rng(0, ja) if "dias" in cab(j)), None)
        ve = next((j for j in rng(0, ja) if "vencimiento" in cab(j) and "fecha" in cab(j)), None)
        X, tot = [], {}
        for r in R[g + 2:]:
            c0 = next((x for x in r if x not in (None, "")), None)
            if isinstance(c0, str) and c0.strip().startswith("DO"):
                at = lambda j: r[j] if j is not None and j < len(r) else None
                adj = at(va); des = isinstance(adj, str) and "desierta" in sin(adj)
                v = at(ve)
                X.append({"isin": c0.strip(), "venc": v.date().isoformat() if isinstance(v, datetime.datetime) else str(v or ""),
                          "dias": int(num(str(at(di)).replace(",", "")) or 0), "rec": num(at(vr)) or 0, "adj": 0 if des else (num(adj) or 0),
                          "pc": None if des else num(at(pc)), "rp": None if des else (num(at(rp)) * 100 if num(at(rp)) is not None else None),
                          "rc": None if des else (num(at(rc)) * 100 if num(at(rc)) is not None else None),
                          "ro": num(at(ro)) * 100 if num(at(ro)) is not None else None, "des": des})
            elif isinstance(c0, str) and sin(c0).startswith("totales"):
                at = lambda j: r[j] if j is not None and j < len(r) else None
                tot = {"rec": num(at(vr)), "adj": num(at(va)), "rp": (num(at(rp)) or 0) * 100 if rp is not None and num(at(rp)) else None}
        if X: return {"f": fecha.date().isoformat(), "conv": conv, "x": X, "tot": tot}
    return None


def tramo(tipo, d):
    if tipo == "Letras":
        m = min((3, 4, 6, 9, 12), key=lambda x: abs(d / 30.4 - x)); return f"{m} meses"
    if tipo == "Notas":
        a = max(1, round(d / 365)); return f"{a} año" + ("s" if a > 1 else "")
    return f"{round(d / 30.4)} meses"


def subastas(prev):
    """Acumula los resultados de cada subasta (el BC publica solo la última) y arma las series."""
    import time
    H = historial(prev, time.time() + 60 * 8)
    for k, tipo in SUB.items():
        try: r = una_subasta(k)
        except Exception as e: print("Subasta", tipo, e); r = None
        if r: H.setdefault(tipo, {})[r["f"]] = r; print("Subasta", tipo, r["f"], len(r["x"]), "emisiones")
    G = []
    for tipo in ("Letras", "Notas", "Compra de valores"):
        S_ = H.get(tipo) or {}
        if not S_: continue
        ini = min(S_)
        M, Y = {}, {}
        for f, r in S_.items():
            conv = sum(m for _, m in r["conv"]) if r["conv"] else None
            t_ = r.get("tot") or {}
            rec = sum(x["rec"] for x in r["x"]) if r["x"] else t_.get("rec"); adj = sum(x["adj"] for x in r["x"]) if r["x"] else t_.get("adj")
            if rec is None: continue
            if conv: M.setdefault("Monto convocado", {})[f] = conv
            M.setdefault("Ofertas recibidas", {})[f] = rec
            M.setdefault("Monto adjudicado", {})[f] = adj
            ad = [x for x in r["x"] if x["adj"] and x["rp"] is not None]
            if (r.get("tot") or {}).get("rp"): Y.setdefault("Promedio ponderado de la subasta", {})[f] = r["tot"]["rp"]  # el que publica el BC
            elif ad: Y.setdefault("Promedio ponderado de la subasta", {})[f] = sum(x["rp"] * x["adj"] for x in ad) / sum(x["adj"] for x in ad)
            for x in r["x"]:
                t = tramo(tipo, x["dias"])
                M.setdefault(f"Adjudicado · {t}", {})[f] = M.get(f"Adjudicado · {t}", {}).get(f, 0) + x["adj"]
                if x["rp"] is not None: Y.setdefault(f"Rendimiento promedio ponderado · {t}", {})[f] = x["rp"]
                if x["rc"] is not None: Y.setdefault(f"Rendimiento de corte · {t}", {})[f] = x["rc"]
        gid = {"Letras": "sub_let", "Notas": "sub_not", "Compra de valores": "sub_com"}[tipo]
        orden = lambda d: sorted(d, key=lambda n: (0 if not n.startswith(("Adjudicado ·", "Rendimiento")) else 1, n))
        G.append(grupo(gid + "_m", f"Subastas de {tipo.lower()} del Banco Central: montos (MM DOP)" if tipo != "Compra de valores" else "Subastas de compra de valores del Banco Central: montos (MM DOP)", "d",
                       [serie(gid + "_m_" + slug(n)[:36], n, "MM DOP", 1 if "·" in n else 0, M[n]) for n in orden(M)], ["niv"],
                       "Cada dato es una subasta. Notas: histórico oficial del Banco Central desde 2008. Letras: cada resultado archivado en el sitio del Banco Central desde 2011."))
        if Y: G.append(grupo(gid + "_r", f"Subastas de {tipo.lower()} del Banco Central: rendimientos (%)", "d",
                             [serie(gid + "_r_" + slug(n)[:36], n, "%", 1 if "·" in n else 0, Y[n], 3) for n in orden(Y)], ["niv"],
                             "Rendimiento de las ofertas adjudicadas en cada subasta, por plazo aproximado al vencimiento. Cada dato es una subasta."))
    return G, H


def omab(prev_sub=None):
    """Devuelve (grupos, archivos, estado_subastas) para monetario.json."""
    G = []
    try:
        gs, HS = subastas(prev_sub)
        for g in gs: g.setdefault("nl", "Valor"); g["rq"] = "all"
        G += gs
    except Exception as e:
        import traceback; traceback.print_exc(); HS = prev_sub or {}
    for f in (inversionistas, repos, plazo_prom, vencimientos, tasas_ti):  # noqa
        try:
            g = f()
            if g and g["series"]:
                if g["id"] == "venc": g["nl"] = "Monto que vence (MM DOP)"; g["rq"] = "all"
                G.append(g)
        except Exception as e:
            import traceback; traceback.print_exc(); print("Títulos del BC:", f.__name__, e)
    nom = {"vci": "Valores en circulación por tipo de inversionista (2014–hoy)", "vcih": "Valores en circulación por tipo de inversionista (2004–2013)",
           "repo": "Repos a plazos del BCRD (histórico)", "plazo": "Plazo promedio de vencimiento de los valores",
           "venc": "Vencimientos semanales de los valores del BC", "tpz": "Valores en circulación por plazo de colocación y plazo residual",
           "ti": "Tasas de interés de los certificados de inversión 1990–2009"}
    hoy = datetime.date.today()
    A = [{"g": "Títulos valores del Banco Central (mercado abierto)", "t": nom[k], "p": f"{MM[hoy.month - 1]}-{hoy.year}", "y": str(hoy.year),
          "yk": f"{hoy.year}-{hoy.month:02d}", "u": u, "x": u.rsplit(".", 1)[-1]} for k, u in ARCH.items() if k in nom]
    for u, t in (("https://cdn.bancentral.gov.do/documents/Requisitos_Para_Invertir.pdf", "Requisitos para invertir en el Banco Central"),):
        A.append({"g": "Títulos valores del Banco Central (mercado abierto)", "t": t, "p": "", "y": "", "yk": "", "u": u, "x": "pdf"})
    for u, t in (("Letras_bc_resultados.pdf", "Resultados de la última subasta de letras"), ("notas_resultados.pdf", "Resultados de la última subasta de notas"),
                 ("certificados_especial_resultado.pdf", "Resultados de la última subasta de certificados de inversión especial"),
                 ("letras_bc_convocatoria.pdf", "Convocatoria de la próxima subasta de letras"), ("notas_convocatoria.pdf", "Convocatoria de la próxima subasta de notas"),
                 ("Compra_de_titulos_resultados.pdf", "Resultados de la subasta de compra de valores"), ("Caracteristicas_Emisiones_Notas.pdf", "Características de las notas"),
                 ("Caracteristicas_Emisiones_Letras.pdf", "Características de las letras"), ("Caracteristicas_Emisiones_CIE.pdf", "Características de los certificados de inversión especial"),
                 ("notas_instructivo.pdf", "Instructivo de colocación primaria de valores del BC")):
        A.append({"g": "Subastas del Banco Central", "t": t, "p": f"{MM[hoy.month - 1]}-{hoy.year}", "y": str(hoy.year), "yk": f"{hoy.year}-{hoy.month:02d}", "u": B + u, "x": "pdf"})
    return G, A, HS
