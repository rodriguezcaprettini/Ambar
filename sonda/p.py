import io,os,re,sys,subprocess,json
subprocess.run([sys.executable,"-m","pip","install","-q","pandas","openpyxl","pdfplumber","requests"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import pandas as pd, pdfplumber
sys.path.insert(0,"scripts");import supa
r=supa.pedir("POST",f"object/list/{supa.BUCKET}",json={"prefix":"incoming/one/roe","limit":100},extra={"content-type":"application/json"})
N=sorted(o["name"] for o in r.json())
for nombre in N:
    if "diccionario" in nombre:
        b=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/incoming/one/roe/{nombre}").content
        df=pd.read_excel(io.BytesIO(b),sheet_name=0,header=None)
        print("### DICCIONARIO",df.shape)
        for i,f in df.iterrows():
            v=[str(x)[:45].replace("\n"," ") for x in f.tolist()]
            t=" | ".join(x for x in v if x!="nan")
            if i<6 or re.search(r"estado|paraliz|ejecuci|culmin|plano|munic|estudio|destino",t,re.I): print(f"  D{i}|{t}"[:700])
for nombre in N:
    if not nombre.endswith(".pdf"): continue
    b=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/incoming/one/roe/{nombre}").content
    print(f"\n######## {nombre} | {len(b)} bytes")
    try:
        with pdfplumber.open(io.BytesIO(b)) as pdf:
            print("PAGINAS",len(pdf.pages)); k=0
            for i,pg in enumerate(pdf.pages):
                t=pg.extract_text() or ""
                tl=t.lower()
                idx=bool(re.search(r"(índice|indice|contenido)",tl)) and i<8
                pr=("precio" in tl and re.search(r"m2|m²|metro",tl) and re.search(r"sector|barrio|naco|piantini|bella vista|evaristo",tl))
                print(f"-- p{i+1} chars {len(t)} imgs {len(pg.images)} precio {bool(pr)} | {t[:90]!r}")
                if (idx or pr) and k<22:
                    k+=1; print(f"==== TEXTO p{i+1} ====\n{t[:5000]}")
                    try:
                        for tb in pg.extract_tables()[:3]:
                            print("  TABLA",len(tb),"filas");[print("   ",row) for row in tb[:45]]
                    except Exception as e: print("  tabla err",e)
    except Exception as e: print("ERROR",repr(e))
