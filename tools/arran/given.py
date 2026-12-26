"""The given mainland: given.py MARGIN OUT. As the margin has it until 10,000 BP; from then every kind of the 14 at one seed a m2 a year on every square of the ring but Arran's own.
On the whole mainland, not its margin alone: in Britain-2 hazel and oak are never more than 4 km from where they landed, and the margin lies 9 km and more from Arran. A round date of ours, the same for all."""
import numpy as np,sys,os
z=np.load(sys.argv[1]); G=z["seed"].copy(); bp=z["bp"]; assert G.shape[1:]==(22,20,14),G.shape
x=160+(np.arange(20)+.5)*4; y=690-(np.arange(22)+.5)*4; X,Y=np.meshgrid(x,y); q=~((X>185)&(X<207)&(Y>619)&(Y<653))
late=np.flatnonzero(bp<=10000); assert bp[late[0]]==10000,bp[late[0]]
for i in late: G[i][q]=1
np.savez_compressed(sys.argv[2]+".tmp.npz",bp=bp,taxa=z["taxa"],cell_m=z["cell_m"],seed=G); os.replace(sys.argv[2]+".tmp.npz",sys.argv[2])
print("given from",int(bp[late[0]]),"on",int(q.sum()),"squares, Arran's own left:",int((~q).sum()))
