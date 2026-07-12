// UI smoke test: drives every render path with realistic fetched-log state.
// Run with: node test_ui.js   (all lines must print OK)
let _fails=0;
function stubEl(){return new Proxy({style:{},dataset:{},classList:{toggle(){},add(){},remove(){}},
  innerHTML:"",textContent:"",value:"",checked:false,querySelector:()=>stubEl(),querySelectorAll:()=>[],
  scrollIntoView(){},focus(){}},{get(t,k){return t[k];},set(t,k,v){t[k]=v;return true;}});}
global.document={getElementById:()=>stubEl(),querySelectorAll:()=>[],querySelector:()=>stubEl(),createElement:()=>stubEl()};
global.window={scrollTo(){}};
global.localStorage={_d:{},getItem(k){return this._d[k]||null;},setItem(k,v){this._d[k]=v;},removeItem(k){delete this._d[k];}};
global.fetch=()=>new Promise(()=>{});   // hang like a stuck request
global.setInterval=()=>0;
const _html=require("fs").readFileSync(__dirname+"/public/index.html","utf8");
require("vm").runInThisContext(_html.match(/<script>([\s\S]*)<\/script>/)[1],{filename:"app.js"});

// realistic match + 11 fetched logs
const T1="Nongshim RedForce",T2="G2 Esports";
const r1=["Rb","WoohyuN","Xross","Francis","Dambi","Ivy"].map((n,i)=>({player_id:"1"+i,slug:n.toLowerCase(),name:n,role:i===5?"Sub":""}));
const r2=["valyn","jawgemo","BABYBAY","trent","leaf"].map((n,i)=>({player_id:"2"+i,slug:n.toLowerCase(),name:n,role:""}));
S.match={id:"553300",url:"https://www.vlr.gg/553300",event:"Esports World Cup 2026",round:"Group Stage: Decider (C)",
  bo:"Bo3",ts:Date.now()+3600e3,teams:[{id:"11",name:T1,roster:r1},{id:"22",name:T2,roster:r2}],maps:[],completed:false};
S.page="detail";S.matchId="553300";SET.includeSubs=true;
const MAPS=["Corrode","Ascent","Haven","Split","Sunset","Summit","Lotus","Pearl"];
const AGS=["Neon","Jett","KAY/O","Sova","Omen"];
function mkLog(pid,name,team,opp){
  const rows=[];
  for(let i=0;i<40;i++){
    rows.push({ts:Date.now()-i*2*86400e3,date:"2026-06-"+String(30-(i%29)).padStart(2,"0"),
      event:i%7===0?"Esports World Cup 2026":"Champions Tour 2026: Pacific Stage 2",round:"W"+i,
      opponent:i%5===0?opp:"Team"+(i%9),map:MAPS[i%MAPS.length],agent:AGS[i%2===0?0:(i%AGS.length)],
      kills:12+((i*7)%14),deaths:10+(i%9),assists:i%8,rounds:18+(i%8),won:i%2===0,
      team_kills:55+(i%20),picked_by_me:i%3===0?true:(i%3===1?false:null),
      match_id:"m"+pid+"_"+((i/2)|0),match_url:"https://www.vlr.gg/x"});}
  return{player_id:pid,player:name,team:team,rows:rows,matches_scanned:20,misses:[],src:"t",fetched_at:Date.now()};}
[...r1.map(r=>[r,T1,T2]),...r2.map(r=>[r,T2,T1])].forEach(([r,t,o])=>{
  S.logs[r.player_id]={data:mkLog(r.player_id,r.name,t,o),at:Date.now()};});

function attempt(label,fn){try{fn();console.log("OK   "+label);}catch(e){_fails++;console.log("THROW "+label+" -> "+e.stack.split("\n").slice(0,3).join(" | "));}}
attempt("renderAll (detail, logs loaded, pre-veto)",()=>renderAll());
attempt("suggestionsHTML direct",()=>suggestionsHTML());
S.vetoMap="Corrode";
attempt("renderAll (MAP LOCKED Corrode)",()=>renderAll());
SUGIN["10"]={agent:"KAY/O",line:"17.5",over:"1.85",under:"1.95"};
attempt("renderAll (agent locked on row)",()=>renderAll());
attempt("suggEVHTML row",()=>{const s=buildSuggestions()[0];suggEVHTML(s);});
CK.pid="10";CK.slug="rb";CK.name="Rb";CK.team=T1;CK.opp=T2;CK.line="17.5";CK.over="1.85";CK.under="1.95";CK.map="Corrode";CK.agent="(auto)";
attempt("checker single-map full",()=>{renderCheckerIn();updateCheckerOut();});
CK.twoMap=true;CK.map2="Haven";
attempt("checker Maps 1-2 full",()=>{renderCheckerIn();updateCheckerOut();});
S.tab="bets";S.page="home";
attempt("renderAll (bet sheet)",()=>renderAll());

if(_fails)process.exit(1);

// ── v7.7 shortlist cards ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    S.matchId="553300";
    // add from a suggestion-style pick
    cartAdd({pid:"10",slug:"rb",name:"Rb",team:"Nongshim RedForce",opp:"G2 Esports",
      agent:"",line:"17.5",over:"1.85",under:"1.95",twoMap:false,map1:"",map2:""});
    c("cartFor has 1",cartFor().length===1,cartFor().length);
    c("cartHTML renders",typeof cartHTML()==="string"&&cartHTML().indexOf("SHORTLIST")>-1);
    c("cartOutHTML prices it",/17.5/.test(cartOutHTML(cartFor()[0]))&&/model/.test(cartOutHTML(cartFor()[0])),cartOutHTML(cartFor()[0]));
    // veto lock changes the combo display without error
    S.vetoMap="Corrode";
    c("cartOutHTML under veto ok",typeof cartOutHTML(cartFor()[0])==="string");
    c("cartBestEV numeric",typeof cartBestEV(cartFor()[0])==="number");
    // two-map card
    cartAdd({pid:"20",slug:"leaf",name:"leaf",team:"G2 Esports",opp:"Nongshim RedForce",
      agent:"Jett",line:"31.5",over:"1.9",under:"1.9",twoMap:true,map1:"Corrode",map2:"Haven"});
    c("two-map card prices",/31.5/.test(cartOutHTML(cartFor()[1]))&&/model/.test(cartOutHTML(cartFor()[1])),cartOutHTML(cartFor()[1]));
    // persistence round-trip via localStorage
    const raw=global.localStorage.getItem("valev76_cart");
    c("persisted to storage",!!raw&&raw.indexOf("553300")>-1);
    // full match render with cards present
    S.page="detail";renderAll();
    c("renderAll with cards ok",true);
    // remove
    cartRemove(cartFor()[0].id);
    c("cartRemove works",cartFor().length===1,cartFor().length);
    // no-line card degrades gracefully
    cartAdd({pid:"11",slug:"x",name:"WoohyuN",team:"Nongshim RedForce",opp:"G2",agent:"",line:"",over:"",under:"",twoMap:false});
    c("no-line card graceful",/enter the book/.test(cartOutHTML(cartFor()[cartFor().length-1])),cartOutHTML(cartFor()[cartFor().length-1]));
  }catch(e){c("shortlist suite crashed",false,e.stack.split("\n").slice(0,3).join(" | "));}
  console.log(f?"SHORTLIST FAILURES":"SHORTLIST CARDS OK");
if(f)process.exit(1);
})();

