# -*- coding: utf-8 -*-
import os
from datetime import datetime, date
from flask import Flask, render_template, redirect, url_for, request, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import base64
import json as _json
from flask import g

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "png", "jpg", "jpeg"}

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ---- Models ----
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default='professor')  # professor, coordenador, diretor

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Escola(db.Model):
    __tablename__ = 'escolas'
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(200), nullable=False)

class Turma(db.Model):
    __tablename__ = 'turmas'
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    serie = db.Column(db.String(50))
    turno = db.Column(db.String(50))
    ano_letivo = db.Column(db.Integer, default=date.today().year)
    escola_id = db.Column(db.Integer, db.ForeignKey('escolas.id'))
    escola = db.relationship('Escola', backref='turmas')

class Disciplina(db.Model):
    __tablename__ = 'disciplinas'
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)

class PlanoAula(db.Model):
    __tablename__ = 'planos_aula'
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    data_inicio = db.Column(db.Date, nullable=False)
    data_fim = db.Column(db.Date, nullable=False)
    turma_id = db.Column(db.Integer, db.ForeignKey('turmas.id'), nullable=False)
    disciplina_id = db.Column(db.Integer, db.ForeignKey('disciplinas.id'), nullable=False)
    professor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    status = db.Column(db.String(20), default='rascunho')  # rascunho, enviado, aprovado, reprovado
    objetivos = db.Column(db.Text)
    habilidades_bncc = db.Column(db.Text)
    metodologia = db.Column(db.Text)
    recursos = db.Column(db.Text)
    avaliacao = db.Column(db.Text)
    anexos = db.Column(db.Text)  # JSON list of filenames
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    versao = db.Column(db.Integer, default=1)
    parent_id = db.Column(db.Integer, db.ForeignKey('planos_aula.id'))  # para versionamento

    turma = db.relationship('Turma')
    disciplina = db.relationship('Disciplina')
    professor = db.relationship('User', foreign_keys=[professor_id])

class Comentario(db.Model):
    __tablename__ = 'comentarios'
    id = db.Column(db.Integer, primary_key=True)
    plano_id = db.Column(db.Integer, db.ForeignKey('planos_aula.id'))
    autor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    texto = db.Column(db.Text, nullable=False)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    plano = db.relationship('PlanoAula', backref='comentarios')
    autor = db.relationship('User')

# ---- Auth ----
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---- Helpers ----
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.before_request
def ensure_auth_from_easy_auth():
    """Se ENABLE_EASY_AUTH=1, usa cabeçalhos do Azure App Service para logar automaticamente.
    Requer configuração do provedor Microsoft em App Service > Authentication.
    """
    if os.environ.get('ENABLE_EASY_AUTH') != '1':
        return
    if current_user.is_authenticated:
        return
    principal_header = request.headers.get('X-MS-CLIENT-PRINCIPAL')
    if not principal_header:
        return
    try:
        decoded = base64.b64decode(principal_header)
        data = _json.loads(decoded)
        claims = {c.get('typ'): c.get('val') for c in data.get('claims', [])}
        email = claims.get('http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress') or \
                claims.get('emails') or \
                claims.get('http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name')
        name = claims.get('name') or email or 'Usuário'
        if not email:
            return
        groups = data.get('claims', [])
        group_vals = [c.get('val') for c in groups if c.get('typ') == 'groups']
        role = 'professor'
        coord_gid = os.environ.get('COORD_GROUP_ID')
        dir_gid = os.environ.get('DIR_GROUP_ID')
        if coord_gid and coord_gid in group_vals:
            role = 'coordenador'
        if dir_gid and dir_gid in group_vals:
            role = 'diretor'
        user = User.query.filter_by(email=email.lower()).first()
        if not user:
            user = User(name=name, email=email.lower(), role=role, password_hash='!easyauth!')
            db.session.add(user)
            db.session.commit()
        else:
            changed = False
            if user.name != name:
                user.name = name; changed = True
            if role and user.role != role:
                user.role = role; changed = True
            if changed:
                db.session.commit()
        login_user(user)
    except Exception:
        pass

