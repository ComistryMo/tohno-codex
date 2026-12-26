"""Local motions for the nine Kohaku glyph designs.

make(base)[i] contains the half-lid, glance, anticipation and accent drawings.
The untouched main and alternate drawings remain at base[i] and base[i + 9].
All coordinates are in the font designer's 130 x 66 grid.
"""

from math import hypot


_PALETTE = {
    "f": 0xFFE3CB, "t": 0xF4B397, "z": 0x8ED6FF, "l": 0xE6977B,
    "x": 0x491928, "s": 0x702B36, "o": 0x863D2A, "m": 0xA95039,
    "a": 0xE08624, "g": 0xFFAA34, "y": 0xFFCF53, "h": 0xFFF2AB,
    "w": 0xFFFDFC, "p": 0xFF91A1, "c": 0xFFBDC0, "r": 0xDD4B62,
    "j": 0xF16077, "u": 0xFFEEF5,
    "B": 0x187CBF, "Q": 0x28BDF6, "V": 0x8DDFFF, "W": 0xCEF5FF,
    "+": 0xFFF4B5,
}


def _copy(grid):
    return [row[:] for row in grid]


def _pen(grid, left, top, *rows):
    for j, row in enumerate(rows):
        for i, color in enumerate(row):
            if color != " ":
                grid[top + j][left + i] = _PALETTE[color]


def _half(grid, face):
    """Each upper lash follows the angle of its own eye, behind the bangs."""
    if face == 0:
        _pen(grid, 65, 29,
             "   ffffffft ",
             "  ffffffffft",
             "  fttttfffft",
             " fftfffftttf",
             "  fxxxxxxxxt",
             " xxwoxxxoax ",
             "  wwhxsoagw ",
             "   wwgyyygw ",
             "    wyhygw  ",
             "     lll    ")
    elif face == 1:
        _pen(grid, 51, 26, "  ffff ", " fffft ", "xxxftff",
             " wwxxx ", " woxgx ", "  wygw ")
        _pen(grid, 62, 22, "   ffft ", " fffffft", " ffxxxx ",
             " xxoxag ", " wwwgyw ", "   wgl  ")
    elif face == 2:
        _pen(grid, 49, 33, "  fffff  ", " fftttft ", " xxfftff ",
             " fxxxxxxf", "  woxxxx ", "  wwoggy ", "   wgyyw ", "   fwylf ", "    ffff ")
        _pen(grid, 65, 31, "   ffffff  ", "  fffffffft", " fttttttfft",
             "  fxxxxxxxf", " xxwoxxxox ", "  wwhsaggw ", "   wwgygyw ",
             "    whygw  ", "    fttff  ")
    else:
        _pen(grid, 51, 31, "    fffff ", "  fffffff ", " ffffffft ",
             " xxxxxxxff", "  woxxagff", "  wwgyywf ", "   wlglf  ", "   fffff  ")
        _pen(grid, 65, 28, "   fffff   ", " fffffffff ", " fttttttfft",
             "  fxxxxxxxf", " xxwoxxxox ", "  wwhsaggw ", "  fwwgygyw ", "  ffwgyyf  ")


def _glance(grid, face):
    """Asymmetric catchlights and irises. The outer lashes remain stationary."""
    if face == 0:
        _pen(grid, 66, 30, "  xxxxxxox ", " woxxssooxx", " wwoxxxoowx",
             " wwowxsagww", " wwoxxagyw ", " wwhaagyww ", "  wyyhhgw  ", "   wyyyw   ")
    elif face == 1:
        _pen(grid, 52, 27, "  xxx ", " xsoox", " wowaw", " wwwyw", "  wgw ")
        _pen(grid, 63, 22, "   xxx ", " xssoox", " woxagw", " whagyw", "  wyhw ")
    elif face == 2:
        _pen(grid, 50, 34, " xxooo ", " wsxxow", " wwxxaw", " whxagw",
             "  wogyw", "  wyygw", "   wyl ")
        _pen(grid, 66, 32, "  xxxooo  ", " xsoxsooox", " wwoxooow ",
             " wwoxxagw ", " wwhaggyw ", "  wgyyhw  ", "  fwwgw   ")
    else:
        _pen(grid, 53, 32, "  xxxx  ", " xsooxx ", " woxxaw ", " wwagyw ",
             "  wyyg  ", "  fwlf  ")
        _pen(grid, 66, 29, "    xxx  ", "  xxooox ", " xwowxag ", " wwoxxgy ",
             " wwhagyy ", "  wwwgyw ")


def _heart(grid, x, y, big):
    if big:
        _pen(grid, x - 4, y - 4, " rr   rr ", "rucprpucr", "rpcpppppr",
             "rpppppjpr", " rppppjr ", "  rppjr  ", "   rjr   ", "    r    ")
    else:
        _pen(grid, x - 2, y - 2, "pp pp", "puppp", " ppp ", "  j  ")


def _spark(grid, x, y, big):
    if big:
        _pen(grid, x - 4, y - 4, "    g    ", "    y    ", "   yhy   ",
             "  yhwhy  ", "gyhwwwhyg", "  yhwhy  ", "   yhy   ", "    y    ", "    g    ")
    else:
        _pen(grid, x - 2, y - 2, "  y  ", "  h  ", "yhwhy", "  h  ", "  y  ")


def _cheeks(grid, face, deep):
    centers = ((56,42,71,40), (56,32,67,29), (55,43,70,41), (56,36,72,34))
    x,y,u,v = centers[face]
    for a,b in ((x,y),(u,v)):
        if deep:
            _pen(grid, a-3, b-1, " cpcpcc", "cpcpcpc", "cpcpcc ")
        else:
            _pen(grid, a-2, b-1, " cpcp", "cpcp ")


