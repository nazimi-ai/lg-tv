const canvas = document.querySelector("canvas");
const ctx = canvas.getContext("2d");
const palettes = [
  ["#416580","#ffc695","#fbe6b9","#777f8e","#4e6675","#344e59","#203b46"],
  ["#31475e","#c0d7d3","#f1e9ce","#869e99","#5e827c","#385f5e","#203f45"],
  ["#514969","#eab8a9","#ffe0b6","#a28c91","#796e84","#55586e","#343f55"]
];
let scene = Math.floor(Math.random()*palettes.length);
function paint() {
  const colors = palettes[scene];
  const sky = ctx.createLinearGradient(0,0,0,620);
  sky.addColorStop(0,colors[0]);
  sky.addColorStop(1,colors[1]);
  ctx.fillStyle = sky;
  ctx.fillRect(0,0,1600,900);
  ctx.fillStyle = colors[2];
  ctx.beginPath();
  ctx.arc(1140-scene*310,270+scene*35,42,0,2*Math.PI);
  ctx.fill();
  for (let layer=0;layer<4;layer++) {
    ctx.fillStyle = colors[layer+3];
    ctx.beginPath();
    ctx.moveTo(0,900);
    for (let x=0;x<=1600;x+=4) {
      const t=x/250+layer*2.7+scene*4.1;
      const ridge=75*Math.sin(t)+33*Math.sin(t*2.7)+12*Math.cos(t*6.3)+5*Math.sin(t*14.1);
      ctx.lineTo(x,390+layer*111+ridge);
    }
    ctx.lineTo(1600,900);
    ctx.fill();
  }
}
function nextScene() { scene=(scene+1)%palettes.length; paint(); }
paint();
setInterval(()=>{if(!document.hidden) nextScene();},120000);
const dock = document.querySelector("nav");
const status = document.querySelector("#status");
function button(title, action, icon, className = "app-tile") {
  const tile = document.createElement("button");
  tile.className = className;
  tile.setAttribute("aria-label", title);
  const image = document.createElement("img");
  image.alt = "";
  image.src = icon;
  tile.appendChild(image);
  tile.onclick = action;
  dock.appendChild(tile);
}
let pending;
function launch(app) {
  if (!window.PalmServiceBridge) { status.textContent="App launching requires the TV."; return; }
  pending=new PalmServiceBridge();
  pending.onservicecallback=function(raw) {
    try {
      const reply=JSON.parse(raw);
      status.textContent=reply.returnValue ? "" : app.title+" — "+(reply.errorText || "Launch unavailable");
    } catch (_) { status.textContent="The TV returned an unreadable reply."; }
  };
  pending.call("luna://com.webos.applicationManager/launch",JSON.stringify({id:app.id}));
}
favorites.forEach(app=>button(app.title,()=>launch(app),"icons/"+app.id+".png"));
button("Next landscape", nextScene, "icons/next-landscape.svg", "landscape-tile");
dock.firstElementChild.focus();
document.addEventListener("keydown",event=>{
  if (![37,39].includes(event.keyCode)) return;
  event.preventDefault();
  const tiles=Array.from(dock.children);
  const offset=event.keyCode===39 ? 1 : -1;
  tiles[(tiles.indexOf(document.activeElement)+tiles.length+offset)%tiles.length].focus();
});
