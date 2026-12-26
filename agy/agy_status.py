"""Antigravity CLI command provider. One JSON snapshot in, three ANSI rows out."""
from datetime import datetime
from pathlib import Path
import json
import math
import re
import runpy
import sys
import time
import unicodedata

HERE = Path(__file__).resolve().parent
BASE = HERE if (HERE / 'statusline.py').is_file() else HERE.parent / 'statusline'
UI = runpy.run_path(str(BASE / 'statusline.py'))
CLOCK = runpy.run_path(str(HERE / 'agy_clock.py'))
CAST = UI['CAST']
compact, duration = UI['compact'], UI['clock_text']
PAPER, SUB, SKY, MINT, AMBER, BLUSH, RED, LILAC, FAINT = (
    UI[n] for n in 'PAPER SUB SKY MINT AMBER BLUSH RED LILAC FAINT'.split())
SGR = re.compile(r'\033\[[0-9;]*m')
STATES = {
    'idle': ('ready', '就绪', MINT), 'working': ('working', '执行中', MINT),
    'thinking': ('thinking', '思考中', SKY), 'tool_use': ('working', '调用工具', MINT),
    'reviewing': ('thinking', '审阅中', LILAC), 'authenticating': ('waiting', '登录中', AMBER),
    'initializing': ('starting', '启动中', LILAC), 'error': ('waiting', '出错', RED),
}
POSES = {uri.rsplit('/', 1)[-1]: pose for uri, pose in UI['POSES'].items()}


def preferences():
    result = dict(UI['SETTINGS'])
    try:
        with (HERE / "settings.json").open("rb") as stream:
            extra = json.loads(stream.read(8193).decode("utf-8-sig"))
        if isinstance(extra, dict):
            for key in ('character', 'focus_file', 'width'):
                if key in extra:
                    result[key] = extra[key]
    except (OSError, ValueError, RecursionError):
        pass
    return result


def field(value, limit=42, tail=False):
    return UI['clean'](value, limit, tail) if isinstance(value, str) else ''


def obj(value):
    return value if isinstance(value, dict) else {}


def num(value):
    if type(value) in (float, int) and 0 <= value < 2**63 and math.isfinite(value):
        return value


def paint(value, color=PAPER, bold=False, bg=None):
    if value is None or value == '':
        return ''
    def rgb(code, hex_value):
        return [str(code), '2', *map(str, bytes.fromhex(hex_value[1:]))]
    codes = (['1'] if bold else []) + rgb(38, color)
    if bg:
        codes.extend(rgb(48, bg))
    return '\033[' + ';'.join(codes) + 'm' + str(value) + '\033[0m'


def draw(node, fg=PAPER, bg=None, bold=False):
    if isinstance(node, str):
        return paint(node, fg, bold, bg)
    props = node.get('props', {})
    return (' ' * props.get('gap', 0)).join(
        draw(ch, props.get('color', fg), props.get('background', bg), props.get('weight') == 'bold')
        for ch in node['children'] if ch is not None)


def width(s):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF'
               else 1 for c in SGR.sub('', s))


def fit(parts, budget):
    """Try whole fields, using each field's compact variant before dropping it."""
    out = ''
    for group in parts:
        gap = '  ' if out else ''
        for value in (group if isinstance(group, tuple) else (group,)):
            if value and width(out + gap + value) <= budget:
                out += gap + value
                break
    return out


