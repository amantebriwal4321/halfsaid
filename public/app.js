const $ = s => document.querySelector(s);
const FIELDS = [["category","Category"],["colour","Colour"],["size","Size"],["brand","Brand"],["max_price","Budget"]];
const COLOURS = {black:"#111",navy:"#1f2f5c",grey:"#7d8590",blue:"#2f6fff",white:"#f2f2f2",olive:"#6b7a2e",red:"#d33",maroon:"#7a1f2b",green:"#2e9e5b",beige:"#d9c7a3",brown:"#7a4e2d",yellow:"#f2c230",pink:"#ff7eb6",tan:"#c49a6c",gold:"#d4af37",silver:"#c0c0c0"};
const ICON = {"running shoes":"👟",sneakers:"👟","t-shirts":"👕",shirts:"👔",dresses:"👗",kurtas:"🥻",hoodies:"🧥","track pants":"👖",jeans:"👖",jackets:"🧥",sandals:"🩴",backpacks:"🎒",caps:"🧢",headphones:"🎧",watches:"⌚",wallets:"👛"};
const PRESETS = [
  ["Plain","I'd like navy blue Loomsy sneakers size six, under 7500"],
  ["Correction","hey, do you have any black oops, grey size M hooded sweatshirt by Urbanyx, for under 1.1k for the gym"],
  ["Late constraint","can you find me navy trackpants within 2k, Zentrail brand, one more thing, large for office"],
  ["Hinglish","bhaiya, dikhao olive Urbanyx jacket size S dhai hazaar tak chahiye please"],
  ["Number words","get me Kudova green running sneakers for under two thousand five hundred, size 6 UK, wait, I meant size 8 UK as a gift"],
  ["Unseen words","could you pull up Pacevo trainers in red, size nine, nothing above five grand"],
];
let timer = null, run = null, shown = new Set();

function knobs(){return {max_searches:+$("#lim").value, threshold:+$("#thr").value/100, confirm:$("#conf").value}}
$("#lim").oninput = e => $("#limv").textContent = e.target.value;
$("#thr").oninput = e => {$("#thrv").textContent=(e.target.value/100).toFixed(2); $("#thrmark").style.left=e.target.value+"%"};

PRESETS.forEach(([n,t])=>{const b=document.createElement("button");b.innerHTML=`<b>${n}</b>${t.length>46?t.slice(0,46)+"…":t}`;b.onclick=()=>{$("#q").value=t;play()};$("#presets").appendChild(b)});

function chips(step, prevVals){
  const f = (step&&step.filters)||{}, open = new Set((step&&step.open)||[]);
  $("#chips").innerHTML = FIELDS.map(([k,l])=>{
    const v=f[k]; const dead=(prevVals[k]||[]).filter(x=>x!==v);
    const shown = v==null?"<b style='color:var(--mut)'>–</b>":`<b>${k==="max_price"?"≤ ₹"+Number(v).toLocaleString("en-IN"):v}</b>`;
    return `<div class="chip ${v!=null?"on":""} ${open.has(k)&&v!=null?"open":""}" style="color:var(--c-${k})"><span>${l}</span>${dead.slice(-1).map(d=>`<s>${k==="max_price"?"₹"+d:d}</s>`).join("")}${shown}</div>`}).join("");
}

function prodCard(p, win){
  const sw = COLOURS[p.colour]||"#444";
  const fresh = !shown.has(p.product_id); shown.add(p.product_id);
  return `<div class="prod ${win?"win":""} ${fresh?"new":""}"><div class="sw" style="background:${sw}">${ICON[p.category]||"🛍"}</div><div><b>${p.title}</b><small>${p.product_id} · ${p.size?("size "+p.size+" · "):""}${p.brand}</small></div><div class="pr">₹${p.price.toLocaleString("en-IN")}</div></div>`;
}

