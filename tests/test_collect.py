import unittest, json, sys, socket, ssl, urllib.error, tempfile, os
from unittest.mock import Mock, patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import collect as c
S={'id':'X1','name':'안성','alias':'안성','direction':'서울','review':'','mappingApproved':False}
OP={'chrstn_mno':'X1','chrstn_nm':'H안성휴게소(서울방향)','ntsl_pc':'11290','road_nm_addr':'주소'}
RT={'chrstn_mno':'X1','chrstn_nm':'H안성휴게소(서울방향)','oper_sttus_cd':30,'pos_sttus_cd':0,'cnf_sttus_cd':1,'oper_sttus_nm':'운영중','pos_sttus_nm':'영업중','tt_pressr':0,'wait_vhcle_alge':0,'last_mdfcn_dt':'20261220103000'}
TS='2026-12-20T10:30:00+09:00'
class TestCollector(unittest.TestCase):
 def test_parser(self):
  for body in ([OP],{'items':{'item':[OP]}},{'items':[OP]},{'item':OP}):
   self.assertEqual(c.fields({'response':{'header':{'resultCode':'00'},'body':body}})['X1'],OP)
 def test_errors(self):
  for payload in ({},{'body':[]},{'header':{'resultCode':'30'},'body':[OP]},{'body':[OP,OP]},{'body':{'totalCount':2,'items':[OP]}}):
   with self.assertRaises(ValueError): c.fields(payload)
 def test_valid_zeroes(self):
  r=c.merge([S],{'X1':OP},{'X1':RT},{},True,True,TS)[0]
  self.assertEqual((r['price'],r['status'],r['pressure'],r['waiting']),(11290,'영업중',0,0))
  self.assertTrue(r['officialMatch'])
 def test_wrong_direction(self):
  r=c.merge([S],{'X1':{**OP,'chrstn_nm':'안성휴게소(부산방향)'}},{'X1':RT},{},True,True,TS)[0]
  self.assertIsNone(r['price']); self.assertIsNone(r['status'])
 def test_manual_review(self):
  r=c.merge([{**S,'review':'검증'}],{'X1':OP},{'X1':RT},{},True,True,TS)[0]
  self.assertFalse(r['officialMatch']); self.assertIsNone(r['pressure'])
 def test_missing_vs_failure(self):
  prev=c.merge([S],{'X1':OP},{'X1':RT},{},True,True,TS)
  missing=c.merge([S],{}, {},{'rows':prev},True,True,TS)[0]
  failed=c.merge([S],{}, {},{'rows':prev},False,False,TS)[0]
  self.assertIsNone(missing['price']); self.assertEqual(failed['price'],11290)
 def test_zero_and_missing(self):
  self.assertEqual(c.number('0'),0)
  for v in ('-',None,'∞','nan',-1): self.assertIsNone(c.number(v))
 def test_official_codes(self):
  for code,expected in [(0,'영업중'),(1,'영업중지'),(2,'설비점검'),(3,'T/T교체'),(9,'기타고장'),(7,None)]:
   self.assertEqual(c.status({**RT,'pos_sttus_cd':code}),expected)
  self.assertEqual(c.status({**RT,'oper_sttus_cd':10}),'영업정지')
  self.assertEqual(c.status({**RT,'oper_sttus_cd':20}),'영업마감')
  self.assertIsNone(c.status({**RT,'oper_sttus_cd':99}))
  for code,expected in [(0,'정보없음'),(1,'여유'),(2,'보통'),(3,'혼잡'),(9,None)]:
   self.assertEqual(c.congestion({**RT,'cnf_sttus_cd':code}),expected)
  r=c.merge([S],{'X1':OP},{'X1':RT},{},True,True,TS)[0]
  self.assertEqual((r['operCode'],r['posCode'],r['congestionCode'],r['congestion']),('30','0','1','여유'))
 def test_candidate_master(self):
  m=c.read('stations.json')['stations']
  self.assertEqual(len(m),39);self.assertEqual(len(set(s['id'] for s in m)),39)
  self.assertTrue(all(not s['mappingApproved'] for s in m))
  self.assertAlmostEqual(sum(s['baselinePrice'] for s in m)/39,10419.23077,places=4)
