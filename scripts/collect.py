"""Collect official Hying API snapshots. Never print URLs or secrets."""
import argparse, datetime as dt, json, os, re, sys, time, socket, ssl, http.client, errno, urllib.parse, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'docs'/'data'
KST=dt.timezone(dt.timedelta(hours=9))
ENDPOINTS={'operation':'https://apis.data.go.kr/B552532/h2nbiz_2/operationInfo','realtime':'https://apis.data.go.kr/B552532/h2nbiz_3/currentInfo'}
def now(): return dt.datetime.now(KST).isoformat(timespec='seconds')
def read(name): return json.loads((ROOT/name).read_text())
def write(name,obj):
 p=ROOT/name; t=p.with_suffix('.tmp'); t.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n'); t.replace(p)
def norm(s): return re.sub(r'[^가-힣a-z0-9]','',str(s).lower())
def fields(obj):
 """Find an unambiguous station list; reject error/empty/duplicate responses."""
 if not isinstance(obj,dict): raise ValueError('invalid envelope')
 response=obj.get('response',obj)
 if not isinstance(response,dict): raise ValueError('invalid response')
 header=response.get('header',{})
 if isinstance(header,dict):
  code=header.get('resultCode',header.get('result_code'))
  if code is not None and str(code) not in ('0','00','0000','NORMAL_SERVICE','200'): raise ValueError('API error code')
 body=response.get('body')
 if body is None: raise ValueError('missing body')
 def descend(x):
  if isinstance(x,list):
   if x and all(isinstance(r,dict) and 'chrstn_mno' in r for r in x): return x
   return None
  if isinstance(x,dict):
   if 'chrstn_mno' in x: return [x]
   for k in ('items','item','list','data','rows','result'):
    if k in x:
     y=descend(x[k])
     if y: return y
  return None
 rows=descend(body)
 if not rows: raise ValueError('no station records')
 ids=[str(r['chrstn_mno']).strip() for r in rows]
 if not all(ids) or len(set(ids))!=len(ids): raise ValueError('invalid or duplicate IDs')
 # Reject explicit partial/paginated responses; this endpoint is documented as a list.
 if isinstance(body,dict) and body.get('totalCount') is not None and int(body['totalCount'])!=len(rows): raise ValueError('partial response')
 return {i:r for i,r in zip(ids,rows)}
COLLECTOR_VERSION='1.1'
TIMEOUT=30
RETRY_DELAYS=(3,10)

def fetch(kind,key):
 url=ENDPOINTS[kind]+'?'+urllib.parse.urlencode({'serviceKey':key})
 with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'EX-H2-Monitor/1.1'}),timeout=TIMEOUT) as res:
  return fields(json.loads(res.read()))
def classify_error(exc):
 """Return a fixed safe code and retry decision; never include exception text or request URL."""
 if isinstance(exc,urllib.error.HTTPError):
  code=exc.code
  return 'HTTP_'+str(code), code in (408,500,502,503,504)
 reason=exc.reason if isinstance(exc,urllib.error.URLError) else exc
 if isinstance(reason,(TimeoutError,socket.timeout)): return 'timeout',True
 if isinstance(reason,socket.gaierror): return 'dns',reason.errno==socket.EAI_AGAIN
 if isinstance(reason,ssl.SSLError): return 'tls',False
 if isinstance(reason,(ConnectionError,http.client.RemoteDisconnected,http.client.IncompleteRead)): return 'connection',True
 if isinstance(reason,OSError) and reason.errno in (errno.ETIMEDOUT,errno.ECONNRESET,errno.ECONNREFUSED,errno.ENETUNREACH,errno.EHOSTUNREACH,errno.EPIPE): return 'network',True
 if isinstance(exc,urllib.error.URLError): return 'url_error',True
 if isinstance(exc,(ValueError,TypeError)): return 'invalid_response',False
 return 'unexpected_error',False

