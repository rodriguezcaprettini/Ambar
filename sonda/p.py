import subprocess,sys,site
subprocess.run("sudo apt-get -qq update >/dev/null && sudo apt-get -qq install -y tesseract-ocr tesseract-ocr-spa poppler-utils >/dev/null",shell=True)
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","pytesseract","pdf2image"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda")
import requests,io,re,pdfplumber,pytesseract
from pdf2image import convert_from_bytes
import ratios_emisores as R
S=requests.Session();S.headers.update(R.UA)
pdf=S.get("https://parval.com.do/wp-content/uploads/2026/08/Estados-Financieros-y-Notas-semestrales-al-30.06.2026.pdf",timeout=90).content
with pdfplumber.open(io.BytesIO(pdf)) as p:
    for i in range(2,6):
        t=p.pages[i].extract_text() or ""
        for l in t.splitlines():
            if re.search(r"total|resultado|ingreso",l,re.I): print(f"PARVA p{i+1}:",l)
def ocr(u,pags=None):
    b=S.get(u,timeout=90).content
    imgs=convert_from_bytes(b,dpi=300,first_page=1,last_page=pags or 6)
    return [pytesseract.image_to_string(im,lang="spa",config="--psm 6") for im in imgs]
for k,u in [("AOCISA","https://cesariglesias.com/wp-content/uploads/2026/10/ce-estados-financieros-septiembre-2026-2025-2.pdf"),("RICA","https://fideicomisorica.com/wp-content/uploads/2025/12/ESTADO-3ER-TRIMESTRE-2025v2.pdf")]:
    T=ocr(u)
    txt="\n".join(T)
    print("########",k,len(txt))
    for l in txt.splitlines():
        if re.search(r"total|utilidad|ingresos|ventas|inventario|efectivo|patrimonio|costo",l,re.I): print("  ",l[:150])
    x,F=R.partidas(txt,dict(R.P_COM))
    print("  partidas",{a:b for a,b in x.items()})
    if all(x.get(k) for k in ("act","pas","pat")): print("  cuadra:",x["act"]-x["pas"]-x["pat"])
