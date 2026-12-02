import io,requests,pandas as pd,warnings;warnings.filterwarnings("ignore")
UA={"User-Agent":"Mozilla/5.0"};B="https://cdn.bancentral.gov.do/documents/estadisticas/mercado-de-trabajo/documents/"
def rd(f):return pd.read_excel(io.BytesIO(requests.get(B+f,headers=UA,timeout=60).content),sheet_name=None,header=None)
for f in ["3_1_Deciles_Rama.xlsx","3_3_Deciles_Categoria.xlsx"]:
  H=rd(f);print("####",f,[(k,v.shape) for k,v in H.items()])
  d=list(H.values())[0]
  for i in range(0,75):print(i,[str(v)[:22] for v in d.iloc[i].tolist()])
  print("titles:",[ (i,str(d.iat[i,0])[:70]) for i in range(d.shape[0]) if str(d.iat[i,0]).lower().startswith(("trimestre","poblaci","julio","enero","abril","octubre"))][:12], "...", [(i,str(d.iat[i,0])[:70]) for i in range(d.shape[0]) if str(d.iat[i,0]).lower().startswith("trimestre")][-3:])
  for i in range(d.shape[0]-30,d.shape[0]):print("T",i,[str(v)[:18] for v in d.iloc[i].tolist()])
for f in ["2_1_Sectores_Rama.xlsx","2_3_Sectores_Categoria.xlsx"]:
  H=rd(f);print("####",f,[(k,v.shape) for k,v in H.items()])
  d=list(H.values())[0]
  for i in range(4,14):print(i,[str(v)[:30] for v in d.iloc[i].tolist()])
  for i in range(d.shape[0]-6,d.shape[0]):print("T",i,[str(v)[:14] for v in d.iloc[i].tolist()])
