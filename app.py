import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_socketio import SocketIO, emit, join_room
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'nizar_platform_global_secret_2026')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///chat_nizar_global.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*")

COUNTRIES = {
    'SA': {'name': 'السعودية', 'flag': '🇸🇦'},
    'EG': {'name': 'مصر', 'flag': '🇪🇬'},
    'MA': {'name': 'المغرب', 'flag': '🇲🇦'},
    'DZ': {'name': 'الجزائر', 'flag': '🇩🇿'},
    'IQ': {'name': 'العراق', 'flag': '🇮🇶'},
    'SY': {'name': 'سوريا', 'flag': '🇸🇾'},
    'JO': {'name': 'الأردن', 'flag': '🇯🇴'},
    'AE': {'name': 'الإمارات', 'flag': '🇦🇪'},
    'TN': {'name': 'تونس', 'flag': '🇹🇳'},
    'LY': {'name': 'ليبيا', 'flag': '🇱🇾'},
    'LB': {'name': 'لبنان', 'flag': '🇱🇧'},
    'KW': {'name': 'الكويت', 'flag': '🇰🇼'},
    'QA': {'name': 'قطر', 'flag': '🇶🇦'},
    'OM': {'name': 'عمان', 'flag': '🇴🇲'},
    'BH': {'name': 'البحرين', 'flag': '🇧🇭'},
    'PS': {'name': 'فلسطين', 'flag': '🇵🇸'},
    'YE': {'name': 'اليمن', 'flag': '🇾🇪'},
    'SD': {'name': 'السودان', 'flag': '🇸🇩'},
    'GLOBAL': {'name': 'عالمي / دولي', 'flag': '🌐'},
}

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='user')
    country_code = db.Column(db.String(5), default='GLOBAL')
    status = db.Column(db.String(20), default='offline')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(200))
    country_code = db.Column(db.String(5), default='GLOBAL')
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    is_private = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    owner = db.relationship('User', backref='owned_rooms')

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    sender = db.relationship('User', backref='messages')
    room = db.relationship('Room', backref='messages')

def init_db():
    db.create_all()
    nizar = User.query.filter_by(username='nizar').first()
    if not nizar:
        hashed_pw = generate_password_hash('nizar123', method='pbkdf2:sha256')
        nizar = User(username='nizar', password=hashed_pw, role='super_admin', country_code='GLOBAL', status='offline')
        db.session.add(nizar)
        db.session.commit()
    default_rooms = [
        ('مجلس نزار العام', 'الدردشة الرئيسية المفتوحة للجميع', 'GLOBAL', nizar.id),
        ('دردشة السعودية', 'غرفة تواصل الأشقاء في المملكة العربية السعودية', 'SA', None),
        ('ملتقى مصر', 'أهلاً بكل أهل مصر والمحبين', 'EG', None),
        ('دردشة المغرب الكبير', 'فضاء تواصل الأشقاء في المغرب', 'MA', None),
        ('عراق المحبة', 'غرفة دردشة العراق الحبيب', 'IQ', None),
    ]
    for r_name, r_desc, r_country, owner_id in default_rooms:
        if not Room.query.filter_by(name=r_name).first():
            db.session.add(Room(name=r_name, description=r_desc, country_code=r_country, owner_id=owner_id))
    db.session.commit()

with app.app_context():
    init_db()

@app.route('/')
def index():
    return redirect(url_for('chat' if 'username' in session else 'login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip().lower()
        password = request.form.get('password') or ''
        country_code = request.form.get('country', 'GLOBAL')
        action = request.form.get('action')
        user = User.query.filter_by(username=username).first()

        if action == 'register':
            if user:
                flash('اسم المستخدم محجوز بالفعل!', 'error')
            else:
                new_user = User(username=username, password=generate_password_hash(password, method='pbkdf2:sha256'), country_code=country_code)
                db.session.add(new_user)
                db.session.commit()
                session.update({'username': username, 'user_id': new_user.id, 'role': new_user.role, 'country_flag': COUNTRIES.get(country_code, {}).get('flag', '🌐')})
                return redirect(url_for('chat'))
        else:
            if user and check_password_hash(user.password, password):
                user.status = 'online'
                db.session.commit()
                session.update({'username': user.username, 'user_id': user.id, 'role': user.role, 'country_flag': COUNTRIES.get(user.country_code, {}).get('flag', '🌐')})
                return redirect(url_for('chat'))
            flash('اسم المستخدم أو كلمة المرور غير صحيحة', 'error')

    return render_template('login.html', countries=COUNTRIES)

@app.route('/chat')
def chat():
    if 'username' not in session:
        return redirect(url_for('login'))
    rooms = Room.query.all()
    users = User.query.all()
    default_room = Room.query.first()
    room_id = request.args.get('room_id', default_room.id if default_room else 1, type=int)
    current_room = Room.query.get_or_404(room_id)
    messages = Message.query.filter_by(room_id=current_room.id).order_by(Message.timestamp.asc()).all()
    return render_template('chat.html', username=session['username'], user_id=session['user_id'], role=session['role'], current_room=current_room, rooms=rooms, messages=messages, users=users, countries=COUNTRIES, nizar_flag=session.get('country_flag', '🌐'))

@app.route('/admin', methods=['GET', 'POST'])
def admin_dashboard():
    if 'username' not in session or session.get('role') != 'super_admin':
        flash('غير مسموح لك بدخول هذه الصفحة! هذه لوحة تحكم نزار فقط.', 'error')
        return redirect(url_for('chat'))
    users = User.query.all()
    rooms = Room.query.all()

    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'create_room':
            room_name = (request.form.get('room_name') or '').strip()
            desc = (request.form.get('room_desc') or '').strip()
            country = request.form.get('room_country', 'GLOBAL')
            owner_raw = request.form.get('room_owner_id')
            owner_id = int(owner_raw) if owner_raw else None
            if room_name and not Room.query.filter_by(name=room_name).first():
                db.session.add(Room(name=room_name, description=desc, country_code=country, owner_id=owner_id))
                if owner_id:
                    owned_u = User.query.get(owner_id)
                    if owned_u and owned_u.role == 'user':
                        owned_u.role = 'room_owner'
                db.session.commit()
                flash(f'تم إنشاء غرفة "{room_name}" بنجاح!', 'success')
            else:
                flash('اسم الغرفة موجود بالفعل أو غير صالح!', 'error')
        elif action == 'change_role':
            target_u = User.query.get(int(request.form.get('user_id')))
            if target_u and target_u.username != 'nizar':
                target_u.role = request.form.get('new_role')
                db.session.commit()
                flash(f'تم تعديل رتبة {target_u.username}!', 'success')
        elif action == 'delete_room':
            room_id = int(request.form.get('room_id'))
            r = Room.query.get(room_id)
            if r:
                Message.query.filter_by(room_id=room_id).delete()
                db.session.delete(r)
                db.session.commit()
                flash('تم حذف الغرفة بنجاح', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('admin.html', users=users, rooms=rooms, countries=COUNTRIES)

@app.route('/logout')
def logout():
    if 'user_id' in
