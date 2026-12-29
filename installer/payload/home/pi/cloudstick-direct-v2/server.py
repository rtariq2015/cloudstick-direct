from pathlib import Path
import os
import io
import html
import stat
import shutil
import tempfile
import time
import zipfile
import subprocess
import json
import urllib.request
import traceback
import threading
from socketserver import ThreadingMixIn
from contextvars import ContextVar, copy_context
from urllib.parse import parse_qs
from datetime import datetime
from contextlib import ExitStack
from urllib.parse import urlsplit, unquote, quote
from http.server import HTTPServer, BaseHTTPRequestHandler

MOUNT = "/mnt/cloudstick_ro"
SHARED_FOLDER = os.environ.get("CLOUDSTICK_SHARED_FOLDER", "qualification")
if not SHARED_FOLDER or SHARED_FOLDER in (".", "..") or any(c in SHARED_FOLDER for c in "/\\\x00"):
    raise ValueError("CLOUDSTICK_SHARED_FOLDER must be one folder name")

STYLE = ':root{color-scheme:light;--bg:#f5f7fb;--panel:#fff;--text:#19253a;--muted:#63738a;--line:#e1e7ef;--blue:#2458d6;--hover:#edf2fa;--active:#e6eeff;--good:#087c52;--warn:#a45b08;--side:#fff;--shadow:0 1px 2px #18243b0a}\nhtml[data-theme=dark]{color-scheme:dark;--bg:#0d1420;--panel:#151f2e;--text:#e5edf8;--muted:#a0aec2;--line:#29384b;--blue:#8aafff;--hover:#202d40;--active:#223b64;--good:#55d6a2;--warn:#f4b45f;--side:#111b29;--shadow:none}\n*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:0.9375rem/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}button,input,select{font:inherit;color:inherit;background:var(--panel);border:1px solid var(--line);border-radius:0.5rem;padding:0.5625rem 0.75rem;min-height:2.375rem}button{cursor:pointer}button:hover:not(:disabled),.btn:hover{background:var(--hover)}button:disabled{opacity:.46;cursor:default}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--blue);outline-offset:2px}a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}[hidden]{display:none!important}h1,h2,h3,p{margin:0}small,.muted{color:var(--muted)}header{position:sticky;top:0;z-index:5;background:var(--panel);border-bottom:1px solid var(--line);padding:0 1.5rem}.brand{height:4rem;display:flex;align-items:center;gap:0.75rem}.brand h1{font-size:1.1875rem;letter-spacing:-.5px}.logo{display:grid;place-items:center;background:#2458d6;color:#fff;width:2.25rem;height:2.25rem;border-radius:0.625rem;font-size:1.4375rem}.subtitle{font-size:0.6875rem;color:var(--muted);letter-spacing:.5px}.cs-header-badge{color:var(--muted);font-size:0.75rem}.cs-menu-toggle{display:none}main{margin:0;padding:0;max-width:none}.cs-shell{display:grid;grid-template-columns:15.5rem minmax(0,1fr);min-height:calc(100vh - 4.0625rem)}.cs-sidebar{position:sticky;top:4.0625rem;height:calc(100vh - 4.0625rem);overflow:auto;background:var(--side);border-right:1px solid var(--line);padding:1.375rem 0.75rem;display:flex;flex-direction:column;gap:0.1875rem}.cs-sidebar button{background:transparent;border:0;display:flex;align-items:center;gap:0.6875rem;text-align:left;padding:0.625rem 0.75rem;color:var(--muted);font-weight:550}.cs-sidebar button.cs-active{background:var(--active);color:var(--blue)}.cs-sidebar svg{width:1.125rem;height:1.125rem;flex:none}.cs-nav-label{font-size:0.625rem;letter-spacing:1.2px;font-weight:700;color:var(--muted);padding:1.0625rem 0.75rem 0.375rem}.cs-side-footer{margin-top:auto;padding:1.125rem 0.75rem 0;color:var(--muted);font-size:0.75rem}.cs-content{min-width:0;padding:1.75rem clamp(1rem,2vw,2rem);width:100%;max-width:none;margin:0;align-self:start}.cs-page>h2{font-size:1.75rem;letter-spacing:-.8px;font-weight:680}.cs-description{color:var(--muted);margin:0.25rem 0 1.5rem}.panel,.cs-card{background:var(--panel);border:1px solid var(--line);border-radius:0.75rem;padding:1.25rem;margin-bottom:1.125rem;box-shadow:var(--shadow)}.cs-card h3,.panel h2{font-size:1rem;font-weight:650;margin-bottom:0.5rem}.toolbar,.cs-actions{display:flex;flex-wrap:wrap;align-items:center;gap:0.5rem;margin:0.75rem 0}.toolbar input:not([type=checkbox]){flex:1;min-width:9.375rem}.cs-primary{background:#2458d6!important;color:white!important;border-color:#2458d6!important}.cs-primary:hover{background:#1d49b8!important}.cs-grid,.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(9.375rem,1fr));gap:0.75rem}.stats>div:not(.track),.cs-stat{padding:0.9375rem;border:1px solid var(--line);border-radius:0.625rem;background:var(--panel)}.metric{font-size:1.4375rem;font-weight:650;margin-top:0.25rem;letter-spacing:-.5px}.track{height:0.5rem;background:var(--line);border-radius:0.5rem;overflow:hidden;margin:0.75rem 0;grid-column:1/-1}.fill{height:100%;background:#4485ff}.crumbs{overflow-wrap:anywhere;font-size:0.8125rem;margin-bottom:0.75rem}.item{display:flex;align-items:center;gap:0.75rem;padding:0.75rem 0.625rem;border-bottom:1px solid var(--line)}.item:last-child{border-bottom:0}.item:hover{background:var(--hover)}.info{flex:1;min-width:0;overflow-wrap:anywhere}.info a{font-weight:550;color:var(--text)}.ico{font-size:1.375rem}.btn{display:inline-flex;align-items:center;justify-content:center;min-height:2.25rem;border:1px solid var(--line);border-radius:0.5rem;padding:0.375rem 0.625rem}.star{color:var(--muted);border:0;background:transparent;font-size:1.25rem;min-width:2.125rem;padding:0.25rem}.star[aria-pressed=true]{color:#d69a29}.gridview{display:grid;grid-template-columns:repeat(auto-fill,minmax(13.125rem,1fr));gap:0.625rem}.gridview .item{border:1px solid var(--line);border-radius:0.625rem;flex-wrap:wrap}.cs-filebar{margin-bottom:0;border-bottom-left-radius:0;border-bottom-right-radius:0;padding:1rem 1.125rem}.cs-filebar .toolbar{margin:0.5rem 0}.cs-filebar #search{min-width:7.5rem}.cs-filebar .cs-selection{border-top:1px solid var(--line);padding-top:0.625rem;margin-bottom:0}.cs-filebar .cs-selection label{display:flex;align-items:center;gap:0.375rem}.cs-filebar .cs-selection #bulk-count{margin-right:auto}.cs-filebar .cs-filemeta{display:flex;gap:0.75rem;flex-wrap:wrap;margin-top:0.75rem;font-size:0.75rem;color:var(--muted)}#files{border-top:0;border-top-left-radius:0;border-top-right-radius:0;padding:0 0.625rem;min-height:5.625rem}.cs-global summary{cursor:pointer;font-weight:600;color:var(--muted)}.cs-global[open] summary{margin-bottom:0.75rem}.cs-status{font-size:0.75rem;color:var(--muted)}.cs-good{color:var(--good)}.cs-warn{color:var(--warn)}.cs-results{margin-top:0.75rem}.cs-result{display:flex;gap:0.625rem;align-items:center;padding:0.6875rem 0;border-bottom:1px solid var(--line)}.cs-result span:first-child{flex:1}.cs-result strong{text-align:right;font-size:0.8125rem;font-weight:600}.cs-summary{margin:0.875rem 0;color:var(--muted)}.cs-logs{max-height:30rem;overflow:auto}.cs-event{display:grid;grid-template-columns:9.6875rem 6.875rem minmax(0,1fr);gap:0.625rem;padding:0.625rem 0;border-bottom:1px solid var(--line);font-size:0.8125rem}.cs-event time{color:var(--muted)}.cs-help{color:var(--muted);font-size:0.8125rem;margin:0.625rem 0}.cs-busy{opacity:.7}#maint-dashboard .toolbar{align-items:center}#repair-result{margin-top:0.75rem;white-space:pre-wrap;overflow-wrap:anywhere}footer{color:var(--muted);font-size:0.75rem;padding:0.75rem 0;text-align:center}input[type=checkbox]{min-height:0;accent-color:#2458d6} @media(max-width:850px){header{padding:0 0.875rem}.cs-menu-toggle{display:inline-block}.cs-shell{grid-template-columns:1fr}.cs-sidebar{display:none;position:fixed;top:4.0625rem;bottom:0;left:0;width:14.875rem;height:auto;z-index:6;box-shadow:0 0.75rem 2.5rem #0004}.cs-sidebar.cs-open{display:flex}.cs-content{padding:1.375rem 0.875rem}.cs-header-badge{display:none}.cs-page>h2{font-size:1.5rem}.cs-event{grid-template-columns:1fr 1fr}.cs-event span:last-child{grid-column:1/-1}.panel,.cs-card{padding:0.9375rem}.cs-filebar .toolbar{gap:0.375rem}.cs-filebar .toolbar input:not([type=checkbox]){flex-basis:100%}.gridview{grid-template-columns:repeat(auto-fill,minmax(9.0625rem,1fr))}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}\n\n/* V8.1 workspace */\n.cs-sidebar button{font-size:0.875rem;min-height:2.75rem}.cs-content{align-self:stretch}.cs-page{min-width:0}.cs-page>h2{font-size:1.875rem}.cs-menu-toggle{display:inline-block}.cs-file-head{display:grid;grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 5.375rem;gap:0.75rem;align-items:center;padding:0.625rem 0.75rem;color:var(--muted);font-size:0.75rem;font-weight:650;border-bottom:1px solid var(--line);background:var(--side)}.cs-file-head span:last-child{text-align:right}#files:not(.gridview) .item:not([hidden]){display:grid;grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 2.125rem 2.5rem;gap:0.75rem;min-height:3.25rem;padding:0.5rem 0.75rem}#files:not(.gridview) .info small,#files:not(.gridview) .info br{display:none}#files .cs-size,#files .cs-date{color:var(--muted);font-size:0.8125rem;white-space:nowrap}#files.gridview .cs-size,#files.gridview .cs-date{display:none}#files.gridview .cs-file-head{display:none}#files:not(.gridview) .info{overflow:hidden}#files:not(.gridview) .info a{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#files:not(.gridview) .bulk-check{margin:0;justify-self:center}.cs-compact #files:not(.gridview) .item{min-height:2.5rem;padding-block:0.1875rem}.cs-compact #files .btn,.cs-compact #files .star{min-height:1.875rem}.cs-compact #files .ico{font-size:1.125rem}\n@media(min-width:851px){.cs-shell.cs-collapsed{grid-template-columns:4rem minmax(0,1fr)}.cs-shell.cs-collapsed .cs-sidebar{padding:1rem 0.5rem}.cs-shell.cs-collapsed .cs-sidebar button{justify-content:center;padding:0.625rem}.cs-shell.cs-collapsed .cs-nav-text,.cs-shell.cs-collapsed .cs-nav-label,.cs-shell.cs-collapsed .cs-side-footer{display:none}}\n@media(max-width:1100px){.cs-file-head{grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 5.25rem 9.0625rem 5.375rem}#files:not(.gridview) .item:not([hidden]){grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 5.25rem 9.0625rem 2.125rem 2.5rem}}\n@media(max-width:850px){.cs-file-head{display:none}#files:not(.gridview) .item:not([hidden]){display:flex;gap:0.5rem;min-height:3.375rem;padding:0.5rem 0.25rem}#files:not(.gridview) .info small,#files:not(.gridview) .info br{display:revert}#files .cs-size,#files .cs-date{display:none}#files:not(.gridview) .info a{white-space:normal}.cs-page>h2{font-size:1.5rem}}\n\n/* V8.2 adaptive typography and viewport-safe layout */\nhtml{font-size:16px}\nhtml[data-cs-scale=auto]{font-size:clamp(16px, calc(13px + .23vw), 24px)}\nhtml[data-cs-scale="100"]{font-size:16px}\nhtml[data-cs-scale="125"]{font-size:20px}\nhtml[data-cs-scale="150"]{font-size:24px}\n.cs-shell{grid-template-columns:clamp(180px,15.5rem,28vw) minmax(0,1fr)}\n.cs-content{padding-inline:clamp(12px,2vw,32px)}\n.cs-file-head{grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 5.375rem}\n#files:not(.gridview) .item:not([hidden]){grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 2.125rem 2.5rem}\n.cs-page input:not([type=checkbox]){max-width:100%;min-width:0}\n.cs-page .toolbar>*,.cs-actions>*{max-width:100%}\n.cs-filemeta{overflow-wrap:anywhere}\n.cs-sidebar button{white-space:normal;overflow-wrap:anywhere}\n.cs-display-options button[aria-pressed=true]{background:var(--active);color:var(--blue);border-color:var(--blue)}\n.cs-shell.cs-collapsed .cs-sidebar button{justify-content:center}\n@media(min-width:851px){.cs-shell.cs-collapsed{grid-template-columns:4rem minmax(0,1fr)}}\n/* Switch to mobile-style rows when scaled table columns cannot fit. */\n@media(max-width:1100px){.cs-file-head{display:none}#files:not(.gridview) .item:not([hidden]){display:flex;gap:.5rem}#files:not(.gridview) .info small,#files:not(.gridview) .info br{display:revert}#files .cs-size,#files .cs-date{display:none}#files:not(.gridview) .info a{white-space:normal}}\n@media(min-width:1101px){html[data-cs-scale="150"] .cs-file-head{grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 4.5rem 8rem 5.375rem}html[data-cs-scale="150"] #files:not(.gridview) .item:not([hidden]){grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 4.5rem 8rem 2.125rem 2.5rem}}\n@media(max-width:850px){.cs-shell{grid-template-columns:minmax(0,1fr)}.cs-sidebar{width:min(85vw,17rem)}.brand{min-width:0}.brand h1{font-size:1.1rem}.subtitle{font-size:.65rem}.cs-content{padding:1rem .75rem}.cs-grid,.stats{grid-template-columns:repeat(auto-fit,minmax(min(100%,9rem),1fr))}.cs-filebar .toolbar input:not([type=checkbox]){flex-basis:100%}.cs-page .cs-event{grid-template-columns:1fr}.cs-event span:last-child{grid-column:auto}}\n\n:root{--blue:#08665f;--active:#dcf4ed;--hover:#f1f8f6;--muted:#526579;--bg:#f3f6fa;--text:#142942}\nhtml[data-theme=dark]{--blue:#7edccc;--active:#143c40;--hover:#1a323c}\n.brand .logo{background:#164b69;color:white;border-radius:12px}\n.cs-sidebar button.cs-active{box-shadow:inset 3px 0 currentColor;background:var(--active);color:var(--blue)}\n.cs-page>h2{letter-spacing:-.035em}\n.cs-card,.cs-filebar,#files{border-radius:16px}\n.cs-empty,.drive-warning{padding:1.3rem;grid-column:1/-1;display:flex;align-items:center;justify-content:center;gap:1rem;flex-wrap:wrap}\n.drive-warning{border:1px solid var(--warn);color:var(--text);background:var(--panel);border-radius:14px}\n#favorites[aria-pressed=true]{background:var(--active);color:var(--blue);border-color:var(--blue)}\nbutton:focus-visible,a:focus-visible,input:focus-visible,summary:focus-visible,select:focus-visible{outline:3px solid var(--blue);outline-offset:2px}\n#files .info a{overflow-wrap:anywhere}\n#files .star[aria-pressed=true]{color:var(--warn)}\n[hidden]{display:none!important}\n@media(max-width:600px){\n.cs-filebar .toolbar:first-of-type{gap:.45rem}\n#search{flex-basis:100%;width:100%}\n.cs-filebar button,.cs-filebar select,.cs-filebar input:not([type=checkbox]){min-height:44px}\n.cs-filebar .toolbar button{flex:1 1 auto}\n.cs-selection{row-gap:.6rem}\n.cs-filemeta{line-height:1.55}\n}\n#files:not(.gridview) .info a{white-space:normal;overflow-wrap:anywhere}\n#files{margin-top:.8rem}\n.cs-primary{background:#086459!important;border-color:#086459!important}\n.cs-primary:hover{background:#075049!important}\n.cs-filebar:has(#bulk-clear:disabled) :is(#bulk-clear,#bulk-count,#bulk-download,.cs-filemeta>span:last-child){display:none}\n.cs-filebar:has(#bulk-clear:disabled) .cs-filemeta{margin-top:0}\n.cs-filebar .cs-selection{min-height:2rem}\n#files .star,#files .btn{display:inline-flex;align-items:center;justify-content:center;min-width:2.15rem;min-height:2.3rem}\n#files input[type=checkbox],#bulk-all{width:1rem!important;height:1rem;accent-color:var(--blue)}\n#files .ico svg{width:1.35rem;height:1.35rem;vertical-align:middle;color:var(--blue)}\n#files .ico svg.folder{fill:var(--active)}\n@media(max-width:600px){\n .cs-page:has(.cs-filebar)>.cs-description{display:none}\n .cs-global,.cs-filebar{padding:.85rem;margin-bottom:.75rem}\n .cs-global summary{font-size:.89rem}\n .cs-filebar .toolbar:not(.cs-selection){display:grid;grid-template-columns:1fr 1fr}\n .cs-filebar .toolbar:not(.cs-selection)>*{min-width:0;width:100%}\n .cs-filebar #search{grid-column:1/-1}\n .cs-filebar:has(#bulk-clear:disabled) .cs-selection{padding-top:.45rem}\n .cs-filebar:has(#bulk-clear:disabled) .cs-filemeta{justify-content:space-between}\n #files:not(.gridview) .item:not([hidden]){gap:.32rem}\n #files:not(.gridview) .info{min-width:0}\n #files:not(.gridview) .info small{font-size:.735rem}\n #files:not(.gridview) .star,#files:not(.gridview) .btn{min-height:44px}\n}\n.cs-summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,14rem),1fr));gap:.85rem}\n.cs-summary>div{border:1px solid var(--line);border-radius:14px;display:flex;flex-direction:column;align-items:flex-start;padding:1rem;gap:.55rem;background:var(--bg)}\n.cs-summary strong{font-size:1.06rem;line-height:1.35;overflow-wrap:anywhere}\n.cs-summary small{color:var(--muted);font-weight:600}\n.cs-summary .cs-help{margin:0 0 .5rem}\n.cs-summary button{margin-top:auto;min-height:44px}\n\n:root{--blue:#086c66;--bg:#edf5f3;--line:#d8e6e4;--muted:#48646d;--text:#103441}\nhtml[data-theme=dark]{--blue:#65d9c5;--bg:#0b2129;--text:#e9f8f7;--line:#33505a;--muted:#b2cccc}\n.cs-sidebar details summary{padding:1rem;cursor:pointer;font-weight:600}\n.cs-sidebar details[open] summary{border-bottom:1px solid var(--line);margin-bottom:.45rem}\n.cs-summary>div:first-child{background:linear-gradient(115deg,#103441,#126761);color:white;border:0}\n.cs-summary>div:first-child :is(.cs-help,small){color:#c3efe6}\n.cs-summary>div:first-child strong{font-size:1.3rem}\n.cs-summary>div:first-child button{background:#a7f1dc;color:#103441}\n.cs-card{border-radius:16px}\n.cs-summary>div{min-width:0}\n.cs-card details summary{cursor:pointer}\n.cs-card button,.cs-sidebar button{min-height:42px}\n'
SCRIPT = "<script>\n'use strict';\n(()=>{\nconst $=id=>document.getElementById(id);\nconst el=(tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x};\nconst button=(parent,label,fn,primary=false)=>{const x=el('button',label,primary?'cs-primary':'');x.type='button';x.onclick=fn;parent.append(x);return x};\nconst get=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}};\nconst put=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch{}};\ndocument.documentElement.dataset.csScale=['auto','100','125','150'].includes(get('cs-display-scale','auto'))?get('cs-display-scale','auto'):'auto';\nconst safeTheme=()=>get('cs-theme',matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')==='dark'?'dark':'light';\nlet theme=safeTheme(), grid=!!get('cs-grid',false), favoriteOnly=false;\nconst saved=get('cs-favorites',[]), favorites=new Set(Array.isArray(saved)?saved:[]), selected=new Set();\nlet active='Files', loading=false,lastRefresh=null,diagBusy=false,lastReport=null,maintenanceToken='',expiry=0,repairBusy=false,supportData=null;\nconst main=document.querySelector('main'), header=document.querySelector('.brand');\nconst storage=[...main.children].find(x=>x.querySelector('h2')?.textContent.trim()==='My storage');\nconst filebar=$('search').closest('.panel'), files=$('files'), originalFooter=main.querySelector('footer');\nconst shell=el('div',null,'cs-shell'), sidebar=el('nav',null,'cs-sidebar'), content=el('div',null,'cs-content');\nsidebar.setAttribute('aria-label','CloudStick navigation');shell.append(sidebar,content);main.append(shell);\nconst pages={},nav={};\nconst icons={Overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',Files:'M3 7h7l2 2h9v11H3z M3 7V4h7l2 3',Network:'M2 8q10-9 20 0 M5 12q7-6 14 0 M9 16q3-3 6 0 M12 20h.01','Remote Access':'M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20 M2 12h20 M12 2q-9 10 0 20 M12 2q9 10 0 20',Guardian:'M12 2l9 4v7q-2 6-9 9q-7-3-9-9V6z M8 12l3 3 5-6',Clock:'M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20 M12 6v6l4 2','USB & Storage':'M3 4h18v16H3z M3 14h18 M7 17h.01 M11 17h.01',Diagnostics:'M2 12h5l3-8 4 16 3-8h5',Maintenance:'M14 6l4 4 4-4 M14 6l-2-2a6 6 0 0 0-6 8L2 20l2 2 8-8a6 6 0 0 0 8-6','Logs & Support':'M5 2h10l4 4v16H5z M14 2v5h5 M8 11h8 M8 15h8 M8 19h5',Settings:'M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2 M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8'};\nconst descriptions={Overview:'Check drive space and see which backups still need verification.',Files:'Browse and download original USB files. Read-only access.',Network:'Check the Wi-Fi connection and internet access.','Remote Access':'Inspect Tailscale Funnel and remote connectivity.',Guardian:'Monitor connection protection and run the recovery engine.',Clock:'Verify time synchronization and measured clock accuracy.','USB & Storage':'Inspect storage usage and the USB refresh service.',Diagnostics:'Run system checks and export their results.',Maintenance:'Authorized service actions. Unlock with your maintenance password.','Logs & Support':'Review sanitized events and download a troubleshooting report.',Settings:'Manage the appearance of this browser.'};\nfunction svg(name){const x=document.createElementNS('http://www.w3.org/2000/svg','svg');for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':'1.7','stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true'}))x.setAttribute(k,v);const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',icons[name]);x.append(p);return x}\n\nconst tools = el('details');\ntools.append(el('summary','More tools'));\nconst primary = ['Files','Overview','USB & Storage','Settings'];\nsidebar.append(el('div','CLOUDSTICK','cs-nav-label'));\nfor (const name of [...primary, ...Object.keys(descriptions).filter(n => !primary.includes(n))]) {\n    const parent = primary.includes(name) ? sidebar : tools;\n    const b = button(parent,name,()=>navigate(name));\n    b.replaceChildren(svg(name),el('span',name,'cs-nav-text'));\n    b.setAttribute('aria-label',name);\n    b.title=name;\n    nav[name]=b;\n    const page=el('section',null,'cs-page');\n    page.hidden=true;\n    page.append(el('h2',name),el('p',descriptions[name],'cs-description'));\n    pages[name]=page;\n    content.append(page);\n}\nsidebar.append(tools);\nsidebar.append(el('div','Read-only USB access','cs-side-footer'));\nconst menu=button(header,'☰',()=>{if(matchMedia('(min-width:851px)').matches){const collapsed=shell.classList.toggle('cs-collapsed');put('cs-sidebar-collapsed',collapsed);menu.setAttribute('aria-expanded',String(!collapsed))}else{const open=sidebar.classList.toggle('cs-open');menu.setAttribute('aria-expanded',String(open))}});if(get('cs-sidebar-collapsed',false))shell.classList.add('cs-collapsed');menu.className='cs-menu-toggle';menu.setAttribute('aria-label','Toggle navigation');menu.setAttribute('aria-expanded','false');header.prepend(menu);\nconst local=location.origin==='http://127.0.0.1:8092';const publicOrigin=location.origin==='https://cloudstick.invalid';const badge=el('span',local?'Local access':'Remote access','cs-header-badge');header.insertBefore(badge,$('theme'));\nheader.querySelector('.subtitle').textContent='DIRECT';\nfunction applyTheme(){document.documentElement.dataset.theme=theme;$('theme').textContent=theme==='dark'?'☀':'◐';$('theme').setAttribute('aria-label','Toggle color theme');put('cs-theme',theme)}\n$('theme').onclick=()=>{theme=theme==='dark'?'light':'dark';applyTheme()};applyTheme();\nfunction navigate(name){if(!pages[name])name='Files';active=name;tools.open=!primary.includes(name);for(const k of Object.keys(pages)){pages[k].hidden=k!==name;nav[k].classList.toggle('cs-active',k===name);if(k===name)nav[k].setAttribute('aria-current','page');else nav[k].removeAttribute('aria-current')}sidebar.classList.remove('cs-open');menu.setAttribute('aria-expanded','false');if(name==='Overview'){loadStorageManager();loadHealth();}\n        if(name==='USB & Storage')loadStorageManager();if(name==='Files'&&lastRefresh!==null&&Date.now()-lastRefresh>120000)refreshFiles();window.scrollTo(0,0)}\nfunction card(parent,title,desc){const x=el('div',null,'cs-card');if(title)x.append(el('h3',title));if(desc)x.append(el('p',desc,'cs-help'));parent.append(x);return x}\n// Preserve server-rendered file markup and original download contracts.\nfilebar.classList.add('cs-filebar');pages.Files.append(filebar,files);if(originalFooter)pages.Files.append(originalFooter);if(storage)pages['USB & Storage'].append(storage);\nconst toolbar=$('search').closest('.toolbar'), selection=$('bulk-all').closest('.toolbar');selection.classList.add('cs-selection');selection.insertBefore($('bulk-count'),$('bulk-clear'));\n$('bulk-download').classList.add('cs-primary');$('bulk-download').textContent='Download ZIP';$('refresh').textContent='Refresh';$('layout').textContent='Grid / List';$('favorites').textContent='Favorites';$('bulk-clear').textContent='Clear';$('bulk-all').parentElement.lastChild.textContent=' Select all';\nconst meta=el('div',null,'cs-filemeta');meta.append($('status'));const live=el('span','Auto-refresh on','cs-status');live.setAttribute('aria-live','polite');meta.append(live);\n// Retain the existing safety limit; move explanatory text into a compact help line.\nfor(const c of [...filebar.children]){if(c.tagName==='BR')c.remove();else if(c.tagName==='SMALL'&&c.textContent.includes('ZIP limit')){const help=el('span',c.textContent);meta.append(help);c.remove()}}\nfilebar.append(meta);\nfunction rows(){return [...files.querySelectorAll('.item')]}\nfunction syncSelection(){const all=rows(),visible=all.filter(r=>!r.hidden),available=new Set(visible.map(r=>r.dataset.url));for(const x of selected)if(!available.has(x))selected.delete(x);for(const r of all){const c=r.querySelector('.bulk-check');c.checked=selected.has(r.dataset.url);c.disabled=!c.checked&&selected.size>=100;c.onchange=()=>{if(c.checked&&selected.size<100)selected.add(r.dataset.url);else selected.delete(r.dataset.url);syncSelection()}}$('bulk-all').checked=visible.length>0&&visible.every(r=>selected.has(r.dataset.url));$('bulk-all').indeterminate=selected.size>0&&!$('bulk-all').checked;$('bulk-all').disabled=!visible.length||visible.length>100;$('bulk-download').disabled=!selected.size||!(publicOrigin||local);$('bulk-download').title='Export selected files as a ZIP';$('bulk-clear').disabled=!selected.size;const chosen=visible.filter(r=>selected.has(r.dataset.url));const bytes=chosen.filter(r=>r.dataset.folder==='0').reduce((n,r)=>n+Number(r.dataset.size),0);$('bulk-count').textContent=selected.size+' selected · '+(bytes/1048576).toFixed(2)+' MiB'+(chosen.some(r=>r.dataset.folder==='1')?' + folder contents':'')}\nfunction decorateFileRow(r){if(r.querySelector('.cs-size'))return;const info=r.querySelector('.info');if(!info)return;const folder=r.dataset.folder==='1';const bytes=Number(r.dataset.size);const size=el('span',folder?'—':(Number.isFinite(bytes)?(bytes<1048576?(bytes/1024).toFixed(1)+' KB':(bytes/1048576).toFixed(2)+' MiB'):'—'),'cs-size');const d=new Date(Number(r.dataset.date)*1000);const date=el('span',isNaN(d.getTime())?'—':d.toLocaleDateString()+' '+d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}),'cs-date');info.after(size,date)}\nfunction fileHeader(){let h=files.querySelector('.cs-file-head');if(!h){h=el('div',null,'cs-file-head');for(const v of ['','','Name','Size','Modified','Actions'])h.append(el('span',v));files.prepend(h)}}\nconst empty = el('div', null, 'cs-empty');\nconst message = el('strong');\nempty.append(message);\nconst reset = button(empty, 'Clear filters', () => {\n    $('search').value = '';\n    favoriteOnly = false;\n    render();\n    $('search').focus();\n});\n$('status').setAttribute('role', 'status');\n$('search').type = 'search';\n$('search').setAttribute('aria-label', 'Filter this folder');\n$('search').placeholder = 'Filter this folder';\n$('sort').setAttribute('aria-label', 'Sort files');\nconst collator = new Intl.Collator(undefined, {numeric: true});\n\nfunction fileDetails(row) {\n    if (row.querySelector('.cs-size')) return;\n    decorateFileRow(row);\n    const folder = row.dataset.folder === '1';\n    const bytes = Number(row.dataset.size);\n    const size = row.querySelector('.cs-size');\n    const brief = row.querySelector('.info small');\n    if (!folder && size && brief) {\n        const label = bytes < 1024 ? bytes + (bytes === 1 ? ' byte' : ' bytes') :\n            bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KiB' : (bytes / 1048576).toFixed(2) + ' MiB';\n        size.textContent = label;\n        brief.textContent = label + ' · ' + row.querySelector('.cs-date').textContent;\n    }\n    const icon = row.querySelector('.ico');\n    if (icon) {\n        const glyph = svg('Files');\n        if (folder) glyph.classList.add('folder');\n        else glyph.firstChild.setAttribute('d', 'M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6 M9 17h4');\n        icon.replaceChildren(glyph);\n    }\n}\n\nfunction render() {\n    fileHeader();\n    files.classList.toggle('gridview', grid);\n    $('layout').textContent = grid ? 'List view' : 'Grid view';\n    $('layout').removeAttribute('aria-pressed');\n    $('favorites').textContent = 'Favorites';\n    $('favorites').setAttribute('aria-pressed', String(favoriteOnly));\n    const text = $('search').value.trim().toLowerCase();\n    const sort = $('sort').value;\n    const all = rows().sort((a,b) => {\n        const x = a.dataset, y = b.dataset;\n        if (x.folder !== y.folder) return Number(y.folder) - Number(x.folder);\n        if (sort === 'date') return Number(y.date) - Number(x.date);\n        if (sort === 'size') return Number(y.size) - Number(x.size);\n        return collator.compare(x.name, y.name);\n    });\n    let count = 0;\n    const focus = files.contains(document.activeElement) ? document.activeElement : null;\n    const batch = document.createDocumentFragment();\n    for (const row of all) {\n        fileDetails(row);\n        const {name, url} = row.dataset;\n        const fav = favorites.has(url);\n        row.hidden = !name.toLowerCase().includes(text) || (favoriteOnly && !fav);\n        const star = row.querySelector('.star');\n        star.textContent = fav ? '★' : '☆';\n        star.setAttribute('aria-label', 'Favorite ' + name);\n        star.setAttribute('aria-pressed', String(fav));\n        star.onclick = () => {\n            if (favorites.has(url)) favorites.delete(url); else favorites.add(url);\n            put('cs-favorites', [...favorites]);\n            render();\n        };\n        row.querySelector('.btn')?.setAttribute('aria-label', 'Download ' + name);\n        batch.append(row);\n        if (!row.hidden) count++;\n    }\n    files.append(batch, empty);\n    if (focus) (focus.closest('.item')?.hidden ? $('favorites') : focus).focus({preventScroll:true});\n    $('status').textContent = (text || favoriteOnly ? count + ' of ' + all.length : all.length)\n        + (all.length === 1 ? ' item' : ' items') + ' · Read-only';\n    empty.hidden = count !== 0;\n    message.textContent = !all.length ? 'This folder is empty.' :\n        text ? 'No files match your filters.' : 'No favorites in this folder.';\n    reset.hidden = !text && !favoriteOnly;\n    syncSelection();\n}\n\n$('bulk-all').onchange=()=>{selected.clear();if($('bulk-all').checked)for(const r of rows().filter(r=>!r.hidden).slice(0,100))selected.add(r.dataset.url);syncSelection()};$('bulk-clear').onclick=()=>{selected.clear();syncSelection()};$('bulk-download').onclick=()=>{if(!selected.size||!(publicOrigin||local))return;const f=el('form');f.method='POST';f.action='/api/bulk-download';f.hidden=true;for(const url of selected){const field=el('input');field.type='hidden';field.name='path';field.value=decodeURIComponent(url);f.append(field)}document.body.append(f);f.submit();f.remove()};$('layout').onclick=()=>{grid=!grid;put('cs-grid',grid);render()};$('favorites').onclick=()=>{favoriteOnly=!favoriteOnly;$('favorites').textContent=favoriteOnly?'Show all':'Favorites';render()};$('search').oninput=render;$('sort').onchange=render;\nconst warning = el('div', null, 'drive-warning');\nwarning.setAttribute('role', 'alert');\nwarning.hidden = true;\nconst notice = el('span');\nwarning.append(notice);\nconst retry = button(warning, 'Try again', () => refreshFiles());\nfilebar.after(warning);\n\nasync function refreshFiles() {\n    if (loading || document.hidden || active !== 'Files') return;\n    loading = true;\n    retry.disabled = $('refresh').disabled = true;\n    live.textContent = 'Refreshing…';\n    const controller = new AbortController();\n    const limit = setTimeout(() => controller.abort(), 15000);\n    try {\n        const response = await fetch(location.pathname, {cache:'no-store', signal:controller.signal});\n        if (!response.ok) {\n            const error = new Error();\n            error.status = response.status;\n            throw error;\n        }\n        const doc = new DOMParser().parseFromString(await response.text(), 'text/html');\n        const incoming = doc.getElementById('files');\n        if (!incoming) throw new Error();\n        files.replaceChildren(...Array.from(incoming.children));\n        files.hidden = false;\n        warning.hidden = true;\n        render();\n        lastRefresh = Date.now();\n        live.textContent = 'Updated at ' + new Date().toLocaleTimeString() + ' · Auto-refresh on';\n    } catch (error) {\n        selected.clear();\n        files.replaceChildren();\n        files.hidden = true;\n        syncSelection();\n        globalResults.replaceChildren();\n        $('status').textContent = 'Listing unavailable';\n        live.textContent = 'Refresh failed';\n        notice.textContent = error.status === 503 ? 'CloudStick replied, but files are temporarily unavailable.' :\n            error.status === 401 ? 'Sign in again to view files.' : 'Couldn’t load this folder. Check your connection or reopen Files.';\n        warning.hidden = false;\n    } finally {\n        clearTimeout(limit);\n        loading = false;\n        retry.disabled = $('refresh').disabled = false;\n    }\n}\n\n$('refresh').onclick=refreshFiles;setInterval(()=>{if(active==='Files'&&!document.hidden&&!selected.size)refreshFiles()},120000);render();\nconst global=el('details',null,'cs-card cs-global');global.append(el('summary','Search all folders and recent files'));const globalBar=el('div',null,'toolbar');const globalInput=el('input');globalInput.placeholder='Search all shared folders';globalInput.setAttribute('aria-label','Search all shared folders');globalBar.append(globalInput);const globalResults=el('div');let globalBusy=false;\nasync function globalSearch(action){if(globalBusy||action==='search'&&!globalInput.value.trim())return;globalBusy=true;globalResults.textContent='Searching…';try{const r=await fetch('/?cs4='+action+'&q='+encodeURIComponent(globalInput.value.trim()),{cache:'no-store'});if(!r.ok)throw Error();const d=await r.json();globalResults.replaceChildren(el('p',d.files.length+' results'+(d.limited?' · limited search':''),'cs-help'));for(const f of d.files){const row=el('div',null,'item'),a=el('a',f.name,'info'),dl=el('a','Download','btn');if(typeof f.url!=='string'||!f.url.startsWith('/')||f.url.startsWith('//'))continue;a.href=f.url;dl.href=f.url+'?download=1';row.append(a,dl);globalResults.append(row)}}catch{globalResults.textContent='Search unavailable.'}finally{globalBusy=false}}\nbutton(globalBar,'Search',()=>globalSearch('search'));button(globalBar,'Recent files',()=>globalSearch('recent'));globalInput.onkeydown=e=>{if(e.key==='Enter')globalSearch('search')};global.append(globalBar,globalResults);pages.Files.insertBefore(global,filebar);\n// Read-only health and diagnostics.\nconst overview=card(pages.Overview,'System resources'),metrics=el('div',null,'cs-grid');overview.append(metrics);const healthBar=el('div',null,'cs-actions');overview.append(healthBar);let healthBusy=false;\n// Keep cloud verification separate from local storage inventory.\nconst summaryCard = card(pages.Overview, 'Drive and backup');\npages.Overview.insertBefore(summaryCard, overview);\nconst summaryGrid = el('div', null, 'cs-summary');\nsummaryCard.append(summaryGrid);\nfunction summaryItem(title, detail, action, destination) {\n    const item = el('div');\n    const state = el('strong', 'Not checked');\n    item.append(el('small', title), state, el('p', detail, 'cs-help'));\n    button(item, action, () => nav[destination].click());\n    summaryGrid.append(item);\n    return state;\n}\nconst driveState = summaryItem('USB files', 'Browse shared files.', 'Browse files', 'Files');\nconst copyState = summaryItem('Recovery copies', 'Local archives require a checksum check.', 'Inspect storage', 'USB & Storage');\nconst cloudState = summaryItem('Filen backup', 'Use Manager to compare a saved file. A running service cannot confirm delivery.', 'Check network', 'Network');\ncopyState.textContent = 'Not checked';\ncloudState.textContent = 'Verification required';\nconst stamp = el('p', '', 'cs-help');\nstamp.setAttribute('role','status');\nsummaryCard.append(stamp);\nconst shortcuts = el('div', null, 'cs-actions');\nsummaryCard.append(shortcuts);\nbutton(shortcuts, 'Display preferences', () => nav.Settings.click());\nbutton(shortcuts, 'Remote connection', () => nav['Remote Access'].click());\nfunction inventoryWarning(b) {\n    switch (b?.refresh_state) {\n        case 'failed': return 'Could not refresh the backup list';\n        case 'previous': return 'Waiting for the first backup check since restart';\n        case 'stale': return 'Backup list is out of date';\n        case 'unknown': return 'Could not confirm when the list last refreshed';\n        case 'refreshing': return 'Refreshing the backup list…';\n        default: return '';\n    }\n}\nfunction inventoryLabel(b) {\n    const warning = inventoryWarning(b);\n    if (warning) return warning;\n    if (!b?.available || !Number.isSafeInteger(b.compressed_backups) || b.compressed_backups < 0)\n        return 'Inventory unavailable';\n    if (b.invalid_entries > 0) return 'Review inventory';\n    return b.compressed_backups === 1 ? '1 local archive' : b.compressed_backups + ' local archives';\n}\n// The Pi serves one request at a time on each listener. Do not start the\n// health deadline behind a pending inventory audit on this connection.\nlet pendingStorage = null;\nfunction loadStorageManager() {\n    if (!pendingStorage) {\n        pendingStorage = readStorage().finally(() => { pendingStorage = null; });\n    }\n    return pendingStorage;\n}\nfunction refreshVisibleStorage() {\n    if (!document.hidden && (active === 'USB & Storage' || active === 'Overview')) loadStorageManager();\n}\nsetInterval(refreshVisibleStorage, 60000);\ndocument.addEventListener('visibilitychange',refreshVisibleStorage);\nwindow.addEventListener('pageshow',refreshVisibleStorage);\nasync function loadHealth() {\n    if (healthBusy) return;\n    healthBusy = true;\n\n    metrics.textContent = pendingStorage ? 'Waiting for storage check…' : 'Checking device…';\n    driveState.textContent = 'Checking…';\n    stamp.textContent = '';\n    try {\n        if (pendingStorage) await pendingStorage;\n        if (active !== 'Overview') return;\n        metrics.textContent = 'Checking device…';\n        const r = await fetch('/?cs4=health', {cache:'no-store', signal:AbortSignal.timeout(15000)});\n        if (!r.ok) throw Error();\n        const d = await r.json();\n        if (![d.ram,d.total,d.uptime,d.swap].every(Number.isFinite)) throw Error();\n        \n        driveState.textContent = 'Available for browsing';\n        if (Number.isSafeInteger(d.usb_free) && Number.isSafeInteger(d.usb_total) &&\n                d.usb_free >= 0 && d.usb_total > 0 && d.usb_free <= d.usb_total) {\n            const gib = n => (n / 1073741824).toFixed(1);\n            driveState.textContent = gib(d.usb_free)+' GiB free of '+gib(d.usb_total)+' GiB';\n        }\n\n        stamp.textContent = 'Device checked at ' + new Date().toLocaleTimeString();\n        const values = [\n            ['Available RAM', d.ram + ' / ' + d.total + ' MiB'],\n            ['Temperature', d.temperature == null ? 'Unavailable' : Number(d.temperature).toFixed(1) + ' °C'],\n            ['Wi-Fi signal', d.wifi == null ? 'Unavailable' : d.wifi + ' dBm'],\n            ['Uptime', Math.floor(d.uptime/3600)+'h '+Math.floor(d.uptime%3600/60)+'m'],\n            ['Swap used', d.swap+' MiB']\n        ];\n        metrics.replaceChildren();\n        for (const [key, value] of values) {\n            const item = el('div',null,'cs-stat');\n            item.append(el('small',key),el('div',value,'metric'));\n            if (key==='Wi-Fi signal' && d.wifi!=null && d.wifi<=-80)\n                item.append(el('small','Very weak signal','cs-warn'));\n            metrics.append(item);\n        }\n    } catch {\n        driveState.textContent = 'Access unconfirmed';\n        metrics.textContent = 'Device status unavailable. Refresh to retry.';\n        lastRefresh = 0;\n    } finally {\n        healthBusy = false;\n    }\n}\n\nbutton(healthBar,'Refresh status',()=>{loadStorageManager();loadHealth()});button(healthBar,'Run system tests',()=>{navigate('Diagnostics');runChecks(diagResults)},true);\nfunction downloadJSON(data,name){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}\nconst diagnostic=card(pages.Diagnostics,'System checks','Runs the existing 17-check diagnostic suite. Individual pages display only their relevant results.');const diagActions=el('div',null,'cs-actions'),diagResults=el('div',null,'cs-results');diagnostic.append(diagActions,diagResults);const diagButtons=[];\nasync function runChecks(output,names=[]){if(diagBusy){output.textContent='Another diagnostic is running.';return}diagBusy=true;diagButtons.forEach(b=>b.disabled=true);output.textContent='Running diagnostics…';try{const r=await fetch('/?cs4=diagnostics',{cache:'no-store'});if(!r.ok)throw Error();const data=await r.json();if(!Array.isArray(data))throw Error();lastReport={generated:new Date().toISOString(),checks:data};exportDiag.disabled=false;const subset=names.length?data.filter(x=>names.includes(x.name)):data;output.replaceChildren();for(const item of subset){const row=el('div',null,'cs-result');row.append(el('span',item.name),el('strong',(item.skipped?'— ':item.ok?'✓ ':'⚠ ')+item.status,item.skipped?'cs-help':item.ok?'cs-good':'cs-warn'));output.append(row)}output.prepend(el('p',subset.filter(x=>x.ok).length+' / '+subset.filter(x=>!x.skipped).length+' checks passed'+(subset.some(x=>x.skipped)?' · '+subset.filter(x=>x.skipped).length+' skipped':''),'cs-summary'))}catch{lastReport=null;exportDiag.disabled=true;output.textContent='Diagnostics unavailable. Try again.'}finally{diagBusy=false;diagButtons.forEach(b=>b.disabled=false)}}\ndiagButtons.push(button(diagActions,'Run All System Tests',()=>runChecks(diagResults),true));const exportDiag=button(diagActions,'Export results',()=>{if(lastReport)downloadJSON(lastReport,'CloudStick-diagnostics.json')});exportDiag.disabled=true;\nconst groups={'Network':['Wi-Fi manager','Wi-Fi connection','Internet'],'Remote Access':['Tailscale agent','Funnel endpoint','Public website','Local website'],'Guardian':['Guardian timer','Automatic recovery'],'Clock':['Clock timer','HTTPS clock'],'USB & Storage':['USB gadget','USB refresh timer','Last USB refresh']};\nfor(const [name,checks] of Object.entries(groups)){const x=card(pages[name],'Component diagnostics'),bar=el('div',null,'cs-actions'),out=el('div',null,'cs-results');x.append(bar,out);diagButtons.push(button(bar,'Run checks',()=>runChecks(out,checks),true));const action={'Guardian':['guardian','Run Guardian now'],'Clock':['clock','Verify clock now'],'USB & Storage':['refresh','Restart refresh']}[name];if(action)button(bar,action[1],()=>manualControl(action[0]));if(name==='Remote Access')x.append(el('p','If the tunnel is down, use the local website at http://127.0.0.1:8092. Restarting may briefly interrupt remote access.','cs-help'))}\n// Preserve fixed maintenance action allowlist, password/session and POST protocol.\nconst maintenance=card(pages.Maintenance,'Maintenance access');const login=el('form'),password=el('input');password.type='password';password.autocomplete='off';password.placeholder='Maintenance password';password.required=true;password.setAttribute('aria-label','Maintenance password');const loginBar=el('div',null,'toolbar');loginBar.append(password);const submit=el('button','Unlock maintenance','cs-primary');submit.type='submit';loginBar.append(submit);login.append(loginBar);maintenance.append(login);\nconst dashboard=el('div');dashboard.hidden=true;const sessionBar=el('div',null,'toolbar'),sessionStatus=el('span','Maintenance unlocked','cs-good');sessionBar.append(sessionStatus);button(sessionBar,'Lock',lockMaintenance);dashboard.append(sessionBar);maintenance.append(dashboard);const resultBox=el('p');resultBox.id='repair-result';resultBox.setAttribute('aria-live','polite');maintenance.append(resultBox);const repairButtons={};\nconst guardianNotice='When Wi-Fi recovery is on, Guardian may switch to another saved network. This can interrupt your connection.';\nconst actions=[['refresh','Restart refresh','restart'],['website','Restart website','restart'],['clock','Verify clock now','start'],['guardian','Run Guardian now','start']];const serviceBar=el('div',null,'cs-actions');dashboard.append(el('h3','Service recovery'),serviceBar,el('p','USB, SSH and Tailscale settings stay the same. '+guardianNotice,'cs-help'));\nfor(const [key,label,verb] of actions)repairButtons[key]=button(serviceBar,label,()=>repair(key,label,verb));\nasync function maintenanceRequest(data){\n const controller=new AbortController();\n const timeout=setTimeout(()=>controller.abort(),12000);\n try{\n  const r=await fetch('/api/maintenance',{method:'POST',cache:'no-store',redirect:'error',signal:controller.signal,headers:{'Content-Type':'application/json','X-CloudStick-Repair':'1'},body:JSON.stringify(data)});\n  const result=await r.json();\n  if(!result||typeof result!=='object'||Array.isArray(result))throw Error('Invalid repair response');\n  return {ok:r.ok,code:r.status,result};\n }finally{clearTimeout(timeout)}\n}\nlet uncertain=null;\nconst reviewPanel=el('div',null,'card'),reviewText=el('p');\nreviewPanel.hidden=true;\nreviewPanel.append(el('h3','Check the last repair'),reviewText);\ndashboard.append(reviewPanel);\nfunction holdRepair(item){\n uncertain=item||null;\n reviewPanel.hidden=!uncertain;\n const label=actions.find(([key])=>key===uncertain?.service)?.[1]||'Last repair';\n const reviewable=!!item?.job&&!item.waiting;\n reviewButton.hidden=!reviewable;\n checkButton.hidden=reviewable;\n reviewText.textContent=!item?'':reviewable?\n  label+' · We could not confirm the result. Check diagnostics before continuing. Marking it reviewed will not run it again.':\n  'Repairs are paused until we hear from the Pi. Checking the result will not run a repair.';\n Object.values(repairButtons).forEach(b=>b.disabled=repairBusy||!!uncertain);\n}\nfunction waitingFor(job){\n holdRepair({waiting:true,job});\n resultBox.textContent='We lost the connection or the result is not ready. Check the result before starting another repair.';\n}\nconst checkButton=button(reviewPanel,'Check result',async()=>{\n const item=uncertain,token=maintenanceToken;\n if(!token||!item?.waiting||repairBusy||checkButton.disabled)return;\n checkButton.disabled=true;\n resultBox.textContent='Checking the last repair…';\n try{\n  const {code,result}=await maintenanceRequest({action:'check_repair',session:token,job:item.job});\n  if(token!==maintenanceToken||item!==uncertain)return;\n  if(code===401){showLocked('Unlock maintenance to check the last repair.');return}\n  if(code!==200)throw Error('Unavailable');\n  if(result.recovery?.job){\n   holdRepair(result.recovery);\n   resultBox.textContent='Review the unfinished repair.';\n  }else if(result.busy===true){\n   resultBox.textContent='The Pi is still working. Check again in a moment.';\n  }else if(result.busy===false&&result.recovery===null){\n   holdRepair(null);\n   resultBox.textContent=result.outcome==='success'?'The repair finished.':\n    result.outcome==='failed'?'The repair failed. Check diagnostics.':\n    'No repair is waiting. The earlier result is unconfirmed. Check diagnostics before trying again.';\n  }else throw Error('Incomplete response');\n }catch{\n  if(token===maintenanceToken&&item===uncertain)resultBox.textContent='Still waiting for the Pi. Check your connection and try checking again.';\n }finally{checkButton.disabled=false}\n});\nconst reviewButton=button(reviewPanel,'Mark as reviewed',async()=>{\n const item=uncertain,token=maintenanceToken;\n if(!item?.job||item.waiting||!token||repairBusy||!confirm('Have you checked the last repair? Its result will stay unknown. No action will run.'))return;\n reviewButton.disabled=true;\n try{\n  const reply=await maintenanceRequest({action:'review',session:token,job:item.job});\n  if(token!==maintenanceToken||item!==uncertain)return;\n  if(reply.code===401){showLocked(reply.result.message);return}\n  if(reply.code===200&&reply.result.message)holdRepair(null);\n  resultBox.textContent=reply.result.message;\n }catch{if(token===maintenanceToken)resultBox.textContent='Could not confirm your review. Lock maintenance and sign in again.'}\n finally{reviewButton.disabled=false}\n});\nfunction showLocked(msg='Maintenance locked.'){maintenanceToken='';holdRepair(null);expiry=0;dashboard.hidden=true;login.hidden=false;password.value='';resultBox.textContent=msg;supportData=null;if(typeof supportDownload!=='undefined')supportDownload.disabled=true;if(typeof supportOutput!=='undefined')supportOutput.replaceChildren();if(typeof supportInfo!=='undefined')supportInfo.textContent='Unlock maintenance to generate a report.'}\nasync function lockMaintenance(){const token=maintenanceToken;showLocked();if(token)try{await maintenanceRequest({action:'lock',session:token})}catch{resultBox.textContent='Locked locally; server session expires automatically.'}}\nlogin.onsubmit=async e=>{e.preventDefault();const pw=password.value;password.value='';submit.disabled=true;resultBox.textContent='Authenticating…';try{const reply=await maintenanceRequest({action:'unlock',password:pw});if(reply.ok&&reply.result.session){maintenanceToken=reply.result.session;expiry=Date.now()+300000;login.hidden=true;dashboard.hidden=false;holdRepair(reply.result.busy?{waiting:true}:reply.result.recovery);resultBox.textContent=reply.result.busy?'The Pi is still working.':uncertain?'Review the unfinished repair.':'Maintenance unlocked.';supportInfo.textContent='Choose a time range and generate a report.'}else showLocked(reply.result.message||'Authentication denied.')}catch{showLocked('Authentication unavailable.')}finally{submit.disabled=false}};\nsetInterval(()=>{if(!maintenanceToken)return;const sec=Math.ceil((expiry-Date.now())/1000);if(sec<=0){lockMaintenance();return}sessionStatus.textContent='Unlocked · '+Math.floor(sec/60)+'m '+sec%60+'s remaining'},1000);\nfunction manualControl(key){navigate('Maintenance');if(!maintenanceToken){resultBox.textContent='Unlock maintenance, then choose the requested action.';password.focus();return}repairButtons[key]?.focus();repairButtons[key]?.click()}\nasync function repair(key,label,verb){\n if(!maintenanceToken||repairBusy||uncertain)return;\n const warning=key==='guardian'?' '+guardianNotice:key==='website'?' The connection may be interrupted.':'';\n if(!confirm(label+'?'+warning))return;\n repairBusy=true;\n holdRepair(null);\n resultBox.textContent='Submitting request…';\n const token=maintenanceToken;\n let job;\n try{\n  const reply=await maintenanceRequest({action:verb,service:key,session:token});\n  if(token!==maintenanceToken)return;\n  if(reply.code===401){showLocked(reply.result.message);return}\n  if(reply.result.recovery?.job){holdRepair(reply.result.recovery);resultBox.textContent=reply.result.message;return}\n  if(reply.code!==202||typeof reply.result.id!=='string'||!reply.result.id){\n   waitingFor();\n   if(reply.code===429)resultBox.textContent=reply.result.message;\n   return;\n  }\n  job=reply.result.id;\n  expiry=Date.now()+300000;\n  resultBox.textContent='Request accepted. Checking completion…';\n  for(let i=0;i<30;i++){\n   await new Promise(resolve=>setTimeout(resolve,3000));\n   if(maintenanceToken!==token)return;\n   const status=await maintenanceRequest({action:'status',job,session:token});\n   if(token!==maintenanceToken)return;\n   if(status.code===401){showLocked(status.result.message);return}\n   const data=status.result;\n   if(data.recovery?.job){holdRepair(data.recovery);resultBox.textContent=data.message||'Review the unfinished repair.';return}\n   if(status.code!==200)break;\n   if(data.state==='pending')continue;\n   if(data.id===job&&['success','failed','reviewed'].includes(data.state)){\n    resultBox.textContent=data.message||data.state;\n    return;\n   }\n   break;\n  }\n  waitingFor(job);\n }catch{if(token===maintenanceToken)waitingFor(job)}\n finally{repairBusy=false;holdRepair(uncertain)}\n}\n// Sanitized support report: readable timeline, original classified JSON download.\nconst support=card(pages['Logs & Support'],'Support report','Classified journal events only. Raw messages, passwords and QA contents are not included by the existing collector. Review before sharing.');const supportBar=el('div',null,'toolbar'),range=el('select');range.setAttribute('aria-label','Log time range');for(const [v,t] of [['1h','Last hour'],['24h','Last 24 hours'],['7d','Last 7 days'],['boot','Current boot']]){const o=el('option',t);o.value=v;range.append(o)}range.value='24h';supportBar.append(range);support.append(supportBar);const supportInfo=el('p','Unlock maintenance to generate a report.','cs-help'),supportOutput=el('div',null,'cs-logs');support.append(supportInfo,supportOutput);\nconst collect=button(supportBar,'Generate report',async()=>{if(!maintenanceToken){navigate('Maintenance');resultBox.textContent='Unlock maintenance, then return to Logs & Support.';return}const token=maintenanceToken;collect.disabled=true;supportDownload.disabled=true;supportData=null;supportOutput.replaceChildren();supportInfo.textContent='Collecting classified events…';try{const reply=await maintenanceRequest({action:'support',session:token,period:range.value});if(maintenanceToken!==token)return;if(reply.code===401){showLocked(reply.result.message);return}if(!reply.ok||!Array.isArray(reply.result.services))throw Error();supportData=reply.result;const events=[],unavailable=[];let omitted=0;for(const svc of supportData.services){if(!svc.journal_available)unavailable.push(svc.component);omitted+=Number(svc.unclassified)||0;for(const item of svc.events||[])events.push({...item,component:svc.component})}events.sort((a,b)=>String(b.time).localeCompare(String(a.time)));supportInfo.textContent=events.length+' classified events · '+omitted+' unclassified entries omitted'+(unavailable.length?' · Unavailable: '+unavailable.join(', '):'')+'. Up to 100 journal entries per service.';for(const event of events){const row=el('div',null,'cs-event');const d=new Date(event.time);row.append(el('time',isNaN(d)?String(event.time):d.toLocaleString()),el('strong',event.component),el('span',event.event));supportOutput.append(row)}if(!events.length)supportOutput.append(el('p','No classified events in this report.','cs-help'));supportDownload.disabled=false}catch{supportInfo.textContent='Support report unavailable. Try again or check maintenance authentication.'}finally{collect.disabled=false}},true);\nconst supportDownload=button(supportBar,'Download JSON',()=>{if(supportData&&maintenanceToken)downloadJSON(supportData,'CloudStick-Support.json')});supportDownload.disabled=true;button(supportBar,'Unlock / Lock',()=>navigate('Maintenance'));\nconst settings=card(pages.Settings,'Appearance','Preferences are stored in this browser, not on the Raspberry Pi.');const settingBar=el('div',null,'cs-actions');settings.append(settingBar);button(settingBar,'Light theme',()=>{theme='light';applyTheme()});button(settingBar,'Dark theme',()=>{theme='dark';applyTheme()});\nconst density=card(pages.Settings,'File row density','Adjust spacing in list view. This preference stays in your browser.');const densityBar=el('div',null,'cs-actions');density.append(densityBar);function applyDensity(value){document.documentElement.classList.toggle('cs-compact',value==='compact');put('cs-density',value)}button(densityBar,'Comfortable',()=>applyDensity('comfortable'));button(densityBar,'Compact',()=>applyDensity('compact'));applyDensity(get('cs-density','comfortable'));\n// V8.2 display scaling, stored per browser. No server requests.\nconst display=card(pages.Settings,'Interface scaling','Auto adapts to the browser viewport. Choose a fixed size if you prefer. Browser zoom remains available.');\nconst displayBar=el('div',null,'cs-actions cs-display-options');display.append(displayBar);\nconst scaleInfo=el('p','','cs-help');display.append(scaleInfo);\nconst scaleButtons={};\nfunction applyScale(value){\n if(!['auto','100','125','150'].includes(value))value='auto';\n document.documentElement.dataset.csScale=value;put('cs-display-scale',value);\n for(const [key,b] of Object.entries(scaleButtons))b.setAttribute('aria-pressed',String(key===value));\n scaleInfo.textContent=value==='auto'?'Automatic viewport scaling is enabled.':'Fixed interface scale: '+value+'%.';\n}\nfor(const [value,label] of [['auto','Automatic'],['100','100%'],['125','125%'],['150','150%']])scaleButtons[value]=button(displayBar,label,()=>applyScale(value));\napplyScale(get('cs-display-scale','auto'));\n\nconst storageManager = card(\n    pages['USB & Storage'],\n    'Storage Manager',\n    'View USB capacity and available physical storage.'\n);\n\nconst storageMetrics = el('div', null, 'cs-grid');\nconst storageOptions = el('div', null, 'cs-results');\nconst storageActions = el('div', null, 'cs-actions');\n\nstorageManager.append(\n    storageMetrics,\n    storageOptions,\n    storageActions\n);\n\nlet storageBusy = false;\n\nasync function readStorage(){\n    if(storageBusy)return;\n    storageBusy = true;\n        storageOptions.replaceChildren();\n        copyState.textContent = 'Checking…';\n    storageMetrics.textContent = 'Checking storage...';\n\n    const controller = new AbortController();\n    let timer;\n    try{\n        // Bound both fetching and decoding. Only the winning result may\n        // update the page, even when an old request ignores cancellation.\n        const deadline = new Promise((_, reject) => {\n            timer = setTimeout(() => { controller.abort(); reject(Error()); }, 20000);\n        });\n        const response = fetch('/?cs4=storage-manager',\n            {cache:'no-store', signal:controller.signal}).then(r => {\n                if (!r.ok) throw Error();\n                return r.json();\n            });\n        const d = await Promise.race([response, deadline]);\n\n        storageMetrics.replaceChildren();\n        storageOptions.replaceChildren();\n\n        const values = [\n            ['USB capacity',d.current_capacity_gib+' GiB'],\n            ['Available SD space',d.available_sd_gib+' GiB'],\n            ['Protected reserve',d.reserve_gib+' GiB'],\n            ['USB host',d.usb_host_detached?'Detached':'Attached or unverified']\n        ];\n\n        for(const [name,value] of values){\n            const item = el('div',null,'cs-stat');\n            item.append(\n                el('small',name),\n                el('div',value,'metric')\n            );\n            storageMetrics.append(item);\n        }\n\n        \n        // CLOUDSTICK_BACKUP_UI_V1\n\n        const b = d.backup_status; copyState.textContent = inventoryLabel(b);\n\n        const backupPanel = el(\n            'div',null,'cs-card'\n        );\n\n        backupPanel.append(\n            el('h3','Device recovery copies')\n        );\n\n        const warning = inventoryWarning(b);\n        if (warning) {\n            const detail = b.has_snapshot ? ' Showing the last saved list.' : ' No saved list is available.';\n            backupPanel.append(el('p', warning + detail, 'cs-warn'));\n        }\n        if (b && (b.available || b.has_snapshot)) {\n\n            const backupValues = [\n                ['Compressed recovery copies',\n                    String(b.compressed_backups)],\n                ['Catalog entries',\n                    String(b.valid_inventory_entries)],\n                ['Invalid entries',\n                    String(b.invalid_entries)],\n                ['Archive storage',\n                    (b.archive_bytes/1048576)\n                    .toFixed(2)+' MiB']\n            ];\n\n            const backupGrid = el(\n                'div',null,'cs-grid'\n            );\n\n            for(const [name,value] of backupValues){\n                const item = el(\n                    'div',null,'cs-stat'\n                );\n\n                item.append(\n                    el('small',name),\n                    el('div',value,'metric')\n                );\n\n                backupGrid.append(item);\n            }\n\n            backupPanel.append(backupGrid);\n\n            const updated = new Date(b.updated_at);\n\n            backupPanel.append(\n                el('p',\n                    'Last successful check · '+\n                    updated.toLocaleString(),\n                    'cs-help')\n            );\n\n            backupPanel.append(\n                el('p',\n                    'Checksum verification is separate.',\n                    'cs-help')\n            );\n\n        }else if (!warning) {\n\n            backupPanel.append(\n                el('p',\n                    'Recovery inventory unavailable.',\n                    'cs-warn')\n            );\n        }\n\n        backupPanel.append(\n            el('p',\n                'These are historical device archives. Use CloudStick Direct Manager for Filen cloud backup.',\n                'cs-help')\n        );\n\n        backupPanel.append(\n            el('p',\n                'Creating or restoring recovery copies is unavailable here.',\n                'cs-help')\n        );\n\n        storageOptions.append(backupPanel);\n\n\n    }catch{\n        copyState.textContent = 'Inventory unavailable'; storageOptions.replaceChildren(); storageMetrics.textContent =\n            'Storage status unavailable. Choose Refresh storage status to try again.';\n    }finally{\n        clearTimeout(timer);\n        storageBusy = false;\n    }\n}\n\nbutton(storageActions,'Refresh storage status',\n    loadStorageManager,true);\n\nstorageManager.append(el('p',\n    'USB size is chosen during setup. This page cannot resize or erase a drive.', 'cs-help'));\n\n// Default to Files. Other pages do not trigger file refresh requests.\nconst wide = matchMedia('(min-width:851px)');\nsidebar.id = 'main-navigation';\nmenu.setAttribute('aria-controls', sidebar.id);\nfunction syncMenu() {\n    const expanded = wide.matches ? !shell.classList.contains('cs-collapsed') : sidebar.classList.contains('cs-open');\n    menu.setAttribute('aria-expanded', String(expanded));\n}\nmenu.addEventListener('click', syncMenu);\nwide.addEventListener('change', () => { sidebar.classList.remove('cs-open'); syncMenu(); });\nfor (const [name, control] of Object.entries(nav)) {\n    const heading = pages[name].querySelector('h2');\n    heading.tabIndex = -1;\n    control.addEventListener('click', () => {\n        syncMenu();\n        heading.focus({preventScroll:true});\n    });\n}\ndocument.addEventListener('keydown', event => {\n    if (event.key === 'Escape' && sidebar.classList.contains('cs-open')) {\n        sidebar.classList.remove('cs-open');\n        syncMenu();\n        menu.focus();\n    }\n});\nqueueMicrotask(syncMenu);\n\nnavigate('Files');\n})();\n</script>\n"