# ---- Routes ----
@app.route('/')
@login_required
def index():
    my_role = current_user.role
    if my_role == 'professor':
        planos = PlanoAula.query.filter_by(professor_id=current_user.id).order_by(PlanoAula.updated_at.desc()).all()
    else:
        planos = PlanoAula.query.order_by(PlanoAula.updated_at.desc()).all()
    return render_template('index.html', planos=planos)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if os.environ.get('ENABLE_EASY_AUTH') == '1':
        # Com Easy Auth, o App Service faz o login; redireciona para index
        return redirect(url_for('index'))
    if request.method == 'POST':
        email = request.form.get('email').strip().lower()
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('index'))
        flash('Credenciais inválidas.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/plans')
@login_required
def plans_list():
    role = current_user.role
    if role == 'professor':
        planos = PlanoAula.query.filter_by(professor_id=current_user.id).all()
    else:
        planos = PlanoAula.query.all()
    return render_template('plans/list.html', planos=planos)

@app.route('/plans/new', methods=['GET', 'POST'])
@login_required
def plans_new():
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        data_inicio = request.form.get('data_inicio')
        data_fim = request.form.get('data_fim')
        turma_id = request.form.get('turma_id')
        disciplina_id = request.form.get('disciplina_id')
        objetivos = request.form.get('objetivos')
        habilidades_bncc = request.form.get('habilidades_bncc')
        metodologia = request.form.get('metodologia')
        recursos = request.form.get('recursos')
        avaliacao = request.form.get('avaliacao')

        plano = PlanoAula(
            titulo=titulo,
            data_inicio=datetime.strptime(data_inicio, '%Y-%m-%d').date(),
            data_fim=datetime.strptime(data_fim, '%Y-%m-%d').date(),
            turma_id=int(turma_id),
            disciplina_id=int(disciplina_id),
            professor_id=current_user.id,
            objetivos=objetivos,
            habilidades_bncc=habilidades_bncc,
            metodologia=metodologia,
            recursos=recursos,
            avaliacao=avaliacao,
            anexos='[]'
        )
        files = request.files.getlist('anexos')
        saved = []
        for f in files:
            if f and allowed_file(f.filename):
                fname = secure_filename(f.filename)
                path = os.path.join(app.config['UPLOAD_FOLDER'], fname)
                f.save(path)
                saved.append(fname)
        if saved:
            plano.anexos = __import__('json').dumps(saved)

        db.session.add(plano)
        db.session.commit()
        flash('Plano criado com sucesso (rascunho).', 'success')
        return redirect(url_for('plans_list'))

    turmas = Turma.query.all()
    disciplinas = Disciplina.query.all()
    return render_template('plans/form.html', turmas=turmas, disciplinas=disciplinas, action='new')

@app.route('/plans/<int:pid>')
@login_required
def plans_detail(pid):
    plano = PlanoAula.query.get_or_404(pid)
    anexos = []
    try:
        anexos = __import__('json').loads(plano.anexos or '[]')
    except Exception:
        pass
    return render_template('plans/detail.html', plano=plano, anexos=anexos)

@app.route('/plans/<int:pid>/edit', methods=['GET', 'POST'])
@login_required
def plans_edit(pid):
    plano = PlanoAula.query.get_or_404(pid)
    if current_user.role == 'professor' and plano.professor_id != current_user.id:
        flash('Você não tem permissão para editar este plano.', 'warning')
        return redirect(url_for('plans_list'))

    if request.method == 'POST':
        plano.titulo = request.form.get('titulo')
        plano.data_inicio = datetime.strptime(request.form.get('data_inicio'), '%Y-%m-%d').date()
        plano.data_fim = datetime.strptime(request.form.get('data_fim'), '%Y-%m-%d').date()
        plano.turma_id = int(request.form.get('turma_id'))
        plano.disciplina_id = int(request.form.get('disciplina_id'))
        plano.objetivos = request.form.get('objetivos')
        plano.habilidades_bncc = request.form.get('habilidades_bncc')
        plano.metodologia = request.form.get('metodologia')
        plano.recursos = request.form.get('recursos')
        plano.avaliacao = request.form.get('avaliacao')
        db.session.commit()
        flash('Plano atualizado.', 'success')
        return redirect(url_for('plans_detail', pid=plano.id))

    turmas = Turma.query.all()
    disciplinas = Disciplina.query.all()
    return render_template('plans/form.html', plano=plano, turmas=turmas, disciplinas=disciplinas, action='edit')

