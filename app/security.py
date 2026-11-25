"""
SLUDGEWISE AI – Security, RBAC, Safe Redirect & Session CSRF Utilities
"""

import hmac
import secrets
from functools import wraps
from urllib.parse import urlparse, urljoin
from flask import request, session, abort, flash, redirect, url_for, current_app
from flask_login import current_user


def is_safe_redirect_url(target):
    """Validates that a redirect target belongs to the same host and uses HTTP/HTTPS."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ('http', 'https') and ref_url.netloc == test_url.netloc


def generate_csrf_token():
    """Generates or retrieves the session-bound cryptographic CSRF token."""
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(24)
    return session['_csrf_token']


def init_security(app):
    """
    Registers CSRF protection and template helpers on the Flask app.
    Automatically respects TESTING=True or WTF_CSRF_ENABLED=False for automated test suites.
    """
    app.jinja_env.globals['csrf_token'] = generate_csrf_token

    @app.before_request
    def csrf_protect():
        if app.config.get('TESTING') or not app.config.get('WTF_CSRF_ENABLED', True):
            return
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            # JSON API calls may pass X-CSRFToken header or same-origin JSON content-type
            if request.is_json or request.path.startswith('/api/') or '/api/' in request.path:
                header_token = request.headers.get('X-CSRFToken') or request.headers.get('X-CSRF-Token')
                session_token = session.get('_csrf_token')
                if header_token and session_token and hmac.compare_digest(str(header_token), str(session_token)):
                    return
                # Allow same-origin JSON fetch calls from authenticated sessions
                origin = request.headers.get('Origin') or request.headers.get('Referer')
                if origin and is_safe_redirect_url(origin):
                    return
            token = (
                request.form.get('csrf_token')
                or request.headers.get('X-CSRFToken')
                or request.headers.get('X-CSRF-Token')
            )
            session_token = session.get('_csrf_token')
            if not token or not session_token or not hmac.compare_digest(str(token), str(session_token)):
                abort(400, description="CSRF token missing or invalid. Please refresh the page and try again.")


def roles_required(*allowed_roles):
    """
    Role-Based Access Control decorator for industrial governance actions.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('auth.login'))
            if current_user.role not in allowed_roles:
                flash(
                    f"Permission Denied: Action requires {', '.join(allowed_roles)} role.",
                    "danger"
                )
                return redirect(request.referrer if is_safe_redirect_url(request.referrer) else url_for('dashboard.index'))
            return view_func(*args, **kwargs)
        return wrapped
    return decorator
