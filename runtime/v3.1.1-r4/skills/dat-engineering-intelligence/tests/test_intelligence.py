import sys,pathlib,unittest,copy,tempfile,json,subprocess
from decimal import Decimal
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import dat_intelligence as d
COND='rated, documented test condition A'

def ident(sku='TEST-A',brand='TEST',category='VFD',**kw):
    return dict(manufacturer=brand,category=category,series='TEST-SERIES',sku=sku,revision_context='R1',region='TEST-REGION',duty='HD',voltage_class='400V class',frame='F1',**{})|kw

def record(i,f,v,u='',**kw):
    return i|dict(field_id=f,raw_value=v,unit=u,condition=COND,review_state='REVIEWED',source_sha256='a'*64,source_title='SYNTHETIC TEST',source_revision='R1',source_url='local fixture',page=1,evidence_text=i['sku']+' '+v,reviewer='test fixture',reviewed_on='2026-11-29')|kw

VFD={'supply_voltage':('400','V'),'supply_phase':('3','phase'),'output_current':('45','A'),'overload_percent':('150','%'),'overload_duration':('60','s'),'overload_cycle':('600','s'),'motor_types':('IM',''),'operating_modes':('SVC','')}
PLC={'supply_voltage':('24','V'),'digital_inputs':('16','count'),'digital_outputs':('16','count'),'program_memory':('64','KiB'),'data_memory':('128','KiB'),'signal_levels':('PNP',''),'protocols':('Modbus TCP','')}
HMI={'supply_voltage':('24','V'),'display_size':('7','in'),'cutout_width':('190','mm'),'cutout_height':('130','mm'),'resolution':('800x480',''),'plc_drivers':('TEST driver A','')}
SERVO={'supply_voltage':('400','V'),'rated_current':('5','A'),'rated_torque':('6','Nm'),'peak_torque':('18','Nm'),'rated_speed':('3000','rpm'),'feedback_resolution':('23','bit'),'motor_drive_pairing':('TEST declared pair',''),'encoder_feedback':('TEST serial','')}

def rows(i,profile,**overrides):
    return [record(i,f,*v) for f,v in (profile|overrides).items()]
def req(i,profile,**overrides):
    return {'category':i['category'],'context':{x:i[x] for x in ('region','duty','voltage_class')},'requirements':[dict(field_id=f,operator=d.PROFILE[i['category']][f],value=v[0],unit=v[1],condition=COND) for f,v in (profile|overrides).items()]}
