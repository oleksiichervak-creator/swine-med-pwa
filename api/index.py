from flask import Flask, render_template, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, timedelta
import os, sys

# ── PATH SETUP (so Vercel can find templates & static) ────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

app = Flask(__name__,
            template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))

app.secret_key = os.environ.get('SECRET_KEY', 'swine-farm-secret-2024')

# ── DATABASE ──────────────────────────────────────────────────────
# Local: SQLite   |   Vercel: set DATABASE_URL to your Postgres URL
db_url = os.environ.get('DATABASE_URL', f'sqlite:///{BASE_DIR}/swine_farm.db')
# Vercel Postgres uses "postgres://" — SQLAlchemy needs "postgresql://"
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ─── MODELS ───────────────────────────────────────────────────────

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

class ObservationLog(db.Model):
    __tablename__ = 'observation_log'
    id        = db.Column(db.Integer, primary_key=True)
    sow_num   = db.Column(db.String(50), nullable=False)
    box_num   = db.Column(db.String(50))
    comment   = db.Column(db.Text)
    condition = db.Column(db.String(50))
    date      = db.Column(db.Date, default=date.today)
    user_id   = db.Column(db.Integer, db.ForeignKey('user.id'))
    auto      = db.Column(db.Boolean, default=False)

# ─── SEED ─────────────────────────────────────────────────────────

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
            Medicine(name='Amoxicillin 15%',  diagnose='Bacterial infections',   dose_ml_kg=1.0, treatment_period='3', days_to_sl=28),
            Medicine(name='Tylosin 200',       diagnose='Respiratory diseases',   dose_ml_kg=0.5, treatment_period='3', days_to_sl=21),
            Medicine(name='Enrofloxacin 5%',   diagnose='Intestinal infections',  dose_ml_kg=2.5, treatment_period='3', days_to_sl=10),
            Medicine(name='Oxytocin',          diagnose='Farrowing / milk delay', dose_ml_kg=0.0, treatment_period='1', days_to_sl=0),
        ])
    db.session.commit()

# ─── PAGE ROUTES ──────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/menu')
def menu():
    return render_template('menu.html')

@app.route('/page/add-injection')
def page_add_injection():
    return render_template('page_add_injection.html')

@app.route('/page/add-plan')
def page_add_plan():
    return render_template('page_add_plan.html')

@app.route('/page/today')
def page_today():
    return render_template('page_today.html')

@app.route('/page/add-observation')
def page_add_observation():
    return render_template('page_add_observation.html')

@app.route('/page/observations')
def page_observations():
    return render_template('page_observations.html')

@app.route('/page/check-sl')
def page_check_sl():
    return render_template('page_check_sl.html')

@app.route('/page/administration')
def page_administration():
    return render_template('page_administration.html')

# ─── API AUTH ─────────────────────────────────────────────────────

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
    return jsonify({'ok': False, 'error': 'Wrong PIN'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'ok': True})

# ─── API MEDICINES ────────────────────────────────────────────────

@app.route('/api/medicines', methods=['GET'])
def get_medicines():
    return jsonify([_med_to_dict(m) for m in Medicine.query.all()])

@app.route('/api/medicines', methods=['POST'])
def add_medicine():
    d = request.json
    m = Medicine(name=d['name'], diagnose=d.get('diagnose',''),
                 dose_ml_kg=d.get('dose_ml_kg', 0),
                 treatment_period=d.get('treatment_period','1'),
                 days_to_sl=d.get('days_to_sl', 0))
    db.session.add(m); db.session.commit()
    return jsonify({'ok': True, 'id': m.id})

@app.route('/api/medicines/<int:mid>', methods=['PUT'])
def update_medicine(mid):
    m = Medicine.query.get_or_404(mid)
    d = request.json
    m.name = d.get('name', m.name)
    m.diagnose = d.get('diagnose', m.diagnose)
    m.dose_ml_kg = d.get('dose_ml_kg', m.dose_ml_kg)
    m.treatment_period = d.get('treatment_period', m.treatment_period)
    m.days_to_sl = d.get('days_to_sl', m.days_to_sl)
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/medicines/<int:mid>', methods=['DELETE'])
def delete_medicine(mid):
    m = Medicine.query.get_or_404(mid)
    db.session.delete(m); db.session.commit()
    return jsonify({'ok': True})

def _med_to_dict(m):
    return {'id': m.id, 'name': m.name, 'diagnose': m.diagnose,
            'dose_ml_kg': m.dose_ml_kg, 'treatment_period': m.treatment_period,
            'days_to_sl': m.days_to_sl}

# ─── API INJECTIONS ───────────────────────────────────────────────

@app.route('/api/injections', methods=['POST'])
def add_injection():
    d = request.json
    med = Medicine.query.get(d['medicine_id'])
    inj = InjectionLog(
        sow_num=d['sow_num'], box_num=d.get('box_num',''),
        medicine_id=d['medicine_id'],
        medicine_name=med.name if med else d.get('medicine_name',''),
        date=datetime.strptime(d['date'], '%Y-%m-%d').date() if 'date' in d else date.today(),
        user_id=d.get('user_id') or session.get('user_id'),
        weight=d.get('weight', 0), dose_ml=d.get('dose_ml', 0),
        done=d.get('done', False), skipped=False,
        plan_days=d.get('plan_days', 1), day_number=d.get('day_number', 1),
    )
    db.session.add(inj); db.session.commit()
    if inj.done and inj.day_number == inj.plan_days and inj.plan_days > 1:
        _auto_add_observation(inj)
    return jsonify({'ok': True, 'id': inj.id})

