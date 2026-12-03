"""Run independent gold labels against v1: python evaluate.py"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import csv,json
from studportrait_classifier import classify_project
D=Path(__file__).resolve().parent
records=json.loads((D/'gold_labels.json').read_text(encoding='utf-8'))['labels']
results=[]
aggregate={kind:Counter() for kind in ('interests','activities')}
for r in records:
 p=classify_project(r['project'])
 out={'id':r['id'],'source':r['source'],'title':r['project']['title']}
 for kind, threshold in [('interests',0.5),('activities',0.6)]:
  predicted={key for key,score in p[kind].items() if score>=threshold}
  gold=set(r['gold'][kind]); tp=predicted&gold;fp=predicted-gold;fn=gold-predicted
  aggregate[kind].update({'TP':len(tp),'FP':len(fp),'FN':len(fn)})
  out[kind]={'expected':sorted(gold),'predicted':sorted(predicted),'tp':sorted(tp),'fp':sorted(fp),'fn':sorted(fn)}
  out[kind+'_score']=round(2*len(tp)/(2*len(tp)+len(fp)+len(fn)),3) if (tp or fp or fn) else 1
 results.append(out)
metrics={}
for kind,c in aggregate.items():
 tp,fp,fn=c['TP'],c['FP'],c['FN'];metrics[kind]={**c,'precision':round(tp/(tp+fp),3) if tp+fp else None,'recall':round(tp/(tp+fn),3) if tp+fn else None,'f1':round(2*tp/(2*tp+fp+fn),3) if tp+fp+fn else None}
report={'source_definition':'3 verified live cards plus 24 archived cards. No categories inferred for archive.', 'size':len(records),'thresholds':{'interests':0.5,'activities':0.6},'metrics':metrics,'items':results}
(D/'benchmark_results_v1_1.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
with (D/'benchmark_results_v1_1.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['id','source','title','expected_interests','predicted_interests','interest_fp','interest_fn','expected_activities','predicted_activities','activity_fp','activity_fn']);
 for r in results:
  row=[r['id'],r['source'],r['title']];
  for kind in ('interests','activities'):
   for field in ('expected','predicted','fp','fn'):row.append(', '.join(r[kind][field]))
  w.writerow(row)
print(json.dumps({'size':len(results),'metrics':metrics},ensure_ascii=False,indent=2))
for r in results:
 if r['interests']['fp'] or r['interests']['fn'] or r['activities']['fp'] or r['activities']['fn']:
  print(r['id'],'i +',r['interests']['fp'],'i -',r['interests']['fn'],'a +',r['activities']['fp'],'a -',r['activities']['fn'])
