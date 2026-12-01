"""
Robot SECTOR FISCAL de Ámbar: lee la página de Sector fiscal del Banco Central
(https://www.bancentral.gov.do/a/d/2535-sector-fiscal) y arma data/out/fiscal.json para MACRO → Sector fiscal.
Series: operaciones del Gobierno Central, resto del SPNF y SPNF consolidado (mensual y anual, MM DOP) y anual en % del PIB.
Guarda también la lista de archivos de la página vigente y de la histórica (4419) para la pestaña Archivos.
Uso: python scripts/fiscal.py [--no-subir] [--forzar]
"""
import gzip, hashlib, io, json, os, re, sys, time, unicodedata
import pandas as pd, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista

B = "https://cdn.bancentral.gov.do/documents/estadisticas/documents/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
OUT = "data/out/fiscal.json"
ARCH = {"m": "Operaciones_Mensual.xlsx", "a": "Operaciones_Anual.xlsx", "p": "Operaciones_PIB_Anual.xlsx"}
MES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12}
BLOQ = [("gc", "gobierno central"), ("rsp", "resto del sector publico"), ("spnf", "sector publico no financiero")]
MOD, URL = {}, {}


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def num(v):
    try:
        x = float(v)
        return None if x != x else round(x, 4)
    except (TypeError, ValueError):
        return None


def bajar(k):
    u = URL.get(k) or B + ARCH[k]
    r = requests.get(u, params={"v": time.time_ns()}, headers={**UA, "Cache-Control": "no-cache"}, timeout=120)
    r.raise_for_status()
    MOD[ARCH[k]] = r.headers.get("last-modified")
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)


def hoja(H, *nombres):
    for n in H:
        if any(sin(n).startswith(sin(x)) for x in nombres): return H[n]
    return next(iter(H.values()))


def limpiar(t):
    t = " ".join(str(t).split())
    t = re.sub(r"(?<=[A-Za-zÁÉÍÓÚáéíóúñ\)])\s?\d{1,2}/?$", "", t)          # nota al pie al final
    t = re.sub(r"\s*\d/\s*", " ", t).strip(" :")
    return t


def filas(df, cols):
    """cols: {columna: 'AAAA-MM'}. Devuelve [(bloque, código, nombre, nivel, {periodo: valor})]."""
    out, bloque, pila = [], "gc", []
    for i in range(df.shape[0]):
        cod = df.iat[i, 0]
        cod = "" if pd.isna(cod) else str(cod).strip()
        if re.fullmatch(r"\d+\.0", cod): cod = cod[:-2]
        lab = df.iat[i, 1] if df.shape[1] > 1 else None
        if pd.isna(lab) or not str(lab).strip(): continue
        t = sin(lab)
        vals = {p: num(df.iat[i, c]) for c, p in cols.items()}
        vals = {p: v for p, v in vals.items() if v is not None}
        if not vals:
            for k, clave in BLOQ:
                if t.startswith(clave) and t.upper() == t or t.startswith(clave) and len(t) < 45:
                    bloque, pila = k, []
            continue
        if "% pib" in t or t.startswith("memo") or "estado de operaciones" in t or "millones" in t or sin(cod).startswith("codigo"): continue
        n = limpiar(lab)
        if cod.isdigit():
            lv = min(len(cod) - 1, 3)
            pila = pila[:lv] + [n]
        elif cod:
            lv = 0; pila = [n]
        else:
            lv = min(len(pila), 3)
            gen = re.match(r"(de los cuales|de las cuales|emisiones|amortizaciones|resto|otros?)\b", sin(n))
            if gen and pila: n = f"{pila[-1]} · {n[0].lower() + n[1:] if sin(n).startswith('de ') else n}"
        out.append((bloque, cod, n, lv, vals))
    return out


def mensual(df):
    cols, ano = {}, None
    for c in range(2, df.shape[1]):
        y = re.match(r"\s*((19|20)\d\d)", str(df.iat[0, c]))
        if y: ano = int(y.group(1))
        m = MES.get(sin(df.iat[1, c])[:3]) if not pd.isna(df.iat[1, c]) else None
        if ano and m and not re.search(r"-", str(df.iat[1, c])): cols[c] = f"{ano:04d}-{m:02d}"
    return cols


def anual(df):
    for h in range(0, 6):
        cols = {}
        for c in range(2, df.shape[1]):
            m = re.match(r"\s*((19|20)\d\d)", str(df.iat[h, c]).replace(".0", ""))
            if m: cols[c] = m.group(1) + "-01"
        if len(cols) > 5: return cols
    return {}


