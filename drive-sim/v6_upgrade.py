#!/usr/bin/env python3
"""Coastline Drive V6: resilient graphics startup and rendering optimization."""
from pathlib import Path
p=Path("src/main.js")
s=p.read_text()
if "COASTLINE_DRIVE_V6" in s:
    print("Coastline Drive V6 already applied")
    raise SystemExit(0)

runtime=r"""
// COASTLINE_DRIVE_V6 — low-power WebGL recovery and playable 2D fallback.
function showCoastline2DFallback(reason){
  console.error("WebGL initialization failed; starting compatibility drive.",reason);
  const style=document.createElement('style');
  style.textContent='html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#081b20;color:#f5eee0;font-family:system-ui,sans-serif}#coast-compat{position:fixed;inset:0;background:#87b7c5;touch-action:none}#coast-compat canvas{width:100%;height:100%;display:block}#coast-hud{position:fixed;inset:18px 18px auto;display:flex;justify-content:space-between;pointer-events:none;text-shadow:0 2px 8px #001}#coast-hud strong{font-size:14px;letter-spacing:.16em}#coast-hud small{display:block;margin-top:5px;opacity:.8}#coast-speed{font-size:28px;font-weight:700;text-align:right}#coast-help{position:fixed;bottom:15px;left:50%;transform:translateX(-50%);font-size:12px;text-align:center;white-space:nowrap}#coast-touch{position:fixed;bottom:50px;left:0;right:0;display:flex;justify-content:space-between;padding:0 20px;pointer-events:none}#coast-touch button{pointer-events:auto;width:68px;height:58px;border:1px solid #ffffff80;border-radius:14px;background:#0b252c99;color:white;font-size:22px;touch-action:none}';
  const stage=document.createElement('div');stage.id='coast-compat';
  const canvas=document.createElement('canvas');stage.appendChild(canvas);
  const hud=document.createElement('div');hud.id='coast-hud';hud.innerHTML='<div><strong>COASTLINE DRIVE</strong><small>GRAPHICS COMPATIBILITY MODE</small></div><div id="coast-speed">000<small>KM/H</small></div>';stage.appendChild(hud);
  const help=document.createElement('div');help.id='coast-help';help.textContent='WASD / ARROWS TO DRIVE  •  SPACE TO BRAKE';stage.appendChild(help);
  const touch=document.createElement('div');touch.id='coast-touch';const keys={};
  for(const [key,label] of [['left','◀'],['brake','▼'],['gas','▲'],['right','▶']]){const b=document.createElement('button');b.textContent=label;touch.appendChild(b);b.addEventListener('pointerdown',e=>{e.preventDefault();keys[key]=true;b.setPointerCapture(e.pointerId)});for(const ev of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(ev,()=>keys[key]=false);}
  stage.appendChild(touch);document.body.replaceChildren(stage);
  const ctx=canvas.getContext('2d',{alpha:false});let speed=0,steer=0,travel=0,last=0,w=1,h=1,dpr=1;
  const resize=()=>{dpr=Math.min(devicePixelRatio||1,1.5);w=innerWidth;h=innerHeight;canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0)};addEventListener('resize',resize);resize();
  addEventListener('keydown',e=>{const k=e.key.toLowerCase();keys[k]=true;if(k.startsWith('arrow')||k===' ')e.preventDefault()});
  addEventListener('keyup',e=>keys[e.key.toLowerCase()]=false);addEventListener('blur',()=>Object.keys(keys).forEach(k=>keys[k]=false));
  const down=(...k)=>k.some(x=>keys[x]);
  function frame(now){const dt=Math.min((now-last)/1000||0,.04);last=now;
    const gas=down('w','arrowup','gas'),brake=down('s','arrowdown',' ','brake'),left=down('a','arrowleft','left'),right=down('d','arrowright','right');
    speed=Math.max(0,Math.min(58,speed+(gas?24:0)-(brake?48:4.5))*dt);steer+=(Number(right)-Number(left)-steer)*Math.min(1,dt*5);travel+=speed*dt*.014+steer*dt*.012;
    ctx.fillStyle='#91bac4';ctx.fillRect(0,0,w,h*.54);ctx.fillStyle='#4d9cad';ctx.fillRect(0,h*.47,w,h*.15);ctx.fillStyle='#d4c39a';ctx.fillRect(0,h*.59,w,h*.06);ctx.fillStyle='#507955';ctx.fillRect(0,h*.65,w,h*.35);
    const hy=h*.57,vx=w*.5+steer*40,rw=Math.min(w*.96,h*1.25),bottom=h*1.2;
    ctx.fillStyle='#d1c9b2';ctx.beginPath();ctx.moveTo(vx-rw*.09,hy);ctx.lineTo(vx+rw*.09,hy);ctx.lineTo(w*.5+rw*.72,bottom);ctx.lineTo(w*.5-rw*.72,bottom);ctx.closePath();ctx.fill();
    ctx.fillStyle='#343b3d';ctx.beginPath();ctx.moveTo(vx-rw*.075,hy);ctx.lineTo(vx+rw*.075,hy);ctx.lineTo(w*.5+rw*.62,bottom);ctx.lineTo(w*.5-rw*.62,bottom);ctx.closePath();ctx.fill();
    for(let i=0;i<18;i++){const z=(i/18+travel)%1,y=hy+z*z*h*.7,x=vx+(w*.5-vx)*z,ww=1+z*5;ctx.fillStyle=i%2?'#e8dfc8':'#d9b36d';ctx.fillRect(x-ww/2,y,ww,Math.max(1,z*16))}
    const cx=w*.5+steer*w*.07,cy=h*.78,cw=Math.max(42,Math.min(90,w*.105)),ch=cw*.58;ctx.save();ctx.translate(cx,cy);ctx.rotate(-steer*.13);ctx.fillStyle='#b83e2e';ctx.beginPath();ctx.roundRect(-cw/2,-ch/2,cw,ch,cw*.16);ctx.fill();ctx.fillStyle='#9bc3c7';ctx.beginPath();ctx.roundRect(-cw*.29,-ch*.38,cw*.58,ch*.35,5);ctx.fill();ctx.restore();
    const meter=document.getElementById('coast-speed');if(meter)meter.firstChild.textContent=String(Math.round(speed*3.6)).padStart(3,'0');requestAnimationFrame(frame);
  }requestAnimationFrame(frame);
}
function startCoastlineRenderer(){
  const Original=THREE.WebGLRenderer;
  try{
    THREE.WebGLRenderer=function(options={}){let error;const attempts=[
      {...options,antialias:false,powerPreference:'low-power',failIfMajorPerformanceCaveat:false,precision:'mediump',stencil:false,preserveDrawingBuffer:false},
      {...options,antialias:false,powerPreference:'default',failIfMajorPerformanceCaveat:false,precision:'mediump',stencil:false,preserveDrawingBuffer:false}
    ];for(const config of attempts){try{return new Original(config)}catch(e){error=e}}throw error||new Error('WebGL2 context unavailable')};
    THREE.WebGLRenderer.prototype=Original.prototype;
    initRenderer();THREE.WebGLRenderer=Original;
    if(renderer&&renderer.domElement)renderer.domElement.addEventListener('webglcontextlost',e=>{e.preventDefault();showCoastline2DFallback(new Error('GPU context lost'))},{once:true});
    return true;
  }catch(error){THREE.WebGLRenderer=Original;showCoastline2DFallback(error);return false}
}
"""
marker="function initRenderer() {"
if marker not in s: raise SystemExit("V6 could not find initRenderer declaration")
s=s.replace(marker,runtime+"\n"+marker,1)
boot_anchor="initRenderer();\n    trackSamples=Array.from"
if boot_anchor not in s: raise SystemExit("V6 could not find renderer boot sequence")
s=s.replace(boot_anchor,"if(!startCoastlineRenderer())return;\n    trackSamples=Array.from",1)

