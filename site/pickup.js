/* PICKUP GAME (Sarah, Dec 18): live multiplayer Scorillion, our take on a pass-the-hot-potato category game.
   Pass the rock before the shot clock hits 0. A wrong answer, a repeat or running out of time is a foul; 3 fouls and
   you foul out. Last one on the court wins. A SLEEPER or 🐐 answer is an and-one and wipes a foul. Everyone scores
   tier points the whole game, so the final also names an MVP (most points) and the deepest cut.

   How it runs: Supabase Realtime only (broadcast + presence on channel "pickup:<CODE>"), no tables, no writes.
   The room's host browser is the referee: it picks the question, judges every answer with the same judge() and
   answer lists as the daily game, runs the shot clock and broadcasts the whole state after every play. If the host
   leaves, the next player who joined takes over from the last state. Public rooms list themselves on "pickup:gym"
   while they wait for players, so FIND A RUN can drop you into one.
   Questions: only prompts that already ran in a past game (main, NFL or NBA) with 300+ answers, so nothing here
   spoils today's or an upcoming game, and every list is one the game already uses.
   Loaded on demand from index.html (route "#pickup" or "#run-CODE"). Uses index.html's globals: $, esc, store, TIERS,
   judge, buildIndex, keyOf, loadPrompt, allPrompts, fetchLineup, LINEUP, gameNumber, sportNumber, SLATE_SHIFT, SUPA,
   INDEX, NONPERSON, TEAMNAMES, BADGES, bestStreak, loadIndex. */