// ── v7.8 opponent strength ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    // Build a controlled world: "PowerTeam" beats everyone in EWC (elite),
    // "WeakTeam" loses in Challengers. Our player faces both historically.
    S.logs={};
    function log(pid,name,team,games){return {player_id:pid,player:name,team:team,rows:games,matches_scanned:games.length,misses:[],src:"t"};}
    function g(opp,won,kills,ev){return{opponent:opp,won:won,kills:kills,deaths:14,assists:4,rounds:22,map:"Ascent",agent:"Jett",
      event:ev||"Champions Tour 2026",team_kills:75,picked_by_me:null,match_id:"m"+pid_ctr++,ts:Date.now()-(day_ctr++)*86400e3};}
    var pid_ctr=0,day_ctr=0;
    // PowerTeam: 8 wins in EWC -> high win rate + high tier
    var power=[];for(var i=0;i<8;i++)power.push(g("Filler"+i,true,20,"Esports World Cup 2026"));
    // WeakTeam: 8 losses in Challengers
    var weak=[];for(var i=0;i<8;i++)weak.push(g("Filler"+i,false,12,"Challengers 2026"));
    S.logs["100"]={data:log("100","PowerStar","PowerTeam",power),at:Date.now()};
    S.logs["200"]={data:log("200","WeakGuy","WeakTeam",weak),at:Date.now()};
    // Our hero: 5 games vs PowerTeam (fades: 13 kills), 5 vs WeakTeam (feasts: 21)
    var hero=[];
    for(var i=0;i<5;i++)hero.push(g("PowerTeam",false,13,"Esports World Cup 2026"));
    for(var i=0;i<5;i++)hero.push(g("WeakTeam",true,21,"Challengers 2026"));
    S.logs["300"]={data:log("300","Hero","HeroTeam",hero),at:Date.now()};

    var tbl=buildStrengthTable();
    c("PowerTeam rated strong",tbl["PowerTeam"]&&tbl["PowerTeam"].score>=55,tbl["PowerTeam"]);
    c("WeakTeam rated weak",tbl["WeakTeam"]&&tbl["WeakTeam"].score<55,tbl["WeakTeam"]);
    var rP=opponentRating("PowerTeam"),rW=opponentRating("WeakTeam");
    c("opponentRating resolves",rP&&rW&&rP.score>rW.score,JSON.stringify([rP,rW]));

    var spl=strengthSplit(hero,16.5);
    c("split finds both sides",spl.strong&&spl.weak&&spl.strong.n===5&&spl.weak.n===5,JSON.stringify(spl));
    c("split shows the fade",spl.strong.avg<spl.weak.avg&&Math.abs(spl.weak.avg-spl.strong.avg)>5,spl.strong.avg+" vs "+spl.weak.avg);

    // adjustment: facing PowerTeam (strong) should pull prob DOWN vs facing WeakTeam
    CUR_OPP="PowerTeam";
    var pcStrong=computeProp(hero,null,"Jett",16.5);
    CUR_OPP="WeakTeam";
    var pcWeak=computeProp(hero,null,"Jett",16.5);
    CUR_OPP=null;
    c("strAdj present vs strong",!!pcStrong.strAdj&&pcStrong.strAdj.facing==="strong",JSON.stringify(pcStrong.strAdj));
    c("facing strong lowers P vs facing weak",pcStrong.p<pcWeak.p,pcStrong.p+" < "+pcWeak.p);
    c("adjustment capped at 8pp",Math.abs(pcStrong.strAdj.shift)<=0.0801,pcStrong.strAdj.shift);

    // no opponent -> no adjustment, unchanged behavior
    CUR_OPP=null;
    var pcNone=computeProp(hero,null,"Jett",16.5);
    c("no opp -> no strAdj",pcNone.strAdj==null,pcNone.strAdj);

    // unrated opponent -> graceful, no adjustment
    CUR_OPP="NobodyKnows";
    var pcUnrated=computeProp(hero,null,"Jett",16.5);
    CUR_OPP=null;
    c("unrated opp -> no crash, no adj",pcUnrated.strAdj==null,pcUnrated.strAdj);
  }catch(e){c("strength suite crashed",false,e.stack.split("\n").slice(0,4).join(" | "));}
  if(f)process.exit(1);
  console.log(f?"STRENGTH FAILURES":"OPPONENT STRENGTH OK");
  if(f)process.exit(1);
})();

// ── v7.9: global cart, self-contained cards, H2H, transitive, comps ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    CART={};S.logs={};
    function log(pid,name,team,games){return {player_id:pid,player:name,team:team,rows:games,matches_scanned:games.length,misses:[],src:"t"};}
    var mc=0;
    function g(opp,won,kills,map,agent,ev){return{opponent:opp,won:won,kills:kills,deaths:14,assists:4,rounds:22,map:map||"Breeze",agent:agent||"Jett",
      event:ev||"Champions Tour 2026",team_kills:75,picked_by_me:null,match_id:"m"+(mc++),ts:Date.now()-(mc)*86400e3};}

    // ---- global cart across two matches ----
    S.matchId="M1";S.match={id:"M1",event:"EWC",ts:Date.now()+3600e3,teams:[{id:"1",name:"Nongshim RedForce"},{id:"2",name:"G2 Esports"}]};
    S.logs["10"]={data:log("10","Surf","555",[g("G2",true,20,"Breeze","Viper")]),at:Date.now()};
    S.vetoMap="Breeze";
    cartAdd({pid:"10",slug:"surf",name:"Surf",team:"555",opp:"G2 Esports",agent:"Viper",line:"16.5",over:"1.85",under:"1.95",twoMap:false,lockMap:"Breeze"});
    S.matchId="M2";S.match={id:"M2",event:"VCT",ts:Date.now()+7200e3,teams:[{id:"3",name:"T1"},{id:"4",name:"DRX"}]};
    S.vetoMap=null;
    cartAdd({pid:"10",slug:"surf",name:"Surf",team:"555",opp:"DRX",agent:"Jett",line:"14.5",over:"1.9",under:"1.9",twoMap:false,lockMap:"Ascent"});
    c("cart spans 2 matches",cartCount()===2&&Object.keys(CART).length===2,JSON.stringify(Object.keys(CART)));
    c("allCartItems returns both",allCartItems().length===2);

    // card is self-contained: label shows its OWN map+agent regardless of global veto
    S.vetoMap="Sunset"; // change global veto
    var it1=CART["M1"][0];
    c("card label locked to saved map",cartComboLabel(it1)==="Surf on Breeze as Viper",cartComboLabel(it1));
    var it2=CART["M2"][0];
    c("2nd card keeps its own map",cartComboLabel(it2)==="Surf on Ascent as Jett",cartComboLabel(it2));
    S.vetoMap=null;

    // cart page renders without being on either match
    S.tab="cart";S.page="home";S.match=null;S.matchId=null;
    var stub={innerHTML:"",querySelectorAll:()=>[]};
    (function(){var real=global.document.getElementById;global.document.getElementById=(id)=>id==="main"?stub:real(id);
      renderCartPage(stub);global.document.getElementById=real;})();
    c("cart page renders off-match",stub.innerHTML.indexOf("Nongshim RedForce vs G2 Esports")>-1&&stub.innerHTML.indexOf("T1 vs DRX")>-1,"len "+stub.innerHTML.length);
    c("cart page groups by match",stub.innerHTML.indexOf("ALL PICKS (2)")>-1&&stub.innerHTML.indexOf("BET QUEUE")>-1);

    // remove one globally
    cartRemoveGlobal(it1.id);
    c("global remove works",cartCount()===1&&!CART["M1"],JSON.stringify(Object.keys(CART)));

    // ---- H2H ----
    S.logs={};
    var nsRows=[],g2Rows=[];
    for(var i=0;i<3;i++)nsRows.push(g("G2 Esports",i<2,18)); // NS beats G2 2-1
    S.logs["100"]={data:log("100","Rb","Nongshim RedForce",nsRows),at:Date.now()};
    var h=teamH2H("Nongshim RedForce","G2 Esports");
    c("H2H counts maps",h&&h.maps===3&&h.aWins===2&&h.bWins===1,JSON.stringify(h));

    // ---- transitive: NS and G2 both played FNC; NS 2-0, G2 0-2 -> NS stronger ----
    S.logs={};
    var ns2=[],g22=[];
    for(var i=0;i<2;i++)ns2.push(g("Fnatic",true,18));
    for(var i=0;i<2;i++)g22.push(g("Fnatic",false,14));
    S.logs["100"]={data:log("100","Rb","Nongshim RedForce",ns2),at:Date.now()};
    S.logs["200"]={data:log("200","valyn","G2 Esports",g22),at:Date.now()};
    var tr=transitiveEdge("Nongshim RedForce","G2 Esports");
    c("transitive finds common foe",tr&&tr.n===1&&tr.common[0].opp==="Fnatic",JSON.stringify(tr&&tr.common));
    c("transitive edge favors NS",tr&&tr.avgEdge>0.5,tr&&tr.avgEdge);

    // ---- comp / roles ----
    S.logs={};
    var comp=[
      g("X",true,15,"Breeze","Viper"),g("X",true,15,"Breeze","Jett"),g("X",true,15,"Breeze","Raze"),
      g("X",true,15,"Breeze","Sova"),g("X",true,15,"Breeze","Killjoy")];
    // give them distinct match_id+map grouping
    comp.forEach(function(r,i){r.match_id="cm";r.map="Breeze";});
    // need 5 different players sharing match -> simulate via one log having all? teamCompOnMap groups by team across players
    S.logs["1"]={data:log("1","p1","TeamX",[comp[0]]),at:Date.now()};
    S.logs["2"]={data:log("2","p2","TeamX",[comp[1]]),at:Date.now()};
    S.logs["3"]={data:log("3","p3","TeamX",[comp[2]]),at:Date.now()};
    S.logs["4"]={data:log("4","p4","TeamX",[comp[3]]),at:Date.now()};
    S.logs["5"]={data:log("5","p5","TeamX",[comp[4]]),at:Date.now()};
    var cp=teamCompOnMap("TeamX","Breeze");
    c("comp detects 5 agents",cp&&cp.agents.length===5,JSON.stringify(cp&&cp.agents));
    c("comp role counts right",cp&&cp.roles.Duelist===2&&cp.roles.Controller===1&&cp.roles.Initiator===1&&cp.roles.Sentinel===1,JSON.stringify(cp&&cp.roles));
    c("comp style = double-duelist",compStyle(cp.roles).t.indexOf("double-duelist")>-1,compStyle(cp.roles).t);
  }catch(e){c("v7.9 suite crashed",false,e.stack.split("\n").slice(0,4).join(" | "));}
  if(f)process.exit(1);
  if(f)process.exit(1);
  console.log(f?"V7.9 FAILURES":"V7.9 CART+MATCHUP OK");
  if(f)process.exit(1);
})();

