from pathlib import Path
import unittest
from datetime import datetime
from unittest.mock import patch
import runpy
import json

test = runpy.run_path(str(Path(__file__).with_name("test_statusline.py")))
m, flat = test["M"], test["flat"]
cast=m["CAST"]
urls={choice:url for url,choice in m["GUEST_URIS"].items()}

class TestHousehold(unittest.TestCase):
    def setUp(self):
        m["MEMORY"].clear()

    def display(self,mode,count,phase="focus",ag="working",font=True,now=1000000):
        state=test["sample"]()
        state["thread"]["agent"]["state"]=ag
        state["thread"]["name"]="中文测试"*40
        state["thread"]["workspace"]["cwd"]="E:/项目"*40
        focus=dict(phase=phase,count=count,until=now+180,duration=300,left=180,message="雾天散步。")
        with patch.dict(m["FOCUS"],snapshot=lambda t:focus):
            tree=m["build"](state,now,font,urls[mode])
        n,d,b=test['dimensions'](tree)
        self.assertLessEqual(n,256)
        self.assertLessEqual(d,16)
        self.assertLessEqual(b,16384)
        self.assertLessEqual(len(json.dumps(tree).encode()),65536)
        icon,main,space,sidebar=tree["children"]
        self.assertEqual(space["type"],"spacer")
        self.assertEqual([len(flat(row)) for row in icon['children']],[13,13,13])
        self.assertEqual(len(main['children']),3)
        self.assertEqual(len(sidebar['children']),3)
        self.assertIn("Traveler",flat(main))
        return (ord(flat(icon)[0])-0xe5b0)//39 if font else flat(icon),flat(main)
    def test_duty_and_break_stay_together(self):
        for idx in range(9):
            normal,line=self.display('house',idx)
            special,note=self.display('house',idx+1,'rest')
            if idx%3==0:
                self.assertEqual(normal,18)
                self.assertEqual(special,19)
                self.assertIn('Traveler少爷',line)
                self.assertIn('Traveler少爷',note)
            if idx%3==1:
                self.assertEqual(normal,20)
                self.assertEqual(special,21)
                self.assertIn('哥哥',line)
                self.assertIn('哥哥',note)
            if idx%3==2:
                self.assertTrue(normal<18 and special<18)
                self.assertIn('琥珀',line)
                self.assertIn('雾天散步',note)
    def test_names_and_motion_slots(self):
        for mode,number,addr in [('hisui',18,'Traveler少爷'),('blush',19,'Traveler少爷'),('akiha',20,'哥哥'),('soft',21,'哥哥')]:
            for i,state in enumerate(('starting','thinking','working','ready','waiting')):
                found=set()
                for sec in (0,8,37,140):
                    n,text=self.display(mode,i,ag=state,now=1000000+sec)
                    self.assertIn(n,m["Animator"].sample.__globals__['STRIPS'][number])
                    found.add(n)
                    self.assertIn(addr,text)
                    self.assertNotIn('少爷' if addr=='哥哥' else '哥哥',text)
                self.assertGreater(len(found),1)
    def test_fallback(self):
        for mode in urls:
            art,_=self.display(mode,0,font=False)
            self.assertFalse(any(0xe000<=ord(c)<=0xf8ff for c in art))
    def test_house_uses_same_character_for_break(self):
        for n in range(1, 10):
            a, _ = cast["selection"]("house", {"phase":"focus","count":n-1})
            b, _ = cast["selection"]("house", {"phase":"rest","count":n})
            self.assertEqual(a,b)
            self.assertEqual(a,cast["ROTATION"][(n-1)%3])

    def test_rotation_when_focus_disabled(self):
        with patch.dict(m["FOCUS"],snapshot=lambda t:None):
            for hour,minute,role in [(3,0,"翡翠"),(3,29,"翡翠"),(3,30,"秋叶"),(4,0,"琥珀")]:
                t=datetime(2026,1,5,hour,minute).timestamp()
                tree=m["build"](test["sample"](),t,False,m["HOUSE_URI"])
                self.assertIn(role,flat(tree["children"][1]))
                self.assertNotIn("专注",flat(tree["children"][3]))

    def test_reminders_match_selected_user(self):
        for role,title in [("hisui","少爷"),("akiha","哥哥")]:
            text=cast["DIALOGUE"]["reminder"](role,3,12,name="Aki")
            self.assertIn("Aki"+title,text)

if __name__=='__main__':
    unittest.main(verbosity=2)
