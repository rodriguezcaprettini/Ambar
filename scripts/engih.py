"""
Robot ENGIH de Ámbar: lee los cuadros anexos de la Encuesta Nacional de Gastos e Ingresos de los Hogares 2018
del Banco Central (https://www.bancentral.gov.do/a/d/4796-engih-2018) y arma data/out/engih.json.
Es una encuesta única (no una serie de tiempo): cada cuadro se guarda como tabla con sus columnas.
Uso: python scripts/engih.py [--no-subir] [--forzar]
"""
import gzip, hashlib, io, json, os, re, sys, unicodedata
import pandas as pd, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista, UA

OUT = "data/out/engih.json"
PAG = "4796-engih-2018"
ARCH = [("Cuadros_Gastos.xlsx", "Gastos"), ("Cuadros_Ingresos.xlsx", "Ingresos")]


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


def txt(v):
    return "" if v is None or (isinstance(v, float) and v != v) else " ".join(str(v).replace("\xa0", " ").split())


def cuadro(df, nombre):
    R = [[df.iat[i, j] for j in range(df.shape[1])] for i in range(df.shape[0])]
    datos = [i for i, r in enumerate(R) if txt(r[0]) and not num(txt(r[0])) and any(num(c) is not None for c in r[1:]) and not sin(txt(r[0])).startswith("fuente")]
    if len(datos) < 2: return None
    i0 = datos[0]
    # título: textos antes del encabezado; encabezado: filas con texto entre el título y la primera fila de datos
    enc = [i for i in range(i0) if sum(1 for c in R[i][1:] if txt(c)) >= 1]
    tit_f = [i for i in range(i0) if i not in enc and txt(R[i][0])]
    titulo = " ".join(txt(R[i][0]) for i in tit_f) or nombre
    ncol = max(len(r) for r in R)
    cols = [j for j in range(1, ncol) if any(num(R[i][j]) is not None for i in datos if j < len(R[i]))]
    nivel = []
    for i in enc:
        act, f = "", {}
        for j in range(1, ncol):
            t = txt(R[i][j]) if j < len(R[i]) else ""
            if t: act = t
            f[j] = act if i != enc[-1] else t
        nivel.append(f)
    heads = []
    for j in cols:
        p = []
        for f in nivel:
            if f[j] and (not p or p[-1] != f[j]): p.append(f[j])
        heads.append(" · ".join(p) or f"Columna {j}")
    pct = [bool(re.search(r"distribuci|participaci|\(%\)|porcentaje|%", sin(h))) for h in heads]
    for k, j in enumerate(cols):   # columnas que son proporciones (0 a 1) aunque el encabezado no lo diga
        V = [num(R[i][j]) for i in datos if j < len(R[i]) and num(R[i][j]) is not None]
        if V and sum(1 for v in V if 0 <= abs(v) <= 1.0001) >= 0.6 * len(V): pct[k] = True
    filas = []
    for i in datos:
        r = R[i]
        et = txt(r[0])
        vals = []
        for k, j in enumerate(cols):
            v = num(r[j]) if j < len(r) else None
            if v is not None and pct[k] and abs(v) <= 1.0001: v = v * 100
            vals.append(None if v is None else round(v, 4))
        if all(v is None or v == 0 for v in vals): continue
        filas.append([et] + vals)
    if len(filas) < 2: return None
    rp = bool(re.search(r"porcentaje|%|asegurado", " ".join(sin(f[0]) for f in filas)))
    return {"n": titulo, "h": [txt(R[enc[-1]][0]) if enc and txt(R[enc[-1]][0]) else "Concepto"] + heads, "pct": pct, "filas": filas}


def main():
    subir = "--no-subir" not in sys.argv
    A = lista(PAG)
    URL = {re.sub(r"%5C|\\", "/", x["u"].split("?")[0]).split("/")[-1]: x["u"] for x in A}
    G, MOD = [], {}
    if subir and "--forzar" not in sys.argv:
        import supa
        hm = {f: requests.head(URL[f], headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified") for f, _ in ARCH}
        prev = {}
        if supa.bajar_archivo("estado/engih_mod.json", "data/engih_mod.json"):
            try: prev = json.load(open("data/engih_mod.json"))
            except Exception: prev = {}
        if all(hm.get(f) and prev.get(f) == hm.get(f) for f, _ in ARCH):
            print("ENGIH: los cuadros no cambiaron."); return
    for f, tema in ARCH:
        r = requests.get(URL[f], headers=UA, timeout=120); r.raise_for_status()
        MOD[f] = r.headers.get("last-modified")
        X = pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)
        k = 0
        for nom, df in X.items():
            if sin(nom) in ("portada", "indice") or df.shape[0] < 3: continue
            if re.search(r"tabulaci|estructura original|^engih|^transferencias$|corriente por quintil|precisi|^prec", sin(nom)): continue
            try: c = cuadro(df, nom)
            except Exception as e: print("  ", nom, "error:", e); c = None
            if not c or re.search(r"precision estadistica|estructura original|^engih 2018 \(", sin(c["n"])): continue
            k += 1; c["id"] = f"{tema[0].lower()}{k}"; c["tema"] = tema; c["hoja"] = nom
            G.append(c)
            print(c["id"], "|", c["n"][:90], "|", len(c["filas"]), "filas ·", len(c["h"]) - 1, "columnas |", " / ".join(c["h"][1:4])[:120])
    if not G: raise SystemExit("No se pudo leer ningún cuadro de la ENGIH.")
    M = {"fuente": "Banco Central de la República Dominicana · Encuesta Nacional de Gastos e Ingresos de los Hogares (ENGIH) 2018",
         "titulo": "ENGIH 2018", "cuadros": G, "archivos": A}
    M["hash"] = hashlib.sha1(json.dumps({"c": G, "a": A}, sort_keys=True).encode()).hexdigest()
    M["actualizado"] = pd.Timestamp.now(tz="America/Santo_Domingo").strftime("%Y-%m-%d %H:%M")
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(M, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT, "wb").write(crudo)
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("engih.json", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if not subir: return
    import supa
    anterior = None
    if supa.bajar_archivo("estado/engih_hash.txt", "data/engih_hash.txt"): anterior = open("data/engih_hash.txt").read().strip()
    if anterior == M["hash"] and "--forzar" not in sys.argv:
        print("Sin cambios en la ENGIH."); return
    json.dump(MOD, open("data/engih_mod.json", "w")); supa.subir_archivo("data/engih_mod.json", "estado/engih_mod.json")
    supa.subir_archivo(OUT + ".gz", "engih.json.gz")
    open("data/engih_hash.txt", "w").write(M["hash"])
    supa.subir_archivo("data/engih_hash.txt", "estado/engih_hash.txt")
    print("Subido engih.json.")


if __name__ == "__main__":
    main()
