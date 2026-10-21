"""把 trello_parser 的 Board 套進 assets/template.html，產出可離線開啟、可列印的 HTML。"""
import html
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime

from trello_parser import TZ_TW

# Trello 標籤色名 → (背景色, 文字色)
LABEL_COLORS = {
    'green': ('#4bce97', '#164b35'), 'green_light': ('#baf3db', '#164b35'), 'green_dark': ('#1f845a', '#ffffff'),
    'yellow': ('#f5cd47', '#533f04'), 'yellow_light': ('#f8e6a0', '#533f04'), 'yellow_dark': ('#946f00', '#ffffff'),
    'orange': ('#fea362', '#702e00'), 'orange_light': ('#fedec8', '#702e00'), 'orange_dark': ('#c25100', '#ffffff'),
    'red': ('#f87168', '#5d1f1a'), 'red_light': ('#ffd5d2', '#5d1f1a'), 'red_dark': ('#c9372c', '#ffffff'),
    'purple': ('#9f8fef', '#352c63'), 'purple_light': ('#dfd8fd', '#352c63'), 'purple_dark': ('#6e5dc6', '#ffffff'),
    'blue': ('#579dff', '#09326c'), 'blue_light': ('#cce0ff', '#09326c'), 'blue_dark': ('#0c66e4', '#ffffff'),
    'sky': ('#6cc3e0', '#164555'), 'sky_light': ('#c6edfb', '#164555'), 'sky_dark': ('#227d9b', '#ffffff'),
    'lime': ('#94c748', '#37471f'), 'lime_light': ('#d3f1a7', '#37471f'), 'lime_dark': ('#5b7f24', '#ffffff'),
    'pink': ('#e774bb', '#50253f'), 'pink_light': ('#fdd0ec', '#50253f'), 'pink_dark': ('#ae4787', '#ffffff'),
    'black': ('#8590a2', '#091e42'), 'black_light': ('#dcdfe4', '#091e42'), 'black_dark': ('#626f86', '#ffffff'),
}
DEFAULT_LABEL_COLOR = ('#dcdfe4', '#172b4d')

_PLACEHOLDER = re.compile(r'\{\{(\w+)\}\}')


@dataclass
class RenderOptions:
    include_desc: bool = True
    include_labels: bool = True
    include_comments: bool = True
    comments_newest_first: bool = False
    page_break_per_list: bool = True


def resource_path(relative):
    """打包成 exe 後 assets 在 PyInstaller 的暫存目錄，原始碼執行時在本檔旁邊。"""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def _read_asset(name):
    with open(resource_path(os.path.join('assets', name)), 'r', encoding='utf-8') as f:
        return f.read()


def _esc(text):
    return html.escape(text or '', quote=True)


def _chip(label, extra_class='', attrs=''):
    bg, fg = LABEL_COLORS.get(label.color or '', DEFAULT_LABEL_COLOR)
    return (f'<span class="chip {extra_class}" style="background:{bg};color:{fg}"{attrs}>'
            f'{_esc(label.name)}</span>')


def _render_card(no, card, label_ids, opt):
    labels_attr = ' '.join(str(label_ids[lb.name]) for lb in card.labels)
    parts = [f'<article class="card" data-labels="{labels_attr}">',
             '<div class="card-head">',
             f'<span class="card-no">{no}</span>',
             f'<div class="card-title"><h3>{_esc(card.name)}</h3>']
    if opt.include_labels and card.labels:
        parts.append('<div class="chips">' + ''.join(_chip(lb) for lb in card.labels) + '</div>')
    parts.append('</div><span class="toggle">▼</span></div>')

    body = []
    if opt.include_desc and card.desc:
        body.append('<div class="section-label">📖 簡介</div>'
                    f'<div class="markdown">{_esc(card.desc)}</div>')
    if opt.include_comments and (card.comments or card.missing_comments):
        total = len(card.comments) + card.missing_comments
        body.append(f'<div class="section-label">💡 心得筆記（{total}）</div>')
        if card.missing_comments:
            body.append(f'<div class="missing">⚠️ 另有 {card.missing_comments} 則較舊留言未包含在匯出檔'
                        '（Trello 匯出上限 1000 筆動作）</div>')
        comments = sorted(card.comments, key=lambda cm: cm.dt, reverse=opt.comments_newest_first)
        if comments:
            body.append('<ul class="timeline">')
            for cm in comments:
                body.append(f'<li><div class="time">{cm.date_str}</div>'
                            f'<div class="markdown">{_esc(cm.text)}</div></li>')
            body.append('</ul>')
    if body:
        parts.append('<div class="card-body">' + ''.join(body) + '</div>')
    parts.append('</article>')
    return ''.join(parts)


