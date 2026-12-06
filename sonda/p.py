import urllib.request, re, io, sys, subprocess, collections
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pypdf","pymupdf","pytesseract"],check=False)
subprocess.run("sudo apt-get install -y -qq tesseract-ocr tesseract-ocr-spa >/dev/null 2>&1",shell=True)
import site; sys.path.append(site.getusersitepackages()); import pypdf
B="https://www.catastro.gob.do/index.php/indice-de-precios"
def get(i):
    r=urllib.request.Request(B+"?download="+str(i), headers={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"})
    with urllib.request.urlopen(r, timeout=120) as f: return f.read()
for i,n in [(29,"Tarifa 1988"),(30,"Decreto 329-98"),(31,"Resolución 001-03"),(28,"DN Res 01-05"),(27,"DN 2009")]:
    b=get(i); r=pypdf.PdfReader(io.BytesIO(b)); T=[(p.extract_text() or "") for p in r.pages]
    full="\n".join(T); print(f"\n##### {i} {n} | pág {len(T)} | {len(b)//1024} KB | chars {len(full)} | RD$ {len(re.findall('RD',full))} | CODIGO {len(re.findall(r'C[OÓ]DIGO',full))} | SECTOR {len(re.findall('SECTOR',full))}")
    muni=collections.Counter(re.findall(r"(?:MUNICIPIO|PROVINCIA|Municipio|Provincia)\s+(?:DE\s+|de\s+)?([A-ZÁÉÍÓÚÑa-záéíóúñ ]{4,30})",full)).most_common(25); print("  lugares:",muni)
    for k in (0,1,len(T)//2): print(f"  --p{k}:",T[k][:700].replace("\n"," ⏎ "))
    if i in (29,30,31) and len(full)/max(1,len(T))<1500 or i==29:
        try:
            import fitz, pytesseract; from PIL import Image
            d=fitz.open(stream=b,filetype="pdf")
            for k in (0,1,min(5,len(d)-1),len(d)//2):
                pm=d[k].get_pixmap(dpi=200); im=Image.frombytes("RGB",(pm.width,pm.height),pm.samples)
                tx=pytesseract.image_to_string(im,lang="spa"); print(f"  OCR p{k} ({len(tx)} chars):",tx[:1100].replace("\n"," ⏎ "))
        except Exception as e: print("  OCR ERR",e)
