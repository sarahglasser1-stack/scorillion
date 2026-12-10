/* Shareable result card (Sarah, Dec 8). Draws a spoiler-free summary of a finished game on a canvas:
   score, rank, height, the 7-round climb, tier tally, gem. No prompts, no answers.
   fmt "story" = 1080x1920 (9:16, what the game uses), "wide" = 1920x1080 (16:9, kept for later). */
(function(){
const C={bg:"#0c1433",deep:"#060a16",chalk:"#f2eedf",dim:"#8d97b5",faint:"#4b5677",amber:"#ffc83a",red:"#ff5a4e",shadow:"#3a0d12",
  tiers:["#93a2c1","#7be0fb","#ec5f59","#ff9f43","#c3a8ff","#f8d377"],brick:"#3d4f6e"};
const PX='"Press Start 2P", monospace', VT='"VT323", monospace';
function ls(ctx,v){if("letterSpacing" in ctx)ctx.letterSpacing=v+"px"}
function stack(ctx,txt,x,y,d){ // the logo's stacked red shadow
  ctx.fillStyle=C.shadow;ctx.fillText(txt,x+3*d,y+3*d);ctx.fillStyle=C.red;ctx.fillText(txt,x+2*d,y+2*d);ctx.fillText(txt,x+d,y+d);
  ctx.fillStyle=C.amber;ctx.fillText(txt,x,y)}
function bg(ctx,W,H){
  ctx.fillStyle=C.bg;ctx.fillRect(0,0,W,H);
  const g=ctx.createRadialGradient(W/2,H*1.05,0,W/2,H*1.05,Math.max(W,H)*.6);
  g.addColorStop(0,"rgba(255,200,58,.16)");g.addColorStop(1,"rgba(255,200,58,0)");ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
  ctx.fillStyle="rgba(255,255,255,.025)";for(let y=0;y<H;y+=4)ctx.fillRect(0,y,W,1); // scanlines
}
// the climb: one bar per round, taller = rarer, colored by tier, brick = slate stub
function climb(ctx,rs,x,y,w,h,emoji){
  const n=rs.length,gap=w/n,bw=Math.min(gap*.46,96);
  rs.forEach((r,i)=>{const cx=x+gap*i+gap/2,miss=r.tier<0,bh=miss?h*.04:h*(.1+.9*Math.sqrt(r.pts/100));
    const col=miss?C.brick:C.tiers[r.tier];
    ctx.fillStyle="rgba(0,0,0,.35)";ctx.fillRect(cx-bw/2+6,y+h-bh+6,bw,bh);
    ctx.fillStyle=col;ctx.fillRect(cx-bw/2,y+h-bh,bw,bh);
    ctx.fillStyle="rgba(255,255,255,.22)";ctx.fillRect(cx-bw/2,y+h-bh,bw,Math.min(8,bh)); // pixel highlight
    ctx.textAlign="center";ctx.fillStyle="#fff";ctx.font=`${Math.round(bw*.62)}px ${VT}`;ctx.fillText(r.e,cx,y+h-bh-bw*.28);
    ctx.fillStyle=C.dim;ctx.font=`${Math.round(bw*.5)}px ${VT}`;ctx.fillText(String(i+1),cx,y+h+bw*.55)});
  ctx.fillStyle=C.faint;ctx.fillRect(x,y+h+2,w,3);
}
// one or two short lines under the score: the gem if they found it, then how many rounds landed
function lines(d){const rs=d.results,hit=rs.filter(r=>r.tier>=0).length,b=rs.length-hit,best=Math.max(...rs.map(r=>r.tier)),out=[];
  if(best===5)out.push({c:C.tiers[5],t:`${rs.find(r=>r.tier===5).e} found the one in a scorillion`});
  else if(best>=0)out.push({c:C.tiers[best],t:`${rs.find(r=>r.tier===best).e} best: ${d.tierNames[best]}`});
  out.push({c:C.dim,t:b?`${hit} of ${rs.length} on the board · ${b} brick${b>1?"s":""}`:`${hit} for ${rs.length}. no bricks.`});return out}
function draw(cv,d,fmt){
  const story=fmt==="story",W=story?1080:1920,H=story?1920:1080;cv.width=W;cv.height=H;
  const ctx=cv.getContext("2d");ctx.imageSmoothingEnabled=false;ctx.textBaseline="alphabetic";bg(ctx,W,H);
  const M=story?80:96;
  // header
  const top=story?250:M+44;
  ctx.textAlign="left";ctx.font=`${story?44:40}px ${PX}`;ls(ctx,1);stack(ctx,"SCORILLION",M,top,2);ls(ctx,0);
  ctx.textAlign="right";ctx.fillStyle=C.dim;ctx.font=`${story?44:42}px ${VT}`;ls(ctx,4);ctx.fillText(d.label,W-M,top-4);ls(ctx,0);
  const L=lines(d);
  if(story){
    ctx.textAlign="center";ctx.fillStyle=C.amber;ctx.font=`36px ${PX}`;ctx.fillText("final",W/2,420);
    const big=d.total>=1000?150:180;ctx.font=`${big}px ${PX}`;const sw=ctx.measureText(d.total.toLocaleString()).width;
    ctx.font=`60px ${VT}`;const pw=ctx.measureText("pts").width;const x0=W/2-sw/2-9; // the number itself sits dead center (Sarah, Dec 8); -9 evens out the red shadow; "pts" hangs off its right
    ctx.textAlign="left";ctx.font=`${big}px ${PX}`;stack(ctx,d.total.toLocaleString(),x0,620,6);
    ctx.fillStyle=C.amber;ctx.font=`60px ${VT}`;ctx.fillText("pts",x0+sw+24,620);
    chip(ctx,d.rank,W/2,680,"center",48);
    ctx.textAlign="center";ctx.fillStyle=C.chalk;ctx.font=`50px ${VT}`;ctx.fillText(d.height,W/2,830);
    climb(ctx,d.results,M+20,940,W-2*M-40,420);
    ctx.textAlign="center";L.forEach((l,i)=>{ctx.fillStyle=l.c;ctx.font=`${i?46:58}px ${VT}`;ctx.fillText(l.t,W/2,1520+i*76)});
    footer(ctx,W,H,M,d);return}
  // wide: score block left, climb right
  ctx.textAlign="left";ctx.fillStyle=C.amber;ctx.font=`32px ${PX}`;ctx.fillText("final",M,290);
  const big=d.total>=1000?140:170;ctx.font=`${big}px ${PX}`;const sw=ctx.measureText(d.total.toLocaleString()).width;
  stack(ctx,d.total.toLocaleString(),M,500,6);ctx.textAlign="left";ctx.fillStyle=C.amber;ctx.font=`60px ${VT}`;ctx.fillText("pts",M+sw+24,500);
  chip(ctx,d.rank,M,560,"left",44);
  ctx.textAlign="left";ctx.fillStyle=C.chalk;ctx.font=`48px ${VT}`;ctx.fillText(d.height,M,710);
  L.forEach((l,i)=>{ctx.fillStyle=l.c;ctx.font=`${i?42:52}px ${VT}`;ctx.fillText(l.t,M,820+i*66)});
  climb(ctx,d.results,1010,250,W-1010-M,640);
  footer(ctx,W,H,M,d);
}
function chip(ctx,txt,x,y,al,sz){ctx.font=`${sz}px ${VT}`;ls(ctx,6);const w=ctx.measureText(txt).width+44,h=sz+18,x0=al==="center"?x-w/2:x;
  ctx.fillStyle=C.amber;ctx.fillRect(x0,y,w,h);ctx.fillStyle="#03050c";ctx.textAlign="center";ctx.fillText(txt,x0+w/2+3,y+sz*.82+6);ls(ctx,0)}
function footer(ctx,W,H,M,d){const y=W>H?H-M+10:H-250;ctx.font=`${W>H?40:44}px ${VT}`;ls(ctx,4);ctx.fillStyle=C.dim;
  ctx.textAlign="left";ctx.fillText(d.foot||"@scorillion",M,y);ctx.textAlign="right";ctx.fillStyle=C.amber;ctx.fillText("scorillion.io",W-M,y);ls(ctx,0)}
window.ShareCard={draw,
  async ready(){try{await Promise.all([document.fonts.load(`40px ${PX}`),document.fonts.load(`40px ${VT}`)])}catch(e){}},
  blob(cv){return new Promise(r=>cv.toBlob(r,"image/png"))}};
})();
