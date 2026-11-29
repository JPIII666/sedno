"""Krok 4: generuje statyczną stronę HTML (folder site/).

Wygląd jest w CSS poniżej (zmienne kolorów na górze). Strona działa bez
żadnych bibliotek; jedyne zewnętrzne zasoby to fonty Google i ikonki serwisów.
"""
import datetime as dt
import html
import os
from zoneinfo import ZoneInfo

import strona_odwolania
import strona_politycy
import strona_rada
import strona_zrodlo
import ustawienia as U
import zasoby
import zgloszenia

PL = ZoneInfo("Europe/Warsaw")
e = html.escape
NAZWA = "Sedno"  # robocza nazwa serwisu – zmień, gdy wybierzesz własną

_FONTY = [zasoby.LINK_ZDALNY]  # podmieniane na lokalne fonty w generuj()

CSS = """
/* Układ: górny pasek, wyróżniona historia na całą szerokość, reszta w siatce 2 kolumn. */
:root{
  --bg:#f3f5f8; --surface:#ffffff; --surface-2:#eef1f6; --ink:#0f1729; --ink-2:#465169; --ink-3:#636c81;
  --line:#e1e6ee; --accent:#2346d8; --accent-soft:#e6ebff;
  --ok:#0f8a5f; --ok-soft:#ddf4ea; --rep:#b7791f; --rep-soft:#fbf0dc; --dis:#c2413b; --dis-soft:#fbe5e3;
  --shadow:0 1px 2px rgba(15,23,41,.05),0 6px 24px rgba(15,23,41,.06);
  --f-head:"Schibsted Grotesk","Inter",system-ui,sans-serif; --f-body:"Inter",system-ui,-apple-system,"Segoe UI",sans-serif;
  --f-mono:"JetBrains Mono",ui-monospace,Menlo,monospace;
  color-scheme:light dark;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#0b0f17; --surface:#131925; --surface-2:#1a2231; --ink:#eef1f7; --ink-2:#aab3c5; --ink-3:#8a93a6;
  --line:#242d3d; --accent:#7f9bff; --accent-soft:#1c2647;
  --ok:#3ccf91; --ok-soft:#10301f; --rep:#e9b45a; --rep-soft:#342812; --dis:#f07a72; --dis-soft:#3a1a18;
  --shadow:0 1px 2px rgba(0,0,0,.4),0 8px 28px rgba(0,0,0,.35); color-scheme:dark}}
:root[data-theme="light"]{color-scheme:light}
:root[data-theme="dark"]{
  --bg:#0b0f17; --surface:#131925; --surface-2:#1a2231; --ink:#eef1f7; --ink-2:#aab3c5; --ink-3:#8a93a6;
  --line:#242d3d; --accent:#7f9bff; --accent-soft:#1c2647;
  --ok:#3ccf91; --ok-soft:#10301f; --rep:#e9b45a; --rep-soft:#342812; --dis:#f07a72; --dis-soft:#3a1a18;
  --shadow:0 1px 2px rgba(0,0,0,.4),0 8px 28px rgba(0,0,0,.35); color-scheme:dark}

*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:0.9375rem/1.6 var(--f-body);-webkit-font-smoothing:antialiased;font-size-adjust:from-font}
a{color:inherit}
.wrap{max-width:1120px;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0rem));padding-right:max(16px,env(safe-area-inset-right,0rem))}

/* Górny pasek */
.top{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 82%,transparent);backdrop-filter:saturate(1.4) blur(14px);
  -webkit-backdrop-filter:saturate(1.4) blur(14px);border-bottom:1px solid var(--line)}
.top .wrap{display:flex;align-items:center;gap:24px;height:60px}
.logo{display:flex;align-items:center;gap:10px;text-decoration:none;font:800 1.3125rem/1 var(--f-head);letter-spacing:-.02em}
.logo svg{width:28px;height:28px}
.tabs{display:flex;gap:4px;margin-left:auto}
.tabs a{text-decoration:none;color:var(--ink-2);font-weight:500;font-size:0.875rem;padding:7px 12px;border-radius:999px}
.tabs a:hover{background:var(--surface-2);color:var(--ink)}
.tabs a[aria-current]{background:var(--ink);color:var(--bg)}
.cta{display:inline-block;background:var(--ink);color:var(--bg);font-weight:600;text-decoration:none;padding:12px 20px;border-radius:999px;border:1px solid transparent}
.cta:hover{opacity:.9;text-decoration:underline}
/* Przełącznik działów: Media i Politycy to osobne części serwisu, każda z własnym menu */
.switch{flex:none;display:flex;gap:2px;padding:3px;border-radius:999px;background:var(--surface-2);border:1px solid var(--line)}
.switch a{text-decoration:none;color:var(--ink-2);font-weight:500;font-size:0.875rem;line-height:1.2;padding:6px 14px;border-radius:999px;border:1px solid transparent;white-space:nowrap}
.switch a:hover{color:var(--ink)}
.switch a[aria-current]{background:var(--surface);color:var(--ink);font-weight:700;border-color:var(--ink-3)}

/* Nagłówek strony */
.intro{padding-block:36px 20px;display:flex;flex-wrap:wrap;align-items:end;justify-content:space-between;gap:16px}
.intro h1{margin:0;font:800 clamp(1.75rem,1.2rem + 2vw,2.75rem)/1.05 var(--f-head);letter-spacing:-.03em;text-wrap:balance;max-width:18ch}
.intro p{margin:10px 0 0;color:var(--ink-2);max-width:56ch}
.date{font:600 0.75rem/1 var(--f-mono);color:var(--ink-3);text-transform:uppercase;letter-spacing:.08em}
.legend{display:flex;flex-wrap:wrap;gap:8px}
.notice{display:flex;gap:10px;align-items:flex-start;background:var(--surface);border:1px solid var(--line);border-radius:14px;
  padding:12px 14px;font-size:0.84375rem;color:var(--ink-2);margin-bottom:12px}
.notices{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,20rem),1fr));gap:12px;margin-bottom:12px}
.notices .notice{margin:0}
.notice b{color:var(--ink)}
.notice .dot{flex:none;width:8px;height:8px;border-radius:50%;background:var(--rep);margin-top:7px}

/* Etykiety statusu */
.pill{display:inline-flex;align-items:center;gap:6px;font:600 0.75rem/1 var(--f-body);padding:6px 10px;border-radius:999px;white-space:nowrap}
.pill svg{width:13px;height:13px}
.p-ok{background:var(--ok-soft);color:var(--ok)} .p-rep{background:var(--rep-soft);color:var(--rep)} .p-dis{background:var(--dis-soft);color:var(--dis)}

/* Siatka historii */
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;padding-block:12px 56px}
.story{background:var(--surface);border:1px solid var(--line);border-radius:20px;box-shadow:var(--shadow);padding:24px;
  display:flex;flex-direction:column;gap:18px;min-width:0}
.story.lead{grid-column:1/-1;display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:28px 36px;padding:30px}
.story.lead .side{display:flex;flex-direction:column;gap:18px;min-width:0}
.story.lead h2{font-size:clamp(1.5rem,1.2rem + 1vw,2rem)}
.meta{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;font-size:0.8125rem;color:var(--ink-3)}
.meta .ago{font:600 0.75rem/1 var(--f-mono);text-transform:uppercase;letter-spacing:.06em;color:var(--accent)}
.story h2{margin:0;font:700 1.3125rem/1.22 var(--f-head);letter-spacing:-.015em;text-wrap:balance}

/* Pasek zgodności źródeł */
.meter{display:flex;flex-direction:column;gap:8px}
.meter-top{display:flex;justify-content:space-between;gap:12px;font-size:0.78125rem;color:var(--ink-3)}
.meter-top strong{color:var(--ink);font-weight:600}
.bar{display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--surface-2);gap:2px}
.bar i{display:block;height:100%}
.bar .b-ok{background:var(--ok)} .bar .b-rep{background:var(--rep)} .bar .b-dis{background:var(--dis)}

/* Ikonki źródeł */
.faces{display:flex;align-items:center}
.face{width:28px;height:28px;border-radius:50%;background:var(--surface);border:2px solid var(--surface);box-shadow:0 0 0 1px var(--line);
  margin-left:-7px;display:grid;place-items:center;overflow:hidden;font:700 0.6875rem/1 var(--f-head);color:var(--ink-2)}
.face:first-child{margin-left:0}
.face{position:relative}.face img,.hf img{position:absolute;inset:0;margin:auto;width:18px;height:18px;border-radius:3px;background:var(--surface)}
.hf{position:relative;width:20px;height:20px;border-radius:6px;background:var(--surface-2);display:grid;place-items:center;font:700 0.625rem/1 var(--f-head);color:var(--ink-2);flex:none}
.hf img{width:16px;height:16px}

/* Fakty */
.facts{list-style:none;margin:0;padding:0;display:flex;flex-direction:column}
.fact{display:grid;grid-template-columns:24px minmax(0,1fr);gap:10px;padding:12px 0;border-top:1px solid var(--line)}
.fact:first-child{border-top:0;padding-top:0}
.ico{width:22px;height:22px;border-radius:7px;display:grid;place-items:center;margin-top:1px}
.ico svg{width:13px;height:13px}
.i-ok{background:var(--ok-soft);color:var(--ok)} .i-rep{background:var(--rep-soft);color:var(--rep)} .i-dis{background:var(--dis-soft);color:var(--dis)}
.fact p{margin:0;font-size:0.9375rem;line-height:1.5}
.fact.rep p{color:var(--ink-2)}
.flag{display:inline-flex;margin:6px 6px 0 0;font:600 0.71875rem/1 var(--f-body);padding:4px 8px;border-radius:999px;background:var(--surface-2);color:var(--rep);text-decoration:none}
.report{font-size:0.75rem;color:var(--ink-3);text-decoration:none;margin-left:2px}.report:hover{color:var(--ink);text-decoration:underline}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.chip{display:inline-flex;align-items:center;gap:6px;text-decoration:none;font-size:0.75rem;color:var(--ink-2);background:var(--surface-2);
  border-radius:8px;padding:3px 4px 3px 6px;max-width:100%}
.chip a.art{display:inline-flex;align-items:center;gap:6px;color:inherit;text-decoration:none;min-width:0}
.chip a.art:hover{color:var(--ink);text-decoration:underline}
a.score,a.big-score{text-decoration:none}a.score:hover,a.big-score:hover{border-color:var(--accent);color:var(--accent)}
:is(td,th) small.crit{display:block;color:var(--ink-3);font-size:0.75rem;margin-top:3px}
.chip img{width:14px;height:14px;border-radius:3px;flex:none}
.chip span.n{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.score{font:600 0.65625rem/1 var(--f-mono);padding:3px 5px;border-radius:5px;background:var(--surface);color:var(--ink-3);border:1px solid var(--line)}
.score.hi{color:var(--ok)} .score.mid{color:var(--rep)} .score.lo{color:var(--dis)}
.versions{display:flex;flex-direction:column;gap:8px;margin-top:8px}
.version{background:var(--surface-2);border-radius:10px;padding:9px 11px;font-size:0.875rem}
.version .chips{margin-top:6px}

/* Rozwijane sekcje */
details.more{border-top:1px solid var(--line);padding-top:12px}
details.more+details.more{border-top:0;padding-top:0}
details.more summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:8px;font-weight:600;font-size:0.84375rem;color:var(--accent)}
details.more summary::-webkit-details-marker{display:none}
details.more summary::after{content:"";width:7px;height:7px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;
  transform:rotate(45deg) translateY(-2px);transition:transform .15s}
details.more[open] summary::after{transform:rotate(225deg) translateY(-2px)}
.quotes{list-style:none;margin:12px 0 4px;padding:0;display:flex;flex-direction:column;gap:8px}
.quotes li{font-size:0.875rem;color:var(--ink-2);padding:8px 12px;border-radius:10px;background:var(--surface-2)}
.quotes q{font-style:italic;text-decoration:line-through;text-decoration-color:color-mix(in srgb,var(--dis) 60%,transparent);text-decoration-thickness:1.5px}
.quotes small{display:block;color:var(--ink-3);margin-top:2px;font-size:0.75rem}
.heads{list-style:none;margin:12px 0 4px;padding:0;display:flex;flex-direction:column}
.heads li{display:grid;grid-template-columns:20px minmax(0,1fr);gap:10px;padding:9px 0;border-top:1px solid var(--line)}
.heads li:first-child{border-top:0}
.heads .hf{margin-top:1px}
.heads a{text-decoration:none;font-weight:500;font-size:0.875rem;line-height:1.4}
.heads a:hover{text-decoration:underline}
.heads small{display:flex;gap:8px;align-items:center;color:var(--ink-3);font-size:0.75rem;margin-top:3px}

/* Tabela źródeł */
.toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:14px}
.search{flex:1 1 260px;font:inherit;font-size:1rem;padding:10px 14px;border-radius:12px;border:1px solid var(--ink-3);background:var(--surface);color:var(--ink)}
.search:focus{outline:2px solid var(--accent);outline-offset:1px}
.tablewrap{background:var(--surface);border:1px solid var(--line);border-radius:18px;overflow-x:auto;box-shadow:var(--shadow);margin-bottom:56px}
table{width:100%;border-collapse:collapse;font-size:0.875rem;min-width:640px}
th,td{text-align:left;padding:12px 16px;border-bottom:1px solid var(--line);vertical-align:middle}
tr:last-child :is(td,th){border-bottom:0}
th{font:600 0.6875rem/1 var(--f-mono);text-transform:uppercase;letter-spacing:.08em;color:var(--ink-3);background:var(--surface-2)}
:is(td,th) .src{display:flex;gap:10px;align-items:center}

:is(td,th) .src small{display:block;color:var(--ink-3);font-size:0.75rem}
.big-score{font:600 0.8125rem/1 var(--f-mono);padding:5px 8px;border-radius:7px;background:var(--surface-2);color:var(--ink-3);font-variant-numeric:tabular-nums}
.rss{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--line)}
.rss.on{background:var(--ok)}

footer{border-top:1px solid var(--line);padding-block:24px 40px;color:var(--ink-3);font-size:0.8125rem}
footer .wrap{display:flex;flex-wrap:wrap;gap:8px 24px;justify-content:space-between}
a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:6px}

/* Metodologia */
.doc{display:grid;grid-template-columns:200px minmax(0,1fr);gap:40px;align-items:start;padding-bottom:56px}
.toc{position:sticky;top:84px;display:flex;flex-direction:column;gap:2px;font-size:0.875rem}
.toc a{text-decoration:none;color:var(--ink-2);padding:7px 12px;border-radius:10px;border-left:2px solid var(--line)}
.toc a:hover{color:var(--ink);background:var(--surface-2)}
.doc-body{display:flex;flex-direction:column;gap:20px;min-width:0}
.block{background:var(--surface);border:1px solid var(--line);border-radius:20px;box-shadow:var(--shadow);padding:28px;scroll-margin-top:80px;min-width:0}
.block h2{margin:0 0 10px;font:700 1.5rem/1.2 var(--f-head);letter-spacing:-.015em}
.block>p{margin:0 0 16px;color:var(--ink-2);max-width:68ch}
.block .note{font-size:0.84375rem;color:var(--ink-3);margin:16px 0 0}
.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.card{background:var(--surface-2);border-radius:14px;padding:16px 18px}
.card h3{margin:0 0 4px;font:700 1rem/1.3 var(--f-head)}
.card p{margin:0;font-size:0.875rem;color:var(--ink-2)}
.weights{display:flex;gap:4px;margin:4px 0 18px;font-size:0.8125rem}
.weights div{border-radius:10px;padding:10px 12px;background:var(--accent-soft);color:var(--ink-2);min-width:0}
.weights div:nth-child(2){background:color-mix(in srgb,var(--accent) 22%,var(--surface))}
.weights div:nth-child(3){background:var(--accent);color:var(--bg)}
.weights b{display:block;font:700 1.375rem/1.1 var(--f-mono)}
.block .tablewrap{box-shadow:none;margin:0;border-radius:14px}
tr.grp td{font:600 0.6875rem/1 var(--f-mono);text-transform:uppercase;letter-spacing:.08em;color:var(--accent);background:var(--surface-2);padding-block:10px}
td.w{font:600 0.875rem/1 var(--f-mono);font-variant-numeric:tabular-nums}
.formula{font:500 1.0625rem/1.4 var(--f-mono);background:var(--surface-2);border-radius:12px;padding:16px 18px;overflow-x:auto;margin-bottom:16px}
.tiers{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.tier{display:flex;gap:14px;align-items:flex-start;border-radius:14px;padding:14px 16px;background:var(--surface-2)}
.tier .range{flex:none;font:600 0.8125rem/1 var(--f-mono);padding:7px 9px;border-radius:8px;background:var(--surface)}
.tier p{margin:2px 0 0;font-size:0.84375rem;color:var(--ink-2)}
.t-hi .range{color:var(--ok)}.t-mid .range{color:var(--rep)}.t-lo .range{color:var(--dis)}.t-vlo .range{color:var(--ink-3)}
.steps{margin:0;padding:0;list-style:none;counter-reset:s;display:flex;flex-direction:column;gap:14px}
.steps li{counter-increment:s;display:grid;grid-template-columns:32px minmax(0,1fr);gap:12px;color:var(--ink-2)}
.steps li::before{content:counter(s);width:28px;height:28px;border-radius:50%;background:var(--ink);color:var(--bg);display:grid;place-items:center;font:700 0.8125rem/1 var(--f-mono)}
.steps b{color:var(--ink)}
.status-list{display:flex;flex-direction:column;gap:8px;margin-top:10px;font-size:0.875rem}
.status-list .pill{margin-right:6px}
.defs{display:grid;grid-template-columns:140px minmax(0,1fr);gap:12px 20px;margin:0}
.defs dt{font-weight:600}.defs dd{margin:0;color:var(--ink-2)}
@media (max-width:53.75em){
  .doc{grid-template-columns:minmax(0,1fr)}
  .toc{position:static;flex-direction:row;flex-wrap:wrap;gap:6px}
  .toc a{border-left:0;background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:0.8125rem}
  .cards,.tiers{grid-template-columns:minmax(0,1fr)}
  .block{padding:20px}
  .defs{grid-template-columns:minmax(0,1fr);gap:2px}.defs dd{margin-bottom:10px}
  .weights{flex-direction:column}.weights div{flex:none!important}
}
@media (max-width:53.75em){
  .grid{grid-template-columns:minmax(0,1fr)}
  .story.lead{grid-template-columns:minmax(0,1fr);padding:22px}
  .story{padding:20px}
}
@media (max-width:32.5em){
  /* Menu na telefonie: logo w pierwszym rzędzie, zakładki pod nim na całą szerokość */
  .top .wrap{flex-wrap:wrap;height:auto;gap:8px;padding-block:10px}
  .logo{font-size:1.125rem}.logo svg{width:24px;height:24px}
  .switch{margin-left:auto}.switch a{padding:5px 12px;font-size:0.8125rem}
  .block{scroll-margin-top:120px}
  .tabs{flex:1 1 100%;margin-left:0;gap:2px;padding:3px;background:var(--surface-2);border-radius:999px;
    overflow-x:auto;scrollbar-width:none;overscroll-behavior-x:contain}
  .tabs::-webkit-scrollbar{display:none}
  .tabs a{flex:1 1 auto;text-align:center;white-space:nowrap;padding:7px 5px;font-size:0.8125rem}
  /* Gdy zakładki się nie mieszczą, brzeg z ukrytymi zakładkami zanika, żeby było widać, że można przewinąć */
  .tabs{--fade-size:2rem;scroll-padding-inline:var(--fade-size);
    mask:linear-gradient(#000,#000) no-clip subtract,
      linear-gradient(to right,#000,transparent) 0 0/var(--fade-start) 100% no-repeat no-clip,
      linear-gradient(to right,transparent,#000) 100% 0/var(--fade-end) 100% no-repeat no-clip}
  @supports (animation-timeline:scroll()){
    .tabs{animation:tabs-fade-start linear both,tabs-fade-end linear both;animation-timeline:scroll(self inline);
      animation-range:0 var(--fade-size),calc(100% - var(--fade-size)) 100%}
  }
  .tabs.more-start{--fade-start:var(--fade-size)}.tabs.more-end{--fade-end:var(--fade-size)}
}
@property --fade-start{syntax:"<length>";inherits:false;initial-value:0px}
@property --fade-end{syntax:"<length>";inherits:false;initial-value:0px}
@keyframes tabs-fade-start{to{--fade-start:var(--fade-size)}}
@keyframes tabs-fade-end{from{--fade-end:var(--fade-size)}}

/* Dostępność */
.vh{position:absolute!important;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}
.skip{position:absolute;left:max(16px,env(safe-area-inset-left,0px));top:-100px;z-index:20;background:var(--ink);color:var(--bg);
  padding:10px 16px;border-radius:10px;font-weight:600;text-decoration:none}
.skip:focus{top:12px}
main:focus{outline:none}
.toolbar label{flex-basis:100%;font-size:0.8125rem;font-weight:600;color:var(--ink-2)}
.tablewrap:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
th[scope="row"]{font:500 0.875rem/1.45 var(--f-body);text-transform:none;letter-spacing:normal;color:var(--ink);background:none}
/* Tabela źródeł na wąskim ekranie: wiersze jako karty */
.tablewrap.stack{container-type:inline-size}
@container (width < 40em){
  .stack table{min-width:0}
  .stack table,.stack tbody,.stack tr,.stack th,.stack td{display:block}
  .stack thead{display:none}
  .stack tr{padding:12px 16px;border-bottom:1px solid var(--line)}
  .stack tr:last-child{border-bottom:0}
  .stack th[scope="row"],.stack td{padding:3px 0;border:0}
  .stack td[data-label]::before{content:attr(data-label) ": ";font:600 0.6875rem/1.4 var(--f-mono);text-transform:uppercase;letter-spacing:.06em;color:var(--ink-3)}
}
/* Tryb wysokiego kontrastu (Windows): kolory zastępuje system, więc stan pokazujemy ramką */
@media (forced-colors: active){
  .pill,.score,.big-score,.grade,.ico,.chip,.tabs a,.story,.block,.notice,.tablewrap,.search,.switch{border:1px solid CanvasText}
  .switch a[aria-current]{outline:2px solid Highlight}
  .tabs a[aria-current]{outline:2px solid Highlight}
  .bar i{forced-color-adjust:none}
  .bar .b-ok{background:Highlight}.bar .b-rep{background:GrayText}.bar .b-dis{background:CanvasText}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""

IKONY = {
    "ok": '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 8.5l3 3 6-7"/></svg>',
    "rep": '<svg viewBox="0 0 16 16" fill="currentColor"><circle cx="8" cy="8" r="3.2"/></svg>',
    "dis": '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M5 3v10M11 3v10"/></svg>',
}
LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="var(--ink)"/>'
        '<path d="M9 16.5l4.5 4.5L23 11" fill="none" stroke="var(--bg)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')

JS = """<script>
// Na wąskim ekranie menu da się przewinąć w bok: pokaż od razu bieżącą zakładkę
var akt=document.querySelector('.tabs [aria-current]');if(akt&&akt.parentNode.scrollWidth>akt.parentNode.clientWidth)akt.parentNode.scrollLeft=akt.offsetLeft-akt.parentNode.offsetLeft-akt.parentNode.clientWidth/2+akt.offsetWidth/2;
// Przeglądarki bez animacji sterowanych przewijaniem: zanikanie brzegów włącza IntersectionObserver
(function(){
  var t=document.querySelector('.tabs');
  if(!t||!window.IntersectionObserver||(window.CSS&&CSS.supports('animation-timeline','scroll()')))return;
  var a=t.firstElementChild,b=t.lastElementChild;
  var o=new IntersectionObserver(function(es){es.forEach(function(x){
    t.classList.toggle(x.target===a?'more-start':'more-end',x.intersectionRatio<1)})},
    {root:t,threshold:1,rootMargin:'1px'});
  o.observe(a);o.observe(b);
})();
(function(){
  // Czas względny ("3 godziny temu") liczony w przeglądarce, z polską odmianą z Intl
  var rtf=new Intl.RelativeTimeFormat('pl',{numeric:'auto'}),now=Date.now()/1000;
  document.querySelectorAll('time[data-ts]').forEach(function(el){
    var d=+el.dataset.ts-now,a=Math.abs(d);
    el.title=el.textContent;
    el.textContent=a<3600?rtf.format(Math.round(d/60),'minute'):a<86400?rtf.format(Math.round(d/3600),'hour'):rtf.format(Math.round(d/86400),'day');
  });
  var q=document.getElementById('szukaj');
  if(q)q.addEventListener('input',function(){
    var v=q.value.toLowerCase(),root=q.closest('.block')||document;
    root.querySelectorAll('tbody tr').forEach(function(r){r.hidden=v&&r.textContent.toLowerCase().indexOf(v)<0});
  });
})();
</script>"""


def _img(domena):
    """Lokalna ikonka serwisu (pobrana przy budowaniu) albo nic – wtedy widać literę."""
    src = zasoby.ikonka(domena)
    return f'<img src="{e(src)}" alt="" width="16" height="16" loading="lazy" decoding="async" onerror="this.remove()">' if src else ""


def _czas(ts):
    return dt.datetime.fromtimestamp(ts, PL).strftime("%d.%m, %H:%M")


def _score(z, klasa="score"):
    """Ocena źródła jako odnośnik do jego podstrony."""
    href = strona_zrodlo.plik(z["id"])
    if z["wynik"] is None:
        return f'<a class="{klasa}" href="{href}" aria-label="{e(z["nazwa"])}: brak oceny, szczegóły" title="Źródło nie ma jeszcze oceny rzetelności">?</a>'
    w = z["wynik"]
    poziom = "hi" if w >= U.PROG_WYSOKI else "mid" if w >= U.PROG_UMIARKOWANY else "lo"
    t = " (próbna)" if z["tymczasowa"] else ""
    return f'<a class="{klasa} {poziom}" href="{href}" aria-label="{e(z["nazwa"])}: ocena {w:.0f} na 100{t}, szczegóły" title="Ocena rzetelności{t}: zobacz szczegóły">{w:.0f}</a>'


def _chips(nry, hist, zrodla):
    out = []
    for nr in nry:
        a = hist["artykuly"][nr - 1]
        z = zrodla[a["zrodlo_id"]]
        ag = f' · za {e(a["agencja"])}' if a["agencja"] else ""
        out.append(f'<span class="chip"><a class="art" href="{e(a["link"])}" target="_blank" rel="noopener" title="{e(a["tytul"])}">'
                   f'{_img(z["domena"])}<span class="n">{e(z["nazwa"])}{ag}</span></a>{_score(z)}</span>')
    return '<div class="chips">' + "".join(out) + "</div>"


def _zglos(tresc, h, watpliwosci):
    """Znacznik otwartej wątpliwości przy fakcie i link do zgłoszenia nowej."""
    w = watpliwosci.get(zgloszenia.norm(tresc))
    znak = (f'<a class="flag" href="{e(w["url"])}" target="_blank" rel="noopener" title="Sprawdzamy do {e(w["termin"])}">'
            f'zgłoszona wątpliwość · {e(w["numer"])}</a>' if w else "")
    # Każdy link prowadzi gdzie indziej, więc nazwa dostępna zawiera też treść faktu (nie same „zgłoś wątpliwość”).
    krotko = tresc if len(tresc) <= 80 else tresc[:77] + "…"
    return (f'{znak}<a class="report" href="{e(zgloszenia.link_watpliwosci(tresc, h["tytul"]))}" target="_blank" '
            f'rel="noopener" aria-label="zgłoś wątpliwość: {e(krotko)}" '
            'title="Uważasz, że to nieprawda? Zgłoś z dowodem">zgłoś wątpliwość</a>')


def _historia(h, zrodla, wyrozniona, watpliwosci=None):
    watpliwosci = watpliwosci or {}
    uzyte = [a for a in h["artykuly"] if a["dotyczy"]]
    wlasciciele = {zrodla[a["zrodlo_id"]]["grupa"] for a in uzyte}
    n_ok = sum(t["status"] == "potwierdzone" for t in h["twierdzenia"])
    n_rep = len(h["twierdzenia"]) - n_ok
    n_dis = len(h["sprzecznosci"])
    razem = max(1, n_ok + n_rep + n_dis)

    fakty = []
    for t in h["twierdzenia"]:
        k = "ok" if t["status"] == "potwierdzone" else "rep"
        tytul = "Potwierdzone przez niezależne źródła" if k == "ok" else "Podaje tylko jedno niezależne źródło"
        fakty.append(f'<li class="fact {k}"><span class="ico i-{k}" title="{tytul}" aria-hidden="true">{IKONY[k]}</span>'
                     f'<div><p><span class="vh">{"Potwierdzone" if k == "ok" else "Zgłaszane"}: </span>{e(t["tresc"])}</p>{_chips(t["artykuly"], h, zrodla)}{_zglos(t["tresc"], h, watpliwosci)}</div></li>')
    for s in h["sprzecznosci"]:
        wersje = "".join(f'<div class="version">{e(w["tresc"])}{_chips(w["artykuly"], h, zrodla)}</div>'
                         for w in s["wersje"] if w["artykuly"])
        fakty.append(f'<li class="fact dis"><span class="ico i-dis" title="Źródła podają różne wersje" aria-hidden="true">{IKONY["dis"]}</span>'
                     f'<div><p><strong>Sporne:</strong> {e(s["czego_dotyczy"])}</p><div class="versions">{wersje}</div>'
                     f'{_zglos(s["czego_dotyczy"], h, watpliwosci)}</div></li>')

    twarze = "".join(f'<span class="face" title="{e(zrodla[a["zrodlo_id"]]["nazwa"])}">'
                     f'{e(zrodla[a["zrodlo_id"]]["nazwa"][:1])}{_img(zrodla[a["zrodlo_id"]]["domena"])}</span>' for a in uzyte[:7])
    licznik = f'<strong>{n_ok}</strong> potwierdzone · {n_rep} zgłaszane' + (f' · {n_dis} sporne' if n_dis else "")
    meter = (f'<div class="meter"><div class="meter-top"><span>{licznik}</span><span>{len(wlasciciele)} niezależnych właścicieli</span></div>'
             f'<div class="bar" role="img" aria-label="{n_ok} potwierdzonych, {n_rep} zgłaszanych, {n_dis} spornych faktów">'
             f'<i class="b-ok" style="width:{100*n_ok/razem:.1f}%"></i><i class="b-rep" style="width:{100*n_rep/razem:.1f}%"></i>'
             f'<i class="b-dis" style="width:{100*n_dis/razem:.1f}%"></i></div></div>')

    opinie = ""
    if h["opinie"]:
        lis = "".join(f'<li><q>{e(o["tresc"])}</q><small>{e(zrodla[h["artykuly"][o["artykul"] - 1]["zrodlo_id"]]["nazwa"])}</small></li>'
                      for o in h["opinie"] if 1 <= o["artykul"] <= len(h["artykuly"]))
        opinie = (f'<details class="more"{" open" if wyrozniona else ""}><summary>Odfiltrowane opinie i oceny ({len(h["opinie"])})</summary>'
                  f'<ul class="quotes" role="list">{lis}</ul></details>')
    naglowki = "".join(
        f'<li><span class="hf">{e(zrodla[a["zrodlo_id"]]["nazwa"][:1])}{_img(zrodla[a["zrodlo_id"]]["domena"])}</span><div>'
        f'<a href="{e(a["link"])}" target="_blank" rel="noopener">{e(a["tytul"])}</a>'
        f'<small>{e(zrodla[a["zrodlo_id"]]["nazwa"])} {_score(zrodla[a["zrodlo_id"]])}</small></div></li>' for a in uzyte)
    otwarte = " open" if wyrozniona else ""
    media = (f'<details class="more"{otwarte}><summary>Tytuły w mediach ({len(uzyte)})</summary>'
             f'<ul class="heads" role="list">{naglowki}</ul></details>')

    glowa = (f'<div class="meta"><time class="ago" datetime="{dt.datetime.fromtimestamp(h["czas"], PL).isoformat()}" data-ts="{int(h["czas"])}">{_czas(h["czas"])}</time>'
             f'<span class="faces">{twarze}</span><span>{len(uzyte)} artykułów</span></div>'
             f'<h2>{e(h["tytul"])}</h2>{meter}')
    lista = f'<ul class="facts" role="list">{"".join(fakty)}</ul>'
    if wyrozniona:
        return (f'<article class="story lead"><div class="side">{glowa}{lista}</div>'
                f'<div class="side">{media}{opinie}</div></article>')
    return f'<article class="story">{glowa}{lista}{opinie}{media}</article>'


MENU = {
    "media": (("index.html", "Historie"), ("zrodla.html", "Źródła"), ("rada.html", "Rada"),
              ("odwolania.html", "Odwołania"), ("metodologia.html", "Metodologia"), ("zbadaj.html", "Zbadaj news")),
    "politycy": (("politycy.html#jak", "Jak sprawdzamy"), ("politycy.html#wyniki", "Wyniki"), ("politycy.html#symetria", "Symetria"),
                 ("politycy.html#baza", "Baza kont"), ("politycy.html#skad", "Skąd wpisy")),
}
DZIALY = (("media", "index.html", "Media"), ("politycy", "politycy.html", "Politycy"))


def _strona(tytul, aktywna, tresc, wygenerowano, dzial="media"):
    zakladki = "".join(f'<a href="{h}"{" aria-current=\"page\"" if h == aktywna else ""}>{n}</a>' for h, n in MENU[dzial])
    przelacznik = "".join(f'<a href="{h}"{" aria-current=\"true\"" if d == dzial else ""}>{n}</a>' for d, h, n in DZIALY)
    menu_nazwa = "Politycy" if dzial == "politycy" else "Media"
    return f"""<!doctype html><html lang="pl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light dark"><meta name="text-scale" content="scale">
