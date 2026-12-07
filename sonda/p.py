import io,os,re,sys,subprocess,json
subprocess.run([sys.executable,"-m","pip","install","-q","pandas","openpyxl","xlrd","requests"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import pandas as pd
sys.path.insert(0,"scripts");import supa
r=supa.pedir("POST",f"object/list/{supa.BUCKET}",json={"prefix":"incoming/one/roe","limit":100},extra={"content-type":"application/json"})
N=sorted(o["name"] for o in r.json());print("ARCHIVOS",N)
CL=r"^(estudio|nom_muni|pmunic|idmuni|muni|p201|i4|rec_i4|estado de la obra|p203|p204|i6|i7|condici.n de ventas.*|destino de la obra.*|p603|destino|rec_destino|vi3|destino o uso.*|tipooid|pobra|obra_nueva|obra_activa)$"
NU=r"^(p608|p608_f|p608_final|vi8|p609|p609_f|p609_final|vi9|area_v|area_apto|area_apartamento|area_casa|area_casa_total|area_vivienda|unidades|unidades_apto|unidades_casa|p701|p801|vii1|viii1|total de unidades.*|oferta_tot|oferta_inm|ofer_inm|oferta_fut|ofer_fut|edif_sep|edif_no_com|sin_inf|oferta_tot_unid|oferta_inm_unid|oferta_fut_unid|edif_sep_unid|ofer_inm_apto|ofer_fut_apto|edif_sep_apto|ofer_inm_apto_unid|ofer_fut_apto_unid|edif_sep_apto_unid|metros.*|.*m2.*total.*|.rea total.*|.rea de apartamento.*|.rea de casa.*|.rea vend.*|oferta.*)$"
for nombre in N:
    b=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/incoming/one/roe/{nombre}").content
    motor="xlrd" if b[:4]==b"\xd0\xcf\x11\xe0" else "openpyxl"
    hojas=pd.read_excel(io.BytesIO(b),sheet_name=None,engine=motor)
    for h,df in hojas.items():
        print(f"\n### {nombre[:48]} | {h} | {df.shape}")
        if "diccionario" in nombre:
            if "Homolog" in h:
                print("  ENCABEZADOS:",[str(c)[:40] for c in df.columns])
                for _,f in df.iterrows():
                    v=[str(x)[:60] for x in f.tolist()]
                    if re.match(r"(POBRA|IDMUNI|P201|P203|P204|P603|P608|P609|P701|P801|P602)\b",v[0]): print("  H|"+" | ".join(x for x in v if x!="nan"))
            else: print(df.to_string()[:3000])
            continue
        if re.search(r"etiquet|variab",h,re.I): print(df.head(260).to_string(index=False)[:9000]);continue
        print("  NCOLS",len(df.columns),"| COLS 140+:",", ".join(str(c) for c in df.columns[140:]))
        if len(df.columns)<100 and "2025-2" in nombre: print("  TODAS:",json.dumps([str(c) for c in df.columns],ensure_ascii=False))
        for c in df.columns:
            if re.match(CL,str(c).strip(),re.I): print(f"  K|{c}|{df[c].dropna().astype(str).value_counts().head(14).to_dict()}"[:420])
        for c in df.columns:
            if re.match(NU,str(c).strip(),re.I):
                s=pd.to_numeric(df[c],errors="coerce").dropna()
                if len(s): print(f"  N|{c}|n {len(s)}|>0 {(s>0).sum()}|suma {s.sum():.0f}|p50 {s.median():.0f}|max {s.max():.0f}"[:200])
