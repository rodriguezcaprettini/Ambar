import sys,io,requests,pandas as pd
sys.path.insert(0,"scripts")
from bcrd_archivos import lista,UA
SKIP=("volumen_mensual","Transacciones_por_Tipo_de_Comercio_20","tarjetas_credito-por_limite_(","transacciones_con_tarjetas_no")
for slug in ["5004-estadisticas-sipard","4796-engih-2018"]:
    for x in lista(slug):
        if x["x"] not in ("xlsx","xls") or any(k in x["u"] for k in SKIP): continue
        if "Sociodemograficas" in x["u"] or "Gasto_consumo" in x["u"]: continue
        r=requests.get(x["u"],headers=UA,timeout=120);X=pd.read_excel(io.BytesIO(r.content),sheet_name=None,header=None)
        print("##### ARCHIVO",x["u"].split("/")[-1],"|",x["g"],"|",x["t"])
        for n,df in X.items():
            print("--- HOJA",n,df.shape)
            for i in range(len(df)):
                v=[str(c)[:22] for c in df.iloc[i].tolist()[:16]]
                if all(c=="nan" for c in v): continue
                print(i,"|"," ; ".join(c if c!="nan" else "" for c in v).rstrip(" ;"))
