import json,urllib.request,urllib.parse,re
out=[]
def get(u,t=90):
    r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (sonda)"})
    with urllib.request.urlopen(r,timeout=t) as f: return f.read().decode("utf-8","replace")
def T(n,fn):
    try: out.append("== "+n+"\n"+str(fn()))
    except Exception as e: out.append("== "+n+" ERROR "+repr(e)[:300])
def svc(u):
    j=json.loads(get(u+"?f=json"));r=[str({k:j.get(k) for k in ["serviceDescription","copyrightText","description"]})[:600]]
    for l in j.get("layers",[]):
        m=json.loads(get(f"{u}/{l['id']}?f=json"));r.append(f"L{l['id']} {m.get('name')} {m.get('geometryType')} copy={m.get('copyrightText')} campos={[f['name'] for f in m.get('fields',[])]}")
        c=json.loads(get(f"{u}/{l['id']}/query?where=1%3D1&returnCountOnly=true&f=json"));r.append("n="+str(c))
        q=json.loads(get(f"{u}/{l['id']}/query?where=1%3D1&outFields=*&returnGeometry=false&resultRecordCount=200&f=json"));r.append(str([a['attributes'] for a in q.get('features',[])][:3]));
        txt=[k for k,v in q['features'][0]['attributes'].items() if isinstance(v,str)] if q.get('features') else []
        for k in txt[:4]: r.append(k+": "+str(sorted(set(str(a['attributes'][k]) for a in q['features']))[:120]))
    return "\n".join(r)
for u in ["https://services5.arcgis.com/cwtlXn8AR4ZMjbwh/arcgis/rest/services/Sectores_Distrito_Nacional/FeatureServer","https://services.arcgis.com/JVkbD2To0Sha6Lzq/arcgis/rest/services/Sectores_DN/FeatureServer"]: T(u[-60:],lambda u=u:svc(u))
def item(q):
    j=json.loads(get("https://www.arcgis.com/sharing/rest/search?f=json&num=5&q="+urllib.parse.quote(q)));return "\n".join(str({k:r.get(k) for k in ["title","owner","snippet","accessInformation","licenseInfo","orgId","tags"]}) for r in j['results'])
T("item1",lambda:item('title:"Sectores Distrito Nacional" owner:divisioncartografia'));T("item2",lambda:item('title:"Sectores DN" owner:Gdelrosario_GMT'))
def agol(q):
    j=json.loads(get("https://www.arcgis.com/sharing/rest/search?f=json&num=20&q="+urllib.parse.quote(q)))
    return "\n".join(f"{r['title']} | {r['type']} | {r['owner']} | {r.get('url')}" for r in j['results'])
for q in ['owner:divisioncartografia','barrios "santo domingo este" type:"Feature Service"','barrios santiago "republica dominicana" type:"Feature Service"','"barrios" "ONE" dominicana censo type:"Feature Service"','sectores "santo domingo" catastro type:"Feature Service"']: T("agol "+q,lambda q=q:agol(q))
open("sonda/probe.txt","w").write("\n".join(out))
