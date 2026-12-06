import urllib.request, re, io, sys, subprocess, html, json, gzip, os
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pypdf","pymupdf","pytesseract"],check=False)
subprocess.run("sudo apt-get install -y -qq tesseract-ocr tesseract-ocr-spa >/dev/null 2>&1",shell=True)
import site; sys.path.append(site.getusersitepackages()); import pypdf, logging; logging.disable(logging.CRITICAL)
import warnings; warnings.filterwarnings("ignore")
UA={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=150) as f: return f.read()
B="https://www.catastro.gob.do/index.php/indice-de-precios"
def lista(u):
    t=get(u).decode("utf-8","replace"); L=[]
    for m in re.finditer(r'href="[^"]*download=(\d+)[^"]*"',t):
        i=m.start(); c=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",t[max(0,i-1500):i])))
        c=re.sub(r".*(?:Descargar|async>|vencidos\">|control\">)\s*","",c).strip()
        tit=re.sub(r".*href=\"#\"[^>]*>","",c)[-120:].strip()
        L.append((m.group(1),tit))
    return L
CATS={"vig":"","hist":"/category/16-indice-de-precios-anos-1988-2005-y-2009","tarifa":"/category/19-tarifa-de-costo-de-construccion","res":"/category/20-resoluciones","venc":"/category/21-indices-de-precios-vencidos","soc":"/category/18-socializacion-digital-indice-de-precios-de-monte-cristi"}
DOC={}
for c,p in CATS.items():
    for q in ["","?start=20","?start=40"]:
        try:
            for i,t in lista(B+p+q):
                if i not in DOC: DOC[i]={"cat":c,"tit":t}
        except Exception as e: print("ERR lista",c,q,e)
# la página principal incluye también vencidos (89, 38): se reclasifican
for i in ("89","38"):
    if i in DOC: DOC[i]["cat"]="venc"
print(len(DOC),"documentos")
OUT={}
for i,d in DOC.items():
    if d["cat"] in ("res","soc"): OUT[i]={**d,"pags":None}; continue
    try:
        b=get(B+"?download="+i)
        if b[:4]!=b"%PDF": OUT[i]={**d,"pags":None,"err":"no pdf"}; continue
        r=pypdf.PdfReader(io.BytesIO(b)); T=[]
        for p in r.pages:
            try: T.append(p.extract_text() or "")
            except Exception: T.append("")
        ocr=False
        if i in ("29","31") or sum(len(t) for t in T)/max(1,len(T))<200:
            import fitz, pytesseract; from PIL import Image
            dd=fitz.open(stream=b,filetype="pdf"); T=[]; ocr=True
            for pg in dd:
                pm=pg.get_pixmap(dpi=220); im=Image.frombytes("RGB",(pm.width,pm.height),pm.samples)
                T.append(pytesseract.image_to_string(im,lang="spa",config="--psm 6"))
        OUT[i]={**d,"pags":T,"ocr":ocr,"kb":len(b)//1024}
        print(i,d["cat"],len(T),"pág",sum(len(t) for t in T),"chars","OCR" if ocr else "",d["tit"][:60])
    except Exception as e: print("ERR",i,e); OUT[i]={**d,"pags":None,"err":str(e)}
# datos abiertos 2017 (CSV)
A="https://www.catastro.gob.do/transparencia/index.php/datos-abiertos/category/547-indice-de-precios"
CSV={}
for q in ["","?start=20"]:
    t=get(A+q).decode("utf-8","replace")
    for m in re.finditer(r'href="[^"]*download=(\d+):([^"&]*)',t):
        i=m.start(); c=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",t[max(0,i-2500):i])))[-300:]
        if m.group(1) in CSV: continue
        try:
            b=get(A+"?download="+m.group(1)+":x")
            if b[:2]==b"PK" or b[:4]==b"%PDF": continue
            for enc in ("utf-8-sig","latin-1"):
                try: tx=b.decode(enc); break
                except Exception: pass
            CSV[m.group(1)]={"slug":m.group(2),"ctx":c,"txt":tx}; print("CSV",m.group(1),m.group(2),len(tx),"|",c[-90:])
        except Exception as e: print("ERR csv",m.group(1),e)
os.makedirs("sonda/geo",exist_ok=True)
open("sonda/geo/catastro_txt.json.gz","wb").write(gzip.compress(json.dumps({"doc":OUT,"csv":CSV},ensure_ascii=False).encode(),9))
print("guardado",os.path.getsize("sonda/geo/catastro_txt.json.gz")//1024,"KB")
