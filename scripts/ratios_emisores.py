"""
Robot de RATIOS FINANCIEROS de emisores no bancarios (sección EMR).

Lee los estados financieros que cada emisor publica en su sitio (los enlaces los reúne emisores_docs.py en emdocs.json),
saca las partidas del estado de situación y del estado de resultados, y calcula indicadores de liquidez, endeudamiento,
rentabilidad y márgenes. Solo se publica un periodo si las cuentas cuadran: activos totales = pasivos totales + patrimonio
(diferencia menor a 0.5 %). Cada periodo guarda las partidas usadas y el enlace al PDF de origen para poder verificarlo.

Los bancos no van aquí: sus indicadores oficiales ya vienen de la Superintendencia de Bancos (BCO).
Uso: python scripts/ratios_emisores.py [--no-subir] [--forzar] [CODIGO ...]
"""
import datetime, gzip, hashlib, io, json, os, re, sys, unicodedata
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
MES = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
MES.update({"setiembre": 9})

def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())

# Partidas: clave → expresiones del rótulo (sin tildes, minúsculas). Se toma la primera línea que coincida.
P_COM = {
    "act": [r"^total (de )?activos?$", r"^activos? totales?$", r"^total activo$"],
    "pyp": [r"^total (de )?pasivos? y patrimonio( de los accionistas| neto)?$"],
    "ac": [r"^total (de )?activos? corrientes?$", r"^activos? corrientes?,? total$", r"^total (de )?activo corriente$"],
    "pas": [r"^total (de )?pasivos?$", r"^pasivos? totales?$", r"^total pasivo$"],
    "pc": [r"^total (de )?pasivos? corrientes?$", r"^total (de )?pasivo corriente$"],
    "pat": [r"^total (de )?patrimonio( neto)?$", r"^patrimonio,? total$", r"^total patrimonio de los accionistas$"],
    "efe": [r"^efectivo y equivalentes de efectivo$", r"^efectivo y equivalentes?$"],
    "inv": [r"^(total (de )?)?inventarios?( netos?)?$"],
    "ing": [r"^ingresos por contratos con clientes$", r"^ventas netas$", r"^ingresos (operacionales|por ventas)$", r"^ventas$", r"^ingresos de actividades ordinarias$"],
    "cv": [r"^costos? de (los )?productos vendidos$", r"^costos? de ventas?$"],
    "ub": [r"^margen bruto$", r"^utilidad bruta$", r"^ganancia bruta$"],
    "uo": [r"^utilidad (en|de) operaci[oa]n(es)?$", r"^resultado operacional( neto)?$", r"^utilidad operativa$", r"^resultado de operaci[oa]n$"],
    "gi": [r"^gastos? por intereses$", r"^gastos financieros$"],
    "un": [r"^utilidad neta( del (periodo|ejercicio))?$", r"^resultado (neto )?del (periodo|ejercicio)$", r"^ganancia neta( del periodo)?$", r"^resultados? del ejercicio$", r"^utilidades? (neta )?del periodo$", r"^ganancia neta del (ano|periodo|ejercicio)$"],
}
# Puestos de bolsa: ingresos y resultados con su propia nomenclatura (plan de cuentas de la SIMV)
P_PB = {
    "ing": [r"^total (de )?ingresos( operacionales)?$", r"^ingresos totales$", r"^resultado operacional bruto$", r"^margen operacional bruto$"],
    "uo": [r"^resultado operacional( neto)?$", r"^resultados? de (la )?operaci[oa]n$", r"^margen operacional neto$"],
}
NUM = re.compile(r"\(?-?\s?\d[\d,]*(?:\.\d+)?\)?")

def limpia(l):
    l = l.replace("–", "-").replace("—", "-")
    # números partidos por el PDF: "2 ,681,157,646" · "1 1,728,658,282" · "( 15,181,470,950)"
    for _ in range(3):
        l = re.sub(r"(?<![\d,.])(\d) ,(\d{3})", r"\1,\2", l)
        l = re.sub(r"(?<![\d,.])(\d) (\d{1,2},\d{3})", r"\1\2", l)
        l = re.sub(r"\(\s+(\d)", r"(\1", l)
    return l