// ── v7.10 bet queue + one-tap log ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    CART={};BETS.length=0;S.logs={};SET.bankStart=10000;SET.kellyFrac=0.25;SET.maxStakePct=5;SET.cur="B";
    function log(pid,name,team,games){return {player_id:pid,player:name,team:team,rows:games,matches_scanned:games.length,misses:[],src:"t"};}
    var mc=0;
    function g(k){return{opponent:"X",won:true,kills:k,deaths:12,assists:3,rounds:22,map:"Breeze",agent:"Viper",event:"EWC",team_kills:75,picked_by_me:null,match_id:"m"+(mc++),ts:Date.now()-(mc)*86400e3};}
    // player clears 16.5 easily (avg 20) -> big edge if book prices it even
    var rows=[];for(var i=0;i<12;i++)rows.push(g(20));
    S.logs["10"]={data:log("10","Surf","555",rows),at:Date.now()};
    S.matchId="M1";S.match={id:"M1",event:"EWC",ts:Date.now()+3600e3,teams:[{id:"1",name:"555"},{id:"2",name:"G2"}]};
    S.vetoMap="Breeze";
    // OVER at 1.90 with model ~near 1.0 -> strongly EV+
    cartAdd({pid:"10",slug:"surf",name:"Surf",team:"555",opp:"G2",agent:"Viper",line:"16.5",over:"1.90",under:"1.90",twoMap:false,lockMap:"Breeze",book:"Shuffle"});

    var it=CART["M1"][0];
    var b=cardToBet(it);
    c("cardToBet picks OVER",b&&b.side==="OVER",JSON.stringify(b));
    c("cardToBet EV+ and staked",b.ev>0.03&&b.stake>0,JSON.stringify({ev:b.ev,stake:b.stake}));
    c("stake is quarter-kelly capped",b.stakeFrac<=0.0501,b.stakeFrac);

    // one-tap log -> lands in bet sheet
    var ok=logCardBet(it);
    c("logCardBet returns true",ok===true);
    c("bet in sheet with model+ev",BETS.length===1&&BETS[0].modelP!=null&&BETS[0].evPct>0&&BETS[0].player==="Surf",JSON.stringify(BETS[0]));
    c("card marked logged",it.logged===true);

    // queue view HTML: a losing-value card should NOT appear
    CART={};BETS.length=0;
    S.vetoMap="Breeze";
    cartAdd({pid:"10",slug:"surf",name:"Surf",team:"555",opp:"G2",agent:"Viper",line:"16.5",over:"1.90",under:"1.90",twoMap:false,lockMap:"Breeze",book:"Shuffle"}); // EV+
    // a bad-value one: line 30.5, avg 20 -> never over -> UNDER huge edge actually. Use line where p~0.5 & bad odds
    S.logs["20"]={data:log("20","Mid","555",(function(){var a=[];for(var i=0;i<12;i++)a.push(g(i%2?14:19));return a;})()),at:Date.now()};
    cartAdd({pid:"20",slug:"mid",name:"Mid",team:"555",opp:"G2",agent:"Viper",line:"16.5",over:"1.20",under:"1.20",twoMap:false,lockMap:"Breeze",book:"Shuffle"}); // both sides -EV at 1.20
    var evPlus=allCartItems().filter(function(x){var bb=cardToBet(x);return bb&&bb.ev>0.03&&!x.logged;});
    c("queue filters to EV+ only",evPlus.length===1&&evPlus[0].name==="Surf",evPlus.map(function(x){return x.name;}).join(","));
    var qhtml=betQueueHTML(evPlus);
    c("queue HTML shows the bet+stake",qhtml.indexOf("BET OVER")>-1&&qhtml.indexOf("stake")>-1);
    c("queue HTML has log-all",qhtml.indexOf("mark ALL")>-1);
  }catch(e){c("queue suite crashed",false,e.stack.split("\n").slice(0,4).join(" | "));}
  if(f)process.exit(1);
  console.log(f?"QUEUE FAILURES":"BET QUEUE OK");
  if(f)process.exit(1);
})();

// ── v7.11 line scanner + break-even ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    // parse grid: many formats
    var g1=parseLineGrid("13.5  1.71  1.97\n14.5  2.03  1.68\n15.5 1.68 2.02");
    c("parseGrid 3 rows",g1.length===3&&g1[0].line===13.5&&g1[0].over===1.71&&g1[0].under===1.97,JSON.stringify(g1));
    var g2=parseLineGrid("14.5 over 2.03 under 1.68");
    c("parseGrid words",g2.length===1&&g2[0].line===14.5&&g2[0].over===2.03&&g2[0].under===1.68,JSON.stringify(g2));
    var g3=parseLineGrid("16.5,1.94,1.74");
    c("parseGrid commas",g3.length===1&&g3[0].line===16.5,JSON.stringify(g3));
    c("parseGrid junk ignored",parseLineGrid("hello world\nfoo").length===0);

    // scanLines finds the +EV line
    S.logs={};var mc=0;
    function g(k){return{opponent:"X",won:true,kills:k,deaths:12,assists:3,rounds:22,map:"Pearl",agent:"Sova",event:"EWC",team_kills:75,picked_by_me:null,match_id:"m"+(mc++),ts:Date.now()-mc*86400e3};}
    var rows=[];for(var i=0;i<20;i++)rows.push(g(i<14?16:12)); // 14 maps @16k, 6 @12k; avg ~14.8
    CUR_OPP=null;
    // 13.5: 14/20 clear (~70%). 15.5: 0/20 clear (16<15.5? no 16>15.5 -> 14/20 ~70%). Use 14.5 vs 16.5.
    // model at 14.5 ~ high (16>14.5 -> 14/20); at 16.5 ~ low (16<16.5 -> 0/20)
    var p145=computeProp(rows,"Pearl","Sova",14.5).p, p165=computeProp(rows,"Pearl","Sova",16.5).p;
    c("model high on low line, low on high line",p145>0.6&&p165<0.3,p145.toFixed(2)+" / "+p165.toFixed(2));
    // grid: 14.5 OVER fairly priced (1.30 -> ~0.7*1.3-1<0), 16.5 UNDER underpriced by book (2.5 -> 0.75*2.5-1 big +EV)
    var grid=[{line:14.5,over:1.30,under:3.5},{line:16.5,over:2.5,under:1.40}];
    var scan=scanLines(rows,"Pearl","Sova",false,null,null,grid);
    c("scan returns per-line",scan.length===2&&scan[0].p!=null);
    c("scan ranks best EV first",(scan[0].best?scan[0].best[1]:-9)>=(scan[1].best?scan[1].best[1]:-9));
    var winner=scan.find(function(s){return s.best&&s.best[1]>0.03;});
    // 16.5 UNDER: model under ~0.75+, at 1.40 -> +EV. That should win.
    c("scan finds the +EV bet",!!winner&&winner.line===16.5&&winner.best[0]==="UNDER",JSON.stringify(winner&&{l:winner.line,s:winner.best[0],ev:winner.best[1]}));

    // all-fair grid -> no winner (both sides priced tight to model)
    var grid3=[{line:14.5,over:1.30,under:3.2}]; // over ~0.7*1.3-1=-0.09; under ~0.3*3.2-1=-0.04
    var scan3=scanLines(rows,"Pearl","Sova",false,null,null,grid3);
    c("scan no-value grid -> no winner",!scan3.find(function(s){return s.best&&s.best[1]>0.03;}),JSON.stringify(scan3[0].best));
  }catch(e){c("scanner suite crashed",false,e.stack.split("\n").slice(0,4).join(" | "));}
  if(f)process.exit(1);
  console.log(f?"SCANNER FAILURES":"LINE SCANNER OK");
  if(f)process.exit(1);
})();