def _finger(grid, x, y, tip_x, tip_y):
    # A separate tapered capsule for each distal finger. Only the fingers pivot.
    dx,dy = tip_x-x,tip_y-y
    for j in range(tip_y-2,y+3):
        for i in range(x-2,tip_x+3):
            t = max(0,min(1,((j-y)*dy + (i-x)*dx)/(dx*dx+dy*dy)))
            dist = hypot(i-x-t*dx,j-y-t*dy)
            if dist < 1.97-.43*t:
                ink = "s" if dist>1.54-.35*t else ("t" if (i-x)*dy < (j-y)*dx-5 else "f")
                grid[j][i] = _PALETTE[ink]


def _peace(grid, amount):
    for j in range(25,36):
        for i in range(max(83,88-(j-25)//2),98):
            grid[j][i]=0
    _finger(grid,85,35,89-amount,26-amount)
    _finger(grid,87,36,94+amount,30+amount)
    if amount==2:
        _spark(grid,104,24,True)
        _spark(grid,88,17,False)
    else:
        _spark(grid,102,26,False)


def _gesture(grid, pose, large, base):
    k=1 if not large else 2
    if pose==0:
        # Mischievous tongue curls up, with a glint over the V sign.
        _spark(grid,37-k,27-k*2,large)
        if large:
            _spark(grid,25,31,False)
        _pen(grid,66,42-k,"  sss  "," sptps "," spcps "," sppts "," spprs "," sppr  " if large else " spr   ")
        _cheeks(grid,0,large)
    elif pose==1:
        _peace(grid,k)
        _cheeks(grid,1,large)
    elif pose==2:
        # The highlight follows the falling drop, not the movement of the head.
        for y in range(12,27):
            grid[y][66:81]=base[8][y][66:81]
        offset=3 if large else 1
        _pen(grid,72+k,13+offset, "    B    ","   BQ    ","   BQQ   ","  BQQQB  ","  QQQQQ  ",
             " BQQQQQB "," QVWQQQQ ","BQVWQQQQB","BQVWQQQQB","BQQVVQQQB"," BQQQQQB ","  BQQQB  ","   BBB   ")
        _pen(grid,60,45," ffff "," xppx ","  xx  ")
    elif pose==3:
        _heart(grid,26-k,24-k*3,large)
        _heart(grid,103+k,17-k*2,not large)
        _cheeks(grid,3,large)
        if large:
            _pen(grid,60,37,"   sssss "," ssttttts"," stttttts","  tppppr ","  pccpp  ","   ppp   ","    s    ")
    elif pose==4:
        for y in range(4,15):
            grid[y][94:106]=base[2][y][94:106]
        _pen(grid,94+2*k,10-2*k,"zzzzzz","    z ","   z  ","  z   "," z    ","zzzzzz")
        _pen(grid,102+2*k,4-k,"zzzz","  z "," z  ","zzzz")
        if large:
            _pen(grid,59,44,"  sss  "," sttts "," sttts "," spcps ","  ppp  ","   s   ")
        else:
            _pen(grid,59,45,"  sss  "," sttts "," sppps ","  sss  ")
    elif pose==5:
        for y in range(4,13):
            grid[y][88:99]=base[2][y][88:99]
        _pen(grid,89+k,5-k,"  pp   pp ","  rp   rp ","rrrp   rrr","ppp    ppp",
             "          ","ppp    ppp","rrrp   rrr","  rp   rp ","  pp   pp ")
        _cheeks(grid,2,large)
        _pen(grid,59,44,"  sss  "," ss ss "," fpppf ")
        if large:
            _pen(grid,61,41,"  p ","p  p")
    elif pose==6:
        for y in range(9,21):
            grid[y][26:33]=base[3][y][26:33]
            grid[y][99:106]=base[3][y][99:106]
        _heart(grid,29-k,18-k*3,large)
        _heart(grid,102+k,12-k*3,large)
        _cheeks(grid,3,True)
        if large:
            _pen(grid,59,35,"cc    cc","ppccccpp","cccppccc")
    elif pose==7:
        for y in range(9,27):
            grid[y][19:26]=base[0][y][19:26]
            grid[y][100:107]=base[0][y][100:107]
        _spark(grid,23-k,22-k*2,not large)
        _spark(grid,104+k,12+k,large)
        if large:
            _spark(grid,110,26,False)
            _pen(grid,69,32,"  y  ","  h  ","yhwhy","  h  ","  y  ")
        else:
            _pen(grid,70,33," + ","+w+"," + ")
    elif pose==8:
        for y in range(8,18):
            grid[y][97:105]=[0]*8
        _pen(grid,98+k,8-2*k,"  yyyyy "," yhhhhh+"," +    ++","     ++ ",
             "    ++  ","   ++   ","   ++   ","        ","   hh   ","   hh   ")
        if large:
            _pen(grid,59,45,"  xxx  "," xpppx "," xxpxx ","  xxx  ")
            _pen(grid,107,7,"  yy "," yy  ","yy   ","     ","yyy  ")


def make(base):
    """Return 4 independent gesture frames per pose. No input grids are mutated."""
    out={}
    for i,face in enumerate((0,1,2,3,2,2,3,0,2)):
        first,second,mid,full=(_copy(base[i]) for _ in range(4))
        _half(first,face)
        _glance(second,face)
        _gesture(mid,i,False,base)
        _gesture(full,i,True,base)
        out[i]=[first,second,mid,full]
    return out