def valor(t):
    neg = t.startswith("(") or t.startswith("-")
    t = re.sub(r"[^\d.]", "", t.replace(",", ""))
    if not t or not re.search(r"\d", t): return None
    v = float(t)
    return -v if neg else v

def fila(l):
    """Rótulo y cifras de una línea: los números grandes (con separador de miles o más de 3 cifras) o el guion."""
    l = limpia(l)
    toks = list(re.finditer(r"\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|\(?-?\d{4,}(?:\.\d+)?\)?|(?<=\s)-(?=\s|$)", l))
    if not toks: return None, []
    rot = l[:toks[0].start()]
    rot = re.sub(r"^[A-Z]{0,3}(\.\d+)*\s+", "", rot.strip())          # referencias tipo «C.1», «QK.3.1»
    rot = re.sub(r"\s+[\d, ]+$", "", rot)                               # números de nota al final del rótulo
    vals = [0.0 if t.group(0) == "-" else valor(t.group(0)) for t in toks]
    return sin(rot).strip(" :.-"), vals

def partidas(txt, esquema):
    R, F = {}, {}
    lineas = [x for x in txt.splitlines() if x.strip()]
    for i, l in enumerate(lineas):
        if "pat" in R and re.match(r"^\s*(\d\s+)?estados? de flujos? de efectivo\s*$", sin(l)): break   # el flujo repite rótulos (inventarios…)
        rot, vals = fila(l)
        if rot is None or not vals: continue
        if not rot and i:                                                # rótulo en la línea de arriba
            rot = sin(re.sub(r"^[A-Z]{0,3}(\.\d+)*\s+", "", lineas[i - 1]))
        for k, pats in esquema.items():
            if k in R: continue
            if any(re.search(p, rot) for p in pats):
                R[k] = vals[0]; F[k] = l.strip()[:140]
    return R, F

def descarga(S, u):
    r = S.get(u, timeout=90)
    r.raise_for_status()
    return r.content

def texto(pdf, max_pag=12):
    import pdfplumber
    out = []
    with pdfplumber.open(io.BytesIO(pdf)) as p:
        for pg in p.pages[:max_pag]:
            out.append(pg.extract_text() or "")
    return out

def ocr(pdf, max_pag=8):
    """Estados escaneados (imagen): reconocimiento óptico con Tesseract en español. Solo se publica si las cuentas cuadran."""
    import shutil, subprocess
    if not shutil.which("tesseract"):                                   # se instala solo cuando hace falta (no en cada corrida)
        subprocess.run("sudo apt-get -qq update && sudo apt-get -qq install -y tesseract-ocr tesseract-ocr-spa poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pytesseract", "pdf2image"], check=True)
    import pytesseract
    from pdf2image import convert_from_bytes
    imgs = convert_from_bytes(pdf, dpi=300, first_page=1, last_page=max_pag)
    return [pytesseract.image_to_string(im, lang="spa", config="--psm 6") for im in imgs]

def ratios(x, meses, pb=False):
    g = lambda k: x.get(k)
    d = lambda a, b: (a / b) if a is not None and b not in (None, 0) else None
    an = 12 / meses if meses else None
    R = {}
    R["liq"] = d(g("ac"), g("pc"))
    R["acida"] = d(g("ac") - g("inv"), g("pc")) if g("ac") is not None and g("inv") is not None else None
    R["end"] = d(g("pas"), g("act"))
    R["dpat"] = d(g("pas"), g("pat"))
    R["apal"] = d(g("act"), g("pat"))
    R["mb"] = d(g("ub"), g("ing"))
    R["mo"] = d(g("uo"), g("ing"))
    R["mn"] = d(g("un"), g("ing"))
    R["roa"] = d(g("un") * an, g("act")) if g("un") is not None and an else None
    R["roe"] = d(g("un") * an, g("pat")) if g("un") is not None and an else None
    R["cob"] = d(g("uo"), abs(g("gi"))) if g("gi") else None
    return {k: round(v, 4) for k, v in R.items() if v is not None}

