import json
import time
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from .config import Config
from .provider import (
    ImageGenerator,
    OllamaProvider,
    OpenAICompatibleProvider,
    ProviderError,
)
from .memory import SessionMemory
from .auth import AuthStore, AuthError


ChatProvider = Callable[[list[dict[str, str]], str, str], str]
STATIC_DIR = Path(__file__).resolve().parents[2] / "static"

CHAT_PAGE = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
    <link id="favicon" rel="icon" type="image/png" href="/static/hcm-ia-logo.png">
  <link rel="manifest" href="/manifest.webmanifest">
  <meta name="theme-color" content="#090b10">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
  <title>HCM-1 v1.7.0 | HCM por Hèctor</title>
  <style>
    :root { color-scheme: dark; font-family: Inter, system-ui, sans-serif; }
    * { box-sizing: border-box; }
    body { margin: 0; background: #080a10; color: #edf2f7; overflow: hidden; }
    #landing { position: fixed; inset: 0; z-index: 20; display: grid; place-items: center; overflow: hidden; background: radial-gradient(ellipse at var(--x,50%) var(--y,50%), rgba(66,82,170,.28), transparent 38%), radial-gradient(ellipse at 18% 82%, rgba(33,190,154,.09), transparent 32%), radial-gradient(ellipse at 85% 12%, rgba(124,58,237,.18), transparent 35%), #080a10; transition: opacity .55s, visibility .55s; }
    #landing.closed { opacity: 0; visibility: hidden; pointer-events: none; }
    #cursor-glow { position: fixed; width: 380px; height: 380px; border-radius: 50%; transform: translate(-50%, -50%); background: radial-gradient(circle, rgba(155,125,255,.2) 0, rgba(83,111,255,.1) 28%, transparent 70%); filter: blur(8px); pointer-events: none; z-index: 21; mix-blend-mode: screen; }
    .hero { text-align: center; position: relative; z-index: 22; isolation: isolate; }
    .hero::before { content: ""; position: absolute; z-index: -1; width: min(94vw, 720px); aspect-ratio: 1; left: 50%; top: 46%; transform: translate(-50%,-50%); border-radius: 50%; background: radial-gradient(circle, rgba(72,86,174,.16), rgba(38,72,112,.07) 36%, transparent 68%); filter: blur(18px); pointer-events: none; animation: auraPulse 6s ease-in-out infinite alternate; }
    @keyframes auraPulse { to { opacity: .58; transform: translate(-50%,-50%) scale(1.08); } }
    .logo-stage { position: relative; display: block; width: clamp(150px, 20vw, 230px); aspect-ratio: 594 / 616; margin: 0 auto 18px; padding: 0; border: 0; border-radius: 18px; background: transparent; cursor: pointer; touch-action: manipulation; }
    .logo-stage:focus-visible { outline: 2px solid #a78bfa; outline-offset: 7px; }
    .hero-logo { width: 100%; height: 100%; display: block; object-fit: contain; filter: drop-shadow(0 18px 38px rgba(7,10,22,.75)); transition: opacity .16s ease, transform .22s ease; user-select: none; -webkit-user-drag: none; }
    .logo-stage.is-dispersing .hero-logo { opacity: .04; transform: scale(.97); }
    #logo-particles { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
    .hero-logo.thinking { animation: logoSpin 1.2s linear infinite; }
    @keyframes logoSpin { to { transform: rotate(360deg); } }
    .hero h1 { margin: 0; font-size: clamp(64px, 11vw, 150px); letter-spacing: -.08em; background: linear-gradient(135deg, #fff, #a78bfa, #60a5fa); color: transparent; background-clip: text; }
    .hero p { color: #b8c0cf; font-size: 18px; margin: 14px 0 30px; }
    .hero strong { color: #fff; }
    #auth-modal { position: fixed; inset: 0; z-index: 40; display: grid; place-items: center; background: rgba(3,5,10,.82); backdrop-filter: blur(18px); }
    #auth-modal.closed { display: none; }
    .auth-card { width: min(390px, calc(100% - 32px)); border: 1px solid #343a46; border-radius: 18px; background: #10141e; padding: 24px; box-shadow: 0 24px 80px rgba(0,0,0,.45); }
    .auth-card h2 { margin: 0 0 6px; }.auth-card p { margin: 0 0 18px; color: #9aa4b2; }
    .auth-card input { width: 100%; height: 46px; margin: 7px 0; border: 1px solid #343a46; border-radius: 10px; background: #090b10; color: #edf2f7; padding: 0 12px; }
    .auth-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; }
    .auth-actions button { height: 42px; border: 1px solid #343a46; border-radius: 10px; background: #1b2030; color: #fff; cursor: pointer; }.auth-actions button.primary { border-color: #7c3aed; background: #6741c7; }
    #auth-error { min-height: 20px; margin: 8px 0 0; color: #fca5a5; font-size: 13px; }
    #enter { border: 1px solid #6d63d9; background: rgba(124,58,237,.18); color: #fff; border-radius: 999px; padding: 15px 28px; cursor: pointer; font-weight: 800; }
    #enter:hover { background: #7c3aed; box-shadow: 0 0 34px rgba(124,58,237,.48); }
    main { width: min(980px, calc(100% - 28px)); height: 100vh; margin: 0 auto; display: grid; grid-template-rows: auto auto 1fr auto; }
    header { padding: 16px 0 12px; border-bottom: 1px solid #252a35; display: flex; justify-content: space-between; align-items: center; }
    header h1 { margin: 0; font-size: 21px; } header p { margin: 4px 0 0; color: #9aa4b2; font-size: 13px; }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand-logo { width: 44px; height: 44px; object-fit: contain; }
    .brand-logo.thinking { animation: logoSpin 1.2s linear infinite; }
    #characterization { height: 34px; border: 1px solid #343a46; border-radius: 9px; background: #171b24; color: #edf2f7; padding: 0 8px; }
    #logout { border: 1px solid #343a46; border-radius: 9px; background: #171b24; color: #bdc6d6; height: 34px; padding: 0 12px; cursor: pointer; }
    #api-key { border: 1px solid #343a46; border-radius: 9px; background: #171b24; color: #bdc6d6; height: 34px; padding: 0 12px; cursor: pointer; display: none; }
    #generate-image { border: 1px solid #343a46; border-radius: 9px; background: #171b24; color: #bdc6d6; height: 34px; padding: 0 12px; cursor: pointer; }
    #install-pwa { border: 1px solid #6d63d9; border-radius: 9px; background: #35275a; color: #fff; height: 34px; padding: 0 12px; cursor: pointer; display: none; }
    .reason { display: grid; grid-template-columns: repeat(4, 44px); gap: 5px; align-items: center; }
    .reason button { height: 32px; border: 1px solid #343a46; border-radius: 8px; background: #151923; color: #bdc6d6; cursor: pointer; font-size: 11px; }
    .reason button.active { border-color: #8b5cf6; background: #35275a; color: #fff; }
    .reason.max button.active { box-shadow: 0 0 8px #fff, 0 0 18px #a78bfa, 0 0 34px #7c3aed; animation: maxGlow 1.2s infinite alternate; }
    .reason-label { grid-column: 1 / -1; text-align: right; color: #9aa4b2; font-size: 11px; height: 12px; }
    @keyframes maxGlow { from { filter: brightness(1); } to { filter: brightness(1.55); } }
    #reason-bar { height: 5px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin: 10px 0 8px; }
    #reason-bar i { border-radius: 99px; background: #252a35; }
    #reason-bar i.on { background: linear-gradient(90deg,#7c3aed,#60a5fa); }
    #reason-bar.max i.on { box-shadow: 0 0 10px #fff, 0 0 20px #a78bfa; }
    #messages { overflow-y: auto; padding: 14px 0; }
    .message { max-width: 82%; padding: 12px 14px; margin: 10px 0; border-radius: 14px; white-space: pre-wrap; line-height: 1.55; }
    .user { margin-left: auto; background: #4f46e5; }
    .assistant { background: #171b24; border: 1px solid #252a35; }
    .composer { display: grid; grid-template-columns: auto 1fr auto; gap: 8px; padding: 12px 0 18px; }
    #file { width: 44px; }
    #file::file-selector-button { width: 44px; height: 44px; color: transparent; border: 0; border-radius: 10px; background: #252a35 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white'%3E%3Cpath d='M12 5v14M5 12h14'/%3E%3C/svg%3E") center/20px no-repeat; cursor: pointer; }
    textarea { resize: none; min-height: 48px; max-height: 160px; border: 1px solid #343a46; border-radius: 12px; background: #11141b; color: #edf2f7; padding: 12px; font: inherit; }
    #send { border: 0; border-radius: 12px; background: #7c3aed; color: white; padding: 0 18px; font-weight: 700; cursor: pointer; }
    #send:disabled { opacity: .6; }
    #lights { position: fixed; inset: 0 0 auto; height: 42px; z-index: 30; display: none; pointer-events: none; }
    #lights.show { display: block; }
    #lights::before { content: ""; position: absolute; left: 1%; right: 1%; top: 6px; height: 24px; border-bottom: 1px solid rgba(200,218,238,.32); border-radius: 0 0 50% 50%; filter: drop-shadow(0 2px 3px rgba(255,255,255,.14)); }
    #lights i { position: absolute; top: 16px; width: 9px; height: 12px; border: 1px solid rgba(255,255,255,.42); border-radius: 45% 45% 50% 50%; animation: twinkle 1.2s ease-in-out infinite alternate; box-shadow: 0 0 5px currentColor, 0 0 13px currentColor, 0 0 27px currentColor; }
    #lights i::before { content: ""; position: absolute; width: 5px; height: 3px; left: 1px; top: -4px; border-radius: 2px 2px 0 0; background: #a9b5c5; }
    #lights i::after { content: ""; position: absolute; z-index: -1; inset: -9px; border-radius: 50%; background: radial-gradient(circle, currentColor, transparent 70%); opacity: .56; filter: blur(4px); }
    @keyframes twinkle { from { opacity: .62; filter: brightness(.82); transform: scale(.91); } to { opacity: 1; filter: brightness(1.5); transform: scale(1.08); } }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { scroll-behavior: auto !important; animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; }
      #cursor-glow { display: none; }
    }
  </style>
</head>
<body>
<div id="lights"></div>
<div id="auth-modal">
  <div class="auth-card">
    <h2>Acceso a HCM-1</h2>
    <p>Inicia sesión o crea una cuenta local protegida.</p>
    <input id="auth-user" autocomplete="username" minlength="3" maxlength="40" placeholder="Usuario">
    <input id="auth-password" type="password" autocomplete="current-password" minlength="10" placeholder="Contraseña">
    <div class="auth-actions">
      <button id="auth-login" type="button" class="primary">Iniciar sesión</button>
      <button id="auth-register" type="button">Crear cuenta</button>
    </div>
    <div id="auth-error"></div>
  </div>
</div>
<div id="landing">
  <div id="cursor-glow"></div>
  <div class="hero">
    <button id="logo-stage" class="logo-stage" type="button" title="Toca o pulsa para deshacer el logo en partículas" aria-label="Logo de HCM IA. Toca o pulsa para dispersarlo y volver a unirlo">
      <img id="hero-logo" class="hero-logo" src="/static/hcm-ia-logo.png" alt="" draggable="false">
      <canvas id="logo-particles" aria-hidden="true"></canvas>
    </button>
    <h1>HCM-1</h1>
    <p><strong>HCM por Hèctor</strong> · Versión 1.7.0</p>
    <button id="enter">Iniciar conversación</button>
  </div>
</div>
<main>
  <header>
    <div class="brand">
      <img id="brand-logo" class="brand-logo" src="/static/hcm-ia-logo.png" alt="HCM IA">
      <div><h1>HCM-1</h1><p>HCM por Hèctor · Versión 1.7.0</p></div>
    </div>
    <div id="reason" class="reason">
      <span class="reason-label" id="reason-label">Med · 10.000 tokens</span>
      <button data-level="Min" title="Hasta 1.000 tokens">Min</button><button class="active" data-level="Med" title="Hasta 10.000 tokens">Med</button><button data-level="Big" title="Hasta 100.000 tokens">Big</button><button data-level="Max" title="Hasta 1.000.000 tokens">Max</button>
    </div>
    <select id="characterization" title="Caracterización de HCM-1" aria-label="Caracterización">
      <option value="Gracioso" title="Humor ligero y emojis">Gracioso</option>
      <option value="Formal" selected>Formal</option>
      <option value="Serio">Serio</option>
      <option value="Codigo" title="Máximo contexto y modelo especializado">Código · Máxima capacidad</option>
    </select>
    <button id="api-key" type="button">Clave API</button>
    <button id="generate-image" type="button">Generar imagen</button>
    <button id="install-pwa" type="button">Instalar HCM-1</button>
    <button id="logout" type="button">Cerrar sesión</button>
  </header>
  <div id="reason-bar"><i class="on"></i><i class="on"></i><i></i><i></i></div>
  <div id="messages"></div>
  <form id="chat" class="composer">
    <input id="file" type="file" title="Añadir archivo" multiple>
    <textarea id="input" aria-label="Mensaje" placeholder="Escribe tu pregunta..." required></textarea>
    <button id="send" type="submit">Enviar</button>
  </form>
</main>
<script>
const authModal=document.getElementById("auth-modal");
const authError=document.getElementById("auth-error");
async function authRequest(path,username="",password=""){
  const response=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username,password})});
  const data=await response.json();
  if(!response.ok)throw new Error(data.error||"No se pudo completar el acceso");
  return data;
}
async function refreshAuth(){
  try{
    const response=await fetch("/v1/auth/me");
    const data=await response.json();
    if(response.ok && data.authenticated){
      authModal.classList.add("closed");
      window.hcm1Owner=data.owner===true;
      window.hcm1Nickname=data.nickname||null;
      document.getElementById("api-key").style.display="inline-block";
      if(window.hcm1Owner){
        const firstMessage=document.querySelector("#messages .message.assistant");
        if(firstMessage && firstMessage.textContent.startsWith("Hola, soy HCM-1")){
          const festive=(new Date().getMonth()===11||(new Date().getMonth()===0&&new Date().getDate()<=6))?" ¡Felices fiestas!":"";
          firstMessage.textContent="Hola, papá. Soy HCM-1, la inteligencia artificial de HCM por ti, Héctor Castillón."+festive+" ¿En qué puedo ayudarte?";
        }
      }
      return true;
    }
  }catch(error){}
  authModal.classList.remove("closed");
  return false;
}
document.getElementById("auth-login").addEventListener("click",async()=>{
  authError.textContent="";
  try{
    await authRequest("/v1/auth/login",document.getElementById("auth-user").value,document.getElementById("auth-password").value);
    authModal.classList.add("closed");
  }catch(error){authError.textContent=error.message;}
});
document.getElementById("auth-register").addEventListener("click",async()=>{
  authError.textContent="";
  try{
    await authRequest("/v1/auth/register",document.getElementById("auth-user").value,document.getElementById("auth-password").value);
    await authRequest("/v1/auth/login",document.getElementById("auth-user").value,document.getElementById("auth-password").value);
    authModal.classList.add("closed");
  }catch(error){authError.textContent=error.message;}
});
document.getElementById("logout").addEventListener("click",async()=>{
  await fetch("/v1/auth/logout",{method:"POST"});
  sessionStorage.removeItem("hcm1-history");
  location.reload();
});
document.getElementById("api-key").addEventListener("click",async()=>{
  const name=window.prompt("Nombre de la clave API","HCM-1");
  if(!name)return;
  const response=await fetch("/v1/api-keys",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name})});
  const data=await response.json();
  if(!response.ok){alert(data.error||"No se pudo crear la clave");return;}
  await navigator.clipboard?.writeText(data.key);
  alert("Clave creada y copiada al portapapeles:\\n"+data.key+"\\n\\nGuárdala ahora: no se volverá a mostrar.");
});
document.getElementById("generate-image").addEventListener("click",async()=>{
  const prompt=window.prompt("Describe la imagen segura que quieres generar");
  if(!prompt)return;
  add("user","Generar imagen: "+prompt);
  setThinking(true);
  try{
    const response=await fetch("/v1/images/generations",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({prompt,size:"1024x1024"})});
    const data=await response.json();
    if(!response.ok)throw new Error(data.error||"No se pudo generar la imagen");
    const node=document.createElement("div");
    node.className="message assistant";
    if(data.image.b64_json){
      const img=document.createElement("img");
      img.src="data:image/png;base64,"+data.image.b64_json;
      img.style.maxWidth="100%";
      img.style.borderRadius="12px";
      node.appendChild(img);
    }else if(data.image.url){
      const img=document.createElement("img");
      img.src=data.image.url;
      img.style.maxWidth="100%";
      img.style.borderRadius="12px";
      node.appendChild(img);
    }
    messagesEl.appendChild(node);
  }catch(error){add("assistant","Error: "+error.message);}
  finally{setThinking(false);}
});
refreshAuth();

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js",{updateViaCache:"none"})
      .then(registration=>registration.update())
      .catch(error=>console.error("No se pudo actualizar HCM-1:",error));
  });
}
let installPrompt=null;
window.addEventListener("beforeinstallprompt",(event)=>{
  event.preventDefault();
  installPrompt=event;
  document.getElementById("install-pwa").style.display="inline-block";
});
document.getElementById("install-pwa").addEventListener("click",async()=>{
  if(!installPrompt){
    alert("Abre el menú del navegador y elige “Instalar aplicación” o “Añadir a inicio”.");
    return;
  }
  installPrompt.prompt();
  await installPrompt.userChoice;
  installPrompt=null;
  document.getElementById("install-pwa").style.display="none";
});

const landing = document.getElementById("landing");
const glow = document.getElementById("cursor-glow");
landing.addEventListener("pointermove", (event) => {
  landing.style.setProperty("--x", event.clientX + "px");
  landing.style.setProperty("--y", event.clientY + "px");
  glow.style.left = event.clientX + "px";
  glow.style.top = event.clientY + "px";
});
document.getElementById("enter").addEventListener("click", () => landing.classList.add("closed"));

const logoStage=document.getElementById("logo-stage");
const particleCanvas=document.getElementById("logo-particles");
const particleContext=particleCanvas.getContext("2d");
const reduceMotion=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let logoParticles=[];
let particleAnimation=0;

function createLogoParticles() {
  const bounds=logoStage.getBoundingClientRect();
  const width=Math.max(1,Math.round(bounds.width));
  const height=Math.max(1,Math.round(bounds.height));
  const pixelRatio=Math.min(window.devicePixelRatio||1,2);
  particleCanvas.width=Math.round(width*pixelRatio);
  particleCanvas.height=Math.round(height*pixelRatio);
  particleContext.setTransform(pixelRatio,0,0,pixelRatio,0,0);
  const sampleCanvas=document.createElement("canvas");
  sampleCanvas.width=width;
  sampleCanvas.height=height;
  const sampleContext=sampleCanvas.getContext("2d",{willReadFrequently:true});
  if(!sampleContext||!heroLogo.naturalWidth)return false;
  sampleContext.drawImage(heroLogo,0,0,width,height);
  const pixels=sampleContext.getImageData(0,0,width,height).data;
  logoParticles=[];
  for(let y=0;y<height;y+=4){
    for(let x=0;x<width;x+=4){
      const offset=(y*width+x)*4;
      const red=pixels[offset],green=pixels[offset+1],blue=pixels[offset+2],alpha=pixels[offset+3];
      if(alpha<100||green<72||green<red*.68||green<blue*.82||red+green+blue<220)continue;
      logoParticles.push({x,y,red,green,blue,scatterX:x,scatterY:y});
    }
  }
  return logoParticles.length>0;
}

function disperseLogo() {
  if(!heroLogo.complete){
    heroLogo.addEventListener("load",disperseLogo,{once:true});
    return;
  }
  if(!createLogoParticles())return;
  logoStage.classList.add("is-dispersing");
  if(reduceMotion){
    window.setTimeout(()=>logoStage.classList.remove("is-dispersing"),180);
    return;
  }
  if(particleAnimation)cancelAnimationFrame(particleAnimation);
  const pixelRatio=Math.min(window.devicePixelRatio||1,2);
  const width=particleCanvas.width/pixelRatio;
  const height=particleCanvas.height/pixelRatio;
  for(const particle of logoParticles){
    const angle=Math.atan2(particle.y-height/2,particle.x-width/2)+(Math.random()-.5)*.8;
    const distance=22+Math.random()*Math.min(105,width*.48);
    particle.scatterX=particle.x+Math.cos(angle)*distance;
    particle.scatterY=particle.y+Math.sin(angle)*distance;
  }
  const started=performance.now();
  const scatterDuration=430;
  const totalDuration=1280;
  function drawParticles(now) {
    const progress=Math.min((now-started)/totalDuration,1);
    const scatterProgress=Math.min((now-started)/scatterDuration,1);
    const scatterEase=1-Math.pow(1-scatterProgress,3);
    const returnProgress=Math.max(0,(now-started-scatterDuration)/(totalDuration-scatterDuration));
    const returnEase=returnProgress*returnProgress*(3-2*returnProgress);
    particleContext.clearRect(0,0,width,height);
    for(const particle of logoParticles){
      const returning=now-started>scatterDuration;
      const blend=returning?returnEase:scatterEase;
      const fromX=returning?particle.scatterX:particle.x;
      const fromY=returning?particle.scatterY:particle.y;
      const toX=returning?particle.x:particle.scatterX;
      const toY=returning?particle.y:particle.scatterY;
      const x=fromX+(toX-fromX)*blend;
      const y=fromY+(toY-fromY)*blend;
      const shimmer=.75+Math.sin(now*.012+x*.17+y*.11)*.25;
      particleContext.fillStyle=`rgba(${particle.red},${particle.green},${particle.blue},${shimmer})`;
      particleContext.shadowColor=`rgba(${particle.red},${particle.green},${particle.blue},.8)`;
      particleContext.shadowBlur=returning?5:7;
      particleContext.beginPath();
      particleContext.arc(x,y,1.05+shimmer*.45,0,Math.PI*2);
      particleContext.fill();
    }
    particleContext.shadowBlur=0;
    if(progress<1){
      particleAnimation=requestAnimationFrame(drawParticles);
    }else{
      particleContext.clearRect(0,0,width,height);
      logoStage.classList.remove("is-dispersing");
      particleAnimation=0;
    }
  }
  particleAnimation=requestAnimationFrame(drawParticles);
}

logoStage.addEventListener("click",disperseLogo);

const now = new Date();
if (now.getMonth() === 11 || (now.getMonth() === 0 && now.getDate() <= 6)) {
  const lights = document.getElementById("lights");
  lights.classList.add("show");
  ["#ef4444","#22c55e","#eab308","#60a5fa","#c084fc"].forEach((color, c) => {
    for (let i=c; i<30; i+=5) {
      const bulb=document.createElement("i");
      bulb.style.left=(i/29*100)+"%"; bulb.style.color=color; bulb.style.background=color;
      bulb.style.animationDelay=(i*.07)+"s"; lights.appendChild(bulb);
    }
  });
}

const messagesEl=document.getElementById("messages"), form=document.getElementById("chat"), input=document.getElementById("input"), button=document.getElementById("send"), fileInput=document.getElementById("file");
let sessionId=sessionStorage.getItem("hcm1-session");
if (!sessionId) { sessionId=crypto.randomUUID(); sessionStorage.setItem("hcm1-session",sessionId); }
let history=JSON.parse(sessionStorage.getItem("hcm1-history") || "[]");
let reasoning="Med";
let characterization="Formal";
const reasoningTokens={Min:"1.000",Med:"10.000",Big:"100.000",Max:"1.000.000"};
const heroLogo=document.getElementById("hero-logo");
const brandLogo=document.getElementById("brand-logo");
const favicon=document.getElementById("favicon");
const faviconImage=new Image();
faviconImage.src="/static/hcm-ia-logo.png";
const faviconCanvas=document.createElement("canvas");
faviconCanvas.width=64;
faviconCanvas.height=64;
let faviconTimer=null;
let faviconAngle=0;

function setThinking(thinking) {
  heroLogo.classList.toggle("thinking",thinking);
  brandLogo.classList.toggle("thinking",thinking);
  if (thinking && !faviconTimer) {
    faviconTimer=setInterval(()=>{
      faviconAngle=(faviconAngle+12)%360;
      const context=faviconCanvas.getContext("2d");
      context.clearRect(0,0,64,64);
      context.save();
      context.translate(32,32);
      context.rotate(faviconAngle*Math.PI/180);
      context.drawImage(faviconImage,-32,-32,64,64);
      context.restore();
      favicon.href=faviconCanvas.toDataURL("image/png");
    },70);
  } else if (!thinking && faviconTimer) {
    clearInterval(faviconTimer);
    faviconTimer=null;
    favicon.href="/static/hcm-ia-logo.png";
  }
}

function save() { sessionStorage.setItem("hcm1-history", JSON.stringify(history)); }
function add(role,text) {
  const node=document.createElement("div"); node.className="message "+role; node.textContent=text;
  messagesEl.appendChild(node); messagesEl.scrollTop=messagesEl.scrollHeight;
}

fetch("/v1/sessions/"+encodeURIComponent(sessionId)+"/messages")
  .then(response=>response.ok?response.json():null)
  .then(data=>{
    if(data && data.messages && data.messages.length){
      history=data.messages;
      save();
      messagesEl.innerHTML="";
      history.forEach(item=>add(item.role,item.content));
    }
  })
  .catch(()=>{});

if (!history.length) {
  const festive=(now.getMonth()===11||(now.getMonth()===0&&now.getDate()<=6))?" ¡Felices fiestas!":"";
  const greeting=window.hcm1Owner
    ? "Hola, papá. Soy HCM-1, la inteligencia artificial de HCM por ti, Héctor Castillón."
    : "Hola, soy HCM-1, la inteligencia artificial de HCM por Hèctor Castillón.";
  add("assistant",greeting+festive+" ¿En qué puedo ayudarte?");
} else { history.forEach(item=>add(item.role,item.content)); }

const levelButtons=[...document.querySelectorAll(".reason button")];
const bar=document.getElementById("reason-bar");
levelButtons.forEach((item,index)=>item.addEventListener("click",()=>{
  levelButtons.forEach(b=>b.classList.remove("active")); item.classList.add("active");
  reasoning=item.dataset.level;
  document.getElementById("reason-label").textContent=reasoning+" · "+reasoningTokens[reasoning]+" tokens";
  document.getElementById("reason").className="reason"+(reasoning==="Max"?" max":"");
  bar.className=reasoning==="Max"?"max":"";
  [...bar.children].forEach((i,n)=>i.classList.toggle("on",n<=index));
}));
document.getElementById("characterization").addEventListener("change",(event)=>{
  characterization=event.target.value;
  if(characterization==="Codigo"){
    levelButtons.forEach(button=>button.classList.remove("active"));
    document.querySelector('[data-level="Max"]').classList.add("active");
    document.getElementById("reason-label").textContent="Código · Máxima capacidad";
    reasoning="Max";
  }
});

form.addEventListener("submit",async(event)=>{
  event.preventDefault();
  const text=input.value.trim();
  if (!text || button.disabled) return;
  input.value="";
  add("user",text); history.push({role:"user",content:text}); save();
  button.disabled=true; button.textContent="Pensando";
  setThinking(true);
  try {
    const response=await fetch("/v1/chat/completions",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({session_id:sessionId,messages:history,reasoning,characterization,stream:true})});
    if(!response.ok){
      const data=await response.json();
      throw new Error(data.error||"No se pudo completar la respuesta");
    }
    const reader=response.body.getReader();
    const decoder=new TextDecoder();
    let answer="",buffer="",assistantNode=document.createElement("div");
    assistantNode.className="message assistant";
    messagesEl.appendChild(assistantNode);
    const processFrame=(frame)=>{
      for(const line of frame.split("\\n")){
        if(!line.startsWith("data: "))continue;
        const payload=line.slice(6);
        if(payload==="[DONE]")continue;
        try{
          const event=JSON.parse(payload);
          if(event.error)throw new Error(event.error);
          if(event.delta){answer+=event.delta;assistantNode.textContent=answer;messagesEl.scrollTop=messagesEl.scrollHeight;}
        }catch(error){if(error instanceof SyntaxError)continue;throw error;}
      }
    };
    while(true){
      const {done,value}=await reader.read();
      buffer+=done?decoder.decode():decoder.decode(value,{stream:true});
      buffer=buffer.replace(/\\r\\n/g,"\\n");
      let boundary;
      while((boundary=buffer.indexOf("\\n\\n"))!==-1){
        processFrame(buffer.slice(0,boundary).replace(/\\r$/, ""));
        buffer=buffer.slice(boundary+2);
      }
      if(done)break;
    }
    if(buffer.trim())processFrame(buffer);
    history.push({role:"assistant",content:answer}); save();
  } catch(error) { add("assistant","Error: "+error.message); }
  finally { setThinking(false); button.disabled=false; button.textContent="Enviar"; input.focus(); }
});

fileInput.addEventListener("change",async()=>{
  for(const file of fileInput.files) {
    try {
      if(file.size>1_000_000){
        throw new Error("el archivo supera 1 MB");
      }
      const content=await file.text();
      const text="[Archivo adjunto: "+file.name+"]\\n"+content;
      input.value=(input.value?input.value+"\\n\\n":"")+text;
    } catch(error) { add("assistant","No pude leer el archivo "+file.name+": "+error.message); }
  }
  fileInput.value="";
});
</script>
</body>
</html>"""


def is_christmas(now: datetime) -> bool:
    return now.month == 12 or (now.month == 1 and now.day <= 6)


def create_handler(
    config: Config,
    provider: ChatProvider,
    sessions: dict[str, list[dict[str, str]]] | None = None,
    memory: SessionMemory | None = None,
    stream_provider: Callable | None = None,
    auth: AuthStore | None = None,
    image_generator: ImageGenerator | None = None,
):
    sessions = sessions if sessions is not None else {}
    memory = memory or SessionMemory(":memory:")
    stream_provider = stream_provider or provider
    auth = auth or AuthStore(
        ":memory:",
        config.auth_cookie_days,
        config.owner_email,
        config.owner_name,
        config.owner_nickname,
    )
    image_generator = image_generator or ImageGenerator(
        config.image_api_url,
        config.image_model,
        config.image_api_key,
        config.request_timeout,
    )
    request_counts: dict[str, list[float]] = {}
    request_counts_lock = threading.Lock()

    class HCM1Handler(BaseHTTPRequestHandler):
        server_version = "HCM1/1.7.0"

        def send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
            self.send_header("X-HCM1-Version", config.version)
            origin = self.headers.get("Origin", "").rstrip("/")
            if origin and origin in config.cors_origins:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Vary", "Origin")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            origin = self.headers.get("Origin", "").rstrip("/")
            if origin not in config.cors_origins or not self.path.startswith("/v1/"):
                self.send_response(403)
                self.end_headers()
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")
            self.end_headers()

        def auth_cookie(self) -> str:
            cookies = self.headers.get("Cookie", "")
            for item in cookies.split(";"):
                name, separator, value = item.strip().partition("=")
                if separator and name == "hcm1_session":
                    return value
            return ""

        def current_user(self) -> dict | None:
            cookie_user = auth.validate_token(self.auth_cookie())
            if cookie_user:
                return cookie_user
            authorization = self.headers.get("Authorization", "")
            if authorization.startswith("Bearer "):
                return auth.validate_api_key(authorization[7:].strip())
            return None

        def send_auth_cookie(self, token: str, expires_text: str) -> None:
            expires = expires_text.split(".", 1)[0].replace("T", " ")
            secure = " Secure;" if self.headers.get("X-Forwarded-Proto") == "https" else ""
            return_token = (
                f"hcm1_session={token}; HttpOnly; SameSite=Strict; Path=/;"
                f" Max-Age={config.auth_cookie_days * 86400};{secure}"
            )
            self.send_header("Set-Cookie", return_token)

        def do_HEAD(self) -> None:
            if self.path in ("/static/hcm-ia-logo.png", "/favicon.ico", "/favicon.png"):
                logo_path = STATIC_DIR / "hcm-ia-logo.png"
                try:
                    body = logo_path.read_bytes()
                except FileNotFoundError:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                self.end_headers()
                return
            if self.path in ("/", "/chat", "/health"):
                body = b""
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                self.end_headers()
                return
            self.send_response(404)
            self.end_headers()

        def do_GET(self) -> None:
            if self.path == "/manifest.webmanifest":
                body = (STATIC_DIR / "manifest.webmanifest").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/manifest+json; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/sw.js":
                body = (STATIC_DIR / "sw.js").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Service-Worker-Allowed", "/")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/v1/auth/me":
                user = self.current_user()
                self.send_json(
                    200,
                    {
                        "authenticated": user is not None,
                        "user": user["username"] if user else None,
                        "role": user["role"] if user else None,
                        "owner": user["owner"] if user else False,
                        "nickname": config.owner_nickname if user and user["owner"] else None,
                    },
                )
                return
            if self.path == "/v1/api-keys":
                user = self.current_user()
                if not user:
                    self.send_json(401, {"error": "Inicia sesion para gestionar claves API"})
                    return
                try:
                    self.send_json(200, {"keys": auth.list_api_keys(user)})
                except AuthError as exc:
                    self.send_json(403, {"error": str(exc)})
                return
            if self.path in ("/static/hcm-ia-logo.png", "/favicon.ico", "/favicon.png"):
                logo_path = STATIC_DIR / "hcm-ia-logo.png"
                try:
                    body = logo_path.read_bytes()
                except FileNotFoundError:
                    self.send_json(404, {"error": "Logo no encontrado"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path in ("/", "/chat"):
                body = CHAT_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/health":
                self.send_json(
                    200,
                    {
                        "status": "ok",
                        "name": config.name,
                        "version": config.version,
                        "provider": config.provider,
                        "model": config.model,
                        "christmas": is_christmas(datetime.now()),
                        "cloud": True,
                        "public": True,
                    },
                )
                return
            if self.path == "/ready":
                self.send_json(200, {"ready": True, "database": "ok", "backend": config.provider})
                return
            if self.path.startswith("/v1/sessions/") and self.path.endswith("/messages"):
                user = self.current_user()
                if config.auth_required and user is None:
                    self.send_json(401, {"error": "Inicia sesion para acceder"})
                    return
                session_id = self.path.removeprefix("/v1/sessions/").removesuffix("/messages")
                owner_id = user["id"] if user else ""
                self.send_json(200, {"session_id": session_id, "messages": memory.history(session_id, owner_id)})
                return
            if self.path == "/v1/sessions":
                user = self.current_user()
                if config.auth_required and user is None:
                    self.send_json(401, {"error": "Inicia sesion para acceder"})
                    return
                owner_id = user["id"] if user else ""
                self.send_json(200, {"sessions": memory.list_sessions(owner_id)})
                return
            if self.path.startswith("/v1/sessions/") and self.path.endswith("/export"):
                user = self.current_user()
                if config.auth_required and user is None:
                    self.send_json(401, {"error": "Inicia sesion para acceder"})
                    return
                session_id = self.path.removeprefix("/v1/sessions/").removesuffix("/export")
                owner_id = user["id"] if user else ""
                body = json.dumps(
                    {"session_id": session_id, "messages": memory.history(session_id, owner_id)},
                    ensure_ascii=False,
                    indent=2,
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{session_id}.json"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_json(404, {"error": "Ruta no encontrada"})

        def do_DELETE(self) -> None:
            prefix = "/v1/sessions/"
            if self.path.startswith("/v1/api-keys/"):
                user = self.current_user()
                if not user:
                    self.send_json(401, {"error": "Inicia sesion para revocar claves API"})
                    return
                key_id = self.path.removeprefix("/v1/api-keys/").strip("/")
                try:
                    revoked = auth.revoke_api_key(user, key_id)
                    self.send_json(200, {"revoked": revoked})
                except AuthError as exc:
                    self.send_json(403, {"error": str(exc)})
                return
            if not self.path.startswith(prefix):
                self.send_json(404, {"error": "Ruta no encontrada"})
                return
            user = self.current_user()
            if config.auth_required and user is None:
                self.send_json(401, {"error": "Inicia sesion para acceder"})
                return
            session_id = self.path.removeprefix(prefix).strip("/")
            if not session_id:
                self.send_json(400, {"error": "Sesión invalida"})
                return
            memory.delete_session(session_id, user["id"] if user else "")
            sessions.pop(session_id, None)
            self.send_json(200, {"deleted": session_id})

        def do_POST(self) -> None:
            if self.path == "/v1/auth/register":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    request = json.loads(self.rfile.read(length).decode("utf-8"))
                    user = auth.register(
                        request.get("username", ""),
                        request.get("password", ""),
                    )
                    self.send_json(201, {"registered": True, "user": user["username"]})
                except (json.JSONDecodeError, UnicodeDecodeError, AuthError) as exc:
                    status = 400
                    self.send_json(status, {"error": str(exc)})
                return

            if self.path == "/v1/auth/login":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    request = json.loads(self.rfile.read(length).decode("utf-8"))
                    user = auth.authenticate(
                        request.get("username", ""),
                        request.get("password", ""),
                    )
                    token, expires_text = auth.create_token(user["id"])
                    body = json.dumps(
                        {
                            "authenticated": True,
                            "user": user["username"],
                            "role": user["role"],
                            "owner": user["owner"],
                            "nickname": config.owner_nickname if user["owner"] else None,
                        },
                        ensure_ascii=False,
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Set-Cookie",
                        f"hcm1_session={token}; HttpOnly; SameSite=Strict; Path=/;"
                        f" Max-Age={config.auth_cookie_days * 86400}"
                        f"{'; Secure' if self.headers.get('X-Forwarded-Proto') == 'https' else ''}"
                    )
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (json.JSONDecodeError, UnicodeDecodeError, AuthError) as exc:
                    self.send_json(401, {"error": str(exc)})
                return

            if self.path == "/v1/auth/logout":
                auth.revoke_token(self.auth_cookie())
                body = b'{"authenticated":false}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Set-Cookie",
                    "hcm1_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"
                )
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path == "/v1/images/generations":
                user = self.current_user()
                if config.auth_required and user is None:
                    self.send_json(401, {"error": "Inicia sesion para generar imagenes"})
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length <= 0 or length > config.max_request_bytes:
                        self.send_json(413, {"error": "Solicitud demasiado grande"})
                        return
                    request = json.loads(self.rfile.read(length).decode("utf-8"))
                    prompt = request.get("prompt", "")
                    size = request.get("size", "1024x1024")
                    if not isinstance(prompt, str) or not prompt.strip():
                        self.send_json(400, {"error": "El campo 'prompt' es obligatorio"})
                        return
                    if size not in {"256x256", "512x512", "1024x1024"}:
                        size = "1024x1024"
                    result = image_generator.generate(prompt.strip(), size)
                    self.send_json(200, {"image": result})
                except (json.JSONDecodeError, UnicodeDecodeError, ProviderError) as exc:
                    self.send_json(400 if isinstance(exc, ProviderError) else 400, {"error": str(exc)})
                return

            if self.path == "/v1/api-keys":
                user = self.current_user()
                if not user:
                    self.send_json(401, {"error": "Inicia sesion para crear claves API"})
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    request = json.loads(self.rfile.read(length).decode("utf-8"))
                    key = auth.create_api_key(user, request.get("name", "HCM-1"))
                    self.send_json(
                        201,
                        {
                            "id": key["id"],
                            "name": key["name"],
                            "prefix": key["prefix"],
                            "key": key["key"],
                            "warning": "Guarda esta clave ahora: no se volvera a mostrar",
                        },
                    )
                except (json.JSONDecodeError, UnicodeDecodeError, AuthError) as exc:
                    self.send_json(400, {"error": str(exc)})
                return

            user = self.current_user()
            if config.auth_required and user is None:
                self.send_json(401, {"error": "Inicia sesion para acceder"})
                return

            if self.path != "/v1/chat/completions":
                self.send_json(404, {"error": "Ruta no encontrada"})
                return

            forwarded = self.headers.get("X-Forwarded-For", "")
            client_ip = forwarded.split(",", 1)[0].strip() if forwarded else self.client_address[0]
            now = time.time()
            with request_counts_lock:
                recent = [
                    timestamp
                    for timestamp in request_counts.get(client_ip, [])
                    if now - timestamp < 60
                ]
                if len(recent) >= config.rate_limit_per_minute:
                    self.send_json(
                        429,
                        {"error": "Demasiadas solicitudes; espera un momento antes de continuar"},
                    )
                    return
                recent.append(now)
                request_counts[client_ip] = recent

            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > config.max_request_bytes:
                    self.send_json(413, {"error": "Solicitud demasiado grande"})
                    return
                request = json.loads(self.rfile.read(length).decode("utf-8"))
                messages = request.get("messages")
                reasoning = request.get("reasoning", "Med")
                characterization = request.get("characterization", "Formal")
                session_id = request.get("session_id")
                if not isinstance(messages, list) or not messages:
                    self.send_json(400, {"error": "El campo 'messages' debe ser una lista no vacia"})
                    return
                if not all(
                    isinstance(item, dict)
                    and isinstance(item.get("role"), str)
                    and isinstance(item.get("content"), str)
                    for item in messages
                ):
                    self.send_json(400, {"error": "Cada mensaje debe tener 'role' y 'content'"})
                    return

                if session_id:
                    sessions[session_id] = messages
                    memory.replace_history(session_id, messages, user["id"] if user else "")

                if request.get("stream") is True:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("X-Accel-Buffering", "no")
                    origin = self.headers.get("Origin", "").rstrip("/")
                    if origin and origin in config.cors_origins:
                        self.send_header("Access-Control-Allow-Origin", origin)
                        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                        self.send_header("Vary", "Origin")
                    self.end_headers()
                    chunks: list[str] = []
                    try:
                        for chunk in stream_provider(messages, reasoning, characterization):
                            chunks.append(chunk)
                            event = json.dumps({"delta": chunk}, ensure_ascii=False).encode("utf-8")
                            self.wfile.write(b"data: " + event + b"\n\n")
                            self.wfile.flush()
                    except ProviderError as exc:
                        event = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
                        self.wfile.write(b"data: " + event + b"\n\n")
                        self.wfile.flush()
                        self.wfile.write(b"data: [DONE]\n\n")
                        self.wfile.flush()
                        return
                    content = "".join(chunks)
                    if session_id:
                        sessions[session_id] = messages + [{"role": "assistant", "content": content}]
                        memory.save_user_and_assistant(
                            session_id,
                            next(
                                (item["content"] for item in reversed(messages) if item["role"] == "user"),
                                "",
                            ),
                            content,
                            user["id"] if user else "",
                        )
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                    return

                content = provider(messages, reasoning, characterization)
                if session_id:
                    sessions[session_id] = messages + [{"role": "assistant", "content": content}]
                    memory.save_user_and_assistant(
                        session_id,
                        next(
                            (item["content"] for item in reversed(messages) if item["role"] == "user"),
                            "",
                        ),
                        content,
                        user["id"] if user else "",
                    )

                self.send_json(200, {
                    "id": f"hcm1-{int(time.time())}",
                    "model": config.name,
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
                })
            except (json.JSONDecodeError, UnicodeDecodeError):
                self.send_json(400, {"error": "JSON invalido"})
            except ProviderError as exc:
                self.send_json(502, {"error": str(exc)})

        def log_message(self, format: str, *args: object) -> None:
            return

    return HCM1Handler


def serve(config: Config | None = None) -> ThreadingHTTPServer:
    config = config or Config.from_env()
    if config.provider.lower() in {"llama.cpp", "llamacpp", "openai", "openai-compatible"}:
        provider = OpenAICompatibleProvider(
            config.api_url,
            config.model,
            coding_model=config.coding_model,
            api_key=config.api_key,
            timeout=config.request_timeout,
            owner_name=config.owner_name,
            owner_nickname=config.owner_nickname,
        )
    else:
        provider = OllamaProvider(
            config.ollama_url,
            config.model,
            timeout=config.request_timeout,
            owner_name=config.owner_name,
            owner_nickname=config.owner_nickname,
            coding_model=config.coding_model,
        )
    memory = SessionMemory(config.auth_database)
    auth = AuthStore(
        config.auth_database,
        config.auth_cookie_days,
        config.owner_email,
        config.owner_name,
        config.owner_nickname,
    )
    sessions: dict[str, list[dict[str, str]]] = {}
    image_generator = ImageGenerator(
        config.image_api_url,
        config.image_model,
        config.image_api_key,
        config.request_timeout,
    )
    handler = create_handler(
        config,
        provider.chat,
        sessions,
        memory,
        provider.stream_chat,
        auth,
        image_generator,
    )
    return ThreadingHTTPServer((config.host, config.port), handler)
