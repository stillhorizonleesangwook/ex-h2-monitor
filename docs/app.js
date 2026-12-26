'use strict';
const $=id=>document.getElementById(id), fmt=x=>x==null?'—':Number(x).toLocaleString('ko-KR'), avg=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null;
const operNames={'10':'영업정지','20':'영업마감','30':'운영중'},posNames={'0':'영업중','1':'영업중지','2':'점검중','3':'T/T 교체중','9':'기타고장'};
const stateColors={'영업중':'#16835c','T/T교체':'#b65d17','설비점검':'#b43d49','영업마감':'#64748b','영업정지':'#8b3048','휴무':'#8a94a3','영업중지':'#a7404b','기타고장':'#bd7031','미확인':'#9ba9bb'};
let master=[],snapshot={},history=[],items=[],filtered=[],fetchError='',busy=false;
const fresh=(v,minutes)=>{const d=Date.parse(v);let delta=Date.now()-d;return Number.isFinite(d)&&delta>=-300000&&delta<=minutes*60000};
const ageMinutes=v=>{let d=Date.parse(v);return Number.isFinite(d)?Math.max(0,Math.floor((Date.now()-d)/60000)):null};
const time=v=>v&&Number.isFinite(Date.parse(v))?new Date(v).toLocaleString('ko-KR',{timeZone:'Asia/Seoul',hour12:false}):'미확인';
function e(tag,text,cls){let n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function append(parent,...nodes){parent.append(...nodes)}
function clear(id){let n=$(id);n.replaceChildren();return n}
function card(parent,label,value,detail,cls=''){let n=e('article',undefined,'card');append(n,e('label',label),e('b',value,cls),e('small',detail));parent.append(n)}
function pair(parent,label,value){let n=e('div');append(n,e('label',label),e('b',value));parent.append(n)}
function actual(){return items.filter(r=>r.live)}
function priceItems(){return items.filter(r=>r.priceFresh)}
function pill(status){let p=e('span',status,'pill');p.style.color=stateColors[status]||stateColors['미확인'];p.style.background=p.style.color+'18';return p}
function tab(id){document.querySelectorAll('.tab').forEach(x=>x.hidden=x.id!==id);document.querySelectorAll('nav button').forEach(x=>{x.classList.toggle('active',x.dataset.tab===id);x.setAttribute('aria-current',x.dataset.tab===id?'page':'false')});}
document.querySelectorAll('[data-tab]').forEach(x=>x.onclick=()=>tab(x.dataset.tab));
function combine(){
 let m=new Map((snapshot.rows||[]).map(r=>[r.id,r]));
 items=master.map(s=>{let r=m.get(s.id)||{};let live=!fetchError&&r.officialMatch===true&&snapshot.realtimeOk===true&&['ok','partial'].includes(snapshot.state)&&fresh(r.statusAt,30)&&fresh(r.sourceAt,30)&&fresh(snapshot.realtimeAt,30);
 let priceFresh=!fetchError&&r.opMatch===true&&snapshot.operationOk===true&&['ok','partial'].includes(snapshot.state)&&fresh(r.priceAt,1500)&&Number.isFinite(r.price);
 return {...s,...r,id:s.id,live,priceFresh,displayStatus:live&&snapshot.codebookVersion==='2024-08-22'&&Object.hasOwn(stateColors,r.status)?r.status:'미확인',displayPrice:priceFresh?r.price:null,displayPressure:live&&Number.isFinite(r.pressure)?r.pressure:null,displayWaiting:live&&Number.isFinite(r.waiting)?r.waiting:null,displayOper:live&&snapshot.codebookVersion==='2024-08-22'?(operNames[r.operCode]||'미확인'):'미확인',displayPos:live&&snapshot.codebookVersion==='2024-08-22'?(posNames[r.posCode]||'미확인'):'미확인',displayCongestion:live&&snapshot.codebookVersion==='2024-08-22'&&['여유','보통','혼잡'].includes(r.congestion)?r.congestion:'미확인'}});
}
function showNotice(){
 const messages={unverified:'공식 API 검증 대기',missing_key:'인증키 미등록 · 공식 API 미확인',failed:'API 수집 실패 · 현재 상태 미확인',partial:'일부 API 수집 실패',ok:'공식 API 수집 기록 확인'};
 let n=clear('notice');n.className='notice';let known=items.filter(x=>x.displayStatus!=='미확인').length;if(snapshot.state==='ok'&&known&&!fetchError)n.classList.add('ok');
 let delayed=!!snapshot.attemptAt&&!fresh(snapshot.attemptAt,30);
 append(n,e('strong',fetchError||(snapshot.state==='ok'&&delayed?'수집 갱신 지연 · 실시간 값 미확인':messages[snapshot.state])||'공식 API 검증 대기'),e('span','관리대상 후보 '+master.length+'개소 · 최근 검증된 실시간 값 '+known+'개소 · 마지막 상태 수집 '+time(snapshot.realtimeAt)+' · 그 외 미확인'));
}
function render(){
 combine();showNotice();let p=priceItems(),a=actual(),n=items.length,k=clear('kpis'),count=s=>items.filter(x=>x.displayStatus===s).length,known=n-count('미확인');
 card(k,'관리대상 후보',fmt(n)+'개소','2026.07.31. 기준');
 card(k,'API ID 일치',fmt(items.filter(x=>x.officialMatch).length)+'개소','공사 내부대장 승인과 별개');
 card(k,'영업 중',known?fmt(count('영업중'))+'개소':'—','최근 30분 내 원천 확인','green');
 card(k,'운영 상태 미확인',fmt(count('미확인'))+'개소','미수집·지연·미매칭 포함','warn');
 card(k,'평균 판매가격',p.length?fmt(Math.round(avg(p.map(x=>x.displayPrice))))+'원':'—','공식 수집 '+p.length+'/'+n+'개소');
 card(k,'압력 단위 검증','미확인','원시값 '+a.filter(x=>x.displayPressure!=null).length+'개소','warn');
 card(k,'대기차량',a.some(x=>x.displayWaiting!=null)?fmt(a.reduce((s,x)=>s+(x.displayWaiting??0),0))+'대':'—','대기값 확인 '+a.filter(x=>x.displayWaiting!=null).length+'개소');
 card(k,'관리대상 승인',fmt(items.filter(x=>x.mappingApproved).length)+'개소','내부 대장 승인 기준');
 let bar=clear('statebar'),legend=clear('legend');for(let [s,c] of Object.entries(stateColors)){let v=count(s),seg=e('span');seg.style.width=(n?v/n*100:0)+'%';seg.style.background=c;bar.append(seg);let r=e('div'),d=e('span',undefined,'dot');d.style.background=c;append(r,d,e('span',s),e('b',fmt(v)));legend.append(r)}
 let supply=clear('supply');pair(supply,'압력 원시값 수신',fmt(a.filter(x=>x.displayPressure!=null).length)+'개소');pair(supply,'압력 단위·환산','검증 대기');pair(supply,'공급량 판단','미확인');for(let s of ['여유','보통','혼잡','미확인'])pair(supply,'혼잡도 '+s,fmt(items.filter(x=>x.displayCongestion===s).length)+'개소');for(let pos of ['영업중지','점검중','T/T 교체중','기타고장'])pair(supply,'POS '+pos,a.some(x=>x.displayPos!=='미확인')?fmt(a.filter(x=>x.displayPos===pos).length)+'개소':'미확인');
 let routes=clear('routes'),g=new Map;for(let x of items)g.set(x.route,(g.get(x.route)||0)+1);for(let [r,c] of [...g].sort((a,b)=>b[1]-a[1])){let d=e('div',undefined,'row'),b=e('div',undefined,'bar'),i=e('i');i.style.width=c/Math.max(...g.values())*100+'%';append(d,e('small',r),e('strong',c+'개소'));b.append(i);append(routes,d,b)}
 let alerts=clear('alerts'),issues=items.filter(x=>x.live&&(['T/T교체','설비점검','영업정지','영업중지','기타고장'].includes(x.displayStatus)||['영업중지','점검중','T/T 교체중','기타고장'].includes(x.displayPos)));if(!issues.length)alerts.append(e('p',known?'확인된 이상 표시 없음(미확인 시설 제외)':'공식 운영값 미확인. 이상 없음으로 판단하지 마세요.','muted'));for(let r of issues)alerts.append(e('div',r.name+'('+r.direction+') · '+r.displayStatus+' / POS '+r.displayPos,'alert'));for(let r of items.filter(x=>x.review&&!x.mappingApproved))alerts.append(e('div',r.name+'('+r.direction+') · '+r.review,'alert'));
 renderTable();renderPrices();renderReport();renderSystem();
}
function renderTable(){let q=$('query').value.toLowerCase(),route=$('route').value,status=$('status').value;
 filtered=items.filter(r=>[r.name,r.route,r.direction,r.id].join(' ').toLowerCase().includes(q)&&(!route||route===r.route)&&(!status||status===r.displayStatus));$('result').textContent=filtered.length+'개소';let t=clear('rows');
 for(let r of filtered){let tr=e('tr'),name=e('td');append(name,e('strong',r.name+'('+r.direction+')'),e('div',r.route,'muted'));tr.append(name);let st=e('td');st.append(pill(r.displayStatus));if(r.live&&snapshot.codebookVersion==='2024-08-22')st.append(e('div','운영 '+r.displayOper+' ('+(r.operCode??'—')+') / POS '+r.displayPos+' ('+(r.posCode??'—')+')','muted'));tr.append(st);for(let v of [fmt(r.displayPrice),fmt(r.displayPressure),fmt(r.displayWaiting),r.displayCongestion+(r.live&&r.congestionCode!=null?' ('+r.congestionCode+')':''),fmt(r.baselinePrice),r.id,r.mappingApproved?'공사 승인':r.officialMatch?'API 일치·공사 미승인':r.review?'우선 검증':'미확인',r.live?time(r.sourceAt):'미확인'])tr.append(e('td',v));t.append(tr)}
 if(!filtered.length){let tr=e('tr'),td=e('td','검색 결과 없음');td.colSpan=10;tr.append(td);t.append(tr)}
}
function renderPrices(){let p=priceItems(),k=clear('pricecards'),base=avg(master.map(r=>r.baselinePrice)),nat=fresh(snapshot.operationAt,1500)&&snapshot.operationOk===true&&!fetchError?snapshot.nationalAverage:null;card(k,'고속도로 후보 평균',p.length?fmt(Math.round(avg(p.map(x=>x.displayPrice)))):'—',p.length+'개소 단순평균');card(k,'전국 수집 평균',nat==null?'—':fmt(Math.round(nat)),'공식 가격값 '+(snapshot.nationalPriceCount||'—')+'개소');card(k,'7월 기준 평균',base==null?'—':fmt(Math.round(base)),'39개소 과거 자료');card(k,'전국 평균 대비',p.length&&nat!=null?fmt(Math.round(avg(p.map(x=>x.displayPrice))-nat))+'원':'—','같은 수집 시점 기준 참고');
 let chart=clear('chart'),h=history.filter(x=>Number.isFinite(x.candidateAverage));if(!h.length)chart.append(e('p','가격 이력은 첫 정상 수집 후 표시됩니다.','muted'));else{let vals=h.slice(-30),max=Math.max(...vals.map(x=>x.candidateAverage)),min=Math.min(...vals.map(x=>x.candidateAverage));for(let x of vals){let r=e('div',undefined,'row'),b=e('div',undefined,'bar'),i=e('i');i.style.width=(x.candidateAverage/(max||1)*100)+'%';b.append(i);append(r,e('small',x.date+' · '+x.candidateCount+'개소'+(x.collectionMode==='historical_recovery'?' · 당시 정상 기록 복원':'')),e('strong',fmt(Math.round(x.candidateAverage))+'원'));append(chart,r,b)}}
 let t=clear('priceRows');for(let r of items){let tr=e('tr');for(let v of [r.name+'('+r.direction+')',fmt(r.baselinePrice),fmt(r.displayPrice),r.displayPrice!=null?fmt(r.displayPrice-r.baselinePrice):'—'])tr.append(e('td',v));t.append(tr)}}
function renderReport(){let t=clear('reportBody'),a=actual(),p=priceItems(),known=a.filter(x=>x.displayStatus!=='미확인');append(t,e('h3','1. 수집 및 검증 개요'),e('p','보고 기준: '+time(snapshot.attemptAt)+' · 후보 '+items.length+'개소 · 상태 확인 '+known.length+'개소'),e('h3','2. 운영 현황'),e('p',known.length?'영업중 '+a.filter(x=>x.displayStatus==='영업중').length+'개소 · 교체/점검 '+a.filter(x=>['T/T교체','설비점검'].includes(x.displayStatus)).length+'개소':'운영현황 미확인'),e('h3','3. 가격 및 공급'),e('p',p.length?'가격 확인 '+p.length+'개소, 평균 '+fmt(Math.round(avg(p.map(x=>x.displayPrice))))+'원/kg':'공식 판매가격 미확인'),e('p','압력은 원시값이며 단위·환산 검증 전입니다. 대기차량은 종합상황판 참조.'),e('h3','4. 확인사항'),e('p','미승인 관리대상 '+items.filter(x=>!x.mappingApproved).length+'개소 · 상태 미확인 '+items.filter(x=>x.displayStatus==='미확인').length+'개소 · '+(snapshot.errors||[]).join(' / ')));}
function renderSystem(){let t=clear('systemDetails');let age=ageMinutes(snapshot.attemptAt);let realtimeAge=ageMinutes(snapshot.realtimeAt);
 pair(t,'수집 프로그램',snapshot.collectorVersion?'v'+snapshot.collectorVersion:'이전 버전 기록');
 pair(t,'웹페이지 표시',fetchError?'데이터 로딩 실패':'페이지 로딩됨 · 최신 배포 결과는 Actions 확인');
 pair(t,'최근 시도 경과',age==null?'미확인':fmt(age)+'분'+(age>30?' · 갱신 지연':''));
 pair(t,'실시간 수집 경과',realtimeAge==null?'미확인':fmt(realtimeAge)+'분'+(realtimeAge>30?' · 유효기간 초과':''));
 pair(t,'연속 수집 장애',Number.isInteger(snapshot.consecutiveFailures)?fmt(snapshot.consecutiveFailures)+'회':'기록 없음');
 pair(t,'최근 두 API 정상 수집',time(snapshot.lastCompleteAt||(snapshot.state==='ok'?snapshot.attemptAt:null)));
 for(let [kind,label] of [['operation','운영정보'],['realtime','실시간정보']]){let d=snapshot.diagnostics?.[kind];pair(t,label+' 호출 진단',d?((d.ok?'성공':'실패')+' · '+d.attempts.length+'회 시도 · '+(d.elapsedMs/1000).toFixed(1)+'초 · '+d.attempts.map(a=>a.result).join(' → ')):'기록 없음');}
for(let [k,v] of [['수집 상태',snapshot.state||'미확인'],['최근 시도',time(snapshot.attemptAt)],['운영정보 수집',time(snapshot.operationAt)],['실시간정보 수집',time(snapshot.realtimeAt)],['전국 운영정보 건수',fmt(snapshot.operationCount)],['전국 실시간정보 건수',fmt(snapshot.realtimeCount)],['실시간 코드표',snapshot.codebookVersion||'적용 전'],['압력 단위','미확인 · 원시값'] ,['API 오류',(snapshot.errors||[]).join(' / ')||'확인된 오류 기록 없음'],['데이터 기준','2026.07.31. 관리대상 후보']])pair(t,k,v)}
function csv(name,headers,rows){let esc=v=>'"'+String(v??'').replace(/^\s*[=+@-]/,"'$&").replaceAll('"','""')+'"';let a=e('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+[headers,...rows].map(r=>r.map(esc).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
$('csv').onclick=()=>csv('ex-h2-monitor.csv',['노선','충전소','방향','ID후보','상태','공식가격','압력 원시값(단위 미확인)','대기','혼잡상태','운영코드','POS코드','혼잡코드','7월기준가','공사승인','API일치','원천시각'],filtered.map(r=>[r.route,r.name,r.direction,r.id,r.displayStatus,r.displayPrice,r.displayPressure,r.displayWaiting,r.displayCongestion,r.live?r.operCode:null,r.live?r.posCode:null,r.live?r.congestionCode:null,r.baselinePrice,r.mappingApproved,r.officialMatch,r.sourceAt]));
$('mapping').onclick=()=>csv('ex-h2-mapping-review.csv',['노선','충전소','방향','ID후보','공사승인','API명','API일치','확인사항'],items.map(r=>[r.route,r.name,r.direction,r.id,r.mappingApproved,r.apiName,r.officialMatch,r.review]));
$('print').onclick=()=>window.print();for(let id of ['query','route','status'])$(id).addEventListener(id==='query'?'input':'change',renderTable);
async function get(path){let r=await fetch('data/'+path,{cache:'no-store'});if(!r.ok)throw Error('HTTP');return r.json()}
async function refresh(){if(busy)return;busy=true;$('refresh').disabled=true;try{let [m,s,h]=await Promise.all([get('stations.json'),get('latest.json'),get('history.json')]);if(!Array.isArray(m.stations)||m.stations.length!==39||s.version!=='1.0'||!Array.isArray(s.rows)||!Array.isArray(h))throw Error('schema');master=m.stations;snapshot=s;history=h;let sel=$('route'),prev=sel.value;sel.replaceChildren(new Option('전체 노선',''));for(let r of new Set(master.map(x=>x.route)))sel.append(new Option(r,r));sel.value=prev;fetchError=''}catch{fetchError='데이터 파일 로딩 실패 · 실제 값 미확인';}finally{render();busy=false;$('refresh').disabled=false}}
$('refresh').onclick=refresh;refresh();setInterval(refresh,600000);setInterval(render,60000);