# ---------- emisores ----------
def periodo_de(t, u):
    s = sin(t + " " + u.rsplit("/", 1)[-1].replace("-", " ").replace("_", " ").replace(".", " "))
    m = re.search(r"\b(\d{1,2}) (\d{2}) (20\d{2}|\d{2})\b", s)                   # 30 06 2026
    if m and 1 <= int(m.group(2)) <= 12:
        y = int(m.group(3)); y = y + 2000 if y < 100 else y
        return f"{y}-{int(m.group(2)):02d}"
    m = re.search(r"(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)\D{0,12}(20\d{2})", s)
    if m: return f"{m.group(2)}-{MES[m.group(1)]:02d}"
    if "semestre" in s or "semestral" in s:
        y = re.search(r"\b(20\d{2})\b", s)
        if y and re.search(r"\b(primer|1er)\b", s): return f"{y.group(1)}-06"
        if y and re.search(r"\b(segundo|2do)\b", s): return f"{y.group(1)}-12"
    tri = {"1er": 3, "primer": 3, "2do": 6, "segundo": 6, "3er": 9, "tercer": 9, "4to": 12, "cuarto": 12, "ene mar": 3, "abr jun": 6, "jul sep": 9, "jul sept": 9, "oct dic": 12}
    y = re.search(r"\b(20\d{2})\b", s)
    for k, mm in tri.items():
        if re.search(r"\b" + k + r"\b", s) and y: return f"{y.group(1)}-{mm:02d}"
    m = re.search(r"sept?\D?(\d{2})\b", s)
    if m and "trimestre" in s: return f"20{m.group(1)}-09"
    m = re.search(r"jun\D?(\d{2})\b", s)
    if m and "trimestre" in s: return f"20{m.group(1)}-06"
    return None

CFG = {
    # Pasteurizadora Rica (Fideicomiso Rica 03-FU): estados trimestrales separados, con comparativo y columna de variación
    "VF1RIC01": {"n": "Pasteurizadora Rica", "doc": r"trimestre|separado|ef(s)? ", "no": r"scanned|comunicacion|reporte|ccd", "pb": False},
    # Parval: estados semestrales (junio) y auditados (diciembre)
    "PARVA": {"n": "Parallax Valores", "doc": r"semestral|auditad", "no": r"notas estados|resumid|interinos", "pb": True},
    # Alpha: estados trimestrales completos (unificados)
    "AOCISA": {"n": "César Iglesias", "doc": r"estados? financieros|financial statements|eeff|\bef\b", "no": r"memoria|informe|acta|hecho|calificacion|prospecto", "pb": False},
    "ALPHA": {"n": "Alpha Inversiones", "doc": r"unificad|trimestral|semestral|completo", "no": r"flujo|patrimonio|integrales|sivem|activos|pasivos", "pb": True},
}

