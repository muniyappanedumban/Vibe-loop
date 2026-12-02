import os
from PIL import Image, ImageDraw, ImageFont
S=os.path.dirname(os.path.abspath(__file__)); names=[l.strip() for l in open(S+'/mo_names.txt') if l.strip()]; assert len(names)==77
def f(z,b=False): return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf' if b else '/System/Library/Fonts/Supplemental/Arial.ttf',z)
W,H=1700,1060
def grp(i): return 'Starting pages and sign-in' if i<20 else 'Glow' if i<40 else 'Hush and shared' if i<72 else 'Admin design control (picture)'
OUT=S+'/pdf'; os.makedirs(OUT,exist_ok=True)
def text(title,lines,path):
    p=Image.new('RGB',(W,H),'white'); d=ImageDraw.Draw(p); d.text((90,80),title,font=f(60,True),fill='#0B0F22'); y=190
    for l in lines:
        d.text((90,y),l,font=f(30,l.startswith('#')),fill='#1a1f3a'); y+=46
    p.save(path,quality=85)
if __name__=='__main__':
    for i,n in enumerate(names):
        p=Image.new('RGB',(W,H),'#EEF0F5'); d=ImageDraw.Draw(p); d.text((40,22),f'{i+1}. {n}',font=f(36,True),fill='#0B0F22'); d.text((W-40,30),f'{grp(i)} - design picture, not in the app yet',font=f(24),fill='#555',anchor='ra')
        for k,(c,m,t) in enumerate([(1,0,'Stage light'),(1,1,'Stage dark'),(3,0,'Aura light'),(3,1,'Aura dark')]):
            im=Image.open(f'{S}/mo2/{c}-{m}-{i+1:02d}.png').convert('RGB').crop((0,0,780,1688)).resize((402,870),Image.LANCZOS); x=26+k*416; p.paste(im,(x,130)); d.text((x+201,96),t,font=f(26,True),fill='#333',anchor='mm')
        p.save(f'{OUT}/d{i+1:02d}.jpg',quality=80)
    print(len(os.listdir(OUT)))
