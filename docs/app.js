const $=id=>document.getElementById(id);
let places={origin:{name:"서울시청",lat:37.5663,lon:126.9779},dest:{name:"광화문광장",lat:37.5729,lon:126.9769}};
let accidents=[],routes=[],weather=null,selected=0,screen=1,map=null,briefText="";
let searchCache=new Map(),lastSearch=0,searching=false;
const labels=["위치 설정","경로 선택","안전 브리핑"];
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
function status(s){$("status").textContent=s||"";}
function step(n){
 screen=n;if(map){map.remove();map=null;}
 ["setup","choices","brief"].forEach((id,i)=>$(id).hidden=i!==n-1);
 $("steps").replaceChildren(...labels.map((l,i)=>el("div",(i+1)+" · "+l,"step "+(i+1===n?"active":i+1<n?"done":""))));
 status("");window.scrollTo(0,0);
}
function placeLabels(){for(const k of ["origin","dest"])$(k+"Label").textContent=(k==="origin"?"출발지 · ":"목적지 · ")+places[k].name;}
async function json(url){const r=await fetch(url);if(!r.ok)throw Error("HTTP "+r.status);return r.json();}
async function search(k){
 const q=$(k+"Query").value.trim();if(!q||searching)return;
 const out=$(k+"Results");out.replaceChildren();status("주소 검색 중...");searching=true;
 try{
  let found=searchCache.get(q);
  if(!found){
   const wait=Math.max(0,1100-(Date.now()-lastSearch));if(wait)await new Promise(r=>setTimeout(r,wait));
   lastSearch=Date.now();
   const p=new URLSearchParams({q,format:"jsonv2",countrycodes:"kr",limit:"5","accept-language":"ko"});
   found=await json("https://nominatim.openstreetmap.org/search?"+p);searchCache.set(q,found);
  }
  if(!found.length)out.append(el("p","검색 결과가 없습니다. 도로명 주소로 다시 검색하세요.","muted"));
  for(const r of found){
   const b=el("button",r.display_name,"result");b.type="button";
   b.onclick=()=>{places[k]={name:r.display_name,lat:+r.lat,lon:+r.lon};out.replaceChildren();placeLabels();status("");};
   out.append(b);
  }
  status("");
 }catch(e){status("주소 검색을 가져오지 못했습니다. 지도에서 위치를 지정하세요.");}
 finally{searching=false;}
}
for(const k of ["origin","dest"])$(k+"Form").onsubmit=e=>{e.preventDefault();search(k);};
$("useLocation").onclick=()=>{
 const msg=$("gpsStatus"),button=$("useLocation");
 if(!navigator.geolocation){msg.textContent="이 기기에서는 위치 기능을 사용할 수 없습니다.";return;}
 button.disabled=true;msg.textContent="현재 위치를 확인하고 있습니다. 위치 권한을 허용해 주세요.";
 navigator.geolocation.getCurrentPosition(pos=>{
  const {latitude:lat,longitude:lon,accuracy}=pos.coords;
  places.origin={name:"현재 위치",lat,lon};placeLabels();
  msg.textContent="출발지를 현재 위치로 설정했습니다. 예상 정확도 약 "+Math.round(accuracy)+"m";
  button.disabled=false;
 },err=>{
  const messages={1:"위치 권한이 거부되었습니다. 기기 또는 브라우저 설정에서 위치 권한을 허용해 주세요.",2:"현재 위치를 확인할 수 없습니다. GPS를 켜고 다시 시도해 주세요.",3:"위치 확인 시간이 초과됐습니다. 다시 시도해 주세요."};
  msg.textContent=messages[err.code]||"위치 확인에 실패했습니다.";button.disabled=false;
 },{enableHighAccuracy:true,timeout:20000,maximumAge:30000});
};
function baseMap(id,center,zoom=12){
 if(map){map.remove();map=null;}
 map=L.map(id).setView(center,zoom);
 L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
 return map;
}
function updatePinCoords(){
 if(!map)return;
 const c=map.getCenter();$("pinCoords").textContent="중심 좌표 · "+c.lat.toFixed(6)+", "+c.lng.toFixed(6);
}
function pinMap(){
 if(!$("pinDetails").open){if(map){map.remove();map=null;}return;}
 const p=places[$("pinTarget").value];
 const m=baseMap("pinMap",[p.lat,p.lon],16);
 m.on("click",e=>m.panTo(e.latlng));
 m.on("move",updatePinCoords);updatePinCoords();
}
$("pinDetails").ontoggle=()=>{if(screen===1)pinMap();};
$("pinTarget").onchange=()=>{if(map){const p=places[$("pinTarget").value];map.setView([p.lat,p.lon],16);updatePinCoords();}};
$("applyPin").onclick=()=>{
 if(!map)return;
 const k=$("pinTarget").value,c=map.getCenter();
 places[k]={name:"지도에서 지정한 위치",lat:c.lat,lon:c.lng};
 placeLabels();status((k==="origin"?"출발지":"목적지")+"를 확정했습니다.");
};
function dist(a,b){const r=Math.PI/180,dy=(a[0]-b[0])*r,dx=(a[1]-b[1])*r;const h=Math.sin(dy/2)**2+Math.cos(a[0]*r)*Math.cos(b[0]*r)*Math.sin(dx/2)**2;return 12742000*Math.asin(Math.min(1,Math.sqrt(h)));}
function nearDistance(p,line){
 let best=Infinity;const scale=Math.cos(p.lat*Math.PI/180)*111320;
 for(let i=1;i<line.length;i++){
  const a=line[i-1],b=line[i],x=(a[1]-p.lon)*scale,y=(a[0]-p.lat)*111320,dx=(b[1]-a[1])*scale,dy=(b[0]-a[0])*111320;
  const t=Math.max(0,Math.min(1,-(x*dx+y*dy)/(dx*dx+dy*dy||1)));
  best=Math.min(best,Math.hypot(x+t*dx,y+t*dy));
 }
 return best;
}
function level(a){if(a.source==="고속도로 사고")return a.deaths>0?["#dc2626","사망 기록"]:a.injuries>0?["#ea580c","부상 기록"]:["#ca8a04","기타 사고 기록"];return a.deaths>0?["#dc2626","사망 기록"]:a.serious>0?["#ea580c","중상 기록"]:["#ca8a04","기타 기록"];}
function caution(a){
 if(a.source==="고속도로 사고"){
  if(a.category.includes("졸음"))return "졸음이 오면 휴게소나 졸음쉼터에서 쉬세요.";
  if(a.category.includes("과속"))return "제한속도를 지키고 앞차와 충분한 거리를 두세요.";
  if(a.category.includes("주시"))return "전방을 주시하고 주변 차량의 움직임을 살피세요.";
  if(a.category.includes("안전거리"))return "앞차와 충분한 안전거리를 유지하세요.";
  return "차로 변경 전 주변을 확인하고 급제동을 피하세요.";
 }
 if(a.category.includes("어린이"))return "어린이의 갑작스러운 횡단에 주의하고 횡단보도 앞에서 감속하세요.";
 if(a.category.includes("노인"))return "보행자의 횡단 시간을 고려해 횡단보도 주변을 살피세요.";
 if(a.category.includes("자전거"))return "자전거의 진로와 사각지대를 확인하고 충분한 간격을 두세요.";
 return "교차로와 도로 주변을 살피고 안전거리를 유지하세요.";
}
function weatherNotes(w){if(!w)return [];const a=[];
 if(w.precipitation>0)a.push("강수로 인한 젖은 노면과 제동거리에 주의하세요.");
 if(w.snowfall>0)a.push("눈이 예상됩니다. 감속하고 급제동을 피하세요.");
 if(w.temperature_2m<=0)a.push("결빙 가능성이 있습니다. 실제 노면을 확인하세요.");return a;
}
function draw(id,r,markers){
 const m=baseMap(id,r.line[0]);L.polyline(r.line,{color:"#087e8b",weight:6}).addTo(m);
 if(markers)for(const a of r.nearby){const [c,l]=level(a);L.circleMarker([a.lat,a.lon],{radius:8,color:c,fillColor:c,fillOpacity:.8}).bindTooltip(l).addTo(m);}
 m.fitBounds(r.line,{padding:[22,22]});
}
function showChoices(){
 step(2);const list=$("routeList");list.replaceChildren();
 routes.forEach((r,i)=>{const b=el("button","경로 "+(i+1)+" · "+(r.distance/1000).toFixed(1)+" km · "+Math.round(r.duration/60)+"분 · 주변 "+r.nearby.length+"곳","route "+(i===selected?"selected":""));
 b.onclick=()=>{selected=i;showChoices();};list.append(b);});
 draw("choiceMap",routes[selected],false);
}
$("findRoutes").onclick=async()=>{
 const a=places.origin,b=places.dest;if(dist([a.lat,a.lon],[b.lat,b.lon])<10){status("출발지와 목적지를 다르게 지정하세요.");return;}
 if(!accidents.length){status("사고 자료를 불러오지 못했습니다. 페이지를 다시 열어 주세요.");return;}
 $("findRoutes").disabled=true;status("도로 경로와 기상 조회 중...");
 try{
  const p=await json("https://router.project-osrm.org/route/v1/driving/"+a.lon+","+a.lat+";"+b.lon+","+b.lat+"?overview=full&geometries=geojson&alternatives=true");
  if(p.code!=="Ok"||!p.routes.length)throw Error("경로 없음");
  routes=p.routes.map(r=>{
   const line=r.geometry.coordinates.map(x=>[x[1],x[0]]);
   const bounds=line.reduce((b,p)=>[Math.min(b[0],p[0]),Math.max(b[1],p[0]),Math.min(b[2],p[1]),Math.max(b[3],p[1])],[Infinity,-Infinity,Infinity,-Infinity]);
   const [minLat,maxLat,minLon,maxLon]=[bounds[0]-.003,bounds[1]+.003,bounds[2]-.004,bounds[3]+.004];
   const nearby=accidents.filter(x=>x.lat>=minLat&&x.lat<=maxLat&&x.lon>=minLon&&x.lon<=maxLon).map(x=>({...x,distance_m:Math.round(nearDistance(x,line))})).filter(x=>x.distance_m<=300).sort((x,y)=>y.severity*y.count-x.severity*x.count);
   return {line,nearby,distance:r.distance,duration:r.duration};
  });
  weather=null;const mid=routes[0].line[Math.floor(routes[0].line.length/2)];
  try{const q=new URLSearchParams({latitude:mid[0].toFixed(3),longitude:mid[1].toFixed(3),current:"temperature_2m,precipitation,snowfall",timezone:"Asia/Seoul"});weather=(await json("https://api.open-meteo.com/v1/forecast?"+q)).current;}catch(e){}
  selected=0;showChoices();
 }catch(e){status("경로 조회에 실패했습니다. 공개 서버 상태와 위치를 확인하세요.");}
 finally{$("findRoutes").disabled=false;}
};
function showBrief(){
 step(3);const r=routes[selected];
 $("weather").replaceChildren(el("b","🌦️ 경로 중간 기상 모델"));
 $("weather").append(el("p",weather?weather.time+" · "+weather.temperature_2m+"°C · 강수 "+weather.precipitation+" mm":"기상 정보를 가져오지 못했습니다."));
 for(const note of weatherNotes(weather))$("weather").append(el("p",note,"warn"));
 $("metrics").replaceChildren(...[["거리",(r.distance/1000).toFixed(1)+" km"],["예상 시간",Math.round(r.duration/60)+"분"],["주변 지점",r.nearby.length+"곳"]].map(([l,v])=>{const n=el("div",l,"metric");n.append(el("b",v));return n;}));
 draw("briefMap",r,true);
 const out=$("cautions");out.replaceChildren();
 if(!r.nearby.length)out.append(el("p","내장 자료에 경로 주변 지점이 없습니다. 사고가 없었다는 뜻은 아닙니다.","muted"));
 for(const a of r.nearby.slice(0,20)){
  const card=el("div",undefined,"card"),[color,l]=level(a);
  card.append(el("b","📍 "+a.name),el("p",a.year+" · "+a.source+" · "+a.category+" · "+a.count+"건 · 약 "+a.distance_m+"m","muted"));
  const badge=el("b","● "+l);badge.style.color=color;card.append(badge,el("p","주의 · "+caution(a)));out.append(card);
 }
 if(r.nearby.length>20)out.append(el("p","상위 20개 표시 · 전체 "+r.nearby.length+"개","muted"));
 briefText="선택 경로는 "+(r.distance/1000).toFixed(1)+"킬로미터, 예상 "+Math.round(r.duration/60)+"분입니다. 주변 사고 기록 지점은 "+r.nearby.length+"곳입니다. "+(r.nearby[0]?caution(r.nearby[0])+" ":"")+weatherNotes(weather).join(" ");
}
$("showBrief").onclick=showBrief;
$("backSetup").onclick=()=>{step(1);if($("pinDetails").open)pinMap();};
$("backChoices").onclick=showChoices;
$("restart").onclick=()=>{step(1);if($("pinDetails").open)pinMap();};
$("speak").onclick=()=>{if(!("speechSynthesis" in window)){status("음성 안내를 지원하지 않습니다.");return;}speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(briefText);u.lang="ko-KR";speechSynthesis.speak(u);};
placeLabels();step(1);
json("./accidents.json").then(a=>{accidents=a;$("dataStatus").textContent="고속도로 2023~2025년 · 보행 등 2024년 · 총 "+a.length+"개 기록 · 키 입력 불필요";}).catch(()=>{$("dataStatus").textContent="사고 자료를 불러오지 못했습니다.";});
if("serviceWorker" in navigator&&location.hostname!=="appassets.androidplatform.net")navigator.serviceWorker.register("./sw.js").catch(()=>{});
