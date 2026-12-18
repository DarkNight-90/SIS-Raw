"""SIS Raw: dependency-free local academic portal."""
import json, os, time, secrets, hashlib, hmac, threading
from pathlib import Path
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit, urlencode
from http.cookies import SimpleCookie
from datetime import date

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('SIS_DATA', ROOT / 'data' / 'sis.json'))
LOCK = threading.RLock()
SESSIONS = {}
START = time.monotonic()
METRICS = {'requests': 0, 'errors': 0, 'total_ms': 0.0}

def load_data():
    with DATA.open(encoding='utf-8') as f:
        return json.load(f)

def save_data(data):
    temp = DATA.with_suffix('.tmp')
    with temp.open('w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush(); os.fsync(f.fileno())
    os.replace(temp, DATA)

def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 200000).hex()

def verify_password(user, password):
    return hmac.compare_digest(user['password_hash'], password_hash(password, user['salt']))

def courses_for(d, u):
    role, uid = u['role'], u['id']
    return [c for c in d['courses'] if (role == 'doctor' and c['doctor_id'] == uid) or (role == 'assistant' and uid in c['assistants']) or (role == 'student' and uid in c['students'])]

def students_for(d, u):
    ids = {sid for c in courses_for(d,u) for sid in c['students']}
    return [s for s in d['users'] if s['role']=='student' and s['id'] in ids]

def percent(n, total):
    return f'{100*n/total:.1f}%' if total else 'No data'

def attendance_rate(records):
    return percent(sum(r['status'] in ('Present','Late') for r in records),len(records))

def grade_rate(records):
    return percent(sum(r['score'] for r in records),sum(r['maximum'] for r in records))