@app.route('/plans/<int:pid>/submit', methods=['POST'])
@login_required
def plans_submit(pid):
    plano = PlanoAula.query.get_or_404(pid)
    if plano.professor_id != current_user.id:
        flash('Apenas o autor pode enviar o plano.', 'warning')
        return redirect(url_for('plans_detail', pid=pid))
    plano.status = 'enviado'
    db.session.commit()
    flash('Plano enviado para revisão.', 'success')
    return redirect(url_for('plans_detail', pid=pid))

@app.route('/plans/<int:pid>/approve', methods=['POST'])
@login_required
def plans_approve(pid):
    if current_user.role not in ('coordenador', 'diretor'):
        flash('Apenas coordenação/direção pode aprovar.', 'warning')
        return redirect(url_for('plans_detail', pid=pid))
    plano = PlanoAula.query.get_or_404(pid)
    plano.status = 'aprovado'
    db.session.commit()
    flash('Plano aprovado.', 'success')
    return redirect(url_for('plans_detail', pid=pid))

@app.route('/plans/<int:pid>/reject', methods=['POST'])
@login_required
def plans_reject(pid):
    if current_user.role not in ('coordenador', 'diretor'):
        flash('Apenas coordenação/direção pode reprovar.', 'warning')
        return redirect(url_for('plans_detail', pid=pid))
    plano = PlanoAula.query.get_or_404(pid)
    texto = request.form.get('comentario') or 'Sem justificativa.'
    plano.status = 'reprovado'
    c = Comentario(plano_id=pid, autor_id=current_user.id, texto=f"Reprovado: {texto}")
    db.session.add(c)
    db.session.commit()
    flash('Plano reprovado com comentário registrado.', 'info')
    return redirect(url_for('plans_detail', pid=pid))

@app.route('/plans/<int:pid>/comment', methods=['POST'])
@login_required
def plans_comment(pid):
    plano = PlanoAula.query.get_or_404(pid)
    texto = request.form.get('texto')
    if texto:
        c = Comentario(plano_id=pid, autor_id=current_user.id, texto=texto)
        db.session.add(c)
        db.session.commit()
    return redirect(url_for('plans_detail', pid=pid))

@app.route('/uploads/<path:filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ---- CLI helpers ----
@app.cli.command('initdb')
def initdb_command():
    db.create_all()
    seed()
    print('Banco inicializado com dados de exemplo.')


def seed():
    if not Escola.query.first():
        e1 = Escola(nome='Escola Municipal Modelo')
        db.session.add(e1)
        db.session.commit()
        t1 = Turma(nome='6º A', serie='6º ano', turno='Manhã', ano_letivo=datetime.now().year, escola_id=e1.id)
        t2 = Turma(nome='7º B', serie='7º ano', turno='Tarde', ano_letivo=datetime.now().year, escola_id=e1.id)
        d1 = Disciplina(nome='Matemática')
        d2 = Disciplina(nome='Português')
        db.session.add_all([t1, t2, d1, d2])
        u1 = User(name='Prof. Ana', email='ana@escola.local', role='professor')
        u1.set_password('senha123')
        u2 = User(name='Coord. Bruno', email='bruno@escola.local', role='coordenador')
        u2.set_password('senha123')
        u3 = User(name='Diretora Carla', email='carla@escola.local', role='diretor')
        u3.set_password('senha123')
        db.session.add_all([u1, u2, u3])
        db.session.commit()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed()
    app.run(debug=True, host='0.0.0.0')
