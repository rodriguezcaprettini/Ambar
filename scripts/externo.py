"""
Robot SECTOR EXTERNO de Ámbar: lee la página de Sector externo del Banco Central
(https://www.bancentral.gov.do/a/d/2532-sector-externo) y arma data/out/externo.json para MACRO → Sector externo.
Series: balanza de pagos (MBP6), exportaciones, importaciones, servicios (turismo), inversión extranjera directa,
remesas, reservas internacionales y deuda pública consolidada. Guarda también la lista de archivos de la página.
Uso: python scripts/externo.py [--no-subir] [--forzar]
"""
import gzip, hashlib, io, json, os, re, sys, time, unicodedata
import pandas as pd, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
OUT = "data/out/externo.json"
ARCH = {"bop": "bpagos_trim_6.xlsx", "exp": "Exportaciones_Trimestrales_6.xlsx", "imp": "Importaciones_Trimestrales_6.xlsx",
        "serv": "Balanza-de-Servicios-trimestral.xlsx", "ied": "inversion_ext_sector_6.xlsx", "rem": "Remesas_6.xlsx",
        "res": "reservas_internacionales.xlsx", "deuda": "Deuda_Consolidada_Por_Sector_Trimestral.xlsx"}
MES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12}
TRI = {"e-m": 1, "a-j": 4, "j-s": 7, "o-d": 10, "i": 1, "ii": 4, "iii": 7, "iv": 10}
URL, MOD = {}, {}


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def num(v):
    if isinstance(v, str):
        v = v.strip().replace(",", "")
        if v in ("", "-", "n.d.", "nd", "…"): return None
    try:
        x = float(v)
        return None if x != x else round(x, 4)
    except (TypeError, ValueError):
        return None


def bajar(k):
    u = URL.get(k)
    if not u: raise RuntimeError(f"no está en la página: {ARCH[k]}")
    r = requests.get(u, params={"v": time.time_ns()}, headers={**UA, "Cache-Control": "no-cache"}, timeout=120)
    r.raise_for_status()
    MOD[ARCH[k]] = r.headers.get("last-modified")
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)


def nivel(lab, ult):
    t = str(lab).strip()
    m = re.match(r"^(\d+(?:\.\d+)*)\.?\s", t)
    if m: return min(m.group(1).count("."), 3), True
    if re.match(r"^[IVX]+\.\s", t): return 0, True
    if re.match(r"^[A-Z]\.\s", t): return 1, True
    if t.startswith("-"): return min(ult + 1, 3), False
    return (min(ult + 1, 3) if ult is not None else 0), False


def limpiar(t):
    t = " ".join(str(t).split()).strip(" -:")
    t = re.sub(r"^(\d+(?:\.\d+)*\.?|[IVX]+\.|[A-Z]\.)\s+", "", t)
    t = re.sub(r"\s*\d/\s*$|(?<=[a-záéíóúñ\)])\d{1,2}$", "", t)
    return t[:1].upper() + t[1:]


def trimestral(df, maxc=None):
    """Tabla con años en una fila y trimestres (E-M/A-J/J-S/O-D o I-IV) en otra; etiquetas en la primera columna con texto."""
    qrow = max(i for i in range(min(20, df.shape[0])) if sum(1 for v in df.iloc[i] if sin(v) in TRI) >= 6)
    cols, ano = {}, None
    for c in range(df.shape[1]):
        for r in range(qrow - 1, max(-1, qrow - 6), -1):
            y = re.match(r"\s*((19|20)\d\d)", str(df.iat[r, c]).replace(".0", ""))
            if y: ano = int(y.group(1)); break
        q = TRI.get(sin(df.iat[qrow, c]))
        if q and ano: cols[c] = f"{ano:04d}-{q:02d}"
    c0 = min(cols)
    lc = max(range(c0), key=lambda c: sum(isinstance(v, str) and len(v.strip()) > 3 for v in df.iloc[qrow + 1:, c]))
    return filas(df, qrow + 1, lc, cols)


def filas(df, r0, lc, cols):
    out, ult = [], None
    for i in range(r0, df.shape[0]):
        lab = df.iat[i, lc]
        if pd.isna(lab) or not str(lab).strip(): continue
        t = sin(lab)
        if t.startswith(("fuente", "nota", "*", "(*", "cifras", "1/", "2/", "p/", "elaborad")) or len(t) > 140: continue
        vals = {p: num(df.iat[i, c]) for c, p in cols.items()}
        vals = {p: v for p, v in vals.items() if v is not None}
        if not vals: continue
        lv, numerada = nivel(lab, ult)
        if numerada: ult = lv
        out.append((limpiar(lab), lv, vals))
    return out


