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
import secrets
import threading
import socket
import re
import unicodedata
from urllib.parse import parse_qs
from datetime import datetime
from contextlib import ExitStack
from urllib.parse import urlsplit, unquote, quote
from http.server import HTTPServer, BaseHTTPRequestHandler

MOUNT = "/mnt/cloudstick_ro"
SHARED_FOLDER = os.environ.get("CLOUDSTICK_SHARED_FOLDER", "qualification")
if not SHARED_FOLDER or SHARED_FOLDER in (".", "..") or any(c in SHARED_FOLDER for c in "/\\\x00"):
    raise ValueError("CLOUDSTICK_SHARED_FOLDER must be one folder name")

STYLE = ':root{color-scheme:light;--bg:#f5f7fb;--panel:#fff;--text:#19253a;--muted:#63738a;--line:#e1e7ef;--blue:#2458d6;--hover:#edf2fa;--active:#e6eeff;--good:#087c52;--warn:#a45b08;--side:#fff;--shadow:0 1px 2px #18243b0a}\nhtml[data-theme=dark]{color-scheme:dark;--bg:#0d1420;--panel:#151f2e;--text:#e5edf8;--muted:#a0aec2;--line:#29384b;--blue:#8aafff;--hover:#202d40;--active:#223b64;--good:#55d6a2;--warn:#f4b45f;--side:#111b29;--shadow:none}\n*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:0.9375rem/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}button,input,select{font:inherit;color:inherit;background:var(--panel);border:1px solid var(--line);border-radius:0.5rem;padding:0.5625rem 0.75rem;min-height:2.375rem}button{cursor:pointer}button:hover:not(:disabled),.btn:hover{background:var(--hover)}button:disabled{opacity:.46;cursor:default}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--blue);outline-offset:2px}a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}[hidden]{display:none!important}h1,h2,h3,p{margin:0}small,.muted{color:var(--muted)}header{position:sticky;top:0;z-index:5;background:var(--panel);border-bottom:1px solid var(--line);padding:0 1.5rem}.brand{height:4rem;display:flex;align-items:center;gap:0.75rem}.brand h1{font-size:1.1875rem;letter-spacing:-.5px}.logo{display:grid;place-items:center;background:#2458d6;color:#fff;width:2.25rem;height:2.25rem;border-radius:0.625rem;font-size:1.4375rem}.subtitle{font-size:0.6875rem;color:var(--muted);letter-spacing:.5px}.cs-header-badge{color:var(--muted);font-size:0.75rem}.cs-menu-toggle{display:none}main{margin:0;padding:0;max-width:none}.cs-shell{display:grid;grid-template-columns:15.5rem minmax(0,1fr);min-height:calc(100vh - 4.0625rem)}.cs-sidebar{position:sticky;top:4.0625rem;height:calc(100vh - 4.0625rem);overflow:auto;background:var(--side);border-right:1px solid var(--line);padding:1.375rem 0.75rem;display:flex;flex-direction:column;gap:0.1875rem}.cs-sidebar button{background:transparent;border:0;display:flex;align-items:center;gap:0.6875rem;text-align:left;padding:0.625rem 0.75rem;color:var(--muted);font-weight:550}.cs-sidebar button.cs-active{background:var(--active);color:var(--blue)}.cs-sidebar svg{width:1.125rem;height:1.125rem;flex:none}.cs-nav-label{font-size:0.625rem;letter-spacing:1.2px;font-weight:700;color:var(--muted);padding:1.0625rem 0.75rem 0.375rem}.cs-side-footer{margin-top:auto;padding:1.125rem 0.75rem 0;color:var(--muted);font-size:0.75rem}.cs-content{min-width:0;padding:1.75rem clamp(1rem,2vw,2rem);width:100%;max-width:none;margin:0;align-self:start}.cs-page>h2{font-size:1.75rem;letter-spacing:-.8px;font-weight:680}.cs-description{color:var(--muted);margin:0.25rem 0 1.5rem}.panel,.cs-card{background:var(--panel);border:1px solid var(--line);border-radius:0.75rem;padding:1.25rem;margin-bottom:1.125rem;box-shadow:var(--shadow)}.cs-card h3,.panel h2{font-size:1rem;font-weight:650;margin-bottom:0.5rem}.toolbar,.cs-actions{display:flex;flex-wrap:wrap;align-items:center;gap:0.5rem;margin:0.75rem 0}.toolbar input:not([type=checkbox]){flex:1;min-width:9.375rem}.cs-primary{background:#2458d6!important;color:white!important;border-color:#2458d6!important}.cs-primary:hover{background:#1d49b8!important}.cs-grid,.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(9.375rem,1fr));gap:0.75rem}.stats>div:not(.track),.cs-stat{padding:0.9375rem;border:1px solid var(--line);border-radius:0.625rem;background:var(--panel)}.metric{font-size:1.4375rem;font-weight:650;margin-top:0.25rem;letter-spacing:-.5px}.track{height:0.5rem;background:var(--line);border-radius:0.5rem;overflow:hidden;margin:0.75rem 0;grid-column:1/-1}.fill{height:100%;background:#4485ff}.crumbs{overflow-wrap:anywhere;font-size:0.8125rem;margin-bottom:0.75rem}.item{display:flex;align-items:center;gap:0.75rem;padding:0.75rem 0.625rem;border-bottom:1px solid var(--line)}.item:last-child{border-bottom:0}.item:hover{background:var(--hover)}.info{flex:1;min-width:0;overflow-wrap:anywhere}.info a{font-weight:550;color:var(--text)}.ico{font-size:1.375rem}.btn{display:inline-flex;align-items:center;justify-content:center;min-height:2.25rem;border:1px solid var(--line);border-radius:0.5rem;padding:0.375rem 0.625rem}.star{color:var(--muted);border:0;background:transparent;font-size:1.25rem;min-width:2.125rem;padding:0.25rem}.star[aria-pressed=true]{color:#d69a29}.gridview{display:grid;grid-template-columns:repeat(auto-fill,minmax(13.125rem,1fr));gap:0.625rem}.gridview .item{border:1px solid var(--line);border-radius:0.625rem;flex-wrap:wrap}.cs-filebar{margin-bottom:0;border-bottom-left-radius:0;border-bottom-right-radius:0;padding:1rem 1.125rem}.cs-filebar .toolbar{margin:0.5rem 0}.cs-filebar #search{min-width:7.5rem}.cs-filebar .cs-selection{border-top:1px solid var(--line);padding-top:0.625rem;margin-bottom:0}.cs-filebar .cs-selection label{display:flex;align-items:center;gap:0.375rem}.cs-filebar .cs-selection #bulk-count{margin-right:auto}.cs-filebar .cs-filemeta{display:flex;gap:0.75rem;flex-wrap:wrap;margin-top:0.75rem;font-size:0.75rem;color:var(--muted)}#files{border-top:0;border-top-left-radius:0;border-top-right-radius:0;padding:0 0.625rem;min-height:5.625rem}.cs-global summary{cursor:pointer;font-weight:600;color:var(--muted)}.cs-global[open] summary{margin-bottom:0.75rem}.cs-status{font-size:0.75rem;color:var(--muted)}.cs-good{color:var(--good)}.cs-warn{color:var(--warn)}.cs-results{margin-top:0.75rem}.cs-result{display:flex;gap:0.625rem;align-items:center;padding:0.6875rem 0;border-bottom:1px solid var(--line)}.cs-result span:first-child{flex:1}.cs-result strong{text-align:right;font-size:0.8125rem;font-weight:600}.cs-summary{margin:0.875rem 0;color:var(--muted)}.cs-logs{max-height:30rem;overflow:auto}.cs-event{display:grid;grid-template-columns:9.6875rem 6.875rem minmax(0,1fr);gap:0.625rem;padding:0.625rem 0;border-bottom:1px solid var(--line);font-size:0.8125rem}.cs-event time{color:var(--muted)}.cs-help{color:var(--muted);font-size:0.8125rem;margin:0.625rem 0}.cs-busy{opacity:.7}#maint-dashboard .toolbar{align-items:center}#repair-result{margin-top:0.75rem;white-space:pre-wrap;overflow-wrap:anywhere}footer{color:var(--muted);font-size:0.75rem;padding:0.75rem 0;text-align:center}input[type=checkbox]{min-height:0;accent-color:#2458d6} @media(max-width:850px){header{padding:0 0.875rem}.cs-menu-toggle{display:inline-block}.cs-shell{grid-template-columns:1fr}.cs-sidebar{display:none;position:fixed;top:4.0625rem;bottom:0;left:0;width:14.875rem;height:auto;z-index:6;box-shadow:0 0.75rem 2.5rem #0004}.cs-sidebar.cs-open{display:flex}.cs-content{padding:1.375rem 0.875rem}.cs-header-badge{display:none}.cs-page>h2{font-size:1.5rem}.cs-event{grid-template-columns:1fr 1fr}.cs-event span:last-child{grid-column:1/-1}.panel,.cs-card{padding:0.9375rem}.cs-filebar .toolbar{gap:0.375rem}.cs-filebar .toolbar input:not([type=checkbox]){flex-basis:100%}.gridview{grid-template-columns:repeat(auto-fill,minmax(9.0625rem,1fr))}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}\n\n/* V8.1 workspace */\n.cs-sidebar button{font-size:0.875rem;min-height:2.75rem}.cs-content{align-self:stretch}.cs-page{min-width:0}.cs-page>h2{font-size:1.875rem}.cs-menu-toggle{display:inline-block}.cs-file-head{display:grid;grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 5.375rem;gap:0.75rem;align-items:center;padding:0.625rem 0.75rem;color:var(--muted);font-size:0.75rem;font-weight:650;border-bottom:1px solid var(--line);background:var(--side)}.cs-file-head span:last-child{text-align:right}#files:not(.gridview) .item:not([hidden]){display:grid;grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 2.125rem 2.5rem;gap:0.75rem;min-height:3.25rem;padding:0.5rem 0.75rem}#files:not(.gridview) .info small,#files:not(.gridview) .info br{display:none}#files .cs-size,#files .cs-date{color:var(--muted);font-size:0.8125rem;white-space:nowrap}#files.gridview .cs-size,#files.gridview .cs-date{display:none}#files.gridview .cs-file-head{display:none}#files:not(.gridview) .info{overflow:hidden}#files:not(.gridview) .info a{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#files:not(.gridview) .bulk-check{margin:0;justify-self:center}.cs-compact #files:not(.gridview) .item{min-height:2.5rem;padding-block:0.1875rem}.cs-compact #files .btn,.cs-compact #files .star{min-height:1.875rem}.cs-compact #files .ico{font-size:1.125rem}\n@media(min-width:851px){.cs-shell.cs-collapsed{grid-template-columns:4rem minmax(0,1fr)}.cs-shell.cs-collapsed .cs-sidebar{padding:1rem 0.5rem}.cs-shell.cs-collapsed .cs-sidebar button{justify-content:center;padding:0.625rem}.cs-shell.cs-collapsed .cs-nav-text,.cs-shell.cs-collapsed .cs-nav-label,.cs-shell.cs-collapsed .cs-side-footer{display:none}}\n@media(max-width:1100px){.cs-file-head{grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 5.25rem 9.0625rem 5.375rem}#files:not(.gridview) .item:not([hidden]){grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 5.25rem 9.0625rem 2.125rem 2.5rem}}\n@media(max-width:850px){.cs-file-head{display:none}#files:not(.gridview) .item:not([hidden]){display:flex;gap:0.5rem;min-height:3.375rem;padding:0.5rem 0.25rem}#files:not(.gridview) .info small,#files:not(.gridview) .info br{display:revert}#files .cs-size,#files .cs-date{display:none}#files:not(.gridview) .info a{white-space:normal}.cs-page>h2{font-size:1.5rem}}\n\n/* V8.2 adaptive typography and viewport-safe layout */\nhtml{font-size:16px}\nhtml[data-cs-scale=auto]{font-size:clamp(16px, calc(13px + .23vw), 24px)}\nhtml[data-cs-scale="100"]{font-size:16px}\nhtml[data-cs-scale="125"]{font-size:20px}\nhtml[data-cs-scale="150"]{font-size:24px}\n.cs-shell{grid-template-columns:clamp(180px,15.5rem,28vw) minmax(0,1fr)}\n.cs-content{padding-inline:clamp(12px,2vw,32px)}\n.cs-file-head{grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 5.375rem}\n#files:not(.gridview) .item:not([hidden]){grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 7.5rem 11.25rem 2.125rem 2.5rem}\n.cs-page input:not([type=checkbox]){max-width:100%;min-width:0}\n.cs-page .toolbar>*,.cs-actions>*{max-width:100%}\n.cs-filemeta{overflow-wrap:anywhere}\n.cs-sidebar button{white-space:normal;overflow-wrap:anywhere}\n.cs-display-options button[aria-pressed=true]{background:var(--active);color:var(--blue);border-color:var(--blue)}\n.cs-shell.cs-collapsed .cs-sidebar button{justify-content:center}\n@media(min-width:851px){.cs-shell.cs-collapsed{grid-template-columns:4rem minmax(0,1fr)}}\n/* Switch to mobile-style rows when scaled table columns cannot fit. */\n@media(max-width:1100px){.cs-file-head{display:none}#files:not(.gridview) .item:not([hidden]){display:flex;gap:.5rem}#files:not(.gridview) .info small,#files:not(.gridview) .info br{display:revert}#files .cs-size,#files .cs-date{display:none}#files:not(.gridview) .info a{white-space:normal}}\n@media(min-width:1101px){html[data-cs-scale="150"] .cs-file-head{grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 4.5rem 8rem 5.375rem}html[data-cs-scale="150"] #files:not(.gridview) .item:not([hidden]){grid-template-columns:1.375rem 1.75rem minmax(0,1fr) 4.5rem 8rem 2.125rem 2.5rem}}\n@media(max-width:850px){.cs-shell{grid-template-columns:minmax(0,1fr)}.cs-sidebar{width:min(85vw,17rem)}.brand{min-width:0}.brand h1{font-size:1.1rem}.subtitle{font-size:.65rem}.cs-content{padding:1rem .75rem}.cs-grid,.stats{grid-template-columns:repeat(auto-fit,minmax(min(100%,9rem),1fr))}.cs-filebar .toolbar input:not([type=checkbox]){flex-basis:100%}.cs-page .cs-event{grid-template-columns:1fr}.cs-event span:last-child{grid-column:auto}}\n'
SCRIPT = "<script>\n'use strict';\n(()=>{\nconst $=id=>document.getElementById(id);\nconst el=(tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x};\nconst button=(parent,label,fn,primary=false)=>{const x=el('button',label,primary?'cs-primary':'');x.type='button';x.onclick=fn;parent.append(x);return x};\nconst get=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}};\nconst put=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch{}};\ndocument.documentElement.dataset.csScale=['auto','100','125','150'].includes(get('cs-display-scale','auto'))?get('cs-display-scale','auto'):'auto';\nconst safeTheme=()=>get('cs-theme',matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')==='dark'?'dark':'light';\nlet theme=safeTheme(), grid=!!get('cs-grid',false), favoriteOnly=false;\nconst saved=get('cs-favorites',[]), favorites=new Set(Array.isArray(saved)?saved:[]), selected=new Set();\nlet active='Files', loading=false,lastRefresh=null,diagBusy=false,lastReport=null,maintenanceToken='',expiry=0,repairBusy=false,supportData=null;\nconst main=document.querySelector('main'), header=document.querySelector('.brand');\nconst storage=[...main.children].find(x=>x.querySelector('h2')?.textContent.trim()==='My storage');\nconst filebar=$('search').closest('.panel'), files=$('files'), originalFooter=main.querySelector('footer');\nconst shell=el('div',null,'cs-shell'), sidebar=el('nav',null,'cs-sidebar'), content=el('div',null,'cs-content');\nsidebar.setAttribute('aria-label','CloudStick navigation');shell.append(sidebar,content);main.append(shell);\nconst pages={},nav={};\nconst icons={Overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',Files:'M3 7h7l2 2h9v11H3z M3 7V4h7l2 3',Network:'M2 8q10-9 20 0 M5 12q7-6 14 0 M9 16q3-3 6 0 M12 20h.01','Remote Access':'M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20 M2 12h20 M12 2q-9 10 0 20 M12 2q9 10 0 20',Guardian:'M12 2l9 4v7q-2 6-9 9q-7-3-9-9V6z M8 12l3 3 5-6',Clock:'M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20 M12 6v6l4 2','USB & Storage':'M3 4h18v16H3z M3 14h18 M7 17h.01 M11 17h.01',Diagnostics:'M2 12h5l3-8 4 16 3-8h5',Maintenance:'M14 6l4 4 4-4 M14 6l-2-2a6 6 0 0 0-6 8L2 20l2 2 8-8a6 6 0 0 0 8-6','Logs & Support':'M5 2h10l4 4v16H5z M14 2v5h5 M8 11h8 M8 15h8 M8 19h5',Settings:'M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2 M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8'};\nconst descriptions={Overview:'Device health and resource usage at a glance.',Files:'Browse and download original USB files. Read-only access.',Network:'Check the Wi-Fi connection and internet access.','Remote Access':'Inspect Tailscale Funnel and remote connectivity.',Guardian:'Monitor connection protection and run the recovery engine.',Clock:'Verify time synchronization and measured clock accuracy.','USB & Storage':'Inspect storage usage and the USB refresh service.',Diagnostics:'Run system checks and export their results.',Maintenance:'Authorized service actions. Unlock with your maintenance password.','Logs & Support':'Review sanitized events and download a troubleshooting report.',Settings:'Manage the appearance of this browser.'};\nfunction svg(name){const x=document.createElementNS('http://www.w3.org/2000/svg','svg');for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':'1.7','stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true'}))x.setAttribute(k,v);const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',icons[name]);x.append(p);return x}\nfor(const name of Object.keys(descriptions)){if(name==='Overview'||name==='Diagnostics')sidebar.append(el('div',name==='Overview'?'WORKSPACE':'MANAGEMENT','cs-nav-label'));const b=button(sidebar,name,()=>navigate(name));b.replaceChildren(svg(name),el('span',name,'cs-nav-text'));b.setAttribute('aria-label',name);b.title=name;nav[name]=b;const p=el('section',null,'cs-page');p.hidden=true;p.append(el('h2',name),el('p',descriptions[name],'cs-description'));pages[name]=p;content.append(p)}\nsidebar.append(el('div','CloudStick 8.2 · Read-only USB','cs-side-footer'));\nconst menu=button(header,'☰',()=>{if(matchMedia('(min-width:851px)').matches){const collapsed=shell.classList.toggle('cs-collapsed');put('cs-sidebar-collapsed',collapsed);menu.setAttribute('aria-expanded',String(!collapsed))}else{const open=sidebar.classList.toggle('cs-open');menu.setAttribute('aria-expanded',String(open))}});if(get('cs-sidebar-collapsed',false))shell.classList.add('cs-collapsed');menu.className='cs-menu-toggle';menu.setAttribute('aria-label','Toggle navigation');menu.setAttribute('aria-expanded','false');header.prepend(menu);\nconst local=location.origin==='http://127.0.0.1:8092';const publicOrigin=location.origin==='https://cloudstick.invalid';const badge=el('span',local?'Local access':'Remote access','cs-header-badge');header.insertBefore(badge,$('theme'));\nheader.querySelector('.subtitle').textContent='DEVICE MANAGER · 8.2';\nfunction applyTheme(){document.documentElement.dataset.theme=theme;$('theme').textContent=theme==='dark'?'☀':'◐';$('theme').setAttribute('aria-label','Toggle color theme');put('cs-theme',theme)}\n$('theme').onclick=()=>{theme=theme==='dark'?'light':'dark';applyTheme()};applyTheme();\nfunction navigate(name){if(!pages[name])name='Files';active=name;for(const k of Object.keys(pages)){pages[k].hidden=k!==name;nav[k].classList.toggle('cs-active',k===name);if(k===name)nav[k].setAttribute('aria-current','page');else nav[k].removeAttribute('aria-current')}sidebar.classList.remove('cs-open');menu.setAttribute('aria-expanded','false');if(name==='Overview')loadHealth();if(name==='Files'&&lastRefresh&&Date.now()-lastRefresh>120000)refreshFiles();window.scrollTo(0,0)}\nfunction card(parent,title,desc){const x=el('div',null,'cs-card');if(title)x.append(el('h3',title));if(desc)x.append(el('p',desc,'cs-help'));parent.append(x);return x}\n// Preserve server-rendered file markup and original download contracts.\nfilebar.classList.add('cs-filebar');pages.Files.append(filebar,files);if(originalFooter)pages.Files.append(originalFooter);if(storage)pages['USB & Storage'].append(storage);\nconst toolbar=$('search').closest('.toolbar'), selection=$('bulk-all').closest('.toolbar');selection.classList.add('cs-selection');selection.insertBefore($('bulk-count'),$('bulk-clear'));\n$('bulk-download').classList.add('cs-primary');$('bulk-download').textContent='Download ZIP';$('refresh').textContent='Refresh';$('layout').textContent='Grid / List';$('favorites').textContent='Favorites';$('bulk-clear').textContent='Clear';$('bulk-all').parentElement.lastChild.textContent=' Select all';\nconst meta=el('div',null,'cs-filemeta');meta.append($('status'));const live=el('span','Auto-refresh on','cs-status');live.setAttribute('aria-live','polite');meta.append(live);\n// Retain the existing safety limit; move explanatory text into a compact help line.\nfor(const c of [...filebar.children]){if(c.tagName==='BR')c.remove();else if(c.tagName==='SMALL'&&c.textContent.includes('ZIP limit')){const help=el('span',c.textContent);meta.append(help);c.remove()}}\nfilebar.append(meta);\n// Experimental manual backup; credentials and provider paths never enter the browser.\nconst manualPreview=card(pages.Files,'Manual Filen backup','Experimental, manual only. USB remains connected. Finished-saving confirmation is an operator assertion, not a coherent snapshot.');\nfilebar.after(manualPreview);\nconst manualNotice=el('p','Select regular files. Provider readiness has not been checked.','cs-help');\nmanualNotice.id='manual-preview-notice';manualNotice.setAttribute('aria-live','polite');\nconst manualList=el('ul');manualList.id='manual-preview-list';manualList.style.overflowWrap='anywhere';\nconst finished=el('input');finished.type='checkbox';finished.id='manual-finished';\nconst finishedLabel=el('label');finishedLabel.append(finished,document.createTextNode(' These reports have finished saving'));\nconst manualActions=el('div',null,'cs-actions');manualPreview.append(manualNotice,manualList,finishedLabel,manualActions);\nconst previewButton=button(manualActions,'Preview selected files',previewManualSelection);\nconst uploadSelected=button(manualActions,'Back up selected',startManualBackup);uploadSelected.disabled=true;\nconst cancelSelected=button(manualActions,'Cancel backup',cancelManualBackup);cancelSelected.disabled=true;\nmanualPreview.append(el('p','Cancellation stops further transfers; it does not delete cloud data. Replacements may have remote effects. Version retention, rollback and unchanged-file skipping are unqualified.','cs-help'));\nlet manualSnapshot=null,backupCapability='',backupPreview='',backupKey='',backupJob='',backupBusy=false;\nfunction manualChosen(){return rows().filter(row=>!row.hidden&&selected.has(row.dataset.url))}\nfunction manualStamp(row){return [row.dataset.url,row.dataset.folder,row.dataset.size,row.dataset.date,row.dataset.name].join('\\n')}\nfunction clearManualPreview(message){manualSnapshot=null;backupPreview='';backupKey='';uploadSelected.disabled=true;manualList.replaceChildren();if(!backupJob)manualNotice.textContent=message}\nfunction syncManualPreview(){\n previewButton.disabled=!selected.size||loading||backupBusy||!!backupJob;\n for(const row of rows())if(!row.querySelector('.cs-backup-state'))row.querySelector('.info')?.append(el('small',row.dataset.folder==='0'?'Cloud backup: Not checked':'Cloud backup: Folders excluded','cs-backup-state cs-help'));\n if(manualSnapshot){const chosen=manualChosen();if(chosen.length!==manualSnapshot.length||chosen.some((row,i)=>row!==manualSnapshot[i].row||manualStamp(row)!==manualSnapshot[i].stamp))clearManualPreview('Selection changed or became stale; preview again.');}\n uploadSelected.disabled=!backupPreview||!finished.checked||backupBusy||!!backupJob;\n if(!selected.size&&!backupJob)clearManualPreview('Choose regular files to preview.');\n}\nfinished.onchange=()=>{clearManualPreview('Confirmation changed; preview again.');syncManualPreview()};\nasync function backupCall(action,fields={}){\n const response=await fetch('/api/backup',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-CloudStick-Backup':'1'},body:JSON.stringify({action,capability:backupCapability,...fields})});\n const data=await response.json();if(!response.ok){if(response.status===401&&!backupJob)backupCapability='';throw Error(data.category||'Backup unavailable')}return data;\n}\nasync function previewManualSelection(){\n if(backupBusy||backupJob)return;\n clearManualPreview('Checking selection; native preflight runs when the job starts…');\n const chosen=manualChosen();\n if(!finished.checked){manualNotice.textContent='Confirm these reports have finished saving first.';return}\n if(!selected.size||chosen.length!==selected.size||chosen.length>32){manualNotice.textContent='Selection is duplicate, stale or exceeds 32 files. Choose again.';return}\n if(chosen.some(row=>row.dataset.folder!=='0')){manualNotice.textContent='Folders are excluded. Select regular files only.';return}\n let paths;try{paths=chosen.map(row=>{const url=row.dataset.url;if(!url?.startsWith('/')||url.startsWith('//')||url.includes('?')||url.includes('#'))throw Error();return decodeURIComponent(url).slice(1)})}catch{manualNotice.textContent='Unsafe selection.';return}\n backupBusy=true;syncManualPreview();\n const snapshot=chosen.map(row=>({row,stamp:manualStamp(row)}));\n try{\n  const session=await backupCall('session');backupCapability=session.capability;\n  if(session.readiness!=='configured-unchecked')throw Error('Experimental Filen provider unavailable or runtime policy missing.');\n  const result=await backupCall('preview',{paths,finished:true});\n  if(snapshot.some((item,i)=>manualStamp(item.row)!==item.stamp||manualChosen()[i]!==item.row)||manualChosen().length!==snapshot.length||!finished.checked)throw Error('Selection changed; preview again.');\n  manualSnapshot=snapshot;backupPreview=result.preview;\n  backupKey=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');\n  for(const name of paths)manualList.append(el('li',name));\n  manualNotice.textContent=result.count+' regular files admitted. Back up selected starts one experimental job.';\n }catch(error){clearManualPreview(error.message)}\n finally{backupBusy=false;syncManualPreview()}\n}\nfunction showBackupJob(job){\n backupJob=job.id;manualNotice.textContent=job.state+' · '+job.verified+'/'+job.count+' files verified'+(job.category?' · '+job.category:'');\n const active=['queued','uploading','verifying'].includes(job.state);cancelSelected.disabled=!active;\n if(active)setTimeout(pollManualBackup,500);\n else{backupJob='';clearManualPreview(manualNotice.textContent);if(job.state==='completed')manualNotice.textContent='Backed up — all '+job.count+' files verified at '+new Date(job.updated*1000).toLocaleString();syncManualPreview()}\n}\nasync function startManualBackup(){\n if(uploadSelected.disabled||!backupPreview||!finished.checked||backupBusy||backupJob)return;\n backupBusy=true;syncManualPreview();\n try{showBackupJob(await backupCall('start',{preview:backupPreview,key:backupKey}))}\n catch(error){manualNotice.textContent='Acceptance uncertain: '+error.message+'. Retry uses the same request key.'}\n finally{backupBusy=false;syncManualPreview()}\n}\nasync function pollManualBackup(){\n if(!backupJob)return;\n try{await backupCall('session');showBackupJob(await backupCall('status',{job:backupJob}))}\n catch(error){manualNotice.textContent='Status unavailable; no transfer resubmitted. '+error.message;setTimeout(pollManualBackup,2000)}\n}\nasync function cancelManualBackup(){\n if(!backupJob)return;cancelSelected.disabled=true;\n try{showBackupJob(await backupCall('cancel',{job:backupJob}))}\n catch(error){manualNotice.textContent='Cancellation unconfirmed. '+error.message}\n}\n\nfunction rows(){return [...files.querySelectorAll('.item')]}\nfunction syncSelection(){const all=rows(),visible=all.filter(r=>!r.hidden),available=new Set(visible.map(r=>r.dataset.url));for(const x of selected)if(!available.has(x))selected.delete(x);for(const r of all){const c=r.querySelector('.bulk-check');c.checked=selected.has(r.dataset.url);c.disabled=!c.checked&&selected.size>=100;c.onchange=()=>{if(c.checked&&selected.size<100)selected.add(r.dataset.url);else selected.delete(r.dataset.url);syncSelection()}}$('bulk-all').checked=visible.length>0&&visible.every(r=>selected.has(r.dataset.url));$('bulk-all').indeterminate=selected.size>0&&!$('bulk-all').checked;$('bulk-all').disabled=!visible.length||visible.length>100;$('bulk-download').disabled=!selected.size||!(publicOrigin||local);$('bulk-download').title='Export selected files as a ZIP';$('bulk-clear').disabled=!selected.size;const chosen=visible.filter(r=>selected.has(r.dataset.url));const bytes=chosen.filter(r=>r.dataset.folder==='0').reduce((n,r)=>n+Number(r.dataset.size),0);$('bulk-count').textContent=selected.size+' selected · '+(bytes/1048576).toFixed(2)+' MiB'+(chosen.some(r=>r.dataset.folder==='1')?' + folder contents':'');syncManualPreview()}\nfunction decorateFileRow(r){if(r.querySelector('.cs-size'))return;const info=r.querySelector('.info');if(!info)return;const folder=r.dataset.folder==='1';const bytes=Number(r.dataset.size);const size=el('span',folder?'—':(Number.isFinite(bytes)?(bytes<1048576?(bytes/1024).toFixed(1)+' KB':(bytes/1048576).toFixed(2)+' MiB'):'—'),'cs-size');const d=new Date(Number(r.dataset.date)*1000);const date=el('span',isNaN(d.getTime())?'—':d.toLocaleDateString()+' '+d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}),'cs-date');info.after(size,date)}\nfunction fileHeader(){let h=files.querySelector('.cs-file-head');if(!h){h=el('div',null,'cs-file-head');for(const v of ['','','Name','Size','Modified','Actions'])h.append(el('span',v));files.prepend(h)}}\nfunction render(){fileHeader();files.classList.toggle('gridview',grid);$('layout').setAttribute('aria-pressed',String(grid));$('favorites').setAttribute('aria-pressed',String(favoriteOnly));const q=$('search').value.toLowerCase(),sort=$('sort').value;const all=rows().sort((a,b)=>{if(a.dataset.folder!==b.dataset.folder)return Number(b.dataset.folder)-Number(a.dataset.folder);if(sort==='date')return Number(b.dataset.date)-Number(a.dataset.date);if(sort==='size')return Number(b.dataset.size)-Number(a.dataset.size);return a.dataset.name.localeCompare(b.dataset.name,undefined,{numeric:true})});let count=0;for(const r of all){decorateFileRow(r);const fav=favorites.has(r.dataset.url);r.hidden=!r.dataset.name.toLowerCase().includes(q)||(favoriteOnly&&!fav);const star=r.querySelector('.star');star.textContent=fav?'★':'☆';star.setAttribute('aria-pressed',String(fav));star.onclick=()=>{if(favorites.has(r.dataset.url))favorites.delete(r.dataset.url);else favorites.add(r.dataset.url);put('cs-favorites',[...favorites]);render()};files.append(r);if(!r.hidden)count++}$('status').textContent=count+' items · Read-only';let empty=files.querySelector('.cs-empty');if(!empty){empty=el('p','No matching files.','cs-empty cs-help');empty.style.padding='16px';files.append(empty)}empty.hidden=count!==0;syncSelection()}\n$('bulk-all').onchange=()=>{selected.clear();if($('bulk-all').checked)for(const r of rows().filter(r=>!r.hidden).slice(0,100))selected.add(r.dataset.url);syncSelection()};$('bulk-clear').onclick=()=>{selected.clear();syncSelection()};$('bulk-download').onclick=()=>{if(!selected.size||!(publicOrigin||local))return;const f=el('form');f.method='POST';f.action='/api/bulk-download';f.hidden=true;for(const url of selected){const field=el('input');field.type='hidden';field.name='path';field.value=decodeURIComponent(url);f.append(field)}document.body.append(f);f.submit();f.remove()};$('layout').onclick=()=>{grid=!grid;put('cs-grid',grid);render()};$('favorites').onclick=()=>{favoriteOnly=!favoriteOnly;$('favorites').textContent=favoriteOnly?'Show all':'Favorites';render()};$('search').oninput=render;$('sort').onchange=render;\nasync function refreshFiles(){if(loading||document.hidden||active!=='Files')return;loading=true;selected.clear();syncSelection();clearManualPreview('Selection cleared for refresh; choose files again.');$('refresh').disabled=true;live.textContent='Refreshing…';try{const r=await fetch(location.pathname,{cache:'no-store'});if(!r.ok)throw Error();const doc=new DOMParser().parseFromString(await r.text(),'text/html');const incoming=doc.getElementById('files');if(!incoming)throw Error();files.replaceChildren(...incoming.children);render();lastRefresh=Date.now();live.textContent='Updated just now · Auto-refresh on'}catch{live.textContent='Refresh unavailable · Retry'}finally{loading=false;$('refresh').disabled=false;syncManualPreview()}}\n$('refresh').onclick=refreshFiles;setInterval(()=>{if(active==='Files'&&!document.hidden&&!selected.size)refreshFiles()},120000);render();\nconst global=el('details',null,'cs-card cs-global');global.append(el('summary','Search across all folders / Recent files'));const globalBar=el('div',null,'toolbar');const globalInput=el('input');globalInput.placeholder='Search all shared folders';globalInput.setAttribute('aria-label','Search all shared folders');globalBar.append(globalInput);const globalResults=el('div');let globalBusy=false;\nasync function globalSearch(action){if(globalBusy||action==='search'&&!globalInput.value.trim())return;globalBusy=true;globalResults.textContent='Searching…';try{const r=await fetch('/?cs4='+action+'&q='+encodeURIComponent(globalInput.value.trim()),{cache:'no-store'});if(!r.ok)throw Error();const d=await r.json();globalResults.replaceChildren(el('p',d.files.length+' results'+(d.limited?' · limited search':''),'cs-help'));for(const f of d.files){const row=el('div',null,'item'),a=el('a',f.name,'info'),dl=el('a','Download','btn');if(typeof f.url!=='string'||!f.url.startsWith('/')||f.url.startsWith('//'))continue;a.href=f.url;dl.href=f.url+'?download=1';row.append(a,dl);globalResults.append(row)}}catch{globalResults.textContent='Search unavailable.'}finally{globalBusy=false}}\nbutton(globalBar,'Search',()=>globalSearch('search'));button(globalBar,'Recent files',()=>globalSearch('recent'));globalInput.onkeydown=e=>{if(e.key==='Enter')globalSearch('search')};global.append(globalBar,globalResults);pages.Files.insertBefore(global,filebar);\n// Read-only health and diagnostics.\nconst overview=card(pages.Overview,'System resources'),metrics=el('div',null,'cs-grid');overview.append(metrics);const healthBar=el('div',null,'cs-actions');overview.append(healthBar);let healthBusy=false;\nasync function loadHealth(){if(healthBusy)return;healthBusy=true;metrics.textContent='Loading device status…';try{const r=await fetch('/?cs4=health',{cache:'no-store'});if(!r.ok)throw Error();const d=await r.json();const values=[['Available RAM',d.ram+' / '+d.total+' MiB'],['Temperature',d.temperature==null?'Unavailable':Number(d.temperature).toFixed(1)+' °C'],['Wi-Fi signal',d.wifi==null?'Unavailable':d.wifi+' dBm'],['Uptime',Math.floor(d.uptime/3600)+'h '+Math.floor(d.uptime%3600/60)+'m'],['Swap used',d.swap+' MiB'],['USB access','Read-only']];metrics.replaceChildren();for(const [k,v] of values){const item=el('div',null,'cs-stat');item.append(el('small',k),el('div',v,'metric'));if(k==='Wi-Fi signal'&&d.wifi!=null&&d.wifi<=-80)item.append(el('small','Very weak signal','cs-warn'));metrics.append(item)}}catch{metrics.textContent='Device status unavailable.'}finally{healthBusy=false}}\nbutton(healthBar,'Refresh status',loadHealth);button(healthBar,'Run system tests',()=>{navigate('Diagnostics');runChecks(diagResults)},true);\nfunction downloadJSON(data,name){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}\nconst diagnostic=card(pages.Diagnostics,'System checks','Runs the existing 17-check diagnostic suite. Individual pages display only their relevant results.');const diagActions=el('div',null,'cs-actions'),diagResults=el('div',null,'cs-results');diagnostic.append(diagActions,diagResults);const diagButtons=[];\nasync function runChecks(output,names=[]){if(diagBusy){output.textContent='Another diagnostic is running.';return}diagBusy=true;diagButtons.forEach(b=>b.disabled=true);output.textContent='Running diagnostics…';try{const r=await fetch('/?cs4=diagnostics',{cache:'no-store'});if(!r.ok)throw Error();const data=await r.json();if(!Array.isArray(data))throw Error();lastReport={generated:new Date().toISOString(),checks:data};exportDiag.disabled=false;const subset=names.length?data.filter(x=>names.includes(x.name)):data;output.replaceChildren();for(const item of subset){const row=el('div',null,'cs-result');row.append(el('span',item.name),el('strong',(item.ok?'✓ ':'⚠ ')+item.status,item.ok?'cs-good':'cs-warn'));output.append(row)}output.prepend(el('p',subset.filter(x=>x.ok).length+' / '+subset.length+' checks passed','cs-summary'))}catch{lastReport=null;exportDiag.disabled=true;output.textContent='Diagnostics unavailable. Try again.'}finally{diagBusy=false;diagButtons.forEach(b=>b.disabled=false)}}\ndiagButtons.push(button(diagActions,'Run All System Tests',()=>runChecks(diagResults),true));const exportDiag=button(diagActions,'Export results',()=>{if(lastReport)downloadJSON(lastReport,'CloudStick-diagnostics.json')});exportDiag.disabled=true;\nconst groups={'Network':['Wi-Fi manager','Wi-Fi connection','Internet'],'Remote Access':['Tailscale agent','Funnel endpoint','Public website','Local website'],'Guardian':['Guardian timer','Automatic recovery'],'Clock':['Clock timer','HTTPS clock'],'USB & Storage':['USB gadget','USB refresh timer','Last USB refresh']};\nfor(const [name,checks] of Object.entries(groups)){const x=card(pages[name],'Component diagnostics'),bar=el('div',null,'cs-actions'),out=el('div',null,'cs-results');x.append(bar,out);diagButtons.push(button(bar,'Run checks',()=>runChecks(out,checks),true));const action={'Guardian':['guardian','Run Guardian now'],'Clock':['clock','Verify clock now'],'USB & Storage':['refresh','Restart refresh']}[name];if(action)button(bar,action[1],()=>manualControl(action[0]));if(name==='Remote Access')x.append(el('p','If the tunnel is down, use the local website at http://127.0.0.1:8092. Restarting may briefly interrupt remote access.','cs-help'))}\n// Preserve fixed maintenance action allowlist, password/session and POST protocol.\nconst maintenance=card(pages.Maintenance,'Maintenance access');const login=el('form'),password=el('input');password.type='password';password.autocomplete='off';password.placeholder='Maintenance password';password.required=true;password.setAttribute('aria-label','Maintenance password');const loginBar=el('div',null,'toolbar');loginBar.append(password);const submit=el('button','Unlock maintenance','cs-primary');submit.type='submit';loginBar.append(submit);login.append(loginBar);maintenance.append(login);\nconst dashboard=el('div');dashboard.hidden=true;const sessionBar=el('div',null,'toolbar'),sessionStatus=el('span','Maintenance unlocked','cs-good');sessionBar.append(sessionStatus);button(sessionBar,'Lock',lockMaintenance);dashboard.append(sessionBar);maintenance.append(dashboard);const resultBox=el('p');resultBox.id='repair-result';resultBox.setAttribute('aria-live','polite');maintenance.append(resultBox);const repairButtons={};\nconst actions=[['refresh','Restart refresh','restart'],['website','Restart website','restart'],['clock','Verify clock now','start'],['guardian','Run Guardian now','start']];const serviceBar=el('div',null,'cs-actions');dashboard.append(el('h3','Service recovery'),serviceBar,el('p','USB gadget, Wi-Fi, SSH and Tailscale are not modified by these controls.','cs-help'));\nfor(const [key,label,verb] of actions)repairButtons[key]=button(serviceBar,label,()=>repair(key,label,verb));\nasync function maintenanceRequest(data){const r=await fetch('/api/maintenance',{method:'POST',cache:'no-store',redirect:'error',headers:{'Content-Type':'application/json','X-CloudStick-Repair':'1'},body:JSON.stringify(data)});return {ok:r.ok,code:r.status,result:await r.json()}}\nfunction showLocked(msg='Maintenance locked.'){maintenanceToken='';expiry=0;dashboard.hidden=true;login.hidden=false;password.value='';resultBox.textContent=msg;supportData=null;if(cloudBackupPanel)renderCloudBackup(cloudBackupPanel);if(typeof supportDownload!=='undefined')supportDownload.disabled=true;if(typeof supportOutput!=='undefined')supportOutput.replaceChildren();if(typeof supportInfo!=='undefined')supportInfo.textContent='Unlock maintenance to generate a report.'}\nasync function lockMaintenance(){const token=maintenanceToken;showLocked();if(token)try{await maintenanceRequest({action:'lock',session:token})}catch{resultBox.textContent='Locked locally; server session expires automatically.'}}\nlogin.onsubmit=async e=>{e.preventDefault();const pw=password.value;password.value='';submit.disabled=true;resultBox.textContent='Authenticating…';try{const reply=await maintenanceRequest({action:'unlock',password:pw});if(reply.ok&&reply.result.session){maintenanceToken=reply.result.session;expiry=Date.now()+300000;login.hidden=true;dashboard.hidden=false;resultBox.textContent='Maintenance unlocked.';if(cloudBackupPanel)renderCloudBackup(cloudBackupPanel);supportInfo.textContent='Choose a time range and generate a report.'}else showLocked(reply.result.message||'Authentication denied.')}catch{showLocked('Authentication unavailable.')}finally{submit.disabled=false}};\nsetInterval(()=>{if(!maintenanceToken)return;const sec=Math.ceil((expiry-Date.now())/1000);if(sec<=0){lockMaintenance();return}sessionStatus.textContent='Unlocked · '+Math.floor(sec/60)+'m '+sec%60+'s remaining'},1000);\nfunction manualControl(key){navigate('Maintenance');if(!maintenanceToken){resultBox.textContent='Unlock maintenance, then choose the requested action.';password.focus();return}repairButtons[key]?.focus();repairButtons[key]?.click()}\nasync function repair(key,label,verb){if(!maintenanceToken||repairBusy)return;if(!confirm(label+'?'+(key==='website'?' The connection may be interrupted.':'')))return;repairBusy=true;Object.values(repairButtons).forEach(b=>b.disabled=true);resultBox.textContent='Submitting request…';const token=maintenanceToken;try{const reply=await maintenanceRequest({action:verb,service:key,session:token});if(reply.code===401){showLocked(reply.result.message);return}if(!reply.ok){resultBox.textContent=reply.result.message;return}expiry=Date.now()+300000;resultBox.textContent='Request accepted. Checking completion…';for(let i=0;i<30;i++){await new Promise(resolve=>setTimeout(resolve,3000));if(maintenanceToken!==token)return;try{const status=await maintenanceRequest({action:'status',job:reply.result.id,session:token});if(status.code===401){showLocked(status.result.message);return}if(status.ok&&status.result.state!=='pending'){resultBox.textContent=status.result.message||status.result.state;return}}catch{}}resultBox.textContent='Completion not verified. Use diagnostics before retrying.'}catch{resultBox.textContent='Connection interrupted; request may have started. Check diagnostics.'}finally{repairBusy=false;Object.values(repairButtons).forEach(b=>b.disabled=false)}}\n// Sanitized support report: readable timeline, original classified JSON download.\nconst support=card(pages['Logs & Support'],'Support report','Classified journal events only. Raw messages, passwords and QA contents are not included by the existing collector. Review before sharing.');const supportBar=el('div',null,'toolbar'),range=el('select');range.setAttribute('aria-label','Log time range');for(const [v,t] of [['1h','Last hour'],['24h','Last 24 hours'],['7d','Last 7 days'],['boot','Current boot']]){const o=el('option',t);o.value=v;range.append(o)}range.value='24h';supportBar.append(range);support.append(supportBar);const supportInfo=el('p','Unlock maintenance to generate a report.','cs-help'),supportOutput=el('div',null,'cs-logs');support.append(supportInfo,supportOutput);\nconst collect=button(supportBar,'Generate report',async()=>{if(!maintenanceToken){navigate('Maintenance');resultBox.textContent='Unlock maintenance, then return to Logs & Support.';return}const token=maintenanceToken;collect.disabled=true;supportDownload.disabled=true;supportData=null;supportOutput.replaceChildren();supportInfo.textContent='Collecting classified events…';try{const reply=await maintenanceRequest({action:'support',session:token,period:range.value});if(maintenanceToken!==token)return;if(reply.code===401){showLocked(reply.result.message);return}if(!reply.ok||!Array.isArray(reply.result.services))throw Error();supportData=reply.result;const events=[],unavailable=[];let omitted=0;for(const svc of supportData.services){if(!svc.journal_available)unavailable.push(svc.component);omitted+=Number(svc.unclassified)||0;for(const item of svc.events||[])events.push({...item,component:svc.component})}events.sort((a,b)=>String(b.time).localeCompare(String(a.time)));supportInfo.textContent=events.length+' classified events · '+omitted+' unclassified entries omitted'+(unavailable.length?' · Unavailable: '+unavailable.join(', '):'')+'. Up to 100 journal entries per service.';for(const event of events){const row=el('div',null,'cs-event');const d=new Date(event.time);row.append(el('time',isNaN(d)?String(event.time):d.toLocaleString()),el('strong',event.component),el('span',event.event));supportOutput.append(row)}if(!events.length)supportOutput.append(el('p','No classified events in this report.','cs-help'));supportDownload.disabled=false}catch{supportInfo.textContent='Support report unavailable. Try again or check maintenance authentication.'}finally{collect.disabled=false}},true);\nconst supportDownload=button(supportBar,'Download JSON',()=>{if(supportData&&maintenanceToken)downloadJSON(supportData,'CloudStick-Support.json')});supportDownload.disabled=true;button(supportBar,'Unlock / Lock',()=>navigate('Maintenance'));\nconst settings=card(pages.Settings,'Appearance','Preferences are stored in this browser, not on the Raspberry Pi.');const settingBar=el('div',null,'cs-actions');settings.append(settingBar);button(settingBar,'Light theme',()=>{theme='light';applyTheme()});button(settingBar,'Dark theme',()=>{theme='dark';applyTheme()});\nconst density=card(pages.Settings,'File row density','Adjust spacing in list view. This preference stays in your browser.');const densityBar=el('div',null,'cs-actions');density.append(densityBar);function applyDensity(value){document.documentElement.classList.toggle('cs-compact',value==='compact');put('cs-density',value)}button(densityBar,'Comfortable',()=>applyDensity('comfortable'));button(densityBar,'Compact',()=>applyDensity('compact'));applyDensity(get('cs-density','comfortable'));\n// V8.2 display scaling, stored per browser. No server requests.\nconst display=card(pages.Settings,'Interface scaling','Auto adapts to the browser viewport. Choose a fixed size if you prefer. Browser zoom remains available.');\nconst displayBar=el('div',null,'cs-actions cs-display-options');display.append(displayBar);\nconst scaleInfo=el('p','','cs-help');display.append(scaleInfo);\nconst scaleButtons={};\nfunction applyScale(value){\n if(!['auto','100','125','150'].includes(value))value='auto';\n document.documentElement.dataset.csScale=value;put('cs-display-scale',value);\n for(const [key,b] of Object.entries(scaleButtons))b.setAttribute('aria-pressed',String(key===value));\n scaleInfo.textContent=value==='auto'?'Automatic viewport scaling is enabled.':'Fixed interface scale: '+value+'%.';\n}\nfor(const [value,label] of [['auto','Automatic'],['100','100%'],['125','125%'],['150','150%']])scaleButtons[value]=button(displayBar,label,()=>applyScale(value));\napplyScale(get('cs-display-scale','auto'));\n\nconst storageManager = card(\n    pages['USB & Storage'],\n    'Storage Manager',\n    'View USB capacity and available physical storage.'\n);\n\nconst storageMetrics = el('div', null, 'cs-grid');\nconst storageOptions = el('div', null, 'cs-results');\nconst storageActions = el('div', null, 'cs-actions');\n\nstorageManager.append(\n    storageMetrics,\n    storageOptions,\n    storageActions\n);\n\nlet storageBusy = false;\n\nasync function loadStorageManager(){\n    if(storageBusy)return;\n    storageBusy = true;\n    storageMetrics.textContent = 'Checking storage...';\n\n    try{\n        const r = await fetch(\n            '/?cs4=storage-manager',\n            {cache:'no-store'}\n        );\n\n        if(!r.ok)throw Error();\n\n        const d = await r.json();\n\n        storageMetrics.replaceChildren();\n        storageOptions.replaceChildren();\n\n        const values = [\n            ['USB capacity',d.current_capacity_gib+' GiB'],\n            ['Available SD space',d.available_sd_gib+' GiB'],\n            ['Protected reserve',d.reserve_gib+' GiB'],\n            ['USB host',d.usb_host_detached?'Detached':'Attached or unverified']\n        ];\n\n        for(const [name,value] of values){\n            const item = el('div',null,'cs-stat');\n            item.append(\n                el('small',name),\n                el('div',value,'metric')\n            );\n            storageMetrics.append(item);\n        }\n\n        \n        // CLOUDSTICK_BACKUP_UI_V1\n\n        const b = d.backup_status;\n\n        const backupPanel = el(\n            'div',null,'cs-card'\n        );\n\n        backupPanel.append(\n            el('h3','Backup & Recovery')\n        );\n\n        if(b && b.available){\n\n            const backupValues = [\n                ['Compressed backups',\n                    String(b.compressed_backups)],\n                ['Catalog entries',\n                    String(b.valid_inventory_entries)],\n                ['Invalid entries',\n                    String(b.invalid_entries)],\n                ['Archive storage',\n                    (b.archive_bytes/1048576)\n                    .toFixed(2)+' MiB']\n            ];\n\n            const backupGrid = el(\n                'div',null,'cs-grid'\n            );\n\n            for(const [name,value] of backupValues){\n                const item = el(\n                    'div',null,'cs-stat'\n                );\n\n                item.append(\n                    el('small',name),\n                    el('div',value,'metric')\n                );\n\n                backupGrid.append(item);\n            }\n\n            backupPanel.append(backupGrid);\n\n            const updated = new Date(b.updated_at);\n\n            backupPanel.append(\n                el('p',\n                    'Inventory snapshot: '+\n                    updated.toLocaleString(),\n                    'cs-help')\n            );\n\n            backupPanel.append(\n                el('p',\n                    'Checksum verification is separate.',\n                    'cs-help')\n            );\n\n        }else{\n\n            backupPanel.append(\n                el('p',\n                    'Backup inventory unavailable.',\n                    'cs-warn')\n            );\n        }\n\n        backupPanel.append(\n            el('p',\n                'Backup creation requires physical console access.',\n                'cs-help')\n        );\n\n        backupPanel.append(\n            el('p',\n                'Restoration remains disabled.',\n                'cs-help')\n        );\n\n        const cloudPreferences=el('div');backupPanel.append(cloudPreferences);renderCloudBackup(cloudPreferences);\n        storageOptions.append(backupPanel);\n\n\n        for(const option of d.capacity_options){\n            const row = el('div',null,'cs-result');\n\n            const status = option.current\n                ? 'Current capacity'\n                : option.space_eligible\n                    ? 'Space eligible'\n                    : 'Insufficient space';\n\n            row.append(\n                el('span',option.capacity_gib+' GiB'),\n                el('strong',status,\n                    option.current?'cs-good':\n                    option.space_eligible?'':'cs-warn')\n            );\n\n            storageOptions.append(row);\n        }\n\n    }catch{\n        storageMetrics.textContent =\n            'Storage status unavailable. Try refreshing.';\n    }finally{\n        storageBusy = false;\n    }\n}\n\nbutton(storageActions,'Refresh storage status',\n    loadStorageManager,true);\n\nconst resizeButton = button(\n    storageActions,'Apply Storage Changes',()=>{}\n);\n\nresizeButton.disabled = true;\n\nstorageManager.append(el(\n    'p',\n    'Capacity changes are disabled until maintenance qualification is complete.',\n    'cs-help'\n));\n\n// Saved preferences only; no source acquisition, provider or timer dispatch.\nlet cloudBackupPanel=null;\nfunction renderCloudBackup(parent){\n cloudBackupPanel=parent;\n parent.replaceChildren(el('h4','Cloud backup preferences'));\n parent.append(el('p','Same-path incremental copy; retain destination-only files. Previous-version history is proposed, not activated.','cs-help'));\n parent.append(el('p','Destination not connected · Source admission unqualified · Scheduler not installed or active · Uploads disabled','cs-warn'));\n parent.append(el('p','Last verified upload: unknown · Verified file count: unknown','cs-help'));\n const now=button(parent,'Back up now',()=>{});now.disabled=true;\n parent.append(el('p','Back up now is unavailable. Source assurance with connected, usable USB and continuing website downloads is unproven; provider setup is absent. No ZIP or staging copy fallback.','cs-help'));\n const notice=el('p',!local?'Cloud backup preferences require local maintenance access; remote controls are disabled.':maintenanceToken?'Loading preferences…':'Unlock maintenance to read or save preferences.','cs-help');notice.id='cloud-backup-notice';notice.setAttribute('aria-live','polite');parent.append(notice);\n const form=el('form');form.id='cloud-backup-form';form.hidden=true;\n const fields={};\n for(const [key,label,type,placeholder] of [['destination_alias','Destination alias preference','text','Example: reports'],['destination_folder','Destination folder preference','text','Example: Reports/Archive'],['timezone','IANA timezone (select explicitly)','text','Example: America/New_York'],['daily_time','Desired daily time','time','']]){\n  const row=el('label',label);row.style.display='block';row.style.marginBottom='12px';\n  const input=el('input');input.type=type;input.name=key;input.required=true;input.placeholder=placeholder;input.setAttribute('aria-label',label);input.style.width='100%';input.style.maxWidth='100%';input.style.boxSizing='border-box';\n  input.maxLength=key==='destination_folder'?128:key==='timezone'?64:32;row.append(input);form.append(row);fields[key]=input;\n }\n const desired=el('input');desired.type='checkbox';desired.setAttribute('aria-label','Request future daily scheduling');const desiredLabel=el('label');desiredLabel.style.display='block';desiredLabel.style.marginBottom='12px';desiredLabel.append(desired,document.createTextNode(' Request future daily scheduling (not activated)'));form.append(desiredLabel);\n const save=el('button','Save preferences');save.type='submit';form.append(save);\n parent.append(form);\n const access=button(parent,!local?'Local maintenance required':maintenanceToken?'Reload preferences':'Unlock maintenance',()=>{if(!maintenanceToken){navigate('Maintenance');password.focus()}else renderCloudBackup(parent)});access.disabled=!local;\n if(!local||!maintenanceToken)return;\n const token=maintenanceToken;let revision=null;\n const current=()=>maintenanceToken===token&&cloudBackupPanel===parent;\n async function load(){\n  try{\n   const reply=await maintenanceRequest({action:'cloud-backup-settings',session:token});\n   if(!current())return;\n   if(reply.code===401){showLocked(reply.result.message);return}\n   if(!reply.ok)throw Error(reply.result.message||'Preferences unavailable.');\n   revision=reply.result.revision;\n   const prefs=reply.result.preferences;\n   for(const key of Object.keys(fields))fields[key].value=prefs?.[key]||'';\n   desired.checked=prefs?.schedule_requested===true;\n   notice.textContent=prefs?'Saved preferences loaded; uploads disabled.':'Not configured. Select destination, timezone and desired time explicitly.';\n   form.hidden=false;\n  }catch(error){if(current())notice.textContent=error.message||'Preferences unavailable. Reload before retrying.'}\n }\n form.onsubmit=async event=>{\n  event.preventDefault();if(!current()||revision===null||save.disabled)return;\n  save.disabled=true;notice.textContent='Saving preferences…';\n  const preferences=Object.fromEntries(Object.entries(fields).map(([key,input])=>[key,input.value]));preferences.schedule_requested=desired.checked;\n  try{\n   const reply=await maintenanceRequest({action:'cloud-backup-save',session:token,expected_revision:revision,preferences});\n   if(!current())return;\n   if(reply.code===401){showLocked(reply.result.message);return}\n   if(!reply.ok){if(reply.code===409||reply.code===503){revision=null;form.hidden=true}throw Error(reply.result.message||'Preferences not saved. Reload before retrying.')}\n   revision=reply.result.revision;notice.textContent='Preferences saved; automatic uploads not activated';\n  }catch(error){if(current())notice.textContent=error.message||'Save completion unknown. Reload before retrying.';revision=null;form.hidden=true}\n  finally{save.disabled=false}\n };\n load();\n}\n\n// Default to Files. Other pages do not trigger file refresh requests.\nnavigate('Files');\n})();\n</script>\n"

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


