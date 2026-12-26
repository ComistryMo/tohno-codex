from datetime import datetime
from pathlib import Path
import runpy, json, unittest
from unittest.mock import patch

T = runpy.run_path(str(Path(__file__).with_name("test_statusline.py")))
M,flat = T['M'],T['flat']

class Layout(unittest.TestCase):
    def setUp(self):
        M['MEMORY'].clear()
        self.s=T["sample"]()
        self.s["thread"]["name"]="很长的会话"*9
        self.s["thread"]["workspace"]["cwd"]="/workspace/"+"训练目录"*30
        self.s["thread"]["usage"]["context"]["used_tokens"]=100000
        c=M['meter']('example')
        c.actions.snapshot=lambda *args:dict(tools=144,commands=123,agents=3,patches=15)
        c.daily.sample=lambda *args:(1370200,"▂▃▄▅▆▇█")
        c.measure=lambda *args:(60000,None,(11,16),18)
        c.rates.sample=lambda *args:(32.5,"▃▇▄▅▆▇▂█")
        c.rates.last=lambda:(35.6,"▃▇▄▅▆▇▂█")
        c.quota.estimate=lambda *args:dict(seconds_left=32455)
    def show(self,mode='focus',hd=True,hour=15,uri=None):
        now=datetime(2026,12,26,hour,30).timestamp()
        self.s['account']['rate_limits'][0]['primary_limit']['resets_at']=int(now+66666)
        clock=dict(phase=mode,duration=1500,left=175,count=7,message='Traveler老师，坐了很久啦，喝杯水吧。')
        with patch.dict(M['FOCUS'],snapshot=lambda t:clock):
            tree=M['build'](self.s,now,hd,uri or M['ACTIVITY_URI'])
        n,d,b=T['dimensions'](tree)
        self.assertLessEqual(n,256)
        self.assertLessEqual(d,16)
        self.assertLessEqual(b,16384)
        self.assertLessEqual(len(json.dumps(tree).encode()),65536)
        avatar,left,space,right=tree['children']
        self.assertEqual(space['type'],'spacer')
        self.assertEqual(len(left['children']),3)
        self.assertEqual(len(right['children']),3)
        return flat(left),flat(right)
    def test_all_modes_bounded(self):
        for hd in (True,False):
            for mode in ['idle','focus','rest']:
                for url in M['RESOURCES'].values():
                    self.show(mode,hd,uri=url)
    def test_both_limits_in_full_layout(self):
        pool=self.s['account']['rate_limits'][0]
        pool['secondary_limit']=dict(window_minutes=300,used_percent=45,resets_at=1798274500)
        for hd in (True,False):
            for url in M['RESOURCES'].values():
                left,_=self.show('focus',hd,uri=url)
                self.assertIn('5h剩余',left)
                self.assertIn('周剩余',left)

    def test_clock_and_actions(self):
        l,r=self.show()
        for word in ['午后','专注 02:55','今日 7 轮','本会话今日净用 1.37M','7日','上下文余 158K','工具 144','新助手 3','补丁 15']:
            self.assertIn(word,r)
        self.assertIn("Traveler",l)
    def test_break_text_daypart(self):
        l,r=self.show('rest',hour=23)
        self.assertIn('深夜',r)
        self.assertIn('休息',r)
        self.assertIn('喝杯水',l)
        self.assertIn('清晨',self.show('focus',hour=7)[1])
        self.assertIn('夜晚',self.show('focus',hour=20)[1])
    def test_no_clock(self):
        with patch.dict(M['FOCUS'],snapshot=lambda t:None):
            tree=M['build'](self.s,1000000,True,M['ACTIVITY_URI'])
        self.assertNotIn('专注',flat(tree['children'][3]))

if __name__=='__main__':unittest.main()
