"""Original locomotive models. Run instead of build_trains.py with its usual flags.
Only diesel, electric and high-speed catalog entries are accepted. Coordinates in
metres, +Y forward and Z=0 at the rail head, as in parts.py.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
import build_trains as batch
import materials
import parts

# Sides, roof, waist, cab/nose, trim. Colours are sRGB.
PAINT = {
    "df3a_": "c1c3bd 414449 e66c23 d6d6c9 f7ba36",
    "df7a_": "aaaeb0 484c54 565e68 b52522 e5ded1",
    "dpa1_": "cccac3 78accb 6c9dbc 76adc9 e3e6dc",
    "dfp45": "dadad2 252729 47494a 212326 dcdad3",
    "dv200": "9d2026 666766 e7d9ad 9d2026 e7d9ad",
    "dc55_": "24513e 494e46 76a16e 235339 f9f3dc",
    "damd1": "c8cbc9 777f87 284788 c4c9cf ce2e32",
    "d232_": "bd3027 434440 e3d3ac c22e25 e5dcc5",
    "dgp9_": "252629 292a2c ecece4 26282a ecece4",
    "dgp18": "e57928 294a36 214c37 e67422 245337",
    "dsd40": "e1e2db 878887 c32128 c22d28 e4e4dd",
    "dsd45": "1d3764 252f48 e4e6df e0e1dc e2e0d1",
    "d449_": "212427 26272a f6bc26 e75020 f3bc29",
    "egg1_": "772f24 67271e e5ad4c 792c22 dfaa50",
    "ee44_": "183c30 213029 708574 173d31 a2ad91",
    "ee60c": "c6c7c5 202224 224886 b8c0c6 c82732",
    "ee18_": "566c5d b1b7b7 405345 516654 b4bcb6",
    "e1020": "9c3928 6d6960 b95032 9f412e e3cfad",
    "e1170": "234e38 656962 3a6246 29513f e0d8be",
    "ebe46": "75452e a1a09a 9c6a45 67412f d9c7aa",
    "eae8a": "2e543c b3b4ac 517558 30523c cfd6cd",
    "ec111": "e6dec6 858888 135060 e1d7bc 27566b",
    "e656a": "ccdce2 536677 789db4 3c5066 d7e3e7",
    "e412_": "e3ebe9 59615e 007977 007574 d4e9e9",
    "ebno3": "63663d c7bfa8 878352 666b44 c3bc9c",
    "egen_": "1d452f 4d514b 456b49 254833 b3ad90",
    "essbe": "c03222 555957 eab780 b93825 e7bf7b",
    "eshin": "eeeae0 414c59 c22325 eeece9 f5eee3",
    "etgv_": "ed641a 575859 555c61 ee651e f2ede3",
    "etgvx": "786961 555253 48494b 786961 eee9dd",
    "ethal": "9f1d2e b9bec0 bfc3c5 a6192b dcdfe0",
    "euro_": "e8e8df 1b304a 223755 f4be24 e9e9dd",
    "emag_": "143b72 153965 c1c9d1 194583 9cbad0",
}
for back, front in [('df3b_', 'df3a_'), ('eae8b', 'eae8a'), ('e656b', 'e656a')]:
    PAINT[back] = PAINT[front]


def paint(code):
    rgb = tuple((v/255)**2.2 for v in bytes.fromhex(code))
    return materials.painted_metal("enamel_"+code, rgb, roughness=.44,
                                   grime=.31, soot_top=.19, edge_wear=.13)


class Engine:
    def __init__(self, root, spec, pal):
        self.root = root
        self.id = root.name[5:]
        self.spec = spec
        self.h = spec['length']/2
        assert spec['dirs'] == 8 and spec['length'] == spec['veh_len']*15/64
        self.body,self.roof,self.band,self.nose,self.trim = map(paint, PAINT[self.id].split())
        self.iron,self.metal,self.rim,self.glass,self.light = (
            pal[k] for k in ('chassis','dark_steel','steel','cab_glass','headlamp'))
        self.black = pal['iron']
        self.glass = materials.glass('smoked',(.009,.029,.052),emission=.008)
        self.red = paint('b52f20')
        self.euro = (self.id.startswith('e') and self.id not in ('egg1_','ee44_','ee60c')) or spec.get('double_end', False)
        self.fast = spec['kind']=='high_speed'
        self.end = self.h-(.15 if self.fast else .55)
        self.underframe()
        if spec['kind']=='diesel_hood' or self.id=='ee44_':
            self.hood()
        elif self.id in ('ebe46','e1020','ebno3','essbe','egen_'):
            self.steeple()
        else:
            self.streamlined()

    def box(self,x,y,z,w,l,h,m,b=.018):
        return parts.add_box(self.root,'panel',(w,l,h),(x,y,z),m,bevel=b)

    def pin(self,x,y,z,r,length,m,axis='Z'):
        parts.add_cylinder(self.root,'fitting',r,r,length,(x,y,z),m,axis=axis,segs=16,bevel=.007)

    def rod(self,a,b,r,m):
        a,b = Vector(a),Vector(b)
        obj = self.box(0,0,0,2*r,2*r,(b-a).length,m,r*.5)
        obj.location = (a+b)*.5
        obj.rotation_euler = (b-a).to_track_quat('Z','Y').to_euler()

    def surface(self, points, faces, mat):
        mesh = bpy.data.meshes.new("skin")
        mesh.from_pydata(points,[],faces)
        mesh.materials.append(mat)
        obj = bpy.data.objects.new("skin",mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = self.root

    def underframe(self):
        h = self.h
        if self.id=='emag_':
            self.box(0,-1,.91,2.77,h*2-2.2,.74,self.band,.18)
            for s in (-1,1):
                self.box(s*1.14,-1,.4,.35,h*2-3.5,.51,self.metal)
            return
        if self.fast:
            self.box(0,-.8,1.14,2.65,2*h-2.44,.3,self.iron,.05)
            self.box(0,h-1.6,1.1,1.74,1.39,.31,self.metal,.1)
        else:
            self.box(0,0,1.14,2.65,2*h-.84,.3,self.iron,.05)
        for s in (-1,1):
            if self.fast and s>0:
                self.box(0,h-.91,1.08,1.86,1.25,.51,self.metal,.16)
                continue
            self.box(0,s*(h-.55),.91,2.54,.27,.54,self.iron,.04)
            parts.add_coupler(self.root,'drawbar',s*(h-(.28 if self.fast else .30)),self.iron,
                              facing=s,european=self.euro and not self.fast)
            if not self.euro or self.fast:
                self.box(-.34,s*(h-.21),.84,.086,.34,.15,self.iron)
            self.box(0,s*(h-.37),.92,1.99,.18,.27,self.metal)
        axles = self.spec.get("bogie_axles",3 if self.id in ('e1020','ebe46','eae8a','eae8b','ee60c','ee44_') else 2)
        span = min((axles-1)*1.76,h*.48)
        trucks = [(s*h*.62,span,axles) for s in (-1,1)]
        if self.id=='egg1_':
            trucks = [(s*y,l,n) for s in (-1,1) for y,l,n in [(4.35,3.55,3),(9.83,1.73,2)]]
        for y,l,n in trucks:
            parts.add_bogie(self.root,'truck',y,self.iron,self.rim,l,.48,n)
            self.box(0,y,.89,2.12,l+.46,.35,self.iron)
            for s in (-1,1):
                self.box(s*1.04,y,.72,.21,l+.6,.18,self.metal)
                for i in range(n):
                    a = y+l*(i/(n-1)-.5)
                    self.pin(s*1.11,a,.49,.14,.18,self.metal,'X')
                    self.pin(s*1.21,a,.49,.074,.04,self.rim,'X')
                    for j in range(4):
                        self.pin(s*1.07,a+.25,.56+j*.072,.084,.049,self.rim)
                if self.id in ('ebe46','e1020','eae8a','eae8b'):
                    self.box(s*1.26,y,.47,.09,l+.18,.115,self.rim)
        if self.id!='egg1_':
            length = min(.66*h,1.16*h-span-1)
            self.box(0,0,.76,2.13,length,.84,self.metal,.19)
            for s in (-1,1):
                for i in (-1,1):
                    self.box(s*1.06,i*length*.34,.76,.08,.14,.79,self.iron)
                self.box(s*1.09,0,.88,.15,length*.49,.43,self.iron)
                self.pin(s*1.18,.12,.89,.075,.05,self.rim,'X')

    def grille(self,x,y,z,l,h,vertical=False):
        for s in (-1,1):
            self.box(s*x,y,z,.055,l,h,self.black)
            n = max(3,round((l if vertical else h)/.104))
            for j in range(n):
                t = (j+.5)/n-.5
                self.box(s*(x+.035),y+(l*t if vertical else 0),z+(0 if vertical else h*t),
                         .035,.035 if vertical else l-.05,h-.05 if vertical else .036,self.metal,.005)
            for k in (-1,1):
                self.box(s*(x+.04),y+k*l/2,z,.05,.05,h+.05,self.rim,.005)

    def door(self,x,y,top=3.54):
        for s in (-1,1):
            self.box(s*x,y,(top+1.36)/2,.048,.8,top-1.36,self.metal)
            self.box(s*(x+.025),y,(top+1.36)/2,.04,.73,top-1.44,self.body)
            self.box(s*(x+.052),y,top-.46,.04,.54,.67,self.glass,.04)
            self.box(s*(x+.08),y+.21,2.14,.05,.18,.046,self.rim)
            for t in (-1,1):
                self.box(s*(x+.07),y+t*.44,1.87,.05,.038,1.04,self.rim)
            for t in (-1,1):
                self.box(s*(x-.22),y+t*.31,.91,.06,.06,.87,self.iron)
            for k in range(3):
                self.box(s*(x-.16),y,.59+.224*k,.31,.73,.067,self.metal)

    def lamps(self,y,z,offset=.81):
        s = 1 if y>0 else -1
        for x in (-offset,offset):
            self.pin(x,y,z,.155,.16,self.metal,'Y')
            self.pin(x,y+s*.085,z,.114,.03,self.light,'Y')
            self.pin(x,y,z+.245,.065,.12,self.red,'Y')

    def fan(self,y,z,r=.59):
        self.pin(0,y,z,r,.16,self.metal)
        self.pin(0,y,z+.086,r*.9,.02,self.black)
        for i in range(9):
            a = math.pi*i/9
            dx,dy = r*.88*math.cos(a),r*.88*math.sin(a)
            self.rod((-dx,y-dy,z+.107),(dx,y+dy,z+.107),.018,self.rim)
        for k in [.47,.82]:
            parts.add_ring(self.root,'guard',r*k,r*k-.032,.045,(0,y,z+.115),self.metal,axis='Z')
        self.pin(0,y,z+.12,.13,.06,self.metal)

    def horns(self,y,z):
        self.box(0,y,z+.055,.52,.16,.18,self.metal)
        for i in range(3):
            parts.add_cylinder(self.root,'horn',.085,.035,.43+i*.09,
                               ((i-1)*.17,y,z+.17),self.rim,axis='Y',segs=12)

    def collector(self,y,z,sign):
        gear = self.red if self.id in ('e1170','ec111','e412_','e656a','e656b') else self.metal
        if self.id in ('ebe46','eae8a','eae8b'):
            gear = self.rim
        self.box(0,y,z,1.75,2.22,.13,self.metal)
        for s in (-1,1):
            for t in (-1,1):
                for k in range(4):
                    self.pin(s*.56,y+t*.88,z+.09+k*.07,.122 if k%2 else .087,.08,self.trim)
            self.box(s*.56,y,z+.36,.12,2.01,.105,gear)
            for t in ((1,) if self.fast or self.id=='e412_' else (-1,1)):
                elbow = (s*.52,y+t*sign*1.53,z+1.03)
                self.rod((s*.56,y+t*sign*.85,z+.36),elbow,.046,gear)
                self.rod(elbow,(s*.42,y,z+1.72),.039,gear)
                self.pin(*elbow,.08,.15,self.rim,'X')
                self.box(0,elbow[1],elbow[2],1.09,.055,.055,gear)
            self.rod((s*.94,y,z+1.72),(s*1.18,y,z+1.54),.033,self.rim)
        self.box(0,y,z+1.72,1.9,.18,.064,self.rim)
        self.box(0,y,z+1.77,1.8,.075,.044,self.iron)

    def electrics(self,span,z,count=2):
        for s in (-1,1):
            self.box(s*.38,0,z+.15,.05,span*2,.05,self.red if self.id=='e1170' else self.rim)
            for i in range(-2,3):
                self.pin(s*.38,i*span*.44,z+.06,.085,.23,self.metal)
        self.box(0,0,z+.095,1.18,1.22,.27,self.metal)
        for i in range(7):
            self.box(0,(i-3)*.153,z+.245,1.12,.06,.08,self.rim)
        if self.id in ('eae8b','e656b'):
            self.collector(span,z,-1)
        else:
            self.collector(-span,z,1)
        if count==2:
            self.collector(span,z,-1)

    def rail(self,x,y0,y1,z=1.38):
        for s in (-1,1):
            n = math.ceil((y1-y0)/1.52)
            for i in range(n+1):
                self.box(s*x,y0+(y1-y0)*i/n,z+.51,.053,.053,1.06,self.metal)
            for h in (.56,1.03):
                self.box(s*x,(y0+y1)/2,z+h,.057,y1-y0+.06,.057,self.trim if h>1 else self.metal)

    def hood(self):
        h = self.h
        cab = 0 if self.id=='ee44_' else h*.50
        wide = self.id=='d449_'
        self.box(0,0,1.29,2.96,2*h-.85,.21,self.metal)
        for s in (-1,1):
            self.box(s*1.47,0,1.3,.048,2*h-.86,.115,self.band)
            for end in (-1,1):
                for i in range(4):
                    self.box(s*1.25,end*(h-.59),.46+i*.24,.46,.39,.09,self.metal)
                self.box(s*1.42,end*(h-.48),1.58,.068,.07,1.51,self.trim)
                self.rod((s*1.42,end*(h-.48),2.32),(s*1.4,end*(h-1.11),2.41),.035,self.trim)
                self.box(s*1.08,end*(h-.56),.93,.085,.32,.94,self.iron)
                self.box(s*1.42,end*(h-.54),.94,.054,.11,1.02,self.metal)
        for sign in (-1,1):
            a,b = cab+sign*1.04,sign*(h-1.1)
            y,l = (a+b)/2,abs(a-b)
            front = sign>0 and self.id!='ee44_'
            top = 2.64 if front and self.spec.get('low_nose') else 3.64
            w = 1.31 if wide and front else .94
            m = self.nose if front else self.body
            self.box(0,y,(top+1.36)/2,w*2,l,top-1.36,m,.095)
            self.box(0,y,top,2*w-.1,l,.12,self.roof,.055)
            for side in (-1,1):
                for j in range(max(1,round(l/.87))):
                    u = a+sign*(j+.5)*l/round(l/.87)
                    self.box(side*w,u,2.02,.04,.056,1.18,self.metal)
                    self.box(side*(w+.025),u+.11,2.04,.04,.04,.21,self.rim)
                    if not front:
                        for k in range(3):
                            self.box(side*(w+.024),u+.42,2.12+k*.086,.036,.43,.037,self.metal,.004)
                        self.pin(side*(w+.034),u+.095,1.61,.034,.04,self.rim,'X')
                for z in [1.73,2.45]:
                    self.box(side*w,y,z,.05,l,.135 if self.id!='d449_' else .056,self.band)
            if top>3:
                self.grille(w,b-sign*min(1.7,l*.5),3.12,min(3,l*.85),.71,True)
                if l>6:
                    self.grille(w,a+sign*2,3.12,2.83,.65)
                    self.grille(w,y,3.12,1.66,.61,True)
            for i in range(1,round(l/1.53)):
                self.box(0,a+sign*i*1.53,top+.061,2*w-.15,.055,.04,self.metal,.006)
            self.rail(1.4,min(a,b),max(a,b))
            self.lamps(b,top-.62,.38)
            self.box(0,b+sign*.012,top-.65,.15,.06,.87,self.metal)
            for side in (-1,1):
                self.box(side*(w-.12),b,2.04,.05,.11,1.12,self.trim)
            self.box(0,b,1.96,w*2,.07,.17,self.band)
        self.cab(cab,2.36,4.14,self.nose)
        if self.id=='ee44_':
            for t in (-1,1):
                self.collector(t*h*.54,3.7,t)
        else:
            for j in range(3 if h>10 else 2):
                self.fan(-h+2.15+j*1.48,3.74,.65)
            self.box(0,.1,3.79,.65,1.04,.32,self.metal,.08)
            self.box(0,.1,3.96,.5,.84,.05,self.black)
            self.fan(1.62,3.74,.61)
            for j in range(2):
                self.box(0,-1.2-j*1.16,3.73,1.55,1.08,.12,self.metal,.06)
                for t in range(6):
                    self.box(0,-.8-j*1.16-t*.15,3.81,1.36,.083,.061,self.iron)
            if self.id in ('dsd45','d449_'):
                for s in (-1,1):
                    self.box(s*1.03,-h+3.46,3.51,.44,4.72,.42,self.body,.08)
                self.grille(1.24,-h+3.46,3.53,4.52,.34)

    def cab(self,y,l,z,m):
        self.box(0,y,(z+1.26)/2,2.82,l,z-1.26,m,.11)
        self.box(0,y,z,3.01,l+.21,.16,self.roof,.07)
        if self.id.startswith('d'):
            self.horns(y,z+.08)
        for s in (-1,1):
            for i in (-1,1):
                self.box(s*1.408,y+i*.45,z-.64,.07,.86,.89,self.trim)
                self.box(s*1.445,y+i*.45,z-.64,.036,.75,.77,self.glass)
                self.box(i*1.09,y+s*l/2,z-.63,.51,.067,.83,self.glass)
            if self.spec.get('low_nose'):
                self.box(s*.52,y+l/2,3.5,.97,.08,.72,self.glass)
                self.rod((s*.25,y+l/2+.055,3.16),(s*.73,y+l/2+.055,3.64),.02,self.iron)
            self.box(s*1.41,y,2.29,.047,l,.14,self.band)
            self.box(s*1.42,y-.72,2.03,.05,.24,.055,self.rim)

    def steeple(self):
        h = self.h
        articulated = self.id in ('e1020','ebe46')
        c = h*(.51 if articulated else .37)
        self.box(0,0,1.28,2.89,2*h-.93,.22,self.metal)
        self.cab(0,2*c,3.98,self.body)
        for s in (-1,1):
            length = h-c-.83
            y = s*(c+length/2)
            self.box(0,y,2.06,2.1,length,1.4,self.nose,.15)
            self.box(0,y,2.76,2.05,length,.09,self.roof,.04)
            for i in range(3):
                a = s*(c+length*(i+.5)/3)
                self.box(0,a,2.82,1.63,length*.27,.062,self.nose,.025)
                self.box(0,a,2.87,.36,.055,.05,self.rim)
            self.grille(1.05,y,2.15,length*.74,.69)
            self.rail(1.34,min(s*c,s*(h-.69)),max(s*c,s*(h-.69)))
            self.lamps(s*(h-.83),2,.68)
            self.box(0,s*c,3.31,1.58,.085,.78,self.glass)
            self.box(0,s*(c+.05),3.31,.10,.08,.84,self.trim)
            if articulated:
                self.door(1.41,s*(c-.57))
                self.grille(1.42,s*c*.48,2.32,c*.51,1.36,True)
                for side in (-1,1):
                    self.box(side*1.41,s*(c-1.6),3.37,.07,.87,.7,self.trim)
                    self.box(side*1.45,s*(c-1.6),3.37,.043,.76,.61,self.glass)
                    self.box(side*1.445,s*c*.47,1.48,.05,c*.9,.066,self.rim)
                for x in (-.68,.68):
                    self.box(x,s*(h-.82),1.32,.56,.11,.44,self.red)
        if articulated:
            self.electrics(c-1.32,4.09)
        else:
            self.collector(0,4.09,1)

    def shell(self,rows,m,roof):
        # Each station along the shell gives Y, half width, crown and sill height.
        points,faces,top = [],[],[]
        for y,w,z,base in rows:
            r = min(.43,w*.43,(z-base)*.4)
            section = [(-w*.86,base),(w*.86,base),(w,base+.14),(w,z-r),
                       (w-r*.22,z-r*.38),(w-r*.65,z-.08),(0,z),
                       (-w+r*.65,z-.08),(-w+r*.22,z-r*.38),(-w,z-r),(-w,base+.14)]
            n = len(points)
            points += [(x,y,h) for x,h in section]
            if n:
                for j in range(11):
                    a,b = n+j,n+(j+1)%11
                    (top if 3<=j<9 else faces).append((a-11,a,b,b-11))
        faces += [list(range(11)),list(reversed(range(n,n+11)))]
        self.surface(points,faces,m)
        self.surface(points,top,roof)

    def windshield(self,s,a,b):
        # Glazing inset into the sloping upper surface, with a bright bezel and wipers.
        def point(u,t,lift):
            y,w,z,_ = [i+(j-i)*t for i,j in zip(a,b)]
            return (u*w,s*y,z+lift-.08*abs(u))
        for side in (-1,1):
            for l,r,low,hi,dz,m in [(.016,.835,.01,.99,.023,self.trim),
                                     (.045,.78,.08,.92,.043,self.glass)]:
                self.surface([point(side*u,t,dz) for u,t in [(l,low),(r,low),(r,hi),(l,hi)]],
                             [(0,1,2,3)],m)
            self.rod(point(side*.48,.12,.068),point(side*.22,.66,.068),.019,self.black)

    def streamlined(self):
        h,end,k = self.h,self.end,self.id
        gg = k=='egg1_'
        bulldog = k in ('df3a_','df7a_','dpa1_')
        double = gg or self.spec.get('double_end') or k in ('ee18_','e1170','ee60c','ec111','e412_')
        reverse = k in ('eae8b','e656b')
        faces = [-1,1] if double else ([] if k=='df3b_' else [-1 if reverse else 1])
        height = 3.78 if self.fast else 4.12
        if gg:
            shape = [(0,.38,2.52),(.18,.75,2.86),(.73,1,3.04),(2.2,1.15,3.22),
                     (5.5,1.26,3.34),(6.1,1.35,3.43),(6.8,1.44,4.04),(7.13,1.45,4.12)]
        elif self.fast:
            length = {'eshin':5.65,'etgv_':6.2,'etgvx':5.35,'ethal':6.84,'euro_':7.7,'emag_':8.65}[k]
            shape = [(0,.36,1.54),(.24,.83,1.85),(.91,1.16,2.08),
                     (length*.47,1.37,2.49),(length*.63,1.43,2.92),
                     (length*.93,1.45,3.68),(length,1.45,height)]
            if k=='eshin':
                shape[:4] = [(0,.39,1.84),(.3,.86,2.3),(.93,1.19,2.62),(2.41,1.37,2.86)]
        elif bulldog or k in ('dv200','dc55_'):
            length = {'dpa1_':3.38,'dv200':1.68,'dc55_':2.65}.get(k,2.52)
            shape = [(0,.46,2.56),(.11,.88,2.79),(.34,1.21,2.93),
                     (length*.42,1.4,3.03),(length*.67,1.44,3.14),
                     (length*.89,1.45,3.98),(length,1.45,height)]
        else:
            rake = {'damd1':1.95,'dfp45':1.54,'e412_':1.78,'ee18_':1.65,
                    'eae8a':1.36,'eae8b':1.36}.get(k,1.02)
            shape = [(0,1.14,2.83),(.18,1.38,3.05),(.33,1.43,3.13),
                     (rake*.8,1.45,3.98),(rake,1.45,height)]
        limits = {}
        for s in (-1,1):
            front = s in faces
            limit = end-(shape[-1][0] if front else (.15 if self.fast else 0))
            limits[s] = limit
            if not front:
                self.box(0,s*limit,2.47,.96,.115,2.43,self.metal,.06)
                self.box(0,s*(limit+.07),2.98,.65,.05,.62,self.glass)
                if k=='df3b_':
                    self.door(1.45,s*(limit-1.08))
                continue
            rows = [(end-d,w,z,1.18) for d,w,z in shape]
            nose = self.nose
            self.shell([(s*y,w,z,base) for y,w,z,base in rows],nose,nose)
            self.windshield(s,rows[-3],rows[-2])
            if not self.fast:
                flat = shape[0][1] > 1
                if flat:
                    self.box(0,s*end,1.77,2.24,.06,.36,self.metal,.04)
                    self.lamps(s*(end+.045),1.78,.85)
                    self.pin(0,s*end,2.67,.169,.14,self.rim,'Y')
                    self.pin(0,s*(end+.079),2.67,.117,.042,self.light,'Y')
                    for x in (-.34,.34):
                        self.box(x,s*(end+.022),2.15,.048,.075,.37,self.rim)
                    self.box(0,s*(end+.043),2.31,.72,.07,.045,self.rim)
                else:
                    self.lamps(s*(end-.12),2.18,.55 if gg else .74)
                if bulldog or gg:
                    self.pin(0,s*end,2.41,.244,.22,self.rim,'Y')
                    self.pin(0,s*(end+.12),2.41,.176,.04,self.light,'Y')
            else:
                for side in (-1,1):
                    # Lamp housings ride on the nose rather than under the fairing.
                    z = 2.34 if k=='eshin' else 1.94
                    self.box(side*.57,s*(end-.46),z,.43,.42,.18,self.metal,.06)
                    for x in (.46,.67):
                        self.pin(side*x,s*(end-.233),z,.076,.056,self.light,'Y')
            for side in (-1,1):
                self.box(side*1.448,s*(limit-.52),height-.83,.05,.96,.75,self.trim,.055)
                self.box(side*1.48,s*(limit-.52),height-.83,.041,.86,.64,self.glass,.06)
                self.box(side*1.5,s*(limit-.42),height-.83,.03,.046,.68,self.metal)
            if not gg:
                self.door(1.45,s*(limit-1.6),height-.49)
        a,b = -limits[-1],limits[1]
        self.shell([(a,1.45,height,1.18),(b,1.45,height,1.18)],self.body,self.roof)
        if gg:
            for s in (-1,1):
                self.door(1.45,s*2.83)
                for side in (-1,1):
                    self.rod((side*.47,s*(end-2.2),3.16),
                             (side*.47,s*(end-5.5),3.28),.026,self.metal)
                    for j in range(6):
                        u = j/5
                        self.pin(side*(1.15+.11*u),s*(end-2.2-3.3*u),2.71,.072,.052,self.rim,'X')
                self.box(0,s*(end-.015),1.96,.79,.05,.058,self.band)
        if bulldog or k in ('dv200','dc55_'):
            for s in faces:
                for side in (-1,1):
                    self.rod((side*1.2,s*(end-.31),1.61),
                             (side*1.2,s*(end-.31),2.53),.025,self.rim)
        # Side bands follow the varying half-width along each tapered end.
        bands = [(2.03,.22,self.band)]
        if gg:
            bands = [(1.74+i*.115,.048,self.band) for i in range(5)]
        elif k in ('df3a_','df3b_','df7a_','dpa1_'):
            bands = [(2.12,.47,self.band),(2.43,.067,self.trim),(1.81,.067,self.trim)]
        elif k in ('damd1','ee60c'):
            bands = [(2.23,.19,self.band),(2.07,.11,paint('eeeeea')),(1.93,.11,self.trim)]
        elif self.fast:
            bands = [(1.62,.12 if k=='eshin' else .42,self.band)]
            if k not in ('eshin','emag_'):
                bands.append((1.91,.094,self.trim))
        elif k in ('ec111','e412_','e656a','e656b','dc55_'):
            bands = [(1.84,.87,self.band)]
        elif k=='dv200':
            bands = [(2.61,.12,self.trim),(1.41,.075,self.trim)]
            for s in faces:
                for t in (-1,1):
                    self.rod((0,s*(end+.021),2.02),(t*.45,s*(end+.021),2.26),.054,self.trim)
                    self.rod((t*.45,s*(end+.021),2.26),(t*1.21,s*(end-.316),2.62),.054,self.trim)
        for side in (-1,1):
            self.box(side*1.42,(a+b)/2,1.33,.092,b-a,.13,self.metal)
            for z,t,m in bands:
                self.box(side*1.455,(a+b)/2,z,.028,b-a,t,m,.003)
                for s in faces:
                    if shape[0][1]>1:
                        self.box(0,s*(end+.008),z,2.28,.032,t,m,.004)
                    path = [(end-d,w,top) for d,w,top in shape if top>z+t/2+.11]
                    for (y1,w1,_),(y2,w2,_) in zip(path,path[1:]):
                        self.surface([(side*(w+.014),s*y,z+dz*t/2) for y,w,dz in
                                      [(y1,w1,-1),(y2,w2,-1),(y2,w2,1),(y1,w1,1)]],[(0,1,2,3)],m)
        inset = 1.65 if k=='df3b_' else .55
        left,right = a+(2.18 if -1 in faces else inset),b-(2.18 if 1 in faces else inset)
        length = right-left
        n = max(2,round(length/1.53))
        for j in range(n):
            y = left+(j+.5)*length/n
            for side in (-1,1):
                self.box(side*1.46,y,2.77,.035,.025,1.6,self.metal,.002)
                for z in (1.51,2.7,3.48):
                    self.pin(side*1.475,y,z,.031,.038,self.rim,'X')
        if bulldog or k=='df3b_':
            self.grille(1.46,(left+right)/2,3.43,length,.4)
            for s in (-1,1):
                for i in range(3 if k=='df3b_' else 2):
                    y = left+(i+1)*length/(4 if k=='df3b_' else 3)
                    self.pin(s*1.46,y,2.86,.269,.082,self.rim,'X')
                    self.pin(s*1.51,y,2.86,.208,.04,self.glass,'X')
        elif gg:
            for s in (-1,1):
                self.grille(1.455,s*1.27,2.98,1.66,.58)
        else:
            for i in range(3):
                self.grille(1.45,left+length*(i+.5)/3,height-.92,length*.265,
                            .57 if self.fast else .79,i%2==0)
        if k.startswith('d'):
            self.horns(b-.62,height-.015)
            count = max(2,min(5,int(length/1.7)))
            for i in range(count):
                self.fan(left+.82+i*1.48,height,.6)
            y = right-.68
            self.box(0,y,height,.91,.94,.18,self.metal,.06)
            for x in (-.22,.22):
                self.pin(x,y,height+.15,.168,.21,self.iron)
                self.pin(x,y,height+.26,.12,.025,self.black)
        elif self.fast:
            if k not in ('emag_','eshin'):
                self.collector(a+2.03,height,1)
            for j in range(3):
                self.box(0,a+4.25+j*1.76,height,1.72,1.61,.18,self.roof,.05)
                for i in range(9):
                    self.box(0,a+3.62+j*1.76+i*.15,height+.09,1.42,.06,.053,self.metal)
        else:
            self.electrics(min(-a,b)-1.44,height,self.spec.get('pantos',2))


if __name__ == '__main__':
    # Keep the existing render, crop and PNG/metadata pipeline unchanged.
    batch.build_vehicle = Engine
    if '--stems' not in sys.argv:
        sys.argv.extend(['--stems', ','.join(PAINT)])
    elif sys.argv[sys.argv.index('--stems')+1]=='all':
        sys.argv[sys.argv.index('--stems')+1] = ','.join(PAINT)
    batch.main()
