import sys,gzip,json;sys.path.insert(0,"scripts");import supa
supa.bajar_archivo("estado/banca_cache.json.gz","/tmp/c.gz")
C=json.loads(gzip.decompress(open("/tmp/c.gz","rb").read()))
print("anos",json.dumps(C["anos"])[:1500]);print("rec",json.dumps(C["rec"])[:600])
