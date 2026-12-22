"""Phase 10-02: complete, non-destructive SQLite backup of a named save DB.

Backups belong to the already opened file-backed WorldStore. No browser path
input or overwrite, no reliance on copying a live .db file, and no restore,
download, upload, or delete endpoint. Files are deliberately ignored by Git.
"""
import os
import re
import hashlib
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

BACKUP_DIR = 'jp_backups'
NAME_PATTERN = re.compile(r'^jp-backup-(\d{8}T\d{6}Z)-([0-9a-f]{12})\.sqlite3$')


def _source(store):
    raw = getattr(store, 'path', None)
    if not isinstance(raw, (str, os.PathLike)) or str(raw) in ('', ':memory:'):
        return None
    path = Path(raw).resolve()
    if not path.is_file():
        raise ValueError('指定されたSQLite保存ファイルが存在しません。')
    return path


def _folder(path, create=False):
    # Keep separate databases in the same parent directory isolated from
    # each other's backup catalogs. Never reveal an original DB pathname.
    identity=hashlib.sha256(os.path.normcase(str(path)).encode('utf-8')).hexdigest()[:16]
    root=path.parent / BACKUP_DIR
    folder=root / identity
    for directory in (root,folder):
        if directory.is_symlink():
            raise ValueError('バックアップ先にシンボリックリンクは使用できません。')
        if create:
            directory.mkdir(mode=0o700, exist_ok=True)
        if directory.exists() and not directory.is_dir():
            raise ValueError('バックアップ先がフォルダーではありません。')
        if directory.is_symlink():
            raise ValueError('バックアップ先にシンボリックリンクは使用できません。')
    return folder


def _entry(file):
    match = NAME_PATTERN.fullmatch(file.name)
    if match is None or file.is_symlink() or not file.is_file():
        return None
    stat = file.stat()
    return {'filename':file.name, 'created_utc':match.group(1),
            'bytes':stat.st_size, 'restorable_now':False}


def backup_catalog(gateway):
    gateway.context()
    path = _source(gateway.m.store)
    if path is None:
        return {'enabled':False,'reason':'一時デモのメモリ世界はバックアップできません。',
                'backups':[],'can_restore':False,'can_delete':False}
    folder = _folder(path)
    files=[]
    if folder.is_dir():
        for file in folder.iterdir():
            item=_entry(file)
            if item:
                files.append(item)
    files.sort(key=lambda e:e['filename'],reverse=True)
    return {'enabled':True,'reason':'指定済みのSQLite保存ファイル全体が対象です。',
            'backups':files[:100],'truncated':len(files)>100,
            'can_restore':False,'can_delete':False}


def create_backup(gateway):
    """Write a verified, separate full DB snapshot and publish without overwrite."""
    gateway.context()
    store=gateway.m.store
    source=_source(store)
    if source is None:
        raise ValueError('一時デモ世界はバックアップ対象ではありません。')
    if store.connection.in_transaction:
        raise ValueError('更新トランザクション終了後にバックアップしてください。')
    folder=_folder(source,create=True)
    filename=('jp-backup-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
              +'-'+uuid4().hex[:12]+'.sqlite3')
    target=folder/filename
    # Create a temporary file next to the destination (same filesystem).
    # os.link below publishes only a fully verified image and raises if the
    # final name already exists, on Windows and on POSIX.
    fd,temporary=tempfile.mkstemp(prefix='.jp-backup-working-',suffix='.tmp',
                                 dir=str(folder))
    os.close(fd)
    working=Path(temporary)
    try:
        output=sqlite3.connect(str(working))
        try:
            store.connection.backup(output)
            row=output.execute('PRAGMA integrity_check').fetchone()
            if not row or row[0]!='ok':
                raise ValueError('SQLiteバックアップの整合性検証に失敗しました。')
            world_count=output.execute('SELECT COUNT(*) FROM worlds').fetchone()[0]
        finally:
            output.close()
        # os.link is create-if-absent: no overwrite even in a race.
        os.link(working,target)
        return {'status':'created','backup':_entry(target),
                'world_count':world_count,'source_unchanged':True,
                'restore_executed':False,'delete_executed':False}
    finally:
        working.unlink(missing_ok=True)