class DeadlineExpired(Exception):
    """Ordinary cooperative expiry; cleanup must never call checkpoints."""


class RequestBudget:
    def __init__(self):
        self._expires = time.monotonic() + 600

    def remaining(self):
        remaining = self._expires - time.monotonic()
        if remaining <= 0:
            raise DeadlineExpired()
        return remaining


class BoundedHTTPServer(ThreadingMixIn, HTTPServer):
    """Bound workers per port. Never queue an extra accepted connection."""

    def __init__(self, *args, **kwargs):
        self._slots = threading.BoundedSemaphore(3)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            # Carry the budget created at accept into this worker only.
            threading.Thread(target=copy_context().run, daemon=True,
                             args=(self._serve, request, client_address)).start()
        except Exception:
            self._slots.release()
            raise

    def _serve(self, request, client_address):
        try:
            self.process_request_thread(request, client_address)
        finally:
            self._slots.release()


class PublicHTTPServer(BoundedHTTPServer):
    _budget = ContextVar("public_request_budget")

    @property
    def request_budget(self):
        return self._budget.get()

    def get_request(self):
        request, address = super().get_request()
        self._budget.set(RequestBudget())
        return request, address

    def finish_request(self, request, client_address):
        try:
            super().finish_request(request, client_address)
        except DeadlineExpired:
            # Setup may expire before handle_one_request owns dispatch.
            pass


