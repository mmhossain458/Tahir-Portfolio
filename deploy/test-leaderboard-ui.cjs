// Node-only mocked DOM/API checks; does not submit to production.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../site/leaderboard.html'),'utf8');
const code=html.match(/<script>([\s\S]*?)<\/script>/)[1];
class Element{
 constructor(tag){this.tag=tag;this.children=[];this.textContent='';this.value='';this.classList={toggle(){}};}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
}
const nodes=Object.fromEntries(['boards','game','who','account-link','personal','refresh'].map(k=>[k,new Element(k)]));nodes.game.value='all';
const allText=n=>[String(n.textContent),...n.children.flatMap(allText)];
const tick=()=>new Promise(r=>setImmediate(r));
let viewer=null,requested=[];
const response=(body,ok=true)=>({ok,json:async()=>body});
const ctx=vm.createContext({document:{getElementById:k=>nodes[k],createElement:t=>new Element(t),addEventListener(){}},window:{addEventListener(){}},location:{search:''},URLSearchParams,URL,Date,setInterval(){},fetch:async url=>{
 requested.push(url);
 if(url==='/api/me')return viewer?response(viewer):response({},false);
 const game=url.split('/').pop().split('?')[0];
 const scores=game==='mathnova'?[{player:'Pilot A',rank:1,score:12,you:viewer?.name==='Pilot A'},{player:'Pilot B',rank:2,score:8,you:viewer?.name==='Pilot B'}]:[];
 const own=scores.find(x=>x.you);const offset=Number(new URL('https://example.invalid'+url).searchParams.get('offset')||0);const list=game==='mathnova'?[...scores,...Array.from({length:53},(_,i)=>({player:'Extra '+i,rank:i+3,score:1,you:false}))]:scores;return response({scores:list.slice(offset,offset+50),next_offset:offset+50<list.length?offset+50:null,personal:own?{rank:own.rank,score:own.score}:null});
}});
(async()=>{vm.runInContext(code,ctx);await tick();assert.equal(nodes.boards.children.length,6);assert.equal(requested.filter(u=>u.includes('/api/leaderboard/')).length,6);assert(allText(nodes.boards).includes('Pilot A'));assert(allText(nodes.boards).includes('Pilot B'));assert.match(nodes.who.textContent,/Guest/);
 viewer={name:'Pilot B'};await vm.runInContext('refresh()',ctx);assert(allText(nodes.boards).includes('Pilot A'));assert(allText(nodes.boards).includes('Pilot B (you)'));assert(allText(nodes.boards).includes('Your rank #2 · Best 8'));
 viewer={name:'New player'};await vm.runInContext('refresh()',ctx);assert(allText(nodes.boards).includes('Pilot A'));assert(allText(nodes.boards).includes('Pilot B'));assert(!allText(nodes.boards).some(x=>x.includes('(you)')));
 nodes.game.value='mathnova';await vm.runInContext('refresh()',ctx);assert.equal(nodes.boards.children.length,1);assert(allText(nodes.boards).includes('Pilot A'));
 await vm.runInContext("offsets.mathnova=50;refresh()",ctx);assert(allText(nodes.boards).includes('Extra 52'));assert(!allText(nodes.boards).includes('Pilot A'));assert(allText(nodes.boards).includes('Players 51–55'));
 console.log('PASS: pagination beyond 50; default six boards, cross-account rows, personal rank, unranked account, guest visibility, project selection.');
})().catch(e=>{console.error(e);process.exitCode=1});
