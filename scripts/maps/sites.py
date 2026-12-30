# Emits extra_maps_sites.rs: towns and regions of both maps in tile coordinates.
import math
from export import make
AMP={'port':(28,150)}
towns=[ # name,lat,lon,size,extra weights
('Amsterdam',52.372,4.90,4,'(28,200)'),('Rotterdam',51.925,4.48,3,'(28,200)'),('Den Haag',52.075,4.31,3,''),('Utrecht',52.09,5.12,3,''),
('Leiden',52.16,4.49,2,'(34,200)'),('Haarlem',52.38,4.64,2,''),('Alkmaar',52.63,4.75,1,'(13,200)'),('Den Helder',52.94,4.77,1,'(28,100)'),('Hoorn',52.65,5.06,1,''),
('Gouda',52.01,4.71,1,'(13,200)'),('Dordrecht',51.80,4.68,2,'(22,200)'),('Amersfoort',52.155,5.39,1,''),('Apeldoorn',52.21,5.96,1,'(27,200)'),('Arnhem',51.985,5.91,2,''),
('Nijmegen',51.84,5.86,2,''),('Zutphen',52.14,6.20,1,''),('Deventer',52.255,6.16,1,''),('Zwolle',52.51,6.09,2,''),('Kampen',52.555,5.91,0,''),('Enschede',52.22,6.89,1,'(34,200)'),('Almelo',52.355,6.66,0,'(34,200)'),
('Meppel',52.695,6.19,0,''),('Assen',52.995,6.56,0,''),('Groningen',53.22,6.57,2,''),('Leeuwarden',53.20,5.79,2,'(13,200)'),('Sneek',53.03,5.66,0,''),('Harlingen',53.17,5.43,0,'(28,100)'),('Winschoten',53.145,7.03,0,''),
('Middelburg',51.50,3.61,1,'(28,100)'),('Bergen op Zoom',51.495,4.29,1,'(33,100)'),('Breda',51.59,4.775,2,''),('Tilburg',51.56,5.09,2,'(34,200)'),("Den Bosch",51.69,5.305,2,''),('Eindhoven',51.44,5.475,1,''),
('Venlo',51.37,6.17,1,''),('Roermond',51.19,5.99,1,''),('Maastricht',50.85,5.69,2,''),
('Antwerpen',51.22,4.40,3,'(28,200)'),('Gent',51.055,3.72,3,'(34,200)'),('Brugge',51.21,3.225,2,''),('Oostende',51.22,2.915,1,'(28,150)'),('Kortrijk',50.83,3.265,1,'(34,200)'),('Brussel',50.85,4.35,4,''),('Mechelen',51.03,4.48,1,''),('Leuven',50.88,4.70,1,''),
('Hasselt',50.93,5.34,1,''),('Turnhout',51.32,4.945,0,'(27,200)'),('Doornik',50.605,3.39,1,'(7,200)'),('Bergen',50.455,3.95,1,'(32,150)'),('Charleroi',50.41,4.445,2,'(32,200)'),('Namen',50.465,4.865,1,''),('Luik',50.64,5.57,3,'(32,200)'),('Verviers',50.59,5.86,1,'(34,200)'),
('Dinant',50.26,4.91,0,''),('Bastenaken',50.00,5.715,0,''),('Aarlen',49.685,5.815,0,''),('Luxemburg',49.61,6.13,2,''),('Clervaux',50.055,6.03,0,''),('Diekirch',49.87,6.16,0,''),
('Aken',50.775,6.085,2,''),('Keulen',50.94,6.955,3,''),('Dusseldorf',51.225,6.78,2,''),('Duisburg',51.435,6.76,2,'(32,200)'),('Essen',51.455,7.01,2,'(32,200)'),('Krefeld',51.335,6.565,1,'(34,200)'),('Emden',53.375,7.205,1,'(28,100)'),('Lingen',52.52,7.31,0,''),('Trier',49.755,6.64,1,''),
('Rijsel',50.63,3.06,3,'(34,200)'),('Duinkerke',51.03,2.38,1,'(28,150)'),('Valenciennes',50.355,3.525,1,''),('Reims',49.40,4.03,1,''),('Sedan',49.70,4.94,1,''),('Saint-Quentin',49.85,3.285,1,'')]
regions=[ # name,lat,lon,trend,weights (industry type, percent)
('Friesland',53.10,5.85,2,'(12,100),(31,60),(6,60)'),('Groningerland',53.32,6.55,2,'(16,100),(12,40),(33,40)'),('Drenthe',52.85,6.60,1,'(31,100),(16,40)'),
('Twente',52.32,6.45,1,'(12,60),(31,60),(21,30)'),('Achterhoek',51.98,6.50,2,'(6,100),(16,60),(12,50)'),('Veluwe',52.19,5.80,2,'(21,100),(31,60)'),
('Noord-Holland',52.70,4.90,2,'(12,100),(6,50)'),('Zuid-Holland',52.03,4.60,2,'(12,100),(29,50)'),('Betuwe',51.90,5.45,2,'(29,100),(17,30)'),
('Zeeland',51.52,3.85,2,'(16,100),(33,70),(29,20)'),('West-Brabant',51.60,4.50,2,'(33,100),(6,50)'),('Kempen',51.30,5.15,1,'(31,100),(21,50),(6,40)'),('Peel',51.45,5.85,1,'(6,80),(31,60),(16,40)'),
('Zuid-Limburg',50.89,5.98,3,'(9,100),(17,30),(29,20)'),('Vlaanderen',51.05,3.25,3,'(12,70),(16,70),(6,40)'),('Waasland',51.12,4.10,2,'(29,60),(6,60)'),('Haspengouw',50.80,5.20,2,'(29,100),(16,60),(33,40)'),
('Henegouwen',50.45,4.15,4,'(9,100),(17,20)'),('Waals-Brabant',50.65,4.55,2,'(16,100),(33,40)'),('Maasvallei',50.55,5.25,3,'(9,80),(19,70)'),('Ardennen',50.15,5.45,3,'(21,100),(31,30),(19,20)'),
('Gutland',49.70,6.10,3,'(16,50),(6,40),(21,40)'),('Lotharingen',49.47,5.90,3,'(19,100),(9,30)'),('Eifel',50.25,6.60,2,'(21,100),(31,40)'),
('Ruhrgebied',51.50,7.00,4,'(9,100),(19,30)'),('Nederrijn',51.10,6.65,2,'(16,70),(33,60),(6,30)'),('Munsterland',52.15,7.15,2,'(6,100),(16,60)'),('Eemsland',52.85,7.12,1,'(31,100),(6,40)'),
('Picardie',49.80,3.55,3,'(16,100),(33,60)'),('Artesie',50.42,2.85,3,'(9,80),(16,60),(33,30)'),('Champagne',49.55,4.50,2,'(16,70),(31,60),(21,30)')]
out=['//! Towns and industrial regions of the extra maps, in tiles (generated from their coordinates).\n//! Industry types: `growth.rs` / docs/formats/sprite-catalog.md section 7.\n\nuse rt2_sim::map_import::{Site, SiteKind};\n']
def near(land,x,y):
    H,W=land.shape
    ok=lambda a,b: 1<=a<W-1 and 1<=b<H-1 and land[b-1:b+2,a-1:a+2].all()
    c=[(abs(a-x)+abs(b-y),a,b) for a in range(x-7,x+8) for b in range(y-7,y+8) if ok(a,b)]
    return min(c)[1:] if c else None
for nm,args in (('BENELUX',('benelux',2.35,7.25,49.35,53.62,480,2)),('NEDERLAND',('nederland',3.25,7.3,50.70,53.62,500,1))):
    W,H,P,land=make(*args); used=[]; out.append(f'pub const {nm}: &[Site] = &[')
    for kind,rows in (('T',towns),('R',regions)):
        for n,la,lo,v,w in rows:
            x,y=(int(q) for q in P(lo,la))
            if not(3<=x<W-3 and 3<=y<H-3): continue
            p=near(land,x,y)
            if not p: print('skip',n); continue
            if abs(p[0]-x)+abs(p[1]-y)>4: print('moved',n,(x,y),p)
            while p in used: p=(p[0]+1,p[1])
            used.append(p)
            k=f'SiteKind::Town {{ size: {v} }}' if kind=='T' else f'SiteKind::Region {{ trend: {v} }}'
            out.append(f'    Site {{ name: "{n}", x: {p[0]}, y: {p[1]}, kind: {k}, weights: &[{w}] }},')
    out.append('];\n'); print(nm,len(used))
open('../main/crates/rt2-game/src/extra_maps_sites.rs','w',newline='\n').write('\n'.join(out))
