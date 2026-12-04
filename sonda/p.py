import requests
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
for f in ["Letras_bc_resultados.xlsx","Letras_bc_resultados.pdf","notas_resultados.xlsx","notas_resultados.pdf","certificados_especial_resultado.pdf","Compra_de_titulos_resultados.xlsx","letras_bc_convocatoria.pdf","notas_convocatoria.pdf"]:
  u=f"https://web.archive.org/cdx/search/cdx?url={B}{f}&output=json&fl=timestamp,digest,statuscode,length&collapse=digest"
  try:
    r=requests.get(u,headers=H,timeout=90);J=r.json() if r.text.strip() else []
    print(f,r.status_code,len(J)-1 if J else 0, [x[0] for x in J[1:]][:3],"…",[x[0] for x in J[1:]][-3:])
  except Exception as e: print(f,"ERR",e)
u=f"https://web.archive.org/cdx/search/cdx?url={B}*&output=json&fl=original&collapse=urlkey&filter=original:.*(resultado|subasta).*"
r=requests.get(u,headers=H,timeout=90);print(r.status_code,r.text[:3000])
