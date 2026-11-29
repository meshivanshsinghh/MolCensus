"""Adapt a MolCensus or other crop CSV to a MolScout-compatible detections JSONL.

This intentionally requires explicit column mapping: it does not claim knowledge
of any private/external MolCensus output schema. No models or references are read.
"""
from __future__ import annotations
import argparse,csv,json
from pathlib import Path

def convert(src:Path,out:Path,paper:str='paper_id',page:str='page',region:str='region_id',crop:str='crop_path'):
    with src.open(newline='',encoding='utf-8-sig') as fh:
        rows=list(csv.DictReader(fh))
    if not rows:raise ValueError('Empty manifest')
    names=(paper,page,region,crop)
    if not all(x in rows[0] for x in names):
        raise ValueError(f'Missing mapped columns: {sorted(set(names)-set(rows[0]))}')
    seen=set();out_rows=[]
    for row in rows:
        rec={
          'paper_id':str(row[paper]).strip(),
          'page_id':str(row[page]).strip(),
          'region_id':str(row[region]).strip(),
          'crop_path':str(row[crop]).strip()
        }
        if not all(rec.values()):raise ValueError(f'Missing field in {row}')
        key=(rec['paper_id'],rec['page_id'],rec['region_id'])
        if key in seen:raise ValueError(f'Duplicate region ID: {key}')
        seen.add(key);out_rows.append(rec)
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('w',encoding='utf-8') as fh:
        for row in out_rows:fh.write(json.dumps(row,sort_keys=True)+'\n')
    return len(out_rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    for name,default in [('paper-col','paper_id'),('page-col','page'),('region-col','region_id'),('crop-col','crop_path')]:
        p.add_argument('--'+name,default=default)
    a=p.parse_args()
    print('Wrote',convert(a.input,a.output,a.paper_col,a.page_col,a.region_col,a.crop_col),'records')
if __name__=='__main__':main()
