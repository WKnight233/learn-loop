"""Local binding transitions. Caller supplies trusted context and SQLite transaction."""
from datetime import datetime
from threading import Lock

_LOCK = Lock()
_IDENTITY = ('id', 'host', 'account', 'device', 'workspace_id', 'scope', 'goal_id', 'action')
_CONFIG = _IDENTITY + ('timezone', 'schedule', 'output', 'stop', 'status')


def entry(suffix):
    if suffix == 'learn-loop':
        return suffix
    suffix = suffix.removeprefix('learn-loop-')
    suffix = {'mock': 'assessment', 'career': 'goals'}.get(suffix, suffix)
    if suffix not in ('onboarding goals knowledge resources planning daily assessment '
                      'review growth dashboard automation').split():
        raise ValueError('未知入口')
    return 'learn-loop-' + suffix


def run_key(binding, action, window_utc):
    return binding, action, window_utc


def _require(p, fields):
    for field in fields:
        if not isinstance(p.get(field), str) or not p[field].strip():
            raise ValueError('缺少字段 ' + field)


def apply(data, kind, p):
    with _LOCK:
        return _apply(data, kind, p)


def _apply(data, kind, p):
    _require(p, _IDENTITY[:6] + ('action',))
    goal = data.get('goal_id')
    if p['workspace_id'] != data.get('workspace_id') or goal != p.get('goal_id'):
        raise ValueError('工作区或目标不匹配')
    if goal:
        if p['scope'] != 'goal' or p['action'] in ('budget', 'summary'):
            raise ValueError('目标范围不匹配')
        if 'task_id' in p and not any(t['id'] == p['task_id'] for t in data.get('tasks', [])):
            raise ValueError('任务不属于当前目标')
    elif goal is not None or p['scope'] != 'global' or p['action'] not in ('budget', 'summary') or 'task_id' in p:
        raise ValueError('全局仅允许预算或摘要')
    binding = data.get('automations', {}).get(p['id'])
    if binding and any(binding[k] != p.get(k) for k in _IDENTITY):
        raise ValueError('绑定身份或操作不匹配')
    if kind == 'automation':
        _require(p, _CONFIG[len(_IDENTITY):])
        if p['status'] not in ('active', 'paused', 'invalid', 'disabled'):
            raise ValueError('无效绑定状态')
        config = {k: p.get(k) for k in _CONFIG}
        if config['status'] == 'active':
            _active(data)
        data.setdefault('automations', {})[p['id']] = config
        return config.copy()
    if kind != 'automation_run' or not binding or binding['status'] != 'active':
        raise ValueError('未知操作或绑定不可用')
    _active(data)
    _require(p, ('window_utc', 'request_id'))
    window = p['window_utc']
    if len(window) != 20 or not window.endswith('Z'):
        raise ValueError('需要 UTC 秒级窗口')
    datetime.strptime(window, '%Y-%m-%dT%H:%M:%SZ')
    key = run_key(p['id'], p['action'], window)
    runs = data.get('automation_runs', [])
    record = next((r for r in runs if run_key(r['id'], r['action'], r['window_utc']) == key), None)
    status = p.get('status', 'running')
    if record and record.get('task_id') != p.get('task_id'):
        raise ValueError('窗口任务冲突')
    if status == 'running':
        if record and record['status'] != 'failed':
            return dict(record, execute=False)
        if not record:
            record = {k: p[k] for k in ('id', 'action', 'window_utc', 'request_id', 'task_id') if k in p}
            data.setdefault('automation_runs', []).append(record)
    elif (status not in ('failed', 'done') or not record or
          record['request_id'] != p['request_id'] or record['status'] != 'running'):
        raise ValueError('执行记录不匹配')
    record['status'] = status
    return dict(record, execute=status == 'running')


def _active(data):
    if data.get('status', 'active') != 'active':
        raise ValueError('当前范围已停止')
