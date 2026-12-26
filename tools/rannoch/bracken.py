"""Cover of each ground plant on the open hill (the cells no wood was set on), August, at years 0, 25, 50, 75, 100: bracken.py DEER; the finished run's own seed and settings (1-mapped); BRACKEN=stays and STAGE as in futures.py."""
import sys, numpy as np; sys.path.insert(0,'tools/rannoch')
import futures as F
from palimpsest.models.floor import Floor
held=float(sys.argv[1]); last={}
was=Floor._month
def month(self,y,m,much):
    t=was(self,y,m,much)
    if m==7: last.update(self=self,c=(np.asarray(t['cover'],float)*self.frac[...,None]).sum(-2),live=(np.asarray(t['live'],float)*self.frac[...,None]).sum(-2),names=t['kinds'],y=y)
    return t
Floor._month=month
F.tree_line()
if F.STAGE: F.seedlings_stand()
if F.STAYS: F.bracken_stays()
start=F.begun(F.BOX,1,'mapped',0); o=start[2]
w0=F.world
def world(*a,**k):
    w=w0(*a,**k); last['w']=w; adv=w.advance; n=[0]
    bog=F.part(w,'ground').bog.on
    def say(y):
        c=last['c']; 
        for nm,mask in (('open hill',o),('  off bog',o&~bog),('  on bog',o&bog)):
            print(f"deer {held:g} year {y} {nm}: "+', '.join(f"{k} {c[mask][:,i].mean():.2f}" for i,k in enumerate(last['names']))+f" | bracken over half on {100*(c[mask][:,list(last['names']).index('bracken')]>.5).mean():.0f} % of ha | kg/ha "+', '.join(f"{k} {last['live'][mask][:,i].mean():.0f}" for i,k in enumerate(last['names'])),flush=True)
    def advance(t,*a):
        if n[0]==0: say(0)
        r=adv(t,*a); n[0]+=5
        if n[0]%25==0: say(n[0])
        return r
    try: w.advance=advance
    except AttributeError: raise
    return w
F.world=world
r=F.one(F.BOX,1,'mapped',start,held,100)
print('wooded',100*(r['cover'][-1][o]>=.2).mean())