class PublicHTTPServer(HTTPServer):
    def get_request(self):
        request, address = super().get_request()
        self.request_budget = RequestBudget()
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

# Source capabilities remain private, in memory, on the existing loopback server.
BACKUP_SOURCES = {}
BACKUP_SOURCE_LOCK = threading.RLock()


def backup_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate-field')
        value[key] = item
    return value


def backup_paths(paths):
    if not isinstance(paths, list) or not 1 <= len(paths) <= 32:
        raise ValueError('selection')
    seen, total = set(), 0
    for path in paths:
        if not isinstance(path, str):
            raise ValueError('selection')
        parts = path.split('/')
        size = len(path.encode('utf-8'))
        total += size + 1
        if (not size or size > 256 or total > 2048 or len(parts) > 7
                or any(not p or p.startswith('.') or p.endswith((' ', '.')) for p in parts)
                or any(unicodedata.category(c).startswith('C') or c in '\\:*?[]' for c in path)
                or path.casefold() in seen):
            raise ValueError('selection')
        seen.add(path.casefold())
    # The USB-relative shared prefix counts toward all limits, too.
    prefixed = [SHARED_FOLDER + '/' + p for p in paths]
    if any(len(p.encode()) > 256 for p in prefixed) or sum(len(p.encode()) + 1 for p in prefixed) > 2048:
        raise ValueError('selection')
    return prefixed


