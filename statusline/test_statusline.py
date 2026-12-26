"""Offline tests for the Codex statusline provider. No account or network needed."""
import datetime as dt
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from unittest.mock import patch

script=Path(__file__).resolve().with_name("statusline.py")
M=runpy.run_path(str(script))
def flat(e):
    if not e or isinstance(e,str): return e or ""
    join = "\n" if e["type"]=="col" else " "*e.get("props",{}).get("gap",0)
    return join.join(flat(k) for k in e.get("children", []))
def dimensions(e, depth=0):
    if not e:return 0,0,0
    if isinstance(e,str):return 1,depth,len(e.encode())
    a,b,c=1,depth,0
    for k in e.get("children",[]):
        n,h,s=dimensions(k,depth+1)
        a+=n;b=max(b,h);c+=s
    return a,b,c

def sample():
    return {"thread":{"id":"example","agent":{"state":"thinking"},"name":"实验进度","model":{"display_name":"Codex Demo","reasoning_level":"max","service_tier":"fast"},"workspace":{"cwd":"/workspace/example"},"usage":{"context":{"used_percentage":40,"context_window_size":258000},"total":{"total_input_tokens":45000,"output_tokens":8000,"cache_read_input_tokens":12000}},"task_progress":{"completed":3,"total":5}}, "account":{"rate_limits":[{"limit_id":"codex","primary_limit":{"window_minutes":10080,"used_percent":20,"resets_at":1000000+302400}}]}}

