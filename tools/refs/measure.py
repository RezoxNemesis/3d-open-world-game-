# side-view silhouette -> profile points. measure.py img x0 y0 x1 y1 wheelF_x wheelR_x wheel_cy wheel_r real_wb real_h [skip_x0 skip_x1]
import sys, numpy as np
from PIL import Image
a=sys.argv; im=np.asarray(Image.open(a[1]).convert('RGB')).astype(float)
X0,Y0,X1,Y1=map(int,a[2:6]); wf,wr,cy,r=map(float,a[6:10]); wb,hreal=float(a[10]),float(a[11])
side=im[Y0:Y1,X0:X1]; bg=np.median(side[:15].reshape(-1,3),axis=0)
m=np.abs(side-bg).sum(2)>45
H,W=m.shape
top=np.array([np.argmax(m[:,x]) if m[:,x].any() else H for x in range(W)],float)
if len(a)>13:
    for x in range(int(a[12])-X0,int(a[13])-X0): top[x]=np.nan
idx=np.arange(W); g=~np.isnan(top); top=np.interp(idx,idx[g],top[g])
cols=np.nonzero(top<H-30)[0]; x0,x1=cols.min(),cols.max()
pxm=(wr-wf)/wb; ground=cy+r-Y0
L=(x1-x0)/pxm; hmax=(ground-top[x0:x1].min())/pxm; k=hreal/hmax
print('L %.2f  height %.2f (scaled by %.3f)  R %.3f  front overhang %.2f'%(L,hmax,k,r/pxm,(wf-X0-x0)/pxm))
pts=[]
for xm in np.linspace(0,L,24):
    xp=int(round(x0+xm*pxm)); xp=min(max(xp,x0+1),x1-1)
    pts.append((round(xm,2),round((ground-top[xp-2:xp+3].min())/pxm*k,3)))
print(pts)