def e(value): return escape(str(value), quote=True)
def table(headers, rows):
    return '<div class="tablewrap"><table><thead><tr>'+''.join('<th>'+e(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+(''.join('<tr>'+''.join('<td>'+str(v)+'</td>' for v in row)+'</tr>' for row in rows) or '<tr><td colspan="99">No records available.</td></tr>')+'</tbody></table></div>'
def textrows(rows): return [[e(v) for v in row] for row in rows]
def card(label,value): return f'<article><small>{e(label)}</small><strong>{e(value)}</strong></article>'
def cards(*items): return '<div class="metrics">'+''.join(card(*i) for i in items)+'</div>'
def field(name,label,kind='text',value='',extra=''):
    return f'<label>{e(label)}<input name="{e(name)}" type="{kind}" value="{e(value)}" {extra} required></label>'
def select(name,label,options):
    return f'<label>{e(label)}<select name="{e(name)}" required>'+''.join(f'<option value="{e(v)}">{e(t)}</option>' for v,t in options)+'</select></label>'
def form(action,csrf,body,label='Save'):
    return f'<form method="post" action="/action" class="panel form"><input type="hidden" name="action" value="{e(action)}"><input type="hidden" name="csrf" value="{e(csrf)}">{body}<button>{e(label)}</button></form>'
def hidden(name,value): return f'<input type="hidden" name="{e(name)}" value="{e(value)}">'
NAV={'admin':['Overview','System health','Activity logs'], 'doctor':['Overview','My courses','Students','Assistants','Schedule','Attendance','Gradebook','Tasks','Announcements'], 'assistant':['Overview','My courses','Students','Schedule','Attendance','Gradebook','Tasks','My performance','Announcements'], 'student':['Overview','My courses','Schedule','Attendance','My grades','Announcements','My profile']}

def layout(u,page,body,csrf='',notice=''):
    nav=''.join(f'<a class="{"active" if p==page else ""}" href="/?{urlencode({"page":p})}">{e(p)}</a>' for p in NAV[u['role']])
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(page)} | SIS Raw</title><link rel="stylesheet" href="/style.css"><body><aside><div class="brand">SIS<span> Raw</span><small>STUDENT INFORMATION SYSTEM</small></div><div class="role">{e(u['role'].upper())} PORTAL</div><nav>{nav}</nav><form method="post" action="/logout">{hidden('csrf',csrf)}<button class="logout">Sign out</button></form></aside><main><header><div><small>ACADEMIC MANAGEMENT / {e(u['role'].upper())}</small><h1>{e(page)}</h1></div><div class="identity">{e(u['name'])}<small>{e(u['id'])}</small></div></header>{('<div class="notice">'+e(notice)+'</div>') if notice else ''}{body}<footer>SIS Raw • Introduction to Computer Programming • Local demonstration</footer></main></body></html>'''

def login_page(message=''):
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sign in | SIS Raw</title><link rel="stylesheet" href="/style.css"><body class="login"><section class="loginbrand"><div class="brand">SIS<span> Raw</span><small>STUDENT INFORMATION SYSTEM</small></div><h1>Academic management.<br>Simplified.</h1><p>One portal. Four roles. Connected academic workflows.</p></section><section class="loginform"><h1>Welcome back</h1><p>Sign in with your university account.</p><p class="notice">{e(message)}</p><form method="post" action="/login">{field('id','University ID')}{field('password','Password','password')}<button>Sign in</button></form><small>Local academic demonstration • Use the accounts in README.md</small></section></body></html>'''

def render(d,u,page,csrf,q):
    role,uid=u['role'],u['id']; cs=courses_for(d,u); ids={c['id'] for c in cs}; names={x['id']:x['name'] for x in d['users']}; students=students_for(d,u)
    if role=='admin':
        if page=='Activity logs': return table(['Time','Event'],textrows([(r['time'],r['event']) for r in d['logs'][-50:][::-1]]))
        with LOCK: m=METRICS.copy()
        return cards(('Uptime',f'{int(time.monotonic()-START)} seconds'),('Requests',m['requests']),('Mean response',f'{m["total_ms"]/max(1,m["requests"]):.1f} ms'),('Server errors',m['errors']))+table(['Component','Status'],textrows([('Python application','Running'),('JSON storage',f'Valid • {DATA.stat().st_size:,} bytes'),('Authentication','Available')]))
    grades=[r for r in d['grades'] if r['course_id'] in ids and (role!='student' or (r['student_id']==uid and r['status']=='Published'))]
    att=[r for r in d['attendance'] if r['course_id'] in ids and (role!='student' or r['student_id']==uid)]
    tasks=[r for r in d['tasks'] if r['course_id'] in ids and (role!='assistant' or r['assistant_id']==uid)]
    schedules=[r for r in d['schedule'] if r['course_id'] in ids and (role=='student' or r['owner_id']==uid)]
    courseopts=[(c['id'],c['id']+' — '+c['name']) for c in cs]
    studentopts=[(s['id'],s['id']+' — '+s['name']) for s in students]
    if page=='Overview':
        summary=cards(('My courses',len(cs)),('Attendance',attendance_rate(att)),('Published grade average',grade_rate([r for r in grades if r['status']=='Published'])),('Scheduled classes',len(schedules)))
        if role!='student': summary+=cards(('Students',len(students)),('Open tasks',sum(t['status']!='Completed' for t in tasks)))
        return summary+'<h2>My timetable</h2>'+schedule_table(schedules)+'<h2>Latest announcements</h2>'+announcements(d,ids)
    if page=='My courses': return table(['Code','Course','Credits','Doctor'],textrows([(c['id'],c['name'],c['credits'],names[c['doctor_id']]) for c in cs]))
    if page=='Schedule': return schedule_table(schedules)
    if page=='My profile': return table(['Field','Value'],textrows([('University ID',uid),('Name',u['name']),('Role',role),('Department',u['department'])]))
    if page in ('Students','Assistants'):
        people=students if page=='Students' else [x for x in d['users'] if x['id'] in {a for c in cs for a in c['assistants']}]
        query=q.get('q',[''])[0].lower().strip(); people=[p for p in people if query in p['id'].lower() or query in p['name'].lower()]
        search=f'<form class="search" method="get">{hidden("page",page)}<input name="q" placeholder="Search by ID or name" value="{e(query)}"><button>Search</button></form>'
        rows=[]
        for p in people:
            pid=p['id']; metric=attendance_rate([r for r in att if r['student_id']==pid]) if page=='Students' else performance(tasks,pid)
            rows.append([e(pid),e(p['name']),e(metric),f'<a href="/?{urlencode({"page":page,"q":pid})}">View profile</a>'])
        detail=''
        if len(people)==1:
            p=people[0]; detail='<h2>'+e(p['name'])+'</h2>'
            if page=='Students': detail+=cards(('Attendance',attendance_rate([r for r in att if r['student_id']==p['id']])),('Published grades',grade_rate([r for r in grades if r['student_id']==p['id'] and r['status']=='Published'])))+grade_table([r for r in grades if r['student_id']==p['id']],names)
            else: detail+=cards(('Task completion',performance(tasks,p['id'])),('Assigned tasks',sum(t['assistant_id']==p['id'] for t in tasks)))+task_table([t for t in tasks if t['assistant_id']==p['id']],names)
        return search+table(['ID','Name','Attendance' if page=='Students' else 'Task completion','Profile'],rows)+detail
    if page=='Attendance':
        body=''
        if role!='student':
            body=form('attendance',csrf,select('course_id','Course',courseopts)+select('student_id','Student',studentopts)+field('date','Session date','date',date.today())+select('status','Attendance',[(x,x) for x in ['Present','Absent','Late']]),'Save attendance')
        return cards(('Attendance rate',attendance_rate(att)))+body+table(['Course','Student','Date','Status'],textrows([(r['course_id'],names[r['student_id']],r['date'],r['status']) for r in att]))
    if page in ('Gradebook','My grades'):
        body=''
        if role!='student': body=form('grade',csrf,select('course_id','Course',courseopts)+select('student_id','Student',studentopts)+field('assessment','Assessment name')+field('score','Score','number',extra='min="0" step="0.01"')+field('maximum','Maximum marks','number',100,'min="0.01" step="0.01"'),'Save draft')
        if role!='student':
            for r in grades:
                if (role=='assistant' and r['status']=='Draft') or (role=='doctor' and r['status']=='Submitted'):
                    body+=form('grade_status',csrf,hidden('record_id',r['id'])+f'<span>{e(names[r["student_id"]])} · {e(r["assessment"])}</span>','Submit for review' if role=='assistant' else 'Publish grade')
                elif role=='doctor' and r['status']=='Draft': body+=form('grade_status',csrf,hidden('record_id',r['id'])+f'<span>{e(r["assessment"])} · {e(names[r["student_id"]])}</span>','Publish grade')
        return cards(('Published average',grade_rate([r for r in grades if r['status']=='Published'])))+body+grade_table(grades,names)
    if page=='Tasks':
        body=''
        if role=='doctor': body=form('task',csrf,select('course_id','Course',courseopts)+select('assistant_id','Assistant',[(x,names[x]) for x in sorted({a for c in cs for a in c['assistants']})])+field('title','Task title')+field('due','Due date','date',date.today()),'Assign task')
        for t in tasks:
            action={'Pending':'In progress','In progress':'Submitted'}.get(t['status']) if role=='assistant' else ('Completed' if t['status']=='Submitted' else None)
            if action: body+=form('task_status',csrf,hidden('record_id',t['id'])+hidden('status',action)+f'<span>{e(t["title"])}</span>',action)
            if role=='doctor' and t['status']=='Submitted': body+=form('task_status',csrf,hidden('record_id',t['id'])+hidden('status','In progress')+f'<span>{e(t["title"])}</span>','Request changes')
        return body+task_table(tasks,names)
    if page=='My performance': return cards(('Completion',performance(tasks,uid)),('Assigned tasks',len(tasks)),('Completed',sum(t['status']=='Completed' for t in tasks)))+task_table(tasks,names)
    if page=='Announcements':
        body=form('announcement',csrf,select('course_id','Course',courseopts)+field('title','Title')+field('message','Message'),'Publish announcement') if role=='doctor' else ''
        return body+announcements(d,ids)
    return ''

def schedule_table(rows): return table(['Day','Time','Course','Type','Room'],textrows([(r['day'],r['time'],r['course_id'],r['type'],r['room']) for r in rows]))
def grade_table(rows,names): return table(['Course','Student','Assessment','Score','Status'],textrows([(r['course_id'],names[r['student_id']],r['assessment'],f'{r["score"]}/{r["maximum"]}',r['status']) for r in rows]))
def task_table(rows,names): return table(['Course','Task','Assistant','Due','Status'],textrows([(r['course_id'],r['title'],names[r['assistant_id']],r['due'],r['status']) for r in rows]))
def performance(tasks,uid):
    rows=[t for t in tasks if t['assistant_id']==uid]; return percent(sum(t['status']=='Completed' for t in rows),len(rows))
def announcements(d,ids): return ''.join(f'<section class="panel"><h3>{e(r["title"])}</h3><small>{e(r["course_id"])}</small><p>{e(r["message"])}</p></section>' for r in reversed(d['announcements']) if r['course_id'] in ids) or '<p>No announcements.</p>'

def apply_action(d,u,p):
    role=u['role']; uid=u['id']; action=p.get('action'); cs={c['id']:c for c in courses_for(d,u)}
    if role not in ('doctor','assistant'): raise PermissionError('Access denied')
    def require(condition):
        if not condition: raise PermissionError('Record or action not permitted')
    def get_text(key):
        value=p.get(key,'').strip()
        if not value or len(value)>500: raise ValueError('Invalid '+key)
        return value
    if action in ('attendance','grade','task','announcement'):
        cid=p.get('course_id'); require(cid in cs); course=cs[cid]
    if action in ('attendance','grade'):
        sid=p.get('student_id'); require(sid in course['students'])
    if action=='attendance':
        day=date.fromisoformat(p['date']).isoformat(); status=p.get('status');
        if status not in ('Present','Absent','Late'): raise ValueError('Invalid attendance status')
        row=next((r for r in d['attendance'] if (r['course_id'],r['student_id'],r['date'])==(cid,sid,day)),None)
        if row: row['status']=status
        else: d['attendance'].append(dict(course_id=cid,student_id=sid,date=day,status=status))
        page='Attendance'
    elif action=='grade':
        import math
        score=float(p['score']); maximum=float(p['maximum']); assessment=get_text('assessment')
        if not (math.isfinite(score) and math.isfinite(maximum) and 0<=score<=maximum and maximum>0): raise ValueError('Invalid marks')
        row=next((r for r in d['grades'] if (r['course_id'],r['student_id'],r['assessment'].lower())==(cid,sid,assessment.lower())),None)
        if row:
            require(role=='doctor' or row['status']=='Draft'); row.update(score=score,maximum=maximum,status='Draft')
        else: d['grades'].append(dict(id=secrets.token_hex(6),course_id=cid,student_id=sid,assessment=assessment,score=score,maximum=maximum,status='Draft'))
        page='Gradebook'
    elif action=='grade_status':
        row=next((r for r in d['grades'] if r['id']==p.get('record_id')),None); require(row and row['course_id'] in cs)
        require((role=='assistant' and row['status']=='Draft') or (role=='doctor' and row['status'] in ('Draft','Submitted')))
        row['status']='Published' if role=='doctor' else 'Submitted'; page='Gradebook'
    elif action=='task':
        require(role=='doctor' and p.get('assistant_id') in course['assistants']); due=date.fromisoformat(p['due']).isoformat()
        d['tasks'].append(dict(id=secrets.token_hex(6),course_id=cid,assistant_id=p['assistant_id'],title=get_text('title'),due=due,status='Pending')); page='Tasks'
    elif action=='task_status':
        row=next((r for r in d['tasks'] if r['id']==p.get('record_id')),None); require(row and row['course_id'] in cs); target=p.get('status')
        require((role=='assistant' and row['assistant_id']==uid and (row['status'],target) in [('Pending','In progress'),('In progress','Submitted')]) or (role=='doctor' and row['status']=='Submitted' and target in ('Completed','In progress')))
        row['status']=target; page='Tasks'
    elif action=='announcement':
        require(role=='doctor'); d['announcements'].append(dict(course_id=cid,title=get_text('title'),message=get_text('message'))); page='Announcements'
    else: raise ValueError('Unknown action')
    d['logs'].append({'time':time.strftime('%Y-%m-%d %H:%M:%S'),'event':'Academic operation saved'}); d['logs']=d['logs'][-200:]
    return page

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def respond(self,body,status=200,content_type='text/html; charset=utf-8',headers=()):
        data=body.encode() if isinstance(body,str) else body
        self.send_response(status); self.send_header('Content-Type',content_type); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Security-Policy',"default-src 'self'; form-action 'self'; frame-ancestors 'none'")
        for k,v in headers: self.send_header(k,v)
        self.end_headers(); self.wfile.write(data)
    def redirect(self,path,cookie=None): self.respond('',303,headers=[('Location',path)]+([('Set-Cookie',cookie)] if cookie else []))
    def session(self):
        c=SimpleCookie(); c.load(self.headers.get('Cookie','')); token=c['sid'].value if 'sid' in c else ''
        s=SESSIONS.get(token)
        return token,s if s and s['expires']>time.time() else None
    def do_GET(self): self.run_request(False)
    def do_POST(self): self.run_request(True)
    def run_request(self,post):
        start=time.monotonic()
        try:
            with LOCK:
                METRICS['requests']+=1; self.handle_request(post)
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception:
            with LOCK: METRICS['errors']+=1
            self.respond('<h1>Application error</h1><p>Check local server configuration.</p>',500)
        finally:
            with LOCK: METRICS['total_ms']+=(time.monotonic()-start)*1000
    def handle_request(self,post):
        url=urlsplit(self.path); path=url.path; q=parse_qs(url.query)
        if path=='/style.css' and not post: return self.respond((ROOT/'static/style.css').read_bytes(),content_type='text/css')
        if path not in ('/','/login','/logout','/action'): return self.respond('Not found',404)
        d=load_data(); token,s=self.session(); u=next((x for x in d['users'] if s and x['id']==s['uid']),None)
        p={}
        if post:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<=length<=16384: return self.respond('Invalid request size',400)
            p={k:v[0] for k,v in parse_qs(self.rfile.read(length).decode(),keep_blank_values=True).items()}
        if post and path=='/login':
            user=next((x for x in d['users'] if x['id']==p.get('id','').strip()),None)
            if not user or not verify_password(user,p.get('password','')): return self.respond(login_page('Invalid ID or password.'),401)
            SESSIONS.pop(token,None); token=secrets.token_urlsafe(32); SESSIONS[token]=dict(uid=user['id'],csrf=secrets.token_urlsafe(24),expires=time.time()+28800)
            return self.redirect('/',f'sid={token}; Path=/; HttpOnly; SameSite=Strict')
        if not u: return self.respond(login_page(),401 if post else 200)
        if post:
            if not hmac.compare_digest(p.get('csrf',''),s['csrf']): return self.respond('Invalid form token',403)
            if path=='/logout': SESSIONS.pop(token,None); return self.redirect('/','sid=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict')
            if path!='/action': return self.respond('Not found',404)
            try: page=apply_action(d,u,p); save_data(d)
            except PermissionError: return self.respond(layout(u,'Overview','<p>Access denied.</p>',s['csrf']),403)
            except (ValueError,KeyError): return self.respond(layout(u,'Overview','<p>Invalid input. Return to the form and check your values.</p>',s['csrf']),400)
            return self.redirect('/?'+urlencode({'page':page,'saved':'1'}))
        page=q.get('page',['Overview'])[0]
        if page not in NAV[u['role']]: return self.respond(layout(u,'Overview','<p>Access denied.</p>',s['csrf']),403)
        return self.respond(layout(u,page,render(d,u,page,s['csrf'],q),s['csrf'],'Changes saved successfully.' if q.get('saved')==['1'] else ''))

if __name__=='__main__':
    if not DATA.exists():
        from seed_data import seed
        save_data(seed())
    port=int(os.environ.get('PORT','8080'))
    print(f'SIS Raw running at http://127.0.0.1:{port}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
