"""Why ground near the box's edge is more wooded than the rest at 5 deer (dry bound, no trees on bog): near and far matched by height and distance to seeding wood, in both goes."""
import numpy as np, futures as F
from tell import load
from scipy.ndimage import distance_transform_edt as edt
y,x=np.mgrid[:110,:110]; ds=np.stack([y,109-y,x,109-x]); e=(ds.min(0)+.5)/10; side=ds.argmin(0)
with np.load(F.MAP) as z:
    W=np.stack([z[k] for k in F.WOOD]); on=np.nan_to_num(W.sum(0))>=.5; pl=np.nan_to_num(W,nan=-1).argmax(0)==3
seedw=on&~pl; allw=(edt(~seedw)*.1)[30:140,30:140]; ins=seedw.copy(); m=np.zeros_like(on); m[30:140,30:140]=1; ins&=m; inw=(edt(~ins)*.1)[30:140,30:140]
R=[load('run2',f'{s}-dry-5') for s in (1,2,3)]; O=[load('run',f'{s}-dry-5') for s in (1,2,3)]
r=R[0]; o=r['open']&(r['height']<600); off=o&~r['bog']; h=r['height']
sh=lambda S,p:100*np.mean([(q['cover'][-1][p]>=.2).mean() for q in S]) if p.any() else np.nan
near=e<1.5
print('all: near %.1f far %.1f'%(sh(R,o&near),sh(R,o&~near)),'| bog share near %.2f far %.2f'%(r['bog'][o&near].mean(),r['bog'][o&~near].mean()),'| median height %d %d'%(np.median(h[o&near]),np.median(h[o&~near])),'| km to seeding wood %.2f %.2f'%(np.median(allw[o&near]),np.median(allw[o&~near])))
def matched(S,dist):
    H=np.digitize(h,[250,300,350,400,450,500,550]); D=np.digitize(dist,[.15,.35,.65,1.0,1.5]); a=b=n=0
    for i in range(8):
        for j in range(6):
            p=off&(H==i)&(D==j); k,l=p&near,p&~near
            if k.sum()>=5 and l.sum()>=5: w=min(k.sum(),l.sum()); a+=w*sh(S,k);b+=w*sh(S,l);n+=w
    return a/n,b/n,n
print('off bog: near %.1f far %.1f'%(sh(R,off&near),sh(R,off&~near)))
print('same height and same km to seeding wood, wood outside counted: near %.1f far %.1f (%d ha)'%matched(R,allw))
print('same, first go (assumed wood): near %.1f far %.1f'%matched(O,allw)[:2])
print('same height, km to seeding wood in the box only: near %.1f far %.1f'%matched(R,inw)[:2])
for i,n in enumerate(('north','south','west','east')):
    p=o&near&(side==i); print(n,p.sum(),'ha now %.0f before %.0f, bog %.2f, h %d'%(sh(R,p),sh(O,p),r['bog'][p].mean(),np.median(h[p])))
closer=off&(allw<inw-.05); print('off bog, outside wood nearer than any inside: %d ha, %.0f %%; the rest near %.0f %%'%(closer.sum(),sh(R,closer),sh(R,off&near&~closer)))
# trees on bog
T=load('run2','1-dry-thin-0'); g=T['bog']&(h<600)
for n,p in (('todays wood on bog',g&T['wood']),('open bog',g&T['open']),('open off bog',off)): print(n,'cover at 0/50/100',[round(float(T['cover'][i][p].mean()),2) for i in (0,10,20)],'wooded',round(float((T['cover'][-1][p]>=.2).mean()),2))
c=T['cover'][-1]; print('empty hectares in closed wood, no deer',round(float((c[off]<.05).mean()),3))
