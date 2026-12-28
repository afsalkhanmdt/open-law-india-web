"""Shared server-rendered components. All record text is escaped at the boundary."""
import datetime as dt
import re
from html import escape as esc
from urllib.parse import quote

PATHS = {
 "Home":"M3 10l9-8 9 8v11h-6v-7H9v7H3z",
 "Laws":"M3 8l9-5 9 5H3m2 3v7m5-7v7m4-7v7m5-7v7M2 21h20",
 "Proposals":"M13 3H4v18h16v-9M8 13l10-10 3 3-10 10-4 1z",
 "Updates":"M3 4h14v16H5a2 2 0 01-2-2zM17 9h4v9a2 2 0 01-2 2h-2M7 8h6m-6 4h6m-6 4h4",
 "More":"M3 6h18M3 12h18M3 18h18",
 "Privacy":"M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM9 11l2 2 4-4",
 "Education":"M2 9l10-5 10 5-10 5zM6 11v6q6 5 12 0v-6m4-2v7",
 "Healthcare":"M12 21L3 12C-2 5 7 0 12 7c5-7 14-2 9 5zM9 12h6m-3-3v6",
 "Employment":"M3 7h18v13H3zM8 7V4h8v3M3 12q9 3 18 0M12 12v3",
 "Consumer Rights":"M4 7h16l1 14H3zM8 9V6a4 4 0 018 0v3",
 "All Topics":"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
 "Search":"M18 10.5a7.5 7.5 0 11-15 0 7.5 7.5 0 0115 0zm-2 5.5 5 5",
 "Bookmark":"M6 3h12v18l-6-4-6 4z",
 "Share":"M21 5a3 3 0 1 0-6 0 3 3 0 0 0 6 0M9 12a3 3 0 1 0-6 0 3 3 0 0 0 6 0M21 19a3 3 0 1 0-6 0 3 3 0 0 0 6 0M8.7 10.5l6.6-4M8.7 13.5l6.6 4",
 "Back":"M20 12H4l7-7m-7 7 7 7",
 "Arrow":"M4 12h16l-7-7m7 7-7 7",
 "Comment":"M4 4h16v13H9l-5 4zM8 9h8m-8 4h5",
 "Layers":"M12 3 2 8l10 5 10-5-10-5zM2 12l10 5 10-5M2 16l10 5 10-5",
 "Pin":"M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0zM12 7a3 3 0 1 0 0 6 3 3 0 1 0 0-6",
 "Calendar":"M3 5h18v16H3zM7 2v6m10-6v6M3 10h18",
 "FilePlus":"M14 2H5v20h14V7zM14 2v5h5M12 11v7m-3-3h6",
 "Check":"M4 12l5 5L20 6",
 "Clock":"M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20zM12 6v6l4 2",
 "Minus":"M5 12h14",
 "People":"M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8M22 21v-2a4 4 0 0 0-3-4M16 3a4 4 0 0 1 0 8",
 "Alert":"M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20zM12 7v6m0 4h.01",
 "External":"M13 3h8v8m0-8L10 14M10 3H3v18h18v-7",
 "History":"M3 12a9 9 0 1 0 3-7M3 3v6h6M12 7v5l4 2",
 "Compare":"M7 3v18M17 3v18M3 7l4-4 4 4M13 17l4 4 4-4",
 "Document":"M14 2H5v20h14V7zM14 2v5h5M8 12h8M8 16h8",
 "Checklist":"M3 6l2 2 4-4M12 6h9M3 12l2 2 4-4M12 12h9M3 18l2 2 4-4M12 18h9"
}
TOPICS=list(PATHS)[5:11]

def icon(name):
    return f'<svg aria-hidden="true" class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="{PATHS[name]}"/></svg>'

def nav():
    links=''.join(f'<a href="{url}">{icon(name)}{name}</a>' for name,url in zip(list(PATHS)[:4],['/','/laws/','/proposals/','/recent/']))
    return f'<nav class="primary" aria-label="Main">{links}<button aria-expanded="false" aria-controls="sidebar" id="more-nav">{icon("More")}More</button></nav>'