<title>{e(tytul)}</title>
{_FONTY[0]}<style>{CSS}</style></head><body>
<a class="skip" href="#tresc">Przejdź do treści</a>
<header class="top"><div class="wrap"><a class="logo" href="index.html" aria-label="{NAZWA}, strona główna">{LOGO}<span>{NAZWA}</span></a><nav class="switch" aria-label="Dział serwisu">{przelacznik}</nav><nav class="tabs" aria-label="{menu_nazwa}">{zakladki}</nav></div></header>
<main class="wrap" id="tresc" tabindex="-1">{tresc}</main>
<footer><div class="wrap"><span>Zaktualizowano {wygenerowano}. Prototyp.</span>
<span>Fakty wyciąga model AI ({e(U.MODEL)}). O statusie decyduje jawna reguła, nie AI.</span></div></footer>
{JS}</body></html>"""


def _uwagi(tymczasowe, demo):
    out = ""
    if tymczasowe:
        out += ('<div class="notice"><span class="dot"></span><div><b>Oceny źródeł są w przygotowaniu.</b> '
                f'Źródło bez oceny ma znak „?” i przy liczeniu statusu jest traktowane jak {U.WYNIK_ZASTEPCZY} pkt. '
                'Dziś „potwierdzone” znaczy więc „podane przez co najmniej dwóch niezależnych właścicieli mediów”.</div></div>')
    if demo:
        out += ('<div class="notice"><span class="dot"></span><div><b>Dane demonstracyjne.</b> Prawdziwe artykuły z RSS '
                'z 28.11.2026, fakty wyciągnięte jednorazowo dla pokazu.</div></div>')
    if out:
        out = '<div class="notices">' + out + '</div>'

    return out


def generuj(historie, zrodla, tymczasowe, demo=False):
    os.makedirs(U.KATALOG_STRONY, exist_ok=True)
    _FONTY[0] = zasoby.fonty()
    zasoby.ikonki(z["domena"] for z in zrodla.values() if z["domena"])
    teraz = dt.datetime.now(PL).strftime("%d.%m.%Y, %H:%M")
    dzis = dt.datetime.now(PL)
    miesiace = "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia".split()
    data = f"{dzis.day} {miesiace[dzis.month - 1]} {dzis.year}"

    legenda = (f'<div class="legend"><span class="pill p-ok">{IKONY["ok"]}Potwierdzone</span>'
               f'<span class="pill p-rep">{IKONY["rep"]}Zgłaszane</span><span class="pill p-dis">{IKONY["dis"]}Sporne</span></div>')
    intro = (f'<section class="intro"><div><div class="date">{data}</div><h1>Fakty, na które zgadzają się niezależne źródła</h1>'
             '<p>Łączymy artykuły o tym samym wydarzeniu i pokazujemy, co potwierdzają media różnych właścicieli. '
             'Opinie i oceny odkładamy na bok, ale możesz je zobaczyć. Masz konkretny news? <a href="zbadaj.html">Zbadaj go</a>.</p></div>' + legenda + "</section>")

    posortowane = sorted(historie, key=lambda h: (-len(h["twierdzenia"]) - 2 * len(h["sprzecznosci"]), -h["czas"]))
    watpliwosci = zgloszenia.otwarte_watpliwosci(zgloszenia.wczytaj())
    karty = [_historia(h, zrodla, i == 0, watpliwosci) for i, h in enumerate(posortowane)]
    if not karty:
        karty = ['<div class="notice">Brak historii opisanych przez kilka niezależnych źródeł w tym przebiegu.</div>']
    tresc = intro + _uwagi(tymczasowe, demo) + f'<div class="grid">{"".join(karty)}</div>'
    with open(os.path.join(U.KATALOG_STRONY, "index.html"), "w", encoding="utf-8") as f:
        f.write(_strona(f"Fakty dnia – {NAZWA}", "index.html", tresc, teraz))

    wiersze = []
    for z in sorted(zrodla.values(), key=lambda z: (z["wynik"] is None, -(z["wynik"] or 0), z["nazwa"])):
        dowody = ""
        wiersze.append(
            f'<tr><th scope="row"><div class="src"><span class="hf">{e(z["nazwa"][:1])}{_img(z["domena"])}</span><div><a href="{strona_zrodlo.plik(z["id"])}">{e(z["nazwa"])}</a>'
            f'<small>{e(z["domena"])}</small></div></div></th><td data-label="Ocena">{_score(z, "big-score")}{dowody}</td>'
            f'<td data-label="Właściciel">{e(z["wlasciciel"])}</td><td data-label="Forma własności">{e(z["forma_wlasnosci"])}</td>'
            f'<td data-label="RSS"><span class="rss{" on" if z["rss_url"] else ""}" aria-hidden="true"></span> {"tak" if z["rss_url"] else "nie"}</td></tr>')
    tresc = ('<section class="intro"><div><div class="date">Baza źródeł</div><h1>Kto pisze i jak rzetelnie</h1>'
             '<p>Wynik 0–100 mierzy pracę z faktami, nie poglądy. Media jednego właściciela liczą się przy potwierdzaniu jako jedno źródło.</p>'
             '</div></section>' + _uwagi(tymczasowe, False) +
             '<div class="toolbar"><label for="szukaj">Szukaj źródła lub właściciela</label>'
             '<input id="szukaj" class="search" type="search" autocomplete="off"></div>'
             '<div class="tablewrap stack" tabindex="0" role="region" aria-labelledby="cap-zrodla"><table>'
             '<caption id="cap-zrodla" class="vh">Źródła, ich oceny rzetelności i właściciele</caption><thead><tr>'
             '<th scope="col">Źródło</th><th scope="col">Ocena</th><th scope="col">Właściciel</th>'
             '<th scope="col">Forma własności</th><th scope="col">RSS</th></tr></thead><tbody>' + "".join(wiersze) + "</tbody></table></div>")
    with open(os.path.join(U.KATALOG_STRONY, "zrodla.html"), "w", encoding="utf-8") as f:
        f.write(_strona(f"Źródła i oceny – {NAZWA}", "zrodla.html", tresc, teraz))

    with open(os.path.join(U.KATALOG_STRONY, "rada.html"), "w", encoding="utf-8") as f:
        f.write(_strona(f"Rada nadzorcza – {NAZWA}", "rada.html", strona_rada.tresc(), teraz))

    with open(os.path.join(U.KATALOG_STRONY, "odwolania.html"), "w", encoding="utf-8") as f:
        f.write(_strona(f"{NAZWA} – odwołania", "odwolania.html", strona_odwolania.tresc(), teraz))

    with open(os.path.join(U.KATALOG_STRONY, "politycy.html"), "w", encoding="utf-8") as f:
        f.write(_strona(f"Politycy na X – {NAZWA}", "politycy.html",
                        f'<style>{strona_rada.CSS}</style>' + strona_politycy.tresc(), teraz, dzial="politycy"))

    with open(os.path.join(U.KATALOG, "tresci", "metodologia.html"), encoding="utf-8") as f:
        tresc = f.read()
    with open(os.path.join(U.KATALOG_STRONY, "metodologia.html"), "w", encoding="utf-8") as f:
        f.write(_strona(f"Metodologia – {NAZWA}", "metodologia.html", tresc, teraz))

    with open(os.path.join(U.KATALOG, "tresci", "zbadaj.html"), encoding="utf-8") as f:
        tresc = f.read().replace("{FORMULARZ}", f"https://github.com/{U.REPO}/issues/new?template=badanie.yml&amp;title=%5BBadanie%5D+")
    with open(os.path.join(U.KATALOG_STRONY, "zbadaj.html"), "w", encoding="utf-8") as f:
        f.write(_strona(f"Zbadaj news – {NAZWA}", "zbadaj.html", tresc, teraz))

    # Podstrona każdego źródła (ocena kryterium po kryterium)
    import csv
    with open(U.PLIK_ZRODLA, encoding="utf-8") as f:
        surowe = {r["id"]: r for r in csv.DictReader(f)}
    oceny_k = strona_zrodlo.wczytaj_kryteria()
    for z in zrodla.values():
        w = dict(surowe.get(z["id"], {}))
        w["data_oceny"] = z.get("data_oceny", "")
        tresc = f'<style>{strona_rada.CSS}</style>' + strona_zrodlo.tresc(z, zrodla, oceny_k, historie, _img, w)
        with open(os.path.join(U.KATALOG_STRONY, strona_zrodlo.plik(z["id"])), "w", encoding="utf-8") as f:
            f.write(_strona(f"{z['nazwa']}: ocena rzetelności – {NAZWA}", "zrodla.html", tresc, teraz))
