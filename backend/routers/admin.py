"""Administrator endpoints. Every route requires an admin session and, for mutating
requests, a valid CSRF header (checked in deps.admin_user)."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import tempfile
import threading
import logging

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from ..config import settings, ROOT
from ..db import audit, db, get_state, now_iso, set_state
from ..deps import admin_user, client_ip
from ..schemas import CreateUserRequest, NoticeRequest, PromoteRequest, UpdateUserRequest
from ..security import hash_password
from ..services import data as D
from ml import model_registry
from ml.train import train_and_register

router = APIRouter(prefix='/api/admin')
logger = logging.getLogger(__name__)


def _admin_audit(request: Request, sess: dict, action: str, detail: str = '') -> None:
    with db() as conn:
        audit(conn, action, sess['email'], detail, client_ip(request))


# ---------------- users ----------------
@router.get('/users')
def list_users(sess: dict = Depends(admin_user)):
    with db() as conn:
        rows = conn.execute('SELECT id, name, email, role, is_active, is_builtin, created_at FROM users ORDER BY id').fetchall()
    return {'users': [{'id': r['id'], 'name': r['name'], 'email': r['email'], 'role': r['role'],
                       'is_active': bool(r['is_active']), 'builtin': bool(r['is_builtin']), 'created_at': r['created_at']} for r in rows]}


@router.post('/users', status_code=201)
def create_user(req: CreateUserRequest, request: Request, sess: dict = Depends(admin_user)):
    with db() as conn:
        if conn.execute('SELECT 1 FROM users WHERE email = ?', (req.email,)).fetchone():
            raise HTTPException(status_code=409, detail='That email already has an account.')
        cur = conn.execute('INSERT INTO users (name, email, password_hash, role, is_active, is_builtin, created_at) VALUES (?, ?, ?, ?, 1, 0, ?)',
                           (req.name, req.email, hash_password(req.password), req.role, now_iso()))
        uid = cur.lastrowid
        audit(conn, 'admin_create_user', sess['email'], f'created {req.email} ({req.role})', client_ip(request))
    return {'ok': True, 'user': {'id': uid, 'name': req.name, 'email': req.email, 'role': req.role, 'is_active': True}}


@router.patch('/users/{user_id}')
def update_user(user_id: int, req: UpdateUserRequest, request: Request, sess: dict = Depends(admin_user)):
    replacement = hash_password(req.password) if req.password is not None else None
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail='User not found.')
        additions, args = [], []
        if req.role is not None:
            if row['email'] == sess['email'] and req.role != 'admin':
                raise HTTPException(status_code=400, detail='You cannot remove your own admin role.')
            if row['role'] == 'admin' and req.role != 'admin':
                n_admin = conn.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND is_active = 1").fetchone()['n']
                if n_admin <= 1:
                    raise HTTPException(status_code=400, detail='At least one active administrator is required.')
            additions.append('role = ?'); args.append(req.role)
        if req.is_active is not None:
            if user_id == sess['id'] and not req.is_active:
                raise HTTPException(status_code=400, detail='You cannot deactivate your own account.')
            additions.append('is_active = ?'); args.append(1 if req.is_active else 0)
        if req.password is not None:
            additions.append('password_hash = ?'); args.append(replacement)
        if additions:
            args.append(user_id)
            conn.execute(f"UPDATE users SET {', '.join(additions)} WHERE id = ?", args)
            if req.is_active is False or req.password is not None or req.role is not None:
                conn.execute('DELETE FROM sessions WHERE user_id = ?', (user_id,))
            audit(conn, 'admin_update_user', sess['email'], f'updated user {row["email"]}', client_ip(request))
    return {'ok': True}


@router.delete('/users/{user_id}')
def delete_user(user_id: int, request: Request, sess: dict = Depends(admin_user)):
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail='User not found.')
        if user_id == sess['id']:
            raise HTTPException(status_code=400, detail='You cannot remove your own account.')
        if row['role'] == 'admin':
            n_admin = conn.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND is_active = 1").fetchone()['n']
            if n_admin <= 1:
                raise HTTPException(status_code=400, detail='At least one active administrator is required.')
        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        audit(conn, 'admin_delete_user', sess['email'], f'removed user {row["email"]}', client_ip(request))
    return {'ok': True}


# ---------------- audit and notice ----------------
@router.get('/audit')
def audit_list(limit: int = 100, sess: dict = Depends(admin_user)):
    limit = max(1, min(limit, 500))
    with db() as conn:
        rows = conn.execute('SELECT time, user_email, action, detail, ip FROM audit_log ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
    return {'entries': [dict(r) for r in rows]}


@router.get('/notice')
def get_notice(sess: dict = Depends(admin_user)):
    with db() as conn:
        row = conn.execute("SELECT value, updated_by, updated_at FROM app_state WHERE key = 'notice'").fetchone()
    return {'text': row['value'] if row else '', 'updated_by': row['updated_by'] if row else None, 'updated_at': row['updated_at'] if row else None}


@router.put('/notice')
def put_notice(req: NoticeRequest, request: Request, sess: dict = Depends(admin_user)):
    text = req.text.strip()
    set_state('notice', text, sess['email'])
    _admin_audit(request, sess, 'admin_update_notice', 'notice updated' if text else 'notice cleared')
    return {'ok': True, 'text': text}


# ---------------- datasets ----------------
def _validate_upload(content: bytes) -> dict:
    if not content:
        return {'ok': False, 'errors': ['File is empty.']}
    if len(content) > settings.max_upload_bytes:
        return {'ok': False, 'errors': [f'File is larger than {settings.max_upload_bytes} bytes.']}
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        return {'ok': False, 'errors': ['File must be UTF-8 CSV text.']}
    if '\x00' in text:
        return {'ok': False, 'errors': ['CSV text must not contain NUL characters.']}
    first = text.partition('\n')[0]
    if '<html' in first.lower() or '<!doctype' in first.lower():
        return {'ok': False, 'errors': ['File looks like HTML, not CSV.']}
    try:
        reader = csv.reader(io.StringIO(text), strict=True)
        rows = []
        for row in reader:
            if len(rows) == 200001:
                return {'ok': False, 'errors': ['Too many rows (limit 200,000).']}
            rows.append(row)
    except csv.Error as exc:
        return {'ok': False, 'errors': [f'CSV parse error: {exc}']}
    if len(rows) < 2:
        return {'ok': False, 'errors': ['CSV must have a header row and at least one data row.']}
    header = [h.strip() for h in rows[0]]
    if any(not h for h in header):
        return {'ok': False, 'errors': ['Header contains an empty column name.']}
    if len(set(header)) != len(header):
        return {'ok': False, 'errors': ['Header contains duplicate column names.']}
    width = len(header)
    bad_rows = [i for i, r in enumerate(rows[1:], 2) if len(r) != width]
    if bad_rows:
        return {'ok': False, 'errors': [f'Rows with the wrong column count: {bad_rows[:10]}']}
    key_candidates = [c for c in ('region', 'district', 'station', 'District', 'Station') if c in header]
    if key_candidates:
        key_candidates.extend(c for c in ('scope', 'year', 'feature_group', 'feature_label') if c in header)
    dup_keys = 0
    missing = {}
    if key_candidates:
        seen = set()
        key_idx = [header.index(c) for c in key_candidates]
        for r in rows[1:]:
            k = tuple(r[i] for i in key_idx)
            if k in seen:
                dup_keys += 1
            seen.add(k)
    for i, h in enumerate(header):
        n = sum(1 for r in rows[1:] if r[i].strip() == '')
        if n:
            missing[h] = n
    warnings = []
    if dup_keys:
        warnings.append(f'{dup_keys} rows share the same {"+".join(key_candidates)} key')
    return {'ok': True, 'errors': [], 'warnings': warnings, 'rows': len(rows) - 1, 'columns': header,
            'missing': missing, 'duplicate_keys': dup_keys}


@router.get('/datasets')
def admin_datasets(sess: dict = Depends(admin_user)):
    with db() as conn:
        rows = conn.execute('SELECT id, name, filename, sha256, rows, columns, status, validation_json, uploaded_by, uploaded_at FROM datasets ORDER BY id DESC').fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d['columns'] = json.loads(d['columns']) if d.get('columns') else []
        d['validation'] = json.loads(d['validation_json']) if d.get('validation_json') else None
        d.pop('validation_json', None)
        out.append(d)
    return {'datasets': out, 'note': 'Uploaded files are validated and stored for review. They do not change the active model or the site data automatically.'}


@router.post('/datasets', status_code=201)
async def upload_dataset(request: Request, file: UploadFile = File(...), sess: dict = Depends(admin_user)):
    name = (file.filename or 'upload.csv').replace('\\', '/').split('/')[-1][:120]
    if not name.lower().endswith('.csv'):
        raise HTTPException(status_code=400, detail='Only .csv files are accepted.')
    try:
        content = await file.read(settings.max_upload_bytes + 1)
    finally:
        await file.close()
    check = _validate_upload(content)
    status = 'validated' if check.get('ok') else 'rejected'
    digest = hashlib.sha256(content).hexdigest()
    stored = ''
    if check.get('ok'):
        directory = os.path.abspath(settings.uploads_dir)
        os.makedirs(directory, exist_ok=True)
        stored = os.path.join(directory, f'{digest}.csv')
        if not os.path.isfile(stored):
            temp = None
            try:
                with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
                    temp = stream.name
                    stream.write(content)
                os.replace(temp, stored)
                temp = None
            finally:
                if temp is not None:
                    os.unlink(temp)
    if stored:
        try:
            stored = os.path.relpath(stored, ROOT)
        except ValueError:
            pass  # A Windows uploads directory can reside on a different drive.
    with db() as conn:
        cur = conn.execute(
            'INSERT INTO datasets (name, filename, stored_path, sha256, rows, columns, status, validation_json, uploaded_by, uploaded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (name.rsplit('.', 1)[0], name, stored, digest,
             check.get('rows'), json.dumps(check.get('columns', [])), status, json.dumps(check), sess['email'], now_iso()))
        did = cur.lastrowid
        audit(conn, 'admin_upload_dataset', sess['email'], f'{name}: {status}', client_ip(request))
    if not check.get('ok'):
        raise HTTPException(status_code=422, detail={'message': 'Dataset rejected by validation', 'errors': check.get('errors', []), 'dataset_id': did})
    return {'ok': True, 'id': did, 'status': status, 'validation': check}


# ---------------- training jobs and model management ----------------
_training_lock = threading.Lock()


def recover_interrupted_jobs() -> None:
    """Recover training rows left by a stopped single-process server."""
    if not _training_lock.acquire(blocking=False):
        return
    try:
        with db() as conn:
            conn.execute("UPDATE training_jobs SET status = 'failed', finished_at = ?, log = ? WHERE status IN ('queued', 'running')",
                         (now_iso(), 'Interrupted by a server restart. Review artifacts before retrying.'))
    finally:
        _training_lock.release()


def _job_run(job_id: int, actor: str) -> None:
    """Run training in a background thread. train_and_register never replaces the active
    model on an existing registry; promotion stays an explicit admin action."""
    with db() as conn:
        conn.execute("UPDATE training_jobs SET status = 'running', started_at = ? WHERE id = ?", (now_iso(), job_id))
    try:
        out = train_and_register(write_files=True)
        ch = out['chrono']
        result = {
            'selected_forecast_model': ch['selected_forecast_model'],
            'baseline_mae_2024': ch['baseline']['MAE'],
            'best_trained': (ch['best_trained'] or {}).get('model'),
            'best_trained_mae_2024': (ch['best_trained'] or {}).get('MAE'),
            'active_forecast_unchanged': out['registry'].get('active_forecast'),
            'note': 'Training does not replace the active model. Promote explicitly after review.',
        }
        D.clear_caches()
        with db() as conn:
            conn.execute("UPDATE training_jobs SET status = 'succeeded', finished_at = ?, result_json = ?, log = ? WHERE id = ?",
                         (now_iso(), json.dumps(result), 'completed', job_id))
            audit(conn, 'admin_training_job', actor, 'training succeeded', None)
    except Exception:
        logger.exception('RoadLens training job %s failed', job_id)
        with db() as conn:
            conn.execute("UPDATE training_jobs SET status = 'failed', finished_at = ?, log = ? WHERE id = ?",
                         (now_iso(), 'Training failed. Check the local server log.', job_id))
            audit(conn, 'admin_training_job', actor, 'training failed', None)


@router.get('/jobs')
def list_jobs(sess: dict = Depends(admin_user)):
    with db() as conn:
        rows = conn.execute('SELECT id, status, requested_by, requested_at, started_at, finished_at, result_json, log FROM training_jobs ORDER BY id DESC LIMIT 50').fetchall()
    return {'jobs': [{'id': r['id'], 'status': r['status'], 'requested_by': r['requested_by'], 'requested_at': r['requested_at'],
                      'started_at': r['started_at'], 'finished_at': r['finished_at'],
                      'result': json.loads(r['result_json']) if r['result_json'] else None,
                      'log': (r['log'] or '')[-1000:]} for r in rows]}


@router.post('/training', status_code=202)
def start_training(request: Request, sess: dict = Depends(admin_user)):
    if not _training_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail='A training job is already running.')
    try:
        with db() as conn:
            running = conn.execute("SELECT id FROM training_jobs WHERE status IN ('queued', 'running')").fetchone()
            if running:
                _training_lock.release()
                raise HTTPException(status_code=409, detail='A training job is already queued or running.')
            cur = conn.execute("INSERT INTO training_jobs (status, requested_by, requested_at) VALUES ('queued', ?, ?)", (sess['email'], now_iso()))
            job_id = cur.lastrowid
            audit(conn, 'admin_training_request', sess['email'], f'job {job_id}', client_ip(request))
    except HTTPException:
        raise
    except Exception:
        _training_lock.release()
        raise

    def runner():
        try:
            _job_run(job_id, sess['email'])
        finally:
            _training_lock.release()

    try:
        threading.Thread(target=runner, name=f'roadlens-training-{job_id}', daemon=True).start()
    except RuntimeError:
        _training_lock.release()
        with db() as conn:
            conn.execute("UPDATE training_jobs SET status = 'failed', finished_at = ?, log = ? WHERE id = ?",
                         (now_iso(), 'The training worker could not start.', job_id))
        raise HTTPException(status_code=503, detail='The training worker could not start.') from None
    return {'ok': True, 'job_id': job_id, 'status': 'queued', 'note': 'Training runs in the background. It will not change the active model.'}


@router.get('/jobs/{job_id}')
def get_job(job_id: int, sess: dict = Depends(admin_user)):
    with db() as conn:
        r = conn.execute('SELECT id, status, requested_by, requested_at, started_at, finished_at, result_json, log FROM training_jobs WHERE id = ?', (job_id,)).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail='Job not found.')
    return {'id': r['id'], 'status': r['status'], 'requested_by': r['requested_by'], 'requested_at': r['requested_at'],
            'started_at': r['started_at'], 'finished_at': r['finished_at'],
            'result': json.loads(r['result_json']) if r['result_json'] else None, 'log': (r['log'] or '')[-1000:]}


@router.post('/models/promote')
def promote(req: PromoteRequest, request: Request, sess: dict = Depends(admin_user)):
    if not _training_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail='Model management is busy. Retry after training finishes.')
    try:
        reg = model_registry.load_registry()
        if req.model_id not in reg.get('models', {}):
            raise HTTPException(status_code=404, detail='Model not found in registry.')
        if req.model_id != 'naive-last-year':
            raise HTTPException(status_code=409, detail='This model has no published preferred forecast. Only the previous-year baseline can serve that role.')
        entry = model_registry.promote_forecast(reg, req.model_id, actor=sess['email'], reason=req.reason)
        model_registry.save_registry(reg)
        D.clear_caches()
    finally:
        _training_lock.release()
    _admin_audit(request, sess, 'admin_promote_model', f'{req.model_id}: {req.reason}')
    return {'ok': True, 'active_forecast': req.model_id, 'model': entry}


@router.post('/models/rollback')
def rollback(req: PromoteRequest, request: Request, sess: dict = Depends(admin_user)):
    if req.model_id != 'naive-last-year':
        raise HTTPException(status_code=409, detail='Rollback requires a model with a published preferred forecast.')
    if not _training_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail='Model management is busy. Retry after training finishes.')
    try:
        reg = model_registry.load_registry()
        entry = model_registry.rollback_forecast(reg, req.model_id, actor=sess['email'], reason=req.reason)
        model_registry.save_registry(reg)
        D.clear_caches()
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        _training_lock.release()
    _admin_audit(request, sess, 'admin_rollback_model', f'{req.model_id}: {req.reason}')
    return {'ok': True, 'active_forecast': req.model_id, 'model': entry}


@router.get('/health')
def admin_health(sess: dict = Depends(admin_user)):
    reg = D.registry()
    with db() as conn:
        users = conn.execute('SELECT COUNT(*) AS n FROM users').fetchone()['n']
        sessions = conn.execute('SELECT COUNT(*) AS n FROM sessions').fetchone()['n']
    artifacts = {n: os.path.exists(os.path.join(D.ARTIFACTS, n)) for n in ('registry.json', 'deployed.json', 'metrics.json', 'lasso-2023-2024.joblib')}
    usage = None
    try:
        st = os.statvfs(ROOT)
        usage = {'free_mb': int(st.f_bavail * st.f_frsize / 1048576)}
    except Exception:
        pass
    return {'status': 'ok', 'time': now_iso(), 'environment': settings.env, 'demo_mode': settings.demo_mode,
            'users': users, 'active_sessions': sessions, 'artifacts': artifacts,
            'active_forecast': reg.get('active_forecast'), 'explanation_model': reg.get('explanation_model'),
            'llm_configured': bool(settings.gemini_api_key or settings.openai_api_key), 'disk': usage}
