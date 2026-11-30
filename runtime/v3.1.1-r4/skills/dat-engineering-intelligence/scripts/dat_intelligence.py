#!/usr/bin/env python3
"""DAT V3.0 deterministic engineering screening. No network, no automatic approval."""
import argparse, hashlib, json, pathlib, re, sys, unicodedata
from decimal import Decimal, InvalidOperation, localcontext
from collections import defaultdict

VERSION='3.0.0'
IDENTITY=('manufacturer','category','series','sku','revision_context','region','duty','voltage_class','frame')
COMMON='SUPPLY RATING CONTROL IO COMMUNICATION SAFETY MECHANICAL ENVIRONMENT OPTIONS COMMISSIONING'.split()
EXTRA={'VFD':'DUTY_OVERLOAD MOTOR_TYPE BRAKING','PLC':'CPU_MEMORY EXPANSION MOTION PROGRAM_MIGRATION','HMI':'DISPLAY_CUTOUT PLC_DRIVER PROJECT_MIGRATION LICENSE','SERVO':'MOTOR_DRIVE_PAIRING FEEDBACK CABLE_PINOUT TORQUE_SPEED INERTIA BRAKING'}
# Minimal screening fields only. All remaining V2.2 gates require independent verification.
PROFILE={
 'VFD':{'supply_voltage':'eq','supply_phase':'eq','output_current':'min','overload_percent':'min','overload_duration':'min','overload_cycle':'eq','motor_types':'text_eq','operating_modes':'text_eq'},
 'PLC':{'supply_voltage':'eq','digital_inputs':'min','digital_outputs':'min','program_memory':'min','data_memory':'min','signal_levels':'text_eq','protocols':'text_eq'},
 'HMI':{'supply_voltage':'eq','display_size':'eq','cutout_width':'eq','cutout_height':'eq','resolution':'text_eq','plc_drivers':'text_eq'},
 'SERVO':{'supply_voltage':'eq','rated_current':'min','rated_torque':'min','peak_torque':'min','rated_speed':'min','feedback_resolution':'eq','motor_drive_pairing':'text_eq','encoder_feedback':'text_eq'},
}
UNIT_GROUPS={
 'V':{'V':'1','mV':'.001','kV':'1000'}, 'A':{'A':'1','mA':'.001','kA':'1000'},
 'W':{'W':'1','kW':'1000','MW':'1000000'}, 'Hz':{'Hz':'1','kHz':'1000'},
 'mm':{'mm':'1','cm':'10','m':'1000','in':'25.4'}, 'kg':{'kg':'1','g':'.001'},
 's':{'s':'1','ms':'.001','min':'60','h':'3600'}, 'N·m':{'N·m':'1','Nm':'1','N*m':'1'},
 'rpm':{'rpm':'1','r/min':'1'}, '%':{'%':'1'}, 'count':{'count':'1','pcs':'1'},
 'phase':{'phase':'1'}, 'byte':{'B':'1','KiB':'1024','MiB':'1048576','kB':'1000','MB':'1000000'},
 'pulse/rev':{'pulse/rev':'1','ppr':'1'}, 'bit':{'bit':'1'}, '°C':{'°C':'1'}, '':{'':'1'},
}
UNITS={u:(base,Decimal(scale)) for base,group in UNIT_GROUPS.items() for u,scale in group.items()}
FIELD_DIM={
 'supply_voltage':'V','input_current':'A','output_current':'A','rated_current':'A','peak_current':'A','rated_power':'W',
 'overload_percent':'%','overload_duration':'s','overload_cycle':'s','supply_phase':'phase','supply_frequency':'Hz',
 'output_frequency':'Hz','carrier_frequency':'Hz','width':'mm','height':'mm','depth':'mm','cutout_width':'mm','cutout_height':'mm','display_size':'mm','mass':'kg',
 'digital_inputs':'count','digital_outputs':'count','analog_inputs':'count','analog_outputs':'count','program_memory':'byte','data_memory':'byte','retentive_memory':'byte','rated_torque':'N·m','peak_torque':'N·m','rated_speed':'rpm','max_speed':'rpm','operating_temperature':'°C',
}
UNKNOWN={'','?','-','unknown','not found','chưa rõ','chưa xác minh','n/a','không áp dụng','not applicable'}
STATES={'REVIEWED','CANDIDATE','CONFLICT','SUPERSEDED'}
NUM=re.compile(r'^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$',re.ASCII)
FIELD=re.compile(r'^[a-z][a-z0-9_]*$')
SHA=re.compile(r'^[0-9a-f]{64}$')

