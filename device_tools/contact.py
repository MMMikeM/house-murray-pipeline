import sys, os
from PIL import Image, ImageDraw, ImageFont
D=sys.argv[1]; out=sys.argv[2]; ids=sys.argv[3:]
W=640; cols=3; ims=[]
for i in ids:
    p=f'{D}/{i}.jpg'
    if not os.path.exists(p): print('missing', i); continue
    im=Image.open(p).convert('RGB'); im=im.resize((W, round(im.height*W/im.width)), Image.LANCZOS)
    d=ImageDraw.Draw(im); d.rectangle((0,0,92,26), fill='white')
    try: f=ImageFont.load_default(size=16)
    except Exception: f=None
    d.text((6,5), i, fill='black', font=f); ims.append(im)
H=max(i.height for i in ims); rows=(len(ims)+cols-1)//cols
S=Image.new('RGB',(W*cols, H*rows),'white')
for n,im in enumerate(ims): S.paste(im,((n%cols)*W,(n//cols)*H))
S.save(out, quality=85); print(out, S.size)
