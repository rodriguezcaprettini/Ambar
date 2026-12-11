# Análisis de elegibilidad para el plazo constante. Uso: python3 analisis.py <dir con data.json y ops/>  → imprime solo agregados
import json,glob,collections,re,sys,statistics as st
R=sys.argv[1]
D=json.load(open(R+'/data.json'))['D'];INS={x['titulo']:x for x in D['ins']}
pre=lambda t:(re.match(r'^[A-Z]+',str(t)) or [''])[0]
O=[]
for f in sorted(glob.glob(R+'/ops/*.json')):
    o=json.load(open(f));c={k:i for i,k in enumerate(o['cols'])}
    for r in o['rows']:
        t=str(r[c['titulo']]).strip();x=INS.get(t)
        if not x or x.get('mercado')!='renta_fija':continue
        O.append(dict(f=r[c['fecha']],t=t,p=pre(t),em=x['emisor'],mon=x['moneda'],y=r[c['rendimiento']],m=r[c['monto_dop']] or 0,fuera=bool(r[c['fuera']])))
F=sorted({o['f'] for o in O});FT=D['fechas']
print("DATOS: operaciones de renta fija",len(O),"· sesiones con operaciones de renta fija",len(F),"de",len(FT),"sesiones ·",FT[0],"a",FT[-1])
ACT={"MH","NO","MHUS"};GLO={"BSRD","BSDR","LE","INF","COV","CI"};SOB={"SEH","BCRD"}
def per(n):return FT[-n:] if n else FT
PER=[("último mes (21 ses.)",21),("3 meses (63)",63),("6 meses (126)",126),("12 meses (252)",252),("todo",0)]
print("\n=== A. PARTICIPACIÓN POR SESIÓN (nº de operaciones de renta fija) ===")
for nom,n in PER:
    fs=set(per(n));L=[o for o in O if o['f'] in fs];by=collections.defaultdict(list)
    for o in L:by[o['f']].append(o)
    tot=len(L);ses=len(fs);con=len(by)
    def linea(et,fn,den=None):
        sh=[];ks=0
        for f in sorted(fs):
            d=[o for o in by.get(f,[]) if (den(o) if den else True)]
            k=sum(1 for o in d if fn(o));ks+=k
            sh.append(k/len(d) if d else None)
        v=[x for x in sh if x is not None];D_=sum(1 for o in L if (den(o) if den else True))
        print(f"   {et:46} ops {ks:5} · por sesión {ks/ses:5.1f} · agregado {100*ks/D_ if D_ else 0:5.1f}% · media diaria {100*st.mean(v):5.1f}% · mediana {100*st.median(v):5.1f}% · sesiones >50%: {sum(1 for x in v if x>.5)}/{len(v)} ({100*sum(1 for x in v if x>.5)/len(v):.0f}%)")
    print(f"-- {nom}: {tot} ops RF en {con} de {ses} sesiones ({tot/ses:.1f} por sesión)")
    linea("globales pedidos / toda la renta fija",lambda o:o['p'] in GLO)
    linea("elegibles hoy (MH,NO,MHUS) / toda la RF",lambda o:o['p'] in ACT)
    linea("elegibles propuestos (hoy+globales) / toda RF",lambda o:o['p'] in ACT|GLO)
    linea("globales pedidos / soberano (Hacienda+BCRD)",lambda o:o['p'] in GLO,lambda o:o['em'] in SOB)
    linea("elegibles hoy / soberano",lambda o:o['p'] in ACT,lambda o:o['em'] in SOB)
print("\n=== B. POR PREFIJO (todo el periodo y últimos 12 meses) ===")
for nom,n in (("todo",0),("12 meses",252)):
    fs=set(per(n));L=[o for o in O if o['f'] in fs];tot=len(L);print("--",nom,"· sesiones",len(fs))
    by=collections.defaultdict(list)
    for o in L:by[o['p']].append(o)
    for p,l in sorted(by.items(),key=lambda kv:-len(kv[1])):
        s=len({o['f'] for o in l});fu=sum(1 for o in l if o['fuera']);sy=sum(1 for o in l if not isinstance(o['y'],(int,float)))
        print(f"   {p:6} ops {len(l):5} ({100*len(l)/tot:4.1f}%) · sesiones con operación {s:4} ({100*s/len(fs):3.0f}%) · títulos {len({o['t'] for o in l}):3} · fuera de mercado {fu:4} ({100*fu/len(l):4.1f}%) · sin rendimiento {sy} · monto DOP MM {sum(o['m'] for o in l)/1e6:10,.0f} · {'/'.join(sorted({o['em'] for o in l})[:3])} {'/'.join(sorted({o['mon'] for o in l}))}")
print("\n=== C. FUERA DE MERCADO ===")
for et,S in (("elegibles hoy",ACT),("globales pedidos",GLO),("resto",None)):
    l=[o for o in O if (o['p'] in S if S else o['p'] not in ACT|GLO)];print(f"   {et}: {sum(1 for o in l if o['fuera'])} de {len(l)} ({100*sum(1 for o in l if o['fuera'])/max(1,len(l)):.1f}%)")