def norm(v):
    if not isinstance(v,str):raise ValueError('Expected string')
    return ' '.join(unicodedata.normalize('NFC',v).split())
def known(v):return norm(v).casefold() not in UNKNOWN

def identity(r):
    vals=tuple(norm(r[k]) for k in IDENTITY)
    if vals[1] not in PROFILE or any(not known(vals[i]) for i in range(6)) or any(not v for v in vals):raise ValueError('Incomplete/unsupported SKU identity')
    return vals

def ident_dict(k):return dict(zip(IDENTITY,k))
def usable_identity(k):
    # N/A is allowed for genuinely inapplicable attributes only; VFD/SERVO require explicit voltage/duty/frame.
    if k[1] in ('VFD','SERVO'):return all(known(k[i]) for i in (6,7,8))
    return all(known(k[i]) or norm(k[i]).casefold() in ('n/a','không áp dụng','not applicable') for i in (6,7,8))

def normalized(value,unit,field=None):
    value,unit=norm(value),norm(unit)
    if len(value)>24 or sum(ch.isdigit() for ch in value)>18 or not NUM.fullmatch(value) or unit not in UNITS:raise ValueError('Unsupported scalar or unit; no guessing ranges/locale/HP')
    dim,factor=UNITS[unit]; n=Decimal(value)
    if field in FIELD_DIM and dim!=FIELD_DIM[field]:raise ValueError('Unit inconsistent with field')
    if field=='feedback_resolution' and dim not in ('bit','pulse/rev'):raise ValueError('Encoder feedback units must be explicit; no bit-to-pulse inference')
    with localcontext() as ctx:
        ctx.prec=80
        n=n*factor
    if dim not in ('°C','') and n<0:raise ValueError('Negative physical capacity not supported')
    if dim in ('phase','count','byte','bit','pulse/rev') and n!=n.to_integral_value():raise ValueError('Expected integer count')
    return n,dim

def fmt(n):
    if n==0:return '0'
    return format(n.normalize(),'f')

def evidence(r):
    return {k:r.get(k) for k in ('id','source_sha256','source_title','source_revision','source_url','page','evidence_text','review_state','reviewer','reviewed_on')}

def validate_record(r):
    k=identity(r)
    if not FIELD.fullmatch(norm(r['field_id'])) or not known(r['condition']):raise ValueError('Missing field/condition')
    norm(r['raw_value']);norm(r['unit'])
    if r.get('review_state') not in STATES:raise ValueError('Invalid review state')
    return k

def reviewed(r):
    # Attestation imported from V2.5 lookup. Structural check, not authentication of source bytes.
    def token(x):return re.search(r'(?<![\w.\-])'+re.escape(norm(x))+r'(?![\w.\-])',norm(r.get('evidence_text',''))) is not None
    return (r.get('review_state')=='REVIEWED' and bool(SHA.fullmatch(str(r.get('source_sha256',''))))
        and type(r.get('page')) is int and r['page']>0
        and all(isinstance(r.get(k),str) and known(r[k]) for k in ('source_title','source_revision','source_url','evidence_text','reviewer','reviewed_on')) and token(r['sku']) and token(r['raw_value']))

class Store:
    def __init__(self,records):
        if not isinstance(records,list) or len(records)>100000:raise ValueError('Invalid records list')
        self.groups=defaultdict(lambda:defaultdict(list))
        for r in records:
            k=validate_record(r);self.groups[k][(norm(r['field_id']),norm(r['condition']))].append(r)
    def keys(self):return sorted(self.groups)
    def read(self,k,field,condition,op):
        rows=self.groups.get(k,{}).get((field,condition),[])
        ev=[evidence(r) for r in rows]
        if k not in self.groups:return None,ev,'SKU_NOT_FOUND'
        if not rows:return None,ev,'MISSING_FIELD_OR_CONDITION'
        if any(r['review_state']=='CONFLICT' for r in rows):return None,ev,'CONFLICT'
        active=[r for r in rows if r['review_state']!='SUPERSEDED']
        if not active:return None,ev,'SUPERSEDED_ONLY'
        values=[]
        for r in active:
            try:
                if op=='text_eq':
                    if norm(r['unit']) or not known(r['raw_value']):raise ValueError('Not a text capability')
                    v=(norm(r['raw_value']),'text')
                else:v=normalized(r['raw_value'],r['unit'],field)
            except ValueError:return None,ev,'UNSUPPORTED_VALUE_OR_UNIT'
            values.append(v)
        if len(set(values))!=1:return None,ev,'CONFLICT'
        if not any(reviewed(r) for r in active):return None,ev,'NO_REVIEWED_EVIDENCE'
        return values[0],ev,None