def collect_endpoint(kind,key,request=fetch,sleep=time.sleep,clock=time.monotonic):
 attempts=[]; started=clock()
 for i in range(len(RETRY_DELAYS)+1):
  begin=clock()
  try:
   rows=request(kind,key)
   attempts.append({'attempt':i+1,'result':'ok','durationMs':round((clock()-begin)*1000)})
   result={'ok':True,'attempts':attempts,'elapsedMs':round((clock()-started)*1000),'rows':len(rows)}
   print(f'{kind}: success after {i+1} attempt(s), {len(rows)} rows, {result["elapsedMs"]} ms')
   return rows,result
  except Exception as exc:
   code,retry=classify_error(exc)
   attempts.append({'attempt':i+1,'result':code,'durationMs':round((clock()-begin)*1000)})
   print(f'{kind}: attempt {i+1} failed ({code}), {attempts[-1]["durationMs"]} ms')
   if not retry or i==len(RETRY_DELAYS): break
   sleep(RETRY_DELAYS[i])
 return None,{'ok':False,'attempts':attempts,'elapsedMs':round((clock()-started)*1000),'rows':0}

def update_history(hist,rows,current,ts,mode):
 """Keep one real first valid price observation per KST day; no carried-over values."""
 if not current.get('operationOk') or not current.get('nationalPriceCount'): return hist
 day=ts[:10]
 if any(r['date']==day and r.get('nationalCount',0)>0 for r in hist): return hist
 ps=[r['price'] for r in rows if r.get('priceAt')==ts and r.get('price') is not None]
 hist=[r for r in hist if r['date']!=day]
 hist.append({'date':day,'collectedAt':ts,'candidateAverage':round(sum(ps)/len(ps),2) if ps else None,'candidateCount':len(ps),'nationalAverage':current['nationalAverage'],'nationalCount':current['nationalPriceCount'],'collectionMode':mode})
 return sorted(hist,key=lambda r:r['date'])[-366:]

def number(v, minimum=0, maximum=None):
 if v is None or isinstance(v,bool): return None
 try:
  n=float(str(v).replace(',','').strip())
  if not (n>=minimum) or (maximum is not None and n>maximum) or n==float('inf'): return None
  return int(n) if n.is_integer() else n
 except (ValueError,TypeError,OverflowError): return None
def timestamp(v):
 try:
  s=str(v).strip()
  if re.fullmatch(r'\d{14}',s): return dt.datetime.strptime(s,'%Y%m%d%H%M%S').replace(tzinfo=KST).isoformat()
  d=dt.datetime.fromisoformat(s)
  return d.isoformat() if d.tzinfo else None
 except (TypeError,ValueError): return None
def matched(s,r):
 if not r or not isinstance(r.get('chrstn_nm'),str): return False
 n=norm(r['chrstn_nm'])
 if norm(s['alias']) not in n: return False
 # Ambiguous candidates require human approval before using any measurements.
 if s['review'] and not s['mappingApproved']: return False
 if s['direction']=='양방향': return True
 return norm(s['direction']) in n or s['mappingApproved']
# Official K-Petro realtime codebook v1.0 (2024-08-22).
CODEBOOK_VERSION='2024-08-22'
OPER_CODES={'10':'영업정지','20':'영업마감','30':'운영중'}
POS_CODES={'0':'영업중','1':'영업중지','2':'설비점검','3':'T/T교체','9':'기타고장'}
CONGESTION_CODES={'0':'정보없음','1':'여유','2':'보통','3':'혼잡'}
def code(r,key):
 v=r.get(key)
 return str(v).strip() if v is not None and not isinstance(v,bool) and str(v).strip() else None
def decode(r,key,names,lookup):
 v=code(r,key)
 if v is not None: return lookup.get(v)
 return names.get(str(r.get(key.replace('_cd','_nm')) or '').strip())
def status(r):
 o=decode(r,'oper_sttus_cd',{'영업정지':'영업정지','영업중지':'영업정지','영업마감':'영업마감','운영중':'운영중'},OPER_CODES)
 p=decode(r,'pos_sttus_cd',{'영업중':'영업중','영업중지':'영업중지','점검중':'설비점검','설비점검':'설비점검','T/T 교체중':'T/T교체','T/T교체':'T/T교체','T/T교체중':'T/T교체','기타고장':'기타고장'},POS_CODES)
 if o in ('영업정지','영업마감'): return o
 return p if o=='운영중' else None
def congestion(r):
 return decode(r,'cnf_sttus_cd',{x:x for x in CONGESTION_CODES.values()},CONGESTION_CODES)
