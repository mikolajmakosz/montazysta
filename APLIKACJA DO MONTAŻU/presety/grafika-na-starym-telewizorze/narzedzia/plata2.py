"""Plate telewizora z prawdziwych klatek wzoru (zgoda autora), wersja 2 (1.11).
Ekran = obszar wewnątrz białej ramki obrazu, mierzony na każdej klatce (sledz2.py → kontur_gladki.npy).
Wynik na klatkę: RGBA 1080×1920, przezroczysta dziura na treść; w dziurze zostaje odblask szyby ze wzoru
(biały z alfą = „screen”) i lekka winieta. Podpis autora pod ekranem zastąpiony obudową z klatki 0."""
import cv2,numpy as np,json,os,sys
KL='kl'; OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
Ps=np.load('kontur_gladki.npy'); tr=json.load(open('track.json'))
sift=cv2.SIFT_create(3000); bf=cv2.BFMatcher()
def wczytaj(t): return cv2.imread(f'{KL}/{t:03d}.png')
g103=cv2.cvtColor(wczytaj(103),cv2.COLOR_BGR2GRAY)
def cialo_maska(t,wyklucz=None):
    m=np.zeros((1280,720),np.uint8); b=int(Ps[t][:,1].max()); m[b+25:1230]=255
    if wyklucz is not None: m[wyklucz>0]=0
    return m
f0=wczytaj(0); g0=cv2.cvtColor(f0,cv2.COLOR_BGR2GRAY)
k0,d0=sift.detectAndCompute(g0,cialo_maska(0))
def homo(ka,da,gb,mb):
    kb,db=sift.detectAndCompute(gb,mb)
    m=[a for a,b in bf.knnMatch(da,db,k=2) if a.distance<0.7*b.distance]
    h,_=cv2.findHomography(np.float32([ka[a.queryIdx].pt for a in m]),np.float32([kb[a.trainIdx].pt for a in m]),cv2.RANSAC,2.0)
    return h
# podpis autora to napis NA KADRZE (stoi w miejscu, telewizor jedzie pod nim): maska = to, co w klatce 103
# jest jaśniejsze niż obudowa z klatki 0 przeniesiona na 103, w pasie napisu
H0=homo(k0,d0,g103,cialo_maska(103))
r=g103.astype(np.float32)-cv2.warpPerspective(g0,H0,(720,1280)).astype(np.float32)
mnap=np.zeros_like(g103); band=(r>45); band[:885]=0; band[960:]=0; mnap[band]=255
mnap=cv2.morphologyEx(mnap,cv2.MORPH_OPEN,np.ones((2,2)))
mnap=cv2.dilate(mnap,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(11,11)))
cv2.imwrite('maska_napisu.png',mnap)
yy,xx=np.mgrid[0:1920,0:1080].astype(np.float32)
lista=list(range(0,104,2))
for n,t in enumerate(lista):
    f=wczytaj(t).astype(np.float32); g=cv2.cvtColor(f.astype(np.uint8),cv2.COLOR_BGR2GRAY)
    # 1. napis autora → obudowa z klatki 0
    if t>0:
        h0=homo(k0,d0,g,cialo_maska(t,cv2.dilate(mnap,np.ones((9,9)))))
        lat=cv2.warpPerspective(f0.astype(np.float32),h0,(720,1280))
        ok=cv2.warpPerspective(np.full((1280,720),255,np.uint8),h0,(720,1280))
        ok=cv2.erode(ok,np.ones((5,5)))
        # napis w tej klatce (wpisuje się i rozsuwa): to, co jaśniejsze od obudowy z klatki 0
        r=g.astype(np.float32)-cv2.cvtColor(lat.astype(np.uint8),cv2.COLOR_BGR2GRAY).astype(np.float32)
        mt=np.zeros_like(g); band=(r>25)&(ok>0); band[:885]=0; band[960:]=0; mt[band]=255
        mt=cv2.morphologyEx(mt,cv2.MORPH_OPEN,np.ones((2,2)))
        mt=cv2.dilate(mt,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(11,11)))
        mt[ok==0]=0
        ring=cv2.dilate(mt,np.ones((15,15)))-mt
        if ring.any():
            lat+= (f[ring>0].mean(0)-lat[ring>0].mean(0))     # wyrównanie jasności łatki
        a=cv2.GaussianBlur(mt.astype(np.float32)/255,(0,0),2.0)[...,None]
        f=f*(1-a)+lat*a
    # 2. odblask szyby: jasność ponad zdjęcie z klatki 103 przeniesione na klatkę t
    w=cv2.warpPerspective(g103.astype(np.float32),np.array(tr['H'][str(t)]),(720,1280))
    L=np.clip(cv2.GaussianBlur(g.astype(np.float32)-w,(0,0),14),0,None)
    a_sheen=np.clip(L/np.maximum(255-cv2.GaussianBlur(w,(0,0),14),40),0,0.85)
    # 3. 1080×1920
    F=cv2.resize(np.clip(f,0,255).astype(np.uint8),(1080,1920),interpolation=cv2.INTER_LANCZOS4)
    bl=cv2.GaussianBlur(F,(0,0),1.2); F=cv2.addWeighted(F,1.35,bl,-0.35,0)
    A=cv2.resize(a_sheen,(1080,1920),interpolation=cv2.INTER_CUBIC)
    # 4. dziura: wnętrze białej linii, cofnięte o ~3 px (linia zostaje)
    K=Ps[t]*1.5
    M=np.zeros((1920*4,1080*4),np.uint8); cv2.fillPoly(M,[np.round(K*4).astype(np.int32)],255)
    M=cv2.resize(M,(1080,1920),interpolation=cv2.INTER_AREA)
    M=cv2.erode(M,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(7,7)))
    dz=cv2.GaussianBlur(M.astype(np.float32)/255,(0,0),0.8)
    # winieta w dziurze (rogi kopuły ciemniejsze)
    cx,cy=K[:,0].mean(),K[:,1].mean(); rx,ry=(K[:,0].max()-K[:,0].min())/2,(K[:,1].max()-K[:,1].min())/2
    r=np.sqrt(((xx-cx)/rx)**2+((yy-cy)/ry)**2)
    v=np.clip((r-0.75)/0.7,0,1)**1.6*0.45
    al=1-(1-v)*(1-A)                       # ciemno (winieta) + jasno (odblask) w jednej warstwie
    col=np.clip(255*A/np.maximum(al,1e-4),0,255)
    rgba=np.dstack([F,np.full((1920,1080),255,np.float32)]).astype(np.float32)
    w_d=dz[...,None]
    rgba[...,:3]=rgba[...,:3]*(1-w_d)+col[...,None]*w_d
    rgba[...,3]=255*(1-dz)+255*al*dz
    cv2.imwrite(f'{OUT}/pl{n:02d}.webp',np.clip(rgba,0,255).astype(np.uint8),[cv2.IMWRITE_WEBP_QUALITY,92])
    if n%10==0: print(n,t,flush=True)
# rogi treści (z marginesem na wybrzuszenie boków), skala 1080
rogi=[]
for t in lista:
    K=Ps[t]*1.5; c=np.array([K[0],K[40],K[80],K[120]])
    s=c.mean(0); c=s+(c-s)*1.035
    rogi.append(np.round(c,2).tolist())
json.dump({'fps':30,'klatki':len(lista),'rogi':rogi},open(f'{OUT}/rogi.json','w'))
print('ok',len(lista))
