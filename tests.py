"""執行：python tests.py   固定「今天」= 2026-12-07（週一），可重現。"""
from agent import parse
T = '2026-12-07'
cases = []


def case(name, text, check, answers=None):
    r = parse(text, T, answers)
    ok = bool(check(r))
    cases.append((name, text, ok))


ev = lambda r, i=0: r['events'][i]
case('絕對日期+時間', '12/15 23:59前繳交報告', lambda r: (ev(r)['date'], ev(r)['time'], ev(r)['kind']) == ('2026-12-15', '23:59', 'deadline'))
case('明天+下午', '明天下午3點開會', lambda r: (ev(r)['date'], ev(r)['time']) == ('2026-12-08', '15:00'))
case('後天，無時間', '後天要交健康檢查表', lambda r: (ev(r)['date'], ev(r)['time']) == ('2026-12-09', None))
case('下週三晚上', '下週三晚上7點社團開會', lambda r: (ev(r)['date'], ev(r)['time']) == ('2026-12-16', '19:00'))
case('中文年月日', '2026年12月20日 23:58 截止', lambda r: (ev(r)['date'], ev(r)['time']) == ('2026-12-20', '23:58'))
case('日期區間取結束日', 'AIM 報名：2026/11/1 00:00 至 2026/12/20 23:58', lambda r: (ev(r)['date'], ev(r)['time']) == ('2026-12-20', '23:58'))
case('這週日', '這週日 10:00 集合', lambda r: (ev(r)['date'], ev(r)['time']) == ('2026-12-13', '10:00'))
case('只寫週五→必須補問', '週五下午2點專題討論', lambda r: not r['events'] and [o['value'] for o in r['questions'][0]['options']] == ['2026-12-11', '2026-12-18'])
case('補問後採用答案', '週五下午2點專題討論', lambda r: (ev(r)['date'], ev(r)['time']) == ('2026-12-11', '14:00'), {'0': '2026-12-11'})
case('沒寫日期→補問', '期末考時間再通知大家', lambda r: not r['events'] and r['questions'][0]['type'] == 'date')
case('同時段衝突', '12/10 下午2點 專題討論\n12/10 下午2點 英文小考', lambda r: any(c['type'] == 'conflict' for c in r['conflicts']))
case('過期提醒', '11/30 截止繳交', lambda r: ev(r)['notes'] == ['已過期'])
case('重試：20號', '20號截止繳交', lambda r: ev(r)['date'] == '2026-12-20' and any(s['name'] == '重試' for s in r['steps']))
case('無關訊息→停止', '今天天氣很好哈哈', lambda r: r['stopped'] and not r['events'])

ok = sum(1 for *_, p in cases if p)
for name, text, p in cases:
    print(('PASS' if p else 'FAIL'), name, '|', text.replace('\n', ' / ')[:40])
print(f'\n結果：{ok}/{len(cases)} 通過')
raise SystemExit(0 if ok == len(cases) else 1)