def mensual_por_anio(df, escala=1.0):
    """Meses en filas (Enero…Diciembre) y años en columnas (Remesas)."""
    yrow = next(i for i in range(15) if sum(1 for v in df.iloc[i] if re.match(r"\s*(19|20)\d\d", str(v))) >= 5)
    vals = {}
    for i in range(yrow + 1, df.shape[0]):
        m = MES.get(sin(df.iat[i, 0])[:3])
        if not m: continue
        for c in range(1, df.shape[1]):
            y = re.match(r"\s*((19|20)\d\d)", str(df.iat[yrow, c]))
            v = num(df.iat[i, c])
            if y and v is not None: vals[f"{y.group(1)}-{m:02d}"] = round(v * escala, 2)
    return vals


def reservas(df):
    yrow = next(i for i in range(12) if sum(1 for v in df.iloc[i] if re.match(r"\s*(19|20)\d\d", str(v))) >= 5)
    trow = next(i for i in range(yrow, yrow + 4) if any(sin(v) == "brutas" for v in df.iloc[i]))
    B, N, ano = {}, {}, None
    for c in range(1, df.shape[1]):
        y = re.match(r"\s*((19|20)\d\d)", str(df.iat[yrow, c]).replace(".0", ""))
        if y: ano = int(y.group(1))
        tipo = sin(df.iat[trow, c])
        tipo = "brutas" if tipo.startswith("bruta") else "netas" if tipo.startswith("neta") else ""
        if not ano or not tipo: continue
        for i in range(trow + 1, df.shape[0]):
            m = MES.get(sin(df.iat[i, 0])[:3]); v = num(df.iat[i, c])
            if m and v is not None: (B if tipo == "brutas" else N)[f"{ano}-{m:02d}"] = v
    return B, N


def deuda(df):
    hrow = next(i for i in range(15) if sum(1 for v in df.iloc[i] if re.match(r"^[A-Za-z]{3}-\d\d$", str(v).strip())) >= 6)
    cols = {}
    for c in range(df.shape[1]):
        m = re.match(r"^([A-Za-z]{3})-(\d\d)$", str(df.iat[hrow, c]).strip())
        if m and MES.get(sin(m[1])): cols[c] = f"20{m[2]}-{(MES[sin(m[1])] - 1) // 3 * 3 + 1:02d}"
    out, sec = [], ""
    for n, lv, v in filas(df, hrow + 1, 0, cols):
        t = sin(n)
        if "producto interno bruto" in t: continue
        if "consolidada" in t: out.append((n[:1] + n[1:].lower(), 0, v)); continue
        if t.startswith(("deuda externa", "deuda interna", "de los cuales")): out.append((f"{sec} · {n}" if sec else n, 2, v)); continue
        sec = n[:1] + n[1:].lower() if n.isupper() else n
        out.append((sec, 1, v))
    return out


def serie(sid, n, u, lv, vals):
    p = sorted(vals)
    return {"id": sid, "n": n, "u": u, "lv": lv, "p": p, "v": [vals[x] for x in p]}


def grupo(gid, n, f, u, F, meds=None, dm=None):
    S, vistos = [], set()
    todos = sorted({p for _, _, v in F for p in v})
    vacios = {p for p in todos if all(not v.get(p) for _, _, v in F)}   # columnas sin datos todavía (ceros de relleno)
    F = [(n, lv, {p: x for p, x in v.items() if p not in vacios}) for n, lv, v in F]
    F = [f for f in F if f[2]]
    for j, (nom, lv, vals) in enumerate(F):
        sid = f"{gid}_{j}"
        S.append(serie(sid, nom, u, lv, vals))
    g = {"id": gid, "n": n, "f": f, "series": S, "def": [S[0]["id"]] if S else []}
    if meds: g["meds"] = meds
    if dm: g["dm"] = dm
    return g


