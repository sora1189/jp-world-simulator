"""09-03: explicit executive command preview, confirmation and rejection.

AI conversations are separate from these commands. This layer reuses the
existing CommandGateway one-use approval token and world fingerprint checks.
"""
import json
from .ai import OfflineParser


def draft(gateway, instruction, parser=None):
    if type(instruction) is not str or not 1<=len(instruction.strip())<=2000:
        raise ValueError('指示は1～2000文字で入力してください。')
    before=gateway.fingerprint()
    context=gateway.context()
    interpreter=parser if parser is not None else OfflineParser()
    raw=interpreter.parse(instruction.strip(),context)
    if gateway.fingerprint()!=before:
        raise ValueError('解釈中に世界が変化しました。新しい状態で再試行してください。')
    result=gateway.propose(raw)
    return {'instruction':instruction.strip(),'interpretation':json.loads(raw),
            'proposal':result,'is_preview':result['status']=='approval_required',
            'automatic_execution':False}


def confirm(gateway, token):
    if type(token) is not str or len(token)!=32 or not all(
            ch in '0123456789abcdef' for ch in token):
        raise ValueError('承認トークンが不正です。')
    return gateway.approve(token)


def cancel(gateway, token):
    if type(token) is not str or len(token)!=32 or not all(
            ch in '0123456789abcdef' for ch in token):
        raise ValueError('取消トークンが不正です。')
    if token not in gateway.pending:
        raise ValueError('期限切れまたは使用済みの候補です。')
    gateway.reject(token)
    return {'status':'rejected','action_executed':False}
