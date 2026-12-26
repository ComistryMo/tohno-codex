"""Build a user-scoped OpenType font. Each expression occupies 39 fixed-width glyphs."""
from pathlib import Path
from collections import defaultdict
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.colorLib.builder import buildCOLR, buildCPAL
import sys, json
from collections import Counter
from functools import lru_cache
CELL_W, CELL_H = 10,22

dest=Path(__file__).resolve().parent
from expressions import make
tilesets=make()
# Retain all legacy code points before appending extra expression tiles.
portraits=json.loads((dest/"castcells.json").read_text(encoding="utf8"))
assert list(portraits)==["05-Hisui", "06-Hisui-Blush", "07-Akiha", "08-Akiha-Soft"]
tilesets.update(portraits)
assert len(tilesets)==22
import kohaku_extras, hisui_motion, akiha_motion, runpy, base64
motion_file=dest.parent/'statusline'/'kohaku_motion.py'
if not motion_file.is_file():
    motion_file=dest/'kohaku_motion.py'
registry=runpy.run_path(str(motion_file))
frames=dict(enumerate(tilesets.values()))
for extra,start,end in [(kohaku_extras,0,18),(hisui_motion,18,20),(akiha_motion,20,22)]:
    selected={i:frames[i] for i in range(start,end)}
    copies=json.dumps(selected)
    updates=extra.make(selected)
    assert json.dumps(selected)==copies,"Unexpected edit to a base pose"
    for pose,variants in updates.items():
        ids=[i for i in registry['STRIPS'][pose] if i>=22]
        assert len(ids)==len(variants)
        for idx,variant in zip(ids,variants):
            assert idx not in frames
            frames[idx]=variant
assert set(frames)==set(range(registry['SLOTS']))
tilesets=dict(sorted(frames.items()))
assert all(len(values)==3*CELL_H and all(len(line)==13*CELL_W for line in values) for values in tilesets.values())

# Choose a compact common palette for COLR/CPAL. Reuse one color layer for all
# equal runs of a glyph instead of attaching hundreds of separate layers.
def rgb(n):
    return (n >> 16,(n >> 8)&255,n & 255)
def distance(a,b):
    return sum((i-j)**2 for i,j in zip(a,b))
hist=Counter(rgb(c) for group in tilesets.values() for line in group for c in line if c)
centers=[(65,22,38),(248,250,255),(247,172,54),(226,75,98),(13,58,131),(255,226,202),(45,195,241)]
best={p:min(distance(p,x) for x in centers) for p in hist}
while len(centers)<176:
    color=max(best,key=lambda p:best[p]*hist[p]**.27)
    centers.append(color)
    best={p:min(previous,distance(p,color)) for p,previous in best.items()}
@lru_cache(None)
def which(p):
    return min(range(len(centers)),key=lambda i: distance(rgb(p),centers[i]))
def codes(row):
    return ''.join(chr(0x100+which(p)) if p else '.' for p in row)
colors={chr(i+256):bytes(col).hex() for i,col in enumerate(centers)}
first=0xE5B0
family='Tohno Zed 6'
filename=dest/'TohnoZed6.ttf'
units=2048
adv=1126
asc,desc=1884,514
paintWidth=1148
paintHeight=2560
top=1755
bleed=20
palette={k:i for i,k in enumerate(colors) if k!='.'}
order=['.notdef']
charMap={}
glyfs={}
metrics={}
layers={}
def solid(pen,x1,y1,x2,y2):
    pen.moveTo((x1,y1)); pen.lineTo((x2,y1)); pen.lineTo((x2,y2));pen.lineTo((x1,y2));pen.closePath()

def glyph(code,actions,thick=0):
    pen=TTGlyphPen(None)
    for y,x,stop in actions:
        x1=round(x*paintWidth/CELL_W)-thick if x else 0
        x2=round(stop*paintWidth/CELL_W)+thick
        y1=top-round(y*paintHeight/CELL_H)+(thick if y else 0)
        y2=top-round((y+1)*paintHeight/CELL_H)-thick
        solid(pen,x1,y1,x2,y2)
    g=pen.glyph()
    if actions:
        g.recalcBounds({})
        metrics[code]=(adv,g.xMin)
    else:
        metrics[code]=(adv,0)
    glyfs[code]=g