class StatuslineTests(unittest.TestCase):
    def setUp(self): M["MEMORY"].clear()
    def test_weekly_primary(self):
        s=sample()
        tree=M["build"](s,1000000)
        text=flat(tree)
        for part in ["Codex Demo max fast","思考中","已完成 3/5","40% / 258K","80% 3天12小时后重置","45K","8K","53K","41K","实验进度","/workspace/example"]:
            self.assertIn(part,text)
        self.assertNotIn("5h",text)
        self.assertNotIn("Git",text)
    def test_dual_or_short_only(self):
        s=sample()
        l=s["account"]["rate_limits"][0]
        l["secondary_limit"]=l["primary_limit"]
        l["primary_limit"]={"window_minutes":300,"used_percent":3}
        self.assertIn("80%",flat(M["render"](s)))
        self.assertIn("97%",flat(M["render"](s)))
        del l["secondary_limit"]
        text=flat(M["render"](s))
        self.assertIn("5h剩余",text)
        self.assertIn("97%",text)
        self.assertNotIn("周剩余",text)
        self.assertNotIn("周额度",text)
    def test_dual_timers_do_not_pollute_forecast(self):
        now=1000000
        short=dict(window_minutes=300, used_percent=97, resets_at=now+3660)
        week=dict(window_minutes=10080, used_percent=29, resets_at=now+302400)
        calls=[]
        counter=M["meter"]("example")
        counter.quota.estimate=lambda w,t:calls.append((w,t))
        for a,b in [(short,week),(week,short),(None,short),(short,None)]:
            s=sample()
            s["account"]["rate_limits"]=[dict(limit_id="other",primary_limit=dict(short,used_percent=88)),
                dict(limit_id="codex",primary_limit=a,secondary_limit=b)]
            v=M["build"](s,now,True,M["ACTIVITY_URI"])
            out=flat(v["children"][1]["children"][1])
            self.assertIn("5h剩余",out)
            self.assertIn("3%",out)
            self.assertNotIn("12%",out)
            self.assertNotIn("周额度见底",flat(v))
            if week in (a,b):
                self.assertIn("71%",out)
                self.assertIn("重置 5h 1时01分 · 周 3天12时",out)
                self.assertLess(out.index("71%"),out.index("重置"))
            else:
                self.assertIn("1小时1分钟后重置",out)
                self.assertNotIn("周额度",flat(v))
        self.assertEqual(calls,[(week,now),(week,now)])

    def test_fractional_and_missing_limits(self):
        sample_data=sample()
        limit=sample_data["account"]["rate_limits"][0]
        short=dict(window_minutes=300,used_percent=0)
        def show(window):
            limit["secondary_limit"]=window
            return flat(M["build"](sample_data,1000000)["children"][1]["children"][1])
        for invalid in (None,{},True,dict(short,disabled=True),dict(short,window_minutes=60),
                        dict(short,used_percent=True),dict(short,used_percent=-1),
                        dict(short,used_percent=float("inf")),dict(short,used_percent=None)):
            text=show(invalid)
            self.assertNotIn("5h",text)
            self.assertIn("周剩余",text)
        for value,expected in [(0,"100%"),(100,"0%"),(101.2,"0%"),(.5,">99%"),(99.8,"<1%")]:
            text=show(dict(short,used_percent=value))
            self.assertIn(expected,text.split("周剩余")[0])
            self.assertNotIn("重置 5h",text)
        self.assertIn("5h 待刷新",show(dict(short,resets_at=999999)))
        self.assertEqual(M["quota_windows"]({"rate_limits":None}),(None,None))

    def test_thresholds_and_expiry(self):
        s=sample()
        for pct,key in ((0,"MINT"),(59,"MINT"),(60,"AMBER"),(85,"RED"),(100,"RED")):
            s["thread"]["usage"]["context"]["used_percentage"]=pct
            text=M["build"](s,1302400)["children"][1]["children"][1]["children"][0]
            self.assertEqual(next(k["props"]["color"] for k in text["children"] if "%" in k["children"][0]),M[key])
        self.assertEqual(M['reset_text'](0),"等待额度刷新")
        self.assertEqual(M['reset_text'](59),"1分钟后重置")
        self.assertEqual(M["clock_text"](3683),"1:01:23")
    def test_bounds(self):
        s=sample()
        s["thread"]["name"]="a\n\t\x1b[31m"+"甲"*500
        tree=M["build"](s,1)
        n,d,sz=dimensions(tree)
        self.assertLessEqual(n,256)
        self.assertLessEqual(d,16)
        self.assertLess(sz,16384)
        self.assertLess(len(json.dumps(tree).encode()),65536)
        self.assertNotIn("\x1b",flat(tree))
        self.assertEqual([len(flat(b)) for b in tree["children"][0]["children"]],[13]*3)
        self.assertIn("上下文 —",flat(M["render"]({})))
    def test_identity_and_static_portrait(self):
        t=sample()
        for hd in (False,True):
            avatar,rows=M["build"](t,1000000,hd)["children"][:2]
            self.assertEqual([len(flat(x)) for x in avatar["children"]],[13]*3)
            self.assertEqual(len(rows["children"]),3)
            self.assertEqual(any(0xE5B0<=ord(ch)<=0xE5D6 for ch in flat(avatar)),hd)
            self.assertTrue(flat(rows["children"][0]).startswith("Traveler"))
            self.assertIn("Codex Demo",flat(rows["children"][0]))
            self.assertNotIn("Subscription",flat(rows["children"][2]))
            self.assertIn("已完成 3/5",flat(rows["children"][2]))
            self.assertIn("思考中",flat(rows["children"][2]))
            self.assertIn("周剩余",flat(rows["children"][1]))
            self.assertLessEqual(dimensions(M["build"](t,1000000,hd))[0],256)
            self.assertEqual(flat(avatar),flat(M["build"]({"thread":{"agent":{"state":"ready"}}},0,hd)["children"][0]))
    def test_static_pose_mapping_and_bounds(self):
        globals_ = M["use_portrait"].__globals__
        with patch.dict(globals_, USE_FONT=True):
            self.check_pose_mapping()

    def check_pose_mapping(self):
        state = sample()
        available = M['respond']('tools/list', {})['tools']
        self.assertEqual(len(available), len(M['RESOURCES']))
        self.assertEqual(len(set(M['RESOURCES'].values())), len(available))
        for uri, target in M['POSES'].items():
            for k in ('working', 'waiting', 'ready'):
                state['thread']['agent']['state'] = k
                params={'uri':uri,'_meta':{'com.openai/codex-statusline-state':state}}
                v=M['respond']('resources/read',params)['contents'][0]
                tree=json.loads(v['text'])
                self.assertEqual(v['uri'],uri)
                avatar=flat(tree['children'][0]).replace('\n','')
                self.assertEqual([ord(i) for i in avatar],list(range(0xe5b0+39*target,0xe5b0+39*(target+1))))
                self.assertLessEqual(dimensions(tree)[0],256)
                self.assertIn('Traveler',flat(tree['children'][1]))
    def test_activity_portrait(self):
        state=sample()
        for status,slot in [('thinking',0),('working',1),('waiting',2),('ready',3),('starting',0)]:
            state['thread']['agent']['state']=status
            tree=M['build'](state,1000000,True,M['ACTIVITY_URI'])
            self.assertEqual(ord(flat(tree['children'][0])[0]),0xe5b0+slot*39)
            self.assertIn('上下文',flat(tree))
            self.assertIn('周剩余',flat(tree))
    def test_both_resources(self):
        reqs=[{"jsonrpc":"2.0","id":n,"method":"resources/read","params":{"uri":m}} for n,m in enumerate([M["URI"],M["TEXT_URI"]])]
        with tempfile.TemporaryDirectory() as d:
            for file in [script, *script.parent.glob("kohaku_*.py")]:
                shutil.copyfile(file, Path(d)/file.name)
            (Path(d)/"settings.json").write_text('{"portrait":"font"}',encoding="utf-8")
            r=subprocess.run([sys.executable,"-I","-B","-u","-X","utf8",str(Path(d)/script.name)],
                input=b"".join((json.dumps(q)+"\n").encode() for q in reqs),check=True,capture_output=True,timeout=5,
                env=dict(os.environ,CODEX_HOME=d))
        content=[json.loads(s)["result"]["contents"][0] for s in r.stdout.splitlines()]
        self.assertEqual([c["uri"] for c in content],[M["URI"],M["TEXT_URI"]])
        self.assertIn(chr(0xE5B0),content[0]["text"])
        self.assertNotIn(chr(0xE5B0),content[1]["text"])
        self.assertIn("◕",content[1]["text"])
    def test_font_requires_explicit_opt_in(self):
        g=M["use_portrait"].__globals__
        for enabled in (True,False):
            with patch.dict(g,USE_FONT=enabled):
                for uri in M["RESOURCES"].values():
                    self.assertEqual(M["use_portrait"](uri), enabled and uri!=M["TEXT_URI"])

    def test_auto_fallback_switches_expressions_without_private_characters(self):
        g=M["use_portrait"].__globals__
        with patch.dict(g, USE_FONT=False):
            rendered=set()
            for uri in M["RESOURCES"].values():
                for state in ("ready","thinking","working","waiting","starting"):
                    meta={"com.openai/codex-statusline-state":{"thread":{"agent":{"state":state}}}}
                    tree=json.loads(M["respond"]("resources/read",{"uri":uri,"_meta":meta})["contents"][0]["text"])
                    icon=flat(tree["children"][0])
                    self.assertFalse(any(0xe000<=ord(c)<=0xf8ff for c in icon))
                    self.assertEqual(list(map(len,icon.splitlines())),[13,13,13])
                    self.assertIn("Traveler", flat(tree["children"][1]))
                    if uri==M["ACTIVITY_URI"]:rendered.add(icon)
            self.assertEqual(len(rendered),4)
    def test_settings_are_bounded_and_resilient(self):
        load = M['load_settings']
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'settings.json'
            defaults = load(path)
            self.assertEqual(defaults['portrait'],'text')
            self.assertEqual(defaults['plan'],'')
            for invalid in ('[]','', 'not-json', '{"name":"ab"}'+' '*9000):
                path.write_text(invalid,encoding='utf8')
                self.assertEqual(load(path),defaults)
            path.write_text(json.dumps(dict(name="🌕"+'一'*100,plan="\x1b\r\tFree",
                portrait='other',focus=0,focus_minutes=False,break_minutes=0,
                read_sessions=False)),encoding='utf-8-sig')
            clean = load(path)
            self.assertEqual(len(clean['name']),20)
            self.assertEqual(clean['plan'],'Free')
            self.assertTrue(clean['focus'])
            self.assertFalse(clean['read_sessions'])
            self.assertEqual(clean['portrait'],'text')
            self.assertEqual((clean['focus_minutes'],clean['break_minutes']),(25,5))

    def test_session_opt_out(self):
        counter=M['Counter']()
        def unexpected(*args):
            self.fail("tried to read the session despite opt-out")
        counter.read=unexpected
        with patch.dict(M["SETTINGS"],read_sessions=False):
            self.assertEqual(counter.measure("thread",10,"working",24)[0],0)
            self.assertEqual(counter.measure("thread",12,"working",30)[0],2)

    def test_personal_settings(self):
        g=M["build"].__globals__
        with patch.dict(g, NAME="Aki", PLAN_LABEL="Subscription"):
            tree=M['build'](sample(),1000000,False,"ui://kohaku-statusline/hisui")
            first=flat(tree["children"][1]["children"][0])
            self.assertTrue(first.startswith("Aki · Subscription"))
            self.assertIn("Aki少爷",first)
        first=flat(M['build'](sample(),1000000)["children"][1]["children"][0])
        self.assertTrue(first.startswith("Traveler  │"),first)

    def test_timing_and_compaction(self):
        s=M["Counter"]()
        def add(sec,t,**fields):
            stamp=dt.datetime.fromtimestamp(1000+sec,dt.timezone.utc).isoformat()
            s.event({"timestamp":stamp,"type":"event_msg","payload":dict(type=t,**fields)})
        def count(sec,n): add(sec,"token_count",info={"total_token_usage":{"output_tokens":n}})
        count(0,400);add(1,"task_started")
        add(3,"item_completed",item={"type":"CommandExecution"}, started_at_ms=1002000,completed_at_ms=1003000)
        add(4,"item_completed",item={"type":"Extension"},started_at_ms=1002500,completed_at_ms=1004000)
        count(7,600)
        self.assertAlmostEqual(s.speed,50)
        s.event({"type":"compacted"})
        add(7,"item_completed",item={"type":"ContextCompaction"})
        add(7,"context_compacted")
        self.assertEqual(max(s.compacts),1)
        s.event({"type":"response_item","payload":{"type":"function_call","name":"update_plan","arguments":json.dumps({"plan":[{"status":"completed"},{"status":"in_progress"}]})}})
        self.assertEqual(s.plan,(1,2))
        add(8,"task_complete",duration_ms=7230)
        self.assertAlmostEqual(s.end-s.start,7.23)
        add(11,"task_started")
        self.assertIsNone(s.plan)
        self.assertIsNone(s.speed)
        self.assertEqual(s.baseline,600)
    def test_resume_uses_own_report_until_snapshot_arrives(self):
        t = sample()
        counter = M["meter"](t["thread"]["id"])
        counter.current = True
        counter.read = lambda *args: None
        counter.event({"type":"event_msg","payload":{"type":"token_count","info":{
            "model_context_window":828400,"last_token_usage":{"total_tokens":216100},
            "total_token_usage":{"input_tokens":86000,"cached_input_tokens":76000,
                                 "output_tokens":2000}}}})
        counter.event({"type":"event_msg","payload":{"type":"token_count","info":None}})
        saved = t["thread"]["usage"]
        t["thread"]["usage"] = {"context":{"context_window_size":1000000}}
        resumed = flat(M["build"](t,1000000))
        for part in ("25% / 828.4K","输入 86K","输出 2K","总计 88K","净用 12K"):
            self.assertIn(part,resumed)
        t["thread"]["usage"] = saved
        live = flat(M["build"](t,1000001))
        self.assertIn("40% / 258K",live)
        self.assertIn("45K",live)
        self.assertNotIn("86K",live)
        t["thread"] = {"id":"different","usage":{"context":{"context_window_size":1000000}}}
        other = flat(M["build"](t,1000002))
        self.assertIn("Token —",other)
        self.assertNotIn("828.4K",other)
    def test_context_rounding_matches_cli(self):
        pct = M["used_percentage"]
        self.assertEqual(pct(4000,828400),0)
        self.assertEqual(pct(17000,212000),2)
        self.assertEqual(pct(217000,212000),100)
    def test_tail_and_isolation(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as d:
            g=M["find_rollout"].__globals__
            previous=g["HOME"]
            g["HOME"]=Path(d)
            try:
                tid=str(uuid.UUID(int=(int(time.time()*1000)<<80)+(7<<76)+(2<<62)+14))
                parent=Path(d)/"sessions"/dt.datetime.now().strftime("%Y/%m/%d")
                parent.mkdir(parents=True)
                f=parent/("rollout-local-"+tid+".jsonl")
                f.write_bytes(b'{"type":"compacted"}\n{"type":"comp')
                c=M['meter'](tid)
                c.read(tid,10)
                self.assertFalse(c.current)
                self.assertEqual(max(c.compacts),1)
                with f.open("ab") as stream: stream.write(b'acted"}\n')
                c.read(tid,11)
                c.read(tid,12)
                self.assertTrue(c.current)
                self.assertEqual(max(c.compacts),2)
                self.assertIsNone(M["find_rollout"]("../"+tid))
                self.assertEqual(max(M["meter"]("another").compacts),0)
            finally: g["HOME"]=previous
    def test_stdio_exchange(self):
        s=sample()
        read=lambda state: ("resources/read",{"uri":M["URI"],"_meta":{"com.openai/codex-statusline-state":state}})
        requests=[("initialize",{}),("tools/list",{}),("resources/list",{}),read(s),read({"thread":{"id":"other","agent":{"state":"ready"}}}),("tools/call",{"name":"statusline"}),("resources/read",{"uri":"file:///not-allowed"})]
        data=b"".join((json.dumps(dict(jsonrpc="2.0",method=m,params=p,id=i))+"\n").encode() for i,(m,p) in enumerate(requests))
        proc=subprocess.run([sys.executable,"-B","-I","-u",str(script)],input=data,capture_output=True,timeout=5,check=True)
        responses=[json.loads(x) for x in proc.stdout.splitlines()]
        self.assertFalse(proc.stderr)
        self.assertEqual(len(responses),len(requests))
        entries=responses[1]["result"]["tools"][0]["_meta"]["openai/ui"]["entrypoints"]
        self.assertEqual(entries,[{"type":"statusline","resourceUri":M["URI"]}])
        tree=lambda i: flat(json.loads(responses[i]["result"]["contents"][0]["text"]))
        self.assertIn("已完成 3/5",tree(3))
        self.assertIn("就绪",tree(4))
        self.assertNotIn("3/5",tree(4))
        self.assertNotIn("实验进度",tree(4))
        self.assertEqual(responses[6]["error"]["code"],-32602)
if __name__=="__main__":unittest.main(verbosity=2)
