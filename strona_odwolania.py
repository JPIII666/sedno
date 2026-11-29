"""Podstrona "Odwołania": publiczny rejestr odwołań i wątpliwości (z dane/zgloszenia.json).

Pokazuje wszystkie zgłoszenia, także odrzucone i zamknięte bez dowodu, bo to też są decyzje.
Loginów czytelników nie pokazujemy, tylko rodzaj zgłaszającego.
"""
import html

import ustawienia as U
import zgloszenia as Z

e = html.escape

CSS = """
/* Rejestr odwołań */
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:10px;margin:0 0 16px}
.stat{background:var(--surface-2);border-radius:14px;padding:12px 14px}
.stat b{display:block;font:800 1.625rem/1.1 var(--f-head)}.stat span{font-size:0.8125rem;color:var(--ink-2)}
.actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}
.btn{display:inline-flex;align-items:center;gap:6px;font:600 0.875rem/1 var(--f-body);padding:10px 14px;border-radius:10px;
  background:var(--ink);color:var(--surface);text-decoration:none}
.btn.ghost{background:var(--surface-2);color:var(--ink)}
.btn:hover{opacity:.9}
td.st,td.w,td:first-child a{white-space:nowrap}
td small{display:block;color:var(--ink-3);font-size:0.75rem;margin-top:3px}
.late{color:var(--dis);font-weight:600}
"""


def _stan(w):
    if w["stan"] == "rozstrzygnięte":
        k = "ok" if w["decyzja"] == "uwzględnione" else "rep" if "częściowo" in w["decyzja"] else "dis"
        return f'<span class="pill p-{k}">{e(w["decyzja"])}</span>'
    if w["stan"] == "przekroczony termin":
        return '<span class="late">przekroczony termin</span>'
    return e(w["stan"])


def _czego(w):
    if w["typ"] == "odwolanie":
        return f'{e(w["zrodlo"])}<small>{e(w["kryterium"])}</small>'
    return f'„{e(w["twierdzenie"][:160])}”<small>{e(w["historia"][:100])}</small>'


def _wynik(w):
    return f'{e(w["wynik_przed"])} → {e(w["wynik_po"])}' if w["wynik_przed"] else "–"


def tresc():
    wpisy = Z.wczytaj()
    otwarte = [w for w in wpisy if w["otwarte"]]
    rozstrz = [w for w in wpisy if w["stan"] == "rozstrzygnięte"]
    uwzgl = [w for w in rozstrz if w["decyzja"] != "odrzucone"]
    po_terminie = [w for w in wpisy if w["stan"] == "przekroczony termin"]

    intro = ('<section class="intro"><div><div class="date">Odwołania</div><h1>Każde zgłoszenie i każda decyzja</h1>'
             '<p>Media i czytelnicy mogą odwołać się od oceny źródła albo zgłosić wątpliwość co do faktu. '
             'Pokazujemy wszystkie zgłoszenia, także odrzucone, razem z uzasadnieniem.</p></div></section>')

    mail = (f'<a class="btn ghost" href="mailto:{e(U.EMAIL_ZGLOSZEN)}?subject=Odwołanie%20Sedno">Napisz maila (bez konta GitHub)</a>'
            if U.EMAIL_ZGLOSZEN else "")
    jak = ('<section class="block"><h2>Jak zgłosić</h2><p>Zgłoszenie dotyczy jednego kryterium albo jednego faktu i musi mieć '
           'link do publicznego dowodu. Wątpliwość co do faktu rozstrzygamy w '
           f'{U.TERMIN_DNI["watpliwosc"]} dni, odwołanie od oceny w {U.TERMIN_DNI["odwolanie"]} dni. Rada agentów ocenia ponownie '
           'tylko to, co zaskarżono, a decyzję zatwierdza człowiek. '
           '<a href="metodologia.html#odwolania">Pełne zasady</a>.</p><div class="actions">'
           f'<a class="btn" href="https://github.com/{U.REPO}/issues/new?template=odwolanie.yml">Odwołaj się od oceny źródła</a>'
           f'<a class="btn" href="https://github.com/{U.REPO}/issues/new?template=watpliwosc.yml">Zgłoś wątpliwość co do faktu</a>'
           f'{mail}</div><p class="note">Formularze są na GitHubie (potrzebne darmowe konto). Przy każdym źródle i fakcie '
           'na stronie jest też link, który wypełnia część pól za Ciebie.</p></section>')

    staty = (f'<div class="stats"><div class="stat"><b>{len(wpisy)}</b><span>wszystkich zgłoszeń</span></div>'
             f'<div class="stat"><b>{len(otwarte)}</b><span>w toku</span></div>'
             f'<div class="stat"><b>{len(uwzgl)}</b><span>uwzględnionych w całości lub części</span></div>'
             f'<div class="stat"><b>{len(po_terminie)}</b><span>po terminie</span></div></div>')

    if wpisy:
        wiersze = "".join(
            f'<tr><td><a href="{e(w["url"])}" target="_blank" rel="noopener">{e(w["numer"])}</a><small>{e(Z.TYPY[w["typ"]][1])}</small></td>'
            f'<td>{_czego(w)}</td><td>{e(w["kto"])}</td><td class="w">{e(w["data"])}<small>termin {e(w["termin"])}</small></td>'
            f'<td class="st">{_stan(w)}</td><td class="w">{_wynik(w)}</td><td class="why">{e(w["uzasadnienie"]) or "–"}</td></tr>'
            for w in wpisy)
        tabela = ('<div class="tablewrap"><table><caption class="vh">Rejestr odwołań i wątpliwości, od najnowszych</caption><thead><tr><th scope="col">Numer</th><th scope="col">Czego dotyczy</th><th scope="col">Kto zgłasza</th>'
                  '<th scope="col">Data</th><th scope="col">Stan</th><th scope="col">Wynik</th><th scope="col">Uzasadnienie</th></tr></thead><tbody>'
                  + wiersze + '</tbody></table></div>')
    else:
        tabela = '<p class="note">Nie ma jeszcze żadnych zgłoszeń.</p>'

    rejestr = f'<section class="block"><h2>Rejestr</h2>{staty}</section>{tabela}'
    return f'<style>{CSS}</style>{intro}<div class="doc-body" style="padding-bottom:56px">{jak}{rejestr}</div>'
