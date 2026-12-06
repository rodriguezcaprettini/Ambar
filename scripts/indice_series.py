"""
Índice de series para la barra de búsqueda de MACRO, BCO y DGA.
Guarda en la raíz del repositorio (lo sirve GitHub Pages, no Supabase) los nombres de las series de los
archivos que la terminal no baja hasta que hacen falta: así la barra busca en ellos sin descargarlos.
Uso: python scripts/indice_series.py        -> escribe indice_series.json
"""
import gzip, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import supa

ARCH = {"banca": "banca.json.gz", "bancae": "banca_ent.json.gz", "bancad": "banca_det.json.gz",
        "bancai": "banca_ind.json.gz", "adu": "aduanas.json.gz", "adud": "aduanas_det.json.gz",
        # MACRO: la barra de arriba busca en todos los sectores sin bajar los que no se han abierto
        "real": "sreal.json.gz", "fiscal": "fiscal.json.gz", "externo": "externo.json.gz", "monet": "monetario.json.gz",
        "turismo": "turismo.json.gz", "trabajo": "trabajo.json.gz", "pagos": "pagos.json.gz", "one": "one.json.gz"}

def main():
    out = {}
    for ctx, f in ARCH.items():
        r = supa.pedir("GET", f"object/authenticated/{supa.BUCKET}/{f}")
        if r.status_code != 200:
            print(ctx, "no disponible", r.status_code); continue
        try: d = json.loads(gzip.decompress(r.content))
        except Exception: d = json.loads(r.content)
        G = {}
        for g in d.get("grupos", []):
            s = g.get("series") or []
            if not s: continue
            e = {"n": g.get("n", ""), "f": g.get("f", "m"), "u": s[0].get("u", ""), "s": [[x["id"], x["n"]] for x in s]}
            if g.get("sub"): e["sub"] = g["sub"]
            G[g["id"]] = e
        out[ctx] = G
        print(ctx, len(G), "grupos", sum(len(g["s"]) for g in G.values()), "series")
    if len(out) < len(ARCH):
        raise SystemExit("índice incompleto: no se escribe")
    json.dump(out, open("indice_series.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)

if __name__ == "__main__":
    main()