class _DeadlineOutput(io.BufferedIOBase):
    def __init__(self, source, connection, budget):
        self.source, self.connection, self.budget = source, connection, budget

    def writable(self):
        return True

    def write(self, data):
        self.budget.remaining()
        view = memoryview(data)
        for offset in range(0, len(view), 65536):
            self.connection.settimeout(min(15, self.budget.remaining()))
            self.source.write(view[offset:offset + 65536])
            self.budget.remaining()
        return len(view)

    def flush(self):
        if not self.closed:
            self.source.flush()

    def close(self):
        if not self.closed:
            try:
                super().close()
            finally:
                self.source.close()


class _DeadlineInput(io.RawIOBase):
    """Own one unbuffered socket stream; bound every refill, not every line."""
    def __init__(self, source, connection, budget=None):
        super().__init__()
        self.source = source
        self.connection = connection
        self.deadline = None
        self.previous_timeout = None
        self.budget = budget

    def readable(self):
        return True

    def arm(self):
        self.previous_timeout = self.connection.gettimeout()
        self.deadline = time.monotonic() + 15

    def disarm(self):
        if self.deadline is not None:
            self.deadline = None
            self.connection.settimeout(self.previous_timeout)

    def readinto(self, buffer):
        total = self.budget.remaining() if self.budget else 15
        if self.deadline is not None:
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Input deadline expired")
            idle = self.previous_timeout
            self.connection.settimeout(min(idle or 15, remaining, total))
        elif self.budget:
            self.connection.settimeout(min(15, total))
        count = self.source.readinto(buffer)
        if self.budget:
            self.budget.remaining()
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise TimeoutError("Input deadline expired")
        return count

    def close(self):
        if not self.closed:
            try:
                self.disarm()
            finally:
                try:
                    self.source.close()
                finally:
                    super().close()