def toolbar(label,url):
    return f"""<div class="tools"><a href="{url}">{icon('Back')}{label}</a>
    <button id="bookmark" aria-label="Bookmark" aria-pressed="false">{icon('Bookmark')}</button>
    <button class="share" aria-label="Share">{icon('Share')}</button></div><div role="status" id="feedback"></div>"""

SEARCH=f"""<form class="find global" role="search" action="/search/">
<input type="search" name="q" aria-label="Search laws, rights and issues" placeholder="Search laws, rights and issues." maxlength="120">
<button aria-label="Search">{icon('Search')}</button></form>"""

def topics():
    return '<div class="topics">'+''.join(f'<a href="/search/{"?q="+quote(t) if t!="All Topics" else ""}">{icon(t)}{t}</a>' for t in TOPICS)+'</div>'

def human(value):
    for fmt,display in [('%Y-%m-%d','%d %b %Y'),('%Y-%m','%B %Y')]:
        try:return dt.datetime.strptime(value,fmt).strftime(display).lstrip('0')
        except ValueError:pass
    return value or 'Date unknown'

# Plain-language reading aids for the three source drafts.
GUIDES={
 1:("Software providers would have to investigate serious security flaws and help people harmed by misuse.",
    "If a flaw exposed your data, you could receive a warning and help seeking compensation.",
    "Earlier confidential reports could give providers time to protect users.",
    "How could a researcher prove they reported a flaw on time if nobody replied?",
    ["Report verified critical flaws confidentially within 72 hours, with exceptions.","Investigate reports and warn affected users when required.","Protect good-faith research and pursue remedies for victims."]),
 2:("This draft aims to prevent violence against people who choose their own partner, including across caste or faith.",
    "You or someone you know could seek protection against threats made in the name of family honour.",
    "Dedicated rules could help authorities recognise threats earlier.",
    "How can someone ask for help without disclosing their location to those threatening them?",
    ["Prevent crimes committed in the name of honour.","Set out how those crimes would be investigated and tried."]),
 3:("States could set deadlines for public services and make applications easier to track.",
    "You could check who handles your request and when to expect a decision.",
    "Published deadlines and audits could make repeated delays easier to challenge.",
    "Could a fast-track option leave people in the ordinary queue waiting longer?",
    ["Name responsible officers and set service standards.","Offer tracking and help centres.","Provide for deemed approval and expedited service."])
}

def ballot(key,url):
    return f"""<div class="ballot" data-ballot="{esc(key)}" role="group" aria-label="Vote on this proposal">
    <div class="actions">
    <button type="button" disabled data-choice="1" aria-pressed="false" aria-label="Upvote" title="Upvote"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:middle;pointer-events:none"><path d="M6.5 10H3a1 1 0 0 0-1 1v9a1 1 0 0 0 1 1h3.5V10Zm0 0C9 8 11 5 11.5 2c2.6 0 3.5 2 3 4.5L14 9h5.5a2.4 2.4 0 0 1 2.35 2.9l-1.6 7.2a2.5 2.5 0 0 1-2.45 1.9h-7.3l-4-1.2"/></svg> <span>–</span></button>
    <button type="button" disabled data-choice="-1" aria-pressed="false" aria-label="Downvote" title="Downvote"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:middle;pointer-events:none"><path transform="rotate(180 12 12)" d="M6.5 10H3a1 1 0 0 0-1 1v9a1 1 0 0 0 1 1h3.5V10Zm0 0C9 8 11 5 11.5 2c2.6 0 3.5 2 3 4.5L14 9h5.5a2.4 2.4 0 0 1 2.35 2.9l-1.6 7.2a2.5 2.5 0 0 1-2.45 1.9h-7.3l-4-1.2"/></svg> <span>–</span></button></div>
    <small role="status"></small><button type="button" hidden data-retry>Reload totals</button>
    <a class="counts" href="{esc(url)}#discussion">{icon('Comment')}<span data-comments>Join the discussion</span></a>
    <noscript>Enable JavaScript to vote.</noscript></div>"""

