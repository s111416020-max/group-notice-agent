"""群組公告終結者 - Agent 核心（純 Python 標準函式庫，離線可執行）"""
import re
from datetime import date, datetime, timedelta

WD = {'一': 0, '二': 1, '三': 2, '四': 3, '五': 4, '六': 5, '日': 6, '天': 6}
WEEKNAME = '一二三四五六日'
DEADLINE_KW = ('截止', '繳交', '交', '報名', '收件', '上傳')
EVENT_KW = ('開會', '會議', '考試', '小考', '期中', '期末', '報告', '活動', '講座',
            '集合', '上課', '補考', '面試', '頒獎', '比賽', '競賽', '討論',
            '成績', '繳費', '演講', '社團', '聚餐', '作業')

P_FULL = re.compile(r'(\d{4})[/\-.年](\d{1,2})[/\-.月](\d{1,2})日?')
P_MD = re.compile(r'(?<![\d:])(\d{1,2})\s*[/月]\s*(\d{1,2})\s*日?(?![\d:])')
P_REL = re.compile(r'(大後天|今天|明天|後天)')
P_WEEK = re.compile(r'(下下|這|本|下)\s*(?:週|周|禮拜|星期)\s*([一二三四五六日天])')
P_BARE = re.compile(r'(?:週|周|禮拜|星期)\s*([一二三四五六日天])')
P_DAY = re.compile(r'(\d{1,2})\s*[號号]')  # 只在「重試」時啟用
T1 = re.compile(r'(上午|早上|中午|下午|晚上)?\s*(\d{1,2})\s*[:：]\s*(\d{2})')
T2 = re.compile(r'(上午|早上|中午|下午|晚上)?\s*(\d{1,2})\s*點\s*(半|(\d{1,2})\s*分?)?')


def _to_time(s):
    for pat in (T1, T2):
        m = pat.search(s)
        if not m:
            continue
        p, h = m.group(1), int(m.group(2))
        if pat is T1:
            mi = int(m.group(3))
        else:
            g = m.group(3)
            mi = 30 if g == '半' else (int(m.group(4)) if m.group(4) else 0)
        if p in ('下午', '晚上') and h < 12:
            h += 12
        if p == '中午' and h < 11:
            h += 12
        if h < 24 and mi < 60:
            return f'{h:02d}:{mi:02d}'
    return None


def _find_dates(s, retry):
    found, work = [], s
    pats = [('full', P_FULL), ('md', P_MD), ('rel', P_REL), ('week', P_WEEK), ('bare', P_BARE)]
    if retry:
        pats.append(('day', P_DAY))
    for kind, p in pats:
        for m in p.finditer(work):
            found.append((m.start(), m.end(), kind, m))
        work = p.sub(lambda m: ' ' * len(m.group(0)), work)
    return sorted(found, key=lambda x: x[0])


def _resolve(kind, m, base):
    """回傳 ('ok', date) / ('ask', [date,...]) / ('bad', None)"""
    try:
        if kind == 'full':
            return 'ok', date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if kind == 'md':
            d = date(base.year, int(m.group(1)), int(m.group(2)))
            if d < base - timedelta(days=60):
                d = d.replace(year=base.year + 1)
            return 'ok', d
        if kind == 'day':
            return 'ok', date(base.year, base.month, int(m.group(1)))
        if kind == 'rel':
            off = {'今天': 0, '明天': 1, '後天': 2, '大後天': 3}[m.group(1)]
            return 'ok', base + timedelta(days=off)
        mon = base - timedelta(days=base.weekday())
        if kind == 'week':
            k = {'這': 0, '本': 0, '下': 1, '下下': 2}[m.group(1)]
            return 'ok', mon + timedelta(days=WD[m.group(2)] + 7 * k)
        wd = WD[m.group(1)]  # 只寫「週X」→ 本週或下週，必須補問
        c = [d for d in (mon + timedelta(days=wd + 7 * k) for k in (0, 1)) if d >= base]
        return ('ok', c[0]) if len(c) == 1 else ('ask', c)
    except ValueError:
        return 'bad', None


def _label(d):
    return f'{d.month}/{d.day}（週{WEEKNAME[d.weekday()]}）'


