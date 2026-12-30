import sys,time,json; sys.path.insert(0,'tools')
import dieese_forecast as d
c,p=d.list_dieese_capitals()
for cid,nome,_ in c: d.fetch_city_html(cid,p,f'dados/{d.slugify(nome)}.html'); time.sleep(3)
d.fetch_upstream('dados/upstream'); print([d.slugify(x[1]) for x in c])