def cards(records):
    items=''
    for key,url,name,p,guide in records:
        items+=f"""<article class="panel"><small class="stamp">Open for discussion</small>
        <h3><a href="{esc(url)}">{esc(name)}{icon('Arrow')}</a></h3><p>{esc(guide[0])}</p>
        {ballot(key,url)}</article>"""
    return '<div class="grid">'+items+'</div>' if items else '<p>No open drafts at present.</p>'

def draft_fields(rendered):
    """Group consecutive bold metadata labels, retaining escaped inline links."""
    def group(match):
        parts=re.split(r'<strong>([^<>:]{1,90}):</strong>',match[1])
        if parts[0].strip() or len(parts)<5:
            return match[0]
        return '<dl class="draft-fields">'+''.join(
            '<dt>'+label+'</dt><dd>'+value.strip()+'</dd>'
            for label,value in zip(parts[1::2],parts[2::2]))+'</dl>'
    return re.sub(r'<p>(.*?)</p>',group,rendered,flags=re.S)

def proposal(record,others,text,markdown,discussion):
    key,url,name,p,(intro,impact,benefit,concern,points)=record
    links=list(dict.fromkeys(re.findall(r'\]\((https://[^\s)]+)\)',text)))
    pdf=next((s for s in links if s.endswith('.pdf')),None) if p['number'] in (2,3) else None
    labels={url:label.strip() for label,url in re.findall(r'\[([^\]\n]+)\]\((https://[^\s)]+)\)',text)}
    source=''.join(f'<a class="source reference-row" href="{esc(s)}"><span><strong>{esc(labels.get(s) or "Reference "+str(i))}</strong><small>{esc(s.split("/")[2])}</small></span>{icon("External")}</a>' for i,s in enumerate(links,1))
    full=f'<a class="btn" href="{esc(pdf)}">Read complete draft (PDF)</a>' if pdf else ''
    day,kind=p['timing']
    return toolbar('Proposals','/proposals/')+f"""
    <h1>{esc(name)}</h1><small>{esc(kind)} · {esc(human(day))}</small>
    <p class="stamp">Open for discussion · Citizen draft · No legal force</p>
    <section class='tldr'><h2>In simple terms</h2><p>{esc(intro)}</p><a href="#discussion">Join the discussion ↓</a></section>
    <h2 class="proposal-heading">{icon("People")}How could this affect you?</h2><p>{esc(impact)}</p>
    <h2 class="proposal-heading">Potential benefits and concerns</h2><div class="proposal-point benefit">{icon("Check")}<div><strong>Potential benefit</strong><p>{esc(benefit)}</p></div></div><div class="proposal-point concern">{icon("Alert")}<div><strong>Potential concern</strong><p>{esc(concern)}</p></div></div>
    {ballot(key,url)}
    <p class="vote-note">Informal poll · One vote per browser. Comments are optional.</p>
    <h2 class="proposal-heading">{icon("Checklist")}Key provisions</h2><ul class="provisions">{''.join('<li>'+esc(s)+'</li>' for s in points)}</ul>
    <button class="proposal-action" data-stance="Amendment">{icon("Proposals")}Suggest a clause amendment</button>
    <details class="proposal-disclosure" id="draft"><summary>{icon("Document")}Full legislative draft{' (PDF) and background' if pdf else ''}</summary>{full}{draft_fields(markdown(text))}</details>
    <details class="proposal-disclosure"><summary>{icon("External")}Sources and references ({len(links)})</summary><p>Independent proposal. Sources below provide context and authorship.</p>{source or 'No external sources listed.'}</details>
    <details class="proposal-disclosure"><summary>{icon("History")}Revision history</summary><a class="reference-row" href="{esc(p['html_url'])}/commits"><span>{icon("History")}View dated revisions</span>{icon("External")}</a><a class="reference-row" href="{esc(p['html_url'])}/files"><span>{icon("Compare")}Compare changes</span>{icon("External")}</a></details>
    {discussion(key)}
    <h2>Related proposals</h2>{cards(others[:3])}"""

