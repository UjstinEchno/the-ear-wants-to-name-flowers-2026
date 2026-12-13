"""Receipt mockup (8 Dec 2026): draw the exact bytes 05_print_stream.py sends as a picture of thermal paper.
Reads the ESC/POS the stream writes (sizes, reverse, thick underline, upside-down, letter spacing, feeds)
and draws each word in the printer's 12 x 24-dot grid on 576 dots of 80 mm paper, with a little heat
dropout and paper grain. The glyphs are an approximation of the printer's Font A (DejaVu Sans Mono Bold).
Needs Pillow and numpy.

    python3 01-scripts/05_print_stream.py --backend file --out stream.bin --count 220 --seed 11 --rate 500
    python3 01-scripts/27_receipt_mockup.py stream.bin receipt.png
"""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
DOTS=576; MARGIN=32; LEAD=30
FONT=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",20)
_cache={}
def glyph(c):
    if c in _cache: return _cache[c]
    im=Image.new("1",(12,24),0); d=ImageDraw.Draw(im)
    bb=FONT.getbbox(c); w=bb[2]-bb[0]
    d.text(((12-w)//2-bb[0],1),c,font=FONT,fill=1)
    _cache[c]=im; return im
def parse(data):
    st=dict(w=1,h=1,rev=0,ul=0,ud=0,sp=0); global LEAD; LEAD=30; lines=[]; cur=[]; i=0; n=len(data)
    while i<n:
        b=data[i]
        if b==0x1b:
            c=data[i+1]
            if c==ord('@'): st.update(w=1,h=1,rev=0,ul=0,ud=0,sp=0); i+=2; continue
            if c==ord('d'): lines.append(("feed",data[i+2])); i+=3; continue
            if c==ord('-'): st['ul']=data[i+2]; i+=3; continue
            if c==ord('{'): st['ud']=data[i+2]&1; i+=3; continue
            if c==ord(' '): st['sp']=data[i+2]; i+=3; continue
            if c==ord('3'): LEAD=data[i+2]
            if c==ord('J'): lines.append(("dots",data[i+2])); i+=3; continue
            i+=3; continue  # a, M
        if b==0x1d:
            c=data[i+1]; v=data[i+2]
            if c==ord('!'): st['w']=(v>>4)+1; st['h']=(v&7)+1
            if c==ord('B'): st['rev']=v&1
            i+=3; continue
        if b==0x0a:
            lines.append(("line",cur,st['ud'] if not cur else cur[0][1]['ud0'])); cur=[]; i+=1; continue
        s=dict(st); s['ud0']=st['ud'] if not cur else cur[0][1]['ud0']
        cur.append((chr(b),s)); i+=1
    return lines
def render_line(chars):
    hmax=max([s['h'] for _,s in chars] or [1]); H=24*hmax
    im=Image.new("1",(DOTS,H),0); x=0
    for c,s in chars:
        g=glyph(c).resize((12*s['w'],24*s['h']),Image.NEAREST)
        cw=12*s['w']+s['sp']; y=H-24*s['h']
        if x+cw>DOTS: break
        if s['rev']:
            im.paste(1,(x,y,x+cw,H))
            inv=Image.eval(g.convert("L"),lambda p:255-p).convert("1")
            im.paste(0,(x,y),g)
        else:
            im.paste(1,(x,y),g)
        if s['ul'] and c!=' ': im.paste(1,(x,H-2,x+cw,H))
        x+=cw
    return im
def receipt(data,lead=60,tail=90):
    rows=[]
    for item in parse(data):
        if item[0]=="feed": rows.append(Image.new("1",(DOTS,LEAD*item[1]),0)); continue
        if item[0]=="dots": rows.append(Image.new("1",(DOTS,item[1]),0)); continue
        _,chars,ud=item
        li=render_line(chars)
        hmax=li.size[1]; adv=max(LEAD,hmax+6)
        if ud: li=li.rotate(180)
        pad=Image.new("1",(DOTS,adv),0); pad.paste(li,(0,adv-hmax-3)); rows.append(pad)
    H=lead+sum(r.size[1] for r in rows)+tail
    ink=Image.new("1",(DOTS,H),0); y=lead
    for r in rows: ink.paste(r,(0,y)); y+=r.size[1]
    return ink
def thermal(ink,scale=2,seed=3):
    rng=np.random.default_rng(seed)
    a=np.array(ink,dtype=np.float32)
    # uneven heat: some dots drop out, a few stray specks
    a*=(rng.random(a.shape)>0.035)
    W=DOTS+2*MARGIN; H=a.shape[0]
    paper=np.full((H,W),246.0)+rng.normal(0,2.2,(H,W))
    band=0.9+0.1*np.sin(np.linspace(0,9,H))[:,None]  # faint head-pressure banding
    dens=np.zeros((H,W)); dens[:,MARGIN:MARGIN+DOTS]=a
    img=paper-dens*(205*band)
    im=Image.fromarray(np.clip(img,0,255).astype(np.uint8)).resize((W*scale,H*scale),Image.NEAREST)
    im=im.filter(ImageFilter.GaussianBlur(0.55*scale))
    rgb=Image.merge("RGB",[im.point(lambda p:p*1.0),im.point(lambda p:p*0.985),im.point(lambda p:p*0.955)])
    return rgb
if __name__=="__main__":
    data=open(sys.argv[1],"rb").read()
    ink=receipt(data); thermal(ink).save(sys.argv[2])
    print(ink.size)