def backup_open(path, stack):
    parent = os.open(MOUNT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    stack.callback(os.close, parent)
    parts = path.split('/')
    for index, part in enumerate(parts):
        parent = os.open(part, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
                         | (os.O_DIRECTORY if index < len(parts) - 1 else 0), dir_fd=parent)
        stack.callback(os.close, parent)
    info = os.fstat(parent)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('regular-file-required')
    return parent


def backup_rpc(data):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(5)
        conn.connect('/run/cloudstick-maintenance.sock')
        conn.sendall(json.dumps({'action': 'manual-backup', 'request': data}).encode() + b'\n')
        with conn.makefile('rb') as stream:
            answer = json.loads(stream.readline(4097), object_pairs_hook=backup_object)
        if answer['code'] not in (200, 202, 400, 401, 403, 404, 409, 503):
            raise ValueError('reply')
        return answer['code'], answer['result']


class Handler(BaseHTTPRequestHandler):
    def backup_reply(self, code, result):
        body = json.dumps(result).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def backup_post(self):
        if (self.headers.get_all('Origin') != ['https://cloudstick.invalid']
                or self.headers.get_all('Host') != ['cloudstick.invalid']
                or self.headers.get_all('Content-Type') != ['application/json']
                or self.headers.get_all('X-CloudStick-Backup') != ['1']
                or self.headers.get('Transfer-Encoding') is not None
                or len(self.headers.get_all('Content-Length', [])) != 1):
            self.send_error(403)
            return
        source_key = None
        try:
            size = int(self.headers['Content-Length'])
            if not 0 < size <= 8192:
                raise ValueError('size')
            raw = self._read_bulk_body(size)
            if len(raw) != size:
                raise ValueError('truncated')
            data = json.loads(raw, object_pairs_hook=backup_object)
            allowed = {'session': {'action', 'capability'},
                       'preview': {'action', 'capability', 'paths', 'finished'},
                       'start': {'action', 'capability', 'preview', 'key'},
                       'status': {'action', 'capability', 'job'},
                       'cancel': {'action', 'capability', 'job'}}
            if not isinstance(data, dict) or data.get('action') not in allowed or set(data) != allowed[data['action']]:
                raise ValueError('fields')
            if not isinstance(data['capability'], str) or not re.fullmatch('[0-9a-f]{0,64}', data['capability']):
                raise ValueError('capability')
            message = {key: data[key] for key in allowed[data['action']]}
            for key in ('preview', 'key', 'job'):
                if key in message and (not isinstance(message[key], str) or not re.fullmatch('[0-9a-f]{32}', message[key])):
                    raise ValueError('binding')
            if data['action'] == 'preview':
                if data['finished'] is not True:
                    raise ValueError('confirmation')
                paths = backup_paths(data['paths'])
                files, observations = [], {}
                for path in paths:
                    self._check()
                    with ExitStack() as stack:
                        fd = backup_open(path, stack)
                        info = os.fstat(fd)
                        if info.st_size < 0:
                            raise ValueError('size')
                        files.append({'path': path, 'size': info.st_size})
                        observations[path] = download_metadata(info)
                if sum(f['size'] for f in files) > 128 * 1024 * 1024:
                    raise ValueError('size')
                with BACKUP_SOURCE_LOCK:
                    now = time.monotonic()
                    for old in list(BACKUP_SOURCES):
                        if BACKUP_SOURCES[old]['expires'] < now:
                            del BACKUP_SOURCES[old]
                    if len(BACKUP_SOURCES) >= 32:
                        raise ValueError('capacity')
                    source_key = secrets.token_hex(32)
                    BACKUP_SOURCES[source_key] = {'expires': now + 720, 'observations': observations}
                message = {'action': 'preview', 'capability': data['capability'], 'files': files,
                           'finished': True, 'source': source_key}
            code, result = backup_rpc(message)
            if source_key and code != 200:
                with BACKUP_SOURCE_LOCK:
                    BACKUP_SOURCES.pop(source_key, None)
        except (OSError, ValueError, TypeError, KeyError, UnicodeError):
            code, result = 503, {'category': 'backup-unavailable'}
            if source_key:
                with BACKUP_SOURCE_LOCK:
                    BACKUP_SOURCES.pop(source_key, None)
        self.backup_reply(code, result)

    def backup_source(self):
        started = False
        try:
            if self.headers.get_all('Host') != ['127.0.0.1:8092']:
                raise ValueError('host')
            key = self.headers.get('X-CloudStick-Source', '')
            path = unquote(self.path.removeprefix('/api/backup-source/'))
            if self.path != '/api/backup-source/' + quote(path, safe='/'):
                raise ValueError('path')
            with BACKUP_SOURCE_LOCK:
                record = BACKUP_SOURCES.get(key)
                if not record or record['expires'] <= time.monotonic():
                    raise ValueError('expired')
                expected = record['observations'].get(path)
                if expected is None:
                    raise ValueError('scope')
            with ExitStack() as stack:
                fd = backup_open(path, stack)
                if download_metadata(os.fstat(fd)) != expected:
                    raise ValueError('changed')
                def finalize():
                    # This finite observation window ends before the last body
                    # bytes are released, not at a later undetectable HTTP EOF.
                    if os.read(fd, 1) or download_metadata(os.fstat(fd)) != expected:
                        raise ValueError('changed')
                    if download_metadata(os.fstat(fd)) != expected:
                        raise ValueError('changed')

                if expected[6] == 0:
                    finalize()  # A zero-length response is complete at headers.
                self.connection.settimeout(2)
                self.send_response(200)
                self.send_header('Content-Length', str(expected[6]))
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                started = True
                remaining = expected[6]
                while remaining:
                    if time.monotonic() >= record['expires']:
                        raise ValueError('expired')
                    chunk = os.read(fd, min(65536, remaining))
                    if not chunk or download_metadata(os.fstat(fd)) != expected:
                        raise ValueError('changed')
                    remaining -= len(chunk)
                    if remaining == 0:
                        finalize()
                    self.wfile.write(chunk)
        except (OSError, ValueError):
            if not started:
                self.send_error(403)
        finally:
            self.close_connection = True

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
    def bulk_download(self):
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

                    configured = (
                        rc == 0
                        and "https://cloudstick.invalid" in config
                        and "Funnel on" in config
                    )

                    results.append({
                        "name": "Funnel endpoint",
                        "status": "Configured" if configured
                                  else "Not verified",
                        "ok": configured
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

                        result = {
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
                        "<!doctype html><html><head>"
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
                        '<footer>CloudStick V8.2 · Read-only USB access</footer></main>'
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
    import threading

    class LocalControlHandler(Handler):
        def do_GET(self):
            if self.path.startswith('/api/backup-source/'):
                self.backup_source()
                return
            super().do_GET()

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

        def do_GET(self):
            self._check()
            if not auth(self):
                return
            self._check()
            super().do_GET()

        def do_POST(self):
            self._check()
            if not auth(self):
                return
            self._check()

            if self.path == '/api/backup':
                self.backup_post()
                return

            if self.path != "/api/bulk-download":
                self.send_error(
                    403, "Remote maintenance disabled"
                )
                return

            super().do_POST()

        def do_HEAD(self):
            self._check()
            if not auth(self):
                return
            self._check()
            self.send_error(405)

    public_server = PublicHTTPServer(
        ("127.0.0.1", 8091), ProtectedPublicHandler
    )

    local_server = HTTPServer(
        ("127.0.0.1", 8092), LocalControlHandler
    )

    worker = threading.Thread(
        target=local_server.serve_forever,
        daemon=True
    )
    worker.start()

    public_server.serve_forever()
