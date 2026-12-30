"""Detailed freight, passenger and tender models, using the train strip renderer.

blender --background -t 4 --python wagons.py -- --out assets/art/trains --stems fpas2,fdin2
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import bmesh
import build_trains as batch
from modern import Engine, paint
import materials
import parts

original = batch.build_vehicle
SIDES = (-1, 1)


class Wagon(Engine):
    """Reuse the catalog chassis, exact drawbar geometry and shared modelling tools."""

    def __init__(self, root, spec, pal):
        self.root, self.spec, self.pal = root, spec, pal
        self.id = root.name[5:]
        self.kind = spec['kind']
        self.cargo = spec.get('cargo_type')
        self.rng = random.Random(self.id)
        self.L = spec['length']
        self.h = self.L / 2
        self.w = spec.get('width', 2.84) / 2
        self.body = spec.get('mat_body', spec.get('mat_deck', pal['wood_dark']))
        self.trim = spec.get('mat_trim', spec.get('mat_stripe', pal['steel']))
        self.roof = spec.get('mat_roof', pal['roof_dark'])
        self.iron, self.metal, self.rim, self.brass = (
            pal[k] for k in ('chassis', 'dark_steel', 'steel', 'brass'))
        self.glass = materials.glass('saloon', (.022,.05,.077), emission=.018)
        self.oak = pal['wood_crate']
        self.black = pal['iron']
        self.buff = paint('d9bf8e')
        self.red = paint('a43624')
        assert self.id.startswith(('f','t')) and self.L == spec['veh_len']*15/64
        original(root, spec, pal)
        if self.kind not in ('coach', 'stagecoach'):
            self.remove('brake_w', 'bw_mast', 'bw_rim')
        self.running_gear()
        getattr(self, self.kind)()

    def remove(self, *prefixes):
        for obj in list(self.root.children):
            if obj.name.startswith(prefixes):
                bpy.data.objects.remove(obj, do_unlink=True)

    def running_gear(self):
        tiny = self.kind == 'barrel_tender'
        deck = .86 if tiny else .98
        half = self.h-.32
        if self.kind == 'tender':
            half = max(self.L*self.spec['body_ratio']+.24, self.L-.68)/2
        if tiny:
            # The early tenders couple inside the deck ends, without buffer beams.
            half = self.L*.44-.14
            self.w = .925
        if self.kind == 'stagecoach':
            self.w = 1.24
        for sign in SIDES:
            # Solid headstocks tie cut levers, hoses and buffers into the frame.
            self.box(0,sign*(half-.04),deck-.09,self.w*1.77,.16,.29,self.iron)
            if not tiny:
                self.box(-.34,sign*(half+.08),.82,.094,.28,.18,self.metal)
                self.box(0,sign*(half+.05),.93,1.52,.144,.115,self.metal)
            for x in SIDES:
                self.box(x*self.w*.71,sign*(half-.04),deck-.04,.24,.21,.15,self.metal)
                self.pin(x*self.w*.71,sign*(half+.07),deck-.04,.049,.044,self.rim,'Y')
            self.box(sign*self.w*.78,0,deck-.145,.105,half*1.84,.17,self.metal)
            for i in range(-2,3):
                self.pin(sign*self.w*.83,half*.38*i,deck-.145,.035,.063,self.rim,'X')
        if not tiny:
            self.pin(-.66,0,.7,.172,min(1.48,half*.69),self.metal,'Y')
            self.box(-.66,0,.85,.29,.69,.22,self.iron)
            for s in SIDES:
                self.rod((-.66,0,.65),(s*.8,s*half*.56,.6),.033,self.metal)
                self.box(s*.8,s*half*.56,.72,.08,.08,.39,self.iron)
                self.box(s*self.w*.88,0,.72,.072,half*.77,.08,self.metal)
                for t in SIDES:
                    self.rod((s*self.w*.88,t*half*.38,.72),(s*self.w*.88,t*half*.74,.97),.032,self.metal)
        # Recessed end brake wheel. The gearbox and spindle attach to the headstock.
        y = half-.065 if tiny else half+.068
        x = self.w*.58
        z = deck+.85 if tiny else deck+.97
        self.box(x,y,deck+.47,.073,.092,1.08,self.iron)
        self.box(x,y,deck+.24,.2,.17,.22,self.metal)
        self.pin(x,y,z,.073,.18,self.metal,'Y')
        parts.add_ring(self.root,'brake rim',.207,.168,.05,(x,y+.089,z),self.metal,axis='Y')
        for i in range(3):
            dx,dz = .186*math.cos(i*math.pi/3),.186*math.sin(i*math.pi/3)
            self.rod((x-dx,y+.09,z-dz),(x+dx,y+.09,z+dz),.016,self.rim)

    def ladder(self,x,y,lo,hi,width=.47):
        for d in SIDES:
            self.box(x,y+d*width/2,(lo+hi)/2,.048,.045,hi-lo+.06,self.metal)
            for z in (lo+.18,hi-.16):
                self.box(x*.93,y+d*width/2,z,abs(x)*.15,.048,.056,self.metal)
        count = max(2,round((hi-lo)/.27))
        for i in range(count+1):
            self.box(x,y,lo+(hi-lo)*i/count,.051,width+.05,.044,self.rim,.008)

    def step(self,x,y):
        for d in SIDES:
            self.box(x*.92,y+d*.25,.76,.08,.065,.69,self.iron)
        for i in range(3):
            self.box(x*.954,y,.45+.205*i,.27,.65,.062,self.metal)
            self.box(x*1.045,y,.465+.205*i,.036,.65,.038,self.rim)

    def coach(self):
        era = self.spec['era']
        dining = self.id.startswith('fdin')
        mail = self.id.startswith('fmal')
        commuter = self.id.startswith('fmet')
        h = self.spec['height']
        roof = 1.11+h
        z = 1.11+.61*h
        end = self.h-.325-(.84 if era==1 else .32)
        n = max(5,int(2*end/1.15))
        pitch = (2*end-.36)/n
        self.remove('win_core','interior')
        self.box(0,0,z,2*self.w-.36,2*end-.21,h*.38,self.pal['interior'])
        warm = materials.glass('lamplit',(.13,.084,.046), emission=.23)
        for s in SIDES:
            for i in range(n):
                y = (i-(n-1)/2)*pitch
                if mail and (abs(y)<1.17 or abs(y)>end*.72):
                    self.box(s*self.w,y,z,.12,pitch,h*.42,self.body)
                    continue
                pane = warm if dining or self.rng.random()<.25 else self.glass
                self.box(s*(self.w-.109),y,z,.157,pitch-.15,h*.37,pane)
                self.box(s*(self.w+.024),y,z-.18*h,.092,pitch-.12,.063,self.trim)
                for k in SIDES:
                    self.box(s*(self.w+.016),y+k*(pitch/2-.123),z,.065,.051,h*.37,self.trim)
                if i%4==1 or dining:
                    self.box(s*(self.w-.01),y,z+h*.13,.041,pitch-.25,.135,self.buff)
                if dining:
                    self.box(s*(self.w-.013),y,z-.206,.04,.64,.063,self.buff)
                    self.pin(s*(self.w-.012),y,z-.112,.028,.18,self.brass)
                    self.box(s*(self.w-.007),y,z-.014,.045,.147,.105,self.buff)
                elif not mail and i%3!=1:
                    self.box(s*(self.w-.014),y-.23,z-.215,.042,.28,.155,self.pal['wood_dark'])
            if mail or commuter:
                for y in ([0] if mail else [-end*.62,end*.62]):
                    self.sliding(s*self.w,y,1.16,roof-.09,1.96 if mail else 1.55,True)
            for t in SIDES:
                y = t*(end-.55)
                if era>1:
                    self.box(s*(self.w+.044),y,1.13+h*.465,.09,.89,h*.93,self.trim)
                    self.box(s*(self.w+.092),y,1.13+h*.465,.044,.78,h*.87,self.body)
                    self.box(s*(self.w+.12),y,z,.041,.59,.65,self.glass)
                    self.box(s*(self.w+.146),y+.21,1.83,.038,.21,.051,self.brass)
                self.step(s*self.w, t*(self.h-.77) if era==1 else y)
                for j in SIDES:
                    self.box(s*(self.w+.11),y+j*.45,1.75,.043,.044,1.15,self.rim)
                    for level in (1.24,2.28):
                        self.box(s*(self.w+.045),y+j*.45,level,.165,.045,.045,self.rim)
                if era==1:
                    self.box(s*(self.w-.12),t*(self.h-.426),2.11,.062,.059,2,self.trim)
            for j in range(3):
                self.box(s*(self.w+.024),0,1.23+j*.122,.043,2*end-.06,.032,
                         self.rim if era>=3 else self.body)
        # Rounded roof seams, torpedo vents and service-specific equipment.
        for j in range(-n//2+1,n//2+1):
            y = j*pitch
            for s in SIDES:
                self.rod((0,y,roof+.326),(s*(self.w+.12)*.62,y,roof+.246),.017,self.metal)
                self.rod((s*(self.w+.12)*.62,y,roof+.246),(s*(self.w+.12),y,roof+.065),.017,self.metal)
        for i in range(6):
            y = end*(i-2.5)*.33
            if era==4 and -end*.32<y<end*.64:
                continue
            top = roof+(.63 if era<3 else .31)
            self.pin(0,y,top+.051,.102,.164,self.metal)
            self.pin(0,y,top+.147,.176,.065,self.rim)
        if dining:
            for s in SIDES:
                self.pin(.54,s*end*.68,roof+.68,.098,.52,self.iron)
                self.pin(.54,s*end*.68,roof+.94,.16,.059,self.metal)
        if era>=3:
            for s in SIDES:
                y = s*end*.78
                self.box(0,y,roof+.32,1.29,1.64,.24,self.roof,.08)
                for j in range(9):
                    self.box(0,y+(j-4)*.154,roof+.45,1.072,.061,.043,self.metal)

    def sliding(self,x,y,lo,hi,w,glazed=False):
        s = 1 if x>0 else -1
        z = (lo+hi)/2
        self.box(x+s*.07,y,z,.14,w,hi-lo,self.body)
        for k in SIDES:
            self.box(x+s*.15,y+k*w*.47,z,.057,.091,hi-lo,self.trim)
            self.box(x+s*.15,y,z+k*(hi-lo)*.48,.094,w+.47,.093,self.metal)
            if glazed:
                self.box(x+s*.152,y+k*w*.235,z+.31,.064,w*.32,.56,self.glass)
            self.box(x+s*.176,y+k*.123,z-.16,.053,.043,.32,self.rim)
        self.box(x+s*.142,y,z,.036,.057,hi-lo,self.metal)

    def stagecoach(self):
        l = (self.L-1.10)/3
        for s in SIDES:
            for i in (-1,0,1):
                y = i*l
                self.step(s*1.31,y)
                for j in (-1,0,1):
                    self.box(s*1.268,y+j*l*.304,2.24,.052,.054,.68,self.brass)
                self.box(s*1.265,y,1.49,.051,l*.63,.34,self.trim)
                self.box(s*1.291,y,1.49,.033,l*.6,.28,self.body)
                self.box(s*1.297,y,1.48,.042,.044,.59,self.brass)
                self.box(s*.99,y,2.91,.068,.07,.35,self.iron)
            for x in (-.6,.6):
                self.box(x,s*(self.h-.52),1.58,.046,.048,1.12,self.brass)
        self.box(0,0,2.976,.59,self.L*.77,.073,self.oak)


    def roofwalk(self,top,half):
        for x in (-.185,0,.185):
            self.box(x,0,top+.322,.167,half*1.98,.058,self.oak,.009)
        for i in range(-4,5):
            y = i*half*.216
            for s in SIDES:
                self.rod((s*.27,y,top+.216),(s*1.50,y,top+.062),.033,self.metal)
                self.pin(s*.197,y,top+.354,.031,.018,self.iron)
        self.remove('bw_rim','bw_mast')

    def boxcar(self):
        half = self.h-.35
        self.roofwalk(3.69,half)
        for s in SIDES:
            self.sliding(s*1.45,0,1.31,3.54,2.14)
            self.ladder(s*1.537,half-.61,.78,3.63)
            for i in range(-4,5):
                self.box(s*1.598,0,2.4+i*.216,.036,1.91,.039,self.metal,.004)
            for j in SIDES:
                self.rod((s*1.534,.08,1.39),(s*1.534,j*.98,3.42),.042,self.metal)
                for k in range(5):
                    self.pin(s*1.54,j*.965,1.55+k*.422,.043,.071,self.rim,'X')
                # Vertical ribs cast shadows on the planked panels.
                n = round((half-1.42)/.92)
                for i in range(n+1):
                    y = j*(1.28+i*(half-1.46)/n)
                    self.box(s*1.47,y,2.42,.09,.062,2.4,self.body)
                    for z in (1.34,3.51):
                        self.pin(s*1.519,y,z,.035,.033,self.metal,'X')
                if self.spec.get('reefer'):
                    y = j*half*.72
                    self.box(s*.72,y,3.969,.56,.58,.057,self.rim)
                    self.box(s*.72,y,4.012,.21,.062,.066,self.metal)
                    if s == 1:
                        self.grille(1.472,j*(half-1.48),3.12,.94,.46)
            for i in range(9):
                self.box(0,s*half,1.41+i*.24,2.68,.083,.061,self.body)
            self.box(s*1.468,0,1.2,.09,2*half,.092,self.metal)
            self.box(s*1.468,0,3.603,.09,2*half,.065,self.metal)

    def caboose(self):
        half = self.h-1.475
        self.remove('win_', 'cup_win_')
        self.pin(.55,-half*.56,3.682,.191,.154,self.metal)
        self.pin(.55,-half*.56,4.376,.134,.078,self.rim)
        for i in range(-6,7):
            y = i*(self.h-.57)/6
            for t in SIDES:
                self.rod((0,y,3.695),(t*1.53,y,3.47),.027,self.metal)
        for i in range(-2,3):
            self.box(0,.16*half+i*.64,4.847,1.08,.063,.043,self.metal)
        for s in SIDES:
            for j in range(10):
                self.box(s*1.418,0,1.29+j*.218,.041,2*half-.04,.023,self.body,.004)
            self.box(s*1.431,0,3.241,.059,2*half,.061,self.buff)
            self.box(s*1.279,.16*half,4.176,.059,.479*half,.482,self.glass)
            self.box(0,.16*half+s*.36*half,4.176,1.928,.053,.482,self.glass)
            for j in SIDES:
                self.box(s*1.31,.16*half+j*.235*half,4.176,.058,.063,.544,self.buff)
                self.box(s*1.433,j*(half-.109),2.29,.108,.13,2.218,self.body)
                self.box(s*1.479,j*(half-.13),1.946,.051,.056,1.245,self.rim)
            self.step(1.41*s,self.h-.89)
            self.step(1.41*s,-self.h+.89)
            for k in range(-6,7):
                self.box(s*1.422,k*half/6.2,1.63,.045,.04,.82,self.metal)
            for t in SIDES:
                y = t*half*.56
                self.box(s*1.447,y,2.46,.061,1.042,.701,self.glass)
                self.box(s*1.479,y,2.559,.043,1.08,.036,self.buff)
                self.box(s*1.45,y,2.46,.056,.055,.78,self.buff)
                for z in (2.08,2.83):
                    self.box(s*1.45,y,z,.09,1.18,.073,self.buff)
                for x in (-.94,-.44):
                    self.box(x,t*(self.h-.413),2.34,.057,.061,2.42,self.metal)
                for j in range(9):
                    self.box(-.69,t*(self.h-.431),1.25+j*.283,.54,.06,.053,self.rim)
            self.box(0,s*half,2.19,1,.088,1.99,self.buff)
            self.box(0,s*(half+.052),2.17,.87,.054,1.84,self.body)
            self.box(0,s*(half+.086),2.54,.59,.041,.72,self.glass)
            self.box(s*1.282,.16*half,4.18,.078,.055,.54,self.buff)
            self.box(s*1.277,.16*half,3.9,.13,.49*half,.087,self.buff)
            for j in SIDES:
                self.box(j*.39,.16*half+s*.36*half,4.17,.062,.087,.54,self.buff)
            self.box(s*1.422,0,1.32,.066,half*2,.084,self.buff)
        self.pin(.55,-half*.56,4.51,.163,.078,self.metal)

    def animal(self,x,y,side,hide):
        def oval(dx,dy,z,rx,ry,rz,m):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm,u_segments=12,v_segments=8,radius=1)
            for v in bm.verts:
                v.co = (x+dx+v.co.x*rx,y+dy+v.co.y*ry,z+v.co.z*rz)
            parts._new_obj('livestock',bm,m,self.root)
        oval(0,0,2.12,.42,.76,.44,hide)
        for i in SIDES:
            for j in SIDES:
                self.box(x+i*.211,y+j*.49,1.56,.11,.119,.799,hide)
        oval(.19*side,.49,2.41,.295,.33,.41,hide)
        oval(.43*side,.54,2.67,.31,.248,.31,hide)
        oval(.67*side,.54,2.59,.155,.211,.12,self.buff)
        for t in SIDES:
            oval(.54*side,.54+t*.196,2.76,.051,.041,.046,self.iron)
            oval(.33*side,.54+t*.25,2.86,.084,.162,.065,hide)

    def cattle(self):
        self.remove('inner','slat_','post_','door','dtrack_')
        half = self.h-.35
        self.roofwalk(3.56,half)
        self.box(0,0,1.174,2.81,half*2,.092,self.oak)
        for s in SIDES:
            self.box(0,s*(half-.056),2.34,2.8,.12,2.38,self.body)
            for i in range(5):
                self.animal(.58*s,(i-2)*1.84-.29,s,
                            [self.buff,self.oak,self.pal['wood_dark']][(i+s)%3])
            for i,z in enumerate([1.32,1.61,1.93,2.28,2.99,3.32,3.49]):
                self.box(s*1.373,0,z,.104,half*2,.178,self.body)
            for k in range(-4,5):
                y = k*half*.245
                self.box(s*1.45,y,2.36,.1,.112,2.39,self.body)
                for z in (1.37,3.34):
                    self.pin(s*1.51,y,z,.044,.036,self.metal,'X')
            for k in SIDES:
                self.rod((s*1.47,k*half*.98,1.27),(s*1.47,k*half*.52,3.42),.054,self.oak)
            self.sliding(s*1.43,0,1.22,3.47,1.71)
            self.ladder(s*1.54,half-.48,.84,3.54)

    def hopper(self):
        half = self.h-.36
        top = 1.13+self.spec['wall_h']
        if self.id in ('fgrai','fgrn2'):
            self.grain(half,top)
        for s in SIDES:
            self.ladder((self.w+.13)*s,half-.53,.79,top+.028)
            self.box(s*self.w,0,1.213,.115,2*half,.131,self.metal)
            self.box(s*self.w,0,top,.11,2*half,.063,self.rim)
            n = max(6,int(2*half/1.02))
            for i in range(n+1):
                y = half*.96*(2*i/n-1)
                for z in (1.34,top-.17):
                    self.pin(s*(self.w+.063),y,z,.053,.041,self.metal,'X')
            for t in SIDES:
                self.rod((s*(self.w+.049),t*half*.98,1.22),
                         (s*(self.w+.049),t*half*.64,top-.04),.054,self.body)
                self.box(s*.87,t*half*.34,.68,.164,.58,.19,self.metal)
                self.pin(s*.977,t*half*.34,.71,.12,.17,self.rim,'X')
            self.box(0,s*half,top-.17,self.w*1.96,.087,.087,self.metal)
            self.box(0,s*half,1.42,self.w*1.96,.087,.087,self.metal)

    def grain(self,half,top):
        """Fine-grained ridges left by the loading spout at successive stops."""
        self.remove('load_mound')
        bm = bmesh.new()
        nx,ny = 36,120
        rows = []
        for j in range(ny+1):
            y = j/ny
            row = []
            for i in range(nx+1):
                x = i/nx
                ridge = max(0,1-abs(x-.5)*1.97)
                ends = min(1,y*8,(1-y)*8)
                wave = .42-.161*math.cos(6*math.pi*y)
                z = top-.127+ridge*wave*ends+self.rng.uniform(-.041,.041)
                row.append(bm.verts.new(((2*x-1)*(self.w-.118),(2*y-1)*(half-.14),z)))
                if i and j:
                    bm.faces.new((rows[-1][i-1],rows[-1][i],row[i],row[i-1]))
            rows.append(row)
        parts._new_obj('grain',bm,self.spec['mat_load'],self.root,smooth=True)

    def tank(self):
        half = self.h-.35
        if self.spec.get('milk_vats'):
            for s in SIDES:
                y = s*half*.5
                self.pin(0,y,3.26,.158,.162,self.metal)
                self.box(0,y,3.385,.46,.072,.089,self.brass)
                self.box(0,y,1.18,2.38,1.67,.138,self.oak)
                for j in SIDES:
                    self.ladder(1.1*j,y,1.16,3.06)
                    self.box(j*1.19,y,1.26,.19,2.64,.18,self.metal)
            return
        length = self.L-1.85
        for s in SIDES:
            self.box(s*.84,0,3.45,.791,1.78,.094,self.metal)
            for t in SIDES:
                self.box(s*1.15,t*.8,3.77,.061,.064,.697,self.rim)
                self.box(s*.82,t*.8,4.1,.715,.055,.05,self.rim)
                self.box(s*.5,t*.8,3.76,.05,.058,.71,self.rim)
                self.box(s*.83,t*.44,3.262,.12,.12,.38,self.metal)
                self.rod((s*1.146,t*.28,4.1),(s*1.146,t*.8,4.1),.027,self.rim)
                self.box(s*1.15,t*.28,3.77,.053,.052,.68,self.rim)
                self.box(s*1.093,t*length*.34,1.66,.102,.136,1.08,self.metal)
                self.box(s*.99,t*length*.34,1.22,.47,.59,.16,self.body)
                self.pin(s*1.16,t*length*.34,1.38,.074,.09,self.rim,'X')
            self.box(s*1.233,0,1.159,.27,half*1.96,.066,self.metal)
            self.box(s*.77,0,3.514,.5,.072,.05,self.rim)
            self.pin(s*.261,0,3.99,.092,.211,self.brass)
            self.pin(s*.261,0,4.113,.13,.054,self.red)
            for i in range(-3,4):
                self.pin(s*.958,i*.23,3.511,.031,.034,self.rim)
        self.box(0,0,3.414,1.1,1.71,.077,self.metal)
        self.pin(0,0,3.937,.194,.095,self.rim)


    def goods_crate(self):
        span = self.L-.70
        for s in SIDES:
            x = s*(self.w*.8+.032)
            for i in range(-3,4):
                self.box(x,0,2.1+i*.192,.043,span*.418,.026,self.pal['wood_dark'])
            for t in SIDES:
                self.pin(x+s*.067,t*span*.204,2.77,.044,.035,self.rim,'X')
                self.box(s*1.35,t*span*.335,1.51,.094,.1,.76,self.iron)
                self.rod((s*1.33,t*span*.335,1.66),(s*.88,t*span*.335,2.18),.036,self.metal)
            for i in range(3):
                self.box(s*.66,span*.334,2.41+i*.22,.068,span*.145,.047,self.metal)
            self.box(0,s*span*.182,2.93,2.18,.117,.086,self.oak)
            self.step(self.w*s,-span*.428)

    def flat_cargo(self):
        length = self.L-.70
        for s in SIDES:
            self.step(self.w*s,-length*.412)
            for i in range(-4,5):
                y = i*length*.106
                self.box(s*self.w,y,1.132,.117,.139,.227,self.metal)
                self.pin(s*(self.w+.06),y,1.12,.044,.034,self.rim,'X')
            self.box(s*1.35,length*.43,1.36,.06,.47,.056,self.rim)
            for t in SIDES:
                self.box(s*1.35,length*.43+t*.209,1.28,.053,.048,.22,self.metal)
        getattr(self, self.cargo)(length)

    def chain(self,y,z):
        for s in SIDES:
            self.rod((s*1.36,y,1.19),(s*1.34,y,z-.32),.041,self.metal)
            self.rod((s*1.34,y,z-.32),(s*.32,y,z),.042,self.metal)
            self.box(s*1.34,y,1.44,.102,.107,.253,self.rim)
            for i in range(8):
                self.pin(s*(1.34-i*.13),y,z-.32+i*.041,.052,.082,self.rim,'Y')
        self.box(0,y,z,.69,.077,.076,self.metal)

    def logs(self,length):
        self.remove('log_')
        for row,count in enumerate((5,4,3,2)):
            for j in range(count):
                x = (j-(count-1)/2)*.465
                z = 1.48+row*.391
                a = self.rng.uniform(-.135,.135)
                l = length*self.rng.uniform(.868,.939)
                r = self.rng.uniform(.232,.25)
                self.pin(x,a,z,r,l,self.pal['wood_bark'],'Y')
                for s in SIDES:
                    y = a+s*l/2
                    self.pin(x,y,z,r*.82,.023,self.oak,'Y')
                    self.pin(x,y+s*.012,z,r*.47,.019,self.buff,'Y')
                    self.pin(x+.016,y+s*.021,z,.043,.012,self.oak,'Y')
                for i in range(3):
                    t = self.rng.random()*math.pi
                    self.box(x+r*math.cos(t),a,z+r*math.sin(t),.037,l*.97,.034,self.pal['wood_dark'])
        for s in SIDES:
            self.chain(s*length*.314,2.92)

    def lumber(self,length):
        self.remove('lumb_')
        for s in SIDES:
            y = s*length*.2332
            for i in range(8):
                for j in range(5):
                    self.box((j-2)*.458,y,1.337+i*.17,.447,length*.437,.17,
                             self.pal['wood_lumber'] if (j+i)%4 else self.oak,.009)
            for t in SIDES:
                self.box(0,y+t*length*.148,1.94,2.34,.073,1.394,self.iron)
            self.chain(s*length*.365,2.668)

    def pulpwood(self,length):
        n = max(8,int((length-.8)/.44))
        pitch = (length-.8)/n
        for s in SIDES:
            for i in range(n):
                y = pitch*(i-(n-1)/2)
                for j in range(4):
                    self.pin(s*1.3,y,1.45+j*.38,.151,.028,
                             self.oak if self.rng.random()>.5 else self.buff,'X')
            self.chain(s*length*.26,2.828)
            for x in (-1.12,0,1.12):
                self.box(x,s*length*.476,2.32,.101,.224,2.21,self.metal)

    def steel(self,length):
        for s in SIDES:
            y = s*length*.24
            for t in SIDES:
                self.box(0,y+t*.49,2.118,1.71,.19,.3,self.oak)
                for r in (.31,.407,.497,.564):
                    parts.add_ring(self.root,'coil edge',r,r-.017,.026,
                                   (t*.682,y,2.57),self.metal,axis='X')
                self.box(t*1.43,y,1.54,.085,.12,.63,self.rim)
                self.box(t*1.41,0,1.83,.142,length,.081,self.metal)
                self.rod((t*.84,y,1.93),(t*.665,y,3.126),.034,self.iron)
            self.box(0,y,3.148,1.4,.077,.064,self.iron)
        for z in (1.51,1.77):
            self.box(0,0,z,2.04,length*.87,.065,self.metal)

    def cement(self,length):
        # Four saddle legs per vessel, with visible footplates and cross-bracing.
        for s in SIDES:
            y = s*length*.25
            self.pin(0,y,1.36,.716,.275,self.metal)
            self.pin(0,y,3.53,.357,.17,self.rim)
            self.pin(0,y,3.655,.251,.086,self.iron)
            for z in (1.905,2.659):
                parts.add_ring(self.root,'silo band',1.208,1.147,.106,(0,y,z),self.metal,axis='Z')
            for t in SIDES:
                x = t*.864
                for d in SIDES:
                    v = y+d*.651
                    self.box(x,v,1.603,.164,.174,.848,self.metal)
                    self.box(x,v,1.291,.414,.388,.109,self.rim)
                    self.rod((x,v,1.341),(x,y-d*.651,1.98),.067,self.metal)
                self.box(t*1.239,y,1.336,.194,2.81,.241,self.metal)
                self.box(t*.26,y,3.812,.055,1.66,.054,self.rim)
                for d in SIDES:
                    self.box(t*.26,y+d*.788,3.61,.043,.053,.46,self.rim)
            self.ladder(s*1.24,y,1.27,3.14)
            self.rod((s*1.24,y,3.14),(s*.22,y,3.514),.054,self.metal)
            self.box(0,y,1.595,2.21,.48,.136,self.metal)
        self.box(0,0,3.49,.79,length*.78,.089,self.metal)

    def auto(self,length):
        self.remove('car_b_', 'car_w_', 'car_c_', 'car_r_')
        colors = [paint(c) for c in ('ab2921','336577','e8dcb9','5f8675','e5bd60','90352e')]
        for tier,z in enumerate((1.25,2.63)):
            for j in range(3):
                y = (j-1)*length*.3
                m = colors[j+tier*3]
                self.box(0,y,z+.461,1.75,4.13,.436,m,.14)
                self.box(0,y+.87,z+.685,1.46,2.17,.145,m,.069)
                # Wraparound windscreen, sloping rear glass and a painted hardtop.
                self.shell([(y+dy,w,z+top,z+.645) for dy,w,top in
                            [(-1.51,.742,.71),(-1.11,.726,1.078),
                             (-.91,.713,1.126),(.41,.718,1.126),(.88,.748,.731)]],
                           self.glass,self.glass)
                self.box(0,y-.32,z+1.119,1.426,1.644,.101,m,.045)
                self.box(0,y+2.063,z+.474,1.18,.085,.235,self.iron)
                for k in range(5):
                    self.box((k-2)*.208,y+2.109,z+.48,.039,.037,.19,self.rim)
                for s in SIDES:
                    self.box(0,y+s*2.091,z+.3,1.79,.139,.096,self.rim)
                    self.pin(s*.655,y+2.065,z+.547,.106,.078,self.buff,'Y')
                    self.pin(s*.652,y-2.067,z+.474,.086,.061,self.red,'Y')
                    self.box(s*.869,y,z+.551,.046,3.874,.037,self.rim)
                    self.box(s*.76,y-.32,z+.883,.069,.061,.474,m)
                    for lo,hi in ((-1.49,-1.079),(.856,.431)):
                        self.rod((s*.735,y+lo,z+.676),(s*.695,y+hi,z+1.109),.041,m)
                    self.box(s*.838,y-1.62,z+.662,.132,.804,.182,m,.057)
                    self.box(s*.828,y+1.437,z+.651,.149,1.023,.166,m,.061)
                    self.box(s*.894,y-.49,z+.531,.031,.167,.047,self.rim)
                    for t in SIDES:
                        a = y+t*1.29
                        self.pin(s*.781,a,z+.258,.263,.261,self.iron,'X')
                        parts.add_ring(self.root,'whitewall',.215,.167,.027,
                                       (s*.916,a,z+.258),self.buff,axis='X',segs=18)
                        self.pin(s*.918,a,z+.258,.144,.045,self.rim,'X')
                        self.pin(s*.945,a,z+.258,.08,.031,self.metal,'X')
        for s in SIDES:
            for t in SIDES:
                self.rod((s*1.351,t*length*.416,1.281),(s*1.351,t*length*.298,2.58),.054,self.body)
            self.box(s*1.36,0,2.826,.117,length*.941,.118,self.body)

    def weapons(self,length):
        # Secure the vehicle to its timber chocks.
        for s in SIDES:
            for t in SIDES:
                self.box(s*1.1,t*2.81,1.434,.59,.287,.342,self.oak)
                self.rod((s*1.37,t*length*.29,1.201),(s*.89,t*2.46,2.02),.042,self.metal)
                self.box(0,t*length*.302,1.324,2.71,.21,.176,self.oak)
            for i in range(9):
                self.box(s*1.409,(i-4)*.566,1.721,.076,.124,.747,self.iron)

    def uranium(self,length):
        for i in (-1,0,1):
            y = i*length*.26
            self.pin(0,y,3.25,.455,.175,self.metal)
            self.pin(0,y,3.356,.316,.078,self.brass)
            for j in range(4):
                parts.add_ring(self.root,'fin',1.023,.926,.06,(0,y,1.86+.25*j),
                               self.rim,axis='Z')
            for t in SIDES:
                self.box(t*.912,y,1.59,.188,.31,.772,self.iron)
                self.box(t*.984,y,1.354,.479,.48,.233,self.brass)

    def fert(self,length):
        for s in SIDES:
            y = s*length*.22
            for t in SIDES:
                for i in range(-2,3):
                    self.box(t*1.26,y+i*length*.087,2.03,.099,.098,1.593,self.metal)
                self.box(t*1.22,y,2.812,.16,length*.402,.086,self.metal)
            self.pin(0,y,3.103,.361,.114,self.metal)
            self.ladder(1.364*s,y,1.19,2.904)

    def rubber_vats(self,length):
        for i in (-1,0,1):
            y = i*length*.3
            self.pin(0,y,1.326,1.059,.172,self.iron)
            self.pin(0,y,2.963,.322,.127,self.metal)
            self.box(0,y,3.057,.365,.071,.088,self.rim)
            for s in SIDES:
                self.box(s*.96,y,1.626,.13,.313,.777,self.red)
                self.box(s*.803,y,2.898,.085,1.024,.059,self.metal)

    def tires(self,length):
        self.remove('tire_')
        for s in SIDES:
            for i in range(-4,5):
                self.box(s*1.433,i*length*.108,1.877,.084,.085,1.291,self.body)
            self.box(s*1.389,0,2.51,.174,length,.082,self.body)
            n = int((length-.66)/.98)
            for i in range(n):
                for j in range(5+(i%2)):
                    parts.add_ring(self.root,'rubber',.479,.255,.278,
                                   (s*.59,(i-(n-1)/2)*.98,1.39+j*.277),
                                   self.pal['tire_rubber'],axis='Z',segs=22)


    def barrel_tender(self):
        y = -self.L*.1
        self.pin(0,y,2.142,.259,.095,self.oak)
        self.box(0,y,2.223,.281,.081,.079,self.brass)
        for s in SIDES:
            self.box(0,s*(self.L*.44-.11),.81,.42,.18,.193,self.iron)
            self.pin(0,s*(self.L*.44-.056),.812,.103,.08,self.rim,'Y')
            self.box(s*.846,0,1.08,.079,self.L*.81,.264,self.body)
            self.box(s*.839,0,1.259,.071,self.L*.814,.065,self.brass)
            self.box(s*.824,y,1.086,.16,.89,.142,self.oak)
            for t in SIDES:
                self.box(s*.845,t*self.L*.38,1.216,.066,.075,.65,self.iron)
                self.box(s*.845,t*self.L*.38,1.526,.21,.067,.067,self.brass)
                parts.add_leaf_spring(self.root,'spring',s*.851,t*self.L*.26,.722,.72,self.metal)
            for j in range(3):
                self.box(s*.793,y-.48,1.064+.22*j,.129,.451,.05,self.rim)
            self.box(s*.794,y-.686,1.238,.066,.056,.562,self.metal)
        chest = -self.L*.44+.29
        self.box(0,chest,1.164,.859,.461,.421,self.oak)
        self.box(0,chest,1.406,.91,.49,.079,self.metal)
        self.pin(0,chest,1.54,.114,.209,self.brass)
        self.pin(0,chest-.117,1.55,.072,.062,self.pal['headlamp'],'Y')

    def tender(self):
        length = self.L*self.spec['body_ratio']
        end = length*.5
        height = self.spec['height']
        top = 1.10+height
        self.remove('tgrab_', 'rear_lamp', 'water_hatch')
        self.box(0,-length*.376,top-.168,self.w*1.72,length*.22,.308,self.body)
        self.pin(0,-length*.373,top+.036,min(.324,length*.077),.139,self.metal)
        self.pin(0,-length*.373,top+.12,min(.29,length*.069),.063,self.rim)
        self.box(0,-length*.373,top+.175,.273,.075,.074,self.iron)
        for s in SIDES:
            y = -length*.367
            self.box(s*self.w*.572,y,top+.084,.46,min(length*.155,.84),.243,self.body)
            self.box(s*self.w*.572,y,top+.214,.492,min(length*.162,.868),.065,self.metal)
            self.box(s*self.w*.572,y,top+.258,.197,.061,.039,self.brass)
            x = s*(self.w+.029)
            for i in range(-2,3):
                y = i*length*.219
                self.box(x,y,1.10+height*.48,.049,.071,height*.897,self.body)
                for k in range(5):
                    self.pin(x+s*.034,y,1.23+k*(height-.26)/4,.033,.059,self.metal,'X')
            self.box(x,0,1.204,.047,length*.964,.062,self.trim)
            for j in range(-5,6):
                self.pin(x+s*.006,j*length*.085,1.318,.032,.069,self.rim,'X')
            self.ladder(s*(self.w+.109),-end+.459,.676,top+.055,.405)
            self.rod((s*(self.w+.108),-end+.271,top+.067),
                     (s*(self.w-.204),-end+.271,top+.047),.03,self.metal)
            self.box(s*(self.w-.146),end-.146,top-.56,.057,.086,.956,self.rim)
            self.box(s*(self.w-.18),end-.179,1.16,.192,.32,.151,self.metal)
        self.box(0,0,.727,1.24,length*.28,.327,self.iron)
        # Rear marker and bracket stay inside the draft gear envelope.
        self.box(0,-end,top-.295,.375,.145,.42,self.iron)
        self.pin(0,-end-.067,top-.23,.179,.178,self.brass,'Y')
        self.pin(0,-end-.17,top-.23,.124,.049,self.pal['headlamp'],'Y')
        if self.spec.get('fuel')=='wood':
            self.remove('log_')
            for j in range(3):
                for i in range(5):
                    y = length*(i*.129-.122)
                    z = 1.1+height*.65+.145+j*.277
                    self.pin(0,y,z,.142,2*self.w-.522,self.pal['wood_bark'],'X')
                    for s in SIDES:
                        self.pin(s*(self.w-.255),y,z,.114,.042,self.oak,'X')
        else:
            # Close the space between the water tank and the piled fuel.
            self.box(0,length*.062,1.10+height*.75,2*self.w-.35,length*.715,
                     height*.246,self.pal['coal'],.042)


if __name__ == '__main__':
    batch.build_vehicle = Wagon
    if '--stems' not in sys.argv:
        sys.argv.extend(['--stems', 'all'])
    index = sys.argv.index('--stems')+1
    if sys.argv[index] == 'all':
        batch.reset_scene()
        catalog = batch.specs.get_all_specs(materials.standard_palette())
        sys.argv[index] = ','.join(k for k in catalog if k.startswith(('f','t')))
    batch.main()
