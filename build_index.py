#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
扫描「每日简报」与「累计时间线」，生成单文件 index.html。

用法：python build_index.py
特点：所有数据内嵌进 HTML，双击即可离线查看；新增一期日报后重跑本脚本即可。
"""

import os
import re
import io
import json
import html
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
BRIEF_DIR = os.path.join(ROOT, "每日简报")
TIMELINE_DIR = os.path.join(ROOT, "累计时间线")
OUTPUT = os.path.join(ROOT, "index.html")


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def load_json(path):
    try:
        with io.open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def inline(text):
    """行内 Markdown 转 HTML，兼容 [[1]] 与 [[1]](url) 两种引用写法。"""
    s = html.escape(text)
    s = re.sub(
        r'\[\[(\d+)\]\]\((https?://[^\s)]+)\)',
        r'<a class="cite" href="\2" target="_blank" rel="noopener">[\1]</a>',
        s,
    )
    s = re.sub(r'\[\[(\d+)\]\]', r'<span class="cite">[\1]</span>', s)
    s = re.sub(
        r'\[([^\]]+)\]\((https?://[^\s)]+)\)',
        r'<a href="\2" target="_blank" rel="noopener">\1</a>',
        s,
    )
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    return s


def md_to_html(md):
    """轻量 Markdown 渲染：标题 / 段落 / 有序无序列表 / 引用。"""
    lines = md.splitlines()
    out = []
    para = []
    list_type = None

    def flush_para():
        if para:
            out.append("<p>" + inline(" ".join(x.strip() for x in para)) + "</p>")
            para.clear()

    def close_list():
        nonlocal list_type
        if list_type:
            out.append("</%s>" % list_type)
            list_type = None

    started = False
    for line in lines:
        raw = line.rstrip()
        stripped = raw.strip()
        if not started and stripped.startswith("# "):
            started = True
            continue
        if stripped.startswith("### "):
            flush_para(); close_list()
            out.append('<h3>%s</h3>' % inline(stripped[4:]))
        elif stripped.startswith("## "):
            flush_para(); close_list()
            title = stripped[3:]
            anchor = re.sub(r'[^0-9A-Za-z\u4e00-\u9fff]+', '-', title).strip('-')
            out.append('<h2 id="%s">%s</h2>' % (anchor, inline(title)))
        elif stripped.startswith("- ") or stripped.startswith("* "):
            flush_para()
            if list_type != "ul":
                close_list(); out.append("<ul>"); list_type = "ul"
            out.append("<li>" + inline(stripped[2:]) + "</li>")
        elif re.match(r'^\d+\.\s+', stripped):
            flush_para()
            if list_type != "ol":
                close_list(); out.append("<ol>"); list_type = "ol"
            out.append("<li>" + inline(re.sub(r'^\d+\.\s+', '', stripped)) + "</li>")
        elif stripped.startswith("> "):
            flush_para(); close_list()
            out.append("<blockquote>" + inline(stripped[2:]) + "</blockquote>")
        elif not stripped:
            flush_para(); close_list()
        else:
            para.append(raw)
    flush_para(); close_list()
    return "\n".join(out)


def collect():
    days = []
    if not os.path.isdir(BRIEF_DIR):
        return days
    for month in sorted(os.listdir(BRIEF_DIR)):
        mdir = os.path.join(BRIEF_DIR, month)
        if not os.path.isdir(mdir) or not re.match(r'^\d{4}-\d{2}$', month):
            continue
        for date in sorted(os.listdir(mdir)):
            ddir = os.path.join(mdir, date)
            if not os.path.isdir(ddir) or not re.match(r'^\d{4}-\d{2}-\d{2}$', date):
                continue
            files = sorted(os.listdir(ddir))
            md_name = "AI小众赛道_%s.md" % date
            md_path = os.path.join(ddir, md_name)
            if not os.path.exists(md_path):
                continue
            md = read(md_path)
            summary = load_json(os.path.join(ddir, "%s_summary.json" % date)) or {}
            events = load_json(os.path.join(ddir, "%s_event_list.json" % date)) or []
            status = load_json(os.path.join(ddir, "%s_run_status.json" % date)) or {}
            title_match = re.search(r'^#\s+(.+)$', md, re.M)
            tracks = re.findall(r'^##\s+赛道[^\n]*', md, re.M)
            haystack = md + " " + " ".join(summary.get("key_events", []))
            days.append({
                "date": date,
                "month": month,
                "title": title_match.group(1).strip() if title_match else date,
                "html": md_to_html(md),
                "event_count": summary.get("event_count", len(events) if isinstance(events, list) else 0),
                "key_events": summary.get("key_events", []),
                "sources": summary.get("sources", []),
                "next_watch": summary.get("next_watch", []),
                "events": events if isinstance(events, list) else [],
                "status": status.get("status", ""),
                "tracks": [t[3:].strip() for t in tracks],
                "files": files,
                "search": haystack,
            })
    days.sort(key=lambda d: d["date"], reverse=True)
    return days


def timelines():
    result = []
    if not os.path.isdir(TIMELINE_DIR):
        return result
    for name in sorted(os.listdir(TIMELINE_DIR)):
        if name.endswith(".md"):
            result.append({"name": name, "html": md_to_html(read(os.path.join(TIMELINE_DIR, name)))})
    return result


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 小众赛道 · 历史简报库</title>
<style>
:root{
  --bg:#f6f7f9; --panel:#ffffff; --ink:#1f2328; --muted:#6b7280;
  --line:#e5e7eb; --brand:#2563eb; --brand-soft:#eff6ff;
  --accent:#b45309; --accent-soft:#fffbeb; --ok:#15803d;
}
*{box-sizing:border-box}
body{margin:0;font:14px/1.75 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--brand);text-decoration:none}
a:hover{text-decoration:underline}
.shell{display:flex;min-height:100vh}
aside{width:286px;flex:0 0 286px;background:var(--panel);border-right:1px solid var(--line);display:flex;flex-direction:column;position:sticky;top:0;height:100vh}
.side-head{padding:18px 18px 12px;border-bottom:1px solid var(--line)}
.side-head h1{margin:0;font-size:16px;letter-spacing:.2px}
.side-head p{margin:4px 0 0;font-size:12px;color:var(--muted)}
.search-wrap{padding:12px 14px;border-bottom:1px solid var(--line)}
#q{width:100%;padding:8px 10px;border:1px solid var(--line);border-radius:8px;font-size:13px;outline:none;background:#fff}
#q:focus{border-color:var(--brand);box-shadow:0 0 0 3px var(--brand-soft)}
.nav{flex:1;overflow:auto;padding:8px 10px 30px}
.month{margin-bottom:6px}
.month>summary{cursor:pointer;padding:7px 10px;font-weight:600;font-size:13px;color:#374151;border-radius:6px;list-style:none;display:flex;justify-content:space-between}
.month>summary::-webkit-details-marker{display:none}
.month>summary:hover{background:var(--bg)}
.month>summary span{color:var(--muted);font-weight:400}
.day-btn{display:block;width:100%;text-align:left;border:0;background:none;padding:6px 10px 6px 22px;border-radius:6px;cursor:pointer;color:var(--ink);font-size:13px}
.day-btn:hover{background:var(--bg)}
.day-btn.active{background:var(--brand-soft);color:var(--brand);font-weight:600}
.day-btn .sm{float:right;color:var(--muted);font-size:11px;font-weight:400}
.day-btn.hide{display:none}
.side-foot{padding:10px 14px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}
.mode-btn{width:100%;margin-top:8px;padding:7px;border:1px solid var(--line);border-radius:8px;background:#fff;cursor:pointer;color:var(--ink)}
.mode-btn:hover{border-color:var(--brand);color:var(--brand)}
main{flex:1;min-width:0;padding:26px 34px 80px;max-width:1080px;margin:0 auto;width:100%}
.topbar{display:flex;align-items:flex-start;gap:14px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:16px;margin-bottom:20px}
.topbar h2{margin:0;font-size:24px;line-height:1.3}
.badge{display:inline-block;padding:2px 9px;border-radius:99px;font-size:12px;background:var(--brand-soft);color:var(--brand);vertical-align:middle}
.badge.g{background:#ecfdf5;color:var(--ok)}
.badge.y{background:var(--accent-soft);color:var(--accent)}
.meta{margin:6px 0 0;color:var(--muted);font-size:13px}
.tabs{display:flex;gap:6px;margin:0 0 18px;flex-wrap:wrap}
.tab{padding:7px 14px;border:1px solid var(--line);background:#fff;border-radius:8px;cursor:pointer;font-size:13px;color:var(--muted)}
.tab.active{background:var(--ink);border-color:var(--ink);color:#fff}
.panel{display:none}.panel.show{display:block}
.article{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:26px 30px}
.article h2{font-size:17px;margin:28px 0 10px;padding-bottom:8px;border-bottom:1px solid var(--line)}
.article h2:first-child{margin-top:0}
.article h3{font-size:15px;margin:18px 0 6px;color:#111827}
.article p{margin:8px 0}
.article ul,.article ol{margin:8px 0;padding-left:22px}
.article li{margin:5px 0}
.cite{color:var(--brand);font-size:11px;vertical-align:super;font-weight:600;margin-left:1px}
code{background:var(--bg);padding:1px 5px;border-radius:4px;font-size:12px}
blockquote{border-left:3px solid var(--line);margin:10px 0;padding:6px 14px;color:var(--muted)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin-bottom:12px}
.card h3{margin:0 0 8px;font-size:14px}
.card .sub{font-size:12px;color:var(--muted);margin-bottom:8px}
.kv{font-size:12px;color:var(--muted);margin-top:6px}
.event{border-left:3px solid var(--brand);padding-left:12px;margin:14px 0}
.event .when{font-size:12px;color:var(--muted)}
.event .rel{font-size:11px;padding:1px 7px;border-radius:99px;background:var(--bg);margin-left:6px}
.src-url{font-size:12px;word-break:break-all;margin:4px 0}
.filelist{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.filelist span{font-size:11px;background:var(--bg);border-radius:5px;padding:3px 7px;color:var(--muted)}
.empty{padding:40px;text-align:center;color:var(--muted)}
.stats{display:flex;gap:12px;flex-wrap:wrap;margin:0 0 18px}
.stat{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 16px;min-width:110px}
.stat b{display:block;font-size:20px;line-height:1.2}
.stat span{font-size:12px;color:var(--muted)}
@media(max-width:900px){.shell{display:block}aside{width:100%;height:auto;position:static;border-right:0;border-bottom:1px solid var(--line)}.nav{max-height:36vh}main{padding:20px 16px}}
@media print{aside,.tabs,.search-wrap,.mode-btn{display:none}main{max-width:none;padding:0}.article{border:0;padding:0}}
</style>
</head>
<body>
<div class="shell">
<aside>
  <div class="side-head"><h1>AI 小众赛道 · 简报库</h1><p>本地归档 · 离线可看 · 按日期检索</p></div>
  <div class="search-wrap"><input id="q" placeholder="搜索标题、赛道、事件关键词…" autocomplete="off"></div>
  <nav class="nav" id="nav"></nav>
  <div class="side-foot">
    <div id="sideStat"></div>
    <button class="mode-btn" id="tlBtn">查看累计时间线</button>
  </div>
</aside>
<main>
  <div class="stats" id="stats"></div>
  <div class="topbar"><div><h2 id="heading">—</h2><p class="meta" id="meta"></p></div></div>
  <div class="tabs" id="tabs">
    <button class="tab active" data-p="article">简报正文</button>
    <button class="tab" data-p="keys">关键事件</button>
    <button class="tab" data-p="events">事件组</button>
    <button class="tab" data-p="sources">来源与文件</button>
  </div>
  <section class="panel show" id="p-article"></section>
  <section class="panel" id="p-keys"></section>
  <section class="panel" id="p-events"></section>
  <section class="panel" id="p-sources"></section>
</main>
</div>
<script>
const DATA = __DATA__;
const TIMELINES = __TIMELINES__;
const days = DATA.days;
let current = days[0] ? days[0].date : null;
let timelineMode = false;

function esc(s){return (s==null?'':String(s)).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}

function buildNav(filter){
  const q = (filter||'').trim().toLowerCase();
  const nav = document.getElementById('nav');
  const months = {};
  days.forEach(d=>{
    const hit = !q || d.search.toLowerCase().includes(q) || d.date.includes(q);
    if(!hit) return;
    (months[d.month] = months[d.month] || []).push(d);
  });
  const keys = Object.keys(months).sort().reverse();
  nav.innerHTML = keys.map(m=>{
    const items = months[m].map(d=>
      '<button class="day-btn'+(d.date===current&&!timelineMode?' active':'')+'" data-date="'+d.date+'">'+d.date+
      '<span class="sm">'+d.event_count+' 事件</span></button>').join('');
    return '<details class="month" open><summary>'+m+'<span>'+months[m].length+' 期</span></summary>'+items+'</details>';
  }).join('') || '<div class="empty">没有匹配的简报</div>';
  nav.querySelectorAll('.day-btn').forEach(b=>b.onclick=()=>{
    timelineMode=false; current=b.dataset.date; document.getElementById('q').value='';
    render(); buildNav('');
  });
}

function renderStats(){
  const totalEvents = days.reduce((a,d)=>a+(Number(d.event_count)||0),0);
  const first = days.length?days[days.length-1].date:'-', last = days.length?days[0].date:'-';
  document.getElementById('stats').innerHTML =
    '<div class="stat"><b>'+days.length+'</b><span>期简报</span></div>'+
    '<div class="stat"><b>'+totalEvents+'</b><span>收录事件</span></div>'+
    '<div class="stat"><b style="font-size:15px">'+first+'</b><span>最早</span></div>'+
    '<div class="stat"><b style="font-size:15px">'+last+'</b><span>最新</span></div>';
  document.getElementById('sideStat').textContent = days.length+' 期 · '+first+' 至 '+last;
}

function setTab(name){
  document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.p===name));
  document.querySelectorAll('.panel').forEach(p=>p.classList.toggle('show',p.id==='p-'+name));
}

function renderDay(){
  const d = days.find(x=>x.date===current);
  if(!d){document.getElementById('heading').textContent='暂无简报';return;}
  document.getElementById('heading').innerHTML = esc(d.title)+' <span class="badge">'+d.date+'</span>'+
    (d.status?' <span class="badge g">'+esc(d.status)+'</span>':'');
  document.getElementById('meta').textContent = '本期 '+d.event_count+' 个事件组 · '+d.tracks.length+' 个赛道 · 数据文件 '+d.files.length+' 个';
  document.getElementById('p-article').innerHTML = '<article class="article">'+d.html+'</article>';
  document.getElementById('p-keys').innerHTML = d.key_events.length
    ? d.key_events.map((k,i)=>'<div class="card"><h3>'+(i+1)+'. 关键事件</h3><div>'+esc(k)+'</div></div>').join('')
    : '<div class="empty">本期无关键事件记录</div>';
  const evs = d.events.map((g,i)=>{
    const items = (g.events||[]).map(e=>
      '<div class="event"><div class="when">'+esc(e.event_time||'')+
      '<span class="rel">'+esc(e.relevance_level||'')+'</span></div><div>'+esc(e.event||'')+'</div></div>').join('');
    const urls = (g.support_urls||[]).map(u=>'<div class="src-url"><a href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(u)+'</a></div>').join('');
    return '<div class="card"><h3>事件组 '+(i+1)+' · '+esc(g.source_type||'')+'</h3>'+
      '<div class="sub">'+esc(g.relevance_with_topic||'')+'</div>'+items+
      '<div class="kv">来源：</div>'+urls+'</div>';
  }).join('');
  document.getElementById('p-events').innerHTML = evs || '<div class="empty">本期无事件组数据</div>';
  const src = d.sources.map((u,i)=>'<div class="src-url">'+(i+1)+'. <a href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(u)+'</a></div>').join('');
  document.getElementById('p-sources').innerHTML =
    '<div class="card"><h3>来源索引（'+d.sources.length+'）</h3>'+(src||'<div class="kv">无</div>')+'</div>'+
    (d.next_watch.length?'<div class="card"><h3>后续关注</h3><ol>'+d.next_watch.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ol></div>':'')+
    '<div class="card"><h3>归档文件</h3><div class="filelist">'+d.files.map(f=>'<span>'+esc(f)+'</span>').join('')+'</div></div>';
}

function renderTimeline(){
  document.getElementById('heading').textContent='累计事件时间线';
  document.getElementById('meta').textContent='跨期去重与回溯 · 按简报倒序';
  ['article','keys','events','sources'].forEach(n=>{
    document.getElementById('p-'+n).innerHTML='';
  });
  document.getElementById('p-article').innerHTML='<article class="article">'+TIMELINES.map(t=>
    '<h2 id="tl">'+esc(t.name)+'</h2>'+t.html).join('')+'</article>';
  setTab('article');
}

function render(){ timelineMode?renderTimeline():renderDay(); }

document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>setTab(t.dataset.p));
document.getElementById('tlBtn').onclick=function(){
  timelineMode=!timelineMode;
  this.textContent=timelineMode?'返回按日浏览':'查看累计时间线';
  render(); buildNav(document.getElementById('q').value);
};
document.getElementById('q').addEventListener('input',e=>buildNav(e.target.value));
renderStats(); render(); buildNav('');
</script>
</body>
</html>
"""


def main():
    days = collect()
    payload = {"days": days}
    data_js = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    tl_js = json.dumps(timelines(), ensure_ascii=False).replace("</", "<\\/")
    out = HTML_TEMPLATE.replace("__DATA__", data_js).replace("__TIMELINES__", tl_js)
    with io.open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(out)
    total_events = sum(d["event_count"] or 0 for d in days)
    print("生成:", OUTPUT)
    print("期数:", len(days), "| 事件:", total_events, "| 文件大小: %.1f KB" % (os.path.getsize(OUTPUT) / 1024.0))


if __name__ == "__main__":
    main()
