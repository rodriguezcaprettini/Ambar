import sys,io,requests,pandas as pd
sys.path.insert(0,"scripts")
from bcrd_archivos import lista,UA
for slug in ["5004-estadisticas-sipard","4796-engih-2018"]:
    L=lista(slug);print("=====",slug,len(L))
    for x in L: print("F|",x["g"][:60],"|",x["t"][:80],"|",x["p"],"|",x["x"],"|",x["u"])
    for x in L:
        if x["x"] not in ("xlsx","xls"): continue
        try:
            r=requests.get(x["u"],headers=UA,timeout=120);X=pd.read_excel(io.BytesIO(r.content),sheet_name=None,header=None)
        except Exception as e: print("ERR",x["u"],e);continue
        print("##### ARCHIVO",x["u"].split("/")[-1],"hojas",len(X))
        for n,df in list(X.items())[:12]:
            print("--- HOJA",n,df.shape)
            for i in range(min(len(df),28)):
                print(i,"|"," ; ".join(str(v)[:28] for v in df.iloc[i].tolist()[:14] if str(v)!="nan"))
