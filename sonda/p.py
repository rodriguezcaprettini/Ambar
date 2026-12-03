import requests,os,json
S=requests.Session();S.headers.update({"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)","Ocp-Apim-Subscription-Key":os.environ.get("SB_API_KEY","")})
A="https://apis.sb.gob.do/estadisticas/v2/"
for r in ["entidades","entidades/eif","eif","entidades/listado","catalogos/entidades","entidades/eif?tipoEntidad=BM"]:
  try:
    x=S.get(A+r,params={"registros":5},timeout=60);print("##",r,x.status_code,x.text[:600])
  except Exception as e:print(r,e)
for r in ["https://apis.sb.gob.do/estadisticas/v2/swagger.json","https://apis.sb.gob.do/estadisticas/swagger/v2/swagger.json"]:
  x=S.get(r,timeout=60);print("##",r,x.status_code,len(x.text));
  if x.status_code==200:
    try:print([p for p in x.json().get("paths",{})])
    except Exception:print(x.text[:300])
