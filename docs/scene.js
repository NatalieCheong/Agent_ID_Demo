/* 3D view of agents, keys and systems, drawn on a 2D canvas with a hand-written
   perspective projection. No library. Every particle is one real call through the gateway. */
(function(){
const c=document.getElementById('scene'),x=c.getContext('2d'),out=document.getElementById('sc-count');
const RM=matchMedia('(prefers-reduced-motion: reduce)');
let W=0,H=0,D=1,yaw=-0.38,pitch=0.42,userYaw=0,drag=null,time=0,raf=0,lastT=0;
const CY='#2FD9FF',PK='#FF4FD8',VI='#9D7BFF',INK='#EAF6FF',SOFT='#A9B8CC',GR='#6B7A99';
const AZ=[-200,0,200],SZ=[-225,-75,75,225];
const A=AZ.map(z=>({p:[-330,0,z],hot:0})),K=AZ.map(z=>({p:[-70,0,z],hot:0})),SH={p:[-70,0,0],hot:0},S=SZ.map(z=>({p:[260,0,z],hot:0,bad:0}));
let st={mode:'own',names:['','',''],systems:['','','',''],hijacked:[false,false,false],off:[false,false,false],locked:false,links:[[0],[1],[1,2]],waiting:-1};
let parts=[];
function size(){D=Math.min(window.devicePixelRatio||1,2);W=c.clientWidth;H=c.clientHeight;c.width=W*D;c.height=H*D}
function proj(p){const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
  const X=p[0]*cy+p[2]*sy,z=-p[0]*sy+p[2]*cy,Y=p[1]*cp-z*sp,Z=p[1]*sp+z*cp;
  const k=Math.min(W/900,H/470),f=1100/(1100+Z)*k;return [W/2+(X+30)*f,H/2-Y*f+6,f]}
const lerp=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
const gate=i=>st.mode==='own'?K[i]:SH;
// outcome: ok | bad (a harmful call that lands) | denied (stopped at the key) | wait (held for approval)
function call(i,s,outcome){if(RM.matches){if(outcome==='bad')S[s].bad=0;draw();return}
  for(let n=0;n<3;n++)parts.push({i,s,outcome,t:-0.07*n,ph:0,lead:n===0,harm:outcome==='bad'||outcome==='denied'&&st.hijacked[i]||st.hijacked[i]})}
function step(dt){[...A,...K,SH,...S].forEach(n=>{n.hot=Math.max(0,n.hot-dt*1.6);if(n.bad!=null)n.bad=Math.max(0,n.bad-dt*0.9)});
  parts=parts.filter(p=>{p.t+=dt*1.1;if(p.t<1)return true;
    if(p.ph===0){const g=gate(p.i);if(p.lead)g.hot=1;if(p.outcome==='denied'){p.ph=2;p.t=0;return true}if(p.outcome==='wait')return false;p.ph=1;p.t=0;return true}
    if(p.ph===1){if(p.lead){S[p.s].hot=1;if(p.outcome==='bad')S[p.s].bad=1}}
    return false})}
function pos(p){const g=gate(p.i).p;return p.ph===0?lerp(A[p.i].p,g,p.t):p.ph===1?lerp(g,S[p.s].p,p.t):lerp(g,[A[p.i].p[0],-90,A[p.i].p[2]],p.t)}
function line(a,b,col,al,dash,lw){const p=proj(a),q=proj(b);x.globalAlpha=al;x.strokeStyle=col;x.lineWidth=lw||1.3;x.setLineDash(dash||[]);x.beginPath();x.moveTo(p[0],p[1]);x.lineTo(q[0],q[1]);x.stroke();x.setLineDash([]);x.globalAlpha=1}
function ring(ct,r,col,al,lw){x.beginPath();for(let i=0;i<=40;i++){const a=i/40*Math.PI*2,p=proj([ct[0],ct[1]+Math.cos(a)*r,ct[2]+Math.sin(a)*r]);i?x.lineTo(p[0],p[1]):x.moveTo(p[0],p[1])}
  x.globalAlpha=al;x.strokeStyle=col;x.lineWidth=lw;x.shadowColor=col;x.shadowBlur=al>0.6?12:0;x.stroke();x.shadowBlur=0;x.globalAlpha=1}
function node(n,r,col,glow,fill){const p=proj(n.p),R=r*p[2];x.shadowColor=col;x.shadowBlur=glow;x.fillStyle=fill||'#0C0C18';x.strokeStyle=col;x.lineWidth=2;x.beginPath();x.arc(p[0],p[1],R,0,7);x.fill();x.stroke();x.shadowBlur=0;return [p[0],p[1],R]}
function label(q,t,s,col,above){x.textAlign='center';x.fillStyle=col||INK;x.font='600 13.5px Figtree, system-ui, sans-serif';const y=above?q[1]-q[2]-(s?24:10):q[1]+q[2]+19;x.fillText(t,q[0],y);
  if(s){x.fillStyle=SOFT;x.font='500 12px Figtree, system-ui, sans-serif';x.fillText(s,q[0],y+16)}}
function draw(){x.setTransform(D,0,0,D,0,0);x.clearRect(0,0,W,H);
  for(let i=-5;i<=5;i++){line([i*90,-120,-420],[i*90,-120,420],CY,0.08);line([-450,-120,i*84],[450,-120,i*84],CY,0.08)}
  const own=st.mode==='own';
  for(let i=0;i<3;i++){const dead=st.off[i]||(!own&&st.locked),col=st.hijacked[i]?PK:dead?GR:CY;
    line(A[i].p,gate(i).p,col,dead?0.3:0.6,dead?[4,6]:null);
    if(own)st.links[i].forEach(s=>line(K[i].p,S[s].p,st.hijacked[i]?PK:dead?GR:VI,dead?0.25:0.55,dead?[4,6]:null))}
  if(!own)for(let s=0;s<4;s++)line(SH.p,S[s].p,st.locked?GR:INK,st.locked?0.25:0.5,st.locked?[4,6]:null);
  if(own)for(let i=0;i<3;i++){const dead=st.off[i];ring(K[i].p,26,dead?GR:VI,dead?0.4:0.8+K[i].hot*0.2,dead?1.2:2+K[i].hot*2.5);if(st.waiting===i)ring(K[i].p,34+Math.sin(time*5)*4,VI,0.7,1.5)}
  const an=A.map((n,i)=>node(n,17,st.hijacked[i]?PK:(st.off[i]||(!own&&st.locked))?GR:CY,st.hijacked[i]?24:8+n.hot*18,st.hijacked[i]?'#5C1A4E':null));
  const kn=own?K.map((n,i)=>node(n,9,st.off[i]?GR:VI,6+n.hot*18)):[node(SH,22,st.locked?GR:INK,st.locked?0:12+SH.hot*20)];
  const sn=S.map(n=>node(n,19,n.bad>0.05?PK:INK,n.bad>0.05?30:6+n.hot*16,n.bad>0.05?PK:null));
  parts.forEach(p=>{if(p.t<0)return;const q=proj(pos(p)),col=p.harm?PK:CY;x.fillStyle=col;x.shadowColor=col;x.shadowBlur=12;x.globalAlpha=p.ph===2?0.6:1;x.beginPath();x.arc(q[0],q[1],(p.lead?5:3.4)*q[2],0,7);x.fill();x.globalAlpha=1;x.shadowBlur=0});
  an.forEach((q,i)=>label(q,st.names[i],st.hijacked[i]?'Hijacked':st.off[i]&&own?'Key revoked':(!own&&st.locked)?'Stopped':null,st.hijacked[i]?'#FF7BE3':INK));
  if(own){const q=kn[1];x.textAlign='center';x.fillStyle='#B49BFF';x.font='600 13.5px Figtree, system-ui, sans-serif';const t=proj([-70,0,-250]);x.fillText('One key each',t[0],t[1]-6)}
  else label(kn[0],st.locked?'Your login (changed)':'Your login',st.locked?'You are locked out too':'One key for everything',st.locked?SOFT:INK,true);
  sn.forEach((q,s)=>label(q,st.systems[s]))}
function frame(ts){const dt=Math.min((ts-lastT)/1000||0,0.05);lastT=ts;time+=dt;if(!drag)yaw=-0.38+userYaw+Math.sin(time*0.22)*0.14;step(dt);draw();raf=requestAnimationFrame(frame)}
function start(){cancelAnimationFrame(raf);size();if(RM.matches){parts=[];yaw=-0.38+userYaw;draw()}else{lastT=performance.now();raf=requestAnimationFrame(frame)}}
c.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:userYaw};c.setPointerCapture(e.pointerId);c.style.cursor='grabbing'});
c.addEventListener('pointermove',e=>{if(!drag)return;userYaw=drag.y+(e.clientX-drag.x)*0.006;yaw=-0.38+userYaw;if(RM.matches)draw()});
const up=()=>{drag=null;c.style.cursor='grab'};c.addEventListener('pointerup',up);c.addEventListener('pointercancel',up);
window.addEventListener('resize',()=>{size();if(RM.matches)draw()});RM.addEventListener('change',start);
window.scene={call,set(s){Object.assign(st,s);if(RM.matches)draw()},stats(s){out.textContent=s}};
if(document.fonts)document.fonts.ready.then(()=>{if(RM.matches)draw()});
start();
})();
