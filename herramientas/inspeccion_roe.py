"""Temporal, solo lectura: describe las bases del ROE que están en incoming/one/roe/ (hojas, columnas, filas)."""
import io, os, re, sys
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import supa

CLAVE = re.compile(r"prec|valor|monto|area|área|m2|mts|metro|moneda|divisa|munic|sector|barrio|provin|estado|etapa|"
                   r"destino|uso|tipo|unidad|habit|dorm|nivel|piso|oferta|vend|disp|fecha|edici|period|año|ano", re.I)

r = supa.pedir("POST", f"object/list/{supa.BUCKET}", json={"prefix": "incoming/one/roe", "limit": 100},
               extra={"content-type": "application/json"})
objetos = sorted(o["name"] for o in r.json())
print("ARCHIVOS:", len(objetos))
for nombre in objetos:
    b = supa.pedir("GET", f"object/authenticated/{supa.BUCKET}/incoming/one/roe/{nombre}").content
    motor = "xlrd" if b[:4] == b"\xd0\xcf\x11\xe0" else "openpyxl"
    print(f"\n=================== {nombre}  ({len(b):,} B, {motor})")
    try:
        hojas = pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, engine=motor, dtype=str)
    except Exception as e:
        print("  ERROR leyendo:", type(e).__name__, e); continue
    for h, df in hojas.items():
        df = df.dropna(how="all").dropna(axis=1, how="all")
        print(f"--- hoja «{h}»: {len(df)} filas x {df.shape[1]} columnas")
        if df.empty: continue
        # fila de encabezados: la primera con muchas celdas de texto
        fila = next((i for i in range(min(15, len(df))) if df.iloc[i].notna().sum() >= max(3, df.shape[1] * 0.6)), 0)
        enc = [str(x).strip() for x in df.iloc[fila].tolist()]
        print(f"  encabezado en fila {fila}: {len(enc)} columnas")
        if "diccionario" in nombre.lower():
            for i in range(len(df)):
                v = [str(x)[:70] for x in df.iloc[i].tolist() if str(x) != "nan"]
                if v: print("  DIC|" + " | ".join(v[:4]))
            continue
        print("  COLUMNAS:", " | ".join(enc[:400]))
        datos = df.iloc[fila + 1:]
        claves = [(j, c) for j, c in enumerate(enc) if CLAVE.search(c)]
        for j, c in claves[:60]:
            col = datos.iloc[:, j].dropna()
            ej = ", ".join(sorted(set(col.astype(str).str[:25]))[:6])
            print(f"  VAR|{c[:45]}|no vacíos {len(col)}|únicos {col.nunique()}|ej: {ej}")
