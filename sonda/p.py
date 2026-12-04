import requests,re,urllib.parse as U
from concurrent.futures import ThreadPoolExecutor
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
C={"BPOPULAR":"https://popularenlinea.com","BBHD":"https://www.bhd.com.do","BRESERVA":"https://www.banreservas.com","BSANTACR":"https://www.bsc.com.do","BCARIBE":"https://www.bancocaribe.com.do","BPROMER":"https://www.promerica.com.do","BLAFISE":"https://www.lafise.com/blrd","BANESCO":"https://www.banesco.com.do","BFSA":"https://www.banfondesa.com.do","APAP":"https://www.apap.com.do","ACIBAO":"https://www.cibao.com.do","ALNAP":"https://www.alnap.com.do","CEPM":"https://cepm.com.do","DPP":"https://www.aes-dominicana.com.do","ENADOM":"https://www.enadom.com","ITABO":"https://www.itabo.com.do","HAINAINVES":"https://www.egehaina.com","GULF":"https://www.gulfstreampetroleum.com.do","HIT":"https://www.hit.com.do","CMD":"https://www.consorciominerodominicano.com","PARVA":"https://www.parval.com.do","ALPHA":"https://www.alpha.com.do","CCI":"https://www.cci.com.do","ACEST":"https://www.aceroestrella.com","INGEST":"https://www.ingenieriaestrella.com"}
K=re.compile(r"inversionista|investor|relacion|financier|transparencia|hechos|informaci[oó]n.?financ|gobierno.?corp|estados",re.I)
def go(c):
  u=C[c];out=[c,u]
  try:
    r=requests.get(u,headers=H,timeout=30);t=r.text;out.append(f"{r.status_code} {len(t)} {'CF' if 'Just a moment' in t or 'cf-chl' in t else ''}")
    L=set()
    for h,x in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',t,re.S|re.I):
      tx=re.sub(r"\s+"," ",re.sub("<[^>]+>","",x)).strip()
      if K.search(h+" "+tx):L.add((U.urljoin(r.url,h),tx[:40]))
    out.append(sorted(L)[:12])
  except Exception as e:out.append("ERR "+str(e)[:80])
  return out
with ThreadPoolExecutor(8) as ex:
  for o in ex.map(go,C):print(*o,sep="\n   ")