def render_html(board, selected_list_ids=None, options=None):
    opt = options or RenderOptions()
    lists = [lst for lst in board.lists
             if lst.cards and (selected_list_ids is None or lst.id in selected_list_ids)]
    cards = [card for lst in lists for card in lst.cards]

    # 只列出有用到的標籤，依第一次出現的順序
    label_ids, used_labels = {}, []
    for card in cards:
        for lb in card.labels:
            if lb.name not in label_ids:
                label_ids[lb.name] = len(used_labels)
                used_labels.append(lb)

    comment_count = sum(len(c.comments) for c in cards)
    missing_count = sum(c.missing_comments for c in cards)
    dates = [cm.dt for c in cards for cm in c.comments]

    content = ['<header class="board-header">',
               f'<h1>🗂️ {_esc(board.name)}</h1>',
               f'<p class="export-time">轉換時間：{datetime.now(TZ_TW):%Y-%m-%d %H:%M}</p>',
               '<div class="stats">',
               f'<span class="stat"><b>{len(lists)}</b>個列表</span>',
               f'<span class="stat"><b>{len(cards)}</b>張卡片</span>']
    if opt.include_comments:
        content.append(f'<span class="stat"><b>{comment_count}</b>則心得</span>')
        if dates:
            content.append(f'<span class="stat">心得期間 <b>{min(dates):%Y-%m-%d} ～ {max(dates):%Y-%m-%d}</b></span>')
    content.append('</div>')
    if opt.include_comments and missing_count:
        missing_cards = sum(1 for c in cards if c.missing_comments)
        content.append(f'<p class="warn">⚠️ 有 {missing_cards} 張卡片共 {missing_count} 則較舊的留言不在匯出檔內'
                       '（Trello JSON 匯出最多只帶最近 1000 筆動作），已在各卡片標註。</p>')
    content.append('</header>')

    content.append('<nav class="toc"><h2>📑 目錄</h2><ol>')
    for lst in lists:
        content.append(f'<li data-list="list-{lst.id}"><a href="#list-{lst.id}">{_esc(lst.name)}</a>'
                       f'<span class="count">（{len(lst.cards)} 張）</span></li>')
    content.append('</ol></nav>')

    for lst in lists:
        content.append(f'<section class="list-section" id="list-{lst.id}">'
                       f'<h2 class="list-title">📋 {_esc(lst.name)}<span class="count">{len(lst.cards)} 張</span></h2>')
        for no, card in enumerate(lst.cards, 1):
            content.append(_render_card(no, card, label_ids, opt))
        content.append('</section>')

    filters = ''
    if opt.include_labels and used_labels:
        filters = '<span class="filter-label">標籤：</span>' + ''.join(
            _chip(lb, 'chip-filter', f' data-label="{label_ids[lb.name]}" role="button" tabindex="0"')
            for lb in used_labels)

    values = {
        'TITLE': _esc(board.name),
        'BODY_CLASS': 'break-lists' if opt.page_break_per_list else '',
        'LABEL_FILTERS': filters,
        'CONTENT': '\n'.join(content),
        'MARKED_JS': _read_asset('marked.min.js'),
    }
    # 單次替換：插入的內容（使用者文字、marked.js）不會再被當成佔位符掃描
    return _PLACEHOLDER.sub(lambda m: values[m.group(1)], _read_asset('template.html'))


def write_html(board, output_path, selected_list_ids=None, options=None):
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(render_html(board, selected_list_ids, options))
