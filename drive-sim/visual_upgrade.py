#!/usr/bin/env python3
from pathlib import Path
p = Path('src/main.js')
s = p.read_text()
if 'COASTLINE_VISUAL_UPGRADE_V2' in s:
    print('Visual upgrade already applied')
    raise SystemExit(0)

def replace_once(old, new, label):
    global s
    if old not in s:
        raise SystemExit('Visual upgrade anchor missing: ' + label)
    s = s.replace(old, new, 1)

helpers = r'''// COASTLINE_VISUAL_UPGRADE_V2 — self-contained procedural materials and environment dressing.
function surfaceTexture(base,fleck,count=24000,seed=7){
  const c=document.createElement('canvas');c.width=c.height=512;const x=c.getContext('2d');x.fillStyle=base;x.fillRect(0,0,512,512);
  let n=seed>>>0;const r=()=>{n=(n*1664525+1013904223)>>>0;return n/4294967296;};
  for(let i=0;i<count;i++){x.globalAlpha=.025+r()*.12;x.fillStyle=fleck;const z=.3+r()*1.8;x.fillRect(r()*512,r()*512,z,z);}x.globalAlpha=1;
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=4;return t;
}
const grassTexture=surfaceTexture('#71895a','#d4c58a',52000,21);
const roadTexture=surfaceTexture('#34383a','#aeb1a6',65000,31);
const sandTexture=surfaceTexture('#c7b184','#f1dfb7',30000,43);
const plasterTexture=surfaceTexture('#d8cbb6','#fff4e2',12000,57);
function addGrassDetails(){
  const count=14500,inst=new THREE.InstancedMesh(new THREE.ConeGeometry(.085,.72,5),new THREE.MeshStandardMaterial({color:0x78945b,roughness:1}),count),o=new THREE.Object3D();
  let placed=0,attempts=0;while(placed<count&&attempts<count*12){attempts++;const a=rnd(0,Math.PI*2),r=Math.sqrt(rnd(0,1))*318,x=Math.cos(a)*r,z=Math.sin(a)*r;let near=Infinity;for(let j=0;j<trackSamples.length;j+=3){const p=trackSamples[j],dx=x-p.x,dz=z-p.z;near=Math.min(near,dx*dx+dz*dz);}if(near<125)continue;o.position.set(x,-.03,z);o.rotation.set(rnd(-.1,.1),rnd(0,6.28),rnd(-.1,.1));const h=rnd(.65,1.55);o.scale.set(rnd(.7,1.4),h,rnd(.7,1.4));o.updateMatrix();inst.setMatrixAt(placed,o.matrix);inst.setColorAt(placed,new THREE.Color().setHSL(.24,.3,.27+rnd(0,.17)));placed++;}inst.count=placed;inst.instanceMatrix.needsUpdate=true;scene.add(inst);
}
'''
replace_once('function initRenderer() {', helpers + 'function initRenderer() {', 'surface helpers')
for old, new, label in [
 ('renderer.toneMappingExposure = 1.12;', 'renderer.toneMappingExposure = 1.03;', 'exposure'),
 ('scene.background = new THREE.Color(0x9ac9d4);', 'scene.background = new THREE.Color(0x8eb7c2);', 'sky'),
 ('scene.fog = new THREE.FogExp2(0x9ac9d4, 0.00135);', 'scene.fog = new THREE.FogExp2(0x9db9b4, 0.00105);', 'fog'),
 ('const hemi = new THREE.HemisphereLight(0xd8f2ff, 0x637454, 1.55);', 'const hemi = new THREE.HemisphereLight(0xd9efff, 0x536047, 1.75);', 'hemisphere light'),
 ('const sun = new THREE.DirectionalLight(0xffe0b0, 3.0);', 'const sun = new THREE.DirectionalLight(0xffe0b8, 3.4);', 'sun light'),
 ('const island = mesh(new THREE.CircleGeometry(355, 128), mat(0x65875c), scene, [0, -0.44, 0], false, true);', 'const groundMat=new THREE.MeshStandardMaterial({color:0xffffff,map:grassTexture,roughness:1});grassTexture.repeat.set(8,8);\n  const island = mesh(new THREE.CircleGeometry(355, 160), groundMat, scene, [0, -0.44, 0], false, true);', 'island material'),
 ('const grass = mesh(new THREE.CircleGeometry(326, 128), mat(0x64875a), scene, [0, -0.27, 0], false, true);', 'const grass = mesh(new THREE.CircleGeometry(326, 160), groundMat, scene, [0, -0.27, 0], false, true);', 'grass material'),
 ('const beach = mesh(new THREE.RingGeometry(326, 355, 128), mat(0xd2b77d, 0.94), scene, [0, -0.32, 0], false, true);', 'const beachMat=new THREE.MeshStandardMaterial({color:0xffffff,map:sandTexture,roughness:1});sandTexture.repeat.set(5,2);\n  const beach = mesh(new THREE.RingGeometry(326, 355, 160), beachMat, scene, [0, -0.32, 0], false, true);', 'beach material'),
 ('const asphalt=mat(0x353b3d,0.94); mesh(geo,asphalt,scene,null,false,true);', 'const asphalt=new THREE.MeshStandardMaterial({color:0xffffff,map:roadTexture,roughness:.96});roadTexture.repeat.set(1.5,1);mesh(geo,asphalt,scene,null,false,true);', 'asphalt material'),
 ('trackSamples=Array.from({length:240},(_,i)=>trackCurve.getPointAt(i/240));', 'trackSamples=Array.from({length:240},(_,i)=>trackCurve.getPointAt(i/240));\n    addGrassDetails();', 'grass scatter')]:
    replace_once(old, new, label)