def quota(data, model, now):
    """Keep weekly model groups separate. An amount without a maximum is not a percentage."""
    pools = {k: v for k, v in obj(data.get('quota')).items()
             if isinstance(k, str) and re.search(r'(^|[-_])week(ly)?$', k.lower())
             and isinstance(v, dict) and not v.get('disabled')}
    key = (field(model.get('id')) + ' ' + field(model.get('display_name'))).lower()
    group = 'gemini' if 'gemini' in key else '3p' if any(w in key for w in
            ('claude','anthropic','gpt','openai','3p-')) else None
    chosen = next((k for k in pools if group and k.lower().startswith(group)), None)
    if not chosen and len(pools) == 1:
        k = next(iter(pools))
        if not group or not k.lower().startswith(('gemini', '3p')):
            chosen = k
    bucket = pools.get(chosen, {})
    frac = num(bucket.get('remaining_fraction'))
    left = frac * 100 if frac is not None and frac <= 1 else None
    reset = None
    if isinstance(bucket.get('reset_time'), str):
        try:
            dt = datetime.fromisoformat(bucket['reset_time'].replace('Z', '+00:00'))
            if dt.tzinfo:
                reset = int(dt.timestamp())
        except (ValueError, OverflowError, OSError):
            pass
    if reset is None and num(bucket.get('reset_in_seconds')) is not None:
        reset = int(now + bucket['reset_in_seconds'])
    return chosen, left, num(bucket.get('remaining_amount')), reset


