#!/usr/bin/env python3
"""Read-only DAT Knowledge Base validator and exact-match candidate retrieval."""
import argparse, datetime as dt, hashlib, json, pathlib, sys
from collections import defaultdict
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator, FormatChecker
BASE=pathlib.Path(__file__).resolve().parents[2]/'dat-knowledge-manager'/'references'
SCHEMA=BASE/'catalog-schema.json'
LOGO_SHA='a95c8cb45ebf0123c3ffa522c39d62dfef6d4b58fed2abf3d7f0af18cff57d66'

def read(path):
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))

def key(x):
    return x.strip().casefold() if isinstance(x,str) else x

def validate(data, today=None):
    today=today or dt.date.today()
    errors=[f'{e.json_path}: {e.message}' for e in Draft202012Validator(read(SCHEMA),format_checker=FormatChecker()).iter_errors(data)]
    if errors:return errors
    sources={}; ids=set(); facts=defaultdict(list)
    for s in data['sources']:
        if s['id'] in sources:errors.append('duplicate source '+s['id'])
        sources[s['id']]=s
        u=urlsplit(s['url'])
        if not u.hostname or u.username or u.password or u.query or u.fragment: errors.append('unsafe or transient public source URL '+s['id'])
        if not s['public_metadata_allowed']:errors.append('public metadata permission absent '+s['id'])
        if dt.date.fromisoformat(s['accessed_on'])>today:errors.append('future access date '+s['id'])
    for r in data['records']:
        if r['id'] in ids:errors.append('duplicate record '+r['id'])
        ids.add(r['id'])
        if r['reviewed_on'] and dt.date.fromisoformat(r['reviewed_on'])>today:errors.append('future review '+r['id'])
        if r['review_state']=='REVIEWED' and not r['reviewed_on']:errors.append('review date missing '+r['id'])
        for ev in r['evidence']:
            s=sources.get(ev['source_id'])
            if not s:errors.append('unknown source '+r['id']);continue
            if key(s['manufacturer'])!=key(r['manufacturer']):errors.append('manufacturer mismatch '+r['id'])
            if r['review_state']=='REVIEWED':
                if s['kind']!='OFFICIAL':errors.append('review requires official source '+r['id'])
                if r['reviewed_on'] and r['reviewed_on']<s['accessed_on']:errors.append('review predates access '+r['id'])
                if key(s['revision']) in ('unknown','n/a','not known','chưa rõ','-'):errors.append('unknown revision '+r['id'])
            if key(ev['locator']) in ('unknown','n/a','-','?','chưa rõ'):errors.append('invalid locator '+r['id'])
        k=tuple(key(r[x]) for x in ('manufacturer','category','series','sku','scope','revision_context','region','field_id','condition'))
        if r['review_state']!='SUPERSEDED':facts[k].append(r)
    for rs in facts.values():
        if len(rs)>1 and len({(r['raw_value'],r['unit']) for r in rs})>1 and any(r['review_state']=='REVIEWED' for r in rs): errors.append('unresolved conflicting fact '+','.join(r['id'] for r in rs))
    return errors

def lookup(data,manufacturer,series,sku=None,region=None,revision=None,field=None,today=None,max_age=180):
    today=today or dt.date.today()
    errors=validate(data,today)
    if errors:raise ValueError('; '.join(errors))
    sources={s['id']:s for s in data['sources']}; hits=[]
    for r in data['records']:
        if key(r['manufacturer'])!=key(manufacturer) or key(r['series'])!=key(series):continue
        if field and r['field_id']!=field:continue
        if sku and r['scope']=='SKU' and key(r['sku'])!=key(sku):continue
        if region and key(r['region'])!=key(region):continue
        if revision and key(r['revision_context'])!=key(revision):continue
        if r['review_state']=='SUPERSEDED':continue
        reasons=[]
        if r['review_state']!='REVIEWED':reasons.append(r['review_state'])
        if sku and r['scope']=='SERIES':reasons.append('SERIES_NOT_SKU')
        if not region or not revision:reasons.append('CONTEXT_NOT_SPECIFIED')
        if r['reviewed_on'] and (today-dt.date.fromisoformat(r['reviewed_on'])).days>max_age:reasons.append('STALE_REVIEW')
        hits.append({'record':r,'sources':[sources[e['source_id']] for e in r['evidence']], 'flags':reasons,'status':'RECHECK_REQUIRED' if reasons else 'REVIEWED_CANDIDATE','live_verified':False})
    return {'catalog_revision':data['catalog_revision'],'count':len(hits),'results':hits,'note':'All hits require source verification before use; zero hits is not evidence of no support.'}

def check_logo(path):
    p=pathlib.Path(path); digest=hashlib.sha256(p.read_bytes()).hexdigest()
    return {'valid':digest==LOGO_SHA,'sha256':digest,'expected':LOGO_SHA}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--catalog',default=str(BASE/'catalog.json')); sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('validate'); q=sub.add_parser('lookup'); q.add_argument('--manufacturer',required=True);q.add_argument('--series',required=True)
    for arg in ('sku','region','revision','field'):q.add_argument('--'+arg)
    l=sub.add_parser('check-logo');l.add_argument('path')
    a=p.parse_args()
    try:
        if a.cmd=='check-logo':r=check_logo(a.path)
        else:
            data=read(a.catalog)
            if a.cmd=='validate':e=validate(data);r={'valid':not e,'errors':e,'records':len(data.get('records',[]))}
            else:r={'valid':True,**lookup(data,a.manufacturer,a.series,a.sku,a.region,a.revision,a.field)}
        print(json.dumps(r,ensure_ascii=False,indent=2));return 0 if r['valid'] else 1
    except Exception as e:print(json.dumps({'valid':False,'error':str(e)},ensure_ascii=False));return 1
if __name__=='__main__':sys.exit(main())
