"""Color-glyph animation keyframes for the four supplied Kohaku poses."""
from copy import deepcopy
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
base=list(json.loads((ROOT/'fontcells.json').read_text(encoding='utf-8')).values())
INK=0x4C172B
SKIN=0xFFE3CB
TAN=0xF5B89D
ROSE=0xFF8293
LIGHT=0xFFB39D
GOLD=0xFFD263
CREAM=0xFFF3BC
BLUE=0x8ED6FF
TINT=0xFFB8B5
HAIR=0xE75068
DARK=0xAD304D

def copy(frame):
    return deepcopy(frame)

def draw(f,x,y,art):
    pal={'+':CREAM,'*':GOLD,'b':BLUE,'p':ROSE,'f':SKIN,'-':0xFFB690,
         '#':INK,'o':0x76312D,'i':0x9C5229,'a':0xEB9027,'y':0xFFCE54,
         'w':0xFFFDF5,'t':0xFE8C90,'r':0xCB4258,'h':0xFFDEE3}
    for j,row in enumerate(art):
        for i,ch in enumerate(row):
            if ch in pal:f[y+j][x+i]=pal[ch]

def patch(f,x,y,lengths,ink=SKIN):
    for j,(dx,n) in enumerate(lengths):
        f[y+j][x+dx:x+dx+n]=[ink]*n

def star(f,x,y):
    draw(f,x,y,['   *   ','   +   ','  *+*  ','*++w++*','  *+*  ','   +   ','   *   '])

def heart(f,x,y):
    draw(f,x,y,[' pp pp ','phppppp','ppppppp',' ppppp ','  ppp  ','   p   '])

def blush(f,x,y):
    patch(f,x,y,[(1,5),(0,7),(1,5)],TINT)
    draw(f,x,y,['  p p p',' p p p '])

def shut_eye(f,target):
    """Draw lids along their original tilted lash lines, clearing just the iris."""
    if target==0:
        patch(f,65,29,[(3,8),(2,10),(1,11),(1,11),(0,12),(0,12),(0,11),(0,11),(1,10),(1,9)])
        draw(f,66,32,['    ----- ','  --      ','    ######','  ###   ##',' ##      '])
    if target==1:
        patch(f,50,26,[(3,4),(2,6),(1,7),(1,8),(2,7),(2,7),(3,6)])
        patch(f,62,22,[(3,5),(1,7),(0,8),(0,8),(0,8),(1,7)])
        draw(f,51,28,['####    ','  ####  ','     ## '])
        draw(f,62,23,['   #####','  ##   #',' ##     '])
    if target==2:
        patch(f,49,33,[(2,6),(1,7),(1,8),(1,8),(2,7),(2,7),(2,7),(3,6),(4,5)])
        patch(f,65,31,[(2,7),(1,10),(0,11),(0,11),(0,10),(0,10),(0,10),(1,9),(2,8)])
        draw(f,50,36,['-      -','##    ##',' ###### '])
        draw(f,65,34,['         #',' ##    ###','  ######  '])
    return f

def no_drop():
    f=copy(base[2])
    for x,y in enumerate([18,16,14,13,12,12,12,14,15,17,19],start=67):
        for j in range(y,27):
            c=f[j][x]; r,g,b=c>>16,(c>>8)&255,c&255
            if b>r or b>g+48 or (b>g and r<140):
                f[j][x]=HAIR if x<75 else 0xD84660
    for j in range(12,27):
        for i in range(66,81):
            c=f[j][i]
            if (c&255)>((c>>16)&255):f[j][i]=HAIR
    for j in range(13,27):
        x=67+int((j-13)*.53)
        f[j][x]=DARK
        if j<21:f[j][x+1]=0xC43855
    for i in [69,70,73,74]:f[15][i]=0xFA7B85
    return f

def eyes_open(f):
    patch(f,51,31,[(5,4),(2,8),(1,9),(1,9),(0,10),(2,8),(2,8),(3,6)])
    patch(f,65,28,[(4,4),(2,8),(1,10),(1,10),(1,10),(1,10),(1,10),(1,9),(1,8)])
    for x,y in [(52,31),(66,28)]:
        draw(f,x,y,['    #### ',' #####o##','##wo##oi#',' wwiw#oaw',' wwaooayw','  wwaayy ','   wyyi  '])
    return f

def make():
    frames=[copy(f) for f in base]
    # 4: dozing, 5: determined, 6: bashful, 7: proud, 8: puzzled
    sleepy=shut_eye(no_drop(),2)
    patch(sleepy,59,45,[(0,8)]*5)
    draw(sleepy,60,45,['  ## ',' #pp#',' #pt#','  ## '])
    draw(sleepy,94,9,['bbbbbb','    b ','   b  ','  b   ',' b    ','bbbbbb'])
    draw(sleepy,102,4,['bbbb','  b ',' b  ','bbbb'])
    frames.append(sleepy)
    serious=no_drop()
    draw(serious,48,29,['##      ',' ####   ','    ### ','      ##'])
    draw(serious,65,27,['        ##','     #### ','   ###    ',' ##       '])
    patch(serious,59,45,[(0,8)]*5)
    draw(serious,60,45,['  ### ',' ## ##'])
    draw(serious,89,5,['  pp  p ','  p   p ','ppp   pp','        ','ppp   pp','  p   p ','  p   p '])
    frames.append(serious)
    shy=copy(base[3])
    patch(shy,60,37,[(2,7),(0,10),(0,10),(0,10),(0,10),(0,9),(1,8),(3,4)])
    draw(shy,61,39,['#  #  #',' ## ## '])
    blush(shy,53,36);blush(shy,67,34)
    heart(shy,26,15);heart(shy,99,9)
    frames.append(shy)
    proud=copy(base[0])
    star(proud,100,9);star(proud,19,20)
    draw(proud,70,33,[' + ','+w+',' + '])
    frames.append(proud)
    question=no_drop()
    patch(question,58,45,[(1,9)]*5)
    draw(question,60,45,['  ### ',' #ww# ',' #tt# ','  ##  '])
    draw(question,97,8,['  +++++ ',' ++   ++',' ++   ++','     ++ ','    ++  ','   ++   ','   ++   ','        ','   ++   ','   ++   '])
    frames.append(question)
    # 9-11: closed eyes for the initial three portraits. 12: open eyes for joy.
    for index in range(3):
        frames.append(shut_eye(copy(base[index]),index))
    frames.append(eyes_open(copy(base[3])))
    # 13-17: sleepy glance, blink, shy glance, wink & puzzled blink.
    glance=no_drop()
    draw(glance,94,9,['bbbbbb','    b ','   b  ','  b   ',' b    ','bbbbbb'])
    draw(glance,102,4,['bbbb','  b ',' b  ','bbbb'])
    patch(glance,59,45,[(0,8)]*5)
    draw(glance,60,45,['  ## ',' #pp#',' #pt#','  ## '])
    frames.append(glance)
    frames.append(shut_eye(copy(serious),2))
    frames.append(eyes_open(copy(shy)))
    frames.append(shut_eye(copy(proud),0))
    frames.append(shut_eye(copy(question),2))
    assert len(frames)==18 and all(len(f)==66 and all(len(row)==130 for row in f) for f in frames)
    return {f'{i:02d}':f for i,f in enumerate(frames)}

if __name__=='__main__':
    print('Kohaku frames',len(make()))