def actor(settings, state, focus, period, now, age, pct, left):
    mode = field(settings.get('character')) or 'house'
    local = datetime.fromtimestamp(now)
    duty = focus or {'count': (local.hour * 60 + local.minute) // 30}
    role, pose = CAST['selection'](mode, duty)
    rest = bool(focus and focus['phase'] == 'rest' and focus['left'] > 0)
    name = settings['name']
    if role == 'kohaku':
        mood = UI['Mood']()
        fixed = POSES.get(mode)
        mood.choose(now-age, state, fixed, pct, left, period[0], rest)
        pose, words = mood.choose(now, state, fixed, pct, left, period[0], rest)
    else:
        words = CAST['DIALOGUE']['line'](role, state, period[0], int(now // 28),
            low_quota=left is not None and left <= 5, high_context=pct is not None and pct >= 90,
            blush=pose == 19, soft=pose == 21, name=name)
    if rest:
        i = max(1, focus['count'])
        hour = datetime.fromtimestamp(focus['until'] - focus['duration']).hour
        words = (UI['FOCUS']['wording'](i, hour, name) if role == 'kohaku' else
                 CAST['DIALOGUE']['reminder'](role, i, hour, name=name))
    # agy starts a new process per redraw. Anchor the same keyframes to the wall clock.
    animator = UI['Animator']()
    animator.sample(pose, now - now % 16)
    frame, phase = animator.sample(pose, now)
    if settings.get('portrait') == 'font':
        icon = UI['portrait'](frame)
    elif role == 'kohaku':
        icon = UI['face'](pose, phase)
    else:
        icon = UI['guest_face'](role, pose, phase)
    label = paint(CAST['LABELS'][role], period[2] if role == 'kohaku' else CAST['TINT'][role], True)
    return [draw(row) for row in icon['children']], label, paint('「' + words + '」')


def meter(label, value, week=False):
    if value is None:
        return paint(label + ' —', SUB)
    color = (RED if value <= 5 else AMBER if value < 20 else MINT) if week else (
             MINT if value < 60 else AMBER if value < 85 else RED)
    parts = UI['gauge'](label, value, color, week)
    return ''.join(draw(p) for p in parts), draw(parts[0]) + draw(parts[-1]).replace(' ', '')


def line(label, value, color=SKY):
    return paint(label + ' ', SUB) + paint(value, color, True)


def render(data, settings, now, folder):
    stats = CLOCK['sample'](data, settings, now, folder)
    focus = stats.get('focus')
    local = datetime.fromtimestamp(now)
    period = UI['FOCUS']['daypart'](local.hour)
    automatic = num(data.get('terminal_width'))
    width_hint = num(settings.get('width')) or automatic or 120
    if automatic:
        width_hint = min(width_hint, automatic)
    budget = max(1, min(600, int(width_hint)) - 3)
    model = obj(data.get('model'))
    title = field(model.get('display_name')) or field(model.get('id')) or 'Antigravity'
    effort = field(model.get('effort'), 12)
    if effort and title.lower().endswith(' (' + effort.lower() + ')'):
        title = title[:-len(effort)-3]
    plan = settings.get('plan') or field(data.get('plan_tier'), 24)
    path = field(obj(data.get('workspace')).get('current_dir') or data.get('cwd'), 32, True)
    context = obj(data.get('context_window'))
    size = num(context.get('context_window_size')) or None
    pct = num(context.get('used_percentage'))
    if pct is None and num(context.get('remaining_percentage')) is not None:
        pct = 100 - context['remaining_percentage']
    if pct is not None and not 0 <= pct <= 100:
        pct = None
    bucket, left, amount, reset = quota(data, model, now)
    raw_state = field(data.get('agent_state'))
    state, status, color = STATES.get(raw_state, ('ready', '就绪', MINT))
    if data.get('tool_confirmation_pending'):
        state, status, color = 'waiting', '等待确认', AMBER
    icons, role, words = actor(settings, state, focus, period, now, stats['age'], pct, left)
    if budget >= 34:
        budget -= 15
        icons = [i + '  ' for i in icons]
    else:
        icons = ['', '', '']
    ident = paint(settings['name'], PAPER, True)
    model_text = paint(title, '#FFB4A5', True)
    if effort:
        model_text += paint(' ' + effort, LILAC)
    heading = ident + (paint(' · ', SUB) + paint(plan, AMBER, True) if plan else '')
    top = [(heading, ident), (paint('│', FAINT) + '  ' + model_text, model_text, paint(title, '#FFB4A5'))]
    where = paint(path, SKY)
    if width(fit(top, budget) + '  ' + where + '  ' + role + ' ' + words) <= budget:
        top.append(where)
    if bucket and left is not None and reset and 0 < reset-now <= 604800:
        fname = 'agy-weekly-' + ('gemini' if bucket.lower().startswith('gemini') else
                '3p' if bucket.lower().startswith('3p') else 'other') + '.json'
        tracker = UI['WeeklyUsage'](Path(folder) / fname)
        prediction = tracker.estimate(dict(window_minutes=10080, used_percent=100-left,
                                          resets_at=reset), now)
        if prediction:
            top.append(line('周额度', UI['forecast_label'](prediction), AMBER))
    top.append((role + ' ' + words, role))
    if where not in top:
        top.append(where)
    bottom = []
    ctx = meter('上下文', pct)
    if size:
        size_text = f"{int(size)//1048576}M" if size % 1048576 == 0 else compact(size)
        cap = paint(' / ', SUB) + paint(size_text, PAPER, True)
        bottom.append(tuple(x+cap for x in (ctx if isinstance(ctx,tuple) else (ctx,))))
    else:
        bottom.append(ctx)
    if left is not None:
        bottom.append(meter('周剩余', left, True))
    elif amount is not None:
        bottom.append(line('周剩余', compact(amount), MINT))
    else:
        bottom.append(paint('周剩余 —', SUB))
    if reset and (left is not None or amount is not None):
        bottom.append(paint(UI['reset_text'](reset-now), SUB))
    inp, out = num(context.get('total_input_tokens')), num(context.get('total_output_tokens'))
    if inp is not None:
        bottom.append(line('输入', compact(inp)))
    if out is not None:
        bottom.append(line('输出', compact(out), BLUSH))
    if inp is not None and out is not None:
        bottom.append(line('总计', compact(inp+out), PAPER))
    activity = [paint('● ' + status, color, True)]
    if stats['elapsed'] is not None:
        activity.append(line('本轮' if raw_state in ('thinking','working','tool_use','reviewing') else '上轮',
                             duration(stats['elapsed']), PAPER))
    if stats['speed']:
        activity.append(paint(f"≈{stats['speed']:.1f}", SKY, True) + paint(' tok/s', SUB))
    current = obj(context.get('current_usage'))
    cached = num(current.get('cache_read_input_tokens'))
    fresh = num(current.get('input_tokens'))
    if cached is not None and fresh is not None:
        tokens = fresh + cached + (num(current.get('cache_creation_input_tokens')) or 0)
        if tokens:
            activity.append(line('本次缓存占比', f'{100*cached/tokens:.1f}%', LILAC))
    mode = {'accept-edits':'接受编辑','auto':'自动','plan':'规划'}.get(field(data.get('cycle_mode')))
    if mode:
        activity.append(line('模式', mode, period[2]))
    agents = data.get('subagents')
    extra = []
    if isinstance(agents, list) and agents:
        done = sum(obj(a).get('status') == 'completed' for a in agents)
        extra.append(line('助手完成', f'{done}/{len(agents)}', MINT))
    for field_name, label in (('task_count','后台任务'),('artifact_count','产物'),('pending_input_count','排队')):
        count = num(data.get(field_name))
        if count:
            extra.append(line(label, int(count), period[2]))
    caption = field(data.get('conversation_title'), 24)
    if caption:
        extra.append(paint('› ' + caption, SUB))
    clock = []
    if focus:
        if focus['phase'] in ('focus','rest'):
            is_rest = focus['phase'] == 'rest'
            progress = min(10, max(0, int(10*(1-focus['left']/focus['duration']))))
            clock.extend([line('休息' if is_rest else '专注', duration(focus['left']),
                               BLUSH if is_rest else period[2]),
                          paint('━'*progress,period[2])+paint('━'*(10-progress),FAINT)])
        else:
            clock.append(paint('专注待机', SUB))
        clock.append(paint(f"今日 {focus['count']} 轮", SUB))
    clock += [paint(period[1]+period[0],period[2]), paint(local.strftime('%m/%d')+' 周'+
              UI['FOCUS']['WEEKDAYS'][local.weekday()],SUB), paint(local.strftime('%H:%M'),PAPER,True)]
    side = []
    if stats.get('today') is not None:
        side += [line('今日观测',compact(stats['today']),LILAC),line('7日', stats['trend'],MINT)]
    if cached is not None:
        side.append(line('本次缓存', compact(cached)))
    cost = num(obj(data.get('cost')).get('total_usd'))
    if cost is not None:
        side.append(line('估算', f'${cost:.3f}', AMBER))
    agy = paint('agy ' + field(data.get('version'),12), SUB)
    if not extra:
        extra.append(agy)
    room = min(66, budget-109) if budget >= 130 else 0
    if room and caption:
        # Preserve the conversation name when the right rail is already full.
        if caption not in fit(extra, room-2):
            activity.append(paint('› ' + caption, SUB))
    if room and role + ' ' + words not in fit(top, budget-room-2) and where in top:
        top.remove(where)
    if room and not side:
        side.append(paint('等待本会话用量', SUB))
    if room and cost is not None and '估算' not in fit(side, room-2):
        activity.append(line('估算', f'${cost:.3f}', AMBER))
    if not room:
        if focus and clock:
            top.insert(2, clock[0])
            if where in top and width(fit(top[:2],budget)+'  '+where+'  '+role+' '+words+'  '+clock[0]) > budget:
                top.remove(where)
        if role + ' ' + words not in fit(top, budget):
            if focus and clock and clock[0] in top and width(fit(activity, budget)) + 14 < budget:
                top.remove(clock[0])
                activity.insert(1, clock[0])
            if role + ' ' + words not in fit(top, budget) and focus and focus['phase']=='rest':
                activity.insert(1, words)
        activity.extend(extra+side)
    rows = []
    for icon, primary, secondary in zip(icons, (top,bottom,activity), (clock,side,extra)):
        right = fit(secondary, room-2) if room else ''
        left_part = fit(primary, budget - room - 2 if right else budget)
        if right:
            left_part += ' ' * (budget - room - width(left_part)) + paint('│ ', FAINT) + right
        rows.append(icon + (left_part or paint('·', SUB)))
    return '\n'.join(rows)


def main():
    raw = sys.stdin.buffer.read(1048577)
    try:
        data = json.loads(raw) if len(raw) <= 1048576 else {}
        body = render(obj(data), preferences(), time.time(), HERE)
    except (ValueError, OSError, TypeError, KeyError, OverflowError, RecursionError):
        body = paint("远野家 · 等待状态数据", SUB)
    sys.stdout.buffer.write(body.encode('utf-8', 'replace'))


if __name__ == '__main__':
    main()
