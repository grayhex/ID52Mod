"""Original ID52Mod UI concepts. No firmware assets are used."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import math,random,zipfile,argparse
from functools import lru_cache

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out",type=Path,default=Path("work/ui-concepts"))
parser.add_argument("--font-dir",type=Path,default=Path("/usr/share/fonts/opentype/inter"))
args=parser.parse_args()
args.out.mkdir(parents=True,exist_ok=True)
out=args.out/"screens"
out.mkdir(exist_ok=True)
fontpath=args.font_dir

@lru_cache(None)
def font(s,w='Regular'): return ImageFont.truetype(str(fontpath/('Inter-'+w+'.otf')),s)
def txt(d,x,y,s,n=15,c='#ffffff',w='Regular',a='lt'): d.text((x,y),s,font=font(n,w),fill=c,anchor=a)
def rect(d,xy,c):d.rectangle(xy,fill=c)
def line(d,xy,c,w=1):d.line(xy,fill=c,width=w,joint='curve')
def rr(d,xy,c,r=4,outline=None,w=1):d.rounded_rectangle(xy,radius=r,fill=c,outline=outline,width=w)
THEMES={
 'Graphite':dict(bg='#101820',panel='#19252e',bar='#202e38',fg='#f3f8fa',mut='#a5b8c2',dim='#435762',acc='#59d7e8',sel='#24454f',rx='#68df9c',warn='#ffb54a',tx='#ff6666',name='GRAPHITE / CYAN'),
 'Daylight':dict(bg='#f0f3f0',panel='#e3e9e7',bar='#d8e1df',fg='#112a35',mut='#415963',dim='#97aaa9',acc='#006e80',sel='#c5e1e3',rx='#16753d',warn='#9e5900',tx='#a52525',name='DAYLIGHT / TEAL'),
 'Amber':dict(bg='#17120d',panel='#241c13',bar='#312418',fg='#ffebc5',mut='#c5a77d',dim='#5e4930',acc='#ffba55',sel='#49331c',rx='#d9c77f',warn='#ffbd60',tx='#ff7354',name='NIGHT / AMBER')}
def base(p):
 im=Image.new('RGB',(320,280),p['bg']);d=ImageDraw.Draw(im); return im,d
# Scalable line icons drawn directly on native coordinates.
def icon(d,name,x,y,s,c,stroke=2):
 def P(a,b):return (round(x+a*s/24),round(y+b*s/24))
 def L(*pts):line(d,[P(*q) for q in pts],c,stroke)
 def R(a,b,e,f,r=2):d.rounded_rectangle([P(a,b),P(e,f)],radius=max(1,round(r*s/24)),outline=c,width=stroke)
 def E(a,b,e,f):d.ellipse([P(a,b),P(e,f)],outline=c,width=stroke)
 def A(a,b,e,f,st,en):d.arc([P(a,b),P(e,f)],st,en,fill=c,width=stroke)
 if name=='bt': L((11,2),(18,8),(5,18));L((5,6),(18,16),(11,22),(11,2))
 elif name=='gps':
  E(5,5,19,19);L((12,1),(12,7));L((12,17),(12,23));L((1,12),(7,12));L((17,12),(23,12));E(10,10,14,14)
 elif name=='sd':L((5,2),(15,2),(20,7),(20,22),(5,22),(5,2));L((8,5),(8,9));L((11,5),(11,9));L((14,5),(14,9))
 elif name=='mic':R(8,2,16,15,4);A(4,5,20,19,0,180);L((12,19),(12,22));L((8,22),(16,22))
 elif name=='record':E(2,2,22,22); d.ellipse([P(7,7),P(17,17)],fill=c)
 elif name=='radio':R(2,7,22,21);L((4,7),(19,2));E(5,11,11,17);L((14,11),(19,11));L((14,15),(19,15));L((14,18),(19,18))
 elif name=='memory':R(4,2,20,22,1);L((8,3),(8,21));L((12,7),(17,7));L((12,11),(17,11));L((12,15),(17,15))
 elif name=='history':A(3,3,21,21,210,535);L((3,4),(3,10),(9,10));L((12,6),(12,12),(16,14))
 elif name=='gateway':
  E(2,8,7,13);E(17,2,22,7);E(17,17,22,22);L((7,10),(17,5));L((7,12),(17,19))
 elif name=='picture':R(2,3,22,21);E(14,6,18,10);L((3,18),(9,11),(15,17),(18,14),(22,18))
 elif name=='settings':
  pts=[]
  for i in range(32):
   t=2*math.pi*i/32; r=10 if i%4 in (0,3) else 7.8;pts.append((12+r*math.cos(t),12+r*math.sin(t)))
  L(*(pts+[pts[0]]));E(8,8,16,16)
 elif name=='chev':L((9,5),(16,12),(9,19))
 elif name=='back':L((15,5),(8,12),(15,19))
 elif name=='check':L((4,12),(9,17),(20,6))
 elif name=='signal':
  for i in range(4):rect(d,[P(2+i*6,20-i*5),P(5+i*6,22)],c)
 elif name=='lock':R(5,10,19,22);A(8,2,16,14,180,360)
 elif name=='sat':
  L((3,4),(20,21));L((6,2),(11,7),(7,11),(2,6),(6,2));L((17,13),(22,18),(18,22),(13,17),(17,13));E(8,8,16,16)

def status(d,p):
 rect(d,(0,0,319,28),p['bar']);
 rr(d,(9,8,31,20),None,2,p['fg']);rect(d,(32,11,34,17),p['fg'])
 for i in range(3):rect(d,(12+i*6,11,16+i*6,17),p['rx'])
 icon(d,'bt',52,6,16,p['acc']);icon(d,'sat',83,6,16,p['mut']);icon(d,'sd',114,6,16,p['mut']);
 txt(d,309,6,'10:30',17,p['fg'],'Medium','rt');line(d,[(0,28),(319,28)],p['dim'])
def tag(d,x,y,s,p,on=False):
 f=font(12,'SemiBold'); ww=math.ceil(f.getlength(s))+12;rr(d,(x,y,x+ww,y+19),p['acc'] if on else p['panel'],3, None if on else p['dim']);txt(d,x+ww/2,y+4,s,12,p['bg'] if on else p['mut'],'SemiBold','mt');return ww
def meter(d,p,x,y,active=0,width=210):
 n=18; step=width/n
 for i in range(n):
  h=6 if i<9 else 9;xx=round(x+i*step);rect(d,(xx,y+10-h,xx+round(step)-3,y+10),p['acc'] if i<active else p['dim'])
 for i,s in [(0,'S'),(4,'3'),(8,'5'),(12,'9'),(16,'+30')]:txt(d,x+i*step,y+15,s,10,p['mut'],'Medium')
def dual(p):
 im,d=base(p);status(d,p)
 rect(d,(0,29,319,160),p['panel']);rect(d,(0,29,3,160),p['acc']);
 tag(d,12,38,'MAIN',p,True);txt(d,67,41,'FM',15,p['fg'],'SemiBold');txt(d,307,41,'D-  TSQL',13,p['mut'],'Medium','rt')
 txt(d,11,65,'145.500',54,p['fg'],'SemiBold');txt(d,308,113,'PSKIP',12,p['mut'],'Medium','rt')
 meter(d,p,13,126,12,209);tag(d,261,126,'VFO',p)
 line(d,[(0,160),(319,160)],p['dim']);tag(d,12,170,'B',p);txt(d,40,173,'DV',15,p['mut'],'SemiBold');txt(d,307,173,'LOW',13,p['mut'],'Medium','rt')
 txt(d,12,197,'433.500',42,p['fg'],'SemiBold');txt(d,308,232,'PSKIP',12,p['mut'],'Medium','rt')
 meter(d,p,13,245,0,209);tag(d,261,245,'VFO',p);return im

def menu(p):
 im,d=base(p);status(d,p);txt(d,12,35,'MENU',18,p['fg'],'SemiBold');txt(d,308,38,'1/1',12,p['mut'],'Medium','rt')
 names=[('mic','VOICE'),('record','RECORD'),('radio','FM RADIO'),('memory','MEMORY'),('history','CD'),('gateway','DV GW'),('picture','PICTURE'),('gps','GPS'),('settings','SET')]
 for i,(ic,label) in enumerate(names):
  col=i%3;row=i//3;x=9+col*103;y=59+row*71;selected=i==8
  if selected:rr(d,(x,y,x+95,y+67),p['sel'],5,p['acc'],2)
  else:rr(d,(x,y,x+95,y+67),p['panel'],5)
  icon(d,ic,x+29,y+7,36,p['acc'] if selected else p['fg'],3)
  txt(d,x+47,y+47,label,12,p['acc'] if selected else p['mut'],'SemiBold','mt')
 return im

def scope(p):
 im,d=base(p);status(d,p);tag(d,10,37,'A',p,True);txt(d,36,39,'FM',14,p['fg'],'SemiBold');txt(d,309,39,'VFO',13,p['mut'],'Medium','rt')
 txt(d,10,61,'433.060',51,p['fg'],'SemiBold');meter(d,p,12,113,8,207);txt(d,309,116,'PSKIP',12,p['mut'],'Medium','rt')
 rect(d,(0,145,319,166),p['bar']);txt(d,10,148,'SCOPE',12,p['fg'],'SemiBold');txt(d,309,148,'FIX  /  ±250 kHz',12,p['mut'],'Medium','rt')
 x0,x1=10,309;top=175;bot=218
 for x in range(x0,x1,30):line(d,[(x,top),(x,bot)],p['dim'])
 for y in [top,196,bot]:line(d,[(x0,y),(x1,y)],p['dim'])
 rng=random.Random(52)
 pts=[]
 for x in range(x0,x1+1,3):
  h=3+rng.randrange(0,7)+34*math.exp(-((x-160)/5)**2)+23*math.exp(-((x-81)/7)**2)+14*math.exp(-((x-237)/5)**2)
  pts.append((x,bot-int(h)))
 line(d,pts,p['acc'],2)
 rect(d,(10,221,309,259),p['panel']);
 for y in range(221,260,3):
  for x in range(10,310,3):
   v=rng.random()*0.16+0.74*math.exp(-((x-160)/4)**2)+0.50*math.exp(-((x-81+rng.randrange(-2,3))/5)**2)+0.32*math.exp(-((x-237)/5)**2)
   col=p['warn'] if v>.66 else p['acc'] if v>.39 else p['dim'] if v>.15 else p['panel'];rect(d,(x,y,x+2,y+2),col)
 line(d,[(160,170),(160,260)],p['warn']);txt(d,10,266,'432.810',11,p['mut'],'Medium');txt(d,160,266,'433.060',11,p['fg'],'Medium','mt');txt(d,309,266,'433.310',11,p['mut'],'Medium','rt');return im

def dr(p):
 im,d=base(p);status(d,p);tag(d,10,38,'MAIN',p,True);txt(d,66,40,'DV',15,p['fg'],'SemiBold');txt(d,308,40,'D-PLUS',12,p['mut'],'Medium','rt')
 for y,lab,v,sub in [(66,'TO','CQCQCQ','Local CQ'),(133,'FROM','Local repeater','438.800 MHz')]:
  rr(d,(10,y,309,y+58),p['panel'],4,p['dim']);rect(d,(10,y,61,y+58),p['sel']);txt(d,36,y+22,lab,13,p['acc'],'SemiBold','mt');txt(d,74,y+8,v,21,p['fg'],'SemiBold');txt(d,74,y+35,sub,14,p['mut']);icon(d,'chev',282,y+19,19,p['mut'])
 meter(d,p,12,200,9,210);tag(d,267,199,'DR',p)
 line(d,[(0,233),(319,233)],p['dim']);txt(d,12,244,'B   FM',13,p['mut'],'SemiBold');txt(d,307,239,'145.500',29,p['fg'],'SemiBold','rt');return im

def settings(p):
 im,d=base(p);status(d,p);icon(d,'back',7,37,18,p['acc']);txt(d,30,37,'Display',19,p['fg'],'SemiBold');txt(d,308,41,'SET',12,p['mut'],'Medium','rt')
 rows=[('Backlight','Auto'),('Backlight Timer','5 sec'),('Background Color','Black'),('Contrast','8'),('Opening Picture','ON')]
 for i,(a,b) in enumerate(rows):
  y=64+i*39;sel=i==2
  if sel:rect(d,(0,y,319,y+38),p['sel']);rect(d,(0,y,3,y+38),p['acc'])
  txt(d,12,y+11,a,16,p['fg'],'Medium');txt(d,286,y+12,b,14,p['acc'] if sel else p['mut'],'Medium','rt');icon(d,'chev',293,y+11,15,p['acc'] if sel else p['mut']);line(d,[(10,y+38),(309,y+38)],p['dim'])
 txt(d,12,265,'3 / 5',11,p['mut'],'Medium');txt(d,308,265,'ENT  Select',11,p['mut'],'Medium','rt');return im

def memory(p):
 im,d=base(p);status(d,p);txt(d,12,37,'Memory',19,p['fg'],'SemiBold');txt(d,308,41,'GROUP 00',12,p['mut'],'Medium','rt')
 rows=[('00','VHF Calling','145.500'),('01','Local VHF','145.350'),('02','UHF Calling','433.500'),('03','Local UHF','433.450')]
 for i,(n,a,b) in enumerate(rows):
  y=65+i*48;sel=i==0
  if sel:rect(d,(0,y,319,y+47),p['sel']);rect(d,(0,y,3,y+47),p['acc'])
  txt(d,12,y+11,n,14,p['acc'] if sel else p['mut'],'SemiBold');txt(d,44,y+7,a,17,p['fg'],'Medium');txt(d,44,y+29,'FM',12,p['mut'],'Medium');txt(d,307,y+15,b,18,p['fg'],'SemiBold','rt');line(d,[(10,y+47),(309,y+47)],p['dim'])
 txt(d,12,265,'1 / 4',11,p['mut'],'Medium');txt(d,308,265,'ENT  Select',11,p['mut'],'Medium','rt');return im

# Convert every pixel to the RGB565 color gamut, no dithering.
# PNG stays standard RGB, not a firmware binary.
import numpy as np
def q565(im):
 a=np.array(im,dtype=np.uint16);levels=np.array([31,63,31]);a=((a*levels+127)//255);return Image.fromarray(((a*255+levels//2)//levels).astype('uint8'),'RGB')
images={}
for theme,p in THEMES.items():
 for nm,fn in [('dual',dual),('menu',menu),('scope',scope)]:
  im=q565(fn(p));im.save(out/f'{theme.lower()}_{nm}.png');images[(theme,nm)]=im
for nm,fn in [('dr',dr),('settings',settings),('memory',memory)]:
 im=q565(fn(THEMES['Graphite']));im.save(out/f'graphite_{nm}.png');images[('Graphite',nm)]=im
# Presentation boards, native screens integer 2x nearest neighbor.
def board(filename,header,sub,rows,cols):
 margin=64;gap=35;cw=640;ch=560;left=64;top=180;rowgap=77
 W=margin*2+cw*len(cols)+gap*(len(cols)-1);H=top+len(rows)*(ch+rowgap)+20
 im=Image.new('RGB',(W,H),'#e9edee');d=ImageDraw.Draw(im)
 txt(d,margin,38,'ID52 / MOD',24,'#006e80','Bold');txt(d,margin,76,header,40,'#18262c','SemiBold');txt(d,margin,130,sub,20,'#53666e','Medium');
 txt(d,W-margin,44,'ICOM ID-52A / E',19,'#53666e','SemiBold','rt');txt(d,W-margin,75,'320 × 280  ·  RGB565',20,'#18262c','Medium','rt')
 for j,(rowname,theme,screenlist) in enumerate(rows):
  yy=top+j*(ch+rowgap)
  for i,nm in enumerate(screenlist):
   xx=left+i*(cw+gap);rr(d,(xx-8,yy-8,xx+cw+7,yy+ch+7),'#141b20',12);im.paste(images[(theme,nm)].resize((cw,ch),Image.Resampling.NEAREST),(xx,yy));
   txt(d,xx,yy+ch+19,cols[i],23,'#18262c','SemiBold');txt(d,xx+cw,yy+ch+23,rowname,16,'#53666e','Medium','rt')
 im.save(args.out/filename)
board('id52_themes.png','Three color directions','Native-resolution UI study / dual watch and main menu',[(THEMES[t]['name'],t,['dual','menu']) for t in THEMES],['01  Dual watch','02  Main menu'])
board('id52_workflows.png','Graphite / extended screens','Native-resolution UI study / fixed layouts and physical-key navigation', [('GRAPHITE','Graphite',['scope','dr','settings']),('DAYLIGHT','Daylight',['scope','dual','menu'])],['03  Scope / VFO','04  Radio operation','05  Menu / settings'])
board('id52_graphite.png','Graphite / operating screens','Native-resolution UI study / D-STAR, memory and settings',[('GRAPHITE','Graphite',['dr','memory','settings'])],['03  D-STAR repeater','04  Memory list','05  Display settings'])
board('id52_scope.png','Spectrum / waterfall','Three palettes, identical sample signal data',[('RGB565','Graphite',['scope']),('RGB565','Daylight',['scope']),('RGB565','Amber',['scope'])],['Band scope'])
with zipfile.ZipFile(args.out/'id52_native_mockups.zip','w',zipfile.ZIP_DEFLATED) as z:
 for theme,nm in sorted(images):
  f=out/f'{theme.lower()}_{nm}.png'
  z.write(f,f.name)
print('created',len(images),'native screens in',out)