def ranges(chars):
    rows=defaultdict(list)
    for y,row in enumerate(chars):
        x=0
        while x<CELL_W:
            color=row[x]; start=x
            while x<CELL_W and row[x]==color:x+=1
            if color!='.': rows[color].append((y,start,x))
    return rows

glyph('.notdef',[])
shared={}
for index, values in enumerate(tilesets.values()):
  pixels=[codes(row) for row in values]
  for r in range(3):
    for c in range(13):
        cp=first+index*39+r*13+c; name='uni%04X'%cp
        tile=tuple(row[c*CELL_W:(c+1)*CELL_W] for row in pixels[r*CELL_H:(r+1)*CELL_H])
        if tile in shared:
            charMap[cp]=shared[tile]
            continue
        order.append(name)
        shared[tile]=name
        charMap[cp]=name
        base=ranges([''.join('X' if ch!='.' else '.' for ch in row) for row in tile])['X']
        glyph(name,base)
        if not base:continue
        # Use a dark underpainting to keep seams out of the glyph interior.
        layers[name]=[]
        for color,runs in [(chr(0x100),base),*ranges(tile).items()]:
            child=f'{name}.c{len(layers[name])}'
            glyph(child,runs,bleed)
            order.append(child)
            layers[name].append((child,palette[color]))
fb=FontBuilder(units,isTTF=True)
fb.setupGlyphOrder(order)
fb.setupCharacterMap(charMap)
fb.setupGlyf(glyfs)
fb.setupHorizontalMetrics(metrics)
fb.setupHorizontalHeader(ascent=1521,descent=-527,lineGap=350)
fb.setupNameTable({'familyName':family,'styleName':'Regular','uniqueFontIdentifier':'TohnoCodex.TohnoZed6.Regular.6.00','fullName':family,'psName':'TohnoZed6-Regular','version':'Version 6.00','manufacturer':'Tohno Codex','description':'Kohaku, Hisui and Akiha. 3042 private glyphs for terminal portraits.'})
fb.setupOS2(sTypoAscender=1521,sTypoDescender=-527,sTypoLineGap=350,usWinAscent=asc,usWinDescent=desc,fsSelection=64,fsType=0,usWeightClass=400,xAvgCharWidth=adv,sxHeight=980,sCapHeight=1310)
fb.setupPost(isFixedPitch=1)
fb.setupMaxp()
font=fb.font
font['head'].fontRevision=6.00
# Deterministic timestamp, in seconds since the OpenType 1904 epoch.
font['head'].created = font['head'].modified = 3881088000
font.recalcTimestamp=False
font['CPAL']=buildCPAL([[tuple(b/255 for b in bytes.fromhex(s+'ff' if len(s)==6 else s)) for s in colors.values()]])
font['COLR']=buildCOLR(layers,version=0,glyphMap=font.getReverseGlyphMap())
font.save(filename)
with TTFont(filename,checkChecksums=2) as loaded:
    assert set(loaded.getBestCmap())==set(range(first,first+39*len(tilesets)))
    assert loaded['COLR'].version==0
    print('Built',filename.name,filename.stat().st_size,'bytes, tiles:',len(charMap),'visible layers:',len(layers))
# Supply only the movable poses to the companion renderer, using the font's palette.
if '--export' in sys.argv:
    out={'palette':centers,'characters':{}}
    for pose in registry['ANIMATED']:
        data=[]
        for slot in registry['STRIPS'][pose]:
            signal=bytes(which(c)+1 if c else 0 for row in frames[slot] for c in row)
            data.append(base64.b64encode(signal).decode('ascii'))
        out['characters'][str(pose)]=data
    (dest/'animation_tiles.json').write_text(json.dumps(out,separators=(',',':')),encoding='ascii')
