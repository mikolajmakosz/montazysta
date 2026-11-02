import cv2,numpy as np,json,sys
r=json.load(open('ramka.json'))
def corner(ch,cv):
    x=np.polyval(cv,600)
    for _ in range(30): y=np.polyval(ch,x); x=np.polyval(cv,y)
    return np.array([x,np.polyval(ch,x)])
def kontur(t,n=40):
    c={k:np.array(v) for k,v in r[str(t)].items()}
    TL,TR,BR,BL=corner(c['t'],c['l']),corner(c['t'],c['r']),corner(c['b'],c['r']),corner(c['b'],c['l'])
    o=[(x,np.polyval(c['t'],x)) for x in np.linspace(TL[0],TR[0],n,endpoint=False)]
    o+=[(np.polyval(c['r'],y),y) for y in np.linspace(TR[1],BR[1],n,endpoint=False)]
    o+=[(x,np.polyval(c['b'],x)) for x in np.linspace(BR[0],BL[0],n,endpoint=False)]
    o+=[(np.polyval(c['l'],y),y) for y in np.linspace(BL[1],TL[1],n,endpoint=False)]
    return np.array(o,np.float32)
if __name__=='__main__':
    rows=[]
    for t in map(int,sys.argv[1:]):
        im=cv2.imread(f'kl/{t:03d}.png'); p=kontur(t)
        cv2.polylines(im,[np.round(p*4).astype(np.int32)],True,(0,0,255),1,cv2.LINE_AA,shift=2)
        c=[]
        for i in [0,40,80,120,20,100]:
            x,y=map(int,p[i]); cr=np.zeros((80,80,3),np.uint8); a=im[max(0,y-40):y+40,max(0,x-40):x+40]; cr[:a.shape[0],:a.shape[1]]=a
            c.append(cv2.resize(cr,(200,200),interpolation=cv2.INTER_NEAREST))
        rows.append(np.hstack(c))
    cv2.imwrite('kontrola2.jpg',np.vstack(rows))
