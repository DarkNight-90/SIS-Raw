import unittest, tempfile, threading, urllib.request, urllib.parse, urllib.error, http.cookiejar, re
from pathlib import Path
import app

class SystemTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(); cls.old=app.DATA
        original=app.load_data(); app.DATA=Path(cls.temp.name)/'test.json'; app.save_data(original)
        cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
        cls.url='http://127.0.0.1:'+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); app.DATA=cls.old; cls.temp.cleanup()
    def client(self,uid):
        c=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        html=c.open(self.url+'/login',urllib.parse.urlencode({'id':uid,'password':'Demo1234!'}).encode()).read().decode()
        csrf=re.search(r'name="csrf" value="([^"]+)"',html)[1]; return c,csrf
    def get(self,c,page): return c.open(self.url+'/?'+urllib.parse.urlencode({'page':page})).read().decode()
    def post(self,c,csrf,**p): return c.open(self.url+'/action',urllib.parse.urlencode(dict(p,csrf=csrf)).encode()).read().decode()
    def test_all_pages(self):
        for uid,role in [('ADM-001','admin'),('DOC-001','doctor'),('TA-001','assistant'),('230105001','student')]:
            c,_=self.client(uid)
            for page in app.NAV[role]: self.assertIn('SIS Raw',self.get(c,page))
    def test_permissions(self):
        c,t=self.client('ADM-001')
        with self.assertRaises(urllib.error.HTTPError) as err: self.get(c,'Students')
        self.assertEqual(err.exception.code,403)
        c,t=self.client('TA-001')
        with self.assertRaises(urllib.error.HTTPError) as err: self.post(c,t,action='attendance',course_id='ENG101',student_id='230105031',date='2026-12-18',status='Present')
        self.assertEqual(err.exception.code,403)
        with self.assertRaises(urllib.error.HTTPError) as err: self.post(c,'bad',action='grade')
        self.assertEqual(err.exception.code,403)
    def test_workflow(self):
        doc,dt=self.client('DOC-001'); ta,tt=self.client('TA-001'); student,st=self.client('230105001')
        self.post(doc,dt,action='task',course_id='CET111',assistant_id='TA-001',title='Test task',due='2026-12-25')
        tid=app.load_data()['tasks'][-1]['id']
        for status in ['In progress','Submitted']: self.post(ta,tt,action='task_status',record_id=tid,status=status)
        self.post(doc,dt,action='task_status',record_id=tid,status='Completed')
        self.post(ta,tt,action='grade',course_id='CET111',student_id='230105001',assessment='Test exam',score=18,maximum=20)
        gid=app.load_data()['grades'][-1]['id']; self.assertNotIn('Test exam',self.get(student,'My grades'))
        self.post(ta,tt,action='grade_status',record_id=gid); self.post(doc,dt,action='grade_status',record_id=gid)
        self.assertIn('Test exam',self.get(student,'My grades'))
        self.post(ta,tt,action='attendance',course_id='CET111',student_id='230105001',date='2026-12-18',status='Present')
        self.assertIn('2026-12-18',self.get(student,'Attendance'))
        self.assertEqual(app.load_data()['tasks'][-1]['status'],'Completed')
    def test_metrics(self):
        self.assertEqual(app.percent(1,2),'50.0%'); self.assertEqual(app.percent(0,0),'No data')

if __name__=='__main__': unittest.main()
