"""Gazeta 'jedno słowo': metryki krojów + szablon.html. Strony odtworzone z 10 stron wzoru (1.11)."""
import json,os,shutil,sys
from PIL import ImageFont
from fontTools.ttLib import TTFont
PRESET=sys.argv[1]; WSP=sys.argv[2]
FD='fonty_pobrane'
FONTY={  # rodzina css: (plik, osie wg fvar)
 'gz-bitter':('bitter_Bitter[wght].ttf',['wght']),
 'gz-asap':('asap_Asap[wdth,wght].ttf',['wght','wdth']),
 'gz-quicksand':('quicksand_Quicksand[wght].ttf',['wght']),
 'gz-oswald':('oswald_Oswald[wght].ttf',['wght']),
 'gz-nunito':('nunito_Nunito[wght].ttf',['wght']),
 'gz-fira':('firasans_FiraSans-SemiBold.ttf',None),
 'gz-fira-r':('firasans_FiraSans-Regular.ttf',None),
 'gz-montserrat':('montserrat_Montserrat[wght].ttf',['wght']),
}
Y=lambda v: round(v*3)   # pomiary z podglądu 0,5× kadru 720 → kadr 1080
# strony wzoru: krój słowa (rodzina, grubość), treść (rodzina, grubość, skala), linie nad i pod (y środka, skala, grubość, typ)
STRONY=[
 dict(f='gz-bitter',w=700,bf='gz-bitter',bw=700,ctx_w=700,linie=[(448,1,700,'t'),(515,1,700,'t'),(575,1,700,'t'),(630,1,700,'t')]),
 dict(f='gz-asap',w=600,bf='gz-asap',bw=500,ctx_w=500,linie=[(50,1.0,700,'n'),(330,.95,500,'t'),(400,.95,500,'t'),(465,.95,500,'t'),(540,.95,500,'t'),(610,.95,500,'t')]),
 dict(f='gz-quicksand',w=600,bf='gz-quicksand',bw=500,ctx_w=600,linie=[(160,.75,500,'m'),(432,.8,500,'t'),(490,.8,500,'t'),(545,.8,500,'t'),(600,.8,500,'t')]),
 dict(f='gz-oswald',w=600,bf='gz-oswald',bw=300,ctx_w=300,linie=[(10,1.1,700,'n'),(355,1,300,'t'),(455,1,300,'t'),(545,1,300,'t'),(630,1,300,'t')]),
 dict(f='gz-nunito',w=700,bf='gz-nunito',bw=700,ctx_w=700,linie=[(450,.95,700,'t'),(515,.95,700,'t'),(575,.95,700,'t'),(630,.95,700,'t')]),
 dict(f='gz-fira',w=600,bf='gz-fira-r',bw=400,ctx_w=400,linie=[(60,1.1,600,'n'),(330,.95,400,'t'),(400,.95,400,'t'),(470,.95,400,'t'),(545,.95,400,'t'),(610,.95,400,'t')]),
 dict(f='gz-quicksand',w=700,bf='gz-quicksand',bw=500,ctx_w=700,kolumna=True,linie=[(100,.7,500,'m'),(200,.95,700,'n0'),(365,.75,500,'t'),(420,.75,500,'t'),(475,.75,500,'t'),(530,.75,500,'t'),(585,.75,500,'t')]),
 dict(f='gz-oswald',w=600,bf='gz-oswald',bw=400,ctx_w=400,linie=[(105,1.1,700,'n'),(360,1,400,'t'),(450,1,400,'t'),(545,1,400,'t'),(630,1,400,'t')]),
 dict(f='gz-montserrat',w=600,bf='gz-montserrat',bw=600,ctx_w=600,linie=[(160,.8,600,'m'),(330,1,700,'t'),(430,.8,600,'t'),(490,.8,600,'t'),(545,.8,600,'t'),(600,.8,600,'t')]),
 dict(f='gz-nunito',w=700,bf='gz-nunito',bw=700,ctx_w=700,linie=[(445,.9,700,'t'),(510,.9,700,'t'),(570,.9,700,'t'),(630,.9,700,'t')]),
]
ZNAKI=''.join(chr(c) for c in range(32,127))+'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ–—„”’…éüöäÉÜÖÄ'
CEL_SZER=480     # szerokość (advance) słowa „Create” we wzorze, kadr 1080
def font(rodz,w,size=100):
    plik,osie=FONTY[rodz]; f=ImageFont.truetype(os.path.join(FD,plik),size)
    if osie: f.set_variation_by_axes([w if a=='wght' else 100 for a in osie])
    return f
def metryki(rodz):
    t=TTFont(os.path.join(FD,FONTY[rodz][0])); u=t['head'].unitsPerEm
    asc,desc=t['hhea'].ascent/u,-t['hhea'].descent/u
    return dict(cap=t['OS/2'].sCapHeight/u, base=(1-(asc+desc))/2+asc)
strony=[]
for s in STRONY:
    f=font(s['f'],s['w']); adv={c:round(f.getlength(c),2) for c in ZNAKI}
    ref=CEL_SZER/ (f.getlength('Create')/100)
    m=metryki(s['f']); mb=metryki(s['bf'])
    linie=[dict(y=Y(y),s=sk,w=w,typ=typ) for y,sk,w,typ in s['linie']]
    strony.append(dict(f=s['f'],w=s['w'],bf=s['bf'],bw=s['bw'],cw=s['ctx_w'],ref=round(ref,1),cap=round(m['cap'],3),base=round(m['base'],3),
                       bbase=round(mb['base'],3),kol=bool(s.get('kolumna')),adv=adv,linie=linie))
# zasoby
os.makedirs(os.path.join(WSP,'fonty'),exist_ok=True)
for rodz,(plik,_) in FONTY.items(): shutil.copy(os.path.join(FD,plik),os.path.join(WSP,'fonty',rodz+'.ttf'))
shutil.copy(os.path.join(FD,'bitter_OFL.txt'),os.path.join(WSP,'fonty','OFL.txt'))
open(os.path.join(WSP,'fonty','ZRODLO.txt'),'w').write('Fonty Google (SIL Open Font License, wolne do użytku komercyjnego): Bitter, Asap, Quicksand, Oswald, Nunito, Fira Sans, Montserrat.\nPobrane 1.11.2026 z github.com/google/fonts. Dobrane do 10 stron wzoru (pin 926897167079011015).\n')
shutil.copy('papier.jpg',os.path.join(WSP,'papier.jpg'))
ff='\n'.join(f'    @font-face {{ font-family:"{r}"; src:url("assets/style/gazeta-slowo/fonty/{r}.ttf"); font-weight:100 1000; }}' for r in FONTY)
html=open('szablon_wzor.html',encoding='utf-8').read().replace('/*FONTY*/',ff).replace('/*STRONY*/',json.dumps(strony,ensure_ascii=False,separators=(',',':')))
open(os.path.join(PRESET,'szablon.html'),'w',encoding='utf-8').write(html)
open(os.path.join(PRESET,'_test.html'),'w',encoding='utf-8').write(html.replace('{{t:START}}','{{t:0}}').replace('{{t:KONIEC}}','{{t:3.0}}').replace('const haslo = "SŁOWO";','const haslo = "Create";'))
print('ok', [ (s['f'],s['ref']) for s in strony])