start=s.index('function makeBuilding(')
end=s.index('function makePalm(', start)
s=s[:start]+r'''function makeBuilding(x,z,color,seed){
  const g=new THREE.Group();g.position.set(x,0,z);g.rotation.y=rnd(-.3,.3);scene.add(g);
  const w=rnd(17,27),d=rnd(13,22),h=rnd(8,13);
  const wall=new THREE.MeshStandardMaterial({color,map:plasterTexture,roughness:.9}),trim=mat(0xf0e6d2),wood=mat(0x76513b,.84),glass=new THREE.MeshPhysicalMaterial({color:0x233f4b,roughness:.15,metalness:.18,clearcoat:.85});
  box(g,[w,h,d],[0,h/2,0],wall);box(g,[w+1.5,.48,d+1.5],[0,h+.12,0],mat(seed%2?0x895647:0x755747,.92));
  box(g,[w+2,.18,d+2],[0,h+.42,0],trim,false);
  for(const side of [-1,1]){
    for(let j=0;j<3;j++){
      const wx=(j-1)*w*.29,wy=h*.61,zz=side*(d/2+.16);
      box(g,[3.35,3.25,.24],[wx,wy,zz],trim,false);box(g,[2.72,2.62,.08],[wx,wy,zz+side*.14],glass,false);
      box(g,[.09,2.65,.09],[wx,wy,zz+side*.2],trim,false);box(g,[2.8,.09,.09],[wx,wy,zz+side*.2],trim,false);
      box(g,[3.55,.22,.5],[wx,wy-1.78,zz+side*.22],trim,false);box(g,[3.55,.2,.34],[wx,wy+1.78,zz+side*.18],trim,false);
      if(seed%3===0){box(g,[3.7,.12,.8],[wx,wy-2.0,zz+side*.42],wood,false);for(let k=0;k<3;k++)box(g,[.07,1.15,.1],[wx+(k-1)*.98,wy,zz+side*.24],trim,false);}
    }
  }
  box(g,[3.7,5.3,.32],[0,2.65,d/2+.24],wood,false);box(g,[1.5,3.3,.08],[0,2.7,d/2+.43],glass,false);box(g,[2,.22,.16],[0,4.45,d/2+.42],trim,false);
  for(const sx of [-2.7,2.7]){box(g,[.16,.55,.18],[sx,3.25,d/2+.42],wood,false);mesh(new THREE.SphereGeometry(.13,8,6),new THREE.MeshBasicMaterial({color:0xffd49b}),g,[sx,3.4,d/2+.55],false,false);}
  const awning=box(g,[w*.86,.42,2.9],[0,h*.48,d/2+1.4],mat(seed%2?0xd7a16e:0xe7d8bd),false);awning.rotation.x=-.08;
  box(g,[2.8,.65,2.2],[w*.27,h+.9,-d*.18],mat(0x6e6d64),false);cylinderBetween(g,[-w*.25,h+.45,-d*.22],[-w*.25,h+2.2,-d*.22],.45,.38,mat(0x9b8a72),8);
  for(let i=0;i<4;i++){const shrub=mesh(new THREE.IcosahedronGeometry(1.2,1),mat(i%2?0x456c46:0x5b7c4d),g,[(i-1.5)*3.4,.85,d/2+4],true,true);shrub.scale.set(1.25,.8,1);}
  box(g,[5,.32,2.1],[0,.18,d/2+1.6],trim,false);
  if(seed%3===0)for(const side of [-1,1]){box(g,[.35,.18,5],[side*(w/2+.65),h*.55,0],wood,false);box(g,[.12,.85,5],[side*(w/2+.85),h*.55,0],trim,false);for(let k=0;k<5;k++)box(g,[.08,.72,.08],[side*(w/2+.85),h*.55,(k-2)*.9],trim,false);}
}
''' + s[end:]
road_dress=r'''  // Raised curb stones, reflective studs and roadside delineators.
  const curbMat=mat(0xb9b5a8,.9),redCurb=mat(0xb96b58,.85),studMat=new THREE.MeshStandardMaterial({color:0xffe5a8,emissive:0x8b6733,emissiveIntensity:.35}),postMat=mat(0xe9e5d9,.55);
  for(const side of [-1,1])for(let i=0;i<240;i++){
    const t=i/240,p=trackCurve.getPointAt(t),tan=trackCurve.getTangentAt(t),r=new THREE.Vector3(tan.z,0,-tan.x).normalize(),x=p.x+r.x*side*8.05,z=p.z+r.z*side*8.05;
    const curb=box(scene,[.72,.22,1.2],[x,.19,z],i%4===0?redCurb:curbMat,false);curb.rotation.y=Math.atan2(tan.x,tan.z);
    if(i%8===0)mesh(new THREE.BoxGeometry(.13,.06,.2),studMat,scene,[x-r.x*side*.34,.32,z-r.z*side*.34],false,false);
  }
  for(let i=0;i<60;i++){const t=i/60,p=trackCurve.getPointAt(t),tan=trackCurve.getTangentAt(t),r=new THREE.Vector3(tan.z,0,-tan.x).normalize(),side=i%2?1:-1,x=p.x+r.x*10.2*side,z=p.z+r.z*10.2*side;cylinderBetween(scene,[x,.2,z],[x,1.12,z],.09,.065,postMat,6);mesh(new THREE.BoxGeometry(.2,.22,.06),studMat,scene,[x,.86,z],false,false);}
'''
replace_once('  // Dashed cream centre line and short rumble strips at the bends.', road_dress+'  // Dashed cream centre line and short rumble strips at the bends.', 'road dressing')
furniture=r'''  // Timber promenade benches, stone planters and coastal bollards.
  const benchWood=mat(0x8b6244,.86),benchMetal=mat(0x414c4d,.52,.35),planterMat=mat(0xb2a58b,.95);
  for(let i=0;i<8;i++){const x=-235+i*12,z=232+(i%2)*7,bench=new THREE.Group();bench.position.set(x,0,z);bench.rotation.y=-.34;scene.add(bench);
    for(let k=0;k<4;k++)box(bench,[4.2,.16,.34],[0,.85,(k-1.5)*.38],benchWood,false);box(bench,[4.2,.16,.38],[0,1.55,-.72],benchWood,false);
    for(const sx of [-1.65,1.65]){box(bench,[.18,.85,.18],[sx,.45,0],benchMetal,false);box(bench,[.18,1.2,.18],[sx,1.15,-.7],benchMetal,false);}
    box(scene,[3.2,1.1,2.2],[x+4,.55,z+2],planterMat,false);for(let k=0;k<4;k++)mesh(new THREE.IcosahedronGeometry(.7,1),mat(k%2?0x4e794c:0x64814f),scene,[x+3+k*.7,1.5,z+2],true,true);
  }
  for(let i=0;i<18;i++){const a=i/18*Math.PI*2,r=244,x=Math.cos(a)*r,z=Math.sin(a)*r;mesh(new THREE.CylinderGeometry(.18,.23,1.2,10),benchMetal,scene,[x,.6,z],true,true);}
'''
replace_once('  // Distant lighthouse at the north-east point.', furniture+'  // Distant lighthouse at the north-east point.', 'promenade furniture')
p.write_text(s)
print('Visual upgrade applied')