def merge(stations,operation,realtime,previous,op_ok,rt_ok,ts):
 old={r['id']:r for r in previous.get('rows',[])}
 out=[]
 for s in stations:
  i=s['id']; prev=old.get(i,{})
  op=operation.get(i); rt=realtime.get(i)
  om=matched(s,op) if op_ok else False; rm=matched(s,rt) if rt_ok else False
  # Successful list missing a candidate invalidates old fields; failed request keeps last valid values only as reference.
  row={'id':i,'apiName':op.get('chrstn_nm') if op else (prev.get('apiName') if not op_ok else None),'opMatch':om if op_ok else prev.get('opMatch',False),'rtMatch':rm if rt_ok else prev.get('rtMatch',False),'officialMatch':False,'price':None,'status':None,'pressure':None,'waiting':None,'congestion':None,'operCode':None,'posCode':None,'congestionCode':None,'address':None,'priceAt':None,'statusAt':None,'sourceAt':None}
  if om:
   row.update(price=number(op.get('ntsl_pc'),1),address=op.get('road_nm_addr') or op.get('lotno_addr'),priceAt=ts)
  elif not op_ok:
   for k in ('price','address','priceAt'): row[k]=prev.get(k)
  if rm and (om or (not op_ok and prev.get('opMatch'))):
   stamp=timestamp(rt.get('last_mdfcn_dt'))
   row.update(status=status(rt),pressure=number(rt.get('tt_pressr')),waiting=number(rt.get('wait_vhcle_alge')),congestion=congestion(rt),operCode=code(rt,'oper_sttus_cd'),posCode=code(rt,'pos_sttus_cd'),congestionCode=code(rt,'cnf_sttus_cd'),statusAt=ts,sourceAt=stamp)
  elif not rt_ok and (om or (not op_ok and prev.get('opMatch'))):
   for k in ('status','pressure','waiting','congestion','operCode','posCode','congestionCode','statusAt','sourceAt'): row[k]=prev.get(k)
  row['officialMatch']=bool(row['opMatch'] and row['rtMatch'])
  out.append(row)
 return out
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['full','realtime'],default='full');args=ap.parse_args()
 old=read('latest.json'); stations=read('stations.json')['stations']; ts=now()
 key=os.environ.get('H2_SERVICE_KEY','').strip()
 if not key:
  if old.get('state')=='ok': old['lastCompleteAt']=old.get('attemptAt')
  old.update(collectorVersion=COLLECTOR_VERSION,state='missing_key',attemptAt=ts,operationOk=False,realtimeOk=False,operationCount=None,realtimeCount=None,diagnostics={},consecutiveFailures=old.get('consecutiveFailures',0)+1,errors=['H2_SERVICE_KEY 미등록']);write('latest.json',old);return 2
 # Always collect both lists for consistent candidate validation and price freshness.
 errors=[]; data={}; diagnostics={}
 for kind in ENDPOINTS:
  data[kind],diagnostics[kind]=collect_endpoint(kind,key)
  if data[kind] is None: errors.append(kind+': '+diagnostics[kind]['attempts'][-1]['result'])
 op=data['operation'];rt=data['realtime'];rows=merge(stations,op or {},rt or {},old,op is not None,rt is not None,ts)
 prices=[number(r.get('ntsl_pc'),1) for r in (op or {}).values()];prices=[p for p in prices if p is not None]
 current={'version':'1.0','collectorVersion':COLLECTOR_VERSION,'codebookVersion':CODEBOOK_VERSION,'state':'ok' if not errors else 'partial' if op or rt else 'failed','attemptAt':ts,'operationAt':ts if op else old.get('operationAt'),'realtimeAt':ts if rt else old.get('realtimeAt'),'errors':errors,'diagnostics':diagnostics,'consecutiveFailures':old.get('consecutiveFailures',0)+1 if errors else 0,'lastCompleteAt':old.get('lastCompleteAt') or (old.get('attemptAt') if old.get('state')=='ok' else None) if errors else ts,'operationOk':op is not None,'realtimeOk':rt is not None,'rows':rows,'nationalAverage':round(sum(prices)/len(prices),2) if prices else (None if op is not None else old.get('nationalAverage')),'nationalPriceCount':len(prices) if op is not None else old.get('nationalPriceCount'),'operationCount':len(op) if op else None,'realtimeCount':len(rt) if rt else None}
 hist=read('history.json')
 corrected=update_history(hist,rows,current,ts,args.mode)
 if corrected!=hist: write('history.json',corrected)
 write('latest.json',current)
 print('operation rows:',len(op or {}),'realtime rows:',len(rt or {}),'errors:',len(errors))
 return 1 if errors else 0
if __name__=='__main__':
 try: sys.exit(main())
 except Exception:
  print('Collector internal error; snapshot not safe to deploy.',file=sys.stderr)
  sys.exit(3)
