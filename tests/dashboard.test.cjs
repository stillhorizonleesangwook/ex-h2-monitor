const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
class Element{
 constructor(tag='div',text=''){this.tagName=tag;this._text=text;this.children=[];this.style={};this.value='';this.dataset={};this.classList={add(){},toggle(){}};this.hidden=false}
 set textContent(t){this._text=String(t);this.children=[]}get textContent(){return this._text+this.children.map(c=>c.textContent).join('')}
 append(...e){this.children.push(...e)}replaceChildren(...e){this.children=e;this._text=''}setAttribute(){}addEventListener(){}
}
const html=fs.readFileSync('docs/index.html','utf8'), ids=new Map([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Element()]));
const scope={console,Date,Map,Set,Number,Object,Array,Math,JSON,Intl,document:{getElementById:id=>ids.get(id),createElement:tag=>new Element(tag),querySelectorAll:()=>[]},Option:class extends Element{constructor(t,v){super('option',t);this.value=v}},fetch:async url=>({ok:true,json:async()=>url==='data/latest.json'?{version:'1.0',state:'unverified',attemptAt:null,operationAt:null,realtimeAt:null,errors:[],rows:[],nationalAverage:null}:url==='data/history.json'?[]:JSON.parse(fs.readFileSync('docs/'+url,'utf8'))}),setInterval(){},setTimeout(){},window:{print(){}},Blob:class{},URL:{}};
vm.createContext(scope);vm.runInContext(fs.readFileSync('docs/app.js','utf8'),scope);
setImmediate(()=>{
 assert.match(ids.get('notice').textContent,/공식 API 검증 대기/);
 assert.match(ids.get('kpis').textContent,/39개소/);
 assert.equal(ids.get('rows').children.length,39);
 ids.get('route').value='경부선';vm.runInContext('renderTable()',scope);assert.equal(ids.get('rows').children.length,10);
 ids.get('query').value='안성';vm.runInContext('renderTable()',scope);assert.equal(ids.get('rows').children.length,2);
 assert.match(ids.get('chart').textContent,/첫 정상 수집/);
 assert.match(ids.get('systemDetails').textContent,/unverified/);
 console.log('Dashboard initial render, unknown state, route/search filter and empty history fixtures passed');
});
