"""Key drawings for Akiha's sidelong pout and her answering smile.

The silhouettes, ribbons and eye angles are specific to the two portraits.
All coordinates refer to the unscaled 13 x 3 glyph canvas.
"""

_COLORS = {
    '#': 0x221620, 'i': 0x372834, 'l': 0x5C4245, 'o': 0x906665,
    's': 0xBD8A7E, 't': 0xD8AB9A, 'e': 0xF7D3C0, 'f': 0xFDE5D4,
    'p': 0xFACCC0, 'r': 0xFBA89F, 'b': 0xED887F, 'w': 0xFAF6F8,
    'x': 0xAFABBC, 'h': 0x534658, 'g': 0x786A8D, 'G': 0x9286A6,
    'k': 0x362D39, 'K': 0x27202C, 'v': 0x5F536D, 'd': 0x453C4B,
    'm': 0x7E3343, 'a': 0xBB525A, 'c': 0xF57175, '*': 0xFFB99E,
    'n': 0x0A3073, 'u': 0x00BFEA, 'U': 0x7AF8FE, 'W': 0xFFFFFF,
}


def _draw(face, x, y, *rows):
    for dy, row in enumerate(rows):
        for dx, value in enumerate(row):
            if value != ' ':
                face[y+dy][x+dx] = _COLORS[value]


def _lids(face, soft, shut):
    # Follow the head's tilt, keeping the roots of the fringe above the
    # inner corners of both eyes. The visible part of the iris stays still.
    if not soft:
        _draw(face, 55, 31,
              'hotddetk',
              ' lotetttti',
              ' steeeeeft')
        _draw(face, 72, 34, ' teettdi', ' eetett')
        if shut:
            _draw(face, 56, 34,
                  'i#oeettet',
                  ' t#####il',
                  ' ffttttff')
            _draw(face, 72, 36,
                  'feetl#i',
                  'i###ot',
                  'ftttff')
        else:
            _draw(face, 56, 33, 'i######il', '   n    o')
            _draw(face, 72, 35, 'li####i', 'i')
    else:
        _draw(face, 69, 29,
              '   etttsd',
              ' tetette',
              'oteteeet')
        _draw(face, 53, 34,
              ' lottthe',
              'steeetet')
        if shut:
            _draw(face, 69, 32,
                  ' teeeet',
                  'feeeeoi#',
                  'o####ite',
                  'fttttfe')
            _draw(face, 53, 36,
                  'iteeeeet',
                  'sioeeeet',
                  '  i####l',
                  '   ttttf')
        else:
            _draw(face, 69, 32, 'oi#####i', 'l')
            _draw(face, 53, 36, 'i######i', '      n')


def _look(face, soft):
    # Paint the sclera exposed by each saccade, including the edge shadow.
    # The two visible iris widths differ because of the foreshortening.
    if soft:
        for y in range(34, 39):
            row = face[y]
            start = 56 if y < 37 else 57
            stop = 60 if y < 36 else 61
            row[start-1:stop-1] = row[start:stop]
            row[stop-1] = _COLORS['ixtwf'[y-34]]
        for y in range(30, 36):
            row = face[y]
            row[70:74] = row[71:75]
            row[74] = _COLORS['ixxwwf'[y-30]]
    else:
        for y in range(32, 37):
            row = face[y]
            row[59:64] = row[58:63]
            row[58] = _COLORS['xxwwf'[y-32]]
        for y in range(34, 39):
            row = face[y]
            row[74:78] = row[73:77]
            row[73] = _COLORS['ixwwf'[y-34]]
        _draw(face, 60, 34, 'w')
        _draw(face, 74, 36, 'w')


def _pout(face, peak):
    # Her brows narrow under the parted bangs. The left cheek picks up
    # warmth, and the lip pulls into one slightly raised corner.
    _draw(face, 63, 29, ' ost', '  lo')
    _draw(face, 73, 31, '  sl', ' lo')
    _draw(face, 65, 44, ' toost')
    _draw(face, 58, 38, ' ppp', 'ppppp')
    _draw(face, 72, 39, ' ppp', 'pppp')
    if peak:
        _look(face, False)
        _draw(face, 56, 31, 'i####ii', '      i#l')
        _draw(face, 73, 34, ' i#####')
        _draw(face, 65, 44, ' soooos', ' otfffe')
        _draw(face, 57, 38, 'eprprp', 'prprpp', 'eppp')
        _draw(face, 72, 39, 'prprp', 'rprp')
        _draw(face, 66, 35, ' k', 'kh', 'h')
        _draw(face, 56, 39, 'k', 'k', 'd', 'h')
        _draw(face, 65, 20, 'ggv', '  h')
        _draw(face, 70, 21, 'vg')
        _draw(face, 59, 19, 'vgG')
        _draw(face, 77, 21, 'vd')


def _smile(face, peak):
    # A finger lifts towards the bow and the lower lip opens a beat later.
    # A short second glint in each eye keeps the blue clear at terminal size.
    _draw(face, 56, 36, 'w')
    _draw(face, 71, 33, 'W')
    _draw(face, 65, 42, 's  so', ' oost')
    _draw(face, 58, 40, 'rprp')
    _draw(face, 72, 37, 'rprp')
    _draw(face, 60, 56, '  etts', ' etets')
    if peak:
        _draw(face, 64, 42, ' ommmmmt', '  maacm', '  sccct', '   p*t')
        _draw(face, 57, 40, 'prprp', 'rprpp')
        _draw(face, 71, 37, 'prprp', 'rprpp')
        _draw(face, 59, 55,
              '   sso',
              '  effes',
              ' teeteo',
              'pfotss#',
              'esfept')
        _draw(face, 56, 35, 'n', 'W')
        _draw(face, 59, 37, 'U')
        _draw(face, 73, 34, 'Uu')
        _draw(face, 54, 23, 'vgG')
        _draw(face, 65, 18, 'gGg')
        _draw(face, 70, 17, 'vG')
        _draw(face, 61, 33, 'k', 'h', 's')


def make(base):
    """Return half-lid, shut, sidelong, anticipation, and accent grids."""
    result = {}
    for slot, reaction in ((20, _pout), (21, _smile)):
        soft = slot == 21
        frames = [[row[:] for row in base[slot]] for _ in range(5)]
        _lids(frames[0], soft, False)
        _lids(frames[1], soft, True)
        _look(frames[2], soft)
        reaction(frames[3], False)
        reaction(frames[4], True)
        result[slot] = frames
    return result
