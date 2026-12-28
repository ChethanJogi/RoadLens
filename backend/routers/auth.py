"""Session authentication: login, logout, current user."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from ..config import settings
from ..db import audit, db, get_state, now_iso
from ..deps import client_ip, current_user
from ..schemas import LoginRequest
from ..security import csrf_ok, limiter, new_csrf_token, new_session_token, token_hash, verify_password

router = APIRouter(prefix='/api/auth')


def _iso(dt: datetime) -> str:
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')


def _user_public(row) -> dict:
    return {'id': row['id'], 'name': row['name'], 'email': row['email'], 'role': row['role'],
            'is_active': bool(row['is_active']), 'created_at': row['created_at'] if 'created_at' in row.keys() else None}


@router.post('/login')
def login(req: LoginRequest, request: Request, response: Response):
    ip = client_ip(request)
    key_ip = 'login-ip:' + ip
    key_acct = 'login-acct:' + ip + ':' + req.email.strip().lower()
    max_attempts = settings.login_max_attempts
    window = settings.login_window_seconds
    if not limiter.allow(key_ip, max_attempts * 3, window) or not limiter.allow(key_acct, max_attempts, window):
        retry = limiter.retry_after(key_acct, window) or limiter.retry_after(key_ip, window)
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=f'Too many sign-in attempts. Try again in {retry} seconds.', headers={'Retry-After': str(retry)})
    email = req.email.strip().lower()
    token, csrf, user = None, None, None
    with db() as conn:
        row = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        ok = (bool(row) and bool(row['is_active'])
              and (settings.demo_mode or not row['is_builtin'])
              and verify_password(req.password, row['password_hash']))
        if not ok:
            # committed: failed attempts must appear in the audit log
            audit(conn, 'login_failed', email, 'wrong email or password', ip)
        else:
            token = new_session_token()
            csrf = new_csrf_token()
            expires = datetime.now(timezone.utc) + timedelta(hours=settings.session_hours)
            conn.execute('INSERT INTO sessions (token_hash, user_id, csrf_token, created_at, expires_at, ip, user_agent) VALUES (?, ?, ?, ?, ?, ?, ?)',
                         (token_hash(token), row['id'], csrf, now_iso(), _iso(expires), ip, request.headers.get('user-agent', '')[:200]))
            conn.execute('DELETE FROM sessions WHERE expires_at < ?', (now_iso(),))
            audit(conn, 'login', email, 'session created', ip)
            user = _user_public(row)
    if not ok:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Wrong email or password.')
    response.set_cookie(settings.session_cookie, token, max_age=settings.session_hours * 3600, httponly=True,
                        samesite='strict', secure=settings.cookie_secure, path='/')
    return {'ok': True, 'user': user, 'csrf_token': csrf, 'notice': get_state('notice', '')}


@router.post('/logout')
def logout(request: Request, response: Response, sess: dict = Depends(current_user)):
    if not csrf_ok(sess['csrf_token'], request.headers.get('x-csrf-token')):
        raise HTTPException(status_code=403, detail='Missing or invalid CSRF token')
    with db() as conn:
        conn.execute('DELETE FROM sessions WHERE token_hash = ?', (sess['token_hash'],))
        audit(conn, 'logout', sess['email'], 'session removed', client_ip(request))
    response.delete_cookie(settings.session_cookie, path='/', httponly=True, secure=settings.cookie_secure, samesite='strict')
    return {'ok': True}


@router.get('/me')
def me(sess: dict = Depends(current_user)):
    with db() as conn:
        row = conn.execute('SELECT id, name, email, role, is_active, created_at FROM users WHERE id = ?', (sess['id'],)).fetchone()
    return {'ok': True, 'user': _user_public(row), 'csrf_token': sess['csrf_token'], 'notice': get_state('notice', '')}
