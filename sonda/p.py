import requests,re,collections
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
EXT=r'\.(pdf|xlsx?|csv|docx?|zip|pptx?)(\?|$)'
def files(u):
  t=requests.get(u,headers=H,timeout=60).text
  L=[h for h in re.findall(r'href=["\']([^"\'#]+)["\']',t) if re.search(EXT,h,re.I)]
  sp=[h for h in re.findall(r'href=["\'](https://mindustriard-my\.sharepoint\.com[^"\']+)',t)]
  pc=[h for h in re.findall(r'href=["\'](https://micm\.gob\.do/post_combustibles/[^"\']+)',t)]
  return sorted(set(L)),sorted(set(sp)),sorted(set(pc)),t
P=["https://micm.gob.do/publicaciones/","https://micm.gob.do/direcciones/combustibles/estadisticas-institucionales/","https://micm.gob.do/direcciones/combustibles/estadisticas-institucionales/precios-internacionales-barril-de-petroleo-crudo/","https://micm.gob.do/direcciones/combustibles/estadisticas-institucionales/consumo-de-combustibles/","https://micm.gob.do/direcciones/combustibles/estadisticas-institucionales/historico-aviso-oficial-precios-de-combustibles/","https://micm.gob.do/direcciones/combustibles/estadisticas-institucionales/importacion-de-petroleo-y-derivados/","https://micm.gob.do/direcciones/combustibles/estadisticas-institucionales/listados-distribuidores/","https://micm.gob.do/direcciones/combustibles/estadisticas-institucionales/listados-mayoristas/","https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/avisos-semanales-de-precios-de-combustibles-2024/","https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/avisos-semanales-de-precios-de-combustibles-2025/","https://micm.gob.do/direcciones/analisis-economico/el-monitor-de-industria-comercio-y-mipymes/","https://micm.gob.do/direcciones/analisis-economico/otras-publicaciones/","https://micm.gob.do/viceministerios/comercio-exterior/documentos-de-comercio-exterior/","https://micm.gob.do/direcciones/integracion-comercial/documentos-de-interes/","https://micm.gob.do/viceministerios/desarrollo-industrial/otros-documentos/","https://micm.gob.do/direcciones/comercio-interno/listado-de-empresas-clasificadas-mipymes/","https://micm.gob.do/viceministerios/comercio-exterior/ofertas-exportables/","https://micm.gob.do/category/desarrollo-industrial-economia-de-la-industria-y-el-comercio/","https://micm.gob.do/category/comercio-exterior-documentos-de-comercio-exterior/"]
for u in P:
  try:
    L,sp,pc,t=files(u)
    print("\n##",u.replace("https://micm.gob.do",""),"files",len(L),collections.Counter(re.search(EXT,h,re.I).group(1).lower() for h in L),"sp",len(sp),"posts",len(pc))
    for h in L[:4]+L[-2:]: print("   ",h[-110:])
    for h in pc[:3]: print("   POST",h)
  except Exception as e: print(u,e)
t=requests.get("https://micm.gob.do/post_combustibles-sitemap.xml",headers=H,timeout=60).text;U=re.findall(r"<loc>([^<]+)</loc>",t)
c=collections.Counter(re.sub(r"[-\d]+/?$","",u.split("/post_combustibles/")[-1])[:40] for u in U);print(c.most_common(30))
for u in [x for x in U if "importacion" in x][:1]+[x for x in U if "consumo" in x][:1]+[x for x in U if "barril" in x or "crudo" in x][:1]:
  L,sp,pc,t=files(u);print("POSTFILES",u,L[:5],sp[:2])
