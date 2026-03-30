import json
import os
import tkinter as tk
import html
from tkinter import filedialog, messagebox, ttk
from datetime import datetime, timezone, timedelta

def ask_lists_to_export(root, board_name, lists):
    dialog = tk.Toplevel(root)
    dialog.title(f"選擇要匯出的列表")
    dialog.geometry("400x500")
    dialog.grab_set()

    tk.Label(dialog, text=f"看板：{board_name}\n請勾選您想要匯出的列表：", font=("Microsoft JhengHei", 12)).pack(pady=10)

    frame = tk.Frame(dialog)
    frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)
    
    canvas = tk.Canvas(frame)
    scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
    scrollable_frame = ttk.Frame(canvas)

    scrollable_frame.bind(
        "<Configure>",
        lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")
        )
    )

    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    vars = {}
    for list_id, list_name in lists.items():
        var = tk.BooleanVar(value=True)
        cb = tk.Checkbutton(scrollable_frame, text=list_name, variable=var, font=("Microsoft JhengHei", 10))
        cb.pack(anchor="w", pady=2)
        vars[list_id] = var

    selected_list_ids = []
    
    def on_confirm():
        for lid, var in vars.items():
            if var.get():
                selected_list_ids.append(lid)
        dialog.destroy()

    def on_cancel():
        selected_list_ids.clear()
        dialog.destroy()

    dialog.protocol("WM_DELETE_WINDOW", on_cancel)

    btn_frame = tk.Frame(dialog)
    btn_frame.pack(fill=tk.X, pady=15)
    
    tk.Button(btn_frame, text="全選", command=lambda: [v.set(True) for v in vars.values()]).pack(side=tk.LEFT, padx=10)
    tk.Button(btn_frame, text="全不選", command=lambda: [v.set(False) for v in vars.values()]).pack(side=tk.LEFT)

    tk.Button(btn_frame, text="確定匯出", command=on_confirm, bg="#4CAF50", fg="white", font=("Microsoft JhengHei", 10, "bold")).pack(side=tk.RIGHT, padx=10)
    tk.Button(btn_frame, text="取消", command=on_cancel).pack(side=tk.RIGHT)

    # 綁定滾輪事件
    def _on_mousewheel(event):
        canvas.yview_scroll(int(-1*(event.delta/120)), "units")
    canvas.bind_all("<MouseWheel>", _on_mousewheel)

    root.wait_window(dialog)
    canvas.unbind_all("<MouseWheel>")
    return selected_list_ids