// ── v7.12 OCR results wiring (frontend logic, using a mock OCR payload) ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    S.logs={};var mc=0;
    function g(k){return{opponent:"G2",won:true,kills:k,deaths:12,assists:3,rounds:22,map:"Ascent",agent:"Jett",event:"EWC",team_kills:75,match_id:"m"+(mc++),ts:Date.now()-mc*86400e3};}
    // roster: Minimise (real player, has log), plus others
    S.match={id:"M1",event:"EWC",ts:Date.now()+3600e3,teams:[
      {id:"1",name:"Yi-Jing",roster:[{player_id:"10",slug:"minimise",name:"Minimise",role:""},{player_id:"11",slug:"other",name:"SomeGuy",role:""}]},
      {id:"2",name:"G2",roster:[{player_id:"20",slug:"aspas",name:"aspas",role:""}]}]};
    S.matchId="M1";S.vetoMap=null;SET.includeSubs=false;
    // Minimise clears low lines easily
    var rows=[];for(var i=0;i<16;i++)rows.push(g(i<11?18:12));
    S.logs["10"]={data:{player_id:"10",player:"Minimise",team:"Yi-Jing",rows:rows,matches_scanned:16,misses:[]},at:Date.now()};

    // name matching
    c("fuzzy match exact",matchOcrPlayerToRoster("Minimise")&&matchOcrPlayerToRoster("Minimise").pid==="10");
    c("fuzzy match case/space","MINIMISE "===("MINIMISE ")&&!!matchOcrPlayerToRoster("minimise"));
    c("fuzzy no-match returns null",matchOcrPlayerToRoster("RandomDude12345")===null);

    // simulate an OCR result: Minimise 13.5 over 1.90 (model ~0.7 -> +EV), aspas (no log)
    OCR.result={players:[
      {name:"Minimise",lines:[{line:13.5,over:1.90,under:1.95},{line:14.5,over:2.20,under:1.60}]},
      {name:"aspas",lines:[{line:16.5,over:1.85,under:1.90}]},
      {name:"GhostPlayer",lines:[{line:15.5,over:1.8,under:1.9}]}
    ],raw_rows:5,warnings:[]};
    OCR.matchId="M1";
    var html=ocrResultsHTML();
    c("OCR results render",typeof html==="string"&&html.length>100);
    c("finds Minimise best-EV bet (14.5)",html.indexOf("BET OVER 14.5")>-1,html.slice(0,300));
    c("aspas shown as no-log or not-roster",/aspas/.test(html)&&(/no log/.test(html)||/not on roster/.test(html)));
    c("ghost player not matched",/GhostPlayer/.test(html)&&/not on roster/.test(html));
    c("add-to-cart button present",html.indexOf("data-ocradd=")>-1);
  }catch(e){c("OCR suite crashed",false,e.stack.split("\n").slice(0,5).join(" | "));}
  if(f)process.exit(1);
  console.log(f?"OCR FAILURES":"OCR RESULTS OK");
  if(f)process.exit(1);
})();

// ── v7.15 pre-veto scenario board ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    S.logs={};var mc=0;
    function g(k,map){return{opponent:"G2",won:true,kills:k,deaths:12,assists:3,rounds:22,map:map||"Ascent",agent:"Jett",event:"EWC",team_kills:75,match_id:"m"+(mc++),ts:Date.now()-mc*86400e3};}
    S.match={id:"M2",event:"EWC",ts:Date.now()+3600e3,teams:[
      {id:"1",name:"Yi-Jing",roster:[{player_id:"10",slug:"minimise",name:"Minimise",role:""}]},
      {id:"2",name:"G2",roster:[{player_id:"20",slug:"aspas",name:"aspas",role:""}]}]};
    S.matchId="M2";S.vetoMap=null;SET.includeSubs=false;
    // single-map data: scenario board must show the Ascent sheet, but NOT fire pre-veto
    var rows=[];for(var i=0;i<16;i++)rows.push(g(i<11?18:12,"Ascent"));
    S.logs["10"]={data:{player_id:"10",player:"Minimise",team:"Yi-Jing",rows:rows,matches_scanned:16,misses:[]},at:Date.now()};
    OCR.result={players:[{name:"Minimise",lines:[{line:13.5,over:1.90,under:1.95},{line:14.5,over:2.20,under:1.60}]}],raw_rows:2,warnings:[]};
    OCR.matchId="M2";
    var html=ocrResultsHTML();
    c("scenario board renders pre-veto",html.indexOf("PRE-VETO BATTLE PLAN")>-1,html.slice(0,200));
    c("IF ASCENT sheet present",html.indexOf("IF ASCENT")>-1);
    c("best-EV bet on the sheet (14.5)",html.indexOf("BET OVER 14.5")>-1);
    c("scenario cart button carries map lock",html.indexOf('data-ocrmap="Ascent"')>-1);
    c("matrix present",html.indexOf("scn-matrix")>-1);
    c("single-map data does NOT fire pre-veto",html.indexOf("FIRE NOW")===-1);
    // rich data on 4 current-pool maps, dominant over 14.5 => veto-proof fire
    mc=0;rows=[];["Ascent","Haven","Split","Sunset"].forEach(function(m){for(var i=0;i<6;i++)rows.push(g(19,m));});
    S.logs["10"]={data:{player_id:"10",player:"Minimise",team:"Yi-Jing",rows:rows,matches_scanned:24,misses:[]},at:Date.now()};
    OCR.result={players:[{name:"Minimise",lines:[{line:14.5,over:2.0,under:1.8}]}],raw_rows:1,warnings:[]};
    html=ocrResultsHTML();
    c("FIRE NOW appears with 4-map coverage",html.indexOf("FIRE NOW")>-1,html.slice(0,300));
    c("fire button is a deliberate pre-veto add",html.indexOf('data-ocrmap=""')>-1);
    // maps 1-2 tagged line stays OUT of per-map sheets, lands in its own section
    OCR.result={players:[{name:"Minimise",lines:[{line:14.5,over:2.0,under:1.8,mkt:1},{line:29.5,over:1.9,under:1.86,mkt:12}]}],raw_rows:2,warnings:[]};
    html=ocrResultsHTML();
    c("maps 1-2 section renders",html.indexOf("MAPS 1\u20132 LINES")>-1);
    c("29.5 not priced as a single-map bet",html.indexOf("BET OVER 29.5")===-1&&html.indexOf("BET UNDER 29.5")===-1);
    // vig sanity flags
    c("normal pair unflagged",vigFlag(1.84,1.81)==="");
    c("impossible pair flagged as misread",/misread/.test(vigFlag(3.0,3.0)));
    c("fat-margin pair gets a ?",/\?/.test(vigFlag(1.5,1.5)));
    // warning compaction
    var w=compactWarnings([
      "Ignored 1 misread line value(s): 16.8 \u2014 kill lines end in .5, so these are OCR errors; re-crop those rows if you need them.",
      "Ignored 1 misread line value(s): 13.9 \u2014 kill lines end in .5, so these are OCR errors; re-crop those rows if you need them.",
      "other warning","other warning"]);
    c("misread warnings collapse to one",w.filter(function(x){return /misread/.test(x);}).length===1&&/16\.8/.test(w[0])&&/13\.9/.test(w[0]));
    c("other warnings de-duped",w.filter(function(x){return x==="other warning";}).length===1);
    // plan text export
    var sb=buildScenarioBoard(OCR.result);
    var txt=scenarioPlanText(sb);
    c("plan text builds",typeof txt==="string"&&txt.indexOf("VALEV pre-veto plan")===0);
    // conservative (Wilson) second read
    c("wilsonLo sane",wilsonLo(0.8,8)>0.55&&wilsonLo(0.8,8)<0.8&&wilsonLo(0.8,40)>wilsonLo(0.8,8));
    c("robustEV flips for UNDER",robustEV("UNDER",0.3,10,1.9)>robustEV("UNDER",0.7,10,1.9));
    html=ocrResultsHTML();
    c("solid/conservative marker shown",/solid|conservative/.test(html));
    // no logs at all -> fetch-first hint instead of an empty board
    S.logs={};
    html=ocrResultsHTML();
    c("fetch-first hint when no logs",html.indexOf("FETCH REAL MATCH LOGS FIRST")>-1);
  }catch(e){c("scenario suite crashed",false,e.stack.split("\n").slice(0,5).join(" | "));}
  console.log(f?"SCENARIO BOARD FAILURES":"SCENARIO BOARD OK");
  if(f)process.exit(1);
})();

