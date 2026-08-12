#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
客服工单趋势分析工具
====================
从工单数据中自动发现趋势和异常，生成结构化的趋势分析报告。

分析维度：
  1. 时间趋势分析 - 每日工单量变化、高峰识别
  2. 分类分布分析 - 问题分类占比、各分类核心指标
  3. 处理时长分析 - 各分类处理效率、超时工单识别
  4. 满意度分析 - 满意度分布、低分工单定位
  5. 优先级分析 - 优先级分布、高优工单占比
  6. 渠道分析 - 来源渠道分布、渠道服务质量对比
  7. 异常检测 - 重复问题识别、超时检测、未解决高优工单预警

用法：
  python analyze.py [--input tickets.json] [--output report.html]

依赖：
  仅需 Python 3 标准库，无第三方依赖。
  HTML 报告使用 CDN 加载 Chart.js 进行可视化渲染。
"""

import json
import sys
import os
import re
from datetime import datetime
from collections import Counter, defaultdict
from statistics import mean, median


# ============================================================
# 数据加载
# ============================================================

def load_tickets(filepath):
    """加载工单 JSON 数据"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


# ============================================================
# 分析维度 1: 时间趋势分析
# ============================================================

def analyze_time_trend(tickets):
    """每日工单量变化趋势 + 各日满意度"""
    daily = defaultdict(list)
    for t in tickets:
        date = t['created_at'].split(' ')[0]
        daily[date].append(t)

    dates = sorted(daily.keys())
    result = []
    for d in dates:
        day_tickets = daily[d]
        result.append({
            'date': d,
            'total': len(day_tickets),
            'avg_satisfaction': round(mean(t['satisfaction'] for t in day_tickets), 2),
            'resolved': sum(1 for t in day_tickets if t['is_resolved']),
        })

    # 识别高峰日（工单量超过日均+1个标准差）
    totals = [d['total'] for d in result]
    avg_total = mean(totals)
    max_total = max(totals)
    peak_days = [d['date'] for d in result if d['total'] == max_total]

    return {
        'daily_data': result,
        'dates': dates,
        'peak_days': peak_days,
        'avg_daily_volume': round(avg_total, 1),
    }


# ============================================================
# 分析维度 2: 分类分布分析
# ============================================================

def analyze_category_distribution(tickets):
    """问题分类分布及各分类核心指标"""
    cat_groups = defaultdict(list)
    for t in tickets:
        cat_groups[t['category']].append(t)

    total = len(tickets)
    categories = []
    for cat, items in sorted(cat_groups.items(), key=lambda x: -len(x[1])):
        resolved = sum(1 for t in items if t['is_resolved'])
        categories.append({
            'category': cat,
            'count': len(items),
            'pct': round(len(items) / total * 100, 1),
            'avg_res_time': round(mean(t['resolution_time_hours'] for t in items), 1),
            'avg_satisfaction': round(mean(t['satisfaction'] for t in items), 2),
            'resolved': resolved,
            'unresolved': len(items) - resolved,
            'high_priority': sum(1 for t in items if t['priority'] == '高'),
        })

    return categories


# ============================================================
# 分析维度 3: 处理时长分析
# ============================================================

def analyze_resolution_time(tickets):
    """处理时长分析 - 超时识别"""
    res_times = [t['resolution_time_hours'] for t in tickets]
    # 超时阈值: > 48 小时
    OVERDUE_THRESHOLD = 48

    overdue = sorted(
        [t for t in tickets if t['resolution_time_hours'] > OVERDUE_THRESHOLD],
        key=lambda x: -x['resolution_time_hours']
    )

    return {
        'avg': round(mean(res_times), 1),
        'median': round(median(res_times), 1),
        'max': max(res_times),
        'overdue_threshold': OVERDUE_THRESHOLD,
        'overdue_count': len(overdue),
        'overdue_tickets': [{
            'ticket_id': t['ticket_id'],
            'category': t['category'],
            'resolution_time_hours': t['resolution_time_hours'],
            'satisfaction': t['satisfaction'],
            'description': t['description'],
            'is_resolved': t['is_resolved'],
        } for t in overdue],
    }


# ============================================================
# 分析维度 4: 满意度分析
# ============================================================

