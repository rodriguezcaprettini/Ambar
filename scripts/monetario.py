"""
Robot SECTOR MONETARIO Y FINANCIERO de Ámbar: lee la página del Banco Central
(https://www.bancentral.gov.do/a/d/2536-sector-monetario-y-financiero) y arma data/out/monetario.json.
Series: tasa de política monetaria y facilidades, base monetaria, agregados monetarios (M1, M2, M3),
tasas de interés bancarias activas y pasivas (MN y ME) y préstamos al sector privado por destino.
Uso: python scripts/monetario.py [--no-subir] [--forzar]
"""
import gzip, hashlib, io, json, os, re, sys, time, unicodedata, datetime as dt
import pandas as pd, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
OUT = "data/out/monetario.json"
ARCH = {"tpm": "Serie_TPM.xlsx", "base": "base_monetaria.xlsx", "agr": "agregados_monetarios.xlsx",
        "tact": "tasas_activas_mn.xlsx", "tactme": "tasas_activas_me.xlsx", "tpas": "tasas_pasivas_mn.xlsx",
        "tpasme": "tasas_pasivas_me.xlsx", "cred": "serie_prestamos_por_destino_armonizados.xlsx"}
MES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12}
URL, MOD = {}, {}


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def num(v):
    if isinstance(v, str):
        v = v.strip().replace(",", "")
        if v in ("", "-", "n.d.", "nd", "…", "--"): return None
    try:
        x = float(v)
        return None if x != x else round(x, 4)
    except (TypeError, ValueError):
        return None


def limpiar(t):
    t = " ".join(str(t).split()).strip(" -:")
    t = t.replace("Pasivos frente a otras sociedades de depósito de encaje legal", "Encaje legal").replace("Otros pasivos frente a otras sociedades de depósito a corto plazo", "Otros pasivos de corto plazo")
    t = re.sub(r"\s*\d/\s*$|\s+\d/\s+", " ", t).strip()
    return t[:1].upper() + t[1:] if t else t


def bajar(k):
    u = URL.get(k)
    if not u: raise RuntimeError(f"no está en la página: {ARCH[k]}")
    r = requests.get(u, params={"v": time.time_ns()}, headers={**UA, "Cache-Control": "no-cache"}, timeout=120)
    r.raise_for_status()
    MOD[ARCH[k]] = r.headers.get("last-modified")
    return list(pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None).values())[0]


def anio_mes(df, saltar=("total",)):
    """Filas = meses (col 0 año, col 1 mes); columnas = series con encabezados de varias filas (celdas combinadas)."""
    h0 = next(i for i in range(min(30, df.shape[0])) if re.match(r"^\s*a[nñ]o", sin(df.iat[i, 0])))
    d0 = next(i for i in range(h0 + 1, df.shape[0]) if re.match(r"\s*(19|20)\d\d", str(df.iat[i, 0])) and MES.get(sin(df.iat[i, 1])[:3]))
    cols = {}
    hdr = lambda r, c: (limpiar(df.iat[r, c]) if not pd.isna(df.iat[r, c]) else "")
    util = lambda t: t and not re.fullmatch(r"[-\d()=+ ala.]+", t) and not sin(t).startswith(("ano", "saldos en"))
    for c in range(2, df.shape[1]):
        partes = []
        for r in range(h0, d0):
            t = hdr(r, c)
            if not util(t) and any(util(hdr(rr, c)) for rr in range(r + 1, d0)):   # celda combinada a la izquierda
                for cc in range(c - 1, 1, -1):
                    if util(hdr(r, cc)): t = hdr(r, cc); break
            if util(t) and t not in partes: partes.append(t)
        if not partes: continue
        hoja = partes[-1]
        if sin(hoja) == "total" and len(partes) > 1: n = partes[-2]
        elif (len(hoja) < 8 or hoja.startswith("(")) and len(partes) > 1: n = partes[-2] + " " + hoja
        else: n = hoja
        cols[c] = re.sub(r"\s+\d/$", "", n)
    PAD = {c: [t for t in ([hdr(r, c) for r in range(h0, d0)]) if util(t)] for c in cols}
    vals, ano = {c: {} for c in cols}, None
    for i in range(d0, df.shape[0]):
        y = re.match(r"\s*((19|20)\d\d)", str(df.iat[i, 0]))
        if y: ano = int(y.group(1))
        m = MES.get(sin(df.iat[i, 1])[:3])
        if not (ano and m): continue
        for c in cols:
            v = num(df.iat[i, c])
            if v is not None: vals[c][f"{ano}-{m:02d}"] = v
    keep = [c for c, n in cols.items() if vals[c] and any(v for v in list(vals[c].values())[-24:]) and not any(s in sin(n) for s in saltar)]
    nombres = [cols[c] for c in keep]
    out = []
    for c in keep:
        n = cols[c]
        if nombres.count(n) > 1:   # nombres repetidos: se agrega el grupo de arriba
            par = [t for t in PAD[c] if t != n and sin(t) != "total"]
            n = f"{n} · {par[-2] if len(par) > 1 else par[0] if par else c}"[:120]
        out.append((n, 0, vals[c]))
    return out


