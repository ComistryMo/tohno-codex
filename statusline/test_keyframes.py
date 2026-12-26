"""Test every keyframe, rotation edge and per-thread clock on synthetic data."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

src=Path(__file__).resolve().parent
suite=runpy.run_path(str(src/"test_statusline.py"))
motion=runpy.run_path(str(src/"kohaku_motion.py"))
build=suite['M']
strips=motion['STRIPS']
flat=suite['flat']


class TestAllPortraits(unittest.TestCase):
    def setUp(self):
        build['MEMORY'].clear()

    def test_complete_and_disjoint(self):
        self.assertEqual(len(strips),13)
        self.assertEqual(set(motion['ANIMATED']),set(strips))
        ids=[slot for frames in strips.values() for slot in frames]
        self.assertEqual(sorted(ids),list(range(78)))
        self.assertLessEqual(motion['FIRST']+len(ids)*39,0xf900)

    def test_six_poses_at_normal_refresh(self):
        for pose,ids in strips.items():
            anim=motion['Animator']()
            seen=set()
            for sec in range(33):
                key,phase=anim.sample(pose,100.+sec)
                self.assertEqual(ids[phase],key)
                self.assertEqual(anim.sample(pose,100.2+sec),(key,phase))
                seen.add(key)
            self.assertEqual(seen,set(ids),pose)

    def test_no_catchup_or_clock_crossing(self):
        anim=motion['Animator']()
        for p in (20,21,3,4,18,19,20):
            self.assertEqual(anim.sample(p,100),(p,0))
            self.assertEqual(anim.sample(p,103 if p==21 else 106),(strips[p][5],5))
            self.assertEqual(anim.sample(p,90005),(strips[p][2],2) if p==3 else (p,0))
            self.assertEqual(anim.sample(p,1),(p,0))

    def test_provider_rows_and_alternate_uris(self):
        targets={**build['POSES'],**{u:i for u,i in zip(
            [k for k in build['GUEST_URIS'] if k!=build['HOUSE_URI']], (18,19,20,21))}}
        self.assertEqual(len(targets),13)
        with patch.dict(build['FOCUS'],snapshot=lambda now: None):
            for uri,num in targets.items():
                seen=set()
                state=suite['sample']()
                state['thread']['id']='case-'+str(num)
                for sec in range(16):
                    tree=build['build'](state,1000000+sec,True,uri)
                    body=tree['children'][0]
                    self.assertEqual([len(flat(x)) for x in body['children']],[13]*3)
                    cells=list(map(ord,''.join(flat(row) for row in body['children'])))
                    self.assertEqual(cells,list(range(cells[0],cells[0]+39)))
                    seen.add((cells[0]-motion['FIRST'])//39)
                self.assertEqual(seen,set(strips[num]))
                textual=set()
                for sec in range(16):
                    face=flat(build['build'](state,1000200+sec,False,uri)['children'][0]).replace('\n','')
                    textual.add(face)
                    self.assertEqual(len(face),39)
                    self.assertFalse(any(0xe000<=ord(c)<=0xf8ff for c in face))

                self.assertEqual(len(textual),6,uri)

    def test_clock_per_thread(self):
        first=build['meter']('sample-a').animator
        second=build['meter']('sample-b').animator
        self.assertEqual(first.sample(20,9),(20,0))
        self.assertEqual(second.sample(21,12),(21,0))
        self.assertEqual(first.sample(20,15),(72,5))
        self.assertEqual(second.sample(21,15),(77,5))


if __name__=='__main__':unittest.main()