def grupos(F, f, sufijo, u, nombres):
    G, usados = [], set()
    for k, nom in nombres:
        S = []
        for j, (b, cod, n, lv, vals) in enumerate(F):
            if b != k: continue
            sid = f"{k}{sufijo}_{cod or 'x' + str(j)}"
            while sid in usados: sid += "b"
            usados.add(sid)
            p = sorted(vals)
            S.append({"id": sid, "n": n, "u": u, "lv": lv, "p": p, "v": [vals[x] for x in p]})
        if S:
            ids = [s["id"] for s in S]
            d = [x for x in (f"{k}{sufijo}_1", f"{k}{sufijo}_2M") if x in ids] or [f"{k}{sufijo}_NLB" if f"{k}{sufijo}_NLB" in ids else ids[0]]
            G.append({"id": k + sufijo, "n": nom, "f": f, "series": S, "def": d})
    return G


NOM = {"gc": "Gobierno Central presupuestario", "rsp": "Resto del sector público no financiero", "spnf": "Sector público no financiero consolidado"}


def main():
    subir = "--no-subir" not in sys.argv
    try:
        A = lista("2535-sector-fiscal")
        for x in A:
            for k, f in ARCH.items():
                if x["u"].split("?")[0].lower().endswith(f.lower()): URL[k] = x["u"]
    except Exception as e:
        print("No se pudo leer la página fiscal:", e); A = []
    try:
        Hst = lista("4419-sector-fiscal-historico")
        for x in Hst: x["g"] = "Histórico · " + (x["g"] or "Sector fiscal")
        A += Hst
    except Exception as e:
        print("No se pudo leer la página histórica:", e)
    if subir:
        import supa
        prev = {}
        if supa.bajar_archivo("estado/fiscal_mod.json", "data/fiscal_mod.json"):
            try: prev = json.load(open("data/fiscal_mod.json"))
            except Exception: prev = {}
        ahora = {}
        for k, f in ARCH.items():
            try: ahora[f] = requests.head(URL.get(k) or B + f, params={"v": time.time_ns()}, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
            except Exception: ahora[f] = None
        if prev and all(ahora.get(f) and ahora[f] == prev.get(f) for f in ARCH.values()) and "--forzar" not in sys.argv:
            print("Sector fiscal: ningún archivo cambió en el Banco Central."); return

    dm = hoja(bajar("m"), "flujos")
    Fm = filas(dm, mensual(dm))
    da = hoja(bajar("a"), "anual")
    Fa = filas(da, anual(da))
    dp = hoja(bajar("p"), "% pib", "pib")
    Fp = filas(dp, anual(dp))
    G = grupos(Fm, "m", "", "MM DOP", [(k, NOM[k] + " · mensual") for k in NOM])
    G += grupos(Fa, "a", "a", "MM DOP", [(k, NOM[k] + " · anual") for k in NOM])
    G += grupos(Fp, "a", "p", "% PIB", [(k, NOM[k] + " · % del PIB") for k in NOM])
    for g in G:
        g["meds"] = ["niv", "yoy", "ytd", "s12"] if g["f"] == "m" else (["niv"] if g["series"][0]["u"] == "% PIB" else ["niv", "yoy"])
        print(g["id"], g["f"], len(g["series"]), "series ·", g["series"][0]["n"][:50], g["series"][0]["p"][0], "→", g["series"][0]["p"][-1])
        for s in g["series"][:60]: print("   ", "  " * s["lv"], s["id"], "|", s["n"][:70], "|", s["v"][-1])
    M = {"fuente": "Banco Central de la República Dominicana · Sector fiscal (operaciones del sector público no financiero, MEFP 2014)", "titulo": "Sector fiscal", "grupos": G, "archivos": A}
    print("archivos:", len(A))
    cuerpo = json.dumps({"grupos": G}, sort_keys=True).encode()
    M["hash"] = hashlib.sha1(cuerpo).hexdigest()
    M["mod"] = MOD
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("fiscal.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if not subir: return
    json.dump(MOD, open("data/fiscal_mod.json", "w"))
    supa.subir_archivo("data/fiscal_mod.json", "estado/fiscal_mod.json")
    anterior = None
    if supa.bajar_archivo("estado/fiscal_hash.txt", "data/fiscal_hash.txt"): anterior = open("data/fiscal_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Sector fiscal."); return
    supa.subir_archivo(OUT + ".gz", "fiscal.json.gz")
    open("data/fiscal_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/fiscal_hash.txt", "estado/fiscal_hash.txt")
    print("Subido fiscal.json (datos nuevos).")


if __name__ == "__main__":
    main()
