"""Authentication and authorization dependencies (server-side checks only)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status

from .config import settings
from .db import db
from .security import csrf_ok, limiter, token_hash


def client_ip(request: Request) -> str:
    if settings.trust_proxy_headers:
        xff = request.headers.get('x-forwarded-for')
        if xff:
            return xff.split(',')[0].strip()
    return request.client.host if request.client else 'unknown'


def _session_from_request(request: Request) -> dict | None:
    token = request.cookies.get(settings.session_cookie)
    if not token:
        return None
    th = token_hash(token)
    with db() as conn:
        row = conn.execute(
            'SELECT s.token_hash, s.csrf_token, s.expires_at, u.id, u.name, u.email, u.role, u.is_active, u.is_builtin '
            'FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?', (th,)).fetchone()
        if not row:
            return None
        if row['expires_at'] < datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'):
            conn.execute('DELETE FROM sessions WHERE token_hash = ?', (th,))
            return None
        if not row['is_active'] or (row['is_builtin'] and not settings.demo_mode):
            return None
        return dict(row)


def current_user(request: Request) -> dict:
    sess = _session_from_request(request)
    if not sess:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Not signed in')
    return sess


def admin_user(request: Request, sess: dict = Depends(current_user)) -> dict:
    if sess.get('role') != 'admin':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Administrator access required')
    provided = request.headers.get('x-csrf-token')
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        if not csrf_ok(sess.get('csrf_token'), provided):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Missing or invalid CSRF token')
        key = f"admin-write:{sess['id']}"
        if not limiter.allow(key, 30, 60):
            raise HTTPException(status_code=429, detail='Too many administrative requests.',
                                headers={'Retry-After': str(max(1, limiter.retry_after(key, 60)))})
    return sess
