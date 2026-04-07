from flask import Flask, render_template, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, timedelta
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'swine-farm-secret-2024')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///swine_farm.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ─── MODELS ───────────────────────────────────────────────────────────────────

class Medicine(db.Model):
    __tablename__ = 'medicine'
    id               = db.Column(db.Integer, primary_key=True)
    name             = db.Column(db.String(100), nullable=False)
    diagnose         = db.Column(db.String(200))
    dose_ml_kg       = db.Column(db.Float)
    treatment_period = db.Column(db.String(100))
    days_to_sl       = db.Column(db.Integer)

class User(db.Model):
    __tablename__ = 'user'
    id       = db.Column(db.Integer, primary_key=True)
    name     = db.Column(db.String(100), nullable=False)
    password = db.Column(db.String(200), nullable=False)

class InjectionLog(db.Model):
    __tablename__ = 'injection_log'
    id            = db.Column(db.Integer, primary_key=True)
    sow_num       = db.Column(db.String(50), nullable=False)
    box_num       = db.Column(db.String(50))
    medicine_id   = db.Column(db.Integer, db.ForeignKey('medicine.id'))
    medicine_name = db.Column(db.String(100))
    date          = db.Column(db.Date, default=date.today)
    user_id       = db.Column(db.Integer, db.ForeignKey('user.id'))
    done_by_id    = db.Column(db.Integer, db.ForeignKey('user.id'))
    weight        = db.Column(db.Float)
    dose_ml       = db.Column(db.Float)
    done          = db.Column(db.Boolean, default=False)
    skipped       = db.Column(db.Boolean, default=False)
    plan_days     = db.Column(db.Integer, default=1)
    day_number    = db.Column(db.Integer, default=1)

class ObservationCourse(db.Model):
    """One observation course = 7 daily checks for one sow."""
    __tablename__ = 'observation_course'
    id          = db.Column(db.Integer, primary_key=True)
    sow_num     = db.Column(db.String(50), nullable=False)
    box_num     = db.Column(db.String(50))
    start_date  = db.Column(db.Date, nullable=False, default=date.today)
    reason      = db.Column(db.String(200))          # why added
    status      = db.Column(db.String(30), default='active')
    # status: active | recovered | slaughtered | treatment | extended
    outcome_note = db.Column(db.Text)                 # note on day 8 decision
    closed_date  = db.Column(db.Date)
    user_id     = db.Column(db.Integer, db.ForeignKey('user.id'))
    auto        = db.Column(db.Boolean, default=False)

class ObservationLog(db.Model):
    """One daily check within an observation course."""
    __tablename__ = 'observation_log'
    id          = db.Column(db.Integer, primary_key=True)
    course_id   = db.Column(db.Integer, db.ForeignKey('observation_course.id'), nullable=False)
    sow_num     = db.Column(db.String(50), nullable=False)
    box_num     = db.Column(db.String(50))
    day_number  = db.Column(db.Integer, nullable=False)   # 1–7
    date        = db.Column(db.Date, nullable=False)
    condition   = db.Column(db.String(50))
    comment     = db.Column(db.Text)
    done        = db.Column(db.Boolean, default=False)    # checked today
    user_id     = db.Column(db.Integer, db.ForeignKey('user.id'))

# ─── SEED ─────────────────────────────────────────────────────────────────────

def seed_data():
    if User.query.count() == 0:
        db.session.add_all([
            User(name='Ivan',   password='1111'),
            User(name='Maria',  password='2222'),
            User(name='Sergey', password='3333'),
            User(name='Olga',   password='4444'),
        ])
    if Medicine.query.count() == 0:
        db.session.add_all([
            Medicine(name='Amoxicillin 15%', diagnose='Bacterial infections',   dose_ml_kg=1.0, treatment_period='3', days_to_sl=28),
            Medicine(name='Tylosin 200',      diagnose='Respiratory diseases',   dose_ml_kg=0.5, treatment_period='3', days_to_sl=21),
            Medicine(name='Enrofloxacin 5%',  diagnose='Intestinal infections',  dose_ml_kg=2.5, treatment_period='3', days_to_sl=10),
            Medicine(name='Oxytocin',         diagnose='Farrowing / milk delay', dose_ml_kg=0.0, treatment_period='1', days_to_sl=0),
        ])
    db.session.commit()

# ─── PAGES ────────────────────────────────────────────────────────────────────

@app.route('/')
def index(): return render_template('index.html')

@app.route('/menu')
def menu(): return render_template('menu.html')

@app.route('/page/add-injection')
def page_add_injection(): return render_template('page_add_injection.html')