def main():
    subir = "--no-subir" not in sys.argv
    A = lista("2532-sector-externo")
    for x in A:
        for k, f in ARCH.items():
            if x["u"].split("?")[0].lower().endswith(f.lower()): URL[k] = x["u"]
    if subir:
        import supa
        prev = {}
        if supa.bajar_archivo("estado/externo_mod.json", "data/externo_mod.json"):
            try: prev = json.load(open("data/externo_mod.json"))
            except Exception: prev = {}
        ahora = {}
        for k, f in ARCH.items():
            try: ahora[f] = requests.head(URL[k], params={"v": time.time_ns()}, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
            except Exception: ahora[f] = None
        if prev and all(ahora.get(f) and ahora[f] == prev.get(f) for f in ARCH.values()) and "--forzar" not in sys.argv:
            print("Sector externo: ningún archivo cambió en el Banco Central."); return
    G = []
    def intenta(nombre, fn):
        try:
            g = fn()
            for x in (g if isinstance(g, list) else [g]): G.append(x)
        except Exception as e:
            print(f"{nombre}: no se pudo leer ({e})")
    H = {}
    def hoja(k, i=0):
        if k not in H: H[k] = bajar(k)
        return list(H[k].values())[i]
    QM = ["niv", "yoy", "ytd", "s4"]
    intenta("bop", lambda: grupo("bop", "Balanza de pagos (trimestral)", "q", "MM USD", trimestral(hoja("bop")), QM, "niv"))
    intenta("exp", lambda: grupo("exp", "Exportaciones por sector (trimestral)", "q", "MM USD", trimestral(hoja("exp")), QM, "niv"))
    intenta("imp", lambda: grupo("imp", "Importaciones por uso o destino (trimestral)", "q", "MM USD", trimestral(hoja("imp")), QM, "niv"))
    intenta("serv", lambda: grupo("serv", "Balanza de servicios y turismo (trimestral)", "q", "MM USD", trimestral(hoja("serv")), QM, "niv"))
    intenta("ied", lambda: grupo("ied", "Inversión extranjera directa por actividad (trimestral)", "q", "MM USD", trimestral(hoja("ied")), QM, "niv"))
    def rem():
        v = mensual_por_anio(hoja("rem"), 1e-6)
        return grupo("rem", "Remesas familiares recibidas (mensual)", "m", "MM USD", [("Remesas recibidas", 0, v)], ["niv", "yoy", "ytd", "s12"], "niv")
    intenta("rem", rem)
    def res():
        b, n = reservas(hoja("res"))
        return grupo("res", "Reservas internacionales (mensual)", "m", "MM USD", [("Reservas internacionales brutas", 0, b), ("Reservas internacionales netas", 0, n)], ["niv", "yoy", "pop"], "niv")
    intenta("res", res)
    def pct(F):
        # la hoja de % del PIB viene como fracción (0.57 = 57 %): se pasa a porcentaje
        mx = max((abs(x) for _, _, v in F for x in v.values() if x is not None), default=0)
        return [(n, l, {p: (round(x * 100, 4) if x is not None else None) for p, x in v.items()}) for n, l, v in F] if 0 < mx <= 1.5 else F
    def deu():
        return [grupo("deuda", "Deuda pública consolidada (trimestral, MM USD)", "q", "MM USD", deuda(hoja("deuda", 0)), ["niv", "yoy"], "niv"),
                grupo("deudap", "Deuda pública consolidada (trimestral, % del PIB)", "q", "% PIB", pct(deuda(hoja("deuda", 1))), ["niv"], "niv")]
    intenta("deuda", deu)
    for g in G:
        s0 = g["series"][0] if g["series"] else None
        print(g["id"], g["f"], len(g["series"]), "series", (s0["p"][0] + " → " + s0["p"][-1]) if s0 else "")
        for s in g["series"][:40]: print("   ", "  " * s["lv"], s["id"], "|", s["n"][:70], "|", s["p"][-1], s["v"][-1])
    if not G: raise SystemExit("No se pudo leer ningún archivo del sector externo.")
    M = {"fuente": "Banco Central de la República Dominicana · Sector externo (balanza de pagos MBP6, remesas, reservas y deuda pública)",
         "titulo": "Sector externo", "grupos": G, "archivos": A}
    M["hash"] = hashlib.sha1(json.dumps({"grupos": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["mod"] = MOD
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("externo.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if not subir: return
    json.dump(MOD, open("data/externo_mod.json", "w"))
    supa.subir_archivo("data/externo_mod.json", "estado/externo_mod.json")
    anterior = None
    if supa.bajar_archivo("estado/externo_hash.txt", "data/externo_hash.txt"): anterior = open("data/externo_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Sector externo."); return
    supa.subir_archivo(OUT + ".gz", "externo.json.gz")
    open("data/externo_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/externo_hash.txt", "estado/externo_hash.txt")
    print("Subido externo.json (datos nuevos).")


if __name__ == "__main__":
    main()