def requirement(r):
    if set(r)!={'field_id','operator','value','unit','condition'}:raise ValueError('Invalid requirement keys')
    f,op,cond=norm(r['field_id']),r['operator'],norm(r['condition'])
    if not FIELD.fullmatch(f) or not known(cond) or op not in ('min','max','eq','text_eq'):raise ValueError('Invalid requirement')
    if op=='text_eq':
        if norm(r['unit']) or not known(r['value']):raise ValueError('Invalid text requirement')
        val=(norm(r['value']),'text')
    else:val=normalized(r['value'],r['unit'],f)
    return f,op,cond,val

def outval(v):return {'value':fmt(v[0]) if isinstance(v[0],Decimal) else v[0],'unit':v[1]}
def result_status(checks):
    return 'FAIL_REQUIREMENT' if any(c['status']=='FAIL' for c in checks) else 'INSUFFICIENT' if not checks or any(c['status']=='UNKNOWN' for c in checks) else 'SCREEN_PASS'

def check(store,k,f,op,cond,target):
    v,ev,reason=store.read(k,f,cond,op)
    result={'field_id':f,'operator':op,'condition':cond,'required':outval(target),'evidence':ev}
    if reason or v[1]!=target[1]:return {**result,'status':'UNKNOWN','reason':reason or 'UNIT_DIMENSION_MISMATCH'}
    a,b=v[0],target[0]; passed={'min':lambda:a>=b,'max':lambda:a<=b,'eq':lambda:a==b,'text_eq':lambda:a==b}[op]()
    result.update(status='PASS' if passed else 'FAIL',actual=outval(v))
    if isinstance(a,Decimal):result['delta']=fmt(a-b)
    return result

def reqs_for(category,reqs):
    seen={}
    for r in reqs:
        f,op,cond,v=requirement(r)
        if f in PROFILE[category] and PROFILE[category][f]!=op:raise ValueError('Cannot weaken required operator: '+f)
        key=(f,cond)
        if key in seen:raise ValueError('Duplicate requirement: '+f)
        seen[key]=(f,op,cond,v)
    missing=sorted(set(PROFILE[category])-{k[0] for k in seen})
    return list(seen.values()),missing

def screen(store,request):
    category=request['category'];ctx=request['context'];reqs,missing=reqs_for(category,request['requirements'])
    # Explicit application conditions; no implicit match across region, duty, voltage classes.
    if set(ctx)!={'region','duty','voltage_class'} or any(not isinstance(v,str) or not norm(v) for v in ctx.values()):raise ValueError('Explicit region/duty/voltage class required')
    if not known(ctx['region']) or (category in ('VFD','SERVO') and not all(known(ctx[x]) for x in ('duty','voltage_class'))):raise ValueError('Unresolved application context')
    preferred=request.get('preferred_manufacturer');rows=[]; excluded=0
    for k in store.keys():
        d=ident_dict(k)
        if d['category']!=category or any(d[x]!=norm(y) for x,y in ctx.items()):excluded+=1;continue
        checks=[check(store,k,*r) for r in reqs]
        checks.extend({'field_id':f,'status':'UNKNOWN','reason':'MISSING_APPLICATION_REQUIREMENT'} for f in missing)
        if not usable_identity(k):checks.append({'status':'UNKNOWN','reason':'UNRESOLVED_IDENTITY_CONTEXT'})
        rows.append({'identity':d,'status':result_status(checks),'checks':checks,'manual_gates':manual_gates(category)})
    # No score. Manufacturer preference only orders candidates within the same screening result.
    rows.sort(key=lambda r:({'SCREEN_PASS':0,'INSUFFICIENT':1,'FAIL_REQUIREMENT':2}[r['status']],0 if preferred and r['identity']['manufacturer']==preferred else 1,tuple(r['identity'].values())))
    return envelope('SCREEN',rows,excluded=excluded,missing_application_requirements=missing,**({'reason':'NO_CANDIDATES_IN_CONTEXT'} if not rows else {}))

def manual_gates(category):return [{'gate_id':g,'status':'UNKNOWN','reason':'Independent V2.2 technical review required'} for g in sorted(set(COMMON+EXTRA[category].split()))]

def envelope(mode,rows,**kwargs):
    return {'version':VERSION,'mode':mode,'results':rows,**kwargs,'coverage':'PARTIAL_OR_UNKNOWN','decision':'NOT_A_REPLACEMENT_APPROVAL','note':'Structural attestation only; recheck original documents, application conditions, all V2.2 gates and site commissioning. No automatic DIRECT or COMPLETE.'}

