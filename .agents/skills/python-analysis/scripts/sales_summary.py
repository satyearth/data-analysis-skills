import argparse, csv, json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from datetime import date

def summarize(path):
    totals=defaultdict(lambda: [Decimal(0),Decimal(0),set()]); orders=set(); revenue=cost=Decimal(0); count=0
    with open(path,encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f,strict=True)
        required={'order_id','date','region','product','revenue','cost'}
        if not r.fieldnames or not required.issubset(r.fieldnames) or len(set(r.fieldnames))!=len(r.fieldnames): raise ValueError('Missing or duplicate columns')
        for row in r:
            if None in row or any(row[k] is None or not row[k].strip() for k in required): raise ValueError(f'Invalid row {r.line_num}')
            date.fromisoformat(row['date']); rev=Decimal(row['revenue']); c=Decimal(row['cost'])
            if not rev.is_finite() or not c.is_finite(): raise ValueError('Nonfinite amount')
            count+=1; revenue+=rev; cost+=c; orders.add(row['order_id']); group=totals[row['region']]; group[0]+=rev; group[1]+=c; group[2].add(row['order_id'])
    def metrics(r,c,o): return {'revenue':str(r),'cost':str(c),'profit':str(r-c),'orders':len(o),'margin':str((r-c)/r) if r else None}
    return {'rows':count,'overall':metrics(revenue,cost,orders),'by_region':{k:metrics(*v) for k,v in sorted(totals.items())}}

def main():
    p=argparse.ArgumentParser(description='Summarize signed sales lines using Decimal amounts.'); p.add_argument('csv'); a=p.parse_args()
    try: print(json.dumps(summarize(a.csv),indent=2))
    except (OSError, ValueError, InvalidOperation, csv.Error) as e: p.exit(1,f'Error: {e}\n')
if __name__=='__main__': main()
