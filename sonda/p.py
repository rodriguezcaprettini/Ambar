import io,os,re,sys,subprocess
subprocess.run([sys.executable,"-m","pip","install","-q","pandas","openpyxl","xlrd","requests"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import pandas as pd
sys.path.insert(0,"scripts");import supa
r=supa.pedir("POST",f"object/list/{supa.BUCKET}",json={"prefix":"incoming/one/roe","limit":100},extra={"content-type":"application/json"})
for nombre in sorted(o["name"] for o in r.json()):
    b=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/incoming/one/roe/{nombre}").content
    motor="xlrd" if b[:4]==b"\xd0\xcf\x11\xe0" else "openpyxl"
    hojas=pd.read_excel(io.BytesIO(b),sheet_name=None,engine=motor)
    for h,df in hojas.items():
        print(f"\n### {nombre[:60]} | hoja {h} | {df.shape}")
        if "diccionario" in nombre:
            for _,f in df.head(400).iterrows():
                t=" | ".join(str(x)[:70] for x in f.tolist()[:4] if str(x)!="nan")
                if t: print("  D|"+t)
            continue
        print("  COLS:",", ".join(str(c) for c in df.columns[:140]))
        for c in df.columns:
            if re.search(r"munic|sector|barrio|provin|estado|etapa|destin|tipo|uso|coord|latit|longit|^x$|^y$|zona|region|semestre|a[nñ]o|fecha",str(c),re.I):
                s=df[c].dropna().astype(str);u=s.value_counts()
                print(f"  K|{c}|n {len(s)}|dist {len(u)}|{dict(list(u.items())[:9])}"[:330])
        for c in df.columns:
            if re.search(r"area|unidad|cantidad|vend|dispon|reserv|oferta|nivel|aparta|vivien|^p[3-9]\d\d",str(c),re.I):
                s=pd.to_numeric(df[c],errors="coerce").dropna()
                if len(s): print(f"  N|{c}|n {len(s)}|>0 {(s>0).sum()}|suma {s.sum():.0f}|med {s.median():.1f}"[:200])
