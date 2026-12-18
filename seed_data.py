from app import password_hash, save_data
import secrets

def seed():
    users=[]
    def user(uid,name,role):
        salt=secrets.token_hex(16)
        users.append(dict(id=uid,name=name,role=role,department='Computer Science',salt=salt,password_hash=password_hash('Demo1234!',salt)))
    user('ADM-001','System Administrator','admin')
    for i,n in enumerate(['Dr. Nadia Hassan','Dr. Karim Ali'],1): user(f'DOC-{i:03}',n,'doctor')
    for i,n in enumerate(['Mona Adel','Omar Hassan','Sara Ali','Youssef Ahmed'],1): user(f'TA-{i:03}',n,'assistant')
    first=['Ahmed','Mariam','Omar','Salma','Youssef','Nour','Ali','Farah','Mostafa','Hana']; last=['Hassan','Adel','Tarek','Khaled','Ibrahim','Mahmoud']
    for i in range(60): user(f'230105{i+1:03}',first[i%10]+' '+last[i//10],'student')
    courses=[]; schedule=[]; grades=[]; attendance=[]; tasks=[]; announcements=[]
    for i,(cid,name) in enumerate([('CET111','Introduction to Computer Programming'),('MAT101','Mathematics I'),('CET112','Computer Fundamentals'),('ENG101','Technical English'),('CET113','Digital Literacy')]):
        doc='DOC-001' if i<3 else 'DOC-002'; ta=f'TA-{i%4+1:03}'; students=[f'230105{j:03}' for j in range(1,31)] if i<3 else [f'230105{j:03}' for j in range(31,61)]
        courses.append(dict(id=cid,name=name,credits=3,doctor_id=doc,assistants=[ta],students=students))
        for owner,typ,tm in [(doc,'Lecture','09:00'),(ta,'Lab','12:00')]: schedule.append(dict(course_id=cid,owner_id=owner,type=typ,day=['Sunday','Monday','Tuesday','Wednesday','Thursday'][i],time=tm,room=f'A{117+i}'))
        for j,sid in enumerate(students):
            grades.append(dict(id=f'G-{i}-{j}',course_id=cid,student_id=sid,assessment='Quiz 1',score=12+j%9,maximum=20,status='Published'))
            attendance.append(dict(course_id=cid,student_id=sid,date='2026-12-13',status='Absent' if j%8==0 else 'Present'))
        tasks.append(dict(id=f'T-{i}',course_id=cid,assistant_id=ta,title='Review lab submissions',due='2026-12-25',status='Pending'))
        announcements.append(dict(course_id=cid,title='Welcome to '+cid,message='Review the course timetable and prepare for the next session.'))
    return dict(users=users,courses=courses,schedule=schedule,grades=grades,attendance=attendance,tasks=tasks,announcements=announcements,logs=[])

if __name__=='__main__':
    import argparse
    from app import DATA
    parser=argparse.ArgumentParser(); parser.add_argument('--reset',action='store_true'); args=parser.parse_args()
    if DATA.exists() and not args.reset: raise SystemExit('Data exists. Use --reset only to replace all records.')
    save_data(seed()); print('Demo data generated.')
