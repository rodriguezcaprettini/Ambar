import sys;sys.path.insert(0,"scripts")
import supa
r=supa.pedir("DELETE",f"object/{supa.BUCKET}/inmob.json.gz");print("DELETE",getattr(r,"status_code",r),getattr(r,"text","")[:200])
r=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/inmob.json.gz");print("GET",getattr(r,"status_code",r))