def feed(events,pages):
    items=''
    for day,title,url,event in events:
        region,_,status=event.partition(' · ')
        title=title.removeprefix('India: ')
        # Preserve official title casing; normalize all-caps titles for display only.
        if title.isupper():
            title=title.title()
            title=re.sub(r"\b(And|Of|For|In|To|The)\b",lambda m:m[0].lower(),title)
            title=re.sub(r"\b(Gst|Cgst|Igst|Ut|Nct)\b",lambda m:m[0].upper(),title)
        title=title[:1].upper()+title[1:]
        status=status.replace('Negatived','Rejected').replace('Introduced','Introduced for consideration')
        state_icon="Check" if status.lower().startswith(("passed","assented","notified","enacted")) else "FilePlus" if status.lower().startswith("introduced") else "Minus" if status.lower().startswith(("withdrawn","rejected")) else "Clock"
        desc=re.sub(r"\bDepartment department\b","Department",pages[url][2])
        short=desc[:155].rsplit(' ',1)[0]+'…' if len(desc)>155 else desc
        items+=f"""<article data-region="{esc(region)}"><div class="feed-meta"><small>{icon("Calendar")}{esc(human(day))} · {esc(region)}</small><small class="feed-state">{icon(state_icon)}{esc(status)}</small></div>
        <h3><a href="{esc(url)}"><span>{esc(title)}</span><span class="feed-chevron" aria-hidden="true">›</span></a></h3><p>{esc(short)}</p></article>"""
    return '<div class="timeline">'+items+'</div>'

def recent_court_links():
    if __package__:
        from .recent_judgments import LATEST, judgment_item
    else:
        from recent_judgments import LATEST, judgment_item
    if not LATEST:
        return ""
    links = "".join(judgment_item(details, url) for details,url in LATEST)
    return ('<h2>Recent court judgments</h2><div class="listing">'+links+
            '</div><a class="btn outline recent-judgments-link" href="/laws/courts/recent/">All recent judgments '+icon("Arrow")+'</a>')

def home(records,latest):
    return f"""<section class="hero"><h1>Law belongs to the people.</h1>
    <p>Understand India's laws. Discuss changes. Help shape better laws.</p>{SEARCH}
    <div class="actions"><a class="btn" href="/proposals/">Explore public proposals {icon('Arrow')}</a>
    <a class="btn outline" href="/issues/">Raise a public issue</a></div></section>
    <h2>Explore by topic</h2>{topics()}
    <h2>Proposals open for discussion</h2>{cards(records[:3])}
    <h2>Latest legislative updates</h2>{latest}<a class="btn outline" href="/recent/">All updates {icon('Arrow')}</a>{recent_court_links()}"""

def updates(timeline):
    return f"""<h1>Legislative updates</h1><p class="feed-intro">Track recent bills and citizen proposals.</p><p class="feed-note">Selected records, newest first. Coverage is incomplete.</p>
    <div class="actions" id="filters"><button aria-pressed="true">{icon("Layers")}All</button><button>{icon("Laws")}Central</button><button>{icon("Pin")}My State</button><button>{icon("Proposals")}Proposals</button>
    <select hidden aria-label="Choose your state" id="state"><option value="">Choose a state</option></select></div>
    <div role="status" id="feed-status"></div>"""+timeline+"""<button hidden id="load">Load more</button>
    <p class="registers"><a href="https://sansad.in/ls/legislation/bills">Parliament register</a> <a href="https://prsindia.org/bills/states">State bill index</a></p>"""
