// Writes build/slates.json: the prompt ids of each daily game from launch, using the game's own slateFor().
// Run from the repo root after build.py: node build/slates.js [days=150]. Needs Playwright (preinstalled in the cloud env).
const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');
const root=path.join(__dirname,'..','site'),days=+(process.argv[2]||150);
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]).replace(/\/$/,'/index.html'));
  if(!f.startsWith(root)||!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'Content-Type':f.endsWith('.html')?'text/html':'application/json'});fs.createReadStream(f).pipe(r)});
srv.listen(0,async()=>{const b=await chromium.launch();const p=await b.newPage();await p.route(/^https?:\/\/(?!127\.0\.0\.1)/,r=>r.abort());
  await p.goto(`http://127.0.0.1:${srv.address().port}/`);
  const out=await p.evaluate(async n=>{await loadIndex();const o=[];for(let d=0;d<n;d++)o.push(slateFor(d).map(x=>x.id));return o},days);
  fs.writeFileSync(path.join(__dirname,'slates.json'),JSON.stringify(out));console.log('wrote',out.length,'days');await b.close();srv.close()});
