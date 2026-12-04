import requests,re,io
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
def g(u):
  try: r=requests.get(u,headers=H,timeout=60);print("\n==",u,r.status_code,r.headers.get("content-type"),len(r.content));return r
  except Exception as e: print("==",u,"ERR",e)
import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pandas","openpyxl"]);sys.path.append(site.getusersitepackages());import pandas as pd
for u in ["https://micm.gob.do/transparencias/datos-abiertos/precios-de-combustibles/precios-de-combustibles-2010-2026.csv",
"https://micm.gob.do/transparencias/datos-abiertos/precios_colmados/Monitoreo de precios de Colmados.csv",
"https://micm.gob.do/transparencias/datos-abiertos/precios-mercados/monitoreo-precios-promedios-globales-de-los-productos-alimenticios-en-mercados-populares.xlsx",
"https://www.micm.gob.do/transparencias/datos-abiertos/MIPYMES_Cert/Mipymes certificadas, MICM, 2019 - 2026.csv",
"https://micm.gob.do/transparencias/datos-abiertos/estaciones-registradas/Estaciones de Expendios Registradas MICM 2026.csv"]:
  r=g(u)
  if r is not None and r.status_code==200:
    try:
      df=pd.read_excel(io.BytesIO(r.content)) if u.endswith("xlsx") else pd.read_csv(io.BytesIO(r.content),encoding="latin-1",sep=None,engine="python")
      print(df.shape);print(list(df.columns)[:40]);print(df.head(3).to_string()[:1500]);print(df.tail(2).to_string()[:1200])
    except Exception as e: print("parse",e,r.content[:300])
for u in ["http://datacomex.micm.gob.do","http://combustibles.micm.gob.do/","https://micm.gob.do/direcciones/analisis-economico/","https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/","http://industriasrd.micm.gob.do","https://preciosjustos.micm.gob.do/js/app_2022_v4.js"]:
  r=g(u)
  if r is None: continue
  t=r.text
  if u.endswith(".js"): print(sorted(set(re.findall(r'["\'](/?api[^"\']*|https?://[^"\']*api[^"\']*)',t)))[:40]);continue
  print("TITLE",re.findall(r"<title>(.*?)</title>",t,re.S)[:1], "cf-challenge" if "challenge" in t.lower() else "")
  L=sorted(set(re.findall(r'href=["\']([^"\']+)',t)))
  print("\n".join(l for l in L if not re.search(r"\.(css|png|jpg|svg|ico)|elementor|wp-json|feed|cdn-cgi",l))[:3500])
