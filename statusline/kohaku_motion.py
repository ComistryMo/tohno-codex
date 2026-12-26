"""Keyframe selection for the terminal. The display host owns the refresh rate."""
FIRST = 0xE5B0
CELLS = 39
ANIMATED = tuple(range(9)) + (18, 19, 20, 21)
# Each strip is [idle pose, half-lid, opposite eye position, glance, cue, gesture].
# Existing slots 0..21 are unchanged. A client can still use the original artwork.
STRIPS = {p: (p, 22+4*p, 9+p, 23+4*p, 24+4*p, 25+4*p) for p in range(9)}
STRIPS.update({18:(18,58,59,60,61,62), 19:(19,63,64,65,66,67),
               20:(20,68,69,70,71,72), 21:(21,73,74,75,76,77)})
SLOTS = 78


class Animator:
    """One independent motion clock per conversation. No catch-up or background polling."""
    def __init__(self):
        self.pose = self.started = None

    def sample(self, pose, now):
        if pose not in STRIPS:
            self.pose = self.started = None
            return pose, 0
        if self.pose != pose or self.started is None or now < self.started:
            self.pose, self.started = pose, now
        elapsed = now - self.started
        t = elapsed % 16
        if pose in (3,6) and elapsed >= 2:
            # The smiling and bashful drawings begin with shut eyes.
            indices = (2,2,3,2,2,4,5,4,0,2,2,3,2,1,0,2)
        elif pose == 4:
            indices = (0,0,1,0,0,4,5,4,2,0,0,3,0,0,1,0)
        elif pose == 20:
            indices = (0,0,3,0,0,4,5,4,2,0,0,3,3,0,1,0)
        elif pose == 21:
            indices = (0,0,4,5,0,3,3,1,2,0,0,4,5,4,0,0)
        elif pose in (18,19):
            # Hisui holds her gaze longer, with one sidelong glance.
            indices = (0,0,3,3,0,4,5,4,2,0,0,0,3,0,1,0)
        else:
            indices = (0,0,3,0,0,4,5,4,2,0,0,3,4,5,1,0)
        phase = indices[int(t)]
        return STRIPS[pose][phase], phase