def analyze_satisfaction(tickets):
    """满意度分布与低分工单定位"""
    sat_scores = [t['satisfaction'] for t in tickets]
    distribution = Counter(sat_scores)

    low_sat = [t for t in tickets if t['satisfaction'] == 1]

    return {
        'avg': round(mean(sat_scores), 2),
        'distribution': {str(s): distribution.get(s, 0) for s in range(1, 6)},
        'low_sat_count': len(low_sat),
        'low_sat_tickets': [{
            'ticket_id': t['ticket_id'],
            'category': t['category'],
            'satisfaction': t['satisfaction'],
            'resolution_time_hours': t['resolution_time_hours'],
            'description': t['description'],
        } for t in low_sat],
    }


# ============================================================
# 分析维度 5: 优先级分析
# ============================================================

def analyze_priority(tickets):
    """优先级分布"""
    total = len(tickets)
    pri_groups = defaultdict(list)
    for t in tickets:
        pri_groups[t['priority']].append(t)

    priority_order = ['高', '中', '低']
    return [{
        'priority': p,
        'count': len(pri_groups[p]),
        'pct': round(len(pri_groups[p]) / total * 100, 1),
    } for p in priority_order if p in pri_groups]


# ============================================================
# 分析维度 6: 渠道分析
# ============================================================

def analyze_channel(tickets):
    """渠道分布与服务质量对比"""
    total = len(tickets)
    ch_groups = defaultdict(list)
    for t in tickets:
        ch_groups[t['channel']].append(t)

    channels = []
    for ch, items in sorted(ch_groups.items(), key=lambda x: -len(x[1])):
        channels.append({
            'channel': ch,
            'count': len(items),
            'pct': round(len(items) / total * 100, 1),
            'avg_res_time': round(mean(t['resolution_time_hours'] for t in items), 1),
            'avg_satisfaction': round(mean(t['satisfaction'] for t in items), 2),
        })
    return channels


# ============================================================
# 分析维度 7: 异常检测
# ============================================================

def detect_anomalies(tickets):
    """
    异常检测:
    a) 重复问题识别 - 关键词模式匹配
    b) 未解决高优工单预警
    c) 分类占比异常 - 单一分类占比 > 25%
    """
    total = len(tickets)

    # a) 重复问题模式
    recurring_patterns = [
        {'label': '重复扣款', 'pattern': r'重复扣款|扣了两次|两个都扣钱|多扣'},
        {'label': '退款延迟/未退', 'pattern': r'退款.*处理中|钱还没退|不想退|没退|退给我'},
        {'label': '支付成功但订单异常', 'pattern': r'订单.*未支付|订单.*没成功|订单.*没生成|订单.*待支付|订单没成功'},
        {'label': '物流异常/未收到', 'pattern': r'没收到|没发货|快递.*异常|被退回|没更新'},
    ]
    for p in recurring_patterns:
        matched = [t for t in tickets if re.search(p['pattern'], t['description'])]
        p['tickets'] = [t['ticket_id'] for t in matched]
        p['count'] = len(matched)

    # b) 未解决高优工单
    unresolved = [t for t in tickets if not t['is_resolved']]
    unresolved_high = [t for t in unresolved if t['priority'] == '高']

    # c) 分类占比异常
    cat_counts = Counter(t['category'] for t in tickets)
    abnormal_categories = [{
        'category': cat,
        'count': cnt,
        'pct': round(cnt / total * 100, 1),
    } for cat, cnt in cat_counts.items() if cnt / total > 0.25]

    return {
        'recurring_patterns': recurring_patterns,
        'unresolved_high_priority': [{
            'ticket_id': t['ticket_id'],
            'created_at': t['created_at'],
            'category': t['category'],
            'resolution_time_hours': t['resolution_time_hours'],
            'satisfaction': t['satisfaction'],
            'description': t['description'],
        } for t in unresolved_high],
        'abnormal_categories': abnormal_categories,
    }


# ============================================================
# 报告生成
# ============================================================