function render(i){
  const st = run.steps[i], words = run.words;
  // word classes from the mentions seen so far
  const cls = words.map(()=>[]);
  const lastByField = {};
  st.mentions.forEach(([f,v,s,e])=>{lastByField[f]=e});
  st.mentions.forEach(([f,v,s,e])=>{for(let k=Math.max(0,s);k<=e;k++){cls[k].push("f-"+f); if(lastByField[f]!==e) cls[k].push("dead")}});
  (st.corrections||[]).forEach(([s,e])=>{for(let k=s;k<=e;k++) cls[k].push("corr")});
  const cw = run.commit_word ? run.commit_word-1 : -1;
  $("#stream").innerHTML = words.slice(0,i+1).map((w,k)=>`<span class="w ${cls[k].join(" ")} ${k===i?"new":""} ${k===cw&&i>=cw?"commit":""} ${cw>=0&&k>cw?"after":""}">${w}</span>`).join("");
  const prev = {}; run.steps.slice(0,i+1).forEach(s=>Object.entries(s.filters).forEach(([k,v])=>{(prev[k]=prev[k]||[]); if(!prev[k].includes(v)) prev[k].push(v)}));
  chips(st, prev);
  $("#confv").textContent = st.confidence.toFixed(2);
  $("#confbar").style.width = Math.min(100, st.confidence*100)+"%";
  $("#cands").textContent = st.candidates==null?"–":st.candidates;
  $("#srch").textContent = st.searches;
  const label = {wait:"listening",armed:"armed",commit:"SHOWN ⚡",hold:"shown"}[st.decision]||st.decision;
  $("#state").textContent = st.pending_correction?"correcting":(st.open_phrase?"half a phrase":label);
  const top = (st.top||[]).map(id=>run.products[id]).filter(Boolean);
  if(!top.length){$("#shelf").innerHTML = `<div class="empty">${st.candidates===0?"Nothing fits yet. Waiting.":"The shelf fills after the first category word."}</div>`}
  else{
    const committed = st.decision==="commit"||st.decision==="hold";
    $("#shelf").innerHTML = top.slice(0,4).map(p=>prodCard(p, committed && p.product_id===run.committed)).join("") + (st.candidates>4?`<div class="more">+ ${st.candidates-4} more on the shelf</div>`:"");
  }
}

function verdict(){
  const n = run.words.length, cw = run.commit_word, fin = run.products[run.final];
  let html;
  if(cw && run.committed===run.final){
    const early = n-cw;
    html = `<b>Shown at word ${cw} of ${n}</b>, ${early} word${early===1?"":"s"} before the shopper finished. Full request re-checked at the end: still <b>${fin?fin.title+" (size "+(fin.size||"-")+", ₹"+fin.price+")":run.final}</b>. ${run.searches} search${run.searches===1?"":"es"}, ${run.ms} ms total.`;
  } else if(cw){
    html = `Shown early, then corrected at the end to <b>${run.final}</b>. That counts as a wrong commit, which is exactly what the calm-commit rules try to avoid.`;
  } else {
    html = `No safe early moment, so it waited for the full request and answered <b>${fin?fin.title:run.final}</b> after ${run.searches} search${run.searches===1?"":"es"}. Waiting beats guessing wrong.`;
  }
  $("#verdict").innerHTML = html; $("#verdict").classList.add("show");
}

async function play(){
  clearInterval(timer); $("#verdict").classList.remove("show");
  const text = $("#q").value.trim(); if(!text) return;
  $("#play").textContent="…";
  try{
    const r = await fetch("/api/run",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text,...knobs()})});
    run = await r.json(); if(run.error) throw new Error(run.error);
  }catch(e){$("#stream").innerHTML=`<span class="hint">Error: ${e.message}</span>`;$("#play").textContent="Stream it ▶";return}
  $("#play").textContent="Stream it ▶";
  shown = new Set(); let i=0; render(0);
  timer = setInterval(()=>{i++; if(i>=run.steps.length){clearInterval(timer); verdict(); return} render(i)}, +$("#spd").value);
}
$("#play").onclick = play;
$("#q").addEventListener("keydown", e=>{if(e.key==="Enter") play()});

// voice: browser speech-to-text (Chrome / Edge). Streams interim words into the agent.
const SR = window.SpeechRecognition||window.webkitSpeechRecognition;
$("#mic").onclick = ()=>{
  if(!SR){alert("Speech recognition needs Chrome or Edge.");return}
  const rec = new SR(); rec.lang="en-IN"; rec.interimResults=true; rec.continuous=false;
  $("#mic").classList.add("rec");
  rec.onresult = e=>{ $("#q").value = Array.from(e.results).map(r=>r[0].transcript).join(" ") };
  rec.onend = ()=>{ $("#mic").classList.remove("rec"); play() };
  rec.start();
};

fetch("/bench.json").then(r=>r.json()).then(b=>{
  const d=b.dev, s=b.stress, pct=x=>(x*100).toFixed(1)+"%";
  $("#b-dev").textContent=d.score.toFixed(1); $("#b-base").textContent=b.baseline.score.toFixed(1);
  $("#b-wrong").textContent=d.wrong_commits; $("#b-early").textContent=pct(d.earliness); $("#b-stress").textContent=s.score.toFixed(1);
  $("#k-score").textContent=d.score.toFixed(1); $("#k-acc").textContent=pct(d.accuracy).replace(".0%","%"); $("#k-search").textContent=d.searches.toFixed(2);
  const rows=[["All dev",d]].concat(Object.entries(d.by_tag).map(([k,v])=>[k.replace("_"," "),v])).concat([["Stress (unseen)",s]]);
  $("#tagtable tbody").innerHTML = rows.map(([n,v])=>`<tr><td>${n}</td><td>${v.n||v.requests}</td><td>${pct(v.accuracy)}</td><td>${v.wrong??v.wrong_commits}</td><td>${pct(v.earliness)}</td><td>${v.score.toFixed(1)}</td></tr>`).join("");
});
chips(null,{});