def match(store,request):
    ref=identity(request['reference']);category=ref[1];rows=[]
    conditions=request['conditions']
    if not isinstance(conditions,dict) or any(f not in PROFILE[category] or not known(c) for f,c in conditions.items()):raise ValueError('Invalid field conditions')
    if not usable_identity(ref):raise ValueError('Unresolved reference context')
    chosen=request.get('candidates')
    keys=store.keys() if chosen is None else sorted({identity(x) for x in chosen})
    for k in keys:
        if k==ref:continue
        d=ident_dict(k);checks=[]
        if k not in store.groups:checks.append({'status':'UNKNOWN','reason':'CANDIDATE_NOT_FOUND'})
        if k[1]!=category:
            checks.append({'status':'FAIL','reason':'DIFFERENT_DEVICE_CATEGORY'})
        elif (k[5],k[6],k[7])!=(ref[5],ref[6],ref[7]) or not usable_identity(k):
            checks.append({'status':'UNKNOWN','reason':'DIFFERENT_OR_UNRESOLVED_CONTEXT'})
        else:
            for f,op in PROFILE[category].items():
                if f not in conditions:checks.append({'field_id':f,'status':'UNKNOWN','reason':'MISSING_COMPARISON_CONDITION'});continue
                cond=norm(conditions[f]);v,ev,why=store.read(ref,f,cond,op)
                if why:checks.append({'field_id':f,'status':'UNKNOWN','reason':'REFERENCE_'+why,'reference_evidence':ev});continue
                checks.append({**check(store,k,f,op,cond,v),'reference_evidence':ev})
        rows.append({'identity':d,'status':result_status(checks),'checks':checks,'manual_gates':manual_gates(category)})
    rows.sort(key=lambda r:({'SCREEN_PASS':0,'INSUFFICIENT':1,'FAIL_REQUIREMENT':2}[r['status']],0 if request.get('preferred_manufacturer')==r['identity']['manufacturer'] else 1,tuple(r['identity'].values())))
    return envelope('MATCH',rows,reference_available=ref in store.groups,reference=ident_dict(ref),direction='reference -> candidate',basis='reference rating screening only; application load may differ')

def compare(store,request):
    a,b=identity(request['a']),identity(request['b']);rows=[]
    if a[1]!=b[1] or (a[5],a[6],a[7])!=(b[5],b[6],b[7]) or not usable_identity(a) or not usable_identity(b):return envelope('COMPARE',[],reason='DIFFERENT_OR_UNRESOLVED_CONTEXT')
    for r in request['fields']:
        if set(r)!={'field_id','condition'}:raise ValueError('Invalid compare field')
        f,c=norm(r['field_id']),norm(r['condition'])
        if not FIELD.fullmatch(f) or not known(c):raise ValueError('Invalid compare field/condition')
        va,ea,ra=store.read(a,f,c,'eq');vb,eb,rb=store.read(b,f,c,'eq')
        row={'field_id':f,'condition':c,'a_evidence':ea,'b_evidence':eb}
        if ra or rb or va[1]!=vb[1]:rows.append({**row,'status':'UNKNOWN','reason_a':ra,'reason_b':rb,'reason':'INCOMPARABLE'});continue
        with localcontext() as ctx:
            ctx.prec=80;delta=vb[0]-va[0];pct=(delta/va[0]*100).quantize(Decimal('.0001')) if va[0]>0 and va[1]!='°C' else None
        rows.append({**row,'status':'CALCULATED','a':outval(va),'b':outval(vb),'delta_b_minus_a':fmt(delta),'delta_percent':fmt(pct) if pct is not None else None,'unit':va[1]})
    return envelope('COMPARE',rows,a=ident_dict(a),b=ident_dict(b))

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('normalize','compare','screen','match'));p.add_argument('request');p.add_argument('--records');p.add_argument('--out',required=True);a=p.parse_args()
    try:
        rq=json.loads(pathlib.Path(a.request).read_text(encoding='utf-8'))
        if a.mode=='normalize':r={'version':VERSION,**outval(normalized(rq['value'],rq['unit'],rq.get('field_id'))),'status':'NORMALIZED_NOT_VERIFIED'}
        else:
            if not a.records:raise ValueError('--records required')
            d=json.loads(pathlib.Path(a.records).read_text(encoding='utf-8'));store=Store(d['records']);r={'compare':compare,'screen':screen,'match':match}[a.mode](store,rq)
        out=pathlib.Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2)
        print(json.dumps({'status':'WRITTEN','output':str(out),'mode':a.mode},ensure_ascii=False));return 0
    except (ValueError,KeyError,TypeError,OSError,InvalidOperation) as e:print(json.dumps({'status':'BLOCKED','error':str(e)},ensure_ascii=False),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
