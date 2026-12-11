import os, tempfile, threading, unittest, json
from pathlib import Path
from unittest.mock import patch
import studio as s

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.addCleanup(patch.stopall)
        patch.object(s,'DATA',self.root).start(); patch.object(s,'DB',self.root/'test.db').start(); s.init()
        self.pid=s.create('Demo'); self.work=s.work(self.pid)
    def test_workspace_isolation(self):
        other=s.create('Another'); self.assertNotEqual(s.work(other),self.work)
    def test_env_missing_and_preserve(self):
        (self.work/'.env.example').write_text('DATABASE_URL=\nAPI_TOKEN=\n')
        (self.work/'.env').write_text('DATABASE_URL=local-test-db\n')
        self.assertEqual([r['configured'] for r in s.env_status(self.pid)[0]],[False,True])
        s.save_env(self.pid,'API_TOKEN','sample-private-value')
        self.assertTrue(all(r['configured'] for r in s.env_status(self.pid)[0]))
        self.assertNotIn('sample-private-value',json.dumps(s.env_status(self.pid)[0]))
        self.assertIn('DATABASE_URL=local-test-db',(self.work/'.env').read_text())
        with self.assertRaises(ValueError): s.save_env(self.pid,'API_TOKEN','overwrite')
        with self.assertRaises(s.Blocked): s.guard(self.pid,'sample-private-value')
        self.assertIn('.env',s.git(self.work,'check-ignore','.env'))
    def test_env_discover_source(self):
        (self.work/'demo.py').write_text('import os\nos.getenv("SERVICE_TOKEN")')
        self.assertEqual(s.env_status(self.pid)[0],[{'name':'SERVICE_TOKEN','configured':False,'target':'.env'}])
    def test_tracked_env_blocked(self):
        (self.work/'.env.example').write_text('KEY_NAME=\n'); (self.work/'.env').write_text('OTHER=value\n')
        s.git(self.work,'add','.env')
        with self.assertRaises(ValueError): s.save_env(self.pid,'KEY_NAME','demo-value')
    def test_plan_wait_and_approve(self):
        result={'questions':['Which design?'],'sprint_goal':'Demo','backlog':['Home page'],'acceptance':['Page renders']}
        with patch.object(s,'llm',return_value=result): s.plan(self.pid,'Build store',threading.Event())
        self.assertEqual(s.project(self.pid)['status'],'waiting_input')
        with self.assertRaises(ValueError): s.build(self.pid,threading.Event())
    def test_demo_then_incremental(self):
        s.update(self.pid,status='approved',plan='{}')
        outputs=[{'content':'<!doctype html><html><body>Demo</body></html>'},{'content':'body {color: black}'},{'content':'console.log("demo")'}]
        with patch.object(s,'llm',side_effect=outputs): s.build(self.pid,threading.Event())
        self.assertEqual(s.project(self.pid)['sprint'],1)
        s.update(self.pid,status='approved')
        with patch.object(s,'llm',side_effect=[{'files':['style.css']},{'content':'body {color: blue}'}]): s.build(self.pid,threading.Event())
        self.assertEqual(s.project(self.pid)['sprint'],2); self.assertEqual((self.work/'index.html').read_text(),outputs[0]['content']); self.assertEqual((self.work/'style.css').read_text(),'body {color: blue}')
    def test_cancelled_build_no_write(self):
        s.update(self.pid,status='approved'); flag=threading.Event(); flag.set()
        with patch.object(s,'llm',side_effect=[{'content':'<html></html>'},{'content':'body{}'},{'content':'// no-op'}]):
            with self.assertRaises(s.Blocked): s.build(self.pid,flag)
        self.assertFalse((self.work/'index.html').exists())
    def test_budget_blocks_before_network(self):
        with patch.dict(os.environ,{'WEBFORGE_DAILY_TOKENS':'1'}):
            with self.assertRaises(s.Blocked): s.llm(self.pid,'PM','system','request',threading.Event())
    def test_git_commit_and_branch(self):
        for n in s.FILES: (self.work/n).write_text('<html></html>' if n=='index.html' else '/* demo */')
        s.git(self.work,'config','user.name','Test'); s.git(self.work,'config','user.email','test@example.invalid')
        s.git_action(self.pid,'branch'); s.git_action(self.pid,'commit','Initial demo')
        self.assertEqual(s.git(self.work,'log','-1','--format=%s').strip(),'Initial demo')
        with self.assertRaises(ValueError): s.git_action(self.pid,'push')
    def test_unsupported_stack(self):
        (self.work/'package.json').write_text('{}'); s.update(self.pid,status='approved')
        with self.assertRaises(ValueError): s.build(self.pid,threading.Event())
if __name__=='__main__': unittest.main()