def download_metadata(info):
    # Descriptor observations only: atime and wall-clock age are not write signals.
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_uid, info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


DOWNLOAD_RETRY = "Files are being updated - please retry shortly"


USB_UNAVAILABLE = b'<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<meta name="referrer" content="no-referrer">\n<title>Drive unavailable \xc2\xb7 CloudStick Direct</title>\n<style>\n*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#142942;font:1rem/1.55 system-ui,sans-serif}main{width:min(36rem,92%);margin:10vh auto}header{display:flex;align-items:center;gap:.65rem;font-weight:700;margin:0 0 1.4rem .3rem}header svg{background:#164b69;border-radius:10px;padding:7px;color:white}article{background:white;padding:clamp(1.25rem,5vw,2.5rem);border:1px solid #dae4eb;border-radius:18px;box-shadow:0 14px 40px #1632530a}h1{font-size:clamp(1.55rem,5vw,2rem);line-height:1.2;letter-spacing:-.035em;margin:1.1rem 0 .65rem}p{margin:0 0 1.2rem;color:#40566d}span{display:inline-block;background:#fff2d2;color:#754300;border-radius:6px;padding:.26rem .65rem;font-size:.9rem;font-weight:650}a{display:inline-block;text-decoration:none;padding:.75rem 1.35rem;background:#086459;color:#fff;border-radius:9px;font-weight:650}a:hover{background:#064c45}a:focus-visible,summary:focus-visible{outline:3px solid #216ec3;outline-offset:4px}details{border-top:1px solid #d9e4eb;margin-top:1.6rem;padding-top:1.2rem}summary{cursor:pointer;font-weight:600}details p{margin:.75rem 0 0}\n@media(max-width:480px){main{margin:6vh auto}a{width:100%;text-align:center}}\n</style>\n<main>\n<header><svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M6 18a5 5 0 0 1-.3-10 7 7 0 0 1 13 2A4 4 0 0 1 18 18Z"/></svg>CloudStick Direct</header>\n<article>\n<span>USB drive unavailable</span>\n<h1>Files can\xe2\x80\x99t be shown yet</h1>\n<p>CloudStick answered, but it couldn\xe2\x80\x99t read the drive. Wait a few seconds, then try again.</p>\n<a href="">Try again</a>\n<details><summary>Still waiting?</summary>\n<p>If a computer is saving files, let it finish. Always eject the drive safely before disconnecting the USB data cable. Keep the Pi powered on.</p>\n<p>If this continues, ask the device owner to open Diagnostics in CloudStick Manager and check the USB drive.</p></details>\n</article></main></html>\n'

