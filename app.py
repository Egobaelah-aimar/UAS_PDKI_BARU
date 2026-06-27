import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from config import Config
from models import (
    create_user, get_user_by_username, get_user_by_id,
    get_transactions, transfer, verify_password, get_all_users,
    get_all_transactions, admin_add_balance, create_admin_if_not_exists
)
from utils import validate_username, validate_amount, sanitize_text   # tetap diimpor (opsional)

app = Flask(__name__, instance_path=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance'))
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

create_admin_if_not_exists()

# ========== Decorators ==========
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.')
            return redirect(url_for('login'))
        user = get_user_by_id(session['user_id'])
        if not user or user['role'] != 'admin':
            flash('Akses ditolak. Anda bukan admin.')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated

# ========== Routes ==========
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        full_name = request.form.get('full_name', '').strip()

        if not validate_username(username):
            flash('Username harus 3-20 karakter (huruf, angka, underscore)')
        elif len(password) < 6:
            flash('Password minimal 6 karakter')
        elif not full_name:
            flash('Nama lengkap harus diisi')
        else:
            # Simpan data asli (tanpa sanitasi) – aman karena parameterized query
            if create_user(username, password, full_name):
                flash('Registrasi berhasil! Silakan login.')
                return redirect(url_for('login'))
            else:
                flash('Username sudah terdaftar.')
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = get_user_by_username(username)
        if user and verify_password(password, user['password_hash']):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash('Login berhasil!')
            return redirect(url_for('dashboard'))
        else:
            flash('Username atau password salah.')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout.')
    return redirect(url_for('login'))

@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    user = get_user_by_id(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))

    if request.method == 'POST':
        recipient = request.form.get('recipient', '').strip()
        amount_str = request.form.get('amount', '0')
        description = request.form.get('description', '').strip()

        if not validate_username(recipient):
            flash('Username penerima tidak valid.')
        elif not validate_amount(amount_str):
            flash('Jumlah harus angka positif (maksimal 2 desimal).')
        else:
            amount = float(amount_str)
            # Simpan deskripsi asli (tanpa sanitasi) – Jinja2 akan escape saat ditampilkan
            success, msg = transfer(user['id'], recipient, amount, description)
            flash(msg)
            if success:
                user = get_user_by_id(session['user_id'])

    transactions = get_transactions(user['id'], limit=10)
    return render_template('dashboard.html', user=user, transactions=transactions)

@app.route('/profile')
@login_required
def profile():
    user = get_user_by_id(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    return render_template('profile.html', user=user)

# ========== Admin Routes ==========
@app.route('/admin')
@admin_required
def admin_dashboard():
    users = get_all_users()
    transactions = get_all_transactions(limit=20)
    return render_template('admin_dashboard.html', users=users, transactions=transactions)

@app.route('/admin/user/<int:user_id>')
@admin_required
def admin_user_detail(user_id):
    user = get_user_by_id(user_id)
    if not user:
        flash('User tidak ditemukan')
        return redirect(url_for('admin_dashboard'))
    transactions = get_transactions(user_id, limit=20)
    return render_template('admin_user_detail.html', user=user, transactions=transactions)

@app.route('/admin/add_balance', methods=['POST'])
@admin_required
def admin_add_balance_route():
    user_id = request.form.get('user_id', type=int)
    amount_str = request.form.get('amount', '0')
    if not user_id:
        flash('User ID tidak valid')
        return redirect(url_for('admin_dashboard'))
    if not validate_amount(amount_str):
        flash('Jumlah harus angka positif (maksimal 2 desimal)')
        return redirect(url_for('admin_dashboard'))
    amount = float(amount_str)
    success, msg = admin_add_balance(user_id, amount)
    flash(msg)
    return redirect(url_for('admin_dashboard'))

# ========== Error Handlers ==========
@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)