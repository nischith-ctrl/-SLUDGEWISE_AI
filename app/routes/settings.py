"""
SLUDGEWISE AI – System Settings & User Management Routes
Enterprise Role-Based Access Control and Industrial Settings
"""

from datetime import datetime, timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash

from app.models import db, User, Plant, SystemSetting

settings_bp = Blueprint('settings', __name__, url_prefix='/settings')


@settings_bp.route('/', methods=['GET', 'POST'])
@login_required
def index():
    """
    System & Plant Configuration Console:
    - Configurable statutory storage limits (default 90 days pursuant to HOWM Rule 8)
    - Warning capacity thresholds
    - Facility consent numbers
    """
    plant = Plant.query.first()
    settings = {s.setting_key: s.setting_value for s in SystemSetting.query.all()}

    if request.method == 'POST':
        if current_user.role not in ['Admin', 'Plant Engineer']:
            flash("Permission Denied: Only Administrators can update system settings.", "danger")
            return redirect(url_for('settings.index'))

        keys = ['MAX_STORAGE_DAYS_LIMIT', 'STORAGE_CAPACITY_WARNING_PCT', 'KSPCB_CONSENT_REF', 'CPCB_ZONE_OFFICE', 'DEFAULT_ELECTRICITY_TARIFF']
        for k in keys:
            val = request.form.get(k, '').strip()
            setting_obj = SystemSetting.query.filter_by(setting_key=k).first()
            if not setting_obj:
                setting_obj = SystemSetting(setting_key=k, setting_value=val)
                db.session.add(setting_obj)
            else:
                setting_obj.setting_value = val
                setting_obj.updated_at = datetime.now(timezone.utc)

        db.session.commit()
        flash("System configuration parameters updated successfully.", "success")
        return redirect(url_for('settings.index'))

    return render_template('settings/index.html', plant=plant, settings=settings)


@settings_bp.route('/users', methods=['GET'])
@login_required
def user_list():
    """
    User Management:
    - Lists all plant engineers, admins, EHS officers, and operators
    - Role-based access control review (Admin, Plant Engineer, EHS Officer only)
    """
    if current_user.role not in ['Admin', 'Plant Engineer', 'EHS Officer']:
        flash("Permission Denied: Operator accounts cannot access user administration.", "danger")
        return redirect(url_for('settings.index'))

    users = User.query.order_by(User.role.asc(), User.username.asc()).all()
    plants = Plant.query.all()
    return render_template('settings/users.html', users=users, plants=plants)


@settings_bp.route('/users/new', methods=['POST'])
@login_required
def user_new():
    """
    Registers a new operator or compliance officer.
    """
    if current_user.role != 'Admin':
        flash("Permission Denied: Only Admins can create new user accounts.", "danger")
        return redirect(url_for('settings.user_list'))

    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip()
    full_name = request.form.get('full_name', '').strip()
    role = request.form.get('role', 'Operator')
    password = request.form.get('password', '')
    plant_id = request.form.get('plant_id', type=int)

    if not all([username, email, full_name, password]):
        flash("All fields (Username, Email, Full Name, Password) are required.", "danger")
        return redirect(url_for('settings.user_list'))

    if User.query.filter((User.username == username) | (User.email == email)).first():
        flash("A user with this username or email already exists.", "danger")
        return redirect(url_for('settings.user_list'))

    new_user = User(
        username=username,
        email=email,
        full_name=full_name,
        role=role,
        plant_id=plant_id
    )
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()

    flash(f'User "{username}" ({role}) successfully registered.', "success")
    return redirect(url_for('settings.user_list'))


@settings_bp.route('/reset-demo-data', methods=['POST'])
@login_required
def reset_demo_data():
    """
    Option to re-seed or reload simulated demo data without resetting genuine custom accounts.
    """
    if current_user.role != 'Admin':
        flash("Permission Denied: Admin authorization required to reload demo dataset.", "danger")
        return redirect(url_for('settings.index'))

    from seed import seed_database
    try:
        active_username = current_user.username
        # Snapshot custom user accounts and password hashes before demo reload
        preserved_users = []
        default_usernames = {'admin', 'engineer', 'ehs', 'operator'}
        for u in User.query.all():
            preserved_users.append({
                'username': u.username,
                'email': u.email,
                'password_hash': u.password_hash,
                'full_name': u.full_name,
                'role': u.role,
                'is_custom': u.username.lower() not in default_usernames
            })

        seed_database()

        primary_plant = Plant.query.first()
        for pu in preserved_users:
            existing = User.query.filter_by(username=pu['username']).first()
            if existing:
                # Keep any updated password hash (e.g., if admin changed their password)
                existing.password_hash = pu['password_hash']
            elif pu['is_custom']:
                restored = User(
                    username=pu['username'],
                    email=pu['email'],
                    password_hash=pu['password_hash'],
                    full_name=pu['full_name'],
                    role=pu['role'],
                    plant_id=primary_plant.id if primary_plant else None
                )
                db.session.add(restored)
        db.session.commit()

        from flask_login import login_user
        reloaded_curr = User.query.filter_by(username=active_username).first()
        if reloaded_curr:
            login_user(reloaded_curr)

        flash("Simulated industrial demo dataset re-initialized successfully. Custom user accounts preserved.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error resetting demo dataset: {str(e)}", "danger")

    return redirect(url_for('settings.index'))


@settings_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    """
    Self-service secure password update for the authenticated user.
    Requires verifying the current password, enforces minimum 8 characters,
    and updates using secure cryptographic hashing.
    """
    if request.method == 'POST':
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not current_user.check_password(current_password):
            flash("Verification failed: The current password you entered is incorrect.", "danger")
            return redirect(url_for('settings.change_password'))

        if len(new_password) < 8:
            flash("Security requirement: New password must be at least 8 characters long.", "danger")
            return redirect(url_for('settings.change_password'))

        if new_password != confirm_password:
            flash("Verification failed: New password and confirmation do not match.", "danger")
            return redirect(url_for('settings.change_password'))

        if current_password == new_password:
            flash("Notice: The new password cannot be the same as your current password.", "warning")
            return redirect(url_for('settings.change_password'))

        current_user.set_password(new_password)
        db.session.commit()
        flash("Password successfully updated. Your credentials have been cryptographically re-hashed.", "success")
        return redirect(url_for('settings.index'))

    return render_template('settings/change_password.html')


@settings_bp.route('/users/<int:user_id>/reset-password', methods=['POST'])
@login_required
def reset_user_password(user_id):
    """
    Allows Admin to reset an operator or staff member's password.
    """
    if current_user.role != 'Admin':
        flash("Permission Denied: Administrator role required to reset credentials.", "danger")
        return redirect(url_for('settings.user_list'))

    target_user = User.query.get_or_404(user_id)
    new_password = request.form.get('new_password', '')

    if len(new_password) < 8:
        flash("Security requirement: New password must be at least 8 characters long.", "danger")
        return redirect(url_for('settings.user_list'))

    target_user.set_password(new_password)
    db.session.commit()
    flash(f"Password for user '{target_user.username}' has been successfully reset.", "success")
    return redirect(url_for('settings.user_list'))