@app.route('/page/add-plan')
def page_add_plan(): return render_template('page_add_plan.html')

@app.route('/page/today')
def page_today(): return render_template('page_today.html')

@app.route('/page/add-observation')
def page_add_observation(): return render_template('page_add_observation.html')

@app.route('/page/observations')
def page_observations(): return render_template('page_observations.html')

@app.route('/page/check-sl')
def page_check_sl(): return render_template('page_check_sl.html')

@app.route('/page/administration')
def page_administration(): return render_template('page_administration.html')

# ─── AUTH ─────────────────────────────────────────────────────────────────────

@app.route('/api/users')
def get_users():
    return jsonify([{'id': u.id, 'name': u.name} for u in User.query.all()])

@app.route('/api/login', methods=['POST'])
def login():
    d = request.json
    u = User.query.filter_by(id=d['user_id'], password=d['password']).first()
    if u:
        session['user_id'] = u.id
        return jsonify({'ok': True, 'user': {'id': u.id, 'name': u.name}})
    return jsonify({'ok': False}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear(); return jsonify({'ok': True})

# ─── MEDICINES ────────────────────────────────────────────────────────────────

@app.route('/api/medicines')
def get_medicines():
    return jsonify([_med_to_dict(m) for m in Medicine.query.all()])

@app.route('/api/medicines', methods=['POST'])
def add_medicine():
    d = request.json
    m = Medicine(name=d['name'], diagnose=d.get('diagnose',''),
                 dose_ml_kg=d.get('dose_ml_kg',0),
                 treatment_period=d.get('treatment_period','1'),
                 days_to_sl=d.get('days_to_sl',0))
    db.session.add(m); db.session.commit()
    return jsonify({'ok': True, 'id': m.id})

@app.route('/api/medicines/<int:mid>', methods=['PUT'])
def update_medicine(mid):
    m = Medicine.query.get_or_404(mid); d = request.json
    for f in ['name','diagnose','dose_ml_kg','treatment_period','days_to_sl']:
        if f in d: setattr(m, f, d[f])
    db.session.commit(); return jsonify({'ok': True})

@app.route('/api/medicines/<int:mid>', methods=['DELETE'])
def delete_medicine(mid):
    m = Medicine.query.get_or_404(mid)
    db.session.delete(m); db.session.commit(); return jsonify({'ok': True})

def _med_to_dict(m):
    return {'id': m.id, 'name': m.name, 'diagnose': m.diagnose,
            'dose_ml_kg': m.dose_ml_kg, 'treatment_period': m.treatment_period,
            'days_to_sl': m.days_to_sl}

# ─── INJECTIONS ───────────────────────────────────────────────────────────────

@app.route('/api/injections', methods=['POST'])
def add_injection():
    d = request.json
    med = Medicine.query.get(d['medicine_id'])
    inj = InjectionLog(
        sow_num=d['sow_num'], box_num=d.get('box_num',''),
        medicine_id=d['medicine_id'],
        medicine_name=med.name if med else '',
        date=datetime.strptime(d['date'], '%Y-%m-%d').date() if 'date' in d else date.today(),
        user_id=d.get('user_id') or session.get('user_id'),
        weight=d.get('weight',0), dose_ml=d.get('dose_ml',0),
        done=d.get('done',False), skipped=False,
        plan_days=d.get('plan_days',1), day_number=d.get('day_number',1),
    )
    db.session.add(inj); db.session.commit()
    if inj.done and inj.day_number == inj.plan_days and inj.plan_days > 1:
        _auto_start_observation(inj)
    return jsonify({'ok': True, 'id': inj.id})

@app.route('/api/injections/<int:iid>', methods=['PUT'])
def update_injection(iid):
    inj = InjectionLog.query.get_or_404(iid); d = request.json
    for f in ['sow_num','box_num','medicine_name','weight','dose_ml','plan_days','day_number']:
        if f in d: setattr(inj, f, d[f])
    if 'date' in d: inj.date = datetime.strptime(d['date'], '%Y-%m-%d').date()
    db.session.commit(); return jsonify({'ok': True})

@app.route('/api/injections/<int:iid>', methods=['DELETE'])
def delete_injection(iid):
    inj = InjectionLog.query.get_or_404(iid)
    db.session.delete(inj); db.session.commit(); return jsonify({'ok': True})

@app.route('/api/injections/today')
def injections_today():
    rows = InjectionLog.query.filter_by(date=date.today()).all()
    return jsonify([_inj_to_dict(r) for r in rows])

@app.route('/api/injections/all')
def injections_all():
    rows = InjectionLog.query.order_by(InjectionLog.date.desc()).all()
    return jsonify([_inj_to_dict(r) for r in rows])

@app.route('/api/injections/<int:iid>/done', methods=['PATCH'])
def mark_done(iid):
    d = request.json or {}
    inj = InjectionLog.query.get_or_404(iid)
    inj.done = True; inj.skipped = False
    if 'done_by_id' in d: inj.done_by_id = d['done_by_id']
    db.session.commit()
    if inj.day_number == inj.plan_days and inj.plan_days > 1:
        _auto_start_observation(inj)
    return jsonify({'ok': True})

@app.route('/api/injections/<int:iid>/skip', methods=['PATCH'])
def skip_injection(iid):
    inj = InjectionLog.query.get_or_404(iid)
    inj.skipped = True; inj.done = False
    db.session.commit(); return jsonify({'ok': True})

@app.route('/api/injections/sl')
def check_sl():
    today = date.today(); result = []
    for r in InjectionLog.query.all():
        med = Medicine.query.get(r.medicine_id)
        if not med or not med.days_to_sl: continue
        remaining = med.days_to_sl - (today - r.date).days
        if remaining > 0:
            result.append({**_inj_to_dict(r),
                'days_to_sl': med.days_to_sl, 'days_remaining': remaining,
                'safe_date': str(r.date + timedelta(days=med.days_to_sl))})
    return jsonify(result)

def _inj_to_dict(r):
    user    = User.query.get(r.user_id)
    done_by = User.query.get(r.done_by_id) if r.done_by_id else None
    return {'id': r.id, 'sow_num': r.sow_num, 'box_num': r.box_num or '',
            'medicine_id': r.medicine_id, 'medicine_name': r.medicine_name,
            'date': str(r.date), 'user_id': r.user_id,
            'user_name': user.name if user else '',
            'done_by_id': r.done_by_id, 'done_by_name': done_by.name if done_by else '',
            'weight': r.weight, 'dose_ml': r.dose_ml,
            'done': r.done, 'skipped': r.skipped,
            'plan_days': r.plan_days, 'day_number': r.day_number}

# ─── OBSERVATION COURSES ──────────────────────────────────────────────────────

@app.route('/api/observation-courses', methods=['POST'])
def create_course():
    """Start a 7-day observation course for a sow."""
    d = request.json
    start = datetime.strptime(d['start_date'], '%Y-%m-%d').date() if 'start_date' in d else date.today()
    course = ObservationCourse(
        sow_num=d['sow_num'], box_num=d.get('box_num',''),
        start_date=start, reason=d.get('reason',''),
        status='active', user_id=d.get('user_id') or session.get('user_id'),
        auto=d.get('auto', False)
    )
    db.session.add(course); db.session.flush()
    # create 7 daily log entries
    for day in range(1, 8):
        log = ObservationLog(
            course_id=course.id, sow_num=course.sow_num,
            box_num=course.box_num, day_number=day,
            date=start + timedelta(days=day-1),
            done=False, user_id=course.user_id
        )
        db.session.add(log)
    db.session.commit()
    return jsonify({'ok': True, 'id': course.id})

@app.route('/api/observation-courses/today')
def courses_today():
    """Return observation logs scheduled for today (not yet done)."""
    today = date.today()
    logs = ObservationLog.query.filter_by(date=today).all()
    result = []
    for log in logs:
        course = ObservationCourse.query.get(log.course_id)
        if not course or course.status != 'active': continue
        result.append(_log_to_dict(log, course))
    return jsonify(result)

@app.route('/api/observation-courses/active')
def courses_active():
    """All active courses with their 7-day log."""
    courses = ObservationCourse.query.filter_by(status='active').order_by(ObservationCourse.start_date).all()
    return jsonify([_course_full(c) for c in courses])

@app.route('/api/observation-courses/all')
def courses_all():
    courses = ObservationCourse.query.order_by(ObservationCourse.start_date.desc()).all()
    return jsonify([_course_full(c) for c in courses])

@app.route('/api/observation-courses/<int:cid>/log/<int:day>', methods=['PATCH'])
def update_log(cid, day):
    """Save today's check result for a specific day."""
    d = request.json
    log = ObservationLog.query.filter_by(course_id=cid, day_number=day).first_or_404()
    log.condition = d.get('condition', log.condition)
    log.comment   = d.get('comment', log.comment)
    log.done      = True
    log.user_id   = d.get('user_id') or session.get('user_id')
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/observation-courses/<int:cid>/close', methods=['PATCH'])
def close_course(cid):
    """Day-8 decision: recovered / slaughtered / treatment / extended."""
    d = request.json
    course = ObservationCourse.query.get_or_404(cid)
    course.status       = d['status']          # recovered|slaughtered|treatment|extended
    course.outcome_note = d.get('note','')
    course.closed_date  = date.today()
    # if extended → create another 7-day course
    if d['status'] == 'extended':
        new_start = date.today()
        new_course = ObservationCourse(
            sow_num=course.sow_num, box_num=course.box_num,
            start_date=new_start,
            reason=f'Extended from course #{cid}. ' + d.get('note',''),
            status='active', user_id=course.user_id, auto=False
        )
        db.session.add(new_course); db.session.flush()
        for day in range(1, 8):
            db.session.add(ObservationLog(
                course_id=new_course.id, sow_num=new_course.sow_num,
                box_num=new_course.box_num, day_number=day,
                date=new_start + timedelta(days=day-1),
                done=False, user_id=new_course.user_id
            ))
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/observation-courses/<int:cid>', methods=['DELETE'])
def delete_course(cid):
    ObservationLog.query.filter_by(course_id=cid).delete()
    c = ObservationCourse.query.get_or_404(cid)
    db.session.delete(c); db.session.commit()
    return jsonify({'ok': True})

def _log_to_dict(log, course):
    user = User.query.get(log.user_id)
    return {'log_id': log.id, 'course_id': log.course_id,
            'sow_num': log.sow_num, 'box_num': log.box_num or '',
            'day_number': log.day_number, 'date': str(log.date),
            'condition': log.condition, 'comment': log.comment,
            'done': log.done, 'user_name': user.name if user else '',
            'reason': course.reason}

def _course_full(c):
    logs = ObservationLog.query.filter_by(course_id=c.id).order_by(ObservationLog.day_number).all()
    user = User.query.get(c.user_id)
    today = date.today()
    days_in = (today - c.start_date).days + 1
    return {
        'id': c.id, 'sow_num': c.sow_num, 'box_num': c.box_num or '',
        'start_date': str(c.start_date), 'reason': c.reason,
        'status': c.status, 'outcome_note': c.outcome_note,
        'closed_date': str(c.closed_date) if c.closed_date else None,
        'user_name': user.name if user else '',
        'auto': c.auto, 'days_in': days_in,
        'logs': [{'log_id': l.id, 'day_number': l.day_number, 'date': str(l.date),
                  'condition': l.condition, 'comment': l.comment, 'done': l.done} for l in logs]
    }

# ─── LEGACY observation endpoint (for admin table) ────────────────────────────
@app.route('/api/observations')
def get_observations():
    logs = ObservationLog.query.order_by(ObservationLog.date.desc()).all()
    return jsonify([{
        'id': l.id, 'course_id': l.course_id,
        'sow_num': l.sow_num, 'box_num': l.box_num or '',
        'day_number': l.day_number, 'date': str(l.date),
        'condition': l.condition or '', 'comment': l.comment or '',
        'done': l.done,
        'user_name': (User.query.get(l.user_id).name if l.user_id and User.query.get(l.user_id) else '')
    } for l in logs])

def _auto_start_observation(inj):
    """Auto-start 7-day observation the day after treatment ends."""
    start = inj.date + timedelta(days=1)
    exists = ObservationCourse.query.filter_by(
        sow_num=inj.sow_num, start_date=start, auto=True, status='active').first()
    if not exists:
        course = ObservationCourse(
            sow_num=inj.sow_num, box_num=inj.box_num or '',
            start_date=start,
            reason=f'Auto after {inj.plan_days}-day treatment: {inj.medicine_name}',
            status='active', user_id=inj.user_id, auto=True
        )
        db.session.add(course); db.session.flush()
        for day in range(1, 8):
            db.session.add(ObservationLog(
                course_id=course.id, sow_num=inj.sow_num,
                box_num=inj.box_num or '', day_number=day,
                date=start + timedelta(days=day-1),
                done=False, user_id=inj.user_id
            ))
        db.session.commit()

# ─── MAIN ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_data()
    app.run(debug=True, port=5000)

@app.route('/api/observations/<int:oid>', methods=['PUT'])
def update_observation_log(oid):
    log = ObservationLog.query.get_or_404(oid)
    d = request.json
    for field in ['sow_num','box_num','comment','condition']:
        if field in d: setattr(log, field, d[field])
    if 'date' in d:
        log.date = datetime.strptime(d['date'], '%Y-%m-%d').date()
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/observations/<int:oid>', methods=['DELETE'])
def delete_observation_log(oid):
    log = ObservationLog.query.get_or_404(oid)
    db.session.delete(log)
    db.session.commit()
    return jsonify({'ok': True})
