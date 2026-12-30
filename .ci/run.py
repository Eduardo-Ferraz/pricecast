import sys,csv; sys.path.insert(0,'tools')
import dieese_forecast as d
s=sys.argv[1]; rows=d.backtest_city_v2(f'dados/{s}.html','dados/upstream',first='2009-01',n_jobs=-1)
with open(f'{s}.csv','w',newline='') as f:
    w=csv.DictWriter(f,['city']+list(rows[0])); w.writeheader(); [w.writerow({'city':s,**r}) for r in rows]
print(s,len(rows))