@app.route('/api/injections/<int:inj_id>', methods=['PUT'])
def update_injection(inj_id):
    inj = InjectionLog.query.get_or_404(inj_id)
    d = request.json
    for field in ['sow_num','box_num','medicine_name','weight','dose_ml','plan_days','day_number']:
        if field in d: setattr(inj, field, d[field])
    if 'date' in d:
        inj.date = datetime.strptime(d['date'], '%Y-%m-%d').date()
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/injections/<int:inj_id>', methods=['DELETE'])
def delete_injection(inj_id):
    inj = InjectionLog.query.get_or_404(inj_id)
    db.session.delete(inj); db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/injections/today')
def injections_today():
    rows = InjectionLog.query.filter_by(date=date.today()).all()
    return jsonify([_inj_to_dict(r) for r in rows])

@app.route('/api/injections/all')
def injections_all():
    rows = InjectionLog.query.order_by(InjectionLog.date.desc()).all()
    return jsonify([_inj_to_dict(r) for r in rows])

@app.route('/api/injections/<int:inj_id>/done', methods=['PATCH'])
def mark_done(inj_id):
    d = request.json or {}
    inj = InjectionLog.query.get_or_404(inj_id)
    inj.done = True; inj.skipped = False
    if 'done_by_id' in d: inj.done_by_id = d['done_by_id']
    db.session.commit()
    if inj.day_number == inj.plan_days and inj.plan_days > 1:
        _auto_add_observation(inj)
    return jsonify({'ok': True})

@app.route('/api/injections/<int:inj_id>/skip', methods=['PATCH'])
def skip_injection(inj_id):
    inj = InjectionLog.query.get_or_404(inj_id)
    inj.skipped = True; inj.done = False
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/injections/sl')
def check_sl():
    today = date.today()
    result = []
    for r in InjectionLog.query.all():
        med = Medicine.query.get(r.medicine_id)
        if not med or not med.days_to_sl: continue
        remaining = med.days_to_sl - (today - r.date).days
        if remaining > 0:
            result.append({**_inj_to_dict(r),
                'days_to_sl': med.days_to_sl,
                'days_remaining': remaining,
                'safe_date': str(r.date + timedelta(days=med.days_to_sl))})
    return jsonify(result)

def _inj_to_dict(r):
    user    = User.query.get(r.user_id)
    done_by = User.query.get(r.done_by_id) if r.done_by_id else None
    return {
        'id': r.id, 'sow_num': r.sow_num, 'box_num': r.box_num or '',
        'medicine_id': r.medicine_id, 'medicine_name': r.medicine_name,
        'date': str(r.date), 'user_id': r.user_id,
        'user_name': user.name if user else '',
        'done_by_id': r.done_by_id, 'done_by_name': done_by.name if done_by else '',
        'weight': r.weight, 'dose_ml': r.dose_ml,
        'done': r.done, 'skipped': r.skipped,
        'plan_days': r.plan_days, 'day_number': r.day_number
    }

# ─── API OBSERVATIONS ─────────────────────────────────────────────

@app.route('/api/observations')
def get_observations():
    rows = ObservationLog.query.order_by(ObservationLog.date.desc()).all()
    return jsonify([_obs_to_dict(r) for r in rows])

@app.route('/api/observations', methods=['POST'])
def add_observation():
    d = request.json
    obs = ObservationLog(
        sow_num=d['sow_num'], box_num=d.get('box_num',''),
        comment=d.get('comment',''), condition=d.get('condition',''),
        date=datetime.strptime(d['date'], '%Y-%m-%d').date() if 'date' in d else date.today(),
        user_id=d.get('user_id') or session.get('user_id'),
        auto=d.get('auto', False)
    )
    db.session.add(obs); db.session.commit()
    return jsonify({'ok': True, 'id': obs.id})

@app.route('/api/observations/<int:oid>', methods=['PUT'])
def update_observation(oid):
    obs = ObservationLog.query.get_or_404(oid)
    d = request.json
    for field in ['sow_num','box_num','comment','condition']:
        if field in d: setattr(obs, field, d[field])
    if 'date' in d:
        obs.date = datetime.strptime(d['date'], '%Y-%m-%d').date()
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/observations/<int:oid>', methods=['DELETE'])
def delete_observation(oid):
    obs = ObservationLog.query.get_or_404(oid)
    db.session.delete(obs); db.session.commit()
    return jsonify({'ok': True})

def _obs_to_dict(r):
    user = User.query.get(r.user_id)
    return {'id': r.id, 'sow_num': r.sow_num, 'box_num': r.box_num,
            'comment': r.comment, 'condition': r.condition,
            'date': str(r.date), 'user_id': r.user_id,
            'user_name': user.name if user else '', 'auto': r.auto}

def _auto_add_observation(inj):
    next_day = inj.date + timedelta(days=1)
    exists = ObservationLog.query.filter_by(sow_num=inj.sow_num, date=next_day, auto=True).first()
    if not exists:
        obs = ObservationLog(
            sow_num=inj.sow_num, box_num=inj.box_num or '',
            comment=f'Auto-added after {inj.plan_days}-day treatment with {inj.medicine_name}',
            condition='', date=next_day, user_id=inj.user_id, auto=True
        )
        db.session.add(obs); db.session.commit()

# ─── VERCEL ENTRY POINT ───────────────────────────────────────────
# Vercel calls this file as a module — tables must exist on first request
with app.app_context():
    db.create_all()
    seed_data()

# Local dev
if __name__ == '__main__':
    app.run(debug=True, port=5000)
