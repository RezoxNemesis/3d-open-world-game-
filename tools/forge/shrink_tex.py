# Lumen City: textures embedded in the game's glb files at most 1024 px (2048 for chars); map at most 4096 px. Originals in work/tex_backup.

# shrink textures embedded in the game's glb files to at most 1024 px (originals kept in work/tex_backup)
import glob,json,struct,io,os,shutil,sys
from PIL import Image
G='/home/vikas/Games/LumenNYC'
BK=G+'/work/tex_backup'; os.makedirs(BK,exist_ok=True)
MAXD={'chars':2048}; saved=0
files=[]
for d in ('props','facade','vehicles','npcs','chars','interiors','weapons'): files+=glob.glob(f'{G}/game_data/{d}/*.glb')
for f in files:
    b=open(f,'rb').read(); jl=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+jl]); p=20+jl
    bl=struct.unpack('<I',b[p:p+4])[0]; BIN=b[p+8:p+8+bl]
    MAX=MAXD.get(os.path.relpath(f,G+'/game_data').split('/')[0],1024)
    imgv={im['bufferView']:im for im in j.get('images',[]) if 'bufferView' in im}
    change=False; newdata={}
    for vi,im in imgv.items():
        bv=j['bufferViews'][vi]; d=BIN[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']]
        I=Image.open(io.BytesIO(d))
        if max(I.size)<=MAX: continue
        k=MAX/max(I.size); I2=I.resize((max(1,int(I.size[0]*k)),max(1,int(I.size[1]*k))),Image.LANCZOS)
        o=io.BytesIO()
        if im.get('mimeType')=='image/jpeg': I2.convert('RGB').save(o,'JPEG',quality=90)
        else: I2.save(o,'PNG',optimize=False)
        newdata[vi]=o.getvalue(); change=True
    if not change: continue
    out=bytearray()
    for vi,bv in enumerate(j['bufferViews']):
        d=newdata[vi] if vi in newdata else BIN[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']]
        while len(out)%4: out+=b'\0'
        bv['byteOffset']=len(out); bv['byteLength']=len(d); out+=d
    while len(out)%4: out+=b'\0'
    j['buffers'][0]['byteLength']=len(out)
    js=json.dumps(j,separators=(',',':')).encode(); js+=b' '*((-len(js))%4)
    rel=os.path.relpath(f,G+'/game_data'); bk=os.path.join(BK,rel); os.makedirs(os.path.dirname(bk),exist_ok=True)
    if not os.path.isfile(bk): shutil.copy2(f,bk)
    tmp=f+'.tmp'
    with open(tmp,'wb') as fo:
        fo.write(struct.pack('<III',0x46546C67,2,12+8+len(js)+8+len(out))); fo.write(struct.pack('<II',len(js),0x4E4F534A)); fo.write(js)
        fo.write(struct.pack('<II',len(out),0x004E4942)); fo.write(out)
    os.replace(tmp,f); saved+=1; print('shrunk',rel,len(newdata))
# the map: at most 4096 px
mj=json.load(open(G+'/game_data/city.json')); mp=mj.get('map')
if mp:
    I=Image.open(G+'/game_data/'+mp['file']); w,h=I.size
    if max(w,h)>4096:
        if not os.path.isfile(BK+'/map.jpg'): shutil.copy2(G+'/game_data/'+mp['file'],BK+'/map.jpg')
        k=4096/max(w,h); I=I.resize((int(w*k),int(h*k)),Image.LANCZOS); I.save(G+'/game_data/'+mp['file'],quality=90)
        mp['mpp']=mp['mpp']*w/I.size[0]; mp['w'],mp['h']=I.size; json.dump(mj,open(G+'/game_data/city.json','w')); print('map',I.size,mp['mpp'])
print('DONE',saved)
