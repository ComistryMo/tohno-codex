"""Hisui's two portrait rigs. Each drawing uses local glyph-grid coordinates.

The five returned key poses are half lid, shut, side glance, subtle reaction,
and a character-specific accent. The caller owns the timing and the open pose.
"""

_INK = {
    # Lids and soft edges.
    '#': 0x492034, 'v': 0x723043, 's': 0x9F5862, 'a': 0xCF8981,
    '-': 0xE6AA99, 't': 0xF5C2AE, 'f': 0xFDE4D1, 'e': 0xFFDAC6,
    # Scarlet blush, rose hatching, warm lip and dewdrop.
    'b': 0xFDA9A7, 'u': 0xFDC7BD, 'r': 0xED516B, 'o': 0xBF3B52,
    'm': 0xFF8D94, 'c': 0xF87A82, 'j': 0xFFBBC2, 'x': 0xFFCABC,
    'y': 0xFFE2D4, 'z': 0xCB686B, '*': 0xFFF2EA,
    # Fringe rim, shadows, ribbon folds, collar and apron.
    'H': 0xC43853, 'D': 0x9B3048, 'V': 0x73213B, 'L': 0xE95164,
    'R': 0xAA0927, 'B': 0x70091E, 'F': 0xCD2538, 'A': 0xE1D3DF,
    'K': 0x4B363E,
}


def _paint(face, x, y, *rows):
    """Spaces preserve the original bangs, lashes or cheek pixels."""
    for dy, row in enumerate(rows):
        for dx, code in enumerate(row):
            if code != ' ':
                face[y+dy][x+dx] = _INK[code]


def _half(face, shy):
    # Only draw the moving upper lid. The lower iris, tear line and the
    # catchlights stay in exactly the same cells until the lid covers them.
    if shy:
        _paint(face, 51, 33,
               ' t--ttt ',
               'veeee-et',
               ' v#####v',
               '      sv')
        _paint(face, 65, 31,
               '   a---- ',
               '  tttttte',
               ' eeeeefe#',
               ' v######v')
    else:
        _paint(face, 52, 32,
               '  -tttte ',
               ' etttttte',
               '#ve--tttf',
               ' v######v')
        _paint(face, 69, 32,
               ' etttt-  ',
               'etttttte ',
               'fttt--ev#',
               'v######v ')


def _shut(face, shy):
    if shy:
        _paint(face, 51, 33,
               ' --ttte ',
               ' ettttte',
               ' et---te',
               ' vfffffe',
               '  #####v',
               '  xbaabx')
        _paint(face, 65, 31,
               '   a---- ',
               '  etttte ',
               ' etttttte',
               ' e-----te',
               ' feeeefv ',
               ' v#####b ',
               '  baabbb ')
    else:
        _paint(face, 52, 32,
               '  ----te ',
               ' etttttte',
               ' feeeeeef',
               ' t---tttf',
               'v##fffffv',
               '  #####va',
               '  fft--tf')
        _paint(face, 69, 32,
               ' et----  ',
               'etttttte ',
               'feeeeeef ',
               'fttt---t ',
               'vfffff##v',
               'av#####  ',
               'ft--tff  ')


def _glance(face, shy):
    # Move the pupil, teal iris, lower rim and its tiny reflections as one
    # rigid detail. The cut of each eye and the hair across it stay fixed.
    # The last value of each row is the sclera sample for the vacated cell.
    if shy:
        # In the bashful pose she briefly steals a glance back.
        windows = [
            (34, 53, 55, 56), (35, 53, 55, 56), (36, 53, 55, 56),
            (37, 53, 55, 56), (38, 54, 55, 56),
            (33, 67, 69, 70), (34, 66, 69, 70), (35, 66, 69, 70),
            (36, 66, 69, 70), (37, 67, 69, 70),
        ]
        step = 2
    else:
        windows = [(y, 55, 58, 59) for y in range(33,39)]
        windows += [(y, 71, 74, 75) for y in range(33,39)]
        step = -1
    for y, lo, hi, paper in windows:
        band = face[y]
        iris = band[lo:hi+1]
        band[lo:hi+1] = [band[paper]] * len(iris)
        band[lo+step:hi+step+1] = iris
    if shy:
        # The upper lash casts a faint shadow on the newly exposed corner.
        face[33][67:69] = face[32][68:70]
        face[34][66] = face[32][69]
        face[34][53] = face[33][57]

    # The flyaways are separate from the blunt cut of her bob.
    if shy:
        _paint(face, 85, 40, ' DV', ' HD', ' DV', ' V ', 'V  ')
    else:
        _paint(face, 42, 39,
               '  H', ' D ', ' V ', 'H  ', 'D  ', 'D  ', 'V  ', ' V ', '  V')
        _paint(face, 45, 43, ' H', ' D', 'H ', 'D ', 'V ', ' V')


