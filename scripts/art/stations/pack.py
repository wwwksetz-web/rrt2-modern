"""python pack.py RENDER_DIRECTORY [MODEL ...] (requires Pillow)."""
from pathlib import Path
import sys
from math import cos, sin, pi
from PIL import Image, ImageDraw

source = Path(sys.argv[1])
dest = Path("assets/art/stations")
dest.mkdir(parents=True, exist_ok=True)
models = [f"{style}{size}" for style in "VCMTK" for size in range(1, 4)]


def pack(model):
    # Preserve the camera projection through integer crops and uniform resampling.
    large = model.endswith("3")
    density = 2.45 if large else 3.5
    for f in range(8):
        stem = f"{model}.f{f}"
        image = Image.open(source/(stem+".png")).convert("RGBA")
        ox, oy = map(float, (source/(stem+".origin")).read_text().split())
        # Camera targets (0,0,20) at 30 degrees above the horizontal.
        angle = (f+1)*pi/4
        assert abs(ox-image.width/2-105*sin(angle)) < .001
        assert abs(oy-image.height/2-70*3**.5/2+52.5*cos(angle)) < .001
        l,t,r,b = image.getbbox()
        assert l>0 and t>0 and r<image.width and b<image.height, (stem,image.size,(l,t,r,b))
        if large:
            r += (l-r)%10
            b += (t-b)%10
        sprite = image.crop((l,t,r,b))
        if large:
            sprite = sprite.resize((sprite.width*7//10,sprite.height*7//10), Image.Resampling.LANCZOS)
        assert max(sprite.size)<=800
        ax,ay = (ox-l)*density/3.5, (oy-t)*density/3.5
        meta = dest/(stem+".txt")
        meta.write_text(f"{ax:.7f} {ay:.7f} {sprite.height/density:.7f}\n")
        x,y,h = map(float,meta.read_text().split())
        assert abs(sprite.height/h-density)<1e-6
        assert abs(x/density*3.5+l-ox)<1e-5 and abs(y/density*3.5+t-oy)<1e-5
        path = dest/(stem+".webp")
        sprite.save(path,quality=95,method=4)
        with Image.open(path) as check:
            assert check.size==sprite.size and check.mode=="RGBA"
            assert check.getchannel("A").tobytes()==sprite.getchannel("A").tobytes()
    print(model, "8 verified", flush=True)


for model in sys.argv[2:] or models:
    pack(model)

if all((dest/f"{m}.f7.webp").exists() for m in models):
    sheet = Image.new("RGB",(2400,5*680),"#505e49")
    draw = ImageDraw.Draw(sheet)
    for i,model in enumerate(models):
        x,y = i%3*800,i//3*680
        draw.text((x+15,y+10),model,fill="white")
        for f,cy in [(0,235),(7,535)]:
            with Image.open(dest/f"{model}.f{f}.webp") as pic:
                sheet.paste(pic,(x+400-pic.width//2,y+cy-pic.height//2),pic)
    sheet.save(source/"stations-0-7.png")