def matchreq(a,b):return {'reference':a,'candidates':[b],'conditions':{f:COND for f in d.PROFILE[a['category']]}}
class TestIntelligence(unittest.TestCase):
 def setUp(self):self.a=ident();self.b=ident('TEST-B','ALT')
 def status(self,records,request):return d.screen(d.Store(records),request)['results'][0]['status']
 def test_current_conversion(self):self.assertEqual(d.normalized('45000','mA','output_current'),(Decimal('45'),'A'))
 def test_power_conversion(self):self.assertEqual(d.normalized('22','kW','rated_power'),(Decimal('22000'),'W'))
 def test_length_conversion(self):self.assertEqual(d.normalized('7','in','display_size'),(Decimal('177.8'),'mm'))
 def test_decimal_comma(self):
  with self.assertRaises(ValueError):d.normalized('22,5','A','output_current')
 def test_range(self):
  with self.assertRaises(ValueError):d.normalized('380-480','V','supply_voltage')
 def test_hp_unsupported(self):
  with self.assertRaises(ValueError):d.normalized('10','HP','rated_power')
 def test_wrong_dimension(self):
  with self.assertRaises(ValueError):d.normalized('45','kW','output_current')
 def test_no_case_confusion(self):
  with self.assertRaises(ValueError):d.normalized('10','ma','output_current')
 def test_fractional_count(self):
  with self.assertRaises(ValueError):d.normalized('3.5','count','digital_inputs')
 def test_negative_capacity(self):
  with self.assertRaises(ValueError):d.normalized('-5','A','output_current')
 def test_vfd_pass(self):self.assertEqual(self.status(rows(self.a,VFD),req(self.a,VFD)),'SCREEN_PASS')
 def test_vfd_current_fail_same_power(self):self.assertEqual(self.status(rows(self.a,VFD,output_current=('40','A'))+[record(self.a,'rated_power','22','kW')],req(self.a,VFD)),'FAIL_REQUIREMENT')
 def test_overload_duration_fail(self):self.assertEqual(self.status(rows(self.a,VFD,overload_duration=('30','s')),req(self.a,VFD)),'FAIL_REQUIREMENT')
 def test_cycle_not_equivalent(self):self.assertEqual(self.status(rows(self.a,VFD,overload_cycle=('1200','s')),req(self.a,VFD)),'FAIL_REQUIREMENT')
 def test_missing_requirement(self):
  q=req(self.a,VFD);q['requirements'].pop();self.assertEqual(self.status(rows(self.a,VFD),q),'INSUFFICIENT')
 def test_cannot_weaken_operator(self):
  q=req(self.a,VFD);q['requirements'][2]['operator']='max'
  with self.assertRaises(ValueError):d.screen(d.Store(rows(self.a,VFD)),q)
 def test_candidate_unreviewed(self):
  rr=rows(self.a,VFD);rr[2]['review_state']='CANDIDATE';self.assertEqual(self.status(rr,req(self.a,VFD)),'INSUFFICIENT')
 def test_missing_source_hash(self):
  rr=rows(self.a,VFD);rr[2]['source_sha256']='bad';self.assertEqual(self.status(rr,req(self.a,VFD)),'INSUFFICIENT')
 def test_wrong_evidence_sku(self):
  rr=rows(self.a,VFD);rr[2]['evidence_text']='TEST-A-X 45';self.assertEqual(self.status(rr,req(self.a,VFD)),'INSUFFICIENT')
 def test_conflicting_reviewed(self):self.assertEqual(self.status(rows(self.a,VFD)+[record(self.a,'output_current','46','A')],req(self.a,VFD)),'INSUFFICIENT')
 def test_conflict_status(self):self.assertEqual(self.status(rows(self.a,VFD)+[record(self.a,'output_current','45','A',review_state='CONFLICT')],req(self.a,VFD)),'INSUFFICIENT')
 def test_equivalent_units_duplicate(self):self.assertEqual(self.status(rows(self.a,VFD)+[record(self.a,'output_current','45000','mA')],req(self.a,VFD)),'SCREEN_PASS')
 def test_superseded_not_used(self):
  rr=rows(self.a,VFD);rr[2]['review_state']='SUPERSEDED';self.assertEqual(self.status(rr,req(self.a,VFD)),'INSUFFICIENT')
 def test_condition_mismatch(self):
  rr=rows(self.a,VFD);rr[2]['condition']='different temperature';self.assertEqual(self.status(rr,req(self.a,VFD)),'INSUFFICIENT')
 def test_duty_not_mixed(self):
  b=ident('TEST-B',duty='ND');r=d.screen(d.Store(rows(b,VFD)),req(self.a,VFD));self.assertEqual(r['results'],[]);self.assertEqual(r['excluded'],1)
 def test_revisions_not_mixed(self):
  b=ident(revision_context='R2');rr=rows(self.a,VFD)[:-1]+[record(b,'operating_modes','SVC')];self.assertTrue(all(r['status']=='INSUFFICIENT' for r in d.screen(d.Store(rr),req(self.a,VFD))['results']))
 def test_plc_profile(self):
  a=ident(category='PLC',duty='n/a',voltage_class='24V',frame='n/a');self.assertEqual(self.status(rows(a,PLC),req(a,PLC)),'SCREEN_PASS')
 def test_plc_signal_mismatch(self):
  a=ident(category='PLC',duty='n/a');self.assertEqual(self.status(rows(a,PLC,signal_levels=('NPN','')),req(a,PLC)),'FAIL_REQUIREMENT')
 def test_hmi_cutout(self):
  a=ident(category='HMI',duty='n/a');self.assertEqual(self.status(rows(a,HMI,cutout_width=('191','mm')),req(a,HMI)),'FAIL_REQUIREMENT')
 def test_servo_encoder_mismatch(self):
  a=ident(category='SERVO');self.assertEqual(self.status(rows(a,SERVO,feedback_resolution=('8388608','ppr')),req(a,SERVO)),'INSUFFICIENT')
 def test_servo_pairing(self):
  a=ident(category='SERVO');self.assertEqual(self.status(rows(a,SERVO,motor_drive_pairing=('Different pair','')),req(a,SERVO)),'FAIL_REQUIREMENT')
 def test_match_direction(self):
  store=d.Store(rows(self.a,VFD)+rows(self.b,VFD,output_current=('50','A')));r=d.match(store,matchreq(self.a,self.b));self.assertEqual(r['results'][0]['status'],'SCREEN_PASS');self.assertEqual(d.match(store,matchreq(self.b,self.a))['results'][0]['status'],'FAIL_REQUIREMENT');self.assertEqual(r['decision'],'NOT_A_REPLACEMENT_APPROVAL')
 def test_manual_gates_not_pass(self):
  r=d.screen(d.Store(rows(self.a,VFD)),req(self.a,VFD));self.assertEqual(len(r['results'][0]['manual_gates']),13);self.assertTrue(all(g['status']=='UNKNOWN' for g in r['results'][0]['manual_gates']))
 def test_compare_delta(self):
  store=d.Store([record(self.a,'width','200','mm'),record(self.b,'width','22','cm')]);r=d.compare(store,{'a':self.a,'b':self.b,'fields':[{'field_id':'width','condition':COND}]});self.assertEqual(r['results'][0]['delta_b_minus_a'],'20');self.assertEqual(r['results'][0]['delta_percent'],'10')
 def test_compare_zero_baseline(self):
  store=d.Store([record(self.a,'output_current','0','A'),record(self.b,'output_current','5','A')]);r=d.compare(store,{'a':self.a,'b':self.b,'fields':[{'field_id':'output_current','condition':COND}]});self.assertIsNone(r['results'][0]['delta_percent'])
 def test_match_missing_condition(self):
  q=matchreq(self.a,self.b);q['conditions'].pop('output_current');r=d.match(d.Store(rows(self.a,VFD)+rows(self.b,VFD)),q);self.assertEqual(r['results'][0]['status'],'INSUFFICIENT')
 def test_no_invt_preference_override(self):
  a=ident('TEST-A','INVT');b=ident('TEST-B','ALT');q=req(a,VFD);q['preferred_manufacturer']='INVT';r=d.screen(d.Store(rows(a,VFD,output_current=('40','A'))+rows(b,VFD)),q);self.assertEqual(r['results'][0]['identity']['manufacturer'],'ALT')
 def test_cli_no_overwrite(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);(p/'req.json').write_text(json.dumps({'value':'1','unit':'kW'}));(p/'out.json').write_text('old');r=subprocess.run([sys.executable,d.__file__,'normalize',str(p/'req.json'),'--out',str(p/'out.json')],capture_output=True);self.assertNotEqual(r.returncode,0);self.assertEqual((p/'out.json').read_text(),'old')
 def test_compare_empty_store(self):
  r=d.compare(d.Store([]),{'a':self.a,'b':self.b,'fields':[{'field_id':'width','condition':COND}]});self.assertEqual(r['results'][0]['status'],'UNKNOWN');self.assertEqual(r['results'][0]['reason_a'],'SKU_NOT_FOUND')
 def test_match_empty_store(self):
  r=d.match(d.Store([]),matchreq(self.a,self.b));self.assertFalse(r['reference_available']);self.assertEqual(r['results'][0]['status'],'INSUFFICIENT');self.assertTrue(all(g['status']=='UNKNOWN' for g in r['results'][0]['manual_gates']))
 def test_screen_empty_store(self):
  r=d.screen(d.Store([]),req(self.a,VFD));self.assertEqual(r['reason'],'NO_CANDIDATES_IN_CONTEXT');self.assertEqual(r['results'],[])
if __name__=='__main__':unittest.main(verbosity=2)