# Batch 480 curb sections, 60 studs and 120 roadside meshes into four GPU batches.
old=r"""  // Raised curb stones, reflective studs and roadside delineators.
  const curbMat=mat(0xb9b5a8,.9),redCurb=mat(0xb96b58,.85),studMat=new THREE.MeshStandardMaterial({color:0xffe5a8,emissive:0x8b6733,emissiveIntensity:.35}),postMat=mat(0xe9e5d9,.55);
  for(const side of [-1,1])for(let i=0;i<240;i++){
    const t=i/240,p=trackCurve.getPointAt(t),tan=trackCurve.getTangentAt(t),r=new THREE.Vector3(tan.z,0,-tan.x).normalize(),x=p.x+r.x*side*8.05,z=p.z+r.z*side*8.05;
    const curb=box(scene,[.72,.22,1.2],[x,.19,z],i%4===0?redCurb:curbMat,false);curb.rotation.y=Math.atan2(tan.x,tan.z);
    if(i%8===0)mesh(new THREE.BoxGeometry(.13,.06,.2),studMat,scene,[x-r.x*side*.34,.32,z-r.z*side*.34],false,false);
  }
  for(let i=0;i<60;i++){const t=i/60,p=trackCurve.getPointAt(t),tan=trackCurve.getTangentAt(t),r=new THREE.Vector3(tan.z,0,-tan.x).normalize(),side=i%2?1:-1,x=p.x+r.x*10.2*side,z=p.z+r.z*10.2*side;cylinderBetween(scene,[x,.2,z],[x,1.12,z],.09,.065,postMat,6);mesh(new THREE.BoxGeometry(.2,.22,.06),studMat,scene,[x,.86,z],false,false);}
"""
new=r"""  // COASTLINE_DRIVE_V6: instanced roadside dressing, reducing hundreds of draw calls.
  const curbMat=mat(0xb9b5a8,.9),redCurb=mat(0xb96b58,.85),studMat=new THREE.MeshStandardMaterial({color:0xffe5a8,emissive:0x8b6733,emissiveIntensity:.35}),postMat=mat(0xe9e5d9,.55);
  const plain=new THREE.InstancedMesh(new THREE.BoxGeometry(.72,.22,1.2),curbMat,360),painted=new THREE.InstancedMesh(new THREE.BoxGeometry(.72,.22,1.2),redCurb,120),studs=new THREE.InstancedMesh(new THREE.BoxGeometry(.13,.06,.2),studMat,60),posts=new THREE.InstancedMesh(new THREE.CylinderGeometry(.065,.09,.92,6),postMat,60),bands=new THREE.InstancedMesh(new THREE.BoxGeometry(.2,.22,.06),studMat,60),o=new THREE.Object3D();
  let pi=0,ri=0,si=0;
  for(const side of [-1,1])for(let i=0;i<240;i++){const t=i/240,p=trackCurve.getPointAt(t),tan=trackCurve.getTangentAt(t),r=new THREE.Vector3(tan.z,0,-tan.x).normalize(),x=p.x+r.x*side*8.05,z=p.z+r.z*side*8.05;
    o.position.set(x,.19,z);o.rotation.set(0,Math.atan2(tan.x,tan.z),0);o.scale.set(1,1,1);o.updateMatrix();if(i%4===0)painted.setMatrixAt(ri++,o.matrix);else plain.setMatrixAt(pi++,o.matrix);
    if(i%8===0){o.position.set(x-r.x*side*.34,.32,z-r.z*side*.34);o.updateMatrix();studs.setMatrixAt(si++,o.matrix)}
  }
  plain.count=pi;painted.count=ri;studs.count=si;
  for(const m of [plain,painted,studs]){m.instanceMatrix.needsUpdate=true;scene.add(m)}
  for(let i=0;i<60;i++){const t=i/60,p=trackCurve.getPointAt(t),tan=trackCurve.getTangentAt(t),r=new THREE.Vector3(tan.z,0,-tan.x).normalize(),side=i%2?1:-1,x=p.x+r.x*10.2*side,z=p.z+r.z*10.2*side;
    o.position.set(x,.66,z);o.rotation.set(0,0,0);o.scale.set(1,1,1);o.updateMatrix();posts.setMatrixAt(i,o.matrix);o.position.y=.86;o.updateMatrix();bands.setMatrixAt(i,o.matrix)}
  posts.instanceMatrix.needsUpdate=true;bands.instanceMatrix.needsUpdate=true;scene.add(posts,bands);
"""
if old not in s:
    print("V6 note: V4 changed the roadside block; keeping its existing geometry and applying graphics recovery")
