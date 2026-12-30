import sys,time,json; sys.path.insert(0,'tools')
import dieese_forecast as d
c,p=d.list_dieese_capitals()
for cid,nome,_ in c: d.fetch_city_html(cid,p,f'dados/{d.slugify(nome)}.html'); time.sleep(3)
d.fetch_upstream('dados/upstream'); print([d.slugify(x[1]) for x in c])
import urllib.request,re
UA={'User-Agent':'Mozilla/5.0'}
page=urllib.request.urlopen(urllib.request.Request('https://www.worldbank.org/en/research/commodity-markets',headers=UA),timeout=60).read().decode()
url=sorted(set(re.findall(r'https://thedocs[^"]+CMO-Historical-Data-Monthly\.xlsx',page)))[0]
b=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=60).read(); assert b[:2]==b'PK',len(b)
open('dados/upstream/worldbank-pink-sheet-2026-12.xlsx','wb').write(b); print(url,len(b))
import os; print({f:os.path.getsize('dados/upstream/'+f) for f in os.listdir('dados/upstream')})
