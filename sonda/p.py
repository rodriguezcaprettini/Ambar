import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://sb.gob.do"
x=requests.get(B+"/supervisados/entidades-de-intermediacion-financiera/",headers=H,timeout=60).text
print(sorted(set(re.findall(r'entidades-de-intermediacion-financiera/([a-z0-9-]+)/',x))))
y=requests.get(B+"/supervisados/entidades-de-intermediacion-financiera/banco-popular/",headers=H,timeout=60).text
t=re.sub(r'<script.*?</script>|<style.*?</style>','',y,flags=re.S)
t=re.sub(r'<a [^>]*href="([^"]*/media/[^"]+)"[^>]*>',r' [[\1]] ',t)
t=re.sub(r'<[^>]+>',' ',t);t=re.sub(r'\s+',' ',t)
i=t.find('[[');print(t[max(0,i-1500):i+600]);print('...',t[t.rfind('[[')-300:t.rfind('[[')+600])
