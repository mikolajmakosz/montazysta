# Biała ramka obrazu na ekranie mierzona bezpośrednio na każdej klatce (zdjęcie w środku ma własny najazd,
# więc SIFT na treści kłamie). Każdy bok = parabola; okno szukania wokół boku z klatki obok.
import cv2,numpy as np,json
def tophat(t):
    g=cv2.cvtColor(cv2.imread(f'kl/{t:03d}.png'),cv2.COLOR_BGR2GRAY).astype(np.float32)
    th=cv2.morphologyEx(g,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_RECT,(7,7)))
    return cv2.GaussianBlur(th,(5,5),0)
def sub(p):
    i=int(np.argmax(p))
    if 0<i<len(p)-1:
        a,b,c=p[i-1],p[i],p[i+1]; return i+0.5*(a-c)/(a-2*b+c-1e-6)
    return float(i)
def fit(u,v,prev):
    u,v=np.array(u),np.array(v)
    if len(u)<8: return prev
    for _ in range(4):
        c=np.polyfit(u,v,2); r=np.abs(np.polyval(c,u)-v); k=r<max(1.2,2.5*np.median(r))
        if k.sum()<8: break
        u,v=u[k],v[k]
    if len(u)<8: return prev
    return np.polyfit(u,v,2)
def corner(ch,cv):
    x=np.polyval(cv,600)
    for _ in range(30): y=np.polyval(ch,x); x=np.polyval(cv,y)
    return np.array([x,np.polyval(ch,x)])
d0=json.load(open('track.json'))
cur=None
W=10
res={}
for t in range(103,-1,-1):
    th=tophat(t)
    if cur is None:
        cur={'t':np.array([1.45628964e-04,-9.47263586e-02,3.82569179e+02]),'b':np.array([-1.30903244e-04,9.62247075e-02,8.11372732e+02]),
             'l':np.array([9.82267665e-05,-1.25111063e-01,9.72068474e+01]),'r':np.array([-1.45031386e-04,1.72413958e-01,6.27037919e+02])}
    TL,TR,BR,BL=corner(cur['t'],cur['l']),corner(cur['t'],cur['r']),corner(cur['b'],cur['r']),corner(cur['b'],cur['l'])
    nw={}
    for side,ch in (('t',cur['t']),('b',cur['b'])):
        a,b=(TL,TR) if side=='t' else (BL,BR)
        u=[];v=[]
        for x in np.arange(a[0]+15,b[0]-15,4):
            y0=int(round(np.polyval(ch,x)))-W; p=th[y0:y0+2*W+1,int(x)-1:int(x)+2].mean(1)
            if p.max()>22: u.append(x); v.append(y0+sub(p))
        nw[side]=fit(u,v,ch)
    for side,cv in (('l',cur['l']),('r',cur['r'])):
        a,b=(TL,BL) if side=='l' else (TR,BR)
        u=[];v=[]
        for y in np.arange(a[1]+15,b[1]-15,4):
            x0=int(round(np.polyval(cv,y)))-W
            if x0<0 or x0+2*W+1>th.shape[1]: continue
            p=th[int(y)-1:int(y)+2,x0:x0+2*W+1].mean(0)
            if p.max()>22: u.append(y); v.append(x0+sub(p))
        nw[side]=fit(u,v,cv)
    cur=nw
    res[t]={k:v.tolist() for k,v in cur.items()}
json.dump(res,open('ramka.json','w'))
c=np.array([[corner(np.array(res[t]['t']),np.array(res[t]['l'])),corner(np.array(res[t]['b']),np.array(res[t]['r']))] for t in range(104)])
print(np.round(c[::8].reshape(-1,4),1))