def procesa(S, cod, cfg, docs, cache, maxp=10):
    vistos, out, log = set(), [], []
    for d in docs:
        if d["c"] != "fin": continue
        t, u = d["t"], d["u"]
        if not re.search(cfg["doc"], sin(t + " " + u)) or re.search(cfg["no"], sin(t + " " + u)): continue
        p = periodo_de(t, u)
        if not p or p in vistos or p < "2019" or p[5:7] not in ("03", "06", "09", "12"): continue
        if u in cache: out.append(cache[u]); vistos.add(p); continue
        try: pdf = descarga(S, u)
        except Exception as e: log.append(f"{p}: no se pudo bajar ({type(e).__name__})"); continue
        try: pags = texto(pdf)
        except Exception as e: log.append(f"{p}: PDF ilegible"); continue
        txt = "\n".join(pags); via = "texto"
        if len(txt) < 400:
            try: txt = "\n".join(ocr(pdf)); via = "ocr"
            except Exception as e: log.append(f"{p}: PDF escaneado y el OCR falló ({type(e).__name__})"); continue
        esq = dict(P_COM); 
        if cfg["pb"]: esq.update(P_PB)
        x, F = partidas(txt, esq)
        if x.get("act") is None and x.get("pyp") is not None: x["act"] = x["pyp"]; F["act"] = F["pyp"]
        ok = all(x.get(k) is not None for k in ("act", "pas", "pat")) and abs(x["act"] - x["pas"] - x["pat"]) <= 0.005 * abs(x["act"])
        if not ok:
            log.append(f"{p}: no cuadra o faltan partidas ({ {k: x.get(k) for k in ('act','pas','pat')} })"); continue
        meses = int(p[5:7])
        esc = 1000 if abs(x["act"]) < 5e8 else 1                       # estados en miles de RD$ → a pesos
        x = {k: v * esc for k, v in x.items() if k != "pyp"}
        out.append({"p": p, "t": t[:120], "u": u, "x": x, "f": {k: v for k, v in F.items() if k != "pyp"}, "r": ratios(x, meses, cfg["pb"]), "meses": meses, "via": via, "esc": esc})
        vistos.add(p)
        if len(out) >= maxp: break
    out.sort(key=lambda z: z["p"], reverse=True)
    return out, log

def main():
    subir = "--no-subir" not in sys.argv
    pedidos = [a for a in sys.argv[1:] if not a.startswith("--")]
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import supa
    if subir and "--forzar" not in sys.argv and supa.bajar_archivo("estado/ratios_emisores_ult.txt", "data/rat_ult.txt"):
        u = datetime.datetime.fromisoformat(open("data/rat_ult.txt").read().strip())
        if datetime.datetime.now(datetime.timezone.utc) - u < datetime.timedelta(days=1):
            print("Ratios de emisores: revisados hace menos de un día"); return
    os.makedirs("data", exist_ok=True)
    if not supa.bajar_archivo("emdocs.json.gz", "data/emdocs.json.gz"): raise SystemExit("No hay emdocs.json.gz")
    E = json.loads(gzip.decompress(open("data/emdocs.json.gz", "rb").read()))["ents"]
    S = requests.Session(); S.headers.update(UA)
    cache = {}
    if supa.bajar_archivo("ratios_emisores.json.gz", "data/rat_prev.json.gz") and "--forzar" not in sys.argv:
        try:
            for e in json.loads(gzip.decompress(open("data/rat_prev.json.gz", "rb").read()))["ents"].values():
                for z in e.get("per", []): cache[z["u"]] = z
        except Exception: pass
    R = {}
    for cod, cfg in CFG.items():
        if pedidos and cod not in pedidos: continue
        docs = sorted(E.get(cod, {}).get("docs", []), key=lambda d: d.get("d") or "", reverse=True)
        per, log = procesa(S, cod, cfg, docs, cache)
        R[cod] = {"n": cfg["n"], "pb": cfg["pb"], "per": per, "log": log[:20]}
        print(f"{cod:9} {len(per)} periodos ·", [p["p"] for p in per], "· descartados:", len(log))
        for l in log[:8]: print("    ", l)
    out = {"actualizado": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M"), "ents": R}
    os.makedirs("data/out", exist_ok=True)
    open("data/out/ratios_emisores.json.gz", "wb").write(gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode(), 9))
    if subir and not pedidos:
        supa.subir_archivo("data/out/ratios_emisores.json.gz", "ratios_emisores.json.gz")
        open("data/rat_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat())
        supa.subir_archivo("data/rat_ult.txt", "estado/ratios_emisores_ult.txt")
        print("Subido ratios_emisores.json.gz")

if __name__ == "__main__":
    main()
