import urllib.request, re, io, sys, subprocess, html
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pypdf"],check=False)
import site; sys.path.append(site.getusersitepackages())
B="https://www.catastro.gob.do/index.php/indice-de-precios"
def get(u):
    r=urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"})
    with urllib.request.urlopen(r, timeout=90) as f: return f.status, dict(f.headers), f.read()
def lista(u):
    s,h,b=get(u); t=b.decode("utf-8","replace"); L=[]
    for m in re.finditer(r'<a[^>]+href="([^"]*download=(\d+)[^"]*)"[^>]*>(.*?)</a>',t,re.S):
        i=m.start(); ctx=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",t[max(0,i-1500):i])))[-230:]
        L.append((m.group(2),ctx))
    cats=sorted(set(re.findall(r'href="(/index\.php/indice-de-precios/category/[^"#?]+)"',t)))
    return L,cats
ALL={}
L,cats=lista(B); L2,_=lista(B+"?start=20")
print("CATEGORIAS",cats)
for i,c in L+L2:
    if i not in ALL: ALL[i]=c; print(i,"|",c)
for c in cats:
    print("\n### ",c)
    for q in ["","?start=20","?start=40"]:
        try:
            Lc,_=lista("https://www.catastro.gob.do"+c+q)
            for i,cx in Lc:
                if i not in ALL: ALL[i]=cx; print(i,"|",cx)
        except Exception as e: print("ERR",e); break
def ver(i,u=B):
    try:
        s,h,b=get(u+"?download="+i)
        print("\n== id",i,h.get("Content-Type"),h.get("Content-Disposition"),len(b)//1024,"KB",b[:5])
        if b[:4]==b"%PDF":
            import pypdf; r=pypdf.PdfReader(io.BytesIO(b)); print("  páginas",len(r.pages))
            for p in (0,1,2):
                if p<len(r.pages):
                    tx=r.pages[p].extract_text() or ""; print("  --p",p,"chars",len(tx)); print("   ",tx[:900].replace("\n"," ⏎ "))
    except Exception as e: print("ERR",i,e)
for i in ["14","17","24","89"]: ver(i)
