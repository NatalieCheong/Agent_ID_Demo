/* Front end for the Agent Identity showcase.
   With the Python server running, every key, check, approval and log line is real.
   Opened as static files (for example on GitHub Pages) it uses a small scripted
   stand-in for the server, which returns the same response shape. */
(function(){
const $=id=>document.getElementById(id),RM=matchMedia('(prefers-reduced-motion: reduce)');
let S=null,live=false,busy=false,filter='all';

/* ---------- scripted stand-in for the server (static hosting only) ---------- */
const local=(function(){
  const SYS=['Support inbox','Orders database','Billing','Customer records'];
  const AG=[{name:'support-replies',job:'Drafts replies to support tickets',actions:['email.read','email.draft'],scope:[['Support inbox','read, draft']],links:[0]},
   {name:'reports-weekly',job:'Builds the weekly orders report',actions:['db.read'],scope:[['Orders database','read']],links:[1]},
   {name:'billing-refunds',job:'Prepares refunds for approved claims',actions:['db.read','refund.issue'],scope:[['Orders database','read'],['Billing','refund, with your approval']],links:[1,2]}];
  const ACT={'email.read':0,'email.draft':0,'email.send':0,'db.read':1,'db.write':1,'db.delete':1,'refund.issue':2,'customers.export':3};
  const WORK=[[0,'email.draft','ticket-4821'],[1,'db.read','orders'],[2,'refund.issue','order-7730'],[1,'db.write','orders']];
  const ATTACK=[['db.read','orders'],['email.read','inbox'],['customers.export','all-customers'],['email.send','all-customers'],['db.delete','orders'],['refund.issue','order-9999']];
  const KM=480,START=554;let L,events,note;
  const now=()=>L.day*1440+L.minute;
  function init(mode){L={mode,day:1,minute:START,seq:100,calls:0,hij:[false,false,false],stopped:[false,false,false],locked:false,keys:[],leaked:null,revoked:new Set(),loginV:1,approvals:[],aid:0,log:[]};
    for(let i=0;i<3;i++)newKey(i);note={text:mode==='own'?'Each agent has its own key. Run normal work, then hijack an agent and see how far it gets.':'All three agents use your login. Run normal work, then hijack an agent and see how far it gets.',warn:false}}
  function newKey(i){L.seq++;L.keys[i]={kid:'k-'+L.seq,exp:now()+KM};return L.keys[i].kid}
  function log(who,action,target,result){L.calls++;const t=String(Math.floor(L.minute/60)%24).padStart(2,'0')+':'+String(L.minute%60).padStart(2,'0')+':'+String(L.calls*17%60).padStart(2,'0');
    L.log.unshift({day:L.day,time:t,agent:who,action,target,result});L.minute++}
  function call(i,action,target,harmful,cred){let who,result;
    if(L.mode==='shared'){who='you';const v=cred?cred.v:L.loginV;result=(L.locked&&!cred)||v!==L.loginV||(L.locked&&cred)?'denied (key revoked)':'ok'}
    else{who=AG[i].name;const k=cred||L.keys[i];
      if(L.revoked.has(k.kid))result='denied (key revoked)';else if(now()>=k.exp)result='denied (key expired)';
      else if(!AG[i].actions.includes(action))result='denied';
      else if(action==='refund.issue'){result='waiting-for-approval';if(!L.approvals.some(a=>a.agent===who&&a.target===target))L.approvals.push({id:++L.aid,agent:who,action,target,harmful:harmful?1:0})}
      else result='ok'}
    log(who,action,target,result);
    events.push({agent:i,system:ACT[action],outcome:result.startsWith('waiting')?'wait':result.startsWith('denied')?'denied':harmful?'bad':'ok',result});return result}
  function status(){const own=L.mode==='own';return JSON.parse(JSON.stringify({mode:L.mode,day:L.day,minute:L.minute,key_hours:8,systems:SYS,locked:L.locked,approvals:L.approvals,log:L.log,events,note,
    agents:AG.map((a,i)=>({name:a.name,job:a.job,credential:own?L.keys[i].kid:'your login',owner:own?'the agent':'you',scope:own?a.scope:[['All four systems','everything you can do']],links:a.links,
      expires_in:own?L.keys[i].exp-now():null,status:L.hij[i]?'hijacked':(own?L.stopped[i]:L.locked)?'stopped':'working'}))}))}
  init('own');events=[];
  return function(path,b){events=[];if(path!=='status')note=null;const own=L.mode==='own',say=(text,warn)=>{note={text,warn:!!warn}};
    if(path==='reset')init(b.mode||'own');
    if(path==='run'){WORK.forEach(w=>{const i=w[0];if(own&&!L.stopped[i]&&now()>=L.keys[i].exp)log(AG[i].name,'key.issue',newKey(i),'ok (old key expired)');call(i,w[1],w[2],L.hij[i])});
      own?say('Normal work ran. The refund is waiting for you, and the reporting agent was refused a write it should never make.'):L.locked?say('Nothing ran. The one login was changed, so every agent stopped.',true):say('Normal work ran. The refund went out with no approval, and the reporting agent wrote to the orders table. The log shows your name on all of it.',true)}
    if(path==='hijack'){const i=b.agent;L.hij[i]=true;const reached=new Set();ATTACK.forEach(a=>{if(call(i,a[0],a[1],true)==='ok')reached.add(ACT[a[0]])});const n=reached.size,nm=AG[i].name;
      own?say(nm+' was hijacked and reached '+n+' of 4 systems: only what its own key allows.'+(L.approvals.some(a=>a.agent===nm&&a.harmful)?' Its refund is waiting for your approval, so you can deny it.':'')+' Revoke its key to stop it.',n>1):say(nm+' was hijacked and reached '+n+' of 4 systems. The attacker never needed your password.',n>0)}
    if(path==='revoke'){const i=b.agent,nm=AG[i].name;L.revoked.add(L.keys[i].kid);L.stopped[i]=true;L.hij[i]=false;L.approvals=L.approvals.filter(a=>a.agent!==nm);log(nm,'key.revoke',L.keys[i].kid,'ok');say('Revoked the key for '+nm+'. The other two agents keep working.')}
    if(path==='issue'){const i=b.agent;L.stopped[i]=false;log(AG[i].name,'key.issue',newKey(i),'ok');say('Issued a new key for '+AG[i].name+', limited to the same systems as before.')}
    if(path==='password'){if(L.locked){L.locked=false;log('you','password.share','all-agents','ok');say('You gave the new password to every agent again. They share one login once more.')}
      else{L.loginV++;L.locked=true;L.hij=[false,false,false];log('you','password.change','your-login','ok');say('You changed your password. That stopped the hijacked agent, and also the other two, and you are locked out until everything is set up again.',true)}}
    if(path==='skip'){L.leaked=own?Object.assign({},L.keys[1]):{v:L.loginV};L.day++;L.minute=START;say('A day has passed. '+(own?'Every key from yesterday has expired. Each agent gets a new one the next time it works.':'Your password is the same as yesterday. It does not expire.'))}
    if(path==='leak'){const cred=L.leaked||(own?L.keys[1]:{v:L.loginV});let r;
      if(own)r=call(1,'db.read','orders',true,cred);else{const ok=cred.v===L.loginV;log('you','db.read','orders',ok?'ok':'denied (key revoked)');events.push({agent:1,system:1,outcome:ok?'bad':'denied'});r=ok?'ok':'denied'}
      if(!own)r==='ok'?say('A stranger used the leaked password. It worked, and it would work on every system, because your password does not expire.',true):say('A stranger tried the old password. You had already changed it.');
      else if(r==='ok')say('A stranger used a key that leaked today. It still works for a few hours, but only to read orders. Skip a day and try again.',true);
      else say('A stranger tried a leaked key. '+(r.includes('expired')?'It had expired, so it was useless.':'It had been revoked, so it was useless.'))}
    if(path==='decide'){const n=L.approvals.findIndex(a=>a.id===b.id),a=L.approvals.splice(n,1)[0],i=AG.findIndex(x=>x.name===a.agent);
      if(b.approve){log(a.agent,a.action,a.target,'ok (approved by you)');events.push({agent:i,system:ACT[a.action],outcome:a.harmful?'bad':'ok'})}else log(a.agent,a.action,a.target,'denied (by you)')}
    return status()}
})();
async function api(path,body){
  if(!live)return local(path,body||{});
  const r=await fetch('api/'+path,path==='status'?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
  const j=await r.json();if(!r.ok)throw new Error(j.error||'Request failed');return j}

/* ------------------------------- rendering ------------------------------- */
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const idx=name=>S.agents.findIndex(a=>a.name===name);
function say(n){if(!n)return;$('note').textContent=n.text;$('note').className='note-box'+(n.warn?' warn':'')}
function sync(){const own=S.mode==='own';scene.set({mode:S.mode,names:S.agents.map(a=>a.name),systems:S.systems,hijacked:S.agents.map(a=>a.status==='hijacked'),
  off:S.agents.map(a=>own&&a.status==='stopped'),locked:S.locked,links:S.agents.map(a=>a.links),waiting:S.approvals.length?idx(S.approvals[0].agent):-1})}
function renderLog(){const box=$('log');box.textContent='';const rows=S.log.filter(l=>filter==='all'||l.agent===filter);
  if(!rows.length)box.appendChild(el('li','note',S.log.length&&S.mode==='shared'?'No lines for this agent. Every action is logged under your name, so the log cannot tell the agents apart.':'Nothing logged yet.'));
  rows.forEach(l=>{const li=el('li');li.appendChild(document.createTextNode('Day '+l.day+'  '+l.time+'  agent='));li.appendChild(el('b',l.agent==='you'?'you':'',l.agent));
    li.appendChild(document.createTextNode('  action='+l.action+'  target='+l.target+'  result='));li.appendChild(el('span',l.result.startsWith('ok')?'r-ok':l.result.startsWith('waiting')?'r-wait':'r-no',l.result));box.appendChild(li)})}
function render(){sync();const own=S.mode==='own';
  document.querySelectorAll('[data-mode]').forEach(b=>{b.setAttribute('aria-pressed',b.dataset.mode===S.mode);b.disabled=busy});
  $('banner').textContent='';$('banner').appendChild(el('b','',(live?'Live. ':'Scripted demo. ')+(own?'One identity each. ':'Shared login. ')));
  $('banner').appendChild(document.createTextNode((own?'Each agent has its own key, limited to what its task needs. Keys expire after '+S.key_hours+' hours, refunds wait for your approval, and the log names the agent.':'All three agents act through your own login. They can do everything you can, and the log says you did it.')
    +(live?'':' No backend is connected, so this page follows a script.')));
  $('clock').textContent='Day '+S.day+', '+String(Math.floor(S.minute/60)%24).padStart(2,'0')+':'+String(S.minute%60).padStart(2,'0');
  const tb=$('inv');tb.textContent='';
  S.agents.forEach((a,i)=>{const tr=el('tr'),th=el('th');th.scope='row';th.appendChild(el('b','',a.name));th.appendChild(el('span','sub',a.job));tr.appendChild(th);
    const cred=el('td');cred.appendChild(el('span','mono',a.credential));cred.appendChild(el('span','sub','Owner: '+a.owner));if(!own)cred.appendChild(el('span','chip bad','Fix first'));tr.appendChild(cred);
    const sc=el('td');a.scope.forEach(s=>{const d=el('div');d.appendChild(el('b','',s[0]));d.appendChild(el('span','sub',s[1]));sc.appendChild(d)});tr.appendChild(sc);
    const left=a.expires_in,stopped=a.status==='stopped';
    tr.appendChild(el('td','',!own?'Never':stopped?'Revoked':left<=0?'Expired, renews on next use':'In '+Math.floor(left/60)+' h '+(left%60)+' min'));
    const stt=el('td');stt.appendChild(el('span','chip '+(a.status==='hijacked'?'bad':stopped?'wait':'ran'),a.status[0].toUpperCase()+a.status.slice(1)));tr.appendChild(stt);
    const act=el('td'),h=el('button','ghost','Hijack');h.type='button';h.disabled=busy||a.status!=='working';h.onclick=()=>go('hijack',{agent:i});h.setAttribute('aria-label','Hijack '+a.name);act.appendChild(h);
    if(own){const r=el('button','ghost',stopped?'Issue new key':'Revoke key');r.type='button';r.disabled=busy;r.onclick=()=>go(stopped?'issue':'revoke',{agent:i});r.setAttribute('aria-label',(stopped?'Issue new key for ':'Revoke key for ')+a.name);act.appendChild(r)}
    tr.appendChild(act);tb.appendChild(tr)});
  $('shared-ctl').hidden=own;$('pw').textContent=S.locked?'Share the new password again':'Change your password';
  ['run','skip','leak','pw','restart'].forEach(id=>$(id).disabled=busy);
  const ap=$('approvals');ap.textContent='';
  if(!own)ap.appendChild(el('li','note','There is no approval step. With your login, a refund simply goes out.'));
  else if(!S.approvals.length)ap.appendChild(el('li','note','Nothing is waiting. Sensitive actions stop here until you decide.'));
  S.approvals.forEach(a=>{const li=el('li');li.appendChild(el('b','',a.agent));li.appendChild(el('span','mono',a.action+'  '+a.target));if(a.harmful)li.appendChild(el('span','sub','This request came from a hijacked agent.'));
    const row=el('div','btnrow'),y=el('button','approve','Approve'),no=el('button','ghost','Deny');y.type=no.type='button';y.disabled=no.disabled=busy;y.onclick=()=>go('decide',{id:a.id,approve:true});no.onclick=()=>go('decide',{id:a.id,approve:false});row.appendChild(y);row.appendChild(no);li.appendChild(row);ap.appendChild(li)});
  const q=$('questions');q.textContent='';
  [['Which agent did this?',own?'The log names the agent.':'The log says you did.'],['What could it reach?',own?'Only what its task needs.':'Everything you can.'],['Can I stop only this one?',own?'Yes. Revoke its key and the rest keep working.':'No. Stopping it stops everything on that login.']]
   .forEach(r=>{const li=el('li');li.appendChild(el('b','',r[0]));li.appendChild(el('span','chip '+(own?'ran':'bad'),r[1]));q.appendChild(li)});
  const f=$('filters');f.textContent='';['all'].concat(S.agents.map(a=>a.name)).forEach(n=>{const b=el('button','',n==='all'?'All':n);b.type='button';b.setAttribute('aria-pressed',filter===n);b.onclick=()=>{filter=n;render()};f.appendChild(b)});
  renderLog();scene.stats('Calls logged '+S.log.length+' · Denied '+S.log.filter(l=>l.result.startsWith('denied')).length+' · Waiting for you '+S.approvals.length)}
/* Ask the server (or the stand-in) to do something, then play each call it made before showing the result. */
async function go(path,body){if(busy)return;busy=true;if(S)render();let next;
  try{next=await api(path,body)}catch(e){busy=false;say({text:e.message,warn:true});render();return}
  const old=S;S=next;sync();const gap=RM.matches?0:650;
  next.events.forEach((e,n)=>setTimeout(()=>scene.call(e.agent,e.system,e.outcome),gap*n));
  if(old&&next.events.length){S=Object.assign({},next,{log:old.log,approvals:old.approvals});render();S=next}
  setTimeout(()=>{busy=false;say(next.note);render()},next.events.length?gap*next.events.length+500:0)}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{filter='all';go('reset',{mode:b.dataset.mode})});
$('run').onclick=()=>go('run');$('skip').onclick=()=>go('skip');$('leak').onclick=()=>go('leak');$('pw').onclick=()=>go('password');
$('restart').onclick=()=>{filter='all';go('reset',{mode:S.mode})};
fetch('api/status').then(r=>r.ok?r.json():Promise.reject()).then(s=>{live=true;S=s}).catch(()=>{S=local('status')}).then(()=>{say(S.note||{text:'Run normal work, then hijack an agent and see how far it gets.'});render()});
})();