class TestResilience(unittest.TestCase):
 def test_retry_and_safe_logs(self):
  request=Mock(side_effect=[urllib.error.URLError(TimeoutError('secret-marker')),urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN,'secret-marker')),{'X1':OP}])
  sleep=Mock()
  with patch('builtins.print') as log:
   rows,d=c.collect_endpoint('operation','secret-marker',request,sleep)
  self.assertEqual(rows,{'X1':OP});self.assertTrue(d['ok'])
  self.assertEqual([a['result'] for a in d['attempts']],['timeout','dns','ok'])
  self.assertEqual([x.args[0] for x in sleep.call_args_list],[3,10])
  self.assertNotIn('secret-marker',repr(d)+repr(log.call_args_list))
 def test_no_retry_on_permanent_errors(self):
  for exc,code in [(urllib.error.HTTPError('https://secret-marker',403,'secret-marker',None,None),'HTTP_403'),(urllib.error.HTTPError('https://secret-marker',429,'limit',None,None),'HTTP_429'),(ValueError('secret-marker'),'invalid_response'),(urllib.error.URLError(ssl.SSLError('secret-marker')),'tls')]:
   request=Mock(side_effect=exc);sleep=Mock()
   rows,d=c.collect_endpoint('operation','secret-marker',request,sleep)
   self.assertIsNone(rows);self.assertFalse(d['ok']);self.assertEqual(request.call_count,1);sleep.assert_not_called()
   self.assertEqual(d['attempts'][0]['result'],code);self.assertNotIn('secret-marker',str(d))
 def test_retry_exhausted(self):
  request=Mock(side_effect=urllib.error.URLError(TimeoutError()))
  rows,d=c.collect_endpoint('realtime','key',request,Mock())
  self.assertIsNone(rows);self.assertEqual(len(d['attempts']),3);self.assertFalse(d['ok'])
 def test_real_price_history_first_valid_only(self):
  rows=[{'price':11290,'priceAt':TS},{'price':9999,'priceAt':'2026-12-19T12:00:00+09:00'}]
  current={'operationOk':True,'nationalPriceCount':1,'nationalAverage':11290}
  h=c.update_history([],rows,current,TS,'realtime')
  self.assertEqual(h[0]['candidateCount'],1);self.assertEqual(h[0]['candidateAverage'],11290)
  self.assertEqual(c.update_history(h,rows,current,TS,'full'),h)
  self.assertEqual(c.update_history([],rows,{**current,'operationOk':False},TS,'realtime'),[])
 def test_full_partial_failed_and_missing_key(self):
  with tempfile.TemporaryDirectory() as tmp, patch.object(c,'ROOT',Path(tmp)), patch.object(c,'now',return_value=TS), patch.object(sys,'argv',['collect.py','--mode','realtime']):
   c.write('stations.json',{'stations':[S]});c.write('latest.json',{'version':'1.0','rows':[]});c.write('history.json',[])
   def result(value):
    return value,{'ok':value is not None,'attempts':[{'result':'ok' if value else 'timeout'}],'elapsedMs':0}
   with patch.dict(os.environ,{'H2_SERVICE_KEY':'test-only'}), patch.object(c,'collect_endpoint',side_effect=[result({'X1':OP}),result({'X1':RT}),result({'X1':OP}),result(None),result(None),result(None)]):
    self.assertEqual(c.main(),0)
    self.assertEqual(c.read('latest.json')['consecutiveFailures'],0)
    self.assertEqual(c.main(),1)
    partial=c.read('latest.json');self.assertEqual(partial['state'],'partial');self.assertEqual(partial['consecutiveFailures'],1);self.assertFalse(partial['realtimeOk'])
    self.assertEqual(c.main(),1)
    failed=c.read('latest.json');self.assertEqual(failed['state'],'failed');self.assertEqual(failed['rows'][0]['price'],11290);self.assertEqual(failed['consecutiveFailures'],2);self.assertEqual(failed['lastCompleteAt'],TS)
    self.assertEqual(len(c.read('history.json')),1)
   with patch.dict(os.environ,{'H2_SERVICE_KEY':''}), patch.object(c,'collect_endpoint') as request:
    self.assertEqual(c.main(),2);request.assert_not_called()
    self.assertEqual(c.read('latest.json')['state'],'missing_key')
if __name__=='__main__': unittest.main()