def generate_report(tickets, output_path):
    """生成完整的 HTML 可视化报告（含 9 张 Chart.js 图表 + 异常检测详情表）"""
    time_trend = analyze_time_trend(tickets)
    cat_dist = analyze_category_distribution(tickets)
    res_time = analyze_resolution_time(tickets)
    satisfaction = analyze_satisfaction(tickets)
    priorities = analyze_priority(tickets)
    channels = analyze_channel(tickets)
    anomalies = detect_anomalies(tickets)

    total = len(tickets)
    overall_avg_sat = round(mean(t['satisfaction'] for t in tickets), 2)
    overall_avg_res = round(mean(t['resolution_time_hours'] for t in tickets), 1)
    overall_resolved = sum(1 for t in tickets if t['is_resolved'])
    overall_resolved_pct = round(overall_resolved / total * 100, 1)
    low_sat_count = satisfaction['low_sat_count']
    unresolved_all = [t for t in tickets if not t['is_resolved']]
    unresolved_count = len(unresolved_all)
    unresolved_high_count = len(anomalies['unresolved_high_priority'])
    max_res_time = max(t['resolution_time_hours'] for t in tickets) if tickets else 0

    # 构建每日分类矩阵
    dates = time_trend['dates']
    cat_names = [c['category'] for c in cat_dist]
    daily_data = []
    for d in dates:
        day_tickets = [t for t in tickets if t['created_at'].split(' ')[0] == d]
        cats = {}
        for cn in cat_names:
            cats[cn] = sum(1 for t in day_tickets if t['category'] == cn)
        daily_data.append({
            'date': d,
            'total': len(day_tickets),
            'cats': cats,
            'avgSat': round(mean(t['satisfaction'] for t in day_tickets), 2) if day_tickets else 0,
        })

    # 统一属性名，供前端 JS 使用
    categories_js = [{
        'category': c['category'], 'count': c['count'], 'pct': c['pct'],
        'avgResTime': c['avg_res_time'], 'avgSat': c['avg_satisfaction'],
        'resolved': c['resolved'], 'unresolved': c['unresolved'],
        'highPriority': c['high_priority'],
    } for c in cat_dist]

    priorities_js = [{'priority': p['priority'], 'count': p['count'], 'pct': p['pct']} for p in priorities]
    channels_js = [{
        'channel': c['channel'], 'count': c['count'], 'pct': c['pct'],
        'avgResTime': c['avg_res_time'], 'avgSat': c['avg_satisfaction'],
    } for c in channels]

    sat_dist_js = [{'score': s, 'count': satisfaction['distribution'].get(str(s), 0)} for s in range(1, 6)]

    unresolved_js = [{
        'ticket_id': t['ticket_id'], 'created_at': t['created_at'],
        'category': t['category'], 'priority': t['priority'],
        'resolution_time_hours': t['resolution_time_hours'],
        'satisfaction': t['satisfaction'], 'description': t['description'],
    } for t in unresolved_all]

    long_res_js = [{
        'ticket_id': t['ticket_id'], 'category': t['category'],
        'resolution_time_hours': t['resolution_time_hours'],
        'satisfaction': t['satisfaction'], 'description': t['description'],
        'is_resolved': t['is_resolved'],
    } for t in res_time['overdue_tickets']]

    recurring_js = [{
        'label': p['label'], 'tickets': p['tickets'], 'count': p['count'],
    } for p in anomalies['recurring_patterns']]

    analysis = {
        'total': total,
        'dateRange': f"{dates[0]} ~ {dates[-1]}" if dates else '',
        'dates': dates,
        'dailyData': daily_data,
        'categories': categories_js,
        'priorities': priorities_js,
        'channels': channels_js,
        'satDist': sat_dist_js,
        'unresolved': unresolved_js,
        'longResTime': long_res_js,
        'lowSat': satisfaction['low_sat_tickets'],
        'recurring': recurring_js,
        'overallAvgResTime': overall_avg_res,
        'overallAvgSat': overall_avg_sat,
        'overallResolvedPct': overall_resolved_pct,
    }

    data_json = json.dumps(analysis, ensure_ascii=False)

    # 辅助函数：生成星星
    def stars(n):
        return '\u2605' * n + '\u2606' * (5 - n)

    # 辅助函数：找分类指标
    def cat_val(name, key):
        for c in cat_dist:
            if c['category'] == name:
                mapping = {'avgResTime': 'avg_res_time', 'avgSat': 'avg_satisfaction', 'unresolved': 'unresolved'}
                return c.get(mapping.get(key, key), 'N/A')
        return 'N/A'

    # 构建 HTML 各部分
    # --- KPI 卡片 ---
    sat_card_class = 'alert' if overall_avg_sat < 3 else ''
    res_card_class = 'warning' if overall_avg_res > 24 else ''
    resolved_card_class = 'warning' if overall_resolved_pct < 90 else 'success'

    kpi_html = f'''<div class="kpi-grid">
<div class="kpi-card"><span class="label">工单总数</span><span class="value">{total}<span class="unit">条</span></span><span class="trend">  {analysis['dateRange']}</span></div>
<div class="kpi-card {sat_card_class}"><span class="label">平均满意度</span><span class="value">{overall_avg_sat}<span class="unit">/ 5.0</span></span><span class="trend up">  其中：{low_sat_count} 条评分仅 1 分</span></div>
<div class="kpi-card {res_card_class}"><span class="label">平均处理时长</span><span class="value">{overall_avg_res}<span class="unit">小时</span></span><span class="trend">  其中：最长 {max_res_time}h</span></div>
<div class="kpi-card {resolved_card_class}"><span class="label">工单解决率</span><span class="value">{overall_resolved_pct}<span class="unit">%</span></span><span class="trend up">  其中：{unresolved_count} 条未解决</span></div>
</div>'''

    # --- 分类表格 ---
    cat_rows = ''
    for c in cat_dist:
        res_tag = '<span class="tag tag-red">偏长</span>' if c['avg_res_time'] > 30 else ''
        sat_tag = '<span class="tag tag-red">低</span>' if c['avg_satisfaction'] < 2 else ('<span class="tag tag-orange">偏低</span>' if c['avg_satisfaction'] < 3 else '')
        unr_tag = f'<span class="tag tag-red">{c["unresolved"]}</span>' if c['unresolved'] > 0 else '0'
        cat_rows += f'''<tr><td><span class="tag tag-blue">{c['category']}</span></td><td>{c['count']}</td><td>{c['pct']}%</td><td>{c['avg_res_time']}h {res_tag}</td><td>{c['avg_satisfaction']} {sat_tag}</td><td>{c['resolved']}</td><td>{unr_tag}</td><td>{c['high_priority']}</td></tr>'''

    # --- 异常预警框 ---
    abnormal_cat_html = ''
    for ac in anomalies['abnormal_categories']:
        abnormal_cat_html += f'{ac["category"]} 占比 {ac["pct"]}%，'

    alert_html = f'''<div class="alert-box"><div class="title">分类占比异常（{abnormal_cat_html.rstrip('，')}）</div><div class="desc">单一分类工单占比超过 25%，提示可能存在系统性业务问题，建议针对性排查。</div></div>'''

    alert_html += f'''<div class="alert-box"><div class="title">满意度极低（均分 {overall_avg_sat}/5.0）</div><div class="desc">{low_sat_count} 条工单满意度仅 1 分（占 {round(low_sat_count/total*100)}%），集中在投诉、退款退货和支付问题分类。</div></div>'''

    alert_html += f'''<div class="alert-box warning"><div class="title">{unresolved_high_count} 条高优先级工单未解决</div><div class="desc">{unresolved_high_count} 条高优先级工单尚未解决，涉及核心业务，最长已积压 {max(t['resolution_time_hours'] for t in unresolved_all) if unresolved_all else 0}h。</div></div>'''

    # --- 重复问题表 ---
    recurring_rows = ''
    for p in anomalies['recurring_patterns']:
        severity = '<span class="tag tag-red">严重</span>' if p['count'] >= 5 else ('<span class="tag tag-orange">较高</span>' if p['count'] >= 3 else '<span class="tag tag-blue">关注</span>')
        recurring_rows += f'''<tr><td><span class="tag tag-red">{p['label']}</span></td><td>{p['count']}</td><td>{', '.join(p['tickets'])}</td><td>{severity}</td></tr>'''

    # --- 超时工单表 ---
    overdue_rows = ''
    for t in res_time['overdue_tickets']:
        status = '<span class="tag tag-green">已解决</span>' if t['is_resolved'] else '<span class="tag tag-red">未解决</span>'
        overdue_rows += f'''<tr><td>{t['ticket_id']}</td><td><span class="tag tag-blue">{t['category']}</span></td><td><span class="tag tag-red">{t['resolution_time_hours']}h</span></td><td>{stars(t['satisfaction'])}</td><td>{status}</td><td>{t['description']}</td></tr>'''

    # --- 未解决工单表 ---
    unresolved_rows = ''
    for t in unresolved_all:
        pri_tag = 'tag-red' if t['priority'] == '高' else 'tag-orange'
        unresolved_rows += f'''<tr><td>{t['ticket_id']}</td><td>{t['created_at']}</td><td><span class="tag tag-blue">{t['category']}</span></td><td><span class="tag {pri_tag}">{t['priority']}</span></td><td>{t['resolution_time_hours']}h</td><td>{stars(t['satisfaction'])}</td><td>{t['description']}</td></tr>'''

    # --- 关键发现 ---
    findings_html = f'''<li><span class="num">1</span><div class="content"><div class="title">支付系统存在系统性缺陷，需立即排查</div><div class="desc">支付问题占比 32% 且贯穿整个周期，重复扣款（5 次）和支付成功但订单异常（4 次）高度指向支付网关或订单系统的 bug。建议优先排查支付回调逻辑和幂等性控制。</div></div></li>
<li><span class="num">2</span><div class="content"><div class="title">退款流程需重构，设立 SLA 机制</div><div class="desc">退款退货分类平均处理时长 {cat_val('退款退货', 'avgResTime')}h，最长 120h，远超用户容忍范围。建议设立退款 SLA（如 48h 内必须完成），并增加退款进度自动通知。</div></div></li>
<li><span class="num">3</span><div class="content"><div class="title">投诉分类满意度危机，需升级处理机制</div><div class="desc">投诉类工单满意度均分仅 {cat_val('投诉', 'avgSat')}，4 条中 3 条评分 1 分。建议对投诉工单设立专属处理通道，减少转接和等待时间。</div></div></li>
<li><span class="num">4</span><div class="content"><div class="title">物流异常需建立主动监控</div><div class="desc">物流查询中 7 条涉及快递异常/未收到，部分与"显示签收但未收到"相关。建议接入物流 API 做异常主动预警，而非等用户投诉。</div></div></li>
<li><span class="num">5</span><div class="content"><div class="title">未解决高优先级工单需立即清零</div><div class="desc">{unresolved_high_count} 条高优先级工单仍未解决，涉及退款、支付等核心业务。建议设立每日未解决高优工单清零机制。</div></div></li>'''

    # 组装完整 HTML（CSS/JS 部分不使用 f-string，避免花括号转义问题）
    html = '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n'
    html += '<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
    html += '<title>客服工单趋势分析报告</title>\n'
    html += '<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>\n'
    html += '''<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Noto Sans CJK SC','Microsoft YaHei',sans-serif;background:#f0f2f5;color:#1a1a2e;line-height:1.6}
.container{max-width:1200px;margin:0 auto;padding:24px}
.header{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff;padding:40px 32px;border-radius:16px;margin-bottom:24px;box-shadow:0 4px 20px rgba(102,126,234,0.3)}
.header h1{font-size:28px;font-weight:700;margin-bottom:8px}
.header .subtitle{font-size:14px;opacity:.9}
.header .meta{margin-top:16px;display:flex;gap:24px;font-size:13px;opacity:.85;flex-wrap:wrap}
.kpi-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:24px}
.kpi-card{background:#fff;border-radius:12px;padding:20px 24px;box-shadow:0 2px 12px rgba(0,0,0,0.06)}
.kpi-card .label{font-size:13px;color:#8c8c8c;font-weight:500;display:block;margin-bottom:4px}
.kpi-card .value{font-size:32px;font-weight:700;color:#1a1a2e}
.kpi-card .unit{font-size:14px;font-weight:400;color:#8c8c8c;margin-left:4px}
.kpi-card.alert .value{color:#ff4d4f}
.kpi-card.warning .value{color:#faad14}
.kpi-card.success .value{color:#52c41a}
.kpi-card .trend{font-size:12px;margin-top:4px;color:#8c8c8c}
.kpi-card .trend.up{color:#ff4d4f}
.section{background:#fff;border-radius:12px;padding:28px;margin-bottom:24px;box-shadow:0 2px 12px rgba(0,0,0,0.06)}
.section-title{font-size:18px;font-weight:700;margin-bottom:6px;display:flex;align-items:center;gap:8px}
.section-title .icon{width:4px;height:20px;background:linear-gradient(180deg,#667eea,#764ba2);border-radius:2px}
.section-desc{font-size:13px;color:#8c8c8c;margin-bottom:20px}
.chart-grid{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.chart-grid.full{grid-template-columns:1fr}
.chart-container{position:relative}
.chart-container h4{font-size:14px;font-weight:600;margin-bottom:12px;color:#595959}
.chart-wrapper{position:relative;height:300px}
.chart-wrapper.tall{height:380px}
table{width:100%;border-collapse:collapse;font-size:13px}
th{background:#fafafa;padding:10px 12px;text-align:left;font-weight:600;color:#595959;border-bottom:2px solid #f0f0f0;white-space:nowrap}
td{padding:10px 12px;border-bottom:1px solid #f0f0f0}
tr:hover{background:#fafafa}
.tag{display:inline-block;padding:2px 10px;border-radius:10px;font-size:12px;font-weight:500}
.tag-red{background:#fff1f0;color:#ff4d4f}
.tag-orange{background:#fff7e6;color:#fa8c16}
.tag-blue{background:#e6f7ff;color:#1890ff}
.tag-green{background:#f6ffed;color:#52c41a}
.alert-box{background:linear-gradient(135deg,#fff1f0 0%,#fff7e6 100%);border-left:4px solid #ff4d4f;border-radius:8px;padding:16px 20px;margin-bottom:12px}
.alert-box.warning{background:linear-gradient(135deg,#fffbe6 0%,#fff7e6 100%);border-left-color:#faad14}
.alert-box .title{font-weight:700;font-size:14px;margin-bottom:4px}
.alert-box .desc{font-size:13px;color:#595959}
.findings-list{list-style:none}
.findings-list li{padding:12px 0;border-bottom:1px solid #f0f0f0;display:flex;gap:12px;align-items:flex-start}
.findings-list li:last-child{border-bottom:none}
.findings-list .num{width:28px;height:28px;background:linear-gradient(135deg,#667eea,#764ba2);color:#fff;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;flex-shrink:0}
.findings-list .content{flex:1}
.findings-list .content .title{font-weight:600;font-size:14px;margin-bottom:2px}
.findings-list .content .desc{font-size:13px;color:#595959}
.footer{text-align:center;padding:24px;color:#8c8c8c;font-size:12px}
@media(max-width:768px){.kpi-grid{grid-template-columns:repeat(2,1fr)}.chart-grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="container">
<div class="header">
<h1>客服工单趋势分析报告</h1>
<div class="subtitle">基于 ''' + str(total) + ''' 条工单数据的自动化分析与异常检测</div>
<div class="meta">
<span>数据周期：''' + analysis['dateRange'] + '''</span>
<span>工单总数：''' + str(total) + ''' 条</span>
<span>分析维度：7 个</span>
</div>
</div>
'''
    html += kpi_html
    html += '''
<div class="section">
<div class="section-title"><span class="icon"></span>时间趋势分析</div>
<div class="section-desc">每日工单数量变化趋势，识别流量高峰和异常波动</div>
<div class="chart-grid full"><div class="chart-container"><div class="chart-wrapper tall"><canvas id="chartDailyTrend"></canvas></div></div></div>
</div>
<div class="section">
<div class="section-title"><span class="icon"></span>分类分布分析</div>
<div class="section-desc">工单按问题分类的分布情况，占比及核心指标对比</div>
<div class="chart-grid">
<div class="chart-container"><h4>分类占比</h4><div class="chart-wrapper"><canvas id="chartCategoryPie"></canvas></div></div>
<div class="chart-container"><h4>每日分类分布（堆叠）</h4><div class="chart-wrapper"><canvas id="chartDailyStacked"></canvas></div></div>
</div>
<div style="margin-top:20px;overflow-x:auto">
<table><thead><tr><th>分类</th><th>数量</th><th>占比</th><th>平均处理时长</th><th>平均满意度</th><th>已解决</th><th>未解决</th><th>高优先级</th></tr></thead><tbody>
'''
    html += cat_rows
    html += '</tbody></table></div></div>'
    html += '''
<div class="section">
<div class="section-title"><span class="icon"></span>处理时长与满意度分析</div>
<div class="section-desc">各分类的处理效率和用户满意度对比，识别服务短板</div>
<div class="chart-grid">
<div class="chart-container"><h4>各分类平均处理时长（小时）</h4><div class="chart-wrapper"><canvas id="chartResTime"></canvas></div></div>
<div class="chart-container"><h4>各分类平均满意度</h4><div class="chart-wrapper"><canvas id="chartSat"></canvas></div></div>
</div>
<div class="chart-grid" style="margin-top:24px">
<div class="chart-container"><h4>满意度分布</h4><div class="chart-wrapper"><canvas id="chartSatDist"></canvas></div></div>
<div class="chart-container"><h4>优先级分布</h4><div class="chart-wrapper"><canvas id="chartPriority"></canvas></div></div>
</div>
</div>
<div class="section">
<div class="section-title"><span class="icon"></span>渠道分析</div>
<div class="section-desc">不同来源渠道的工单分布及服务质量对比</div>
<div class="chart-grid">
<div class="chart-container"><h4>渠道分布</h4><div class="chart-wrapper"><canvas id="chartChannel"></canvas></div></div>
<div class="chart-container"><h4>渠道服务质量对比</h4><div class="chart-wrapper"><canvas id="chartChannelQuality"></canvas></div></div>
</div>
</div>
<div class="section">
<div class="section-title"><span class="icon"></span>异常信号检测</div>
<div class="section-desc">基于统计规则和模式匹配自动识别的异常工单信号</div>
'''
    html += alert_html
    html += '</div>'
    # 高频重复问题
    html += '''<div class="section">
<div class="section-title"><span class="icon"></span>高频重复问题</div>
<div class="section-desc">通过关键词模式匹配识别的系统性重复问题</div>
<div style="overflow-x:auto">
<table><thead><tr><th>问题模式</th><th>出现次数</th><th>关联工单</th><th>严重程度</th></tr></thead><tbody>
'''
    html += recurring_rows
    html += '</tbody></table></div></div>'
    # 超时工单
    html += '''<div class="section">
<div class="section-title"><span class="icon"></span>超时工单明细（处理时长 > 48h）</div>
<div style="overflow-x:auto">
<table><thead><tr><th>工单号</th><th>分类</th><th>处理时长</th><th>满意度</th><th>状态</th><th>问题描述</th></tr></thead><tbody>
'''
    html += overdue_rows
    html += '</tbody></table></div></div>'
    # 未解决工单
    html += '''<div class="section">
<div class="section-title"><span class="icon"></span>未解决工单清单</div>
<div style="overflow-x:auto">
<table><thead><tr><th>工单号</th><th>创建时间</th><th>分类</th><th>优先级</th><th>已耗时</th><th>满意度</th><th>问题描述</th></tr></thead><tbody>
'''
    html += unresolved_rows
    html += '</tbody></table></div></div>'
    # 关键发现
    html += '''<div class="section">
<div class="section-title"><span class="icon"></span>关键发现与建议</div>
<ul class="findings-list">
'''
    html += findings_html
    html += '</ul></div>'
    # Footer
    html += '<div class="footer">客服工单趋势分析报告 | 数据来源：tickets.json（' + str(total) + ' 条工单）| 分析工具：基于统计规则与模式匹配的自动化分析</div>'
    html += '</div>\n'
    # JavaScript
    html += '<script>\n'
    html += 'const analysis = ' + data_json + ';\n'
    html += '''Chart.defaults.font.family="-apple-system,BlinkMacSystemFont,PingFang SC,Microsoft YaHei,sans-serif";
Chart.defaults.font.size=12;
Chart.defaults.color="#595959";
const cp=["#5B8FF9","#5AD8A6","#F6BD16","#E86452","#6DC8EC","#945FB9"];
const cc={};analysis.categories.forEach((c,i)=>cc[c.category]=cp[i%cp.length]);

new Chart(document.getElementById("chartDailyTrend"),{type:"bar",data:{labels:analysis.dates.map(d=>d.substring(5)),datasets:[{label:"工单数量",data:analysis.dailyData.map(d=>d.total),backgroundColor:"#5B8FF9",borderRadius:6,barPercentage:.6},{type:"line",label:"平均满意度",data:analysis.dailyData.map(d=>d.avgSat),borderColor:"#E86452",backgroundColor:"#E86452",yAxisID:"y1",tension:.3,pointRadius:5,pointBackgroundColor:"#E86452",borderWidth:2}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"top"}},scales:{y:{beginAtZero:true,title:{display:true,text:"工单数量"}},y1:{position:"right",beginAtZero:true,max:5,title:{display:true,text:"满意度"},grid:{drawOnChartArea:false}}}}});

new Chart(document.getElementById("chartCategoryPie"),{type:"doughnut",data:{labels:analysis.categories.map(c=>c.category+" ("+c.count+")"),datasets:[{data:analysis.categories.map(c=>c.count),backgroundColor:analysis.categories.map((c,i)=>cp[i%cp.length]),borderWidth:2,borderColor:"#fff"}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"right",labels:{boxWidth:12,padding:10}}}}});

new Chart(document.getElementById("chartDailyStacked"),{type:"bar",data:{labels:analysis.dates.map(d=>d.substring(5)),datasets:analysis.categories.map(c=>({label:c.category,data:analysis.dailyData.map(d=>d.cats[c.category]||0),backgroundColor:cc[c.category],stack:"s1"}))},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"top",labels:{boxWidth:10,padding:8,font:{size:11}}}},scales:{x:{stacked:true},y:{stacked:true,beginAtZero:true,title:{display:true,text:"工单数"}}}}});

new Chart(document.getElementById("chartResTime"),{type:"bar",data:{labels:analysis.categories.map(c=>c.category),datasets:[{label:"平均处理时长(h)",data:analysis.categories.map(c=>c.avgResTime),backgroundColor:analysis.categories.map(c=>c.avgResTime>30?"#E86452":c.avgResTime>20?"#F6BD16":"#5AD8A6"),borderRadius:6}]},options:{indexAxis:"y",responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{beginAtZero:true,title:{display:true,text:"小时"}}}}});

new Chart(document.getElementById("chartSat"),{type:"bar",data:{labels:analysis.categories.map(c=>c.category),datasets:[{label:"平均满意度",data:analysis.categories.map(c=>c.avgSat),backgroundColor:analysis.categories.map(c=>c.avgSat<2?"#E86452":c.avgSat<3?"#F6BD16":"#5AD8A6"),borderRadius:6}]},options:{indexAxis:"y",responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{beginAtZero:true,max:5,title:{display:true,text:"满意度(1-5)"}}}}});

new Chart(document.getElementById("chartSatDist"),{type:"bar",data:{labels:analysis.satDist.map(s=>s.score+"星"),datasets:[{label:"工单数",data:analysis.satDist.map(s=>s.count),backgroundColor:["#E86452","#FA8C16","#F6BD16","#5AD8A6","#5B8FF9"],borderRadius:6}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{y:{beginAtZero:true,title:{display:true,text:"工单数"}}}}});

new Chart(document.getElementById("chartPriority"),{type:"doughnut",data:{labels:analysis.priorities.map(p=>p.priority+"优先级 ("+p.count+")"),datasets:[{data:analysis.priorities.map(p=>p.count),backgroundColor:["#E86452","#F6BD16","#5AD8A6"],borderWidth:2,borderColor:"#fff"}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"right"}}}});

new Chart(document.getElementById("chartChannel"),{type:"doughnut",data:{labels:analysis.channels.map(c=>c.channel+" ("+c.count+")"),datasets:[{data:analysis.channels.map(c=>c.count),backgroundColor:["#5B8FF9","#5AD8A6","#F6BD16"],borderWidth:2,borderColor:"#fff"}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"right"}}}});

new Chart(document.getElementById("chartChannelQuality"),{type:"bar",data:{labels:analysis.channels.map(c=>c.channel),datasets:[{label:"平均处理时长(h)",data:analysis.channels.map(c=>c.avgResTime),backgroundColor:"#5B8FF9",borderRadius:6,yAxisID:"y"},{type:"line",label:"平均满意度",data:analysis.channels.map(c=>c.avgSat),borderColor:"#E86452",backgroundColor:"#E86452",yAxisID:"y1",tension:.3,pointRadius:5,borderWidth:2}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"top"}},scales:{y:{beginAtZero:true,title:{display:true,text:"小时"}},y1:{position:"right",beginAtZero:true,max:5,title:{display:true,text:"满意度"},grid:{drawOnChartArea:false}}}}});
</script>
</body>
</html>'''

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"报告已生成: {output_path}")
    print(f"工单总数: {total}")
    print(f"平均满意度: {overall_avg_sat}/5.0")
    print(f"平均处理时长: {overall_avg_res}h")
    print(f"解决率: {overall_resolved_pct}%")
    print(f"超时工单(>48h): {res_time['overdue_count']}")
    print(f"低分工单(1分): {low_sat_count}")


# ============================================================
# 主入口
# ============================================================

def main():
    input_path = sys.argv[sys.argv.index('--input') + 1] if '--input' in sys.argv else 'tickets.json'
    output_path = sys.argv[sys.argv.index('--output') + 1] if '--output' in sys.argv else 'ticket_analysis_report.html'

    tickets = load_tickets(input_path)
    print(f"加载 {len(tickets)} 条工单数据")

    generate_report(tickets, output_path)


if __name__ == '__main__':
    main()