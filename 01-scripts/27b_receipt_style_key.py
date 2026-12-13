"""Style key for the receipt (8 Dec 2026): each of the nine printer styles drawn with an example word and what it means.
    python3 01-scripts/27b_receipt_style_key.py key.png"""
import importlib.util, numpy as np
from PIL import Image, ImageDraw, ImageFont
spec=importlib.util.spec_from_file_location("rm",__import__("os").path.join(__import__("os").path.dirname(__file__),"27_receipt_mockup.py")); rm=importlib.util.module_from_spec(spec); spec.loader.exec_module(rm)
ESC,GS=b"\x1b",b"\x1d"
rows=[
 ("1","nearest sound","reverse: white on a black band",GS+b"B\x01","crackling",GS+b"B\x00"),
 ("2","","size 3x3: big and heavy",GS+b"!\x22","bang",GS+b"!\x00"),
 ("3","","size 1x4: tall and narrow",GS+b"!\x03","dark",GS+b"!\x00"),
 ("4","","thick underline",ESC+b"-\x02","atmospheric",ESC+b"-\x00"),
 ("5","","size 1x2: double height",GS+b"!\x01","decay",GS+b"!\x00"),
 ("6","","plain",b"","audible",b""),
 ("7","","size 4x1: flattened, stretched",GS+b"!\x30","cochlear",GS+b"!\x00"),
 ("8","farthest from sound","letters pulled apart (+3 mm)",ESC+b" \x18","acoustic",ESC+b" \x00"),
 ("?","models disagree","upside down (least sure tenth)",ESC+b"{\x01","chime",ESC+b"{\x00"),
]
data=b""
for _,_,_,on,w,off in rows: data+=on+w.encode()+off+b"\n"+ESC+b"J\x30"
ink=rm.receipt(data,lead=40,tail=20)
paper=rm.thermal(ink,scale=2)
W=620+paper.size[0]; H=paper.size[1]
out=Image.new("RGB",(W,H+120),(246,244,239)); out.paste(paper,(W-paper.size[0],120))
d=ImageDraw.Draw(out)
F=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",30)
B=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",30)
d.text((40,40),"distance from sound  →  how the word is printed",font=B,fill=(40,40,38))
# line positions: recompute from the rows
y=120+40*2; 
items=rm.parse(data); k=0
for it in items:
    if it[0]=="line":
        li=rm.render_line(it[1]); hmax=li.size[1]; adv=max(rm.LEAD,hmax+6)
        cy=y+ (adv-3-hmax//2)*2
        n,band,desc=rows[k][:3]
        d.text((40,cy-20),f"{n}",font=B,fill=(40,40,38))
        d.text((90,cy-20),desc,font=F,fill=(40,40,38))
        if band: d.text((90,cy+18),band,font=F,fill=(140,136,128))
        y+=adv*2; k+=1
    elif it[0]=="dots": y+=it[1]*2
d.line((W-paper.size[0],120,W-paper.size[0],H+120),fill=(210,206,198),width=2)
out.save(__import__("sys").argv[1] if len(__import__("sys").argv)>1 else "receipt-style-key.png",optimize=True)
