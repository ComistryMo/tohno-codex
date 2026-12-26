"""Offline checks for the three-row dynamic statusline, without reading user sessions."""
from pathlib import Path
import json,runpy,sys,unittest
from unittest.mock import patch
suite=runpy.run_path(str(Path(__file__).with_name('test_statusline.py')))
M=suite["M"]
flat=suite["flat"]
sample=suite["sample"]
dimensions=suite["dimensions"]

class Motion(unittest.TestCase):
    def setUp(self):
        M['MEMORY'].clear()
        self.state=sample()
        self.thread=self.state['thread']
        self.agent=self.thread['agent']
        self.t0=1000000
    def show(self,delta=0,use_font=True,uri=None):
        tree=M["build"](self.state,self.t0+delta,use_font,uri or M["ACTIVITY_URI"])
        avatar,rows=tree['children'][:2]
        n,d,b=dimensions(tree)
        self.assertLessEqual(n,256)
        self.assertLessEqual(d,16)
        self.assertLessEqual(b,16384)
        self.assertLessEqual(len(json.dumps(tree).encode('utf-8')),65536)
        self.assertEqual([len(flat(r)) for r in avatar["children"]],[13]*3)
        self.assertEqual(len(rows["children"]),3)
        self.assertTrue(flat(rows["children"][0]).startswith("Traveler"))
        self.assertIn("琥珀",flat(rows["children"][0]))
        slot=(ord(flat(avatar)[0])-0xe5b0)//39 if use_font else None
        return slot,flat(rows)
    def test_open_blink_reopen(self):
        for i,uri in enumerate(M['POSES']):
            M['MEMORY'].clear()
            frames=[self.show(t,uri=uri)[0] for t in (0,4,8.2,9.2)]
            self.assertEqual(frames,[i,9+i,i,9+i] if i in (3,6) else [i,i,i+9,i])
    def test_no_generated_curve_or_fabricated_quota(self):
        _,text=self.show()
        self.assertNotIn('tok/s',text)
        self.assertIn('缓存命中 26.7%',text)
        self.assertIn("已采 1/3 点",text)
        del self.thread['usage']['total']['cache_read_input_tokens']
        self.assertNotIn('缓存命中',self.show(1)[1])
    def test_forecast_active_speed_and_idle_label(self):
        obj=M['meter']('example')
        obj.quota=M['WeeklyUsage'](None)
        w=self.state['account']['rate_limits'][0]['primary_limit']
        for delta,pct in ((-12000,5),(-7200,10),(-2400,15)):
            obj.quota.estimate(dict(w,used_percent=pct),self.t0+delta)
        self.show()
        for dt,output in [(2,8020),(4,8080),(6,8120)]:
            self.thread['usage']['total']['output_tokens']=output
            _,text=self.show(dt)
        self.assertIn('≈20.0 tok/s',text)
        self.assertRegex(text,r'[▁▂▃▄▅▆▇█]{3}')
        self.assertIn('周额度',text)
        self.assertNotIn('采集中',text)
        self.agent['state']='ready'
        idle=self.show(8)[1]
        self.assertIn('上轮',idle)
        self.assertIn('tok/s',idle)
    def test_alerts_and_late_state(self):
        self.agent['state']='working'
        self.show()
        self.assertEqual(self.show(26)[0],5)
        self.thread['usage']['context']['used_percentage']=91
        self.assertIn('上下文快满',self.show(29)[1])
        self.state['account']['rate_limits'][0]['primary_limit']['used_percent']=97
        self.assertIn('周额度见底',self.show(30)[1])
    def test_safe_when_many_details_and_no_font(self):
        self.thread['name']='月姬'*50
        self.thread['workspace']['cwd']='/workspace/'+'中文'*30
        for state in ('working','ready','waiting','thinking'):
            self.agent['state']=state
            for t in (0,8,44,121):
                self.show(t,False)

if __name__=='__main__': unittest.main(verbosity=2)