def _ribbon(face, shy, raised):
    # Highlights trace the fabric folds. The shy figure catches the knot
    # under her fingertips, leaving only the right loop free to move.
    if shy:
        if raised:
            _paint(face, 68, 53,
                   '   BB   ', ' BRRRRB ', 'BRRFFRRB', 'RBBRRRRB',
                   '   BBRRB', '     BBK', '    KKA ')
            _paint(face, 65, 55, 'RF', ' R', ' B', 'B ')
            _paint(face, 70, 60, ' RRB  ', ' FRRB ', '  RRRB', '  BRRR')
        else:
            _paint(face, 68, 54, '    BB ', ' BRRFRB', 'RBBRRRR', '   BBRB')
            _paint(face, 65, 56, ' F', ' R')
    else:
        _paint(face, 60, 56, ' BB ', 'FRRR', '  BB')
        _paint(face, 64, 56, ' FR', ' RB')
        _paint(face, 67, 56, ' BB ', 'RRRF', 'BB  ')
        if raised:
            _paint(face, 53, 55,
                   '  BBRR', ' BRFRR', 'BRRBRR', 'BRRRRB', 'ABRRB ', ' AKK  ')
            _paint(face, 71, 55,
                   'RRBB  ', 'RRFRB ', 'RRBRRB', 'BRRRRB', ' BRRBA', '  KKA ')


def _heat(face, strong):
    # A rose wash grows over the bridge of the nose. Only touch the blush
    # band, preserving its original shadow and the fingers on her ribbon.
    strength = 0.38 if strong else 0.21
    for y in range(38, 44):
        for x in range(54, 72):
            if x < 58 and y == 38:
                continue
            color = face[y][x]
            red, green, blue = (color >> 16, (color >> 8) & 255, color & 255)
            if red < 220:
                continue
            weight = strength * (1 - abs(y - 40) / 4)
            green = round(green * (1-weight) + 45*weight)
            blue = round(blue * (1-weight) + 82*weight)
            face[y][x] = (red << 16) | (green << 8) | blue
    for x in (56, 59, 66, 69):
        _paint(face, x-1, 39, ' r', 'r ')
    if strong:
        for x in (57, 60, 65, 68):
            _paint(face, x-1, 40, ' r', 'r ')


def _reaction(face, shy):
    _ribbon(face, shy, False)
    if shy:
        _heat(face, False)
        _paint(face, 62, 44, 'ueeeu', 'aooos', 'yxyyy')
        _paint(face, 71, 41, 'j', '*', 'z')
        _paint(face, 83, 41, '   H', '   D', '  DV', '  H ', '  D ', ' V  ')
    else:
        # A short, quiet reply.
        _paint(face, 63, 44, ' ass ', 'sovos', ' cmc ', '  t  ')


def _accent(face, shy):
    _ribbon(face, shy, True)
    if shy:
        _shut(face, True)
        _heat(face, True)
        _paint(face, 52, 35, 'v#fffff', ' s####v', 'bvvaabb', ' bbbbbb')
        _paint(face, 66, 34, ' ffff#v ', 'v####sy ', 'bbaavvb ', 'mbbmbmb ')
        _paint(face, 61, 44, ' assa ', 'smccms', 'ytooty')
        _paint(face, 70, 40, ' j', 'yy', '*y', ' z')
        _paint(face, 84, 40,
               '  HD', '   H', '   D', '   D', '  HV', '  D ', ' V  ', 'V   ')
        _paint(face, 81, 43, '  H', '  L', '  H', ' H ', ' H ', 'D  ', 'V  ')
        _paint(face, 43, 40,
               ' D ', ' H ', 'H  ', 'D  ', 'V  ', ' H ', ' D ', '  V')
    else:
        # The slightest softening of the otherwise impassive expression.
        _paint(face, 54, 39, ' xuxu', 'ububu')
        _paint(face, 71, 39, ' xuxu', 'ububu')
        _paint(face, 62, 44, 'tffff-', ' assa ')


def make(base):
    frames = {}
    for slot in (18, 19):
        frames[slot] = []
        for action in (_half, _shut, _glance, _reaction, _accent):
            face = [row[:] for row in base[slot]]
            action(face, slot == 19)
            frames[slot].append(face)
    return frames
