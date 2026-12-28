"""Create or reset an administrator account.

    python3 -m backend.create_admin admin@example.com "Admin Name"

The password comes from ROADLENS_ADMIN_PASSWORD or an interactive prompt.
No password is written to logs or files.
"""
from __future__ import annotations

import getpass
import os
import sys
from datetime import datetime, timezone

from .config import settings
from .db import audit, db, init_db
from .security import hash_password


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print('Usage: python3 -m backend.create_admin email [name]')
        return 2
    email = argv[0].strip().lower()
    name = (argv[1] if len(argv) > 1 else 'Administrator').strip()
    if '@' not in email:
        print('Invalid email.')
        return 2
    password = os.environ.get('ROADLENS_ADMIN_PASSWORD') or getpass.getpass('Admin password (min 8 characters): ')
    if len(password) < 8:
        print('Password must be at least 8 characters.')
        return 2
    init_db()
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    with db() as conn:
        row = conn.execute('SELECT id FROM users WHERE email = ?', (email,)).fetchone()
        if row:
            conn.execute('UPDATE users SET password_hash = ?, role = ?, is_active = 1, name = ? WHERE id = ?',
                         (hash_password(password), 'admin', name, row['id']))
            conn.execute('DELETE FROM sessions WHERE user_id = ?', (row['id'],))
            action = 'reset admin password'
        else:
            conn.execute('INSERT INTO users (name, email, password_hash, role, is_active, is_builtin, created_at) VALUES (?, ?, ?, ?, 1, 0, ?)',
                         (name, email, hash_password(password), 'admin', now))
            action = 'created admin'
        audit(conn, 'cli_admin_provision', email, action, None)
    print(f'Admin ready: {email}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