/* ── v7.16: schedule/results separation + platform-aware OCR message ── */
(function(){
  var f=0;function c(l,ok,extra){if(ok)console.log("OK   "+l);else{f++;console.log("FAIL "+l+(extra?" -> "+extra:""));}}
attempt("v7.16 schedule vs results split",()=>{
  var fake={src:"vlr.gg",matches:[
    {id:"a1",team1:"AAA",team2:"BBB",score1:2,score2:1,status:"completed",event:"Esports World Cup 2026",round:"QF",ts:null,date_label:"Wed"},
    {id:"a2",team1:"CCC",team2:"DDD",score1:2,score2:0,status:"upcoming",event:"Esports World Cup 2026",round:"QF",ts:Date.now()+3600e3},   // drifted markup: scored but mis-labelled
    {id:"a3",team1:"EEE",team2:"FFF",score1:null,score2:null,status:"upcoming",event:"Esports World Cup 2026",round:"SF",ts:Date.now()+7200e3},
    {id:"a4",team1:"GGG",team2:"HHH",score1:1,score2:0,status:"live",event:"Esports World Cup 2026",round:"SF",ts:Date.now()}]};
  var old=S.day;S.day="all";S.tier="ALL";
  var stub={innerHTML:"",querySelectorAll:()=>[]};
  renderMatchList(stub,fake,null,false,"empty");
  c("schedule hides completed",stub.innerHTML.indexOf("AAA")===-1);
  c("schedule hides scored-but-mislabelled",stub.innerHTML.indexOf("CCC")===-1);
  c("schedule keeps true upcoming",stub.innerHTML.indexOf("EEE")>-1);
  c("schedule keeps live (scored ok)",stub.innerHTML.indexOf("GGG")>-1);
  var stub2={innerHTML:"",querySelectorAll:()=>[]};
  renderMatchList(stub2,fake,null,true,"empty");
  c("results shows completed with score",stub2.innerHTML.indexOf("AAA")>-1&&stub2.innerHTML.indexOf("tscore")>-1);
  S.day=old;});
attempt("v7.16 linux OCR setup message",()=>{
  var oldH=S.health;
  S.health={platform:"linux",ocr_available:false,network:{ok:true}};
  var h=ocrPanelHTML();
  c("linux message shows apt command",h.indexOf("tesseract-ocr python3-pil")>-1&&h.indexOf("systemctl restart valev")>-1);
  c("linux message not windows",h.indexOf("start-windows.bat")===-1);
  S.health={platform:"win32",ocr_available:false,network:{ok:true}};
  h=ocrPanelHTML();
  c("windows message unchanged",h.indexOf("UB-Mannheim")>-1);
  S.health=oldH;});
  // v7.17: tier chips must work while a day pill is active
  var fake2={src:"vlr.gg",matches:[
    {id:"b1",team1:"EWCTEAM",team2:"XX",score1:null,score2:null,status:"upcoming",event:"Esports World Cup 2026",round:"QF",ts:Date.now()+3600e3},
    {id:"b2",team1:"VCTTEAM",team2:"YY",score1:null,score2:null,status:"upcoming",event:"Champions Tour 2026: Pacific Stage 2",round:"W1",ts:Date.now()+3600e3}]};
  var oldDay=S.day,oldTier=S.tier;
  // pin the day pill to the mock matches' own BKK day so this never flakes in
  // the hour before BKK midnight (ts+1h could roll to tomorrow)
  S.day=dayKeyBKK(fake2.matches[0].ts);S.tier="EWC";
  var st3={innerHTML:"",querySelectorAll:()=>[]};
  renderMatchList(st3,fake2,null,false,"empty");
  c("tier filter applies with day pill active",st3.innerHTML.indexOf("EWCTEAM")>-1&&st3.innerHTML.indexOf("VCTTEAM")===-1);
  S.tier="VCT";
  var st4={innerHTML:"",querySelectorAll:()=>[]};
  renderMatchList(st4,fake2,null,false,"empty");
  c("switching chip switches the list",st4.innerHTML.indexOf("VCTTEAM")>-1&&st4.innerHTML.indexOf("EWCTEAM")===-1);
  S.day=oldDay;S.tier=oldTier;
  // v7.17: suggestion cards ship collapsed with a details toggle
  [...r1.map(r=>[r,T1,T2]),...r2.map(r=>[r,T2,T1])].forEach(([r,t,o])=>{S.logs[r.player_id]={data:mkLog(r.player_id,r.name,t,o),at:Date.now()};});
  S.page="detail";S.vetoMap=null;DET={};
  var sh=suggestionsHTML();
  c("cards have details toggle",sh.indexOf("data-det=")>-1);
  c("working collapsed by default",sh.indexOf('class="pdetail" hidden')>-1);
  c("verdict (conf) still on headline",sh.indexOf("conf ")>-1);
  DET["10"]=true;
  sh=suggestionsHTML();
  c("toggle opens the numbers",sh.indexOf('class="pdetail">')>-1);
  DET={};
  // v7.17: locked-map OCR view explains itself
  S.vetoMap="Ascent";
  var oh=ocrResultsHTML();
  c("locked view shows PRICED FOR banner",oh.indexOf("PRICED FOR ASCENT")>-1);
  c("locked view offers every-map switch",oh.indexOf("data-ocrpreveto")>-1);
  S.vetoMap=null;
  var oh2=ocrResultsHTML();
  c("pre-veto view has no locked banner",oh2.indexOf("PRICED FOR ASCENT")===-1);
  // v7.18: analysis survives the app being killed
  localStorage={_d:{},getItem:function(k){return k in this._d?this._d[k]:null;},
    setItem:function(k,v){this._d[k]=String(v);this[k]=String(v);},
    removeItem:function(k){delete this._d[k];delete this[k];}};
  var savedRes=OCR.result||{players:[{name:"Minny",lines:[{line:14.5,over:1.84,under:1.81}]}],warnings:[],raw_rows:1};
  S.matchId="m1";OCR.result=savedRes;S.vetoMap="Breeze";SUGIN["10"]={over:"1.9"};
  persistAnalysis();
  OCR.result=null;S.vetoMap=null;SUGIN={};
  c("analysis restores after kill",restoreAnalysis("m1")===true&&!!OCR.result&&S.vetoMap==="Breeze"&&SUGIN["10"].over==="1.9");
  localStorage.setItem("valev717_ana_old",JSON.stringify({result:{},at:Date.now()-25*3600e3}));
  purgeStaleAnalyses();
  c("stale analyses purged after 24h",localStorage.getItem("valev717_ana_old")===null);
  c("fresh analysis kept by purge",localStorage.getItem("valev717_ana_m1")!==null);
  OCR.result=null;S.vetoMap=null;
  c("expired analysis not restored",(function(){localStorage.setItem("valev717_ana_m2",JSON.stringify({result:savedRes,at:Date.now()-25*3600e3}));return restoreAnalysis("m2")===false&&!OCR.result;})());
  // v7.19: server-state merge — Private-mode phones get everything back
  CART={};lsSet("valev76_cart",CART);
  CART["mA"]=[{id:"L1",name:"localpick",line:12.5}];
  var doc={v:1,at:Date.now(),cart:{"mA":[{id:"S1",name:"serverpick",line:14.5}],"mB":[{id:"S2",name:"other",line:9.5}]},
    analyses:{"valev717_ana_mA":{result:{players:[]},vetoMap:"Haven",at:Date.now()}}};
  var r=mergeServerDoc(doc);
  c("cart union pulls server picks",CART.mA.length===2&&CART.mB.length===1&&r.changed===true);
  c("local-only pick flags push-back",r.haveNew===true);
  c("server analysis adopted",lsGet("valev717_ana_mA").vetoMap==="Haven");
  lsSet("valev717_ana_mA",{result:{},vetoMap:"Split",at:Date.now()+9999});
  mergeServerDoc(doc);
  c("newer local analysis kept",lsGet("valev717_ana_mA").vetoMap==="Split");
  // fresh-storage tip (pin the banners element so we can read what was rendered)
  var bEl={innerHTML:""},oldGE=document.getElementById;
  document.getElementById=function(id){return id==="banners"?bEl:oldGE.call(document,id);};
  localStorage.removeItem("valev718_seen");
  renderBanners();
  c("private-mode tip shows on fresh storage",bEl.innerHTML.indexOf("Private")>-1);
  lsSet("valev718_seen",1);renderBanners();
  c("tip dismissed stays gone",bEl.innerHTML.indexOf("Private")===-1);
  document.getElementById=oldGE;
  // v7.20: robust name matching + manual override
  var pool=matchPlayers();
  if(pool.length){
    var real=pool[0].name;
    OMAP={};
    c("exact name still matches",matchOcrPlayerToRoster(real)&&matchOcrPlayerToRoster(real).pid===pool[0].pid);
    // char-confusion: swap o->0, l->1 in the real handle, must still match
    var garbled=real.replace(/o/gi,"0").replace(/l/gi,"1");
    if(garbled!==real)c("0/o l/1 confusion still matches",!!matchOcrPlayerToRoster(garbled));
    // one-typo handle on a >=4 char name
    if(real.length>=5){var typo=real.slice(0,-1)+"x";
      c("single-typo name matches via edit distance",!!matchOcrPlayerToRoster(typo));}
    // total garbage does NOT match…
    c("unrelated garbage stays unmatched",matchOcrPlayerToRoster("Zzqxwv99")===null);
    // …until you pin it manually
    OMAP[S.matchId]={};OMAP[S.matchId][normName("Zzqxwv99")]=pool[0].pid;
    c("manual override forces a match",matchOcrPlayerToRoster("Zzqxwv99").pid===pool[0].pid);
    OMAP={};
    // override survives server sync
    var doc2={v:1,at:Date.now(),cart:{},analyses:{},omap:{}};doc2.omap[S.matchId]={};doc2.omap[S.matchId][normName("bookName")]=pool[0].pid;
    mergeServerDoc(doc2);
    c("omap merges from server",(OMAP[S.matchId]||{})[normName("bookName")]===pool[0].pid);
  }
  // v7.21: every screenshot'd+matched player is auto-fetched & shown
  // (unit-check the selection logic the auto-fetch uses)
  if(matchPlayers().length>=2){
    var pl=matchPlayers();
    // simulate: two players matched by odds, one already has a log, one doesn't
    var haveLog=pl[0].pid,noLog=pl[1].pid;
    S.logs={};S.logs[haveLog]={data:{rows:[{kills:15,map:"Haven",ts:Date.now()}]},at:Date.now()};
    var fakeRes={players:[{name:pl[0].name,lines:[{line:14.5,over:1.9,under:1.9}]},
                          {name:pl[1].name,lines:[{line:14.5,over:1.9,under:1.9}]}]};
    var need=[],seen={};
    fakeRes.players.forEach(function(op){var p=matchOcrPlayerToRoster(op.name);
      if(p&&!seen[p.pid]&&!S.logs[p.pid]){seen[p.pid]=1;need.push(p);}});
    c("auto-fetch targets only the unfetched matched player",need.length===1&&need[0].pid===noLog);
    // and a fully-fetched slate needs zero fetches
    S.logs[noLog]={data:{rows:[{kills:12,map:"Haven",ts:Date.now()}]},at:Date.now()};
    need=[];seen={};
    fakeRes.players.forEach(function(op){var p=matchOcrPlayerToRoster(op.name);
      if(p&&!seen[p.pid]&&!S.logs[p.pid]){seen[p.pid]=1;need.push(p);}});
    c("no re-fetch when all logs present",need.length===0);
  }
  // v7.22: matrix explains LOW-conf EV+ cells
  [...r1.map(r=>[r,T1,T2]),...r2.map(r=>[r,T2,T1])].forEach(([r,t,o])=>{S.logs[r.player_id]={data:mkLog(r.player_id,r.name,t,o),at:Date.now()};});
  var pl2=matchPlayers();
  var res2={players:[{name:pl2[0].name,lines:[{line:14.5,over:1.9,under:1.9,mkt:1}]}],warnings:[],raw_rows:1};
  var sb2=buildScenarioBoard(res2);
  var mh=scenarioBoardHTML(sb2);
  c("matrix legend explains LOW cells",mh.indexOf("never suggested")>-1);
  // v7.22 check: UNDER is genuinely evaluated and can win a suggestion
  (function(){
    // a low-kills player: mkLog gives kills 12..25 (avg ~18.5). Offer a HIGH line
    // of 24.5 with juicy UNDER odds -> UNDER must be the model's pick.
    var pid=matchPlayers()[0].pid,mapForP=null;
    var rows=(S.logs[pid]&&S.logs[pid].data.rows)||[];
    if(rows.length){
      // pick the map this player has the most of, so confidence is real
      var byMap={};rows.forEach(function(r){byMap[r.map]=(byMap[r.map]||0)+1;});
      mapForP=Object.keys(byMap).sort(function(a,b){return byMap[b]-byMap[a];})[0];
      var ag=rows.filter(function(r){return r.map===mapForP;})[0].agent;
      CUR_OPP=null;
      var scan=scanLines(rows,mapForP,ag,false,null,null,[{line:24.5,over:1.30,under:3.40,mkt:1}]);
      var top=scan[0];
      c("UNDER wins when line is far above the mean",top&&top.best&&top.best[0]==="UNDER"&&top.best[1]>0);
      // and OVER wins on a very low line with juicy over odds
      var scan2=scanLines(rows,mapForP,ag,false,null,null,[{line:8.5,over:3.40,under:1.30,mkt:1}]);
      c("OVER wins when line is far below the mean",scan2[0]&&scan2[0].best&&scan2[0].best[0]==="OVER");
    }
  })();
  // ── v7.23: recency agent, SWOT, notes, custom stake ──
  // recency: overall favourite is cypher (5 old maps) but last 3 = fade -> follow fade + drift
  var rrows=[];
  for(var q=0;q<5;q++)rrows.push({ts:1000+q,map:"Haven",agent:"cypher",kills:14,rounds:22,won:true});
  for(q=0;q<3;q++)rrows.push({ts:99999+q,map:"Haven",agent:"fade",kills:15,rounds:22,won:true});
  var ra=recencyAgent(rrows);
  c("recency agent follows last-3 comp",ra.agent==="fade"&&ra.drift===true&&ra.overall==="cypher"&&ra.recN===3);
  var ra2=recencyAgent(rrows.slice(0,5));
  c("no drift when comp stable",ra2.agent==="cypher"&&ra2.drift===false);
  // scenario bet card carries the shift badge
  var plX=matchPlayers();
  S.logs={};S.logs[plX[0].pid]={data:{player_id:plX[0].pid,player:plX[0].name,team:plX[0].team,
    rows:rrows.map(function(r,i){return Object.assign({},r,{match_id:"mm"+i,opponent:"Foo",team_kills:60,date:"2026-07-01",event:"E",round:"R"});})},at:Date.now()};
  var resR={players:[{name:plX[0].name,lines:[{line:12.5,over:1.9,under:1.9,mkt:1}]}],warnings:[],raw_rows:1};
  var sbR=buildScenarioBoard(resR);
  var mhR=scenarioBoardHTML(sbR);
  c("scenario shows comp-shift badge",mhR.indexOf("comp shift")>-1||mhR.indexOf("recent")>-1);
  // teamProfile + SWOT — teammates share match_ids like real vlr data
  [...r1.map(r=>[r,T1,T2]),...r2.map(r=>[r,T2,T1])].forEach(([r,t,o])=>{S.logs[r.player_id]={data:mkLog(r.player_id,r.name,t,o),at:Date.now()};});
  r1.forEach(function(r,pi){
    var rows=[];
    for(var gi=0;gi<12;gi++){
      rows.push({ts:Date.now()-gi*3*86400e3,date:"2026-06-"+String(28-gi).padStart(2,"0"),
        event:"Esports World Cup 2026",round:"W"+gi,opponent:"Foe"+(gi%4),
        map:MAPS[gi%MAPS.length],agent:AGS[(pi+gi)%AGS.length],
        kills:12+((gi*5+pi)%10),deaths:11,assists:3,rounds:20+(gi%7),won:gi%3!==0,
        team_kills:60,picked_by_me:gi%2===0,match_id:"team1_g"+gi,match_url:"u"});}
    S.logs[r.player_id]={data:{player_id:r.player_id,player:r.name,team:T1,rows:rows,src:"t",fetched_at:Date.now()},at:Date.now()};});
  var prof=teamProfile(T1);
  c("teamProfile builds team-map games",!!prof&&prof.games.length>0&&Object.keys(prof.per).length>0);
  c("teamProfile computes pace",prof.kprFor!=null&&prof.roundsAvg!=null);
  DET["swot_"+T1]=true;
  var sw=teamSWOTHTML(T1,T2);
  c("SWOT renders strengths/weaknesses",sw.indexOf("STRENGTHS")>-1&&sw.indexOf("WEAKNESSES")>-1);
  DET={};
  // notes persist + restore
  S.matchId="mNotes";S.anaNotes="they choke vs structure";OCR.result=null;S.vetoMap=null;SUGIN={};
  persistAnalysis();
  S.anaNotes="";
  c("scouting notes restore",restoreAnalysis("mNotes")===true&&S.anaNotes==="they choke vs structure");
  // custom stake wins over suggestion in cardToBet
  S.logs[plX[0].pid]={data:mkLog(plX[0].pid,plX[0].name,T1,T2),at:Date.now()};
  var itX={id:"cs1",pid:plX[0].pid,name:plX[0].name,line:"12.5",over:"2.5",under:"",lockMap:"",agent:"",matchId:S.matchId};
  var bt=cardToBet(itX);
  if(bt){var sug0=bt.stake;itX.stakeOv="777";var bt2=cardToBet(itX);
    c("custom stake overrides suggestion",bt2.stake===777&&bt2.custom===true&&bt2.sugAmt===sug0);}
  else c("custom stake overrides suggestion (setup)",false,"cardToBet null");
  c("cart card has stake input",cartInputRow(itX,"page").indexOf("stakeOv")>-1);
  // ── v7.24: coach layer ──
  // deaths prop prices on DEATHS: low-kill high-death player, deaths line low
  var drows=[];
  for(var w9=0;w9<12;w9++)drows.push({ts:5000+w9,map:"Haven",agent:"cypher",kills:9+(w9%3),deaths:18+(w9%4),
    rounds:22,won:false,opponent:"Zed",match_id:"dm"+w9,team_kills:50});
  CUR_EXP_ROUNDS=null;
  var pk=computeProp(drows,"Haven","cypher",14.5);          // kills: ~10 avg -> tiny p
  var pd=computeProp(drows,"Haven","cypher",14.5,"deaths"); // deaths: ~19 avg -> big p
  c("deaths field prices deaths not kills",pd.p>0.8&&pk.p<0.2);
  // scanLines routes stat and badges it
  var sc9=scanLines(drows,"Haven","cypher",false,null,null,[{line:14.5,over:1.4,under:2.9,mkt:1,stat:"deaths"}]);
  c("scanLines carries stat + picks OVER deaths",sc9[0].stat==="deaths"&&sc9[0].best[0]==="OVER");
  // pace: use a mid-range line (deaths ~19.5 avg -> p ~0.5) so headroom exists
  CUR_EXP_ROUNDS=null;
  var pmid=computeProp(drows,"Haven","cypher",19.5,"deaths");
  CUR_EXP_ROUNDS=26;
  var pfast=computeProp(drows,"Haven","cypher",19.5,"deaths");
  CUR_EXP_ROUNDS=44;   // absurd ratio -> hits the +6pp cap exactly
  var pcap=computeProp(drows,"Haven","cypher",19.5,"deaths");
  CUR_EXP_ROUNDS=null;
  c("pace shift raises p with receipts",pfast.p>pmid.p&&pfast.paceAdj&&pfast.paceAdj.shift>0);
  c("pace shift capped at +6pp",Math.abs((pcap.p-pmid.p)-0.06)<0.011);
  // cart stat-aware compute
  var itD={id:"d1",pid:"px",name:"X",line:"14.5",over:"1.4",under:"",lockMap:"Haven",agent:"cypher",stat:"deaths",matchId:S.matchId};
  window.cartItemRows=cartItemRows; // ensure defined
  var oldCIR=cartItemRows;cartItemRows=function(){return drows;};
  var rD=cartItemCompute(itD);
  cartItemRows=oldCIR;
  c("cart prices deaths prop on deaths",rD&&rD.p>0.8);
  // ── v7.25: paste mode — deterministic odds import ──
  var TP="";
  // 10 players, Map 1 + Map 2 blocks, Thunderpick header format, row-interleaved pairs
  ["Keiko","Minny","Proxh","Bipo","Brawk","Mada","Marteen","Skuba","Starxo","Ethan"].forEach(function(nm,ix){
    TP+="Player "+nm+" - Total Kills Over/Under (Incl. Overtime) - Map 1\n";
    TP+="Over\nUnder\n"+(12.5+ix%3)+"\n1.8"+(ix%9)+"\n"+(12.5+ix%3)+"\n1.9"+(ix%9)+"\n";
    TP+="Player "+nm+" - Total Kills Over/Under (Incl. Overtime) - Map 2\n";
    TP+=(13.5+ix%2)+"\n1.7"+(ix%9)+"\n"+(13.5+ix%2)+"\n2.0"+(ix%9)+"\n";});
  TP+="Player Ethan - Total Deaths Over/Under (Incl. Overtime) - Map 1\nOver\nUnder\n15.5\n1.93\n15.5\n1.74\n";
  var pb=parsePastedOdds(TP);
  c("paste: all 10 players parsed",pb&&pb.players.length===10);
  var eth=pb.players.filter(function(p){return p.name==="Ethan";})[0];
  c("paste: map tags kept",pb.players[0].lines.some(function(l){return l.mkt===1;})&&pb.players[0].lines.some(function(l){return l.mkt===2;}));
  c("paste: over+under paired (first=over)",pb.players[0].lines[0].over<pb.players[0].lines[0].under);
  c("paste: deaths line tagged",eth.lines.some(function(l){return l.stat==="deaths"&&l.line===15.5&&l.over===1.93;}));
  // columnar copy order (all overs then all unders) still pairs right
  var COL="Player Solo - Total Kills Over/Under - Map 1\n12.5\n1.61\n13.5\n1.89\n12.5\n2.11\n13.5\n1.78\n";
  var pc2=parsePastedOdds(COL);
  var s12=pc2.players[0].lines.filter(function(l){return l.line===12.5;})[0];
  var s13=pc2.players[0].lines.filter(function(l){return l.line===13.5;})[0];
  c("paste: columnar order pairs correctly",s12.over===1.61&&s12.under===2.11&&s13.over===1.89&&s13.under===1.78);
  c("paste: garbage returns null",parsePastedOdds("nothing useful here 123")===null);
  // maps 1-2 combo header routes to mkt 12
  var MM="Player Duo - Total Kills Over/Under - Maps 1-2\n31.5\n1.90\n31.5\n1.86\n";
  var pm2=parsePastedOdds(MM);
  c("paste: Maps 1-2 tagged mkt 12",pm2.players[0].lines[0].mkt===12);
  // v7.26: repeated pastes merge instead of replacing
  OCR.result=null;OCR.matchId=S.matchId;
  var half1=parsePastedOdds("Player Alpha - Total Kills Over/Under - Map 1\n14.5\n1.85\n14.5\n1.90\n");
  var half2=parsePastedOdds("Player Beta - Total Kills Over/Under - Map 1\n12.5\n1.70\n12.5\n2.05\n");
  var mergedPB=mergeOcr(half1,half2);
  c("partial pastes merge into one board",mergedPB.players.length===2&&mergedPB.players.map(function(p){return p.name;}).sort().join(",")==="Alpha,Beta");
  var dupPB=mergeOcr(mergedPB,half1);
  c("re-pasting same section doesn't duplicate",dupPB.players.length===2&&dupPB.players.filter(function(p){return p.name==="Alpha";})[0].lines.length===1);
  // ── v7.27: pro-bettor pass ──
  c("no-vig fair prob math",Math.abs(fairPOf(1.85,1.85)-0.5)<0.001&&fairPOf(1.6,2.4)>0.55&&fairPOf(null,2)===null);
  // CLV + calibration stats
  var oldBETS=BETS;
  BETS=[
    {id:"c1",odds:1.90,closeOdds:1.75,stake:100,status:"won", modelP:0.62},
    {id:"c2",odds:1.80,closeOdds:1.85,stake:100,status:"lost",modelP:0.64},
    {id:"c3",odds:2.10,closeOdds:1.95,stake:100,status:"won", modelP:0.55},
    {id:"c4",odds:1.70,               stake:100,status:"won", modelP:0.72}];
  var stX=betStats();
  c("CLV averages only rows with a close",stX.clvN===3&&stX.clvBeat===2&&stX.clvAvg>0);
  var b60=stX.calib.filter(function(cb){return cb.lo===0.6;})[0];
  c("calibration buckets predicted vs actual",b60.n===2&&b60.won===1&&Math.abs(b60.pred-0.63)<0.011);
  BETS=oldBETS;
  // cart risk: 3 same-match kill OVERs -> correlated warning; big stake -> exposure warning
  var oldCIR2=cartItemRows;cartItemRows=function(){return drows.map(function(r){return Object.assign({},r,{kills:22});});};
  var trio=[1,2,3].map(function(i){return{id:"r"+i,pid:"p"+i,name:"P"+i,line:"14.5",over:"1.9",under:"",lockMap:"Haven",agent:"cypher",matchId:"MX",matchLabel:"A vs B",stakeOv:""+Math.round(bankNow()*0.05)};});
  var rh=cartRiskHTML(trio);
  cartItemRows=oldCIR2;
  c("risk: 3 teammate OVERs flagged correlated",rh.indexOf("SAME rounds")>-1);
  c("risk: match exposure over cap flagged",rh.indexOf("of your bankroll on one match")>-1);
  c("risk: empty cart silent",cartRiskHTML([])==="");
  // stand-in: player missing from team's last 3 team-maps
  var pidsAll=r1.map(function(r){return r.player_id;});
  r1.forEach(function(r,pi){
    var rows=[];
    for(var gi=0;gi<8;gi++){
      if(pi===0&&gi<3)continue;                 // player 0 skips the 3 MOST RECENT team games
      rows.push({ts:Date.now()-gi*3*86400e3,date:"2026-07-0"+(1+(gi%8)),event:"E",round:"W"+gi,
        opponent:"Foe",map:MAPS[gi%MAPS.length],agent:AGS[gi%AGS.length],
        kills:14,deaths:11,assists:3,rounds:22,won:gi%2===0,team_kills:60,
        picked_by_me:null,match_id:"sg_"+gi,match_url:"u"});}
    S.logs[r.player_id]={data:{player_id:r.player_id,player:r.name,team:T1,rows:rows,src:"t",fetched_at:Date.now()},at:Date.now()};});
  c("stand-in flagged when absent from last 3",missedRecentTeamGames(pidsAll[0],T1)===true);
  c("regular starter not flagged",missedRecentTeamGames(pidsAll[1],T1)===false);
  // ── v7.28: profit-protection guardrails ──
  // per-bet stake cap fires on an oversized single stake
  var oldCIR3=cartItemRows;cartItemRows=function(){return drows.map(function(r){return Object.assign({},r,{kills:22});});};
  var big=[{id:"bb1",pid:"pb",name:"BigBet",line:"14.5",over:"1.9",under:"",lockMap:"Haven",agent:"cypher",matchId:"MB",matchLabel:"X vs Y",stakeOv:""+Math.round(bankNow()*0.4)}];
  var rb=cartRiskHTML(big);
  cartItemRows=oldCIR3;
  c("oversized single stake triggers alarm",rb.indexOf("on one bet")>-1&&rb.indexOf("PERFECT model")>-1);
  // tilt guard: 3 straight losses -> banner; a win in the last 3 -> silent
  var oldBETS2=BETS,bEl2={innerHTML:""},oldGE2=document.getElementById;
  document.getElementById=function(id){return id==="banners"?bEl2:oldGE2.call(document,id);};
  BETS=[{status:"lost",modelP:0.6},{status:"lost",modelP:0.6},{status:"lost",modelP:0.6},{status:"won",modelP:0.6}];
  renderBanners();
  c("3-loss tilt banner shows with the math",bEl2.innerHTML.indexOf("3 losses in a row")>-1&&bEl2.innerHTML.indexOf("RAISING")>-1);
  BETS=[{status:"won",modelP:0.6},{status:"lost",modelP:0.6},{status:"lost",modelP:0.6}];
  renderBanners();
  c("no tilt banner when last 3 not all losses",bEl2.innerHTML.indexOf("3 losses in a row")===-1);
  BETS=oldBETS2;document.getElementById=oldGE2;
  // variance panel math sanity: p=0.6 -> 2W-3L-or-worse ~32%
  (function(){function C(n,k){var r=1;for(var i=0;i<k;i++)r=r*(n-i)/(i+1);return r;}
    var p=0.6,q=0.4,x=0;for(var k=0;k<=2;k++)x+=C(5,k)*Math.pow(p,k)*Math.pow(q,5-k);
    c("binomial: 2-of-5 at 60% is ~32%",Math.abs(x-0.317)<0.005);})();
  console.log(f?"V7.16 FAILURES":"V7.16-28 UI FIXES OK");
  if(f)process.exit(1);
})();

