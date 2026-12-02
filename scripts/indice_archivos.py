"""
Índice de contenido de los archivos del Banco Central (Precios, Sector real, Sector fiscal y fiscal histórico).
Para cada Excel guarda los nombres de las hojas y los textos de sus celdas; para cada PDF, el texto de las primeras páginas.
Solo vuelve a descargar los archivos cuya fecha de modificación cambió. Sube archivos_idx.json.gz.
Uso: python scripts/indice_archivos.py [--no-subir]
"""
import gzip, io, json, os, re, sys, time, unicodedata
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcrd_archivos import lista

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
PAGS = ["2534-precios", "2533-sector-real", "2535-sector-fiscal", "4419-sector-fiscal-historico", "2532-sector-externo", "2536-sector-monetario-y-financiero", "2537-sector-turismo", "2541-encuesta-continua-encft", "5004-estadisticas-sipard", "4796-engih-2018"]
OUT = "data/out/archivos_idx.json"
MAXC = 12000


def sin(s):
    return " ".join(unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower().split())


def texto_excel(b):
    import pandas as pd
    H = pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, nrows=400)
    vistos, out = set(), []
    for n, df in H.items():
        out.append(str(n))
        for v in df.values.ravel():
            if isinstance(v, str):
                t = " ".join(v.split())
                if len(t) > 2 and not re.fullmatch(r"[\d.,%\-/ ()*]+", t) and sin(t) not in vistos:
                    vistos.add(sin(t)); out.append(t)
    return " | ".join(out)


def texto_pdf(b):
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(b))
    return " ".join((p.extract_text() or "") for p in r.pages[:25])


def main():
    subir = "--no-subir" not in sys.argv
    prev = {}
    A = []
    for p in PAGS:
        try: A += lista(p)
        except Exception as e: print("No se pudo leer", p, e)
    MODS = {}
    for x in A:
        u = x["u"]
        if u in MODS: continue
        try: MODS[u] = requests.head(u, headers=UA, timeout=30, allow_redirects=True).headers.get("last-modified")
        except Exception: MODS[u] = None
    # ¿cambió la lista de archivos o alguna fecha? si no, termina sin bajar el índice anterior (ahorra egress de Supabase)
    import hashlib
    hm = hashlib.sha1(json.dumps(MODS, sort_keys=True).encode()).hexdigest()
    if subir:
        import supa
        if supa.bajar_archivo("estado/archivos_mods_hash.txt", "data/archivos_mods_hash.txt") and open("data/archivos_mods_hash.txt").read().strip() == hm:
            print("Archivos sin cambios: no se descarga ni se sube nada."); return
        if supa.bajar_archivo("archivos_idx.json.gz", "data/archivos_idx_prev.json.gz"):
            try: prev = json.loads(gzip.decompress(open("data/archivos_idx_prev.json.gz", "rb").read()))
            except Exception: prev = {}
    idx, nuevos = {}, 0
    for x in A:
        u = x["u"]
        if u in idx: continue
        mod = MODS.get(u)
        old = prev.get(u)
        if old and mod and old.get("m") == mod:
            idx[u] = old; continue
        try:
            r = requests.get(u, params={"v": time.time_ns()}, headers=UA, timeout=120); r.raise_for_status()
            t = texto_pdf(r.content) if x.get("x") == "pdf" else texto_excel(r.content) if x.get("x") in ("xls", "xlsx") else ""
        except Exception as e:
            print("  no se pudo leer", u.split("/")[-1], e); t = old.get("t", "") if old else ""
        idx[u] = {"m": mod, "t": " ".join(t.split())[:MAXC]}; nuevos += 1
        print("  leído", u.split("/")[-1], len(idx[u]["t"]))
    print("archivos:", len(idx), "· leídos de nuevo:", nuevos)
    os.makedirs("data/out", exist_ok=True)
    crudo = json.dumps(idx, ensure_ascii=False, separators=(",", ":")).encode()
    open(OUT + ".gz", "wb").write(gzip.compress(crudo, 9))
    print("archivos_idx", len(crudo) // 1024, "KB · comprimido", os.path.getsize(OUT + ".gz") // 1024, "KB")
    if subir and nuevos:
        supa.subir_archivo(OUT + ".gz", "archivos_idx.json.gz"); print("Subido archivos_idx.json")
    if subir:
        open("data/archivos_mods_hash.txt", "w").write(hm); supa.subir_archivo("data/archivos_mods_hash.txt", "estado/archivos_mods_hash.txt")


if __name__ == "__main__":
    main()