def por_fecha(df):
    """Filas = conceptos (sangría = nivel), columnas = fechas (préstamos por destino)."""
    hr = next(i for i in range(20) if sum(bool(isinstance(v, (dt.datetime, pd.Timestamp)) or re.match(r"(19|20)\d\d-\d\d-\d\d", str(v))) for v in df.iloc[i]) >= 12)
    cols = {}
    for c in range(1, df.shape[1]):
        v = df.iat[hr, c]
        try: cols[c] = pd.Timestamp(v).strftime("%Y-%m")
        except Exception: pass
    out = []
    cols = {c: p for c, p in cols.items() if p >= "1990"}
    bloques = 0
    for i in range(hr + 1, df.shape[0]):
        lab = df.iat[i, 0]
        if not pd.isna(lab) and sin(lab).startswith("sector"):
            bloques += 1
            if bloques > 3 or "privado" not in sin(lab): break
        if pd.isna(lab) or not str(lab).strip(): continue
        esp = len(str(lab)) - len(str(lab).lstrip(" "))
        vals = {p: num(df.iat[i, c]) for c, p in cols.items()}
        vals = {p: v for p, v in vals.items() if v is not None}
        if vals: out.append((limpiar(lab), esp, vals))
    niveles = sorted({e for _, e, _ in out})
    res, blo = [], ""
    for n, e, v in out:
        n = re.sub(r"\s*\(\d\)", "", n).strip()
        n = n[:1] + n[1:].lower() if n.isupper() else n
        n = n.replace("m/n", "en pesos").replace("m/e", "en dólares")
        lv = min(niveles.index(e), 3)
        if lv == 0: blo = n.replace("Sector privado ", "").strip("() ")
        res.append((n if lv == 0 else f"{n} · {blo}", lv, v))
    return res


def grupo(gid, n, u, F, meds, dm="niv", defs=None):
    if u == "%":   # el Banco Central publica las tasas como fracción (0.055 = 5.5 %)
        F = [(a, b, {p: round(x * 100, 4) if abs(x) <= 1.5 else x for p, x in v.items()}) for a, b, v in F]
    S = [{"id": f"{gid}_{j}", "n": nom, "u": u, "lv": lv, "p": sorted(v), "v": [v[p] for p in sorted(v)]} for j, (nom, lv, v) in enumerate(F)]
    return {"id": gid, "n": n, "f": "m", "series": S, "meds": meds, "dm": dm, "def": defs or [S[0]["id"]]}