def process_trello_json(data, output_path, selected_list_ids=None):
    board_name = data.get('name', 'Trello 匯出看板')
    lists = {lst['id']: lst['name'] for lst in data.get('lists', []) if not lst.get('closed')}
    labels = {label['id']: label['name'] for label in data.get('labels', []) if label.get('name')}

    if selected_list_ids is not None:
        lists = {lid: lname for lid, lname in lists.items() if lid in selected_list_ids}

    # 整理卡片資料
    cards = {}
    for card in data.get('cards', []):
        if card.get('closed'):
            continue
            
        card_id = card['id']
        list_id = card['idList']
        
        if list_id not in lists:
            continue

        card_labels = [labels.get(l_id) for l_id in card.get('idLabels', []) if labels.get(l_id)]
        card_labels_text = "、".join(card_labels) if card_labels else "無"

        cards[card_id] = {
            'name': card['name'],
            'desc': card.get('desc', '無簡介'),
            'labels': card_labels_text,
            'list_id': list_id,
            'comments': []
        }

    # 設定台灣時區 (UTC+8)
    tz_tw = timezone(timedelta(hours=8))

    # 提取留言
    for action in data.get('actions', []):
        if action['type'] in ['commentCard', 'copyCommentCard']:
            card_id = action['data']['card']['id']
            if card_id in cards:
                text = action['data'].get('text', '')
                date_str = action['date']
                
                dt = datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%S.%fZ")
                dt = dt.replace(tzinfo=timezone.utc).astimezone(tz_tw)
                formatted_date = dt.strftime("%Y-%m-%d %H:%M")

                cards[card_id]['comments'].append({
                    'text': text,
                    'date': formatted_date,
                    'dt': dt
                })

    # 產生 HTML
    html_content = f"""
    <!DOCTYPE html>
    <html lang="zh-TW">
    <head>
        <meta charset="UTF-8">
        <title>{board_name}</title>
        <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
        <script>
            document.addEventListener("DOMContentLoaded", function() {{
                marked.setOptions({{
                    breaks: true,
                    gfm: true
                }});
                var elements = document.querySelectorAll('.markdown');
                elements.forEach(function(el) {{
                    el.innerHTML = marked.parse(el.textContent);
                }});
            }});
        </script>
        <style>
            body {{ font-family: 'Helvetica Neue', Helvetica, Arial, 'Microsoft JhengHei', sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 0 auto; padding: 20px; }}
            h1 {{ color: #2c3e50; border-bottom: 2px solid #34495e; padding-bottom: 10px; }}
            h2 {{ color: #2980b9; margin-top: 30px; border-bottom: 1px solid #bdc3c7; padding-bottom: 5px; }}
            h3 {{ color: #e67e22; margin-bottom: 5px; }}
            .card {{ background: #f9f9f9; border: 1px solid #ddd; border-radius: 8px; padding: 15px; margin-bottom: 20px; page-break-inside: avoid; word-break: break-word; overflow-wrap: break-word; }}
            .meta {{ font-size: 0.9em; color: #7f8c8d; margin-bottom: 10px; }}
            .desc {{ margin-bottom: 15px; color: #333; }}
            .comments {{ background: #fff; padding: 10px 20px; border-left: 4px solid #3498db; }}
            .comment {{ margin-bottom: 15px; }}
            .time {{ font-weight: bold; color: #34495e; font-size: 0.85em; background: #ecf0f1; padding: 4px 8px; border-radius: 4px; display: inline-block; margin-bottom: 6px; }}
            .comment-text {{ padding-left: 2px; color: #2c3e50; }}
            .markdown {{ word-break: break-word; overflow-wrap: break-word; font-size: 0.95em; }}
            .markdown p {{ margin-top: 0; margin-bottom: 10px; }}
            .markdown ul, .markdown ol {{ margin-top: 0; margin-bottom: 10px; padding-left: 20px; }}
            .markdown ol {{ list-style-type: decimal; }}
            .markdown ol ol {{ list-style-type: lower-alpha; }}
            .markdown ol ol ol {{ list-style-type: lower-roman; }}
            .markdown code {{ background: #eee; padding: 2px 4px; border-radius: 3px; font-family: monospace; }}
            .markdown pre {{ background: #eee; padding: 10px; border-radius: 5px; overflow-x: auto; font-family: monospace; white-space: pre-wrap; }}
            .markdown blockquote {{ border-left: 4px solid #ccc; margin: 0 0 10px 0; padding-left: 10px; color: #666; }}
            a {{ color: #3498db; text-decoration: none; }}
            .toc {{ background: #ecf0f1; padding: 20px; border-radius: 8px; margin-bottom: 30px; }}
            .toc h2 {{ margin-top: 0; border-bottom: none; color: #2c3e50; }}
            .toc ul {{ list-style-type: none; padding-left: 0; }}
            .toc li {{ margin-bottom: 8px; font-size: 1.1em; }}
            .toc a {{ color: #2980b9; font-weight: bold; text-decoration: none; display: block; padding: 8px; border-radius: 4px; transition: background 0.2s; }}
            .toc a:hover {{ background: #bdc3c7; }}
            @media print {{
                body {{ background: #fff; }}
                .card {{ box-shadow: none; border: 1px solid #ccc; }}
                .toc {{ page-break-after: always; }}
                h2.list-title {{ page-break-before: always; margin-top: 0; }}
            }}
        </style>
    </head>
    <body>
        <h1>🗂️ 看板名稱：{board_name}</h1>
    """

    cards_by_list = {list_id: [] for list_id in lists}
    for card in cards.values():
        cards_by_list[card['list_id']].append(card)

    # 產生目錄 (Table of Contents)
    html_content += '<div class="toc"><h2>📑 目錄</h2><ul>\n'
    for list_id, list_name in lists.items():
        if cards_by_list.get(list_id, []):  # 只有當列表內有卡片時才加入目錄
            html_content += f'<li><a href="#{list_id}">📋 {list_name}</a></li>\n'
    html_content += '</ul></div>\n'

    for list_id, list_name in lists.items():
        list_cards = cards_by_list.get(list_id, [])
        if not list_cards:
            continue

        html_content += f'<h2 id="{list_id}" class="list-title">📋 列表：{list_name}</h2>\n'

        for i, card in enumerate(list_cards, 1):
            desc_text = html.escape(card['desc'])
            html_content += f"""
            <div class="card">
                <h3>{i}. {card['name']}</h3>
                <div class="meta"><strong>🏷️ 標籤：</strong>{card['labels']}</div>
                <div class="desc"><strong>📖 簡介：</strong><div class="markdown">{desc_text}</div></div>
            """
            if card['comments']:
                html_content += '<div class="comments"><strong>💡 心得筆記：</strong><ul>'
                card['comments'].sort(key=lambda x: x['dt'])
                for comment in card['comments']:
                    comment_text = html.escape(comment['text'])
                    html_content += f'<li class="comment"><div class="time">{comment["date"]}</div><div class="comment-text markdown">{comment_text}</div></li>'
                html_content += '</ul></div>'
            html_content += "</div>\n"

    html_content += "</body></html>"

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

def main():
    root = tk.Tk()
    root.withdraw()

    style = ttk.Style()
    if "clam" in style.theme_names():
         style.theme_use("clam")

    file_path = filedialog.askopenfilename(
        title="請選擇 Trello 匯出的 JSON 檔案",
        filetypes=[("JSON 檔案", "*.json"), ("所有檔案", "*.*")]
    )

    if not file_path:
        root.destroy()
        return

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        board_name = data.get('name', 'Trello 匯出看板')
        lists = {lst['id']: lst['name'] for lst in data.get('lists', []) if not lst.get('closed')}
        
        if not lists:
            messagebox.showinfo("提示", "該 JSON 檔案中沒有找到任何可用的列表。")
            root.destroy()
            return

        selected_list_ids = ask_lists_to_export(root, board_name, lists)
        
        if not selected_list_ids:
            root.destroy()
            return

        file_dir = os.path.dirname(file_path)
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        output_path = os.path.join(file_dir, f"{base_name}_轉換結果.html")

        process_trello_json(data, output_path, selected_list_ids)
        
        messagebox.showinfo("轉換成功！", f"HTML 檔案已成功產出於：\n\n{output_path}\n\n請開啟該檔案並使用『列印 -> 另存為 PDF』功能。")
    except Exception as e:
        messagebox.showerror("發生錯誤", f"轉換過程中發生錯誤：\n{str(e)}")
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass

if __name__ == "__main__":
    main()