(function(){
"use strict";
const PK={MAX:8, MIN_N:300, FOULS:3, CLOCK0:14, CLOCK_MIN:7, READ:3000, LAPS_PER_Q:2, AUTO_TIP:20000, AUTO_FULL:6, GRACE:500, OT_LAP:10};   // from lap OT_LAP on it's overtime: one more foul and you're out, no and-ones
// MIX = football (NFL + college), basketball and baseball; NFL / NBA / MLB use the same rules as PLAY NFL / NBA / MLB (SPORT[x].ok)
const MIX={mix:p=>["football","basketball","baseball"].includes(p.s),nfl:p=>sportOk("nfl",p),nba:p=>sportOk("nba",p),mlb:p=>sportOk("mlb",p)};
const MIX_NAME={mix:"MIX",nfl:"NFL",nba:"NBA",mlb:"MLB"};
function sportOk(sp,p){try{return typeof SPORT!=="undefined"&&SPORT[sp]?!!SPORT[sp].ok(p):p.s===({nfl:"football",nba:"basketball",mlb:"baseball"})[sp]}catch(e){return false}}
const CODE_ABC="BCDFGHJKLMNPQRSTVWXZ";   // no vowels, so a random code never spells a word

// ---------- names: same rules as the leaderboard's board_clean() (supabase/leaderboard.sql) ----------
const BAD_A="fuck fck phuck shit cunt nigg nigga niga fag bitch whore slut rapist nazi hitler kike chink gook wetback tranny retard penis vagina pussy dildo jizz porn twat wank asshole arsehole bastard molest paedo kkk isis incest beaner raghead towelhead queer homo boob titty tits blowjob handjob cumshot orgasm hooker clit scrotum testicle masturb bukkake milf hentai skank killyourself".split(" ");
const BAD_B=new Set("ass cum dick dicks sex sexy hoe hoes jew jews gay tit anal nut nuts poop pee butt cuck simp thot damn hell crap piss nipple nude nudes naked admin scorillion mod official rape spic cock cocks pedo dyke coon anus semen negro fuk kys".split(" "));
function tr(s,from,to){return [...s].map(c=>{const i=from.indexOf(c);return i<0?c:(to[i]||"")}).join("")}
function cleanName(n){const raw=String(n||"").toLowerCase().replace(/\s+/g,"");
  let fs=[tr(raw,"0123456789$@._-","oizeasbtbgsa"),tr(raw,"0123456789$@._-","olzeasbtbgsa"),raw.replace(/[^a-z]/g,"")];
  if(!fs[0])return false; fs=fs.concat([fs[0].replace(/(.)\1+/g,"$1"),fs[1].replace(/(.)\1+/g,"$1")]);
  return !fs.some(f=>BAD_A.some(w=>f.includes(w))||BAD_B.has(f))}
const okName=n=>/^[a-z0-9_. ]{2,15}$/.test(n)&&/[a-z0-9]/.test(n)&&cleanName(n);
const shownName=n=>okName(String(n||""))?String(n):"player";

// ---------- me ----------
function pid(){let id=store.get("scorillion_pid");if(!id){id=(crypto.randomUUID?crypto.randomUUID():String(Math.random()).slice(2)+Date.now());store.set("scorillion_pid",id)}return id}
function myBadge(){try{const b=bestStreak();const e=BADGES.filter(x=>b>=x[0]);return e.length?e[e.length-1][2]:""}catch(e){return ""}}
const ME={id:pid(),name:store.get("scorillion-pickup-name")||"",badge:myBadge()};
// Rating (Sarah, Dec 18, like Krillion's party rating): on this device, no login. Starts at 1000. After each run it moves
// Elo-style on where you finished against everyone's ratings (K 32), plus a rarity bonus for your hits that run:
// +1 per buzzer-beater, +2 per sleeper, +4 per 🐐 (max +8). Shown beside names in rooms.
const RKEY="scorillion-pickup-rating";
const myRating=()=>{const r=store.get(RKEY);return r&&typeof r.r==="number"?r:{r:1000,g:0,w:0,seen:[]}};
function rateRun(st){const R=myRating();if(!st.gid||(R.seen||[]).includes(st.gid))return null;
  const n=st.players.length,me=st.players.find(p=>p.id===ME.id);if(!me||n<2)return null;
  const order=[...(st.outs||[])];const alive=st.players.filter(p=>!p.out).map(p=>p.id);
  const place=id=>alive.includes(id)?1:n-order.indexOf(id);   // first out = last place
  const myPlace=place(ME.id),score=(n-myPlace)/(n-1);
  const opp=st.players.filter(p=>p.id!==ME.id),exp=opp.reduce((a,p)=>a+1/(1+Math.pow(10,((p.r||1000)-R.r)/400)),0)/opp.length;
  const bonus=Math.min(8,(st.all||[]).filter(x=>x.id===ME.id).reduce((a,x)=>a+(x.t>=5?4:x.t===4?2:x.t===3?1:0),0));
  const d=Math.round(32*(score-exp))+bonus;
  const out={r:Math.max(100,R.r+d),g:R.g+1,w:R.w+(myPlace===1?1:0),seen:(R.seen||[]).concat([st.gid]).slice(-50),last:d,place:myPlace,n,bonus};
  store.set(RKEY,out);return out}

// ---------- realtime ----------
let SB=null, CH=null, GYM=null, CODE="", PUB=false, S=null, HOST=false, PRES={}, JOINED_AT=0;
let hostTimer=null, autoTimer=null, uiTimer=null, deadline=0, lastTk=-1, waiting=false, sugg=null, IDX=null, POOL=null, gymRooms=[];
function lib(){if(window.supabase&&window.supabase.createClient)return Promise.resolve();
  return new Promise((ok,no)=>{const s=document.createElement("script");s.src="vendor/supabase.js";s.onload=ok;s.onerror=no;document.head.appendChild(s)})}
async function client(){await lib();if(!SB)SB=window.supabase.createClient(SUPA.url,SUPA.key,{auth:{persistSession:false,autoRefreshToken:false},realtime:{params:{eventsPerSecond:20}}});return SB}
function sub(ch){return new Promise(ok=>{let done=false;const t=setTimeout(()=>{if(!done){done=true;ok("TIMED_OUT")}},9000);
  ch.subscribe(s=>{if(done)return;if(s==="SUBSCRIBED"||s==="CHANNEL_ERROR"||s==="TIMED_OUT"||s==="CLOSED"){done=true;clearTimeout(t);ok(s)}})})}
// self:false, so whatever this page sends to itself is handled here directly
function send(ev,payload){if(!CH)return;
  if(ev==="ans"&&HOST)hostAnswer(payload);
  else if(ev==="re"&&payload.to===ME.id)onReply(payload);
  else CH.send({type:"broadcast",event:ev,payload})}
function presList(){const out=[];for(const k in PRES){const m=PRES[k]&&PRES[k][0];if(m)out.push({id:k,n:shownName(m.n),b:m.b||"",t:m.t||0,r:Math.max(100,Math.min(4000,+m.r||1000))})}
  return out.sort((a,b)=>a.t-b.t||(a.id<b.id?-1:1))}

async function openRoom(code,opts){
  await leave(true); CODE=code; PUB=!!opts.pub; S=null; HOST=false; PRES={}; lastTk=-1; waiting=false; sugg=null; JOINED_AT=Date.now();
  view("wait"); $("pkWaitMsg").textContent="walking into the gym…";
  try{await client()}catch(e){return fail("couldn't load the game. check your connection and try again.")}
  const ch=SB.channel("pickup:"+code,{config:{broadcast:{self:false},presence:{key:ME.id}}}); CH=ch;
  ch.on("presence",{event:"sync"},()=>{if(ch!==CH)return;PRES=ch.presenceState();onPresence()});
  ch.on("broadcast",{event:"st"},({payload})=>{if(ch===CH)applyState(payload)});
  ch.on("broadcast",{event:"ans"},({payload})=>{if(ch===CH&&HOST)hostAnswer(payload)});
  ch.on("broadcast",{event:"re"},({payload})=>{if(ch===CH&&payload&&payload.to===ME.id)onReply(payload)});
  ch.on("broadcast",{event:"hello"},()=>{if(ch===CH&&HOST&&S)push()});
  const st=await sub(ch); if(ch!==CH)return;
  if(st!=="SUBSCRIBED")return fail("the gym's packed right now. try again in a minute.");
  await ch.track({n:ME.name,b:ME.badge,t:JOINED_AT,r:myRating().r});
  history.replaceState(history.state,"","#run-"+code);
  if(opts.host){HOST=true;S={v:0,code,pub:PUB,ph:"lobby",host:ME.id,mix:"mix",players:[],feed:[],used:[],auto:0};hostLobby();push()}
  else{send("hello",{});setTimeout(()=>{if(ch===CH&&!S)send("hello",{})},1500);
    setTimeout(()=>{if(ch===CH&&!S){const others=presList().filter(p=>p.id!==ME.id);if(!others.length)fail("nobody's in that run. check the code, or start your own.")}},4500)}
}
function fail(msg){leave(true);view("home");$("pkMsg").textContent=msg}
async function leave(quiet){gymLast="";clearTimeout(hostTimer);clearInterval(autoTimer);autoTimer=null;clearInterval(uiTimer);uiTimer=null;
  const ch=CH;CH=null;HOST=false;S=null;IDX=null;
  if(ch){try{await ch.untrack()}catch(e){}try{SB.removeChannel(ch)}catch(e){}}
  await gymOff(); if(!quiet&&/^#run-/.test(location.hash))history.replaceState(history.state,"","#pickup")}

// ---------- the gym (public room list) ----------
async function gymOn(){if(GYM)return GYM;await client();const g=SB.channel("pickup:gym",{config:{presence:{key:ME.id}}});GYM=g;
  g.on("presence",{event:"sync"},()=>{const st=g.presenceState();gymRooms=[];for(const k in st){const m=st[k][0];if(m&&m.c)gymRooms.push(m)}});
  const s=await sub(g);if(s!=="SUBSCRIBED"){GYM=null;try{SB.removeChannel(g)}catch(e){}return null}return g}
async function gymOff(){const g=GYM;GYM=null;if(g){try{await g.untrack()}catch(e){}try{SB.removeChannel(g)}catch(e){}}}
let gymLast="";
async function gymList(){if(!HOST||!PUB||!S)return;
  const k=S.ph==="lobby"&&S.players.length<PK.AUTO_FULL?CODE+":"+S.players.length:"";if(k===gymLast)return;gymLast=k;
  if(k){const g=await gymOn();if(g&&HOST&&S)try{await g.track({c:CODE,n:S.players.length,t:Date.now()})}catch(e){}}
  else await gymOff()}
async function findRun(){if(!nameOK())return;$("pkMsg").textContent="looking for a run…";
  let g;try{g=await gymOn()}catch(e){g=null}
  if(!g){$("pkMsg").textContent="the gym's packed right now. try again in a minute.";return}
  await new Promise(r=>setTimeout(r,1200));
  const open=gymRooms.filter(r=>r.c&&r.n>=1&&r.n<PK.AUTO_FULL).sort((a,b)=>b.n-a.n||a.t-b.t);
  await gymOff(); $("pkMsg").textContent="";
  if(open.length)openRoom(open[0].c,{pub:true}); else startRun(true)}
async function startRun(pub){if(!nameOK())return;$("pkMsg").textContent="";
  const code=Array.from({length:4},()=>CODE_ABC[Math.floor(Math.random()*CODE_ABC.length)]).join("");
  openRoom(code,{host:true,pub:!!pub})}

// ---------- host: referee ----------
function push(){if(!HOST||!S||!CH)return;S.v++;if(S.ph==="play")S.ms=Math.max(0,S.dl-Date.now());
  const {_rx,...out}=S;CH.send({type:"broadcast",event:"st",payload:out});S._rx=Date.now();applyState(S,true);gymList()}
function hostLobby(){if(!HOST||!S||S.ph!=="lobby")return;const pl=presList().slice(0,PK.MAX);S.players=pl.map(p=>({id:p.id,n:p.n,b:p.b,r:p.r}));
  clearInterval(autoTimer);autoTimer=null;S.auto=0;
  if(PUB&&pl.length>=2){if(pl.length>=PK.AUTO_FULL){tipOff();return}
    S.autoAt=S.autoAt||Date.now()+PK.AUTO_TIP;S.auto=Math.max(0,S.autoAt-Date.now());
    autoTimer=setInterval(()=>{if(!S||S.ph!=="lobby"){clearInterval(autoTimer);autoTimer=null;return}if(Date.now()>=S.autoAt){clearInterval(autoTimer);autoTimer=null;tipOff()}},500)}
  else S.autoAt=0}
function onPresence(){const pl=presList();
  if(S&&S.host&&!PRES[S.host]&&pl.length){const nh=pl[0];if(nh.id===ME.id&&!HOST)takeOver()}
  if(HOST&&S){if(S.ph==="lobby"){hostLobby();push()}
    else if(S.ph==="play"){let ch=false;for(const p of S.players)if(!p.out&&!PRES[p.id]){p.out=1;p.left=1;S.outs=(S.outs||[]).concat([p.id]);feed(`${p.n} left the court`,"out");ch=true;
        if(S.players[S.turn]&&S.players[S.turn].id===p.id){if(!checkEnd())nextTurn(true);return}}
      if(ch){if(!checkEnd())push()}}}
  render()}
async function takeOver(){HOST=true;S.host=ME.id;feed("new host: "+ME.name,"dim");
  if(S.ph==="play"){try{await hostLoad()}catch(e){}S.dl=Date.now()+clockMs();S.tk++;arm()}
  if(S.ph==="lobby")hostLobby();push();render()}
async function hostPool(){if(POOL)return POOL;
  if(!INDEX)await loadIndex();await fetchLineup();
  const by=new Map(allPrompts().map(p=>[p.id,p])), ids=new Set(), today=gameNumber()-1+SLATE_SHIFT, spoil=new Set();
  const L=LINEUP||{};
  for(const d in (L.days||{}))for(const id of L.days[d])(+d<today?ids:spoil).add(id)
  const sp=L.sports||{};for(const s in sp){const k=sportNumber(s)-1;for(const d in (sp[s].days||{}))for(const id of sp[s].days[d])(+d<k?ids:spoil).add(id)}
  POOL=[...ids].filter(id=>!spoil.has(id)).map(id=>by.get(id)).filter(p=>p&&p.n>=PK.MIN_N);
  return POOL}
// Sarah, Dec 18: +2s on every turn (14s, down 1s a lap to 7s); the first turn on a new question gets READ ms more to read it
function clockMs(){return Math.max(PK.CLOCK_MIN,PK.CLOCK0-((S.lap||1)-1))*1000+(S.qTurns===0?PK.READ:0)}
async function hostLoad(){const p=allPrompts().find(x=>x.id===S.q.id);if(!p)throw new Error("prompt");
  let entries=await loadPrompt(p);
  if(p.no1){const nk=p.no1.split("|").map(keyOf);entries=entries.filter(x=>!nk.includes(keyOf(x.n)))}
  IDX=buildIndex(entries);IDX.things=p.kind==="cat"&&NONPERSON.has(p.id);IDX.pid=p.id;
  IDX.sport=((p.kind==="cat"?INDEX.cats.find(c=>c.id===p.id):(INDEX.fams||[]).find(f=>f.fam===p.fam))||{}).s;IDX.teamNames=p.kind==="cat"&&TEAMNAMES.has(p.id);IDX.size=entries.length}
async function newQuestion(){const all=await hostPool();let pool=all.filter(MIX[S.mix]||MIX.mix);if(pool.length<5)pool=all.filter(MIX.mix);
  let left=pool.filter(p=>!S.used.includes(p.id));if(!left.length){S.used=[];left=pool}
  if(!left.length){S.q={id:"",label:"",q:"no questions loaded. try again in a bit."};return}
  const p=left[Math.floor(Math.random()*left.length)];S.used.push(p.id);
  S.q={id:p.id,label:p.label,q:p.q,n:p.n};S.qn=(S.qn||0)+1;S.said=[];S.qTurns=0;await hostLoad()}
async function tipOff(){if(!HOST||!S)return;const pl=presList().slice(0,PK.MAX);if(pl.length<2)return;
  clearInterval(autoTimer);autoTimer=null;S.auto=0;S.autoAt=0;
  const order=pl.map(p=>({id:p.id,n:p.n,b:p.b,r:p.r,f:0,p:0,out:0})).sort(()=>Math.random()-.5);
  Object.assign(S,{ph:"loading",players:order,turn:0,lap:1,qn:0,feed:[],said:[],all:[],outs:[],tk:0,fin:null,gid:Math.random().toString(36).slice(2,10)});push();
  try{await newQuestion()}catch(e){S.ph="lobby";feed("couldn't load a question. tip off again.","bad");push();return}
  S.ph="play";S.dl=Date.now()+clockMs();S.tk=1;arm();push()}
function arm(){clearTimeout(hostTimer);const tk=S.tk;hostTimer=setTimeout(()=>{if(HOST&&S&&S.ph==="play"&&S.tk===tk)foul(S.players[S.turn],"shot clock")},Math.max(0,S.dl-Date.now())+PK.GRACE)}
function feed(t,c){if(!S)return;S.feed=(S.feed||[]).concat([{t,c:c||""}]).slice(-5)}
const alive=()=>S.players.filter(p=>!p.out);
function checkEnd(){if(alive().length>1)return false;
  clearTimeout(hostTimer);const w=alive()[0]||null, byPts=S.players.slice().sort((a,b)=>b.p-a.p), mvp=byPts[0];
  let deep=null;for(const r of (S.all||[]))if(!deep||r.t>deep.t)deep=r;
  S.ph="final";S.fin={w:w?w.id:null,mvp:mvp&&mvp.p>0?mvp.id:null,deep};push();return true}
function nextTurn(fromFoul){const n=S.players.length;let i=S.turn,wrapped=false;
  for(let k=0;k<n;k++){i=(i+1)%n;if(i<=S.turn)wrapped=true;if(!S.players[i].out)break}
  if(wrapped){S.lap++;if(S.lap===PK.OT_LAP)feed("OVERTIME · next foul and you're out","bad")}S.turn=i;S.qTurns++;
  const done=S.qTurns>=PK.LAPS_PER_Q*alive().length||(IDX&&S.said.length>=IDX.size*.8);
  const go=()=>{S.dl=Date.now()+clockMs();S.tk++;arm();push()};
  if(done){S.ph="loading";push();newQuestion().then(()=>{S.ph="play";feed("🔔 new question","new");go()}).catch(()=>{S.ph="play";go()})}
  else go()}
function foul(p,why){if(!p||p.out)return;p.f++;if((S.lap||1)>=PK.OT_LAP)p.f=PK.FOULS;const t=why==="shot clock"?"shot clock":why;
  feed(`🧱 ${p.n} · ${t}`,"brick");
  if(p.f>=PK.FOULS){p.out=1;S.outs=(S.outs||[]).concat([p.id]);feed(`${p.n} fouled out`,"out")}
  if(!checkEnd())nextTurn(true)}
function hostAnswer(a){if(!S||S.ph!=="play"||!a)return;const p=S.players[S.turn];
  if(!p||a.from!==p.id||a.tk!==S.tk||Date.now()>S.dl+PK.GRACE)return;
  const text=String(a.text||"").slice(0,80).trim();if(!text||!IDX)return;
  const r=judge(IDX,text);
  if(r.type==="hit"){const k=keyOf(r.e.n);
    if(S.said.some(x=>x.k===k)){foul(p,`“${r.e.n}” already said`);return}
    const T=TIERS[r.e.t]||TIERS[0];p.p+=T.pts;S.said.push({n:r.e.n,k,t:r.e.t,by:p.n});S.all=(S.all||[]).concat([{n:r.e.n,t:r.e.t,by:p.n,id:p.id}]);
    let and1=false;if(r.e.t>=4&&p.f>0&&(S.lap||1)<PK.OT_LAP){p.f--;and1=true}
    feed(`${T.emoji} ${p.n} · ${r.e.n} · ${T.name.toLowerCase()} +${T.pts}${and1?" · and-one":""}`,"t"+r.e.t);
    nextTurn(false);return}
  if(r.type==="suggest"){send("re",{to:p.id,k:"suggest",n:r.as||r.e.n});return}
  if(r.type==="ambiguous"){send("re",{to:p.id,k:"msg",m:`“${text}” fits too many answers. add more of the name`});return}
  if(r.type==="first"){send("re",{to:p.id,k:"msg",m:`“${text}”: check the first name`});return}
  if(r.type==="partial"){send("re",{to:p.id,k:"msg",m:`“${text}” needs the full name`});return}
  foul(p,`“${text}” not on the roster`)}
function runItBack(){if(!HOST||!S)return;clearTimeout(hostTimer);Object.assign(S,{ph:"lobby",fin:null,feed:[],said:[],all:[],q:null,autoAt:0});hostLobby();push()}

// ---------- everyone: apply state ----------
function applyState(st,local){if(!st)return;
  if(!local){if(S&&st.v<=S.v&&st.host===S.host)return;if(HOST&&st.host===ME.id)return;
    if(HOST){HOST=false;clearTimeout(hostTimer);clearInterval(autoTimer);autoTimer=null}
    st._rx=Date.now();S=st}
  if(S.ph==="lobby")lastQn=0;
  if(S.ph==="play"&&S.tk!==lastTk){lastTk=S.tk;deadline=performance.now()+(S.ms||0);waiting=false;sugg=null;
    const mine=S.players[S.turn]&&S.players[S.turn].id===ME.id;const inp=$("pkIn");
    if(inp){inp.value="";if(mine&&matchMedia("(pointer: fine)").matches)setTimeout(()=>inp.focus({preventScroll:true}),30)}
    $("pkPill").hidden=true}
  if(S.ph==="lobby"&&S.players&&S.players.length>=PK.MAX&&!S.players.some(p=>p.id===ME.id)&&Date.now()-JOINED_AT<6000){fail("that run is full. find another or start your own.");return}
  render()}
function onReply(r){waiting=false;const inp=$("pkIn");
  if(r.k==="suggest"){sugg=r.n;inp.value=r.n;inp.select();pill(`did you mean <b>“${esc(r.n)}”</b>? press enter to lock it in`)}
  else{pill(esc(r.m),true);inp.select()}
  inp.disabled=false}
function pill(h,bad){const p=$("pkPill");p.innerHTML=h;p.hidden=false;p.classList.toggle("bad",!!bad)}
function shoot(e){e.preventDefault();if(!S||S.ph!=="play"||waiting)return;const p=S.players[S.turn];if(!p||p.id!==ME.id)return;
  const v=$("pkIn").value.trim();if(!v)return;waiting=true;$("pkPill").hidden=true;send("ans",{from:ME.id,text:v,tk:S.tk})}

// ---------- ui ----------
const TCOL=["var(--t0)","var(--t1)","var(--t2)","var(--t3)","var(--t4)","var(--t5)"];
function view(v){for(const id of ["home","wait","room","game","final"])$("pk_"+id).hidden=id!==v;
  document.body.classList.toggle("pk-live",v==="game")}
function nameOK(){const inp=$("pkName"),n=inp.value.trim().toLowerCase().replace(/\s+/g," ");
  if(!okName(n)){$("pkMsg").textContent=n.length<2?"pick a name first (2-15 letters or numbers)":"try a different name";inp.focus();return false}
  ME.name=n;store.set("scorillion-pickup-name",n);return true}
function render(){if(!$("pk_home"))return;
  if(!CH||!S){if(!CH)view("home");else view("wait");return}
  const link=location.origin+location.pathname+"#run-"+CODE, meIn=S.players&&S.players.some(p=>p.id===ME.id);
  if(S.ph==="lobby"){view("room");$("pkCode").textContent=CODE;$("pkLink").textContent=link.replace(/^https?:\/\//,"");
    const pl=S.players||[];$("pkCount").textContent=`ON THE COURT · ${pl.length}/${PK.MAX}`;
    $("pkList").innerHTML=pl.map(p=>`<li><span>${esc(p.n)}${p.id===S.host?" (host)":""}${p.id===ME.id?" · you":""}</span><span class="b">${esc(p.b?p.b+" · ":"")}${p.r||1000}</span></li>`).join("")+
      (pl.length<PK.MAX?`<li class="open"><span>open spot</span><span></span></li>`:"");
    $("pkMix").innerHTML=Object.keys(MIX).map(k=>`<button type="button" data-mix="${k}" class="${S.mix===k?"on":""}"${HOST?"":" disabled"}>${MIX_NAME[k]}</button>`).join("");
    $("pkTip").hidden=!HOST;$("pkTip").disabled=pl.length<2;
    $("pkTipNote").textContent=HOST?(pl.length<2?"need at least 2 players. send the link":S.pub&&S.autoAt?"public run · tips off on its own when the clock runs out":"tip off when everyone's in")
      :S.pub?"public run · tips off once enough people are in":"waiting for the host to tip off";
    $("pkPub").textContent=S.pub?"PUBLIC RUN":"PRIVATE RUN";
    tickUi();return}
  if(S.ph==="loading"||S.ph==="play"){view("game");
    const p=S.players[S.turn]||{},mine=p.id===ME.id&&S.ph==="play";
    $("pkQn").textContent=`QUESTION ${S.qn||1}`;
    if(S.qn&&S.qn!==lastQn){const first=!lastQn;lastQn=S.qn;if(!first||S.qn>1)flashQ()}$("pkLap").textContent=(S.lap||1)>=PK.OT_LAP?"OVERTIME":`LAP ${S.lap||1}`;$("pkLap").classList.toggle("ot",(S.lap||1)>=PK.OT_LAP);
    $("pkLabel").textContent=S.q?String(S.q.label||"").toUpperCase():"";$("pkQ").textContent=S.ph==="loading"?"next question coming up…":S.q?S.q.q:"";
    $("pkCourt").innerHTML=S.players.map((x,i)=>`<div class="p${i===S.turn&&S.ph==="play"?" on":""}${x.out?" out":""}${x.id===ME.id?" me":""}">${i===S.turn&&S.ph==="play"?`<span class="ball">🏀</span>`:""}<span class="nm">${esc(x.n)}</span><span class="pt">${x.p}</span><span class="f">${[0,1,2].map(k=>`<i class="${k<x.f?"x":""}"></i>`).join("")}</span></div>`).join("");
    $("pkFeed").innerHTML=(S.feed||[]).slice().reverse().map(f=>`<div class="${esc(f.c)}"${/^t\d$/.test(f.c)?` style="color:${TCOL[+f.c[1]]}"`:""}>${esc(f.t)}</div>`).join("")||`<div class="dim">tip off. first one up has the rock</div>`;
    const said=S.said||[];$("pkSaidH").textContent=`ALREADY SAID · ${said.length}`;
    $("pkSaid").innerHTML=said.slice().reverse().map(x=>`<span>${esc(x.n)}</span>`).join("");
    const inp=$("pkIn");$("pkTurn").textContent=!meIn?"you're watching · you're in the next run":mine?"YOU'VE GOT THE ROCK":`${p.n||""} has the rock`;
    $("pkTurn").classList.toggle("mine",mine);$("pkBar").classList.toggle("mine",mine);
    inp.disabled=!mine||waiting;$("pkShoot").disabled=!mine||waiting;inp.placeholder=mine?"your answer…":"not your turn";
    if(!mine){inp.value="";$("pkPill").hidden=true}
    tickUi();return}
  if(S.ph==="final"){view("final");const f=S.fin||{},by=id=>S.players.find(p=>p.id===id);
    const w=by(f.w),m=by(f.mvp);$("pkWin").textContent=w?(w.id===ME.id?"🏆 YOU":"🏆 "+w.n.toUpperCase()):"NOBODY";
    $("pkMvp").textContent=m?`${m.id===ME.id?"you":m.n} · ${m.p}`:"nobody scored";
    const rows=S.players.slice().sort((a,b)=>(a.out-b.out)||(b.p-a.p));
    $("pkBox").innerHTML=rows.map(p=>`<li class="${p.id===ME.id?"me":""}"><span>${esc(p.n)}</span><span>${p.p} · ${p.out?(p.left?"left":"fouled out"):p.f+" foul"+(p.f===1?"":"s")}</span></li>`).join("");
    const d=f.deep;$("pkDeep").innerHTML=d?`<span style="color:${TCOL[d.t]}">${TIERS[d.t].emoji} ${esc(d.n)}</span> · ${esc(TIERS[d.t].name.toLowerCase())} · ${esc(d.by)}`:"no hits this run";
    const rr=rateRun(S)||lastRate;if(rr&&rr.gid!==S.gid)rr.gid=S.gid;lastRate=rr;
    $("pkRateD").innerHTML=rr&&S.players.some(p=>p.id===ME.id)?`your rating <b>${rr.r.toLocaleString()}</b> <span class="${rr.last>=0?"up":"dn"}">${rr.last>=0?"+":""}${rr.last}</span>${rr.bonus?` · rare-answer bonus +${rr.bonus}`:""}`:"";
    $("pkAgain").hidden=!HOST;$("pkAgainNote").textContent=HOST?"":"the host can run it back";return}
}
// Sarah, Dec 18: make a new question impossible to miss: a NEW QUESTION banner drops over the card and the card glows
let lastQn=0,lastRate=null;
function flashQ(){const b=$("pkNewQ"),c=$("pkCard");if(!b)return;b.textContent=`NEW QUESTION · #${S.qn}`;
  b.classList.remove("on");c.classList.remove("glow");void b.offsetWidth;b.classList.add("on");c.classList.add("glow");
  clearTimeout(flashQ._t);flashQ._t=setTimeout(()=>{b.classList.remove("on");c.classList.remove("glow")},2600);try{APP.buzz(3)}catch(e){}}
function tickUi(){if(uiTimer)return;uiTimer=setInterval(()=>{if(!S){clearInterval(uiTimer);uiTimer=null;return}
  if(S.ph==="play"){const rem=Math.max(0,deadline-performance.now()),s=Math.ceil(rem/1000);$("pkClock").textContent=s;$("pkClock").classList.toggle("hot",s<=3);
    const tot=Math.max(PK.CLOCK_MIN,PK.CLOCK0-((S.lap||1)-1))*1000;$("pkBarT").style.width=Math.min(100,rem/tot*100)+"%"}
  else if(S.ph==="lobby"&&S.autoAt){const s=Math.max(0,Math.ceil(((S.auto||0)-(Date.now()-(S._rx||Date.now())))/1000));$("pkTipNote").textContent=`public run · tip off in ${s}s unless the host goes first`}},100)}
function shareText(){const f=S&&S.fin||{},meP=S&&S.players.find(p=>p.id===ME.id);const won=f.w===ME.id;
  const n=S?S.players.length:0;return `${won?"i won":"just played"} a scorillion pickup game${n?` (${n} players)`:""}${meP?`, ${meP.p} pts`:""}. run it back: ${location.origin+location.pathname}#run-${CODE}`}
async function copy(t,btn){try{await navigator.clipboard.writeText(t);const o=btn.textContent;btn.textContent="COPIED";setTimeout(()=>btn.textContent=o,1400)}catch(e){prompt("copy this:",t)}}

function build(){const pg=$("pickPage");if(!pg||$("pk_home"))return;
  const css=document.createElement("style");css.textContent=`
#pickPage .pk-h{font-family:var(--f-logo);color:var(--amber);font-size:20px;text-align:center;letter-spacing:.08em;margin:0 0 6px}
#pickPage .pk-sub{text-align:center;color:var(--dim);font-size:20px;margin:0 0 16px;line-height:1.15}
#pickPage .pk-box{border:2px solid #24345e;background:rgba(16,26,49,.92);padding:12px 14px;margin:0 6px 12px}
#pickPage .pk-k{font-family:var(--f-logo);font-size:10px;color:var(--dim);letter-spacing:.12em;margin-bottom:6px}
#pickPage input{width:100%;box-sizing:border-box;font-family:var(--f-px);font-size:24px;background:#0b1124;color:var(--chalk);border:3px solid var(--amber);padding:10px 12px;outline:none}
#pickPage .pk-row{display:flex;gap:8px;margin:0 6px 12px}.pk-row input{flex:1}
#pickPage .pk-row{align-items:stretch}#pickPage .pk-row .btn{margin:0;width:auto;font-size:18px}
/* Sarah, Dec 18: JOIN and SHOOT sit flush with their boxes: same height, same yellow outline, no drop shadow */
#pickPage .pk-row .btn,#pickPage .pk-form .btn{box-shadow:none;border:3px solid var(--amber);background:#0b1124;height:auto;min-height:0;padding:0 16px;display:flex;align-items:center;justify-content:center;flex:0 0 96px;width:96px;letter-spacing:.14em;transform:none}
#pickPage .pk-row .btn:hover,#pickPage .pk-form .btn:hover{background:var(--panel-2)}
#pickPage .pk-row .btn:active,#pickPage .pk-form .btn:active{transform:none;box-shadow:none;background:var(--amber);color:var(--ink)}
#pickPage .pk-form .btn:disabled{border-color:#24345e}
#pickPage .pk-row input,#pickPage .pk-form input{height:52px}#pickPage .pk-clock{height:52px;box-sizing:border-box}
#pickPage .btn.pk-find{background:var(--turf);color:var(--ink);text-shadow:none}
#pickPage .btn small{display:block;font-size:15px;letter-spacing:.06em;text-transform:none;opacity:.8;margin-top:4px}
#pickPage .pk-msg{min-height:22px;text-align:center;color:var(--red);font-size:20px;margin:4px 6px 8px}
#pickPage ol.pk-how{margin:0;padding-left:22px;font-size:20px;line-height:1.2}#pickPage ol.pk-how li{margin-bottom:6px}
#pickPage .pk-code{font-family:var(--f-logo);font-size:42px;color:var(--amber);letter-spacing:.18em;text-align:center;margin:8px 0 4px;text-shadow:3px 3px 0 var(--red)}
#pickPage .pk-link{text-align:center;color:var(--dim);font-size:19px;margin-bottom:12px;word-break:break-all}
#pickPage ul.pk-list{list-style:none;margin:0;padding:0}#pickPage ul.pk-list li{display:flex;justify-content:space-between;font-size:22px;padding:6px 0;border-bottom:1px dashed #24345e}
#pickPage ul.pk-list li:last-child{border:0}#pickPage ul.pk-list .b{color:var(--t4);font-size:16px;letter-spacing:.08em}#pickPage ul.pk-list li.open{color:var(--faint)}
#pickPage .pk-mix{display:flex;gap:6px}#pickPage .pk-mix button{flex:1;font-family:var(--f-px);font-size:18px;background:#0b1124;color:var(--dim);border:2px solid #24345e;padding:6px 2px;cursor:pointer}
#pickPage .pk-mix button.on{color:var(--ink);background:var(--amber);border-color:var(--amber)}#pickPage .pk-mix button:disabled{cursor:default}
#pickPage .pk-note{text-align:center;color:var(--dim);font-size:18px;margin:-4px 6px 10px}
#pickPage .pk-top{display:flex;justify-content:space-between;margin:0 6px 8px}
#pickPage .pk-card{position:relative;transition:border-color .3s,box-shadow .3s}
#pickPage .pk-card.glow{border-color:var(--amber);box-shadow:0 0 22px rgba(255,200,58,.55)}
#pickPage .pk-newq{position:absolute;left:-2px;right:-2px;top:-2px;transform:translateY(-100%);background:var(--amber);color:var(--ink);font-family:var(--f-logo);font-size:13px;letter-spacing:.12em;text-align:center;padding:8px 4px;opacity:0;pointer-events:none}
#pickPage .pk-newq.on{animation:pkNewQ 2.6s ease forwards}
@keyframes pkNewQ{0%{opacity:0;transform:translateY(-60%)}10%{opacity:1;transform:translateY(-100%)}80%{opacity:1}100%{opacity:0}}
#pickPage .pk-feed .new{color:var(--amber)}
#pickPage .pk-rate{text-align:center;font-size:20px;color:var(--dim);margin:-6px 6px 14px}#pickPage .pk-rate b{color:var(--amber);font-weight:400}
#pickPage .pk-rate .up{color:var(--turf)}#pickPage .pk-rate .dn{color:var(--red)}
#pickPage .pk-q{font-size:26px;line-height:1.1;margin-top:4px}#pickPage .pk-lab{font-family:var(--f-logo);font-size:10px;color:var(--red);letter-spacing:.14em}
#pickPage .pk-court{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:16px 6px 10px}
#pickPage .pk-court .p{position:relative;border:2px solid #24345e;background:#0b1124;text-align:center;padding:6px 2px 5px;font-size:18px;line-height:1.05;min-width:0}
#pickPage .pk-court .p .nm{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#pickPage .pk-court .p .pt{display:block;color:var(--amber);font-size:16px}
#pickPage .pk-court .p.on{border-color:var(--ball);box-shadow:0 0 14px rgba(240,122,36,.55)}#pickPage .pk-court .p.me .nm{color:var(--amber)}
#pickPage .pk-court .p.out{opacity:.35}#pickPage .pk-court .ball{position:absolute;top:-13px;left:50%;transform:translateX(-50%);font-size:18px}
#pickPage .pk-court .f{display:flex;justify-content:center;gap:3px;margin-top:3px}#pickPage .pk-court .f i{width:9px;height:9px;background:#24345e;display:block}#pickPage .pk-court .f i.x{background:var(--red)}
#pickPage .pk-feed{font-size:19px;line-height:1.3;min-height:60px}#pickPage .pk-feed .brick{color:var(--brick-lit)}#pickPage .pk-feed .out,#pickPage .pk-feed .bad{color:var(--red)}#pickPage .pk-feed .dim{color:var(--faint)}
#pickPage .pk-feed>div:first-child{color:var(--chalk)}
#pickPage .pk-said{display:flex;flex-wrap:wrap;gap:5px;max-height:120px;overflow:hidden}#pickPage .pk-said span{font-size:17px;border:1px solid #2b3c68;padding:0 6px;color:var(--dim)}
#pickPage .pk-bar{position:sticky;bottom:calc(var(--ez-anchor-bottom-h,0px) + 8px);margin:14px 6px 0;padding:10px;background:rgba(6,10,22,.96);border:2px solid #24345e}
#pickPage .pk-bar.mine{border-color:var(--ball)}
#pickPage .pk-turn{font-family:var(--f-logo);font-size:10px;letter-spacing:.12em;color:var(--dim);margin-bottom:8px}#pickPage .pk-turn.mine{color:var(--ball)}
#pickPage .pk-form{display:flex;gap:8px;align-items:stretch}
#pickPage .pk-clock{font-family:var(--f-logo);font-size:26px;color:var(--red);background:#090205;border:2px solid #3a1418;min-width:62px;display:flex;align-items:center;justify-content:center;text-shadow:0 0 10px rgba(255,90,78,.6)}
#pickPage .pk-clock.hot{animation:pkHot .5s steps(2) infinite}@keyframes pkHot{50%{opacity:.4}}
#pickPage .pk-form input{flex:1;min-width:0}#pickPage .pk-form input:disabled{border-color:#24345e;opacity:.7}
#pickPage .pk-form .btn{margin:0;width:auto;font-size:16px;padding:8px 12px}#pickPage .pk-form .btn:disabled{opacity:.4;cursor:default}#pickPage .pk-top .ot{color:var(--red)}
#pickPage .pk-tb{height:4px;background:#1a2440;margin-top:8px}#pickPage .pk-tb i{display:block;height:100%;background:var(--turf);width:100%}
#pickPage .pk-pill{font-size:18px;margin-bottom:8px;color:var(--amber)}#pickPage .pk-pill.bad{color:var(--red)}
#pickPage .pk-big{font-family:var(--f-logo);font-size:20px;color:var(--amber);text-align:center;margin-top:6px;line-height:1.4}
#pickPage .pk-final .pk-k{text-align:center}
#pickPage ol.pk-bs{list-style:none;margin:0;padding:0}#pickPage ol.pk-bs li{display:flex;justify-content:space-between;font-size:21px;padding:5px 0;border-bottom:1px dashed #24345e}#pickPage ol.pk-bs li.me{color:var(--amber)}
#pickPage .pk-two{display:flex;gap:10px;margin:0 6px}#pickPage .pk-two .btn{flex:1;margin:4px 0 12px;width:auto;font-size:18px}
#pickPage .pk-leave{display:block;margin:6px auto 0;background:none;border:0;color:var(--faint);font-family:var(--f-px);font-size:18px;letter-spacing:.12em;cursor:pointer}
`;document.head.appendChild(css);
  pg.querySelector(".lbp").innerHTML=`
<div id="pk_home">
  <h2 class="pk-h">PICKUP GAME</h2>
  <p class="pk-sub">pass the rock before the shot clock hits 0.<br>last one on the court wins.</p>
  <p class="pk-rate" id="pkMyRate"></p>
  <div class="pk-box"><div class="pk-k">YOUR NAME</div><input id="pkName" maxlength="15" placeholder="pick a name" autocapitalize="none" autocomplete="off" spellcheck="false"></div>
  <button class="btn go pk-find" type="button" id="pkFind">FIND A RUN<small>jump into an open game with 2-6 people</small></button>
  <button class="btn go" type="button" id="pkStart">START A RUN<small>private room, send your friends the link</small></button>
  <form class="pk-row" id="pkJoinF"><input id="pkJoinC" maxlength="4" placeholder="enter code" autocapitalize="characters" autocomplete="off" spellcheck="false"><button class="btn" type="submit">JOIN</button></form>
  <p class="pk-msg" id="pkMsg" aria-live="polite"></p>
  <div class="pk-box"><div class="pk-k">HOW IT WORKS</div><ol class="pk-how">
    <li>you've got the rock: answer before the shot clock hits 0, then it passes.</li>
    <li>wrong, repeat or too slow = a foul. 3 fouls and you foul out.</li>
    <li>a sleeper or 🐐 answer is an and-one. it wipes a foul.</li>
    <li>the shot clock gets a second shorter every lap. no lap limit, but from lap 10 on it's overtime: your next foul and you're out.</li>
    <li>last one on the court wins.</li>
    <li>your rating goes up when you finish high and hit rare answers, and down when you go out early.</li></ol></div>
</div>
<div id="pk_wait" hidden><p class="pk-sub" id="pkWaitMsg">walking into the gym…</p></div>
<div id="pk_room" hidden>
  <h2 class="pk-h" id="pkPub">YOUR RUN</h2>
  <div class="pk-code" id="pkCode"></div><div class="pk-link" id="pkLink"></div>
  <div class="pk-two"><button class="btn" type="button" id="pkCopy">COPY LINK</button><button class="btn" type="button" id="pkText">SEND IT</button></div>
  <div class="pk-box"><div class="pk-k" id="pkCount">ON THE COURT</div><ul class="pk-list" id="pkList"></ul></div>
  <div class="pk-box"><div class="pk-k">QUESTIONS</div><div class="pk-mix" id="pkMix"></div></div>
  <button class="btn go pk-find" type="button" id="pkTip">TIP OFF</button>
  <p class="pk-note" id="pkTipNote"></p>
  <button class="pk-leave" type="button" data-pkleave>LEAVE</button>
</div>
<div id="pk_game" hidden>
  <div class="pk-top pk-k"><span id="pkQn">QUESTION 1</span><span id="pkLap">LAP 1</span></div>
  <div class="pk-box pk-card" id="pkCard"><div class="pk-newq" id="pkNewQ" aria-live="assertive"></div><div class="pk-lab" id="pkLabel"></div><div class="pk-q" id="pkQ"></div></div>
  <div class="pk-court" id="pkCourt"></div>
  <div class="pk-box pk-feed" id="pkFeed" aria-live="polite"></div>
  <div class="pk-box"><div class="pk-k" id="pkSaidH">ALREADY SAID</div><div class="pk-said" id="pkSaid"></div></div>
  <div class="pk-bar" id="pkBar">
    <div class="pk-turn" id="pkTurn"></div>
    <div class="pk-pill" id="pkPill" hidden></div>
    <form class="pk-form" id="pkForm" autocomplete="off"><div class="pk-clock" id="pkClock">12</div>
      <input id="pkIn" type="text" placeholder="your answer…" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="go" aria-label="your answer">
      <button class="btn" id="pkShoot" type="submit">SHOOT</button></form>
    <div class="pk-tb"><i id="pkBarT"></i></div>
  </div>
  <button class="pk-leave" type="button" data-pkleave>LEAVE</button>
</div>
<div id="pk_final" class="pk-final" hidden>
  <h2 class="pk-h">FINAL</h2>
  <div class="pk-box"><div class="pk-k">LAST ONE ON THE COURT</div><div class="pk-big" id="pkWin"></div></div>
  <p class="pk-rate" id="pkRateD"></p>
  <div class="pk-box"><div class="pk-k">MVP · MOST POINTS</div><div class="pk-big" id="pkMvp"></div></div>
  <div class="pk-box"><div class="pk-k" style="text-align:left">BOX SCORE</div><ol class="pk-bs" id="pkBox"></ol></div>
  <div class="pk-box"><div class="pk-k" style="text-align:left">DEEPEST CUT OF THE RUN</div><div style="font-size:21px" id="pkDeep"></div></div>
  <div class="pk-two"><button class="btn pk-find" type="button" id="pkAgain">RUN IT BACK</button><button class="btn" type="button" id="pkShare">SHARE</button></div>
  <p class="pk-note" id="pkAgainNote"></p>
  <button class="pk-leave" type="button" data-pkleave>LEAVE</button>
</div>`;
  $("pkName").value=ME.name;
  $("pkFind").onclick=()=>findRun();
  $("pkStart").onclick=()=>startRun(false);
  $("pkJoinF").onsubmit=e=>{e.preventDefault();if(!nameOK())return;const c=$("pkJoinC").value.trim().toUpperCase();
    if(!/^[A-Z]{4}$/.test(c)){$("pkMsg").textContent="codes are 4 letters";return}openRoom(c,{})};
  $("pkCopy").onclick=e=>copy(location.origin+location.pathname+"#run-"+CODE,e.target);
  $("pkText").onclick=e=>{const t=`come play scorillion pickup with me: ${location.origin+location.pathname}#run-${CODE}`;
    if(navigator.share)navigator.share({text:t}).catch(()=>{});else copy(t,e.target)};
  $("pkMix").onclick=e=>{const b=e.target.closest("button[data-mix]");if(!b||!HOST||!S||S.ph!=="lobby")return;S.mix=b.dataset.mix;push();render()};
  $("pkTip").onclick=()=>tipOff();
  $("pkForm").onsubmit=shoot;
  $("pkAgain").onclick=()=>runItBack();
  $("pkShare").onclick=e=>{const t=shareText();if(navigator.share)navigator.share({text:t}).catch(()=>{});else copy(t,e.target)};
  pg.querySelectorAll("[data-pkleave]").forEach(b=>b.onclick=async()=>{await leave();view("home");$("pkMsg").textContent=""});
}

window.PICKUP={
  // called by route() whenever #pickup or #run-CODE opens
  open(code){build();ME.badge=myBadge();{const R=myRating();$("pkMyRate").innerHTML=`your rating <b>${R.r.toLocaleString()}</b> · ${R.g} run${R.g===1?"":"s"} · ${R.w} win${R.w===1?"":"s"}`}
    if(code&&/^[A-Z]{4}$/.test(code)){if(CH&&CODE===code){render();return}
      if(!okName(ME.name)){view("home");$("pkJoinC").value=code;$("pkMsg").textContent="pick a name, then tap JOIN";$("pkName").focus();return}
      openRoom(code,{});return}
    if(!CH){view("home");$("pkMsg").textContent=""}else render()},
  close(){if(CH||GYM)leave(true)},
  _dbg:()=>({S,HOST,CODE,PRES})};
})();