// ── v7.13 multi-image OCR merge ──
(function(){
  let f=0;const c=(n,ok,d)=>{console.log((ok?"OK   ":"THROW ")+n+(ok?"":" -> "+d));if(!ok)f++;};
  try{
    OCR.fileCount=0;
    // image 1: Minimise 13.5, aspas 15.5
    var img1={players:[
      {name:"Minimise",lines:[{line:13.5,over:1.71,under:1.97}]},
      {name:"aspas",lines:[{line:15.5,over:1.68,under:2.02}]}
    ],raw_rows:2,warnings:[]};
    // image 2: Minimise 14.5 (NEW line same player), Derke 17.5 (new player)
    var img2={players:[
      {name:"Minimise",lines:[{line:14.5,over:2.03,under:1.68}]},
      {name:"Derke",lines:[{line:17.5,over:1.85,under:1.88}]}
    ],raw_rows:2,warnings:[]};
    // image 3: duplicate of Minimise 13.5 (should NOT double)
    var img3={players:[{name:"Minimise",lines:[{line:13.5,over:1.71,under:1.97}]}],raw_rows:1,warnings:["low conf on 1 row"]};

    var m=mergeOcr(null,img1);
    c("merge img1: 2 players",m.players.length===2);
    m=mergeOcr(m,img2);
    c("merge img2: 3 players (Derke added)",m.players.length===3&&m.players.some(function(p){return p.name==="Derke";}));
    var minP; // find Minimise
    minP=m.players.find(function(p){return p.name==="Minimise";});
    c("Minimise has 2 lines merged",minP.lines.length===2,JSON.stringify(minP.lines));
    m=mergeOcr(m,img3);
    c("dup line NOT doubled",m.players.find(function(p){return p.name==="Minimise";}).lines.length===2);
    c("raw_rows accumulates",m.raw_rows===5,m.raw_rows);
    c("warnings merged",m.warnings.indexOf("low conf on 1 row")>-1);
    // v7.15: same number on DIFFERENT markets = two distinct bets; same market = dup
    var imgM1={players:[{name:"starxo",lines:[{line:14.5,over:1.84,under:1.81,mkt:1}]}],raw_rows:1,warnings:[]};
    var imgM2={players:[{name:"starxo",lines:[{line:14.5,over:1.84,under:1.81,mkt:2}]}],raw_rows:1,warnings:[]};
    m=mergeOcr(m,imgM1);m=mergeOcr(m,imgM2);m=mergeOcr(m,imgM2);
    var sx=m.players.find(function(p){return p.name==="starxo";});
    c("Map1+Map2 same number kept as TWO bets",sx.lines.length===2,JSON.stringify(sx.lines));
    c("same-market duplicate still collapsed",sx.lines.filter(function(l){return l.mkt===2;}).length===1);
  }catch(e){c("multi-image suite crashed",false,e.stack.split("\n").slice(0,4).join(" | "));}
  console.log(f?"MULTI-IMAGE FAILURES":"MULTI-IMAGE OCR OK");
  process.exit(f?1:0);
})();

