"""Phase 10-03: non-destructive restore and independent single-world branching.

Restore NEVER overwrites the active save. It creates a separate verified SQLite
file under a fixed local directory. World branching also creates a separate DB,
retaining only the selected world. Neither action changes the running gateway,
the source save, or the original backup.
"""
import hashlib
import os
import secrets
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

from .ui_backups import _folder, _source, NAME_PATTERN
from .world import SCHEMA_VERSION

RESTORE_DIR = 'jp_restores'
TOKEN_TTL = 600


def _quoted(column):
    return '"' + column.replace('"', '""') + '"'


def _read_only(path):
    # Path.as_uri works for both Windows drive letters and POSIX paths.
    return sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)


def _fingerprint(path):
    digest=hashlib.sha256()
    with open(path,'rb') as stream:
        while True:
            block=stream.read(1024*1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _inspect(connection):
    if connection.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
        raise ValueError('SQLite整合性検査に失敗しました。')
    if connection.execute('PRAGMA foreign_key_check').fetchone() is not None:
        raise ValueError('外部キーの整合性検査に失敗しました。')
    tables={r[0] for r in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    if not {'worlds','entities','events'}.issubset(tables):
        raise ValueError('JPセーブとして必要なテーブルがありません。')
    result=[dict(zip(('world_id','name','date','schema_version'),r))
            for r in connection.execute(
                'SELECT world_id,name,"current_date",schema_version FROM worlds ORDER BY world_id')]
    if not result:
        raise ValueError('保存済み世界がありません。')
    if any(w['schema_version']!=SCHEMA_VERSION for w in result):
        raise ValueError('対応外の世界スキーマがあります。')
    return result


def _destination(source):
    # A separate root avoids silently turning a restored file into an
    # active backup, and keeps different source DBs isolated.
    identity=hashlib.sha256(os.path.normcase(str(source)).encode('utf-8')).hexdigest()[:16]
    root=source.parent/RESTORE_DIR
    folder=root/identity
    for d in (root,folder):
        if d.is_symlink():
            raise ValueError('復元先にリンクは使用できません。')
        d.mkdir(mode=0o700,exist_ok=True)
        if not d.is_dir() or d.is_symlink():
            raise ValueError('復元先が安全なフォルダーではありません。')
    return folder


def _backup_path(gateway,filename):
    if type(filename) is not str or NAME_PATTERN.fullmatch(filename) is None:
        raise ValueError('指定されたバックアップ名が不正です。')
    source=_source(gateway.m.store)
    if source is None:
        raise ValueError('一時メモリ世界は復元できません。')
    folder=_folder(source)
    file=folder/filename
    if file.is_symlink() or not file.is_file():
        raise ValueError('指定のバックアップが見つからないか、リンクです。')
    return file


def _publish(gateway,source_connection,kind,keep_world=None):
    """Materialize and verify a new DB; never replace a pre-existing path."""
    live=_source(gateway.m.store)
    if live is None:
        raise ValueError('一時メモリ世界では実行できません。')
    if gateway.m.conn.in_transaction:
        raise ValueError('未完了のDBトランザクションがあります。')
    folder=_destination(live)
    name=('jp-restored-' if kind=='restore' else 'jp-branch-')+secrets.token_hex(12)+'.sqlite3'
    target=folder/name
    fd,tmp=tempfile.mkstemp(prefix='.jp-restore-work-',suffix='.tmp',dir=folder)
    os.close(fd)
    stage=Path(tmp)
    try:
        with closing(sqlite3.connect(stage)) as output:
            source_connection.backup(output)
            if keep_world is not None:
                output.execute('PRAGMA foreign_keys=ON')
                # Reject unrecognized unscoped tables rather than silently
                # leaking another world's information into a new branch.
                all_tables=[r[0] for r in output.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
                allowed_global={'memory_term','memory_index_state'}
                for table in all_tables:
                    columns={r[1] for r in output.execute('PRAGMA table_info('+_quoted(table)+')')}
                    if table!='worlds' and 'world_id' not in columns and table not in allowed_global:
                        raise ValueError('未対応の共通テーブルがあるため安全な世界線複製を中止しました。')
                with output:
                    for table in all_tables:
                        if table=='worlds':
                            continue
                        columns={r[1] for r in output.execute(
                            'PRAGMA table_info('+_quoted(table)+')')}
                        if 'world_id' in columns:
                            output.execute('DELETE FROM '+_quoted(table)+' WHERE world_id!=?',
                                           (keep_world,))
                    output.execute('DELETE FROM worlds WHERE world_id!=?', (keep_world,))
            worlds=_inspect(output)
            if keep_world is not None and (
                    len(worlds)!=1 or worlds[0]['world_id']!=keep_world):
                raise ValueError('世界線の分離検証に失敗しました。')
            if output.execute('PRAGMA journal_mode').fetchone()[0].lower()=='wal':
                output.execute('PRAGMA wal_checkpoint(TRUNCATE)')
            output.commit()
        # Hardlink only AFTER output is closed and the image is verified.
        # Recheck the published file from a separate read-only connection.
        with closing(_read_only(stage)) as checked:
            _inspect(checked)
        os.link(stage,target)
        return {'status':'created','kind':kind,
                'relative_path':str(Path(RESTORE_DIR)/folder.name/name).replace('\\','/'),
                'filename':name,'worlds':worlds,'original_save_unchanged':True,
                'backup_unchanged':True,'overwrote_existing_file':False,
                'session_world_unchanged':True}
    finally:
        stage.unlink(missing_ok=True)


class SaveTransfers:
    def __init__(self):
        self.pending={}

    def _issue(self,operation,source,worlds,checksum,filename=None,world_id=None):
        token=secrets.token_hex(16)
        self.pending.clear()  # only the latest preview is actionable
        self.pending[token]={'operation':operation,'source':source,
            'checksum':checksum,'filename':filename,'world_id':world_id,
            'expires_at':time.monotonic()+TOKEN_TTL}
        return {'status':'confirmation_required','operation':operation,
                'token':token,'expires_in_seconds':TOKEN_TTL,
                'worlds':worlds,'will_overwrite_active_save':False,
                'will_modify_original_backup':False,
                'output':'new_separate_sqlite_file','changes_current_world':False}

    def preview_restore(self,gateway,filename):
        gateway.context()
        file=_backup_path(gateway,filename)
        with closing(_read_only(file)) as db:
            worlds=_inspect(db)
        return self._issue('restore',str(_source(gateway.m.store)),worlds,
                           _fingerprint(file),filename=filename)

    def preview_clone(self,gateway):
        gateway.context()
        source=_source(gateway.m.store)
        if source is None:
            raise ValueError('メモリ世界は独立ファイルに複製できません。')
        world_id=gateway.m.world_id
        item=gateway.m.store.get_world(world_id)
        if item is None:
            raise ValueError('世界が見つかりません。')
        world={'world_id':world_id,'name':item['name'],
               'date':item['current_date'],'schema_version':item['schema_version']}
        return self._issue('clone',str(source),[world],gateway.fingerprint(),
                           world_id=world_id)

    def confirm(self,gateway,token):
        if type(token) is not str or len(token)!=32 or any(
                c not in '0123456789abcdef' for c in token):
            raise ValueError('確認トークンが不正です。')
        item=self.pending.pop(token,None)
        if item is None:
            raise ValueError('確認期限切れ、または使用済みの候補です。')
        if item['expires_at']<time.monotonic():
            raise ValueError('確認の有効期限を過ぎました。')
        gateway.context()
        current=_source(gateway.m.store)
        if current is None or str(current)!=item['source']:
            raise ValueError('別のセーブへ切り替わりました。')
        if item['operation']=='restore':
            file=_backup_path(gateway,item['filename'])
            if _fingerprint(file)!=item['checksum']:
                raise ValueError('バックアップがプレビュー後に変更されました。')
            with closing(_read_only(file)) as db:
                _inspect(db)
                return _publish(gateway,db,'restore')
        if item['operation']=='clone':
            if gateway.m.world_id!=item['world_id'] or (
                    gateway.fingerprint()!=item['checksum']):
                raise ValueError('世界線がプレビュー後に変化しました。')
            return _publish(gateway,gateway.m.conn,'clone',item['world_id'])
        raise ValueError('未対応の操作です。')

    def reject(self,token):
        if type(token) is not str or token not in self.pending:
            raise ValueError('使用済みまたは不明な確認候補です。')
        self.pending.pop(token)
        return {'status':'rejected','file_created':False}
