# TrelloToPDF GUI

一款將 Trello 匯出的 JSON 檔案，轉換為精美、適合列印為 PDF 的 HTML 網頁小工具。

## 🌟 核心特色
* **單一視窗操作**：拖曳 JSON 進視窗（或點擊選檔）→ 勾選列表 → 轉換 → 直接開啟 HTML，可連續轉換多個檔案。
* **自訂匯出內容**：勾選要匯出的列表（顯示每個列表的卡片數），可切換是否含簡介／標籤／心得筆記、筆記排序（舊→新／新→舊）、是否包含已封存項目，並可指定輸出位置。程式會記住上次的資料夾與選項。
* **缺漏留言偵測**：Trello 的 JSON 匯出最多只帶最近 1000 筆動作，更舊的留言不會出現在檔案裡。程式會拿每張卡片 Trello 記錄的留言總數與實際讀到的數量比對，缺了就在視窗警告、並在 HTML 該卡片標註「另有 N 則較舊留言未包含」。
* **完整的 Markdown 解析**：內嵌 marked.js（v15.0.12），離線開啟也能正確渲染多層數字清單、粗體、引言、連結。
* **好讀的版面**：Trello 原色標籤徽章、統計摘要（列表／卡片／心得數、心得期間）、時間軸式心得筆記、支援深色模式。
* **互動瀏覽**：頂端工具列可搜尋（標題／簡介／心得）、依標籤篩選、全部展開／收合卡片。
* **列印友善**：目錄獨立一頁、每個列表從新的一頁開始（可關閉）、頁尾自動頁碼、列印時卡片一律展開、工具列自動隱藏。**先篩選再列印＝只印出符合條件的卡片。**

## 🛠 用法說明
1. 在 Trello 開啟你的看板 → 右上選單 → 列印、匯出與分享 → **匯出為 JSON**。
2. 執行 `TrelloToPDF_GUI.exe`（或 `python TrelloToPDF_GUI.py`）。
3. 把 JSON 拖曳進視窗（或點擊選擇檔案），勾選要匯出的列表、調整選項。
4. 按「轉換成 HTML」，預設輸出到來源資料夾的 `[原檔名]_轉換結果.html`。
5. 按「開啟 HTML」，在瀏覽器（Chrome 或 Edge）中按工具列的「列印 / 存 PDF」（或 Ctrl+P）→ 目的地選「另存為 PDF」。
   * 想要頁碼：列印設定的「頁首和頁尾」取消勾選，改用本工具自帶的頁碼。

## 📁 程式結構
| 檔案 | 用途 |
| :-- | :-- |
| `TrelloToPDF_GUI.py` | CustomTkinter 主視窗 |
| `trello_parser.py` | 把 JSON 整理成看板／列表／卡片／留言資料，計算缺漏留言 |
| `html_renderer.py` | 把資料套進 `assets/template.html` 產生 HTML |
| `assets/` | HTML 模板（版面、CSS、互動 JS）與 marked.min.js |
| `tests/` | 單元測試（`python -m unittest discover -s tests -t .`） |
| `build.ps1` | 跑測試後用 PyInstaller 打包成單一 exe |

## 📦 依賴環境
* 使用打包好的 `TrelloToPDF_GUI.exe`：不需安裝任何東西。
* 從原始碼執行／打包：Python 3.11+，`pip install customtkinter tkinterdnd2 pyinstaller`。沒有 `tkinterdnd2` 時仍可執行，只是不能拖曳、要點擊選檔。
* 打包：`powershell -ExecutionPolicy Bypass -File build.ps1`
