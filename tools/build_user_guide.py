"""Render docs/青聊使用说明.md as a self-contained HTML guide.

Documentation-only dependency: markdown-it-py. The application does not need it.
"""
import html
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'docs' / '青聊使用说明.md'
TARGET = SOURCE.with_suffix('.html')


def build():
    md = MarkdownIt('commonmark', {'html': False}).enable('table')
    tokens = md.parse(SOURCE.read_text(encoding='utf-8'))
    contents = []
    for i, token in enumerate(tokens):
        if token.type == 'heading_open' and token.tag == 'h2':
            anchor = f'section-{len(contents) + 1}'
            token.attrSet('id', anchor)
            contents.append(f'<a href="#{anchor}">{html.escape(tokens[i + 1].content)}</a>')
    body = md.renderer.render(tokens, md.options, {})
    page = '''<!doctype html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="青聊中文使用说明，包含注册登录、角色聊天、长期记忆、手机访问和常见问题。">
<title>青聊使用说明</title>
<style>
:root{color-scheme:light;--green:#3f7757;--ink:#25382d;--muted:#718276;--line:#dfe7df;--paper:#fff;--bg:#f2f5f0}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:92px}body{margin:0;color:var(--ink);background:var(--bg);font-family:"PingFang SC","Microsoft YaHei","Noto Sans SC",sans-serif;font-size:16px;line-height:1.9}a{color:var(--green);text-underline-offset:4px}a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid var(--green);outline-offset:4px}.topbar{position:sticky;top:0;z-index:2;border-bottom:1px solid var(--line);background:#fbfdf9;padding:16px 36px;display:flex;align-items:center;justify-content:space-between;gap:18px}.brand{font-size:21px;letter-spacing:3px;font-weight:700}.brand small{font-size:11px;letter-spacing:2px;color:#8a9a8a;margin-left:16px;font-weight:400}.topbar button{font:inherit;font-size:13px;border:1px solid #ceddcd;color:var(--green);background:#fff;padding:8px 15px;border-radius:8px;cursor:pointer}.layout{display:grid;grid-template-columns:236px minmax(0,880px);gap:30px;max-width:1220px;margin:32px auto 70px;padding:0 28px}.toc{position:sticky;top:108px;align-self:start;background:#edf2e9;border:1px solid #dfe7d9;border-radius:12px;padding:18px 17px;max-height:calc(100vh - 135px);overflow:auto}.toc h2{font-size:12px;font-weight:500;color:#889b7b;letter-spacing:2px;margin:0 0 12px}.toc nav{display:flex;flex-direction:column;gap:3px}.toc a{font-size:13px;color:#687e5d;display:block;text-decoration:none;padding:6px 9px;border-radius:5px;line-height:1.7}.toc a:hover{background:#e1ebd8;color:#375d2c}.toc p{font-size:11px;color:#97a88b;border-top:1px solid #dbe5d3;margin:16px 0 0;padding:13px 8px 0;line-height:1.8}.mobile-toc{display:none}article{background:var(--paper);border:1px solid var(--line);border-radius:15px;padding:44px 48px;min-width:0;box-shadow:0 7px 30px #3e623408}.doc-label{font-size:11px;letter-spacing:2px;color:#8da37b;margin-bottom:8px}h1{font-size:32px;font-weight:600;letter-spacing:2px;line-height:1.5;margin:0 0 18px}h2{font-size:22px;line-height:1.6;font-weight:600;margin:46px 0 20px;padding-top:24px;border-top:1px solid #e5ebe1;letter-spacing:.5px}h3{font-size:17px;font-weight:600;margin:25px 0 12px;color:#45673a}p{margin:14px 0;color:#52654d}h1+p{font-size:12px;color:#96a28e;margin-bottom:24px}strong{font-weight:650;color:#2c4930}ol,ul{padding-left:25px;margin:16px 0;color:#52654d}li{padding:3px 0}li>p{margin:4px 0}code{font-family:Consolas,"Cascadia Code",monospace;font-size:.88em;background:#f0f5e9;border:1px solid #e4edd9;border-radius:4px;padding:2px 5px;color:#47643c;overflow-wrap:anywhere}pre{margin:20px 0;border:1px solid #dee8d5;border-left:3px solid #7fa367;background:#f3f7ee;border-radius:7px;padding:16px 18px;overflow:auto;line-height:1.8}pre code{padding:0;background:none;border:0;font-size:13px;white-space:pre-wrap;overflow-wrap:anywhere}blockquote{border-left:3px solid #97b482;background:#f4f8ed;padding:10px 18px;margin:20px 0;border-radius:0 7px 7px 0}blockquote p{font-size:14px;color:#718464;margin:5px 0}table{width:100%;border-collapse:collapse;margin:22px 0;font-size:13px;line-height:1.8;table-layout:fixed}th{text-align:left;color:#547244;background:#edf4e4;font-weight:600}td,th{padding:12px 13px;border:1px solid #e2e9db;vertical-align:top;overflow-wrap:anywhere;word-break:normal}td{color:#697b5b}tr:nth-child(even) td{background:#fbfcf8}td:first-child,th:first-child{width:25%}td code{font-size:12px;border:none;padding:0;background:none}.endnote{font-size:11px;color:#a0ad94;margin-top:38px;padding-top:20px;border-top:1px solid #e4ebdb;display:flex;justify-content:space-between;gap:15px}.mobile-toc summary{cursor:pointer;color:var(--green);font-size:14px;font-weight:600}.mobile-toc nav{display:flex;flex-direction:column;gap:6px;margin-top:14px}.mobile-toc a{font-size:13px;text-decoration:none;padding:3px 0}
@media(max-width:1000px){.layout{grid-template-columns:200px minmax(0,1fr);gap:18px;padding:0 18px}.toc{padding:16px 10px}article{padding:32px 28px}h1{font-size:28px}table{font-size:12px}td,th{padding:10px}}
@media(max-width:720px){.topbar{padding:12px 18px}.brand{font-size:20px}.brand small{font-size:9px;margin-left:10px}.topbar button{font-size:12px;padding:6px 10px}.layout{display:block;padding:0 12px;margin:16px auto 30px}.toc{display:none}article{padding:25px 20px;border-radius:10px}.mobile-toc{display:block;border:1px solid #dfe8d7;border-radius:8px;padding:12px 14px;background:#f4f8ef;margin:0 0 26px}body{font-size:15px;line-height:1.9}h1{font-size:27px;letter-spacing:1px}h2{font-size:20px;margin-top:34px;padding-top:20px}h3{font-size:16px}table{font-size:12px;line-height:1.8}td,th{padding:9px 8px}td:first-child,th:first-child{width:27%}pre{padding:13px 12px}pre code{font-size:12px}.endnote{flex-direction:column;gap:3px}.doc-label{font-size:10px}h1+p{font-size:11px}.brand small{display:none}}
@media print{@page{size:A4;margin:17mm 16mm}html{scroll-padding-top:0}body{background:#fff;color:#000;font-size:10.5pt;line-height:1.75}.topbar,.toc,.mobile-toc{display:none}.layout{display:block;max-width:none;margin:0;padding:0}article{padding:0;border:0;border-radius:0;box-shadow:none}h1{font-size:25pt}h2{font-size:16pt;break-after:avoid;margin-top:24pt;padding-top:12pt}h3{font-size:12pt;break-after:avoid}p,li{orphans:3;widows:3}table{font-size:9pt;line-height:1.6}thead{display:table-header-group}tr{break-inside:avoid}td,th{padding:7pt}pre,blockquote{break-inside:avoid}a{color:#274a2b}code{font-size:.9em}.endnote{margin-top:22pt;font-size:8pt}h1+p{font-size:9pt}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
</style></head><body>
<header class="topbar"><div class="brand">青聊<small>QINGLIAO / 使用说明</small></div><button type="button" id="print-guide">打印或保存为 PDF</button></header>
<div class="layout"><aside class="toc" aria-label="文档目录"><h2>阅读目录</h2><nav>__TOC__</nav><p>本地版本<br>当前尚未部署到云端</p></aside>
<article><div class="doc-label">中文操作指南 · 适合你和朋友阅读</div><details class="mobile-toc"><summary>展开阅读目录</summary><nav>__TOC__</nav></details>__BODY__<footer class="endnote"><span>青聊 · 使用说明</span><span>本文件可离线阅读，界面与功能以实际运行版本为准。</span></footer></article></div>
<script>document.getElementById('print-guide').addEventListener('click',function(){window.print()})</script>
</body></html>'''
    TARGET.write_text(page.replace('__TOC__', ''.join(contents)).replace('__BODY__', body), encoding='utf-8')
    print(f'Generated guide with {len(contents)} sections: {TARGET}')


if __name__ == '__main__':
    build()