def main():
    subir = "--no-subir" not in sys.argv
    A = lista("2536-sector-monetario-y-financiero")
    for x in A:
        for k, f in ARCH.items():
            if x["u"].split("?")[0].lower().endswith(f.lower()): URL[k] = x["u"]
    if subir:
        import supa
        prev = {}
        if supa.bajar_archivo("estado/monetario_mod.json", "data/monetario_mod.json"):
            try: prev = json.load(open("data/monetario_mod.json"))
            except Exception: prev = {}
        ahora = {}
        for k, f in ARCH.items():
            try: ahora[f] = requests.head(URL[k], params={"v": time.time_ns()}, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
            except Exception: ahora[f] = None
        BCB = "https://cdn.bancentral.gov.do/documents/institucional/documents/balance_general.pdf"
        try: ahora["balance_general.pdf"] = requests.head(BCB, params={"v": time.time_ns()}, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
        except Exception: ahora["balance_general.pdf"] = None
        import bc_omab
        for u in bc_omab.ARCH.values():
            try: ahora[u.rsplit("/", 1)[-1]] = requests.head(u, params={"v": time.time_ns()}, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
            except Exception: ahora[u.rsplit("/", 1)[-1]] = None
        if prev and prev.get("_ver") == bc_omab.VER and all(ahora.get(f) and ahora[f] == prev.get(f) for f in list(ARCH.values()) + ["balance_general.pdf"] + [u.rsplit("/", 1)[-1] for u in bc_omab.ARCH.values()]) and "--forzar" not in sys.argv:
            print("Sector monetario: ningún archivo cambió en el Banco Central."); return
    G = []
    def intenta(k, fn):
        try: G.append(fn())
        except Exception as e: print(f"{k}: no se pudo leer ({e})")
    TAS = ["niv", "pop", "yoy"]
    SAL = ["niv", "yoy", "pop"]
    def tpm():
        F = anio_mes(bajar("tpm"))
        F = [(("Tasa de política monetaria (TPM)" if "politica" in sin(n) else "Facilidad permanente · " + n.split(" · ")[-1]), 0, v) for n, lv, v in F]
        return grupo("tpm", "Tasa de política monetaria y facilidades permanentes", "%", F, ["niv"], "niv")
    intenta("tpm", tpm)
    intenta("base", lambda: grupo("base", "Base monetaria (saldos, MM DOP)", "MM DOP", anio_mes(bajar("base")), SAL))
    intenta("agr", lambda: grupo("agr", "Agregados monetarios M1, M2 y M3 (saldos, MM DOP)", "MM DOP", anio_mes(bajar("agr")), SAL))
    intenta("cred", lambda: grupo("cred", "Préstamos al sector privado por destino (MM DOP)", "MM DOP", por_fecha(bajar("cred")), SAL))
    intenta("tact", lambda: grupo("tact", "Tasas de interés activas en pesos (bancos múltiples, %)", "%", anio_mes(bajar("tact")), ["niv"]))
    intenta("tactme", lambda: grupo("tactme", "Tasas de interés activas en dólares (bancos múltiples, %)", "%", anio_mes(bajar("tactme")), ["niv"]))
    intenta("tpas", lambda: grupo("tpas", "Tasas de interés pasivas en pesos (bancos múltiples, %)", "%", anio_mes(bajar("tpas")), ["niv"]))
    intenta("tpasme", lambda: grupo("tpasme", "Tasas de interés pasivas en dólares (bancos múltiples, %)", "%", anio_mes(bajar("tpasme")), ["niv"]))
    try:  # balance general del propio Banco Central (sus estados financieros)
        import bc_balance
        gb, AB = bc_balance.balance(subir=subir)
        if gb: G.append(gb)
        A = A + AB
        if subir: MOD["balance_general.pdf"] = ahora.get("balance_general.pdf")
    except Exception as e:
        print("Balance general del Banco Central: no se pudo leer", e)
    HS = {}
    try:  # títulos valores del Banco Central: valores en circulación, repos, plazo promedio, vencimientos, tasas históricas
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import bc_omab
        ps = {}
        if subir and supa.bajar_archivo("estado/bcrd_subastas.json", "data/bcrd_subastas.json"):
            try: ps = json.load(open("data/bcrd_subastas.json"))
            except Exception: ps = {}
        go, AO, HS = bc_omab.omab(ps)
        G += go; A = A + AO
        if subir and HS != ps:
            json.dump(HS, open("data/bcrd_subastas.json", "w"), ensure_ascii=False); supa.subir_archivo("data/bcrd_subastas.json", "estado/bcrd_subastas.json")
        if subir:
            for u in bc_omab.ARCH.values(): MOD[u.rsplit("/", 1)[-1]] = ahora.get(u.rsplit("/", 1)[-1])
            MOD["_ver"] = bc_omab.VER
    except Exception as e:
        print("Títulos valores del Banco Central: no se pudieron leer", e)
    for g in G:
        s0 = g["series"][0] if g["series"] else None
        print(g["id"], len(g["series"]), "series", (s0["p"][0] + " → " + s0["p"][-1]) if s0 else "")
        for s in g["series"][:30]: print("   ", "  " * s["lv"], s["id"], "|", s["n"][:80], "|", s["p"][-1], s["v"][-1])
    if not G: raise SystemExit("No se pudo leer ningún archivo del sector monetario.")
    M = {"fuente": "Banco Central de la República Dominicana · Sector monetario y financiero (estadísticas monetarias armonizadas y tasas de interés)",
         "titulo": "Sector monetario y financiero", "grupos": G, "archivos": A}
    M["hash"] = hashlib.sha1(json.dumps({"grupos": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["mod"] = MOD
    try: M["sub_ult"] = {tp: d[max(d)] for tp, d in HS.items() if d and not tp.startswith("_")}  # detalle por emisión de la última subasta de cada tipo
    except Exception: pass
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("monetario.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if not subir: return
    json.dump(MOD, open("data/monetario_mod.json", "w"))
    supa.subir_archivo("data/monetario_mod.json", "estado/monetario_mod.json")
    anterior = None
    if supa.bajar_archivo("estado/monetario_hash.txt", "data/monetario_hash.txt"): anterior = open("data/monetario_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en Sector monetario."); return
    supa.subir_archivo(OUT + ".gz", "monetario.json.gz")
    open("data/monetario_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/monetario_hash.txt", "estado/monetario_hash.txt")
    print("Subido monetario.json (datos nuevos).")


if __name__ == "__main__":
    main()
