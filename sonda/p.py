import subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda")
import icdv,xlrd,requests
G,u=icdv.grupos()
for g in G:
    print("==",g["id"],len(g["series"]),g["series"][0]["p"][0],g["series"][0]["p"][-1])
    for s in g["series"]:
        v=s["v"];P=s["p"];n=len(v)
        ch=[i for i in range(1,n) if v[i]!=v[i-1]]
        # longest flat run
        best=0;st=0;cur=0;bs=0
        for i in range(1,n):
            if v[i]==v[i-1]:
                cur+=1
                if cur>best:best=cur;bs=i-cur
            else:cur=0
        ult=P[ch[-1]] if ch else "nunca"
        if best>=18 or len(ch)<n*0.25: print(f"   {s['n'][:48]:48} cambios={len(ch):3}/{n} racha={best:3} desde {P[bs]} · último cambio {ult} · v={v[0]},{v[n//2]},{v[-1]}")
S=requests.Session();S.headers.update(icdv.UA)
wb=xlrd.open_workbook(file_contents=S.get(u,timeout=90).content);sh=wb.sheets()[4]
for r in range(sh.nrows):
    row=sh.row_values(r)
    if str(row[0]).startswith(("M/O Jorn","M/O Excav","Sobre","Maquin")) : print(row[0],[round(x,1) if isinstance(x,float) else x for x in row[1:]][::6])
for r in range(sh.nrows-6,sh.nrows): print("NOTA",[c for c in sh.row_values(r) if c!=""][:3])
