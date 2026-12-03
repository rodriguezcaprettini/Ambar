import requests,os
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
U=["https://digepres.gob.do/wp-content/uploads/2026/11/Estadistica-Adm.-Central-Balance-Mensual-2004-2026-DIGEPRESRD-12.xlsx",
"https://digepres.gob.do/wp-content/uploads/2026/11/ESTADISTICA-INGRESOS-AC-CLASIFICACION-ECONOMICA-MENSUAL-2009-2026-DIGEPRESRD_Octubre.xlsx",
"https://digepres.gob.do/wp-content/uploads/2026/11/ESTADISTICA-INGRESOS-AC-RECAUDADORA-MENSUALl-2009-2026-DIGEPRESRD_Octubre.xlsx",
"https://digepres.gob.do/wp-content/uploads/2026/11/Estadistica_Gasto_Adm__Central_-_Clasificacion_Economica_Mensual_2004-2026_Octubre.xlsx",
"https://digepres.gob.do/wp-content/uploads/2026/11/Estadistica_Gasto_Adm_Central_-_Clasificacion_Funcional_Mensual_2004-2026_Octubre.xlsx",
"https://digepres.gob.do/wp-content/uploads/2026/11/Estadistica-Gasto-Adm_-Central-Clasificacion-Institucional-Mensual-2004-2026_Octubre.xlsx",
"https://www.hacienda.gob.do/wp-content/uploads/2025/08/Gobierno-central-presupuestario-estado-de-operaciones-mensual-RD-y-US-3.xlsx",
"https://www.hacienda.gob.do/wp-content/uploads/2025/12/INGRESOS-FISCALES-POR-PRINCIPALES-PARTIDAS-ENERO-OCTUBRE-2026-ESTIMADO-2026.xlsx",
"https://digepres.gob.do/wp-content/uploads/2026/12/Reporte-Semanal-27-11-2026.xlsx"]
os.makedirs("sonda/h",exist_ok=True)
for i,u in enumerate(U):
  r=requests.get(u,headers=H,timeout=120);print(i,u[-70:],r.status_code,len(r.content))
  open(f"sonda/h/{i}.xlsx","wb").write(r.content)
