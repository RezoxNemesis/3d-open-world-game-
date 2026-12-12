#!/usr/bin/env python3
from pathlib import Path
p=Path("src/main.js")
s=p.read_text()
def replace(old,new,label):
    global s
    if old not in s: raise SystemExit("Upgrade anchor missing: "+label)
    s=s.replace(old,new,1)
replace("let speed = 0, sideSlip = 0, yaw = 0, steerAngle = 0, rpm = 900, nitro = 1, nitroBoost = false;","let speed = 0, sideSlip = 0, yaw = 0, steerAngle = 0, rpm = 900, nitro = 1, nitroBoost = false;\nlet previousCarPos = new THREE.Vector3(), roadInfo = { distance: 0, tangent: new THREE.Vector3(0,0,1) };\nlet waterMaterial = null, waterTime = 0;\nconst palmTrunkMatrices = [], palmLeafMatrices = [];","state")
replace("renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.65));","const mobile = matchMedia('(pointer: coarse)').matches || window.innerWidth < 800;\n  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, mobile ? 1.25 : 1.85));","renderer")
replace("scene.fog = new THREE.FogExp2(0x9ac9d4, 0.00185);","scene.fog = new THREE.FogExp2(0x9ac9d4, 0.00135);","fog")
replace("sun.shadow.mapSize.set(2048, 2048);\n  sun.shadow.camera.left = -280; sun.shadow.camera.right = 280; sun.shadow.camera.top = 280; sun.shadow.camera.bottom = -280;","sun.shadow.mapSize.set(mobile ? 1024 : 2048, mobile ? 1024 : 2048);\n  sun.shadow.camera.left = -230; sun.shadow.camera.right = 230; sun.shadow.camera.top = 230; sun.shadow.camera.bottom = -230;","shadows")
replace("const water = mesh(new THREE.PlaneGeometry(2400, 2400), new THREE.MeshStandardMaterial({ color: 0x247d91, roughness: 0.32, metalness: 0.16 }), scene, [0, -2.3, 0], false, true);","waterMaterial = new THREE.MeshStandardMaterial({ color: 0x247d91, roughness: 0.24, metalness: 0.22 });\n  waterMaterial.onBeforeCompile = shader => { shader.uniforms.uCoastTime={value:0}; shader.vertexShader=shader.vertexShader.replace('#include <common>','#include <common>\\nuniform float uCoastTime;'); shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\\ntransformed.z += (sin(position.x*0.035+uCoastTime*0.7)+cos(position.y*0.028+uCoastTime*0.48))*0.13;'); waterMaterial.userData.shader=shader; };\n  const water = mesh(new THREE.PlaneGeometry(2400, 2400, 96, 96), waterMaterial, scene, [0, -2.3, 0], false, true);","animated water")
start=s.index("function makePalm(x, z, scale=1) {")
end=s.index("\nfunction makeTrack() {",start)
s=s[:start]+'''function makePalm(x,z,scale=1) {
  const height=12*scale, sway=rnd(-1.5,1.5)*scale, m=new THREE.Matrix4();
  m.compose(new THREE.Vector3(x+sway*.5,height*.5,z),new THREE.Quaternion().setFromEuler(new THREE.Euler(0,0,-Math.atan2(sway,height))),new THREE.Vector3(scale,height/12,scale));
  palmTrunkMatrices.push(m);
  for(let i=0;i<8;i++){
    const a=i/8*Math.PI*2, reach=rnd(5.5,7.2)*scale;
    const dir=new THREE.Vector3(Math.sin(a)*reach,rnd(-1.6,.1)*scale,Math.cos(a)*reach).normalize();
    const pos=new THREE.Vector3(x+sway,height,z).addScaledVector(dir,reach*.46), q=new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),dir), leaf=new THREE.Matrix4();
    leaf.compose(pos,q,new THREE.Vector3(scale,scale,scale)); palmLeafMatrices.push(leaf);
  }
}
function createPalmFrondGeometry(){
  const positions=[],addTri=(a,b,c)=>positions.push(...a,...b,...c);
  const stemY0=-3.05,stemY1=3.05;
  addTri([-.055,stemY0,0],[.055,stemY0,0],[.055,stemY1,0]);
  addTri([-.055,stemY0,0],[.055,stemY1,0],[-.055,stemY1,0]);
  for(let i=0;i<13;i++){
    const t=i/12,y=stemY0+t*(stemY1-stemY0),drop=1.15*t*t;
    const len=(.42+Math.sin(Math.PI*t)*1.05)*(1-.22*t);
    const root=[0,y,-drop],left=[-len,y-.48,-drop-.72*len],leftTip=[-len*.86,y-.82,-drop-.95*len];
    const right=[len,y-.48,-drop-.72*len],rightTip=[len*.86,y-.82,-drop-.95*len];
    addTri(root,left,leftTip);addTri(root,leftTip,[0,y-.08,-drop-.02]);
    addTri(root,[0,y-.08,-drop-.02],rightTip);addTri(root,rightTip,right);
  }
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));g.computeVertexNormals();return g;
}
function buildPalmInstances(){
  const trunks=new THREE.InstancedMesh(new THREE.CylinderGeometry(.24,.72,12,8),mat(0x8a6844),palmTrunkMatrices.length);
  palmTrunkMatrices.forEach((m,i)=>trunks.setMatrixAt(i,m)); trunks.castShadow=true; trunks.instanceMatrix.needsUpdate=true; scene.add(trunks);
  const leaves=new THREE.InstancedMesh(createPalmFrondGeometry(),new THREE.MeshStandardMaterial({color:0xffffff,roughness:.92,side:THREE.DoubleSide}),palmLeafMatrices.length);
  palmLeafMatrices.forEach((m,i)=>{leaves.setMatrixAt(i,m);leaves.setColorAt(i,new THREE.Color(i%2?0x397b51:0x236346));}); leaves.castShadow=true; leaves.instanceMatrix.needsUpdate=true; scene.add(leaves);
}
'''+s[end:]
replace("  makeTrack();\n  buildCar();","  makeTrack();\n  buildPalmInstances();\n  buildCar();","palm instancing")
replace("checkpoints.push({position:p,group,ring});","checkpoints.push({position:p,tangent:tan.clone().normalize(),group,ring});","checkpoint tangent")
replace("carPos.copy(p).addScaledVector(t,-4);carPos.y=0.05;","carPos.copy(p).addScaledVector(t,-4);carPos.y=0.05;previousCarPos.copy(carPos);","start position")
anchor="function updateCar(dt) {"
road="""function findRoadInfo(position){
  let best=Infinity,point=null,tangent=null;
  for(let i=0;i<trackSamples.length;i+=2){const p=trackSamples[i],dx=position.x-p.x,dz=position.z-p.z,d=dx*dx+dz*dz;if(d<best){best=d;point=p;tangent=trackCurve.getTangentAt(i/trackSamples.length);}}
  tangent=tangent||new THREE.Vector3(0,0,1);
  const side=new THREE.Vector3(tangent.z,0,-tangent.x).normalize();
  return {distance:Math.sqrt(best),signed:point?(position.x-point.x)*side.x+(position.z-point.z)*side.z:0,tangent,point};
}
"""
replace(anchor,road+anchor,"road query")
old="""  const speedAbs=Math.abs(speed), speedFactor=clamp(speedAbs/9,0.12,1.85);
  steerAngle=damp(steerAngle,steer*0.52,5.6,dt);
  const turnAuthority=(0.28+speedFactor*0.8)*(handbrake?1.23:1);
  yaw+=steerAngle*turnAuthority*Math.sign(speed||1)*dt;
  if(handbrake&&speedAbs>8) sideSlip=damp(sideSlip,steer*speedAbs*0.3,1.5,dt);
  else sideSlip=damp(sideSlip,0,handbrake?2.0:5.5,dt);
  forward.set(Math.sin(yaw),0,Math.cos(yaw));right.set(-Math.cos(yaw),0,Math.sin(yaw));
  carPos.addScaledVector(forward,speed*dt);carPos.addScaledVector(right,sideSlip*dt);
  // Keep the player on the sculpted island. Grass slows the car; it never hard-snaps back to the road.
  const radius=Math.hypot(carPos.x,carPos.z);
  if(radius>338) {speed*=Math.exp(-3.2*dt);sideSlip*=Math.exp(-4*dt);}
"""
new="""  const speedAbs=Math.abs(speed),speedFactor=clamp(speedAbs/11,.08,2.05);
  steerAngle=damp(steerAngle,-steer*.56,7.2,dt); // V5: left/right input polarity corrected
  yaw+=steerAngle*(.18+speedFactor*.72)*(handbrake?.58:1)*Math.sign(speed||1)*dt;
  sideSlip=damp(sideSlip,handbrake&&speedAbs>9?steer*speedAbs*.34:0,handbrake?1.65:7.8,dt);
  forward.set(Math.sin(yaw),0,Math.cos(yaw));right.set(-Math.cos(yaw),0,Math.sin(yaw));
  previousCarPos.copy(carPos);carPos.addScaledVector(forward,speed*dt);carPos.addScaledVector(right,sideSlip*dt);
  roadInfo=findRoadInfo(carPos);
  const offRoad=Math.max(0,roadInfo.distance-8.1);
  if(offRoad>0){const severity=clamp(offRoad/8,0,1);speed*=Math.exp(-(1.4+severity*3.8)*dt);sideSlip*=Math.exp(-2.4*dt);
    if(roadInfo.distance>12.1&&roadInfo.point){const side=new THREE.Vector3(roadInfo.tangent.z,0,-roadInfo.tangent.x).normalize(),edge=roadInfo.point.clone().addScaledVector(side,Math.sign(roadInfo.signed)*12.1);carPos.x=THREE.MathUtils.damp(carPos.x,edge.x,5.5,dt);carPos.z=THREE.MathUtils.damp(carPos.z,edge.z,5.5,dt);}}
  const radius=Math.hypot(carPos.x,carPos.z);
  if(radius>338){speed*=Math.exp(-5*dt);sideSlip*=Math.exp(-5.5*dt);}
"""
replace(old,new,"driving physics")
replace("const bodyRoll=clamp(-steerAngle*speedFactor*0.16-sideSlip*0.009,-0.14,0.14);\n  carRoot.rotation.set(0,yaw,bodyRoll);","const bodyRoll=clamp(-steerAngle*speedFactor*.19-sideSlip*.011,-.18,.18);\n  carRoot.rotation.z=bodyRoll;carRoot.rotation.x=clamp(-Math.abs(speed)*.0015+(brake?.035:0),-.045,.06);carRoot.rotation.y=yaw;","body dynamics")
replace("  const d=Math.hypot(carPos.x-gate.position.x,carPos.z-gate.position.z);","  const before=new THREE.Vector3(previousCarPos.x-gate.position.x,0,previousCarPos.z-gate.position.z).dot(gate.tangent);\n  const after=new THREE.Vector3(carPos.x-gate.position.x,0,carPos.z-gate.position.z).dot(gate.tangent);\n  const side=new THREE.Vector3(gate.tangent.z,0,-gate.tangent.x);\n  const lateral=Math.abs(new THREE.Vector3(carPos.x-gate.position.x,0,carPos.z-gate.position.z).dot(side));\n  const crossed=before<0&&after>=0&&lateral<8.4;","checkpoint crossing")
replace("  if(d<12) {","  if(crossed) {","checkpoint trigger")
replace("  const dt=Math.min(clock.getDelta(),0.04);","  const dt=Math.min(clock.getDelta(),0.033);\n  waterTime+=dt;if(waterMaterial?.userData.shader)waterMaterial.userData.shader.uniforms.uCoastTime.value=waterTime;","frame and water")
replace("function resize() {if(!renderer)return;camera.aspect=window.innerWidth/window.innerHeight;camera.updateProjectionMatrix();renderer.setSize(window.innerWidth,window.innerHeight);}","function resize() {if(!renderer)return;camera.aspect=window.innerWidth/window.innerHeight;camera.updateProjectionMatrix();renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,(matchMedia('(pointer: coarse)').matches||window.innerWidth<800)?1.25:1.85));renderer.setSize(window.innerWidth,window.innerHeight);}","resize")
replace("  if(state==='menu')buildCar();","  if(state==='menu'){buildCar();setCarAtStart();}","menu car preview")
replace("    setCarAtStart();bindControls();pickCar(0);","    bindControls();pickCar(0);setCarAtStart();","initial car preview")
replace("  window.addEventListener('blur',()=>Object.keys(keys).forEach(k=>keys[k]=false));","  window.addEventListener('blur',()=>{Object.keys(keys).forEach(k=>keys[k]=false);Object.keys(touch).forEach(k=>touch[k]=false);document.querySelectorAll('[data-control]').forEach(b=>b.classList.remove('pressed'));});\n  document.addEventListener('visibilitychange',()=>{if(document.hidden&&state==='running')pauseRun();});","focus safety")
p.write_text(s)