else:
    s=s.replace(old,new,1)

# Add adaptive resolution only when the source render loop exposes the known call.
adaptive=r"""
// Adaptive resolution governor: preserve frame pacing on thermally constrained devices.
let coastQualityScale=1,coastQualityClock=0,coastQualityFrames=0;
const coastBaseDpr=Math.min(window.devicePixelRatio||1,(matchMedia('(pointer: coarse)').matches||innerWidth<800)?1.25:1.85);
function updateCoastlineQuality(dt){coastQualityClock+=dt;coastQualityFrames++;if(coastQualityClock<2||!renderer)return;
  const fps=coastQualityFrames/coastQualityClock;coastQualityClock=0;coastQualityFrames=0;
  const next=fps<38?Math.max(.62,coastQualityScale-.12):fps<48?Math.max(.72,coastQualityScale-.06):fps>57?Math.min(1,coastQualityScale+.035):coastQualityScale;
  if(Math.abs(next-coastQualityScale)>.015){coastQualityScale=next;renderer.setPixelRatio(coastBaseDpr*coastQualityScale);renderer.setSize(innerWidth,innerHeight,false)}
}
"""
if "renderer.render(scene, camera);" in s:
    s=s.replace(marker,adaptive+"\n"+marker,1)
    s=s.replace("renderer.render(scene, camera);","updateCoastlineQuality(dt);renderer.render(scene, camera);",1)
else:
    print("Adaptive scaler skipped: render call anchor unavailable")
p.write_text(s)
print("Coastline Drive V6 graphics recovery and optimization applied")
