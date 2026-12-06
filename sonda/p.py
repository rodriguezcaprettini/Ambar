import urllib.request, re, io, sys, subprocess, html, json, collections
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pypdf"],check=False)
import site; sys.path.append(site.getusersitepackages()); import pypdf
B="https://www.catastro.gob.do/index.php/indice-de-precios"
def get(u):
    r=urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"})
    with urllib.request.urlopen(r, timeout=120) as f: return f.read()
IDS={"vig":[14,10,19,59,12,13,15,16,17,18,20,21,22,23,24,25,26,33,37,39,40,41,42,43,46,53,54,55,66,67,81,85,86,87],"venc":[89,38,99,100,101],"hist":[27,28,29],"tarifa":[11]}
out=[]
for grp,L in IDS.items():
    for i in L:
        try:
            b=get(B+"?download="+str(i))
            if b[:4]!=b"%PDF": print(grp,i,"NO PDF",b[:20]); continue
            r=pypdf.PdfReader(io.BytesIO(b)); n=len(r.pages); T=[]
            for p in r.pages:
                try: T.append(p.extract_text() or "")
                except Exception: T.append("")
            full="\n".join(T); ch=len(full)
            tit=re.sub(r"\s+"," "," ".join(T[:1]))[:90]
            res=sorted(set(re.findall(r"[Rr]esoluci[oó]n\s*(?:[Nn]o\.?|N[úu]m\.?)?\s*(\d{1,3}\s*[-/]\s*\d{2,4})",full)))[:4]
            anios=collections.Counter(re.findall(r"\b(20[0-2]\d|19[89]\d)\b",full)).most_common(4)
            fmt="viejo" if len(re.findall(r"CODIGO\s+No",full))>3 else "nuevo" if re.search(r"C[oó]digo|CODIGO",full) else "?"
            nrd=len(re.findall(r"RD\$",full)); nnum=len(re.findall(r"\b\d{1,3}(?:,\d{3})+(?:\.\d\d)?\b",full))
            vac=sum(1 for t in T if len(t.strip())<40)
            print(f"{grp} {i} | pág {n} | chars {ch} | vacías {vac} | fmt {fmt} | RD$ {nrd} | núm {nnum} | res {res} | años {anios} | {tit}")
            out.append((grp,i,fmt,T))
        except Exception as e: print(grp,i,"ERR",e)
# muestras de páginas de datos
def muestra(i,k=2):
    for g,j,f,T in out:
        if j==i:
            c=[(len(re.findall(r"\d{1,3},\d{3}",t)),n) for n,t in enumerate(T)]; c.sort(reverse=True)
            for _,n in c[:k]: print(f"\n--- id {i} fmt {f} pág {n}\n"+T[n][:1800])
for i in (14,17,24,59,67,53,27,29,11,46): muestra(i,1)