class Handler(BaseHTTPRequestHandler):
    def _listing_names(self, fd):
        if not getattr(self, "_budget", None):
            return sorted(os.listdir(fd), key=str.lower)
        names = []
        self._check()
        with os.scandir(fd) as entries:
            self._check()
            for entry in entries:
                self._check()
                if len(names) == 2000:
                    raise ValueError("Listing entry limit exceeded")
                names.append(entry.name)
        self._check()
        names.sort(key=str.lower)
        self._check()
        return names

    def _search(self, fd, action, needle):
        found = []
        count = 0
        limited = False
        deadline = time.monotonic() + 2

        def walk(parent, prefix, depth):
            nonlocal count, limited
            self._check()
            with os.scandir(parent) as entries:
                self._check()
                for entry in entries:
                    self._check()
                    count += 1
                    if count > 2000 or time.monotonic() >= deadline:
                        limited = True
                        return
                    if entry.name.startswith("."):
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                        self._check()
                        rel = "/".join(prefix + [entry.name])
                        if stat.S_ISDIR(info.st_mode):
                            if depth >= 8:
                                limited = True
                                continue
                            child = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY |
                                            os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
                            try:
                                self._check()
                                walk(child, prefix + [entry.name], depth + 1)
                            finally:
                                os.close(child)
                            if limited and (count > 2000 or time.monotonic() >= deadline):
                                return
                        elif stat.S_ISREG(info.st_mode) and (action != "search" or needle in rel.lower()):
                            found.append({"name": rel, "url": "/" + quote(rel), "date": info.st_mtime})
                    except OSError:
                        continue
        walk(fd, [], 0)
        self._check()
        found.sort(key=lambda row: row["date"], reverse=True)
        self._check()
        return {"files": found[:50], "limited": limited or len(found) > 50}

    def _check(self):
        budget = getattr(self, "_budget", None)
        return budget.remaining() if budget else float("inf")

    def _sleep(self, seconds):
        time.sleep(min(seconds, self._check()))
        self._check()

    def _read_file(self, source, size):
        self._check()
        result = source.read(size)
        self._check()
        return result

    def _text(self, path, limit=65536):
        if not getattr(self, "_budget", None):
            return Path(path).read_text()
        self._check()
        with open(path, "rb") as source:
            self._check()
            data = source.read(limit + 1)
            self._check()
        if len(data) > limit:
            raise ValueError("Status exceeds processing limit")
        result = data.decode("utf-8")
        self._check()
        return result

    def _command(self, args, timeout, limit):
        if not getattr(self, "_budget", None):
            return subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        self._check()
        with tempfile.TemporaryFile() as output:
            self._check()
            with subprocess.Popen(args, stdout=output, stderr=subprocess.DEVNULL) as child:
                try:
                    child.wait(timeout=min(timeout, self._check()))
                    self._check()
                finally:
                    if child.poll() is None:
                        child.kill()
                    child.wait()
            output.seek(0)
            self._check()
            data = output.read(limit + 1)
            self._check()
            if len(data) > limit:
                raise ValueError("Command output exceeds processing limit")
            result = subprocess.CompletedProcess(args, child.returncode, data.decode("utf-8"))
            self._check()
            return result

    def setup(self):
        self.request.settimeout(15)
        super().setup()

    def log_message(self, *args):
        pass


    def _read_bulk_body(self, size):
        return self.rfile.read(size)

    # V4.5: bounded, staged ZIP export. No writes to the USB image.
    _export = threading.Lock()

    def bulk_download(self):
        # Keep one staging allocation across both ports. Capacity checks must
        # not race and reserve the same free space for simultaneous archives.
        if not self._export.acquire(blocking=False):
            self.send_error(503, "Another export is in progress. Try again shortly.")
            return
        try:
            self._bulk_download()
        finally:
            self._export.release()

    def _bulk_download(self):
        from contextlib import contextmanager
        MAX_BYTES = 128 * 1024 * 1024
        MAX_ITEMS = 500
        deadline = time.monotonic() + 45
        count = total = scanned = 0
        names = set()
        sent = False

        class Rejected(Exception):
            pass

        class Changed(Rejected):
            pass

        def check_time():
            self._check()
            if time.monotonic() > deadline:
                raise Rejected("Archive preparation timed out; select fewer files.")

        def valid(part):
            return (bool(part) and not part.startswith(".") and
                    not any(c in part for c in ("/", "\\", ":")) and
                    not any(ord(c) < 32 or ord(c) == 127 for c in part) and
                    not part.endswith((" ", ".")))

        @contextmanager
        def opened(name, parent=None, directory=False):
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            if directory:
                flags |= os.O_DIRECTORY
            handle = os.open(name, flags, dir_fd=parent)
            try:
                check_time()
                yield handle
            finally:
                os.close(handle)

        def add(archive, handle, parts):
            nonlocal count, total, scanned
            check_time()
            scanned += 1
            if scanned > 2000 or len(parts) > 12:
                raise Rejected("Folder traversal limit exceeded.")
            name = "/".join(parts)
            info = os.fstat(handle)
            check_time()
            if name in names:
                return
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise Rejected("Unsupported file type.")
            names.add(name)
            count += 1
            if count > MAX_ITEMS:
                raise Rejected("Archive exceeds 500 entries; select fewer files.")
            if stat.S_ISDIR(info.st_mode):
                archive.writestr(name + "/", b"")
                check_time()
                with os.scandir(handle) as entries:
                    for entry in entries:
                        check_time()
                        if entry.name.startswith("."):
                            scanned += 1
                            if scanned > 2000:
                                raise Rejected("Folder traversal limit exceeded.")
                            continue
                        if not valid(entry.name):
                            raise Rejected("Unsupported filename in selected folder.")
                        with opened(entry.name, handle) as child:
                            add(archive, child, parts + [entry.name])
                return
            total += info.st_size
            if total > MAX_BYTES:
                raise Rejected("Archive exceeds 128 MiB; select fewer files.")
            remaining = info.st_size
            with os.fdopen(os.dup(handle), "rb") as source, archive.open(name, "w") as dest:
                while remaining:
                    check_time()
                    chunk = self._read_file(source, min(65536, remaining))
                    check_time()
                    if not chunk:
                        raise Changed(DOWNLOAD_RETRY)
                    dest.write(chunk)
                    check_time()
                    remaining -= len(chunk)
                if self._read_file(source, 1):
                    raise Changed(DOWNLOAD_RETRY)
                check_time()
            end = os.fstat(handle)
            if (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (end.st_size, end.st_mtime_ns, end.st_ctime_ns):
                raise Changed(DOWNLOAD_RETRY)

        def walk_selected(archive, parent, parts, prefix=()):
            check_time()
            with opened(parts[0], parent, directory=len(parts)>1) as handle:
                current = prefix + (parts[0],)
                if len(parts)>1:
                    walk_selected(archive, handle, parts[1:], current)
                else:
                    add(archive, handle, list(current))

        local_export = self.server.server_port == 8092
        export_origin_ok = (
            self.headers.get("Host") == "127.0.0.1:8092"
            and self.headers.get("Origin") == "http://127.0.0.1:8092"
        ) if local_export else (
            self.server.server_port == 8091
            and self.headers.get("Origin") == "https://cloudstick.invalid"
        )
        if (not export_origin_ok or
                self.headers.get("Content-Type", "").split(";", 1)[0] != "application/x-www-form-urlencoded"):
            self.send_error(403, "Invalid export origin or content type")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 65536:
                raise Rejected("Invalid selection size.")
            body = self._read_bulk_body(size)
            if len(body) != size:
                raise Rejected("Incomplete selection.")
            query = parse_qs(body.decode("utf-8"), strict_parsing=True, max_num_fields=100, errors="strict")
            if set(query) != {"path"} or not 1 <= len(query["path"]) <= 100:
                raise Rejected("Select between 1 and 100 items.")
            paths = []
            for path in query["path"]:
                parts = path.split("/")[1:]
                if not path.startswith("/") or len(parts)>12 or not all(valid(p) for p in parts):
                    raise Rejected("Invalid file selection.")
                paths.append(tuple(parts))
            # Parent first; avoid duplicate paths or nested duplicate selections.
            paths = sorted(set(paths), key=lambda p:(len(p), p))
            roots = []
            for path in paths:
                if not any(path[:len(parent)] == parent for parent in roots):
                    roots.append(path)
            # Stage on the Pi system disk, not the USB filesystem or RAM.
            if shutil.disk_usage("/var/tmp").free < MAX_BYTES + 32*1024*1024:
                raise Rejected("Insufficient temporary disk space.")
            with tempfile.TemporaryFile(dir="/var/tmp") as staged:
                with opened(MOUNT, directory=True) as root:
                    if os.fstat(root).st_dev == os.stat("/mnt").st_dev:
                        raise Rejected("USB temporarily unavailable.")
                    with opened(SHARED_FOLDER, root, directory=True) as shared:
                        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_STORED) as archive:
                            for path in roots:
                                walk_selected(archive, shared, path)
                            check_time()
                check_time()
                length = staged.tell()
                staged.seek(0)
                # Validate ZIP structure and entry CRC before sending any response.
                with zipfile.ZipFile(staged, "r") as archive:
                    check_time()
                    for entry in archive.infolist():
                        check_time()
                        with archive.open(entry) as data:
                            while True:
                                check_time()
                                chunk = data.read(65536)
                                check_time()
                                if not chunk:
                                    break
                staged.seek(0)
                check_time()
                # Header emission can fail after a partial response reaches the client.
                sent = True
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", 'attachment; filename="CloudStick-QA.zip"')
                self.send_header("Content-Length", str(length))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                send_deadline = time.monotonic() + 180
                while True:
                    self._check()
                    if time.monotonic() > send_deadline:
                        self.close_connection = True
                        return
                    chunk = staged.read(65536)
                    self._check()
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except Rejected as exc:
            if not sent:
                self.send_error(503 if isinstance(exc, Changed) else 409, str(exc))
        except (OSError, ValueError, UnicodeError, zipfile.BadZipFile, RuntimeError):
            if not sent:
                self.send_error(503, "Export unavailable. Retry after saving finishes.")
            else:
                self.close_connection = True

    # CLOUDSTICK_UNIFIED_V42
    def do_POST(self):
        import json
        import socket

        if self.path == "/api/bulk-download":
            self.bulk_download()
            return

        if self.path != "/api/maintenance":
            self.send_error(404)
            return

        if (
            self.headers.get("Origin") not in
            ("https://cloudstick.invalid",)
            or self.headers.get("X-CloudStick-Repair") != "1"
            or self.headers.get("Content-Type") != "application/json"
        ):
            self.send_error(403)
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))

            if not 0 < size <= 2048:
                raise ValueError()

            data = json.loads(self.rfile.read(size))

            if not isinstance(data, dict):
                raise ValueError()

            with socket.socket(
                socket.AF_UNIX, socket.SOCK_STREAM
            ) as conn:
                conn.settimeout(5)
                conn.connect("/run/cloudstick-maintenance.sock")
                conn.sendall(json.dumps(data).encode() + b"\n")

                with conn.makefile("rb") as source:
                    answer = json.loads(source.readline(4096))

            code = answer["code"]
            result = answer["result"]
            if code == 200 and data.get("action") == "support" and result.get("authorized") is True:
                result = cs_support_report(data.get("period", "24h"))

        except (OSError, ValueError, TypeError, KeyError):
            code = 503
            result = {"message": "Maintenance temporarily unavailable"}

        body = json.dumps(result).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            with ExitStack() as stack:
                def opened(path, flags, parent=None):
                    self._check()
                    fd = os.open(path, flags | os.O_NOFOLLOW,
                                 dir_fd=parent)
                    stack.callback(os.close, fd)
                    self._check()
                    return fd

                parsed = urlsplit(self.path)
                parts = [p for p in unquote(parsed.path).split("/") if p]
                self._check()
                if getattr(self, "_budget", None) and len(parts) > 128:
                    self.send_error(414, "Path component limit exceeded")
                    return

                # CLOUDSTICK_V4
                from urllib.parse import parse_qs
                import json
                import time

                query = parse_qs(parsed.query)
                action = query.get("cs4", [""])[0]


                # CLOUDSTICK_V41
                if not parts and action == "diagnostics":
                    import subprocess
                    import urllib.request

                    def run(*args):
                        try:
                            r = self._command(args, 3, 65536)
                            return r.returncode, r.stdout.strip()
                        except (OSError, ValueError, subprocess.TimeoutExpired):
                            return -1, ""

                    results = []

                    units = {
                        "USB gadget": "cloudstick-gadget.service",
                        "Website": "cloudstick-direct-ui.service",

                        "USB refresh timer": "cloudstick-direct-refresh.timer",
                        "Tailscale": "tailscaled.service",
                        "Wi-Fi manager": "NetworkManager.service",
                        "SSH": "ssh.service"
                    }

                    for name, unit in units.items():
                        code, status = run(
                            "systemctl", "is-active", unit
                        )
                        results.append({
                            "name": name,
                            "status": status or "Unknown",
                            "ok": code == 0
                        })

                    code, output = run(
                        "journalctl", "-b",
                        "-u", "cloudstick-direct-refresh.service",
                        "-g", "USB refreshed successfully",
                        "-n", "1", "-o", "short-unix",
                        "--no-pager"
                    )

                    age = None
                    try:
                        if code == 0:
                            age = max(0, int(
                                time.time() -
                                float(output.split()[0])
                            ))
                    except (ValueError, IndexError):
                        pass

                    results.append({
                        "name": "Last USB refresh",
                        "status": (
                            str(age) + " seconds ago"
                            if age is not None
                            else "Not verified"
                        ),
                        "ok": age is not None and age < 60
                    })


                    # Tailscale Funnel diagnostics
                    code, status = run(
                        "systemctl", "is-active",
                        "tailscaled.service"
                    )

                    results.append({
                        "name": "Tailscale agent",
                        "status": status or "Unavailable",
                        "ok": code == 0 and status == "active"
                    })

                    rc, config = run(
                        "tailscale", "funnel", "status"
                    )

                    address = "https://cloudstick.invalid"
                    private_mode = address == ("https://" + "cloudstick.invalid")
                    configured = not private_mode and rc == 0 and address in config and "Funnel on" in config
                    sharing_off = private_mode and rc == 0 and config.strip() in ("", "No serve config")
                    results.append({
                        "name": "Funnel endpoint",
                        "status": ("Public sharing is off" if sharing_off else
                                   "Configured" if configured else
                                   "Check public sharing settings"),
                        "ok": None if sharing_off else configured,
                        "skipped": sharing_off
                    })

                    # CLOUDSTICK_V50_DIAGNOSTICS
                    def check(name, ok, detail):
                        results.append({
                            "name": name,
                            "ok": bool(ok),
                            "status": str(detail)
                        })

                    for label, unit in (
                        ("Guardian timer", "cloudstick-guardian.timer"),
                        ("Clock timer", "cloudstick-clock.timer"),
                    ):
                        rc, value = run(
                            "systemctl", "is-active", unit
                        )
                        check(label, value == "active", value)

                    rc, value = run(
                        "nmcli", "-g", "GENERAL.CONNECTION",
                        "device", "show", "wlan0"
                    )
                    check(
                        "Wi-Fi connection",
                        rc == 0 and value not in ("", "--"),
                        value or "Disconnected"
                    )

                    rc, value = run(
                        "curl", "-s", "-o", "/dev/null",
                        "-w", "%{http_code}", "--max-time", "2",
                        "https://www.google.com/generate_204"
                    )
                    check("Internet", rc == 0 and value == "204",
                          "HTTP " + (value or "Unavailable"))

                    try:
                        d = json.loads(self._text(
                            "/var/lib/cloudstick-guardian/clock.json"
                        ))
                        self._check()
                        age = time.time() - float(d["checked_at"])

                        if d.get("status") == "ntp-synchronized":
                            ntp_rc, ntp_value = run(
                                "timedatectl", "show",
                                "-p", "NTPSynchronized", "--value"
                            )
                            if ntp_rc == 0 and ntp_value == "yes":
                                d = {
                                    "status": "https-checked",
                                    "checked_at": time.time(),
                                    "offset_before_seconds": 0,
                                    "offset_after_seconds": 0,
                                    "sources": 2,
                                    "_ntp_verified": True
                                }
                                age = 0

                        offset = abs(float(
                            d.get(
                                "offset_after_seconds",
                                float("inf") if d.get("corrected")
                                else d["offset_before_seconds"]
                            )
                        ))
                        valid = (
                            d["status"] == "https-checked"
                            and 0 <= age <= 1200
                            and offset <= 5
                            and int(d["sources"]) >= 2
                        )
                        check(
                            "HTTPS clock", valid,
                            ("NTP synchronized" if d.get("_ntp_verified")
                             else f"Offset {offset:.3f}s; age {age:.0f}s")
                        )
                    except DeadlineExpired:
                        raise
                    except Exception:
                        check("HTTPS clock", False, "Not verified")

                    rc, value = run(
                        "systemctl", "show",
                        "cloudstick-guardian.service",
                        "-p", "Environment", "--value"
                    )
                    enabled = (
                        rc == 0
                        and "GUARDIAN_RECOVERY=1" in value.split()
                    )
                    check(
                        "Automatic recovery", enabled,
                        "Enabled" if enabled else "Not verified"
                    )

                    rc, value = run(
                        "curl", "-s", "-o", "/dev/null",
                        "-w", "%{http_code}", "--max-time", "2",
                        "http://127.0.0.1:" +
                        ("8092" if self.server.server_port == 8091
                         else "8091") + "/"
                    )
                    expected = (
                        "200" if self.server.server_port == 8091
                        else "401"
                    )
                    check(
                        "Local website",
                        rc == 0 and value == expected,
                        "Protected - HTTP 401" if value == "401"
                        else "HTTP " + (value or "Unavailable")
                    )

                    # CLOUDSTICK_PUBLIC_PROBE_V2
                    if private_mode:
                        results.append({"name": "Public website", "ok": None, "skipped": True,
                                        "status": "No public address set"})
                    else:
                        try:
                            import time as probe_time

                            probe = json.loads(
                                self._text(
                                    "/var/lib/cloudstick-public-probe/status.json"
                                )
                            )

                            age = probe_time.monotonic() - float(
                                probe["checked_monotonic"]
                            )

                            self._check()
                            boot = self._text(
                                "/proc/sys/kernel/random/boot_id", 4096
                            ).strip()

                            fresh = (
                                probe["boot_id"] == boot
                                and 0 <= age <= 360
                            )

                            if not fresh:
                                check(
                                    "Public website", False,
                                    "Guardian probe outdated"
                                )
                            elif probe["ok"] is True and probe["http_code"] == "401":
                                check(
                                    "Public website", True,
                                    "Protected - HTTP 401 | "
                                    + str(probe["response_ms"])
                                    + " ms | Checked "
                                    + str(int(age)) + "s ago"
                                )
                            else:
                                check(
                                    "Public website", False,
                                    "Last probe unsuccessful - HTTP "
                                    + str(probe["http_code"])
                                )

                        except (OSError, ValueError, KeyError, TypeError):
                            check(
                                "Public website", False,
                                "Guardian probe unavailable"
                            )

                    data = json.dumps(results).encode()
                    self.send_response(200)
                    self.send_header(
                        "Content-Type", "application/json"
                    )
                    self.send_header("Cache-Control", "no-store")
                    self.send_header(
                        "Content-Length", str(len(data))
                    )
                    self.end_headers()
                    self.wfile.write(data)
                    return

                # Only root diagnostics bypasses the USB filesystem gate.
                flags = os.O_RDONLY | os.O_DIRECTORY
                # CLOUDSTICK_MOUNT_RETRY_V1
                import time as mount_time

                root = None
                deadline = mount_time.monotonic() + 2.0

                while True:
                    self._check()
                    candidate = None

                    try:
                        candidate = os.open(
                            MOUNT, flags | os.O_NOFOLLOW
                        )
                        # candidate is owned by the finally block before checking.
                        self._check()
                        if os.fstat(candidate).st_dev != os.stat("/mnt").st_dev:
                            root = candidate
                            stack.callback(os.close, root)
                            candidate = None
                            break

                    except OSError:
                        pass

                    finally:
                        if candidate is not None:
                            os.close(candidate)

                    if mount_time.monotonic() >= deadline:
                        break

                    self._sleep(0.1)

                if root is None:
                    if not action and "download" not in query:
                        self._check()
                        self.send_response(503)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.send_header("Content-Length", str(len(USB_UNAVAILABLE)))
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.end_headers()
                        self.wfile.write(USB_UNAVAILABLE)
                        return
                    self.send_error(
                        503, "USB temporarily unavailable. Please retry."
                    )
                    return

                if any(p.startswith(".") for p in parts):
                    self.send_error(403)
                    return

                fd = opened(SHARED_FOLDER, flags, root)

                if not parts and action == "storage-manager":
                    import subprocess
                    import json
                    import traceback

                    try:
                        result = self._command(
                            [
                                "/usr/bin/python3", "-I",
                                "/opt/cloudstick-guardian/storage_manager.py"
                            ],
                            90, 1024 * 1024
                        )

                        if result.returncode != 0:
                            raise RuntimeError("Storage audit unavailable")

                        status = json.loads(result.stdout)
                        self._check()
                        data = json.dumps(status).encode()
                        self._check()
                        response_code = 200

                    except DeadlineExpired:
                        raise
                    except Exception:
                        if not getattr(self, "_budget", None):
                            traceback.print_exc()
                        data = json.dumps({
                            "error": "Storage status unavailable"
                        }).encode()
                        response_code = 503

                    self.send_response(response_code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if not parts and action in ("health", "search", "recent"):
                    if action == "health":
                        mem = {}
                        for line in self._text("/proc/meminfo").splitlines():
                            self._check()
                            key, value = line.split(":", 1)
                            mem[key] = int(value.split()[0])

                        try:
                            temp = int(self._text("/sys/class/thermal/thermal_zone0/temp", 4096)) / 1000
                        except OSError:
                            temp = None

                        signal = None
                        try:
                            for line in self._text("/proc/net/wireless").splitlines():
                                self._check()
                                if "wlan0:" in line:
                                    signal = float(line.split()[3])
                        except OSError:
                            pass

                        fs = os.fstatvfs(fd)
                        result = {
                            "usb_free": fs.f_bavail * fs.f_frsize,
                            "usb_total": fs.f_blocks * fs.f_frsize,
                            "ram": round(mem["MemAvailable"]/1024),
                            "total": round(mem["MemTotal"]/1024),
                            "swap": round((mem["SwapTotal"]-mem["SwapFree"])/1024),
                            "temperature": temp,
                            "wifi": signal,
                            "uptime": int(float(self._text("/proc/uptime", 4096).split()[0]))
                        }
                    else:
                        needle = query.get("q", [""])[0].lower()[:150]
                        if getattr(self, "_budget", None):
                            result = self._search(fd, action, needle)
                        else:
                            found = []
                            count = 0
                            limited = False
                            deadline = time.monotonic() + 2

                            for folder, dirs, files, dfd in os.fwalk(".", dir_fd=fd, follow_symlinks=False):
                                dirs[:] = [d for d in dirs if not d.startswith(".")]
                                if folder.count("/") >= 8:
                                    dirs[:] = []
                                    limited = True

                                count += 1
                                for name in files:
                                    count += 1
                                    if count > 2000 or time.monotonic() > deadline:
                                        limited = True
                                        break
                                    if name.startswith("."):
                                        continue

                                    rel = os.path.normpath(os.path.join(folder, name))
                                    if action == "search" and needle not in rel.lower():
                                        continue

                                    try:
                                        st = os.stat(name, dir_fd=dfd, follow_symlinks=False)
                                    except OSError:
                                        continue

                                    if stat.S_ISREG(st.st_mode):
                                        found.append({
                                            "name": rel,
                                            "url": "/" + quote(rel),
                                            "date": st.st_mtime
                                        })

                                if count > 2000 or time.monotonic() > deadline:
                                    limited = True
                                    break

                            found.sort(key=lambda x: x["date"], reverse=True)
                            result = {"files": found[:50], "limited": limited or len(found) > 50}

                    data = json.dumps(result).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return


                for i, part in enumerate(parts):
                    mode = flags if i < len(parts)-1 else os.O_RDONLY | os.O_NONBLOCK
                    fd = opened(part, mode, fd)

                info = os.fstat(fd)

                if stat.S_ISDIR(info.st_mode):
                    rows = []
                    html_bytes = len(STYLE.encode()) + len(SCRIPT.encode()) + 16384
                    crumbs = ['<a href="/">Home</a>']
                    for i, part in enumerate(parts):
                        self._check()
                        link = "/" + quote("/".join(parts[:i+1]))
                        crumb = f'<a href="{link}">{html.escape(part)}</a>'
                        crumbs.append(crumb)
                        html_bytes += len(crumb.encode("utf-8")) + 3
                        if getattr(self, "_budget", None) and html_bytes > 8 * 1024 * 1024:
                            raise ValueError("HTML limit exceeded")
                    for name in self._listing_names(fd):
                        self._check()
                        if name.startswith("."):
                            continue
                        try:
                            item = os.stat(name, dir_fd=fd, follow_symlinks=False)
                        except OSError:
                            continue
                        folder = stat.S_ISDIR(item.st_mode)
                        if not folder and not stat.S_ISREG(item.st_mode):
                            continue
                        url = "/" + quote("/".join(parts+[name]))
                        title = html.escape(name)
                        icon = "📁" if folder else "📄"
                        detail = "Folder" if folder else f"{item.st_size/1024:.1f} KB"
                        date = datetime.fromtimestamp(item.st_mtime).strftime("%Y-%m-%d %H:%M")
                        download = "" if folder else f'<a class="btn" title="Download" href="{url}?download=1">↓</a>'
                        rows.append(
                            f'<div class="item" data-name="{html.escape(name, quote=True)}" '
                            f'data-size="{item.st_size}" data-date="{item.st_mtime}" '
                            f'data-folder="{int(folder)}" data-url="{url}">'
                            f'<input class="bulk-check" type="checkbox" aria-label="Select {html.escape(name, quote=True)}" style="width:auto;flex:0 0 auto;min-width:0">'
                            f'<span class="ico">{icon}</span>'
                            f'<div class="info"><a href="{url}">{title}</a>'
                            f'<br><small>{detail} · {date}</small></div>'
                            f'<button class="star" title="Favorite">☆</button>{download}</div>'
                        )

                        if getattr(self, "_budget", None):
                            html_bytes += len(rows[-1].encode("utf-8"))
                            if html_bytes > 8 * 1024 * 1024:
                                raise ValueError("HTML limit exceeded")
                        self._check()

                    fs = os.fstatvfs(root)
                    total = fs.f_blocks * fs.f_frsize
                    free = fs.f_bavail * fs.f_frsize
                    used = total - fs.f_bfree * fs.f_frsize
                    pct = min(100, max(0, round(used*100/max(total,1))))

                    body = (
                        "<!doctype html><html lang=en><head>"
                        '<meta name="viewport" content="width=device-width,initial-scale=1">'
                        "<title>CloudStick Direct</title>"
                        f"<style>{STYLE}</style></head><body>"
                        '<header><div class="brand"><div class="logo">☁</div>'
                        '<div style="flex:1"><h1>CloudStick</h1>'
                        '<div class="subtitle">DEVICE MANAGER • V8.2</div></div>'
                        '<button id="theme">◐</button></div></header>'
                        '<main><div class="panel"><h2>My storage</h2>'
                        '<p class="muted">Your original USB files, wherever you are.</p>'
                        '<div class="stats">'
                        f'<div><small>Used storage</small><div class="metric">{used/1073741824:.2f} GiB</div></div>'
                        f'<div><small>Available</small><div class="metric">{free/1073741824:.2f} GiB</div></div></div>'
                        f'<div class="track"><div class="fill" style="width:{pct}%"></div></div>'
                        f'<small>{pct}% used · {total/1073741824:.2f} GiB total · Read-only</small></div>'
                        '<div class="panel"><div class="crumbs">' + ' / '.join(crumbs) + '</div>'
                        '<div class="toolbar">'
                        '<input id="search" placeholder="Search this folder...">'
                        '<select id="sort"><option value="name">Name</option>'
                        '<option value="date">Newest first</option>'
                        '<option value="size">Largest first</option></select>'
                        '<button id="layout">Grid / List</button>'
                        '<button id="favorites">☆ Favorites</button>'
                        '<button id="refresh">↻ Refresh</button></div>'
                        '<div class="toolbar"><label><input id="bulk-all" type="checkbox" style="width:auto;min-width:0"> Select all visible</label>'
                        '<button id="bulk-clear">Clear selection</button><button id="bulk-download" disabled>↓ Download ZIP</button></div>'
                        '<small id="bulk-count" aria-live="polite">0 selected</small><br>'
                        '<small>ZIP limit: 128 MiB / 500 entries. Export only after files finish saving.</small><br>'
                        '<small id="status">Original USB files</small></div>'
                        '<div class="panel" id="files">' + ''.join(rows) + '</div>'
                        '<footer>CloudStick Direct · Read-only USB access</footer></main>'
                        + SCRIPT + '</body></html>'
                    ).encode("utf-8")

                    self._check()
                    if getattr(self, "_budget", None) and len(body) > 8 * 1024 * 1024:
                        raise ValueError("HTML limit exceeded")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(body)

                elif stat.S_ISREG(info.st_mode):
                    pdf = parts[-1].lower().endswith(".pdf")
                    disposition = "inline" if pdf and parsed.query != "download=1" else "attachment"
                    source_fd = os.dup(fd)
                    try:
                        source = os.fdopen(source_fd, "rb")
                    except (OSError, ValueError):
                        os.close(source_fd)
                        raise
                    headers_started = False
                    try:
                        with source:
                            baseline = download_metadata(info)
                            # One request-local sample; no claim of host completion.
                            self._sleep(0.1)
                            if download_metadata(os.fstat(fd)) != baseline:
                                raise OSError("Observed source change")
                            remaining = info.st_size
                            chunk = self._read_file(source, min(65536, remaining)) if remaining else b""
                            if remaining and not chunk:
                                raise OSError("Source ended early")
                            if download_metadata(os.fstat(fd)) != baseline:
                                raise OSError("Observed source change")
                            # Validate the last advertised chunk before committing it.
                            if len(chunk) == remaining:
                                if self._read_file(source, 1) or download_metadata(os.fstat(fd)) != baseline:
                                    raise OSError("Observed source change")
                            headers_started = True
                            self.send_response(200)
                            self.send_header("Content-Type", "application/pdf" if pdf else "application/octet-stream")
                            self.send_header("Content-Length", str(info.st_size))
                            self.send_header("Content-Disposition", disposition + "; filename*=UTF-8''" + quote(parts[-1], safe=""))
                            self.send_header("Cache-Control", "no-store")
                            self.send_header("X-Content-Type-Options", "nosniff")
                            self.end_headers()
                            while remaining:
                                self._check()
                                self.wfile.write(chunk)
                                remaining -= len(chunk)
                                if not remaining:
                                    break
                                chunk = self._read_file(source, min(65536, remaining))
                                self._check()
                                if not chunk or download_metadata(os.fstat(fd)) != baseline:
                                    raise OSError("Observed source change or early EOF")
                                if len(chunk) == remaining:
                                    if self._read_file(source, 1) or download_metadata(os.fstat(fd)) != baseline:
                                        raise OSError("Observed source change")
                    except (OSError, ValueError):
                        if headers_started:
                            self.close_connection = True
                        else:
                            self.send_error(503, DOWNLOAD_RETRY)
                        return
                else:
                    self.send_error(403)

        except (BrokenPipeError, ConnectionResetError):
            pass
        except (OSError, ValueError):
            self.send_error(503, "File unavailable. Please refresh.")


# CLOUDSTICK_V70_SUPPORT
def cs_support_report(period):
    import subprocess
    import json
    from datetime import datetime, timezone

    ranges = {
        "1h": "1 hour ago",
        "24h": "24 hours ago",
        "7d": "7 days ago"
    }

    if period not in (*ranges, "boot"):
        period = "24h"

    units = [
        ("Guardian", "cloudstick-guardian.service", False),
        ("Clock", "cloudstick-clock.service", False),
        ("Website", "cloudstick-direct-ui.service", False),
        ("Maintenance", "cloudstick-maintenance.service", False),
        ("USB gadget", "cloudstick-gadget.service", False),
        ("USB refresh", "cloudstick-direct-refresh.service", False),
        ("Network", "NetworkManager.service", False),
        ("Tailscale", "tailscaled.service", False)
    ]

    patterns = [
        ("Recovery verified:", "Automatic recovery verified"),
        ("Recovery requested:", "Automatic recovery requested"),
        ("TAILSCALE_READY:", "Tailscale agent online"),
        ("FUNNEL_CONFIGURED:", "Funnel configuration verified"),
        ("PUBLIC_AUTH_BUSY:", "Website password check timed out or was busy"),
        ("PUBLIC_AUTH_UNAVAILABLE:", "Website password check unavailable"),
        ("PUBLIC_AUTH_WARNING:", "Unexpected website password response"),
        ("PUBLIC_AUTH_OK:", "Website authentication enabled"),
        ("Local website: healthy", "Local website health check passed"),
        ("Public endpoint reachable:", "Public endpoint reachable"),
        ("Clock: HTTPS verified", "HTTPS clock verified"),
        ("Clock source", "Clock source diagnostic"),


        ("Clock verification stale", "Clock verification stale"),
        ("Clock unverified", "Clock unverified"),
        ("Wi-Fi unavailable", "Wi-Fi unavailable"),
        ("USB refreshed successfully", "USB refresh successful"),
        ("Maintenance result:", "Maintenance operation completed"),
        ("TimeoutError", "Network request timeout"),
        ("URLError", "Network request error"),
        ("Traceback", "Python exception"),
        ("Failed", "Service or operation failed"),
        ("Starting", "Service starting"),
        ("Started", "Service started"),
        ("Finished", "Service completed")
    ]

    result = {
        "product": "CloudStick",
        "version": "7.0",
        "generated": datetime.now(timezone.utc).isoformat(),
        "period": period,
        "privacy": "Classified events only; raw messages excluded",
        "services": []
    }

    for label, unit, user in units:
        cmd = ["/usr/bin/journalctl"]

        if user:
            cmd.append("--user")

        cmd += [
            "-u", unit, "-n", "100",
            "-o", "json", "--no-pager"
        ]

        if period == "boot":
            cmd.append("-b")
        else:
            cmd += ["--since", ranges[period]]

        entry = {
            "component": label,
            "events": [],
            "unclassified": 0
        }

        try:
            proc = subprocess.run(
                cmd, capture_output=True,
                text=True, timeout=3
            )

            entry["journal_available"] = proc.returncode == 0

            for line in proc.stdout.splitlines():
                try:
                    row = json.loads(line)
                    message = row.get("MESSAGE", "")
                    if not isinstance(message, str):
                        continue

                    category = next(
                        (description for pattern, description in patterns
                         if pattern.lower() in message.lower()),
                        None
                    )

                    if category is None:
                        entry["unclassified"] += 1
                        continue

                    stamp = int(
                        row.get("__REALTIME_TIMESTAMP", 0)
                    ) / 1000000

                    entry["events"].append({
                        "time": datetime.fromtimestamp(
                            stamp, timezone.utc
                        ).isoformat(),
                        "event": category
                    })
                except (ValueError, TypeError, OverflowError, OSError):
                    continue

        except (OSError, subprocess.TimeoutExpired):
            entry["journal_available"] = False

        result["services"].append(entry)

    return result

if __name__ == "__main__":
    class LocalControlHandler(Handler):
        def do_POST(self):
            import json
            import socket

            if self.path == "/api/bulk-download":
                self.bulk_download()
                return

            if (
                self.path != "/api/maintenance"
                or self.headers.get("Host") != "127.0.0.1:8092"
                or self.headers.get("Origin") != "http://127.0.0.1:8092"
                or self.headers.get("X-CloudStick-Repair") != "1"
                or self.headers.get("Content-Type") != "application/json"
            ):
                self.send_error(403)
                return

            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 2048:
                    raise ValueError()

                data = json.loads(self.rfile.read(size))

                if not isinstance(data, dict):
                    raise ValueError()

                with socket.socket(
                    socket.AF_UNIX, socket.SOCK_STREAM
                ) as conn:
                    conn.settimeout(5)
                    conn.connect("/run/cloudstick-maintenance.sock")
                    conn.sendall(json.dumps(data).encode() + b"\n")

                    with conn.makefile("rb") as source:
                        answer = json.loads(source.readline(4096))

                code = answer["code"]
                result = answer["result"]
                if code == 200 and data.get("action") == "support" and result.get("authorized") is True:
                    result = cs_support_report(data.get("period", "24h"))

            except (OSError, ValueError, TypeError, KeyError):
                code = 503
                result = {"message": "Maintenance temporarily unavailable"}

            body = json.dumps(result).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    # CLOUDSTICK_FUNNEL_AUTH_V1
    import runpy

    auth = runpy.run_path(
        "/opt/cloudstick-guardian/web_auth.py"
    )["authorized"]

    class ProtectedPublicHandler(Handler):
        # Build exactly one buffer before any input can be prefetched.
        rbufsize = 0

        def setup(self):
            self._budget = self.server.request_budget
            self._response_started = False
            self._handled = False
            self._check()
            super().setup()
            source = self.rfile
            try:
                self._input = _DeadlineInput(source, self.connection, self._budget)
                self.rfile = io.BufferedReader(self._input)
                self.wfile = _DeadlineOutput(self.wfile, self.connection, self._budget)
                self._check()
            except Exception:
                source.close()
                self.wfile.close()
                raise

        def handle_one_request(self):
            if self._handled:
                self.close_connection = True
                return
            self._handled = True
            self._input.arm()
            try:
                self._check()
                super().handle_one_request()
                self._check()
            except DeadlineExpired:
                pass
            finally:
                self.close_connection = True
                self._input.disarm()

        def parse_request(self):
            try:
                self._check()
                result = super().parse_request()
                self._check()
                return result
            finally:
                self._input.disarm()

        def handle_expect_100(self):
            self._input.disarm()
            return super().handle_expect_100()

        def send_error(self, *args, **kwargs):
            # Parser errors may write a response before parse_request returns.
            if hasattr(self, "_input"):
                self._input.disarm()
            self._check()
            if getattr(self, "_response_started", False):
                self.close_connection = True
                return
            return super().send_error(*args, **kwargs)

        def send_response(self, *args, **kwargs):
            self._check()
            self._response_started = True
            return super().send_response(*args, **kwargs)

        deadline_exception = DeadlineExpired

        def _read_bulk_body(self, size):
            self._input.arm()
            try:
                self._check()
                result = self.rfile.read(size)
                self._check()
                return result
            except OSError:
                self.close_connection = True
                raise
            finally:
                self._input.disarm()

        # The verifier updates shared failure counters and a credential cache.
        # Serialize just verification, never file I/O or an entire download.
        _auth_lock = threading.Lock()

        def _authorized(self):
            with self._auth_lock:
                self._check()
                return auth(self)

        def do_GET(self):
            self._check()
            if not self._authorized():
                return
            self._check()
            super().do_GET()

        def do_POST(self):
            self._check()
            if not self._authorized():
                return
            self._check()

            if self.path != "/api/bulk-download":
                self.send_error(
                    403, "Remote maintenance disabled"
                )
                return

            super().do_POST()

        def do_HEAD(self):
            self._check()
            if not self._authorized():
                return
            self._check()
            self.send_error(405)

    public_server = PublicHTTPServer(
        ("127.0.0.1", 8091), ProtectedPublicHandler
    )

    local_server = BoundedHTTPServer(
        ("127.0.0.1", 8092), LocalControlHandler
    )

    worker = threading.Thread(
        target=local_server.serve_forever,
        daemon=True
    )
    worker.start()

    public_server.serve_forever()
