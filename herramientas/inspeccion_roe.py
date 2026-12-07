"""Temporal, solo lectura: columnas de precio de las bases del ROE y su significado en el diccionario."""
import io, os, re, sys
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import supa
r = supa.pedir("POST", f"object/list/{supa.BUCKET}", json={"prefix": "incoming/one/roe", "limit": 100}, extra={"content-type": "application/json"})
for nombre in sorted(o["name"] for o in r.json()):
    b = supa.pedir("GET", f"object/authenticated/{supa.BUCKET}/incoming/one/roe/{nombre}").content
    motor = "xlrd" if b[:4] == b"\xd0\xcf\x11\xe0" else "openpyxl"
    hojas = pd.read_excel(io.BytesIO(b), sheet_name=None, engine=motor)
    if "diccionario" in nombre:
        df = list(hojas.values())[0]
        for _, f in df.iterrows():
            t = " | ".join(str(x)[:90] for x in f.tolist()[:4] if str(x) != "nan")
            if re.search(r"\bP(7|8|9|10)\d\d\b|precio|metro", t, re.I): print("DIC2|" + t)
        continue
    for h, df in hojas.items():
        cols = [c for c in df.columns if re.search(r"prec|^p9\d\d$|^p10\d\d$|^p7\d\d$|^p8\d\d$", str(c), re.I)]
        for c in cols:
            s = pd.to_numeric(df[c], errors="coerce").dropna(); s = s[s > 0]
            ej = ", ".join(map(str, df[c].dropna().astype(str).unique()[:5]))
            print(f"PREC|{nombre[:45]}|{h[:20]}|{c}|n>0 {len(s)}|min {s.min() if len(s) else '-'}|med {s.median() if len(s) else '-'}|max {s.max() if len(s) else '-'}|ej {ej[:90]}")
