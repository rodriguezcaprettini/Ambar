"""
Reportes estadísticos de la Superintendencia del Mercado de Valores (SIMV) para la sección EMISORES.
Fuente: https://deepblue.simv.gob.do/api/reports/<archivo>.xlsx (descarga directa de los Excel publicados).
  · colocacion-rf.xlsx        colocaciones de renta fija por emisión (emisor, SIVEM, ISIN, moneda, monto, agente), mensual desde 2013
  · colocacion-rv.xlsx        colocaciones de renta variable (fondos cerrados, fideicomisos, acciones)
  · custodia-por-emisor.xlsx  saldo en custodia por clasificación de emisor (DOP, USD y total), mensual
  · custodia-instrumento.xlsx saldo en custodia por tipo de instrumento
  · custodia-por-instrumento.xlsx  número de instrumentos en custodia
Si la página devuelve un desafío (Cloudflare u otro), no se intenta saltar: se deja el último dato publicado.
Sale simv.json.gz. Revisión cada 12 horas; solo se publica si cambió algo.
Uso: python scripts/simv.py [--no-subir] [--forzar]
"""
import datetime, gzip, hashlib, io, json, os, re, sys, unicodedata
import requests, openpyxl

B = "https://deepblue.simv.gob.do/api/reports/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
ARCH = ["colocacion-rf.xlsx", "colocacion-rv.xlsx", "custodia-por-emisor.xlsx", "custodia-instrumento.xlsx", "custodia-por-instrumento.xlsx"]
MESES = {m: i + 1 for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"])}
MESES["setiembre"] = 9


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())


def libro(nombre):
    r = requests.get(B + nombre, headers=UA, timeout=120)
    if r.status_code != 200 or not r.content.startswith(b"PK"):
        raise RuntimeError(f"{nombre}: respuesta {r.status_code} ({r.headers.get('content-type')}), no es un Excel; no se intenta saltar")
    return r.content


def filas(data):
    ws = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    h = next(i for i, r in enumerate(R) if r and sin(r[0]) == "ano" and sin(r[1]) == "mes")
    return [sin(c) for c in R[h]], [r for r in R[h + 1:] if r and r[0] not in (None, "")]


def periodo(a, m):
    mm = MESES.get(sin(m))
    return f"{int(float(a))}-{mm:02d}" if mm else None


def serie(sid, n, u, lv, D):
    P = sorted(p for p, x in D.items() if x is not None)
    if not P: return None
    y, m = map(int, P[0].split("-")); v = []
    while f"{y}-{m:02d}" <= P[-1]:
        x = D.get(f"{y}-{m:02d}"); v.append(None if x is None else round(x, 2)); m += 1
        if m > 12: m = 1; y += 1
    return {"id": sid[:64], "n": n, "u": u, "lv": lv, "p0": P[0], "v": v}


def slug(t):
    return re.sub(r"[^a-z0-9]+", "_", sin(t)).strip("_")[:40]


def grupos(out):
    """Series nuevas para CREAR, el buscador y los tableros (no existen en otras secciones de la terminal)."""
    G = []
    def grupo(gid, n, S, df=None):
        S = [x for x in S if x]
        if S: G.append({"id": gid, "n": n, "f": "m", "series": S, "dm": "niv", "meds": ["niv", "yoy", "pop"], "def": df or [S[0]["id"]], **({"busca": 1} if len(S) > 30 else {})})
    for k, gid, base in (("cust_emi", "cus", "Saldo en custodia por clasificación de emisor"), ("cust_ins", "cui", "Saldo en custodia por tipo de instrumento")):
        T = out.get(k)
        if not T: continue
        for j, (suf, u, nom) in enumerate((("dop", "MM DOP", "valores en pesos"), ("usd", "MM USD", "valores en dólares"), ("tot", "MM DOP", "total expresado en pesos"))):
            D = {}
            for r in T["rows"]:
                x = r[2 + (2 if suf == "tot" else j)]
                if x is not None: D.setdefault(r[1], {})[r[0]] = D.get(r[1], {}).get(r[0], 0) + x / 1e6
            tot = {}
            for c, d in D.items():
                for p, x in d.items(): tot[p] = tot.get(p, 0) + x
            S = [serie(f"{gid}_{suf}_total", "Total en custodia", u, 0, tot)] + [serie(f"{gid}_{suf}_{slug(c)}", c, u, 1, d) for c, d in sorted(D.items(), key=lambda kv: -max(kv[1].values() or [0]))]
            grupo(f"{gid}_{suf}", f"{base}, {nom} ({u})", S)
    # colocaciones de renta fija por emisor (monto nominal colocado en el mes)
    for mon in ("DOP", "USD"):
        D = {}
        for p, e, siv, isin, m, x, ag in out.get("rf", []):
            if m == mon: D.setdefault(e, {})[p] = D.get(e, {}).get(p, 0) + x / 1e6
        if not D: continue
        tot = {}
        for d in D.values():
            for p, x in d.items(): tot[p] = tot.get(p, 0) + x
        S = [serie(f"col_{mon.lower()}_total", "Total colocado", f"MM {mon}", 0, tot)] + [serie(f"col_{mon.lower()}_{slug(e)}", e.title(), f"MM {mon}", 1, d) for e, d in sorted(D.items(), key=lambda kv: -sum(kv[1].values()))]
        grupo(f"col_{mon.lower()}", f"Colocaciones de renta fija por emisor en {mon} (MM {mon})", S)
    return G


