import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber"]);sys.path.append(site.getusersitepackages())
import requests,io,pdfplumber,re
S=requests.Session();S.headers["User-Agent"]="Mozilla/5.0 Ambar/1.0"
U={"AOCISA":"https://cesariglesias.com/wp-content/uploads/2026/10/ce-estados-financieros-septiembre-2026-2025-2.pdf",
"RICA":"https://fideicomisorica.com/wp-content/uploads/2026/11/3ER-TRIMESTRE-SEPT-26.pdf",
"PARVA":"https://parval.com.do/wp-content/uploads/2026/08/Estados-Financieros-y-Notas-semestrales-al-30.06.2026.pdf",
"ALPHA":"https://www.alpha.com.do/media/esfjorzg/estado-de-situacion-financiera-pasivos-diciembre-2025signed.pdf"}
for k,u in U.items():
    r=S.get(u,timeout=60);print("########",k,r.status_code,len(r.content))
    try:
        with pdfplumber.open(io.BytesIO(r.content)) as p:
            print("páginas",len(p.pages))
            n=0
            for i,pg in enumerate(p.pages[:8]):
                t=pg.extract_text() or ""
                print(f"--- pág {i+1}: {len(t)} caracteres")
                if re.search(r"activo|pasivo|ingreso|patrimonio",t,re.I) and n<2:
                    n+=1;print("\n".join(t.splitlines()[:45]))
    except Exception as e: print("ERR",e)
