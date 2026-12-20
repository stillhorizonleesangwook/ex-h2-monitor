import unittest, json, sys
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
if __name__=='__main__': unittest.main()
