"""
Series de plazo constante: baja la versión publicada, corre el generador (Node, mismo motor que la terminal)
y sube el resultado solo si cambió. Archivo derivado: plazo_constante.json.gz en el almacenamiento de Supabase.
Va después de build_data.py. No toca operaciones, precios ni ningún otro archivo.
Uso: python scripts/plazo_constante.py
"""
import gzip, os, subprocess
import supa

PREV, OUT = "data/plazo_constante_prev.json", "data/plazo_constante.json"

def main():
    for f in (PREV, OUT, PREV + ".gz", OUT + ".gz"):
        if os.path.exists(f): os.remove(f)
    if supa.bajar_archivo("plazo_constante.json.gz", PREV + ".gz"):
        with open(PREV, "wb") as fh: fh.write(gzip.decompress(open(PREV + ".gz", "rb").read()))
    r = subprocess.run(["node", "scripts/plazo_constante.js", PREV, OUT])
    if r.returncode: raise SystemExit("El generador de plazo constante falló")
    if not os.path.exists(OUT):
        print("Plazo constante: sin cambios, no se sube nada."); return
    with open(OUT, "rb") as fh: crudo = fh.read()
    with open(OUT + ".gz", "wb") as fh: fh.write(gzip.compress(crudo, 9))
    supa.subir_archivo(OUT + ".gz", "plazo_constante.json.gz")
    print(f"Plazo constante: subido ({len(crudo) // 1024} KB sin comprimir).")

if __name__ == "__main__":
    main()