def _pass(sents, base, answers, retry):
    events, questions = [], []
    for i, s in enumerate(sents):
        key = str(i)
        short = s[:20]
        dates = _find_dates(s, retry)
        kind = 'deadline' if any(k in s for k in DEADLINE_KW) else 'event'
        has_kw = any(k in s for k in DEADLINE_KW + EVENT_KW)
        d, t = None, None
        if dates and not has_kw:
            continue  # 有日期但看不出是事件（例如「今天天氣很好」）→ 忽略，不亂建事件
        if not dates:
            if not has_kw:
                continue
            if key in answers:
                d, t = date.fromisoformat(answers[key]), _to_time(s)
            else:
                questions.append({'id': i, 'type': 'date', 'text': f'「{short}」沒寫日期，是哪一天？'})
                continue
        else:
            pick = dates[-1] if len(dates) > 1 and ('至' in s or '到' in s) else dates[0]
            status, val = _resolve(pick[2], pick[3], base)
            if status == 'bad':
                questions.append({'id': i, 'type': 'date', 'text': f'「{short}」的日期看不懂，請指定。'})
                continue
            if status == 'ask':
                if key in answers:
                    d = date.fromisoformat(answers[key])
                else:
                    questions.append({'id': i, 'type': 'pick',
                                      'text': f'「{short}」只寫了星期，是哪一天？',
                                      'options': [{'label': _label(x), 'value': x.isoformat()} for x in val]})
                    continue
            else:
                d = val
            t = _to_time(s[pick[1]:]) or _to_time(s)
        notes = ['已過期'] if d < base else []
        events.append({'id': i, 'title': s[:36], 'date': d.isoformat(), 'time': t,
                       'kind': kind, 'weekday': '週' + WEEKNAME[d.weekday()], 'notes': notes})
    return events, questions


def parse(text, today, answers=None):
    base = date.fromisoformat(today)
    answers = answers or {}
    steps = []
    sents = [s.strip(' \t\u3000-•·*▪●') for s in re.split(r'[\n。！!？?；;]+', text)]
    sents = [s for s in sents if s]
    steps.append({'name': '拆解訊息', 'detail': f'切成 {len(sents)} 句'})

    events, questions = _pass(sents, base, answers, retry=False)
    unresolved = {q['id'] for q in questions if q['type'] == 'date'}
    if unresolved or (not events and not questions):
        e2, _ = _pass(sents, base, answers, retry=True)
        gain = [e for e in e2 if e['id'] in unresolved]
        if gain:
            got = {e['id'] for e in gain}
            events += gain
            questions = [q for q in questions if q['id'] not in got]
            steps.append({'name': '重試', 'detail': f'有 {len(got)} 句第一輪看不出日期，放寬規則（如「20號」）後找到了'})
        elif not events and not questions:
            steps.append({'name': '重試', 'detail': '第一輪沒找到日期，放寬規則再試一次，仍然沒有'})

    if not events and not questions:
        steps.append({'name': '停止', 'detail': '重試後仍找不到任何日期或事件，不亂猜，請人工確認原文'})
        return {'steps': steps, 'events': [], 'questions': [], 'conflicts': [], 'stopped': True}

    steps.append({'name': '辨識事件', 'detail': f'找到 {len(events)} 個事件，{len(questions)} 句需要補問'})
    steps.append({'name': '換算日期', 'detail': f'以 {today}（週{WEEKNAME[base.weekday()]}）為基準換算相對日期'})

    events.sort(key=lambda e: (e['date'], e['time'] or '99:99'))
    by = {}
    for e in events:
        by.setdefault(e['date'], []).append(e)
    conflicts = []
    for d, es in by.items():
        timed = {}
        for e in es:
            if e['time']:
                timed.setdefault(e['time'], []).append(e)
        for t, g in timed.items():
            if len(g) > 1:
                conflicts.append({'type': 'conflict',
                                  'text': f'{d} {t} 同時有 {len(g)} 件事：' + '、'.join(x['title'][:12] for x in g)})
        if len(es) >= 3:
            conflicts.append({'type': 'heavy', 'text': f'{d} 一天有 {len(es)} 件事，行程偏滿'})
    past = sum(1 for e in events if e['notes'])
    steps.append({'name': '檢查', 'detail': f'{len(conflicts)} 項衝突／過滿提醒，{past} 項已過期'})
    if questions:
        steps.append({'name': '補問', 'detail': f'有 {len(questions)} 處不確定，等你確認，不自行猜測'})
    else:
        steps.append({'name': '完成', 'detail': '全部確認，可匯出行事曆'})
    return {'steps': steps, 'events': events, 'questions': questions, 'conflicts': conflicts, 'stopped': False}


def to_ics(events):
    L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//AIM2026//GroupNoticeAgent//ZH', 'CALSCALE:GREGORIAN']
    stamp = datetime.now().strftime('%Y%m%dT%H%M%S')
    for i, e in enumerate(events):
        d = date.fromisoformat(e['date'])
        L += ['BEGIN:VEVENT', f'UID:{i}-{e["date"]}@group-notice-agent', f'DTSTAMP:{stamp}']
        if e.get('time'):
            h, m = map(int, e['time'].split(':'))
            st = datetime(d.year, d.month, d.day, h, m)
            L += [f'DTSTART:{st:%Y%m%dT%H%M%S}', f'DTEND:{st + timedelta(hours=1):%Y%m%dT%H%M%S}']
        else:
            L += [f'DTSTART;VALUE=DATE:{d:%Y%m%d}', f'DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}']
        title = e['title'].replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;')
        L += [f'SUMMARY:{"⏰ " if e.get("kind") == "deadline" else ""}{title}', 'END:VEVENT']
    L.append('END:VCALENDAR')
    return '\r\n'.join(L)