def main():
    subir = "--no-subir" not in sys.argv
    os.makedirs("data/out", exist_ok=True)
    if subir:
        import supa
        if "--forzar" not in sys.argv and supa.bajar_archivo("estado/simv_ult.txt", "data/simv_ult.txt"):
            try:
                u = datetime.datetime.fromisoformat(open("data/simv_ult.txt").read().strip())
                if datetime.datetime.now(datetime.timezone.utc) - u < datetime.timedelta(hours=12):
                    print("SIMV: revisado hace menos de 12 horas"); return
            except Exception: pass
    data = {}
    for a in ARCH:
        try: data[a] = libro(a); print("SIMV:", a, len(data[a]), "bytes")
        except Exception as e: print("SIMV:", e)
    if not data: print("SIMV: nada descargado"); return
    out = {"fuente": B, "actualizado": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M")}
    if "colocacion-rf.xlsx" in data:
        H, R = filas(data["colocacion-rf.xlsx"])
        out["rf"] = [[periodo(r[0], r[1]), str(r[2] or "").strip(), str(r[3] or "").strip(), str(r[4] or "").strip(), str(r[5] or "").strip(),
                      float(r[6] or 0), str(r[7] or "").strip()] for r in R if periodo(r[0], r[1]) and str(r[2] or "").strip() not in ("", "-")]
        print("SIMV: colocaciones RF", len(out["rf"]))
    if "colocacion-rv.xlsx" in data:
        H, R = filas(data["colocacion-rv.xlsx"])
        out["rv"] = [[periodo(r[0], r[1]), str(r[2] or "").strip(), str(r[3] or "").strip(), str(r[4] or "").strip(), float(r[5] or 0), float(r[6] or 0)]
                     for r in R if periodo(r[0], r[1]) and str(r[2] or "").strip() not in ("", "-")]
        print("SIMV: colocaciones RV", len(out["rv"]))
    # tablas de custodia: periodo × categoría × columnas numéricas
    for a, k in (("custodia-por-emisor.xlsx", "cust_emi"), ("custodia-instrumento.xlsx", "cust_ins"), ("custodia-por-instrumento.xlsx", "cust_n")):
        if a not in data: continue
        H, R = filas(data[a])
        cols = H[3:]
        out[k] = {"cols": cols, "rows": [[periodo(r[0], r[1]), str(r[2] or "").strip()] + [float(x) if isinstance(x, (int, float)) else None for x in r[3:3 + len(cols)]]
                                         for r in R if periodo(r[0], r[1])]}
        print("SIMV:", k, len(out[k]["rows"]), "filas ·", cols)
    out["grupos"] = grupos(out)
    print("SIMV: grupos", [(g["id"], len(g["series"])) for g in out["grupos"]])
    # perfil oficial de vencimientos de los valores del Banco Central (BCRD, semanal, por tipo de instrumento)
    try:
        import pandas as pd
        r = requests.get("https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/valores_vencimientos.xls",
                         headers=UA, timeout=120)
        df = pd.read_excel(io.BytesIO(r.content), header=None)
        h = next(i for i in range(len(df)) if sin(df.iat[i, 0]) == "ano")
        cols = [" ".join(str(df.iat[h, j]).split()) for j in range(4, df.shape[1] - 1)]
        corte = next((str(df.iat[i, 0]).strip() for i in range(h) if sin(df.iat[i, 0]).startswith("al ")), "")
        rows = []
        for i in range(h + 1, len(df)):
            a, z = df.iat[i, 2], df.iat[i, 3]
            if not isinstance(z, (pd.Timestamp, datetime.datetime)): continue
            rows.append([str(pd.Timestamp(a).date()), str(pd.Timestamp(z).date())] + [float(df.iat[i, j]) if pd.notna(df.iat[i, j]) else 0.0 for j in range(4, df.shape[1] - 1)])
        out["bcrd_venc"] = {"cols": cols, "rows": rows, "corte": corte}
        print("BCRD vencimientos:", len(rows), "semanas ·", cols, "·", corte)
    except Exception as e:
        print("BCRD vencimientos: no se pudo leer", e)
    js = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    open("data/out/simv.json.gz", "wb").write(gzip.compress(js.encode(), 9))
    if not subir: return
    huella = hashlib.md5(json.dumps({k: v for k, v in out.items() if k != "actualizado"}, sort_keys=True).encode()).hexdigest()
    open("data/simv_ult.txt", "w").write(datetime.datetime.now(datetime.timezone.utc).isoformat())
    supa.subir_archivo("data/simv_ult.txt", "estado/simv_ult.txt")
    ant = open("data/simv_hash.txt").read().strip() if supa.bajar_archivo("estado/simv_hash.txt", "data/simv_hash.txt") else None
    if ant == huella and "--forzar" not in sys.argv: print("SIMV: sin cambios"); return
    supa.subir_archivo("data/out/simv.json.gz", "simv.json.gz")
    open("data/simv_hash.txt", "w").write(huella); supa.subir_archivo("data/simv_hash.txt", "estado/simv_hash.txt")
    print("Subido simv.json.gz (datos nuevos)")


if __name__ == "__main__":
    main()
