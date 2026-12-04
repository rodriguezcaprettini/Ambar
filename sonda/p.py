import requests
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
for p in ["api/participants?participantTypeCode=EV","api/ParticipantEntity?participantTypeCode=EV","api/participant-entities?participantTypeCode=EV","api/participants","api/reports","api/","api/documents?participantTypeCode=EV","api/hechos-relevantes"]:
  for b in ["https://deepblue.simv.gob.do/","https://mercadodevalores.simv.gob.do/"]:
    try:r=requests.get(b+p,headers=H,timeout=30);print(b+p,r.status_code,r.headers.get("content-type"),len(r.content),"CF" if b"Just a moment" in r.content else "",r.content[:150])
    except Exception as e:print(b+p,e)
