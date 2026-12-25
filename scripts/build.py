#!/usr/bin/env python3
"""Build a crawlable, bounded snapshot of the public law archive for GitHub Pages."""
import concurrent.futures as cf
import datetime as dt
import html
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import time
import urllib.parse as up
import urllib.request as ur
import xml.etree.ElementTree as ET

if __package__:
    from . import civic
else:
    import civic

ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/"dist"
SITE="https://openlawindia.org"
REPO="afsalkhanmdt/open-law-india"
GH="https://github.com/"+REPO
API="https://api.github.com/repos/"+REPO
RAW="https://raw.githubusercontent.com/"
CATS=[("constitution","Constitution"),("central/acts","Central Acts"),("central/amending-acts","Amending Acts"),("central/gazette","Central Gazette"),("central/ordinances","Ordinances"),("states","State laws"),("union-territories","Union territories"),("regulators","Regulations"),("courts","Court judgments"),("tribunals","Tribunal orders")]
NOTICE="Independent archive: coverage is incomplete and may not reflect the latest amendments, commencement dates or law currently in force. Verify against official sources."
STAMP=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
E=html.escape
PAGES={}
EVENTS=[]
SEARCH=civic.SEARCH
def discussion(topic):
    return """<section id="discussion" class="community" data-topic="%s"><h2>Public discussion</h2><p>Which clause would you change, who would it affect and what wording would you suggest?</p></section>"""%E(topic)

ROUTES={}
FAILURES=[]
CATEGORY_SUMMARIES={"laws/constitution":"The Constitution is India's supreme law. It establishes how the country is governed, divides powers between institutions and governments, protects fundamental rights, and sets out duties and principles for public policy. All other laws must comply with it.","laws/central/acts":"Central Acts are laws enacted by Parliament. They regulate matters within Parliament's legislative authority, including criminal law, taxation, commerce and other public affairs. Their applicability and commencement depend on the individual law.","laws/central/amending-acts":"Amending Acts change existing laws by adding, replacing or removing provisions. Read them alongside the original Act and later amendments to understand the applicable law.","laws/central/gazette":"The Gazette of India is an official publication used to announce government notifications, rules, orders and other legal instruments. Publication and effective dates may differ.","laws/central/ordinances":"Ordinances are temporary laws issued by the President under constitutional conditions when both Houses of Parliament are not in session together. They have the force of law but are subject to parliamentary approval and constitutional time limits.","laws/states":"State laws are legislation enacted by state legislatures on matters within their constitutional authority, such as public health, land and local government. Applicability varies by state and law.","laws/union-territories":"Union territories have distinct administrative and legislative arrangements under the Constitution. This collection contains legal documents applicable to those territories.","laws/regulators":"Regulations are detailed legal requirements made by authorised regulatory bodies under powers granted by legislation. They explain how regulated activities must be conducted.","laws/courts":"Court judgments explain how courts resolve disputes and interpret laws. Their legal significance depends on the court, the issues decided and subsequent legal developments.","laws/tribunals":"Tribunals are specialised bodies that decide disputes in particular areas of law. Their orders explain the outcome and reasoning in individual cases.","laws":"Indian law includes the Constitution, legislation, delegated rules and regulations, and judicial decisions. Browse these categories to understand the legal framework and find original documents.","proposals":"Citizen proposals are public drafts suggesting new laws or amendments. They are open for discussion and are not enacted legislation."}
PLAIN_SUMMARIES={"laws/constitution/art-014.md":"Everyone in India is entitled to equality before the law and equal legal protection. The government cannot deny these protections to any person.","laws/constitution/art-015.md":"The government cannot discriminate against citizens solely because of religion, race, caste, sex or birthplace. Citizens also have protection against such discrimination in access to specified public facilities. Special measures for women, children, disadvantaged groups and economically weaker sections are permitted under the conditions in this article.","laws/constitution/art-016.md":"Citizens have equal opportunity in government employment. Discrimination on specified grounds is prohibited. The article also permits certain residence requirements, reservations for inadequately represented groups, and up to 10% reservation for eligible economically weaker sections, subject to its conditions.","laws/constitution/art-017.md":"Untouchability is abolished. Practising it or imposing restrictions arising from it is forbidden and punishable under law.","laws/constitution/art-018.md":"The State cannot grant titles other than military or academic distinctions. Indian citizens cannot accept foreign state titles. Additional restrictions apply to foreign gifts, offices and benefits received by people holding positions of profit or trust under the State.","laws/constitution/art-019.md":"Indian citizens have six freedoms: expression, peaceful unarmed assembly, association, movement, residence and profession or business. These freedoms are not absolute; laws may impose reasonable restrictions on the specific grounds listed in the article.","laws/constitution/art-020.md":"Nobody can be convicted for an act that was not an offence when committed, or receive a greater penalty than applied then. A person cannot be prosecuted and punished twice for the same offence, or forced to testify against themselves when accused.","laws/constitution/art-021.md":"Every person has a constitutional right to life and personal liberty. The State cannot take these away except through a procedure established by law.","laws/constitution/art-021-a.md":"The State must provide free and compulsory education to every child aged six to fourteen, in the manner prescribed by law.","laws/constitution/art-022.md":"People arrested generally have the right to know why, consult a lawyer and be brought before a magistrate within 24 hours, excluding travel time. Different rules apply to enemy aliens and preventive detention, which has separate safeguards and exceptions.","laws/constitution/art-023.md":"Human trafficking and forced labour are prohibited and punishable by law. The State may require compulsory service for public purposes, but cannot impose it through discrimination solely on the specified grounds.","laws/constitution/art-024.md":"Children under fourteen cannot be employed in factories, mines or other hazardous work. This article addresses hazardous employment specifically; other laws may provide wider protections.","laws/constitution/art-025.md":"Everyone has freedom of conscience and may profess, practise and spread their religion, subject to public order, morality, health and other fundamental rights. The State may regulate associated secular activities and enact social reform measures.","laws/constitution/art-032.md":"People can approach the Supreme Court to enforce fundamental rights. The Court can issue appropriate orders and writs, including orders addressing unlawful detention. This right can be suspended only as provided by the Constitution."}


PLAIN_SUMMARIES.update({"laws/constitution/art-026.md":"Religious denominations can establish religious and charitable institutions, manage religious affairs, own property and administer it according to law. These rights are subject to public order, morality and health.","laws/constitution/art-027.md":"Nobody can be compelled to pay a tax whose proceeds are specifically set aside to promote or maintain a particular religion or denomination.","laws/constitution/art-028.md":"Fully State-funded educational institutions generally cannot provide religious instruction, with an exception for certain trusts or endowments. State-recognised or aided institutions cannot compel participation in religious instruction or worship without the required consent.","laws/constitution/art-029.md":"Citizens with a distinct language, script or culture have the right to preserve it. State-maintained or aided educational institutions cannot deny admission solely on grounds of religion, race, caste or language.","laws/constitution/art-030.md":"Religious and linguistic minorities may establish and administer educational institutions of their choice. Government aid cannot be denied solely because of minority management, and compulsory property acquisition must not undermine this right.","laws/constitution/art-031-a.md":"Certain laws concerning land acquisition, property management, corporate restructuring and mineral rights receive protection from challenges under Articles 14 and 19. Conditions include presidential assent for relevant state laws and market-value compensation for specified personally cultivated land.","laws/constitution/art-031-b.md":"This article gives laws listed in the Ninth Schedule special protection against fundamental-rights challenges. That protection is not unlimited under subsequent Supreme Court rulings; the archived wording alone does not establish immunity from judicial review.","laws/constitution/art-031-c.md":"This provision concerns protection for certain laws implementing Directive Principles against challenges under Articles 14 and 19. The archived wording must be read with Supreme Court decisions limiting its scope, particularly to laws implementing Article 39(b) and (c).","laws/constitution/art-033.md":"Parliament may restrict fundamental rights of specified armed forces, public-order forces, intelligence personnel and related communications staff to ensure discipline and proper performance of duties.","laws/constitution/art-034.md":"Parliament may enact laws protecting people from liability for certain acts connected with restoring order where martial law was in force, or validating specified actions taken under martial law.","laws/constitution/art-035.md":"Only Parliament may legislate on certain matters specified in the fundamental-rights chapter and prescribe punishments for acts declared offences there. Relevant earlier laws may continue until Parliament changes them.","laws/constitution/art-036.md":"For the Directive Principles of State Policy, the term State generally has the same meaning as in the fundamental-rights chapter.","laws/constitution/art-037.md":"Directive Principles guide government policy and lawmaking. Although courts cannot directly enforce them, the Constitution treats them as fundamental to governance.","laws/constitution/art-038.md":"The government should promote social, economic and political justice and work to reduce inequalities in income, status, facilities and opportunities across people, regions and occupations.","laws/constitution/art-039.md":"Government policy should promote adequate livelihoods, fair distribution of resources, prevention of harmful wealth concentration, equal pay for equal work, worker protection and healthy development of children.","laws/constitution/art-039-a.md":"The government should ensure equal access to justice and provide free legal aid so that financial hardship or other disabilities do not prevent citizens from obtaining justice.","laws/constitution/art-040.md":"The government should establish village panchayats and give them sufficient powers to operate as units of local self-government.","laws/constitution/art-041.md":"Within its economic capacity and development, the government should provide for work, education and public assistance in circumstances such as unemployment, old age, sickness and disability.","laws/constitution/art-042.md":"The government should provide fair and humane working conditions and maternity relief.","laws/constitution/art-043.md":"The government should work towards employment, living wages, decent living standards and leisure opportunities for workers, and encourage rural cottage industries."})

def encoded(path):
    return up.quote(path,safe="/")

CACHE=ROOT/".source-cache"
def cached_text(namespace,key,ttl,loader):
    path=CACHE/namespace/(hashlib.sha256(key.encode()).hexdigest()+".txt")
    if path.is_file() and time.time()-path.stat().st_mtime<ttl:
        return path.read_text(encoding="utf-8")
    value=loader()
    path.parent.mkdir(parents=True,exist_ok=True)
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as tmp:
        tmp.write(value)
    os.replace(tmp.name,path)
    return value

def get(url,as_json=False):
    headers={"User-Agent":"OpenLawIndia-Pages/1.0","Accept":"application/vnd.github+json" if as_json else "text/plain"}
    # The optional GitHub Actions token is restricted to the website repository.
    # Public data is fetched without a token; no token ever reaches a visitor.
    token=os.environ.get('GITHUB_TOKEN')
    if token and up.urlparse(url).hostname=='api.github.com':
        headers['Authorization']='Bearer '+token
    for i in range(3):
        try:
            with ur.urlopen(ur.Request(url,headers=headers),timeout=35) as r:
                b=r.read(5*1024*1024+1)
                if len(b)>5*1024*1024: raise ValueError("source too large")
                return json.loads(b) if as_json else b.decode("utf-8")
        except Exception:
            if i==2: raise
            time.sleep(1.5*(i+1))

def contents(path):
    value=get(API+"/contents/"+encoded(path)+"?ref=main",True)
    if not isinstance(value,list): raise ValueError("Not a directory: "+path)
    return [x for x in value if x.get("type") in ("dir","file")]

def raw(path,repo=REPO,ref="main"):
    url=RAW+repo+"/"+ref+"/"+encoded(path)
    revision=os.environ.get("ARCHIVE_REVISION","")
    if repo==REPO and revision and ref=="main":
        url=RAW+repo+"/"+revision+"/"+encoded(path)
        return cached_text("archive",url,365*86400,lambda:get(url))
    return get(url)

def source(path,folder=False):
    return GH+("/tree/main/" if folder else "/blob/main/")+encoded(path)

SLUGS={"proposals/2":"software-security-user-protection","proposals/new-2":"honour-crimes-prevention","proposals/3":"public-services-delivery"}
ARTICLE_NAMES={"14":"Equality before law","19":"Freedom of speech and other freedoms","21":"Protection of life and personal liberty","21A":"Right to education","17":"Abolition of untouchability","32":"Remedies for enforcement of fundamental rights"}
PLAIN_SUMMARIES.update({
    "laws/constitution/art-165.md": "The Governor appoints a person qualified to be a High Court judge as Advocate-General for the State. The Advocate-General advises the State government on legal matters and performs assigned legal duties.",
    "laws/constitution/art-177.md": "State ministers and the Advocate-General may speak and participate in proceedings of the State Legislature and relevant committees, but Article 177 does not itself confer a right to vote.",
    "laws/constitution/art-182.md": "Article 182 requires a State Legislative Council to choose two of its members as Chairman and Deputy Chairman, and to fill vacancies in those offices.",
    "laws/constitution/art-219.md": "A person appointed as a High Court judge must make the prescribed oath or affirmation before entering office, before the Governor or a person appointed by the Governor.",
    "laws/constitution/art-346.md": "Article 346 governs the official language for communication between States and between a State and the Union, including the option for consenting States to communicate in Hindi.",
    "laws/constitution/art-354.md": "During a Proclamation of Emergency, the President may direct that constitutional provisions on revenue distribution under Articles 268 to 279 operate with specified exceptions or modifications, subject to the time limits and parliamentary requirements in Article 354.",
    "laws/constitution/art-362.md": "Article 362 formerly concerned the rights and privileges of rulers of Indian States. It was omitted by the Constitution (Twenty-sixth Amendment) Act, 1971, and is no longer an operative provision.",
    "laws/constitution/art-091.md": "Article 91 provides for the Deputy Chairman of the Rajya Sabha, or another authorised person, to perform the Chairman’s duties when the office is vacant or the Chairman acts as President, and for presiding during absences.",
    "laws/constitution/art-246-a.md": "Article 246A gives Parliament and State Legislatures power to make laws on goods and services tax, with Parliament having exclusive power over GST on inter-State supplies.",
    "laws/constitution/art-330-a.md": "Article 330A provides for reservation of seats for women in the Lok Sabha, including within seats reserved for Scheduled Castes and Scheduled Tribes. Its implementation is subject to Article 334A."
})

def title(path):
    m=re.fullmatch(r"art-0*(\d+)(?:-([a-z]+))?\.md",path.rsplit("/",1)[-1],re.I)
    if m:
        num=m[1]+(m[2] or "").upper()
        return "Article "+num+(" — "+ARTICLE_NAMES[num] if num in ARTICLE_NAMES else "")

    return path.rsplit("/",1)[-1].removesuffix(".md").replace("-"," ").title()

def href(key):
    return ROUTES.get(key,"/reader/?path="+up.quote(key,safe=""))

def link(label,url,cls=""):
    return '<a href="'+E(url,quote=True)+'"'+(' class="'+E(cls,quote=True)+'"' if cls else '')+'>'+E(label)+'</a>'

def head(label,description=""):
    return "<h1>"+E(label)+"</h1>"+("<p class='lead'>"+E(description)+"</p>" if description else "")

def notice(text=NOTICE):
    return "<div class='notice'>"+E(text)+"</div>"

def markdown(text):
    """Render the archive subset without accepting source HTML or active URLs."""
    notes={}
    anchors=set()
    toc=[]
    slug=lambda t:re.sub('[^a-z0-9]+','-',t.lower()).strip('-')[:85] or 'section'
    token=re.compile(r"\[([^\]\n]{1,400})\]\(([^\s()]+(?:\([^()\s]*\)[^\s()]*)*)\)|\[\^([\w-]+)\]|\*\*([^*]+)\*\*|__([^_]+)__|\x60([^\x60]+)\x60|\*([^*]+)\*|(?<!\w)_([^_]+)_(?!\w)")
    def inline(t):
        out=[]; pos=0
        for m in token.finditer(t):
            out.append(E(t[pos:m.start()])); pos=m.end()
            if m[1]:
                dest=html.unescape(m[2])
                try:
                    u=up.urlsplit(dest)
                    safe=(u.scheme in ('http','https') and u.hostname and not u.username and not u.password) or (dest.startswith(('/','#')) and not dest.startswith('//'))
                    safe=safe and not re.search(r'[\\\s\x00-\x1f]',dest)
                except ValueError:safe=False
                if dest.startswith('#'):dest='#doc-'+slug(dest[1:])
                out.append(link(m[1],dest,'reference') if safe else E(m[1]))
            elif m[3]:
                out.append('<sup>'+link('['+m[3]+']','#note-'+m[3])+'</sup>')
            else:
                tag='strong' if m[4] or m[5] else 'code' if m[6] else 'em'
                out.append('<'+tag+'>'+E(next(x for x in m.groups()[3:] if x))+'</'+tag+'>')
        return ''.join(out)+E(t[pos:])
    lines=text.expandtabs(4).splitlines()
    result=[]; para=[]; stack=[]
    def flush():
        if para:result.append('<p>'+inline(' '.join(para))+'</p>');para.clear()
        while stack:result.append('</li></'+stack.pop()[1]+'>')
    def cells(row):return [s.strip() for s in row.strip().strip('|').split('|')]
    i=0
    while i<len(lines):
        line=lines[i];i+=1
        if not line.strip():flush();continue
        if line.startswith(('~~~','\x60\x60\x60')):
            flush();start=i
            while i<len(lines) and not lines[i].startswith(line[:3]):i+=1
            result.append('<pre><code>'+E('\n'.join(lines[start:i]))+'</code></pre>');i+=1;continue
        note=re.match(r'^\[\^([\w-]+)\]:\s*(.+)',line)
        if note:
            flush();notes[note[1]]=note[2];continue
        h=re.match(r'^(#{1,6})\s+(.+)',line)
        if h:
            flush();label=h[2].strip();level=min(len(h[1])+1,6)
            base='doc-'+slug(label);anchor=base;n=1
            while anchor in anchors:n+=1;anchor=base+'-'+str(n)
            anchors.add(anchor)
            if len(toc)<60:toc.append(f'<a class="toc-level-{level}" href="#{anchor}">'+E(label)+'</a>')
            result.append(f'<h{level} id="{anchor}">'+inline(label)+' <a class="permalink" aria-label="Link to '+E(label)+'" href="#'+anchor+'"><svg aria-hidden="true" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 13a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-2 2M14 11a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l2-2"/></svg></a></h'+str(level)+'>')
            continue
        if '|' in line and i<len(lines) and '|' in lines[i] and cells(lines[i]) and all(re.fullmatch(r':?-{3,}:?',v) for v in cells(lines[i])):
            flush();i+=1
            result.append('<div class="table-scroll"><table><thead><tr>'+''.join('<th scope="col">'+inline(v)+'</th>' for v in cells(line))+'</tr></thead><tbody>')
            while i<len(lines) and '|' in lines[i] and lines[i].strip():
                result.append('<tr>'+''.join('<td>'+inline(v)+'</td>' for v in cells(lines[i]))+'</tr>');i+=1
            result.append('</tbody></table></div>');continue
        item=re.match(r'^( *)([-+*]|\d+[.)])\s+(.+)',line)
        if item:
            if para:flush()
            depth=len(item[1]);kind='ol' if item[2][0].isdigit() else 'ul'
            while stack and (stack[-1][0]>depth or (stack[-1][0]==depth and stack[-1][1]!=kind)):
                result.append('</li></'+stack.pop()[1]+'>')
            if not stack or stack[-1][0]<depth:
                start=' start="'+item[2][:-1]+'"' if kind=='ol' else ''
                result.append('<'+kind+start+'><li>');stack.append((depth,kind))
            else:result.append('</li><li>')
            result.append(inline(item[3]));continue
        if stack and line.startswith(' '):result.append(' '+inline(line.strip()));continue
        if stack:flush()
        para.append(line.strip())
    flush()
    if notes:
        result.append('<h2>Footnotes</h2>')
        for name,value in notes.items():result.append('<p id="note-'+E(name)+'">['+E(name)+'] '+inline(value)+'</p>')
    if len(toc)>1:result.insert(0,'<details class="contents"><summary>Contents</summary><nav aria-label="Document sections">'+''.join(toc)+'</nav></details>')
    return "<article class='paper'>"+''.join(result)+"</article>"

def reading_order(key,body):
    # Render a source extract at build time so the preview never jumps on load.
    paper="<article class='paper'>"
    preview="<section class='tldr'"
    if key.startswith(("laws/","proposals/")) and paper in body and preview not in body:
        paragraphs=re.findall(r"<(?:p|li)>([^<]+)</(?:p|li)>",body.split(paper,1)[1].split("</article>",1)[0])
        lines=[html.unescape(t).strip() for t in paragraphs]
        selected=[t for t in lines if 55<=len(t)<=420 and not re.match(r"^(https?:|source:|copyright|[|])",t,re.I)][:3]
        if selected:
            summary="<section class='tldr'><h2>TL;DR — Quick overview</h2><ul>"+"".join("<li>"+E(t)+"</li>" for t in selected)+"</ul><small>Selected excerpts from the source. Check the full text below.</small></section>"
        else:
            summary="<section class='tldr'><h2>Quick overview</h2><p>No short extract is available. Read the source text below.</p></section>"
        body=body.replace("</h1>","</h1>"+summary,1)
    if key.startswith(("laws/","proposals/","bills/")) and not (key.startswith("laws/courts/discovery/") and paper not in body):
        if body.count(preview)!=1 or any(body.index(preview)>body.index(marker) for marker in (paper,"<object ","<div class=\"listing\"","<div class=\"grid\"") if marker in body):
            raise ValueError("Missing or misplaced summary: "+key)
    if key.startswith("proposals/"):
        if not body.index("</article>") < body.index('class="community"'):
            raise ValueError("Misplaced discussion: "+key)
    return body

def add(key,url,label,desc,body,group="pages",index=True):
    if not url.startswith("/") or ".." in url.split("/"): raise ValueError(url)
    ROUTES[key]=url
    PAGES[url]=(key,label,desc,body,group,index)

def cards(rows,compact=False):
    icons={
        "Constitution":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M7 21h10M3 7h18M6 7l-4 8h8zM18 7l-4 8h8z"/></svg>',
        "Central Acts":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h8"/></svg>',
        "Amending Acts":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/></svg>',
        "Central Gazette":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18H6zM9 7h6M9 11h6M9 15h4"/></svg>',
        "Central Ordinances":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M7 3h10M7 7v14h10V7M10 11v6M14 11v6"/></svg>'
    }
    if compact:
        short=["Fundamental rights, duties and the framework of government.","Laws enacted by Parliament.","Changes to existing Central Acts.","Official government notifications and publications.","Temporary laws issued by the President.","Laws enacted by state legislatures.","Laws applicable to Union territories.","Rules and regulations issued by authorities.","Judicial decisions and legal interpretations.","Decisions of specialised tribunals."]
        descriptions={name:desc for (_,name),desc in zip(CATS,short)}
        extra={"Ordinances":"M4 7h16M7 3h10M7 7v14h10V7M10 11v6M14 11v6","State laws":"M3 9l9-6 9 6M5 10v8M12 10v8M19 10v8M3 21h18","Union territories":"M12 21s7-7 7-12a7 7 0 1 0-14 0c0 5 7 12 7 12zM12 9h.01","Regulations":"M4 6h16M4 12h16M4 18h16M8 4v4M16 10v4M10 16v4","Court judgments":"M4 20h12M10 4l8 8M8 6l8 8M6 8l4-4M14 16l4-4M12 12l-8 8","Tribunal orders":"M4 9l8-5 8 5M6 10v8M12 10v8M18 10v8M3 21h18"}
        for name,path in extra.items():
            icons[name]='<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+path+'"/></svg>'
        return '<style>.law-directory{display:grid;gap:10px;margin:16px 0}.law-directory a.card{display:grid;grid-template-columns:24px minmax(0,1fr) 18px;align-items:center;gap:12px;padding:14px;margin:0;text-decoration:none}.law-directory .ui-icon{width:24px;height:24px;margin:0}.law-directory h3{font-size:1rem;margin:0 0 4px;line-height:1.35}.law-directory p{font-size:.875rem;line-height:1.45;margin:0}.law-directory .law-chevron{width:18px;height:18px;margin:0}@media(min-width:760px){.law-directory{grid-template-columns:repeat(2,minmax(0,1fr))}}</style><div class="law-directory">'+''.join('<a class="card" href="'+E(url,quote=True)+'">'+icons.get(label,icons["Central Acts"])+'<div><h3>'+E(label)+'</h3><p>'+E(descriptions[label])+'</p></div><svg class="law-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></a>' for label,url in rows)+'</div>'
    descriptions={"/laws/"+path+"/":CATEGORY_SUMMARIES.get("laws/"+path,"Browse this collection in the legal archive.") for path,_ in CATS}
    descriptions.update({url:"Citizen draft · Not enacted" for _,url in rows if url.startswith("/proposals/")})
    descriptions["/laws/central/amending-acts/"]="Amending Acts change existing laws by adding, replacing or removing provisions. Read them with the original Act and subsequent amendments."
    return '<div class="grid">'+''.join('<a class="card" href="'+E(url,quote=True)+'">'+icons.get(label,icons["Central Acts"])+'<h3>'+E(label)+'</h3><p>'+E(descriptions.get(url,"Browse this collection in the legal archive."))+'</p><span class="go">Read more →</span></a>' for label,url in rows)+'</div>'

def listing(rows):
    return '<input type="search" class="filter" id="static-filter" aria-label="Filter titles in this directory" placeholder="Filter titles in this directory"><p class="muted" id="static-count">'+str(len(rows))+' entries shown</p><div class="listing" id="static-list">'+''.join(link(label,url,"item") for label,url in rows)+"</div>"

def fetch_optional(task):
    key,path,repo,ref=task
    try:return key,raw(path,repo,ref)
    except Exception as exc:
        FAILURES.append(f"{key}: {type(exc).__name__}")
        return key,None

def fetch_many(tasks):
    with cf.ThreadPoolExecutor(max_workers=8) as executor:
        return dict(executor.map(fetch_optional,tasks))

def write_xml(name,urls,index=False):
    ns="http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("",ns)
    root=ET.Element(f"{{{ns}}}"+("sitemapindex" if index else "urlset"))
    for url in sorted(set(urls)):
        entry=ET.SubElement(root,f"{{{ns}}}"+("sitemap" if index else "url"))
        ET.SubElement(entry,f"{{{ns}}}loc").text=SITE+url
    ET.ElementTree(root).write(OUT/name,encoding="utf-8",xml_declaration=True)


def bill_full_text(pdf):
    # Fetch public legislative documents only; preserve original PDF as authority.
    import subprocess
    import tempfile
    try:
        if up.urlparse(pdf).hostname not in ("sansad.in","prsindia.org","www.niyamasabha.org"): raise ValueError("Unsupported document host")
        def extract():
            with ur.urlopen(ur.Request(pdf,headers={"User-Agent":"OpenLawIndia/1.0"}),timeout=25) as response:
                data=response.read(25*1024*1024+1)
            if len(data)>25*1024*1024 or not data.startswith(b"%PDF"):raise ValueError("Invalid or oversized PDF")
            with tempfile.TemporaryDirectory() as tmp:
                path=pathlib.Path(tmp)/"bill.pdf"
                path.write_bytes(data)
                result=subprocess.run(["pdftotext","-layout",str(path),"-"],capture_output=True,timeout=45,check=True)
                content=result.stdout.decode("utf-8",errors="replace").strip()
            if len(content)<200:raise ValueError("No usable text layer")
            return content
        content=cached_text("pdf-v1",pdf,86400,extract)
        return "<section class='bill-document'><h2>Full bill text</h2><p class='muted'>Automatically extracted from the source PDF. Formatting and characters may differ; consult the original for authoritative wording.</p><details open><summary>Read searchable document text</summary><pre style='white-space:pre-wrap;overflow-wrap:anywhere;font:inherit'>"+E(content)+"</pre></details></section>"
    except Exception as exc:
        print("Bill text unavailable:",pdf,type(exc).__name__)
        return "<p class='muted'>Searchable text could not be extracted. Please consult the original PDF below.</p>"

def snapshot(kind):
    paths=sorted((ROOT/"data"/kind/"records").glob("*.json"))
    if not paths:
        raise ValueError("Missing "+kind+" snapshot")
    return [json.loads(p.read_text()) for p in paths]


# The register sometimes supplies a status without the corresponding date.
_WITHDRAWAL = "https://sansad.in/getFile/dms/fetch/ae79da94-a3e2-4b03-bff2-14725ace21c1?source=dsp2#page=23"
BULLETINS = {
    ("lok-sabha-2026-107","Negatived"): ("2026-04-17","https://sansad.in/getFile/dms/fetch/2cfd4bea-adce-4e3a-b179-f0f85e425dd5?source=dsp2#page=6"),
    ("lok-sabha-2026-108","Withdrawn"): ("2026-11-30",_WITHDRAWAL),
    ("lok-sabha-2026-109","Withdrawn"): ("2026-11-30",_WITHDRAWAL),
}

def bill_timing(r):
    history=[]
    for event in r.get("history",[]):
        label=event["event"]
        if label.endswith(" (observed)"):
            label=label.removesuffix(" (observed)")
            evidence=BULLETINS.get((r["slug"],label))
            if not evidence:
                continue
            event=dict(event,event=label,date=evidence[0],source=evidence[1])
        history.append(event)
    if r.get("observed"):
        evidence=BULLETINS.get((r["slug"],r["status"]))
        if evidence:
            return evidence[0],r["status"],history
        # Describe the dated event separately from the undated current status.
        latest=max(history,key=lambda e:e["date"],default=None)
        date,label=(latest["date"],latest["event"]) if latest else (r["date"],"Introduced")
        return date,label+" · Current status: "+r["status"]+" (date unknown)",history
    return r.get("statusDate",r["date"]),r["status"],history

def draft_timing(content):
    for line in content.splitlines()[:15]:
        match=re.search(r"(?:^|\|\s*)(Original publication|Publication date|Prepared for public consultation)[:,]\s*([^|]+)",line.replace("*","").strip(),re.I)
        if match:
            for fmt,precision in [("%d %B %Y","%Y-%m-%d"),("%B %Y","%Y-%m"),("%Y-%m-%d","%Y-%m-%d")]:
                try:
                    return dt.datetime.strptime(match[2].strip(),fmt).strftime(precision),match[1]
                except ValueError:
                    continue
    return "","Publication date unknown"

def recent_updates(proposals):
    official="https://sansad.in/ls/legislation/bills"
    rows=[]
    records=snapshot("bills")
    # Preserve the pre-legislative consultation separately.
    draft=("child-care-protection-rehabilitation-2026","The Child (Care, Protection & Rehabilitation) Bill, 2026","2026-12-02","Preliminary draft proposing amendments to the Juvenile Justice (Care and Protection of Children) Act, 2015; published for public consultation.")
    records.append(dict(slug=draft[0], title=draft[1], date=draft[2], summary=draft[3],
                        status="Consultation draft", pdf="https://www.wcd.gov.in/public/images/uploaded/1796212965_cxxURWytmh.pdf"))
    state_records=[
        ("Maharashtra","fire-safety","The Maharashtra Fire Prevention and Life Safety Measures (Amendment) Bill, 2026","2026-12-11","https://prsindia.org/files/bills_acts/bills_states/maharashtra/2026/Bill99of2026MH.pdf","Introduced","Proposes changes to building height permissions, fire safety requirements, occupancy classifications and the Fire Protection Fund."),
        ("Kerala","sports-welfare","The Kerala Sportspersons’ Welfare, Sports Development and Governance Bill, 2026","2026-12-02","https://prsindia.org/files/bills_acts/bills_states/kerala/2026/Bill41-2026KL.pdf","Gazette publication","Concerns sportsperson welfare, sports development and governance."),
        ("Kerala","university-laws-2","The University Laws (Amendment) (No.2) Bill, 2026","2026-11-29","https://prsindia.org/files/bills_acts/bills_states/kerala/2026/Bill34-2026KL.pdf","Gazette publication","Proposes amendments to university laws."),
        ("Kerala","fiscal-responsibility","The Kerala Fiscal Responsibility (Amendment) Bill, 2026","2026-11-29","https://prsindia.org/files/bills_acts/bills_states/kerala/2026/Bill35-2026KL.pdf","Gazette publication","Proposes changes to fiscal responsibility legislation."),
        ("Kerala","psc-universities","The Kerala Public Service Commission (Additional Functions as Respects the Services under the Universities) Amendment Bill, 2026","2026-11-29","https://prsindia.org/files/bills_acts/bills_states/kerala/2026/Bill37-2026KL.pdf","Gazette publication","Concerns Public Service Commission functions relating to university services."),
        ("Kerala","shops","The Kerala Shops and Commercial Establishments (Amendment) Bill, 2026","2026-11-26","https://prsindia.org/files/bills_acts/bills_states/kerala/2026/Bill38-2026KL.pdf","Gazette publication","Proposes amendments to shops and commercial establishments legislation."),
        ("Kerala","university-laws","The University Laws (Amendment) Bill, 2026","2026-11-20","https://prsindia.org/files/bills_acts/bills_states/kerala/2026/Bill33-2026KL.pdf","Gazette publication","Concerns amendments to university laws.")
    ]
    verified_summaries={"fire-safety":"The bill amends Maharashtra's 2006 fire safety law. Educational and institutional buildings up to 45 metres could be permitted subject to prescribed firefighting installations; taller buildings would require state permission and specified safety safeguards. It introduces a statutory building-use classification, expands permitted Fire Protection Fund expenditure to training centres and facility maintenance, and requires fire officers or supervisors in malls, multiplexes and warehouses exceeding 20,000 square metres. It also proposes a fee exemption where a developer provides and maintains a fire station until handover. The proposal shifts several technical references from the National Building Code to state rules and schedules. Source: clauses 2–11 and statement of objects and reasons."}
    verified_summaries.update({
        "sports-welfare":"The proposal establishes state and district sports authorities, provides for athlete rights and welfare, regulates sports organisations, and addresses ethical competition, infrastructure, employment and dispute resolution. It seeks to consolidate existing sports legislation.",
        "fiscal-responsibility":"Clause 2 revises the fiscal deficit limits under section 4 of the 2003 Act. The proposed annual limits for 2021–22 through 2025–26 are 4.5%, 4%, 3.5%, 3.5% and 3.5% of GSDP. The limits incorporate specified conditional borrowing allowances. Clause 1 proposes retrospective commencement on 1 April 2021.",
        "shops":"Clause 2 changes section 20 of the 1960 Act. The proposal permits night work by groups of at least two women, replacing the previous five-person group requirement. Written consent, workplace surveillance, security and safe transport remain central safeguards. The financial memorandum anticipates no expenditure from the state Consolidated Fund.",
        "university-laws":"The proposal amends seven university statutes, including those governing Kerala, Calicut, Mahatma Gandhi, Kannur, Kerala Agricultural, Sree Sankaracharya Sanskrit and National University of Advanced Legal Studies.",
        "university-laws-2":"The published December erratum clarifies that the stated objective concerns uniformity in vice-chancellors’ terms of office."
    })
    def bill_icon(kind):
        paths={"file":"M14 2H5v20h14V7zM14 2v5h5M8 12h8M8 16h8","external":"M13 3h8v8m0-8L10 14M10 3H3v18h18v-7","check":"M4 12l5 5L20 6","calendar":"M3 5h18v16H3zM7 2v6m10-6v6M3 10h18"}
        return '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[kind]+'"/></svg>'
    def bill_date(value):
        try:
            from datetime import date as calendar_date
            return calendar_date.fromisoformat(value).strftime("%d %b %Y").lstrip("0")
        except (ValueError,TypeError):
            return value
    def bill_doc(label,url):
        return '<a class="bill-doc-row" href="'+E(url,quote=True)+'">'+bill_icon("file")+'<span>'+E(label)+'</span>'+bill_icon("external")+'</a>'
    def pdf_reader(pdf):
        return '<section class="bill-document"><h2>Original document</h2>'+bill_doc("Open source PDF",pdf)+'</section>'
    known_kerala={"41":"sports-welfare","34":"university-laws-2","35":"fiscal-responsibility","37":"psc-universities","38":"shops","33":"university-laws"}
    published=set()
    for r in records:
        slug=r["slug"]
        if not re.fullmatch("[a-z0-9.-]+",slug) or slug in (".",".."):
            raise ValueError("Invalid bill path")
        region=r.get("jurisdiction","Central")
        key="bills/"+slug
        if region=="Kerala":
            alias=known_kerala.get(r["number"])
            if alias:
                published.add(alias)
                key="bills/kerala/"+alias+"-2026"
                r["summary"]=verified_summaries.get(alias)
            r["summary"]=r.get("summary") or "Published by the Kerala Legislative Assembly. Passage and assent have not been verified."
        url="/"+key+"/"
        if key in ROUTES: raise ValueError("Duplicate bill path")
        ROUTES[key]=url
        name=r["title"]
        date,status,history=bill_timing(r)
        summary=r.get("summary") or "Government bill introduced in "+r["house"]+" on "+r["date"]+"."
        body=head(name,region+" · "+bill_date(date))+'<p class="bill-status">'+bill_icon("calendar")+E(status)+'</p>'
        body+="<section class='tldr'><h2>In simple terms</h2><p>"+E(summary)+"</p></section><dl class='bill-facts'>"
        for label,field in [("Bill number","number"),("Ministry","ministry"),("Enacted as","act"),("Act number","actNumber"),("Act year","actYear")]:
            if r.get(field): body+="<div><dt>"+label+"</dt><dd>"+E(str(r[field]))+"</dd></div>"
        body+="</dl>"
        if history:
            body+="<h2>Legislative journey</h2><ol class='bill-timeline'>"
            for event in history:
                body+="<li>"+link(event["event"],event["source"])+"<time>"+E(bill_date(event["date"]))+"</time></li>"
            body+="</ol>"
        if r.get("agenda"):
            body+="<p>Parliament listed this bill for the session. The date shown is the bulletin date. Introduction has yet to be confirmed.</p>"
        docs=r.get("documents",{})
        pdf=r.get("pdf") or docs.get("billPassedInBothHousesFile") or docs.get("billIntroducedFile")
        body+="<h2>Official documents and sources</h2>"
        seen=set()
        for field,label in [("billIntroducedFile","Introduced bill"),("billPassedInLSFile","Lok Sabha text"),("billPassedInRSFile","Rajya Sabha text"),("billPassedInBothHousesFile","Both Houses text"),("billGazettedFile","Gazette"),("reportFile","Committee report")]:
            if docs.get(field) and docs[field] not in seen:
                body+=bill_doc(label,docs[field])
                seen.add(docs[field])
        if pdf and pdf not in seen: body+=bill_doc("Original bill document",pdf)
        if r.get("source",official) not in seen and r.get("source",official)!=pdf: body+=bill_doc("Official source",r.get("source",official))
        body+="<p class='bill-evidence-note'>Dates reflect available evidence. Parliamentary passage, assent and commencement are distinct stages. Assent alone does not establish commencement.</p>"
        if pdf and region=="Central" and r.get("pdf") and pdf.startswith(("https://sansad.in/getFile/","https://www.wcd.gov.in/","https://www.niyamasabha.org/","https://niyamasabha.org/")): body+=bill_full_text(pdf)
        add(key,url,name,summary,"<article class='bill-detail'>"+body+"</article>")
        rows.append((date,name,url,region+" · "+status))
    for state,slug,name,date,pdf,event,summary in state_records:
        if slug in published: continue
        summary=verified_summaries.get(slug,summary+" Detailed clause-level summary pending source verification.")
        key="bills/"+state.lower()+"/"+slug+"-2026"
        url="/"+key+"/"
        ROUTES[key]=url
        body=head(name,state+" · "+bill_date(date)) + '<p class="bill-status">'+bill_icon("calendar")+E(event)+'</p>'+notice("Bill document located; current passage, assent and commencement status not independently confirmed.")+"<section class='tldr'><h2>In simple terms</h2><p>"+E(summary)+"</p></section><h2>Source document</h2><p>"+link("Read bill PDF (via PRS Legislative Research)",pdf,"btn")+"</p><p>"+link("State bill index","https://prsindia.org/bills/states")+"</p>"
        body+=bill_full_text(pdf)

        add(key,url,name,summary,"<article class='bill-detail'>"+body+"</article>")
        rows.append((date,name,url,state+" · "+event))
    for key,p in proposals:
        date,kind=p["timing"]
        rows.append((date,re.sub(r"^\[Public Law Proposal\]\s*","",p["title"],flags=re.I),href(key),"Citizen proposal · "+kind))
    rows.sort(key=lambda x:x[0],reverse=True)
    EVENTS.extend(rows)


def add_community_pages():
    add("track","/track/","Track a submission","Check the status of a private receipt.",
        head("Track a submission","Paste the receipt saved when you submitted an idea or comment.")+"""
        <form id="track-form" class="find" method="post" autocomplete="off"><input id="receipt" aria-label="Private receipt" autocomplete="off" type="password" required maxlength="90"><button class="btn" disabled>Check status</button></form>
        <p id="track-result" role="status"></p><p>Keep your code private. Anyone with it can check the status. We cannot recover a lost code without an account.</p>""",index=False)
    add("issues","/issues/","Public issues","Explore existing laws and describe a public problem in India.",
        head("Public issues","Start with a problem, even if you have no draft or proposed solution.")+"""
        <section class="tldr"><h2>Is there already a remedy?</h2><p>Check related law and official services first. Archive results are starting points. A missing match does not establish a gap in the law.</p></section>
        <div class="grid"><div class="card"><h3>A business refused my refund</h3><a href="/search/?q=consumer+protection">Find consumer protection laws</a><a href="https://consumerhelpline.gov.in/">National Consumer Helpline</a></div>
        <div class="card"><h3>A public service is delayed</h3><a href="/proposals/public-services-delivery/">Review the citizen draft</a><a href="https://pgportal.gov.in/">Public grievance portal</a></div>
        <div class="card"><h3>Who should protect software users?</h3><a href="/proposals/software-security-user-protection/">Explore the draft and comments</a><a href="https://www.cert-in.org.in/">CERT-In</a></div>
        <div class="card"><h3>What does Article 21 protect?</h3><a href="/laws/constitution/art-021/">Read Article 21</a><a href="https://www.indiacode.nic.in/">Check India Code</a></div></div>
        <h2>Find related laws and proposals</h2>"""+SEARCH+"""
        <section class="community" data-topic="ideas"><h2>Describe a public issue</h2>
        <form id="idea" data-issue="true"><label>Issue title<input name="title" required minlength="8" maxlength="86"></label><label>Who is affected, where and how?<textarea name="problem" required minlength="30" maxlength="750"></textarea></label>
        <label>Existing remedies, evidence or gaps you have noticed (optional)<textarea name="change" maxlength="680"></textarea></label>
        <p>Do not include names or contact details. This is a public discussion, not a government complaint. An AI tool may suggest a draft clause. It may be wrong.</p>
        <label><input id="idea-consent" type="checkbox" required> I agree to screening and public display of this issue and a suggested response.</label>
        <div class="actions"><button type="submit" id="idea-submit" class="btn" disabled>Submit issue</button><button type="button" id="download-copy" class="share">Download a copy</button></div><p id="draft-status" role="status"></p></form></section>""")
    key,label,desc,body,group,index=PAGES["/issues/"]
    remedies,form=body.split('<section class="community"',1)
    remedies=remedies[remedies.index('<section'):]
    add(key,"/issues/",label,desc,head("Raise a public issue","Share a problem without an account. Save your receipt to track progress.")+'<section class="community"'+form+remedies)
    add("analytics-preferences","/analytics-preferences/","Analytics preferences","Control analytics on this browser.",
        head("Analytics preferences","For site maintainers, testers and readers.")+"""<p id="measurement-status" role="status"></p><button type="button" class="btn" id="toggle-measurement">Change analytics preference</button><p>This setting applies to this browser only and takes effect on the next page. Automated test browsers that identify themselves are excluded. Existing data stays unchanged.</p>""",index=False)

def citizen_snapshots():
    if not os.environ.get("GITHUB_ACTIONS"):return []
    try:
        response=get("https://openlawindia-community.afsalkhanmdt.workers.dev/qualified",True)
        return response["drafts"]
    except Exception as error:
        print("::warning::Community snapshots unavailable",type(error).__name__)
        return []

def add_snapshots():
    rows=[]
    for record in citizen_snapshots():
        ident=int(record["id"])
        key=f"proposals/community-{ident}"
        name=record["body"].splitlines()[0][:100]
        body=head(name,"Citizen working draft · Open for amendments")+notice("Community proposal without official status. Automated screening does not verify accuracy, legal validity or public support.")
        body+="<section class='tldr'><h2>Proposed clause · AI-assisted</h2><p>"+E(record["draft"])+"</p></section>"
        body+="<article class='paper'><h2>Original submission</h2><p>"+E(record["body"])+"</p><h2>Version history</h2><p>Alternative wording is shown separately. No amendment is automatically adopted.</p>"
        for v in record["versions"]:
            num=int(v["id"])
            day=dt.datetime.fromtimestamp(v["created"],dt.timezone.utc).date().isoformat()
            body+=f'<h3 id="revision-{num}">Suggested revision #{num} · {day}</h3><p>'+E(v["body"])+'</p>'
        body+="</article>"+link("Compare proposed amendments",f"/ideas/?id={ident}#discussion")+discussion(f"idea/{ident}")
        add(key,"/"+key+"/",name,"Public working draft and proposed amendments. "+name,body,"proposals")
        rows.append((name,href(key)))
    return rows


def court_maps():
    """Publish the reader and reuse the existing court sitemap files."""
    order=OUT/"laws/courts/order"
    order.mkdir(parents=True,exist_ok=True)
    # Reuse the rendered site shell, including navigation, theme and footer.
    shell=(OUT/"laws/courts/index.html").read_text(encoding="utf-8")
    shell=re.sub(r'<title>.*?</title>',"<title>Court order | Open Law India</title>",shell,count=1)
    shell=re.sub(r'<meta name="description" content="[^"]*">',"",shell,count=1)
    shell=re.sub(r'<link rel="canonical"[^>]*>',"",shell,count=1)
    # The reader records its own privacy-preserving page view.
    shell=re.sub(r'<script>\s*\(function\(\)\{\s*const test=.*?</script>',"",shell,count=1,flags=re.S)
    opening=re.search(r'<div id="app"[^>]*>',shell)
    closing=shell.index('</div></div></main>',opening.end())
    content=r"""<div class="court-reader"><a class="court-back" href="/laws/courts/">← Court judgments</a>
<p id="court-label" class="court-label">Archived court decision</p><h1>Court order</h1><p id="meta" class="court-meta"></p>
<div class="court-actions" hidden><button type="button" id="court-share"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m9 10 6-4M9 14l6 4"/></svg> Share</button></div>
<p id="court-feedback" role="status" hidden></p><div id="court-explanation"></div>
<div class="court-reading-heading"><h2 id="judgment-text">Full judgment</h2></div><div class="court-reading-region"><div id="court-tools" hidden><div class="court-compact-row"><button id="court-find" type="button" aria-label="Find in judgment" aria-expanded="false"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg></button><div id="court-pages" hidden><button id="court-prev" type="button" aria-label="Previous page">‹</button><select id="court-page-select" aria-label="Jump to page"></select><button id="court-next" type="button" aria-label="Next page">›</button></div><button id="court-fullscreen" type="button" aria-label="Full screen reading" aria-pressed="false"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/></svg></button><details class="court-more"><summary aria-label="Reading options">⋯</summary><div class="court-menu"><button type="button" id="court-font" hidden aria-label="Increase judgment text size" aria-pressed="false"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 19 10 4l7 15M6 13h8M17 10h5m-2.5-2.5v5"/></svg><span>Text size</span></button><button id="court-start" type="button" hidden>Jump to ruling</button><button id="court-print" type="button">Print / Save as PDF</button></div></details></div><progress id="court-progress" aria-label="Reading progress" max="1" value="0" hidden></progress><div id="court-search-panel" hidden><label for="court-query">Search judgment</label><input id="court-query" type="search" placeholder="Enter a word or phrase"><div class="court-tool-row"><button id="court-match-prev" type="button">Previous</button><span id="court-match-count" role="status"></span><button id="court-match-next" type="button">Next</button></div></div></div><article class="paper court-text" aria-label="Original judgment text">Loading the archived decision…</article></div>
<p class="court-source"><a id="original">Archive source</a> · Indian court records via Dattam Labs, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Verify the text against the official copy.</p>
<nav aria-label="Explore the legal archive"><h2>Explore Indian law</h2><ul><li><a href="/laws/courts/">Browse court judgments</a></li><li><a href="/laws/constitution/">Read the Indian Constitution</a></li><li><a href="/laws/central/acts/">Browse Central Acts</a></li><li><a href="/recent/">Latest legislative updates</a></li><li><a href="/proposals/">Explore citizen proposals</a></li></ul></nav></div>"""
    shell=shell[:opening.end()]+content+shell[closing:]
    shell=shell.replace("</head>","<style>.court-reader{max-width:760px;margin:auto}#court-tools{margin:8px 0 16px}#court-tools [hidden],#court-tools[hidden]{display:none!important}.court-tool-row{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:8px 0}.court-tool-row button,.court-tool-row select,.court-more summary{min-height:44px;padding:8px 10px;font-size:.85rem}.court-more summary{cursor:pointer;display:flex;align-items:center}.court-more button{display:block}#court-query{width:100%;box-sizing:border-box;min-height:44px}#court-progress{width:100%;height:5px;accent-color:currentColor}.court-sheet{scroll-margin-top:16px}.court-text mark{background:#f7d96c;color:#242424}.court-text mark.current-match{outline:2px solid #b66b00}.court-back{display:inline-flex;align-items:center;min-height:44px;text-decoration:none}.court-label{color:var(--muted);font-size:.88rem;margin:8px 0}.court-reader h1{font-size:clamp(1.45rem,4vw,2rem);line-height:1.3;margin:0 0 10px}.court-meta,.court-source{font-size:.88rem;color:var(--muted)}.court-actions{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0}.court-actions[hidden],#court-font[hidden]{display:none}.court-actions{justify-content:flex-start}.court-actions>*,#court-font{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:44px;white-space:nowrap;font-size:.9rem;padding:8px 12px}.court-meta span{display:block;margin:4px 0;overflow-wrap:anywhere}.court-reading-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-top:20px}.court-reading-heading h2{margin:0;font-size:1.2rem}.court-jump{display:inline-flex;align-items:center;min-height:44px;font-weight:600;margin-top:8px}.court-text{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.8;font-size:1.05rem;background:transparent;border:0;border-radius:0;padding:0}.court-text.large-text{font-size:1.25rem}.court-summary-links{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 16px;margin-top:12px}.court-summary-links a{display:inline-flex;align-items:center;min-height:44px;margin:0}.court-sheet{background:#f8f6ef;color:#252a30;border:1px solid #d6d2c8;border-radius:0;padding:clamp(20px,5vw,48px);margin:0 0 24px;box-shadow:0 3px 9px #00000030;min-width:0;box-sizing:border-box;font-family:Georgia,'Times New Roman',serif}.court-sheet:has(.court-page-marker){min-height: min(105vw,900px)}.court-text .court-sheet h3{border-bottom:0;text-align:center}.court-sheet .court-page-marker{color:#62666b;justify-content:flex-end;font-family:system-ui,sans-serif;border-bottom:1px solid var(--line);padding-bottom:10px}.court-sheet .court-page-marker:before,.court-sheet .court-page-marker:after{display:none}.court-sheet .court-document-heading{font-family:system-ui,sans-serif;color:#50565c!important}.court-sheet .court-case-heading{text-align:center;color:inherit}.court-text .court-sheet .court-case-subheading{text-align:center;font-size:.88em;line-height:1.45}.court-text .court-sheet .court-case-heading{margin:.65em 0}.court-text .court-sheet .court-case-heading+.court-case-subheading{margin-top:.25em}.court-text .court-sheet .court-case-subheading+.court-case-heading{margin-top:.45em}.court-text .court-sheet h3,.court-text .court-sheet p{color:inherit}.court-text .court-sheet .court-document-heading{color:#50565c}.court-sheet .court-page-marker~p:last-child{margin-bottom:0}html[data-theme='dark'] .court-sheet{background:#242a2d;color:#e1e3e0;border-color:#495156;box-shadow:0 3px 10px #0005}html[data-theme='dark'] .court-sheet .court-page-marker{color:#aab3b6;border-color:#495156}html[data-theme='dark'] .court-sheet .court-document-heading{color:#bac3c6!important}.court-sheet:last-child{margin-bottom:0}.court-text .court-case-detail{font-size:.88em;line-height:1.55;margin-bottom:.75em}.court-text .court-case-heading{font-weight:600}.court-sheet .court-document-heading{margin:0 0 .8em;padding-bottom:.6em}.court-sheet .court-page-marker{margin:.5em 0 1em;font-variant-numeric:tabular-nums}.court-sheet .court-page-marker:first-child{margin:0 0 1.2em}.court-text p{font-size:inherit;line-height:inherit;margin:0 0 1.05em;white-space:normal;overflow-wrap:anywhere;text-align:start}.court-text p:last-child{margin-bottom:0}.court-text h3{font-size:1.1em;line-height:1.4;margin:1.6em 0 .8em;padding-bottom:.45em;border-bottom:1px solid var(--line);white-space:normal}.court-case-detail{font-size:.9rem;line-height:1.55;overflow-wrap:anywhere}.court-page-marker{display:flex;align-items:center;gap:12px;font-size:.75em;color:var(--muted);margin:1.5em 0;white-space:normal}.court-page-marker:before,.court-page-marker:after{content:"";height:1px;background:var(--line);flex:1}.court-reader .tldr h3{font-size:1rem}.court-reader .tldr small{display:block;line-height:1.55}.court-reader #judgment-text{scroll-margin-top:16px}.court-reader nav a{display:inline-flex;align-items:center;min-height:44px}@media(max-width:520px){.court-reader .court-text{padding:12px 0 0;line-height:1.65;font-size:1rem;background:transparent;border:0;border-radius:0;box-shadow:none}.court-reader .court-text.large-text{font-size:1.2rem}.court-reader .court-document-heading{font-size:.9em;color:var(--muted);font-weight:600;margin:0 0 1.2em;padding-bottom:.8em}.court-reading-heading{padding-bottom:10px;border-bottom:1px solid var(--line);margin-top:12px;gap:12px}.court-reader .court-actions{margin:8px 0 12px;gap:8px}.court-reader .court-actions button,.court-reader #court-font{min-height:44px;padding:6px 10px;font-size:.85rem;border-radius:8px}.court-reader .court-meta{margin:8px 0}.court-reader .court-back{margin-bottom:0}.court-reader .court-label{margin-top:4px}.court-reader .tldr{padding:15px}.court-reader h1{letter-spacing:-.015em}}.court-reading-region{position:relative;min-width:0}#court-tools{position:sticky;top:0;z-index:20;background:var(--white);border:1px solid var(--line);border-radius:8px;padding:2px 6px;margin:8px 0 12px;box-shadow:0 3px 10px #0002}.court-compact-row,#court-pages{display:flex;align-items:center;gap:2px;min-width:0}.court-compact-row{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:0}.court-compact-row #court-find{grid-column:1;grid-row:1;justify-self:start}.court-compact-row #court-pages{grid-column:2;grid-row:1;justify-self:center;gap:0}.court-compact-row #court-fullscreen{grid-column:3;grid-row:1;justify-self:end;margin-right:44px}.court-compact-row .court-more{grid-column:3;grid-row:1;justify-self:end}.court-compact-row #court-page-select{text-align:center;text-align-last:center;min-width:0}.court-compact-row #court-prev,.court-compact-row #court-next{min-width:36px}@media(max-width:420px){.court-compact-row #court-page-select{font-size:.78rem;padding:2px;max-width:105px}.court-compact-row #court-prev,.court-compact-row #court-next{min-width:30px;padding:2px}.court-compact-row #court-fullscreen{margin-right:40px}.court-compact-row #court-fullscreen,.court-compact-row .court-more summary{min-width:40px;width:40px;padding:2px}}.court-compact-row button,.court-compact-row select,.court-compact-row summary{min-height:44px;min-width:44px;margin:0;padding:4px 6px;border:0;background:transparent;color:inherit;box-shadow:none;border-radius:4px;font-size:.9rem}.court-compact-row button{display:inline-flex;align-items:center;justify-content:center}.court-compact-row select{max-width:100%;width:auto}.court-compact-row #court-prev,.court-compact-row #court-next,.court-compact-row summary{font-size:1.4rem}.court-compact-row .court-more{position:relative;margin:0;padding:0;border:0;background:transparent;box-shadow:none}.court-compact-row summary{display:flex;align-items:center;justify-content:center;list-style:none;cursor:pointer}.court-compact-row summary::-webkit-details-marker{display:none}.court-menu{position:absolute;right:0;top:100%;min-width:180px;background:var(--white);border:1px solid var(--line);border-radius:8px;padding:6px;box-shadow:0 5px 20px #0003}.court-menu button{width:100%;justify-content:flex-start!important;white-space:nowrap}.court-menu #court-font{padding:4px 6px;font-size:.9rem}.court-reading-region #court-progress{display:block;width:100%;height:3px;margin:0;border:0}.court-reading-region .court-sheet{scroll-margin-top:76px}.court-reading-region h3,.court-reading-region mark{scroll-margin-top:76px}#court-search-panel{padding:8px 4px}.court-reading-region #court-tools[hidden],.court-reading-region #court-tools [hidden]{display:none!important}@media print{@page{size:A4;margin:16mm}html,body{background:white!important;color:black!important;height:auto!important;overflow:visible!important}body *:not(:has(.court-text)):not(.court-text):not(.court-text *){display:none!important}body *:has(.court-text){position:static!important;display:block!important;overflow:visible!important;height:auto!important;max-height:none!important;max-width:none!important;width:auto!important;margin:0!important;padding:0!important;background:transparent!important;border:0!important;box-shadow:none!important;transform:none!important}.court-text{position:static!important;display:block!important;width:auto!important;margin:0!important;padding:0!important;border:0!important;background:white!important;overflow:visible!important;font-size:11pt!important;line-height:1.45!important}.court-text .court-sheet{background:white!important;color:black!important;box-shadow:none!important;border:0!important;min-height:0!important;margin:0!important;padding:0!important;break-before:auto;break-after:auto}.court-text .court-sheet+.court-sheet{break-before:page}.court-text .court-sheet *{color:black!important}.court-text mark{background:transparent!important;outline:0!important}}.court-reading-region:fullscreen{width:100%;height:100%;max-width:none;max-height:none}.court-reading-region.court-focus{position:fixed;inset:0;z-index:2147483000;background:var(--white);overflow:auto;overscroll-behavior:contain;padding:8px max(8px,env(safe-area-inset-right)) max(16px,env(safe-area-inset-bottom)) max(8px,env(safe-area-inset-left));box-sizing:border-box}.court-reading-region.court-focus{display:flex;flex-direction:column;overflow:hidden}.court-reading-region.court-focus .court-text{max-width:760px;margin:0 auto;flex:1;min-height:0;width:100%;overflow-y:auto;overscroll-behavior:contain;box-sizing:border-box;scroll-padding-top:12px}.court-reading-region.court-focus #court-tools{position:relative;flex:none;width:100%;box-sizing:border-box}.court-reading-region.court-focus #court-tools{max-width:760px;margin:0 auto 12px;top:0}.court-reading-region.court-focus #court-fullscreen{background:var(--line)}body.court-focus-lock{overflow:hidden}@media(max-width:380px){.court-compact-row button,.court-compact-row summary{min-width:40px}.court-compact-row select{font-size:.78rem;padding:2px}}@media print{.court-reading-region.court-focus{position:static!important;overflow:visible!important;display:block!important}.court-reading-region.court-focus .court-text{overflow:visible!important;height:auto!important;flex:none!important}}.court-text .court-running-header{font: .75rem system-ui,sans-serif;opacity:.7;text-align:right;margin:0 0 1em}.court-sheet .court-source-rule{border:0;border-top:1px solid currentColor;opacity:.25;margin:1em 0}.court-sheet .court-signature-note{font:.78rem/1.5 system-ui,sans-serif;opacity:.8;margin:.35em 0;overflow-wrap:anywhere}</style></head>",1)
    script=r"""<script>
(async()=>{
 const id=new URLSearchParams(location.search).get('id')||'', body=document.querySelector('.court-text');
 function fail(msg,invalid=false){if(invalid){const m=document.createElement('meta');m.name='robots';m.content='noindex';document.head.append(m)}body.textContent=msg}
 if(!/^(?:supreme-court\/\d{4}\/\d{2}|high-courts\/[\w-]+\/[\w-]+\/\d{4}\/\d{2}\/\d{2}(?:\/[\w-]+)*)\/[\w.-]+$/.test(id)||id.includes('..'))return fail('Choose an order in the court archive.',true);
 const path='courts/'+id+'.md', repo='afsalkhanmdt/open-law-india';
 const canonical=document.createElement('link');canonical.rel='canonical';canonical.href='https://openlawindia.org/laws/courts/order/?id='+id;document.head.append(canonical);
 document.querySelector('#original').href='https://github.com/'+repo+'/blob/main/'+path;
 const label=id.split('/').pop().replaceAll('-',' ').toUpperCase();
 const court=id.startsWith('supreme')?'Supreme Court of India':id.split('/')[1].replaceAll('-',' ')+' High Court';
 const title=s=>{document.title=s+' | Open Law India';document.querySelector('h1').textContent=s};
 title(court+' · '+label);
 try{
 const r=await fetch('https://raw.githubusercontent.com/'+repo+'/main/'+path);
 if(!r.ok)throw Error();
 const text=(await r.text()).replaceAll('\r',''), parts=text.match(/^---\n([\s\S]*?)\n---\n([\s\S]*)/);
 const meta=parts?parts[1]:'', value=k=>(meta.match(new RegExp('^'+k+': (.*)$','m'))||[])[1]?.replace(/^"|"$/g,'');
 const field=k=>{const v=value(k)?.trim();return v && /[a-z0-9]/i.test(v) && !/^(null|unknown|n\/a|none)$/i.test(v)?v:''};
 const courtName=field('court')||court, citation=field('neutral_citation')||field('case_no')||label;
 const date=field('decided');
 const original=(parts?parts[2]:text).trim();
 const validParty=v=>v&&v.length<=160&&/[a-z]{2}/i.test(v)&&!/[=:]{2,}|^(?:page|case no|coram|date|appearance|in the high court|for approval)/i.test(v);
 const partyLines=original.split('\n').slice(0,100).map(v=>v.trim()).filter(Boolean);
 let caseName=field('case_name');
 if(!caseName){
 for(let i=1;i<partyLines.length-1;i++){
 if(!/^(?:versus|vesus|vs\.?|v\.)$/i.test(partyLines[i]))continue;
 const left=partyLines[i-1],right=partyLines[i+1];
 if(validParty(left)&&validParty(right)&&/^[-=_]{5,}$/.test(partyLines[i-2]||'')&&/^[-=_]{5,}$/.test(partyLines[i+2]||'')){caseName=left+' vs. '+right;break}
 }
 }
 if(!caseName){
 for(let i=1;i<partyLines.length-1;i++){
 if(!/^(?:vs\.?|versus)$/i.test(partyLines[i]))continue;
 const left=partyLines[i-1],right=partyLines[i+1];
 if(validParty(left)&&validParty(right)&&/^[-=_\s]{5,}$/.test(partyLines[i+2]||'')&&/^(?:CIVIL APPLICATION|FIRST APPEAL|CASE NO|WRIT PETITION)/i.test(partyLines[i-2]||'')){caseName=left+' vs. '+right;break}
 }
 }
 if(!caseName){
 const petitioner=partyLines.find(v=>/\.{3,}\s*(?:petitioners?|appellants?)$/i.test(v));
 const respondent=partyLines.find(v=>/\.{3,}\s*respondents?$/i.test(v));
 const left=petitioner?.replace(/\.{3,}\s*(?:petitioners?|appellants?)$/i,'').trim(),right=respondent?.replace(/\.{3,}\s*respondents?$/i,'').trim();
 if(validParty(left)&&validParty(right))caseName=left+' vs. '+right;
 }
 const displayTitle=caseName||citation;
 const heading=[caseName,courtName,citation,date].filter(Boolean).join(' · ');
 title(displayTitle);
 document.title=heading+' | Open Law India';
 document.querySelector('#court-label').textContent=courtName;
 const description=document.createElement('meta');description.name='description';description.content='Read the archived court decision: '+heading+'. View the judgment text and archive source on Open Law India.';document.head.append(description);
 const cnr=field('cnr');
 if(cnr)description.content+=' CNR: '+cnr+'.';
 const metadata=document.querySelector('#meta');metadata.replaceChildren();for(const [key,val] of [['Decision date',/^\d{4}-\d{2}-\d{2}$/.test(date)?new Date(date+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}):date],['Case number',field('case_no')===displayTitle?'':field('case_no')],['Record ID',(cnr||label)===citation?'':(cnr||label)]]){if(!val)continue;const row=document.createElement('span');const name=document.createElement('strong');name.textContent=key+': ';row.append(name,document.createTextNode(val));metadata.append(row)}
 const structured=document.createElement('script');structured.type='application/ld+json';
 structured.textContent=JSON.stringify({'@context':'https://schema.org','@type':'CreativeWork',name:heading,url:canonical.href,description:description.content,...(date?{dateCreated:date}:{}),...(cnr?{identifier:cnr}:{})});document.head.append(structured);
 // Presentation only: retain every nonblank source line and its order.
 const fragment=document.createDocumentFragment();
 let paragraph=[],frontMatter=true;
 let sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet);
 const flush=()=>{if(!paragraph.length)return;const p=document.createElement('p');p.textContent=paragraph.map(line=>line.trim()).join(' ');if(frontMatter&&p.textContent.length<=400){p.className='court-case-detail';if(/^(?:(?:IN )?THE .*HIGH COURT|CASE NO\.?|COMPANY PETITION NO\.?|APPEAL FROM ORDER|CIVIL APPLICATION|FIRST APPEAL STAMP|NAGPUR BENCH|CORAM\s*:|HONOURABLE|HON['’]?BLE)/i.test(p.textContent))p.classList.add('court-case-heading');if(/^(?:(?:ORDINARY |EXTRAORDINARY )?(?:ORIGINAL |APPELLATE )?(?:CIVIL |CRIMINAL )?JURISDICTION|DATE\s*:|DATE OF DECISION\s*:|FOR APPROVAL AND SIGNATURE)/i.test(p.textContent))p.classList.add('court-case-subheading')}sheet.append(p);paragraph=[]};
 const sourceLines=original.split('\n').flatMap(line=>courtName==='High Court of Delhi'?line.replace(/([.,]\s+|\band\s+)(?=W\.P[.][^\s]{1,5}\s*(?:\d|$))/gi,'$1\n').split('\n'):[line]);
 const expectedPages=Number(field('pages'));
 // Only accept complete sequential marker families, including implicit first pages.
 // A page number embedded in a repeated case header is a start marker.
 const headerPages=sourceLines.map((line,i)=>({i,m:line.trim().match(/^(.{1,160}?)\s+Page\s+(\d+)\s+of\s+(\d+)$/i)})).filter(x=>x.m&&Number(x.m[3])===expectedPages);
 const headerSequence=expectedPages>1&&headerPages.length===expectedPages&&headerPages.every((x,j)=>Number(x.m[2])===j+1&&x.m[1]===headerPages[0].m[1]);
 // Footer sequences are distinct from start markers: a repeated header after each footer is strong evidence.
 const numberedFooters=sourceLines.map((line,i)=>({i,m:line.trim().match(/Page\s*(\d+)\s+of\s+(\d+)$/i)})).filter(x=>x.m&&Number(x.m[2])===expectedPages);
 const gujaratFooters=/Gujarat/i.test(courtName)&&expectedPages>1&&numberedFooters.length===expectedPages&&numberedFooters.every((x,j)=>Number(x.m[1])===j+1);
 // Repeated case headers at extracted block starts provide page evidence even without numbers.
 const blockHeaders=new Map();
 for(const [i,line] of sourceLines.entries()){
 const t=line.trim();
 if(i>0&&sourceLines[i-1].trim()!==''||! /^(?:R\/[A-Z.]+\/\d+\/\d+|[A-Z][A-Z. ()/-]{2,40}\s*(?:No\.?\s*)?\d+\/\d+).*$/i.test(t)||t.length>160)continue;
 if(!blockHeaders.has(t))blockHeaders.set(t,[]);
 blockHeaders.get(t).push(i);
 }
 const repeatedBlocks=expectedPages>1&&!headerSequence&&!gujaratFooters?Array.from(blockHeaders.values()).find(v=>v.length===expectedPages):null;
 const markerFamilies=[
 /^\.{2,}\s*(\d+)\s*\.{2,}$/,
 /^(\d+)\s*\/\s*\d+$/,
 /^(\d+)\s*[-–]$/,
 /^Page\s+(\d+)\s+of\s+\d+$/i,
 /^\S.*\s+\((\d+)\s+of\s+\d+\)\s+\[.+\]$/i,
 /^(.+?)\s+\[(\d+)\]$/,
 /^(.+?)\s+(\d+)$/
 ];
 let validatedMarkers=new Map();
 for(let family=0;family<markerFamilies.length;family++){
 if(family===3&&(courtName==='Madras High Court'||gujaratFooters))continue;
 const groups=new Map();
 for(const [i,line] of sourceLines.entries()){
 const m=line.trim().match(markerFamilies[family]);if(!m)continue;
 if(family>=5&&(!/[A-Za-z]/.test(m[1])||m[1].length>150))continue;
 const key=family>=5?m[1].replace(/\s+/g,' ').trim():'';
 const n=Number(family>=5?m[2]:m[1]);
 if(!groups.has(key))groups.set(key,[]);groups.get(key).push({i,n});
 }
 for(const entries of groups.values()){
 if(expectedPages>1&&(entries.length===expectedPages||entries.length===expectedPages-1)&&entries.every((x,j)=>x.n===j+expectedPages-entries.length+1)){
 validatedMarkers=new Map(entries.map(x=>[x.i,x.n]));break;
 }
 }
 if(validatedMarkers.size)break;
 }
 const bareNumbers=sourceLines.map((line,i)=>({line:line.trim(),i})).filter(x=>/^\d{1,4}$/.test(x.line));
 const barePages=expectedPages>1&&bareNumbers.length===expectedPages&&bareNumbers.every((x,i)=>Number(x.line)===i+1);
 const continuationNumbers=bareNumbers.filter(x=>x.i>0&&sourceLines[x.i-1].trim()==='');
 const continuationPages=expectedPages>1&&continuationNumbers.length===expectedPages-1&&continuationNumbers.every((x,i)=>Number(x.line)===i+2);
 const explicitMarkers=sourceLines.map((line,i)=>({i,m:line.trim().match(/^(?:page\s*(?:no\.?\s*#?\s*)?(\d+)(?:\s*(?:of|\/)\s*\d+)?|[-–]\s*(\d+)\s*[-–])$/i)})).filter(x=>x.m);
 const explicitPages=expectedPages>1&&explicitMarkers.length===expectedPages&&explicitMarkers.every((x,i)=>Number(x.m[1]||x.m[2])===i+1);
 const spacedMarkers=sourceLines.map((line,i)=>({i,m:line.trim().match(/^P\s+a\s+g\s+e\s+(\d+)\s*\|\s*(\d+)$/i)})).filter(x=>x.m);
 const spacedPages=expectedPages>1&&spacedMarkers.length===expectedPages&&spacedMarkers.every((x,i)=>Number(x.m[1])===i+1&&Number(x.m[2])===expectedPages);
 const footerNumbers=sourceLines.map(line=>line.trim().match(/^Page\s*(\d+)\s+of\s+(\d+)$/i)).filter(Boolean);
 const footerPages=courtName==='Madras High Court'&&expectedPages>1&&footerNumbers.length===expectedPages&&footerNumbers.every((m,i)=>Number(m[1])===i+1&&Number(m[2])===expectedPages);
 let pendingSheet=false;
 const runningHeaders=sourceLines.map(line=>line.trim().match(/^([A-Za-z][A-Za-z .'-]{0,35})\s+(\d{1,4})\s+(\d+-[A-Z][A-Z0-9-]+-\d{4})$/i)).filter(Boolean);
 const repeatedHeader=m=>runningHeaders.some(n=>n[1]===m[1]&&n[3]===m[3]&&n[2]!==m[2]);
 for(const [lineIndex,line] of sourceLines.entries()){
 const trimmed=line.trim();
 if(!trimmed){flush();continue}
 if(gujaratFooters&&numberedFooters.some(x=>x.i===lineIndex)){
 flush();const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);pendingSheet=true;continue
 }
 if(pendingSheet&&gujaratFooters){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet);pendingSheet=false}
 if(headerSequence&&headerPages.some(x=>x.i===lineIndex)){
 flush();const n=Number(headerPages.find(x=>x.i===lineIndex).m[2]);
 if(n>1){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);continue
 }
 if(repeatedBlocks&&repeatedBlocks.includes(lineIndex)){
 flush();if(lineIndex!==repeatedBlocks[0]){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);continue
 }
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&validatedMarkers.has(lineIndex)){
 flush();const n=validatedMarkers.get(lineIndex);
 if(n>1&&sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);continue
 }
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&spacedPages&&spacedMarkers.some(x=>x.i===lineIndex)){flush();const m=spacedMarkers.find(x=>x.i===lineIndex).m;if(Number(m[1])>1){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent='Page '+m[1]+'/'+m[2];sheet.append(marker);continue}
 if(frontMatter&&/^(?:HIGH COURT OF|AT (?:SRINAGAR|IMPHAL|SHILLONG|BILASPUR)|A\s+G\s+A\s+R\s+T\s+A\s+L\s+A|COURT NO\.|Record of Proceedings|WPS No\.|WP\s*\(C\)\s*No\.|BAIL APPLN\.|AB No\.|CRL\.L\.P\s*No\.|Crl\.M\.C\. No\.|BA\. No\.|Through\s*:-|Serial No\.|Supplementary List|Date of hearing & order|Item No\.|NAFR$|REPORTABLE$)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(frontMatter&&/^(?:[-–]\s*)?(?:V\s*E\s*R\s*S\s*U\s*S|V\/S|VS)(?:\s*[-–])?$/i.test(trimmed)||frontMatter&&/^B\s+E\s+F\s+O\s+R\s+E$/i.test(trimmed)){flush();const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(/^(?:Order on Board|JUDGMENT\s*\(ORAL\)|ORDER\s*:\s*\(per the Hon[’']ble Chief Justice\))\s*[:.]?$/i.test(trimmed)){flush();frontMatter=false;const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&footerPages&&/^Page\s*\d+\s+of\s+\d+$/i.test(trimmed)){flush();const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent=trimmed;sheet.append(marker);pendingSheet=true;continue}
 if(pendingSheet&&/^https?:\/\/\S+$/i.test(trimmed)){const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}
 if(pendingSheet){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet);pendingSheet=false}
 if(frontMatter&&/^(?:Mat\.?\s*Appeal|Civil Writ Jurisdiction Case|CRL OP No\.?|S\.B\. Criminal Miscellaneous|CNR(?: No\.)?\s*[:.]?|AT JODHPUR|\[ CIRCUIT BENCH|CORAM\s*$|DATED\s*:|Date of decision)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(/^(?:\*{3,}|[-=_\s]{5,})$/.test(trimmed)){flush();const rule=document.createElement('hr');rule.className='court-source-rule';sheet.append(rule);continue}
 if(/^(?:I attest to the accuracy and|integrity of this document|Sd\/-)\s*$/i.test(trimmed)){flush();const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}

 if(frontMatter&&courtName==='High Court of Delhi'&&/^(?:[$%]\s*[-\d]|Present:|(?:\+\s*)?W\.P\.|Afr\.\s)/i.test(trimmed)){flush();paragraph.push(line);if(/^[%$]/.test(trimmed))flush();continue}
 if(/^\*\s*$/.test(trimmed)){flush();const rule=document.createElement('hr');rule.className='court-source-rule';sheet.append(rule);continue}

 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&(barePages||continuationPages&&Number(trimmed)>=2&&continuationNumbers.some(x=>x.i===lineIndex))&&/^\d{1,4}$/.test(trimmed)){
 flush();if(Number(trimmed)>1&&sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent='Page '+trimmed+'/'+expectedPages;sheet.append(marker);continue
 }
 if(/^(?:O\s+R\s+D\s+E\s+R|C\s*A\s*V\s+ORDER|PER COURT)\s*[:.\-]*$/i.test(trimmed)){flush();frontMatter=false;const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(/^(?:Signed By:|Signing Date:|Signature Not Verified|This is a digitally signed order\.|The authenticity of the order can be re-verified|The Order is downloaded from)/i.test(trimmed)){flush();const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}
 if(frontMatter&&/^(?:\*?\s*(?:IN THE |THE )?HIGH COURT OF|DATED THIS|ORDER RESERVED ON|ORDER DELIVERED ON|WRIT PETITION|CRIMINAL APPLICATION|R\/CRIMINAL MISC\.APPLICATION|BENCH AT|BETWEEN\s*:|AND\s*$|Through:|For (?:Petitioner|Respondent|Applicant)|APP for|CORAM\s*:)/i.test(trimmed))flush();
 if(frontMatter&&/^(?:HIGH COURT OF JUDICATURE AT|IN THE HIGH COURT FOR|AT (?:HYDERABAD|JABALPUR)|APPLICATION U\/S|Court No\.|CRIMINAL PETITION No\.|MCRC No\.|Cont\. Case \(Civil\)|W\.P\.\(C\)\. No\.|Counsel for|For Opp\. Parties|For the O\.P\.|Order No\.\s*\d+\s+Dated:|COURT[’']S OR JUDGE[’']S ORDERS)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(/^(?:Digitally signed by|Uploaded on\s+\d|Whether speaking\/reasoned:|Whether reportable:)/i.test(trimmed)){flush();const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}
 const markdownHeading=trimmed.match(/^#{1,6}\s+(.+)$/);
 if(markdownHeading){flush();const h=document.createElement('h3');h.className='court-document-heading';h.textContent=markdownHeading[1];sheet.append(h);continue}
 if(frontMatter&&/^(?:NAGPUR BENCH|[A-Z]+ BENCH AT|CIVIL APPLICATION|FIRST APPEAL STAMP|Office Notes,|(?:Ms|Mr|Shri|Smt)\.?\s|DATE\s*:)/i.test(trimmed)){flush();paragraph.push(line);if(!/^Office Notes,/i.test(trimmed))flush();continue}
 if(frontMatter&&/^(?:Vs\.?|V\.)$/i.test(trimmed)){flush();const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(frontMatter&&/^(?:Executive Engineer,)/i.test(trimmed))flush();
 if(frontMatter&&/^(?:Two weeks time|Heard learned|Heard the learned|The Court made the following Order|The present application has been|Learned counsel appearing|Learned counsel for the|During hearing)/i.test(trimmed)){flush();frontMatter=false}
 if(/^[-=_\s]{5,}$/.test(trimmed)){flush();const rule=document.createElement('hr');rule.className='court-source-rule';sheet.append(rule);continue}
 if(/^(?:APPEAL FROM ORDER|FOR APPROVAL AND SIGNATURE|HON['’]?BLE|APPEARANCE\s*:|CORAM\s*:|DATE OF DECISION\s*:)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 const running=trimmed.match(/^([A-Za-z][A-Za-z .'-]{0,35})\s+(\d{1,4})\s+(\d+-[A-Z][A-Z0-9-]+-\d{4})$/i);
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&running&&repeatedHeader(running)){
 flush();if(sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent='Page '+running[2];marker.title=trimmed;sheet.append(marker);const header=document.createElement('p');header.className='court-running-header';header.textContent=trimmed;sheet.append(header);continue
 }
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&!footerPages&&/^(?:page\s*(?:no\.?\s*#?\s*)?\d+(?:\s*(?:of|\/)\s*\d+)?|[-–]\s*\d+\s*[-–])$/i.test(trimmed)){
 flush();const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent=trimmed.replace(/^page\s*(?:no\.?\s*#?\s*)?/i,'Page ');if(!explicitPages||Number(explicitMarkers.find(x=>x.i===lineIndex)?.m.slice(1).find(Boolean))===1){sheet.append(marker);continue}if(sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}sheet.append(marker);continue
 }
 if(/^(?:JUDGMENT|JUDGEMENT|ORDER|COMMON ORDER|ORAL ORDER|ORAL JUDGMENT|ORAL JUDGEMENT|COMMON JUDGMENT|JUDGMENT\s*(?:&|AND)\s*ORDER|REASONS|FINAL ORDER|OPERATIVE ORDER|BACKGROUND|FACTS|CONCLUSION|VERSUS|VESUS|VS\.?|BEFORE|P\.C\.)\s*[:.]?$/i.test(trimmed)){
 flush();if(!/^(?:VERSUS|VESUS|VS\.?|BEFORE)/i.test(trimmed))frontMatter=false;const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue
 }
 if(/^(?:(?:\d{1,3}(?:\.\d{1,3})*|[ivxlcdm]{1,7})[.)]|\[\d{1,4}\])\s+\S/i.test(trimmed)){flush();if(!frontMatter||!/^\d+\.\s+Whether\b/i.test(trimmed))frontMatter=false}
 if(frontMatter&&/^(?:IN THE HIGH COURT|ORDINARY ORIGINAL CIVIL JURISDICTION|COMPANY PETITION NO\.?|CORAM\s*:|MR\.|MS\.|M\/S\.)/i.test(trimmed))flush();
 if(frontMatter&&/(?:…|\.{3})\s*(?:Petitioners?|Respondents?)$/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(frontMatter&&paragraph.length&&/^(?:CASE NO\.?|ADVOCATE FOR|HONOURABLE|DATE\s*:)/i.test(paragraph[0].trim()))flush();
 if(frontMatter&&/^(?:\d{1,3}\s*:|THE .*HIGH COURT|THE STATE OF|CASE NO\.?|ADVOCATE FOR|HONOURABLE|DATE\s*:)/i.test(trimmed))flush();
 paragraph.push(line);
 }
 flush();body.replaceChildren(fragment);
 document.querySelector('.court-actions').hidden=false;
 const font=document.querySelector('#court-font');font.hidden=false;
 const setFont=large=>{body.classList.toggle('large-text',large);font.setAttribute('aria-pressed',String(large));font.setAttribute('aria-label',large?'Restore judgment text size':'Increase judgment text size');font.querySelector('span').textContent=large?'Reset size':'Text size'};
 try{setFont(localStorage.getItem('oli-court-large')==='1')}catch(e){}
 font.onclick=()=>{const large=!body.classList.contains('large-text');setFont(large);try{localStorage.setItem('oli-court-large',large?'1':'0')}catch(e){}};
 const $=id=>document.getElementById(id);
 $('court-tools').hidden=false;
 const sheets=Array.from(body.querySelectorAll('.court-sheet')),select=$('court-page-select');
 let page=0;
 const updatePage=i=>{page=i;select.value=String(i);$('court-prev').disabled=i===0;$('court-next').disabled=i===sheets.length-1;$('court-progress').value=(i+1)/sheets.length};
 const goPage=i=>{if(i<0||i>=sheets.length)return;updatePage(i);sheets[i].scrollIntoView({block:'start'})};
 if(sheets.length>1){$('court-pages').hidden=false;$('court-progress').hidden=false;sheets.forEach((sheet,i)=>{const option=document.createElement('option');option.value=String(i);option.textContent='Page '+(i+1)+' of '+sheets.length;select.append(option)});updatePage(0);select.onchange=()=>goPage(Number(select.value));$('court-prev').onclick=()=>goPage(page-1);$('court-next').onclick=()=>goPage(page+1);let pending=false;window.addEventListener('scroll',()=>{if(pending)return;pending=true;requestAnimationFrame(()=>{pending=false;let i=0;for(let n=0;n<sheets.length;n++){if(sheets[n].getBoundingClientRect().top<=innerHeight*.35)i=n;else break}updatePage(i)})},{passive:true})}
 const ruling=Array.from(body.querySelectorAll('h3:not(.court-document-heading)')).find(h=>/^(?:JUDG[EM]+NT|ORDER|COMMON ORDER|ORAL ORDER|ORAL JUDGMENT|ORAL JUDGEMENT|O\s+R\s+D\s+E\s+R|C\s*A\s*V\s+ORDER|PER COURT|JUDGMENT\s*(?:&|AND)\s*ORDER)\s*[:.\-]*$/i.test(h.textContent));
 if(ruling){$('court-start').hidden=false;$('court-start').onclick=()=>ruling.scrollIntoView({block:'start'})}
 const region=document.querySelector('.court-reading-region'),full=$('court-fullscreen');let savedY=0;
 const toggleFocus=()=>{const entering=!region.classList.contains('court-focus');if(entering)savedY=window.scrollY;region.classList.toggle('court-focus',entering);document.body.classList.toggle('court-focus-lock',entering);full.setAttribute('aria-pressed',String(entering));full.setAttribute('aria-label',entering?'Exit full screen reading':'Full screen reading');full.querySelector('path').setAttribute('d',entering?'M3 8h5V3m13 5h-5V3M8 21v-5H3m13 5v-5h5':'M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5');if(entering){body.scrollTop=0;if(page>0&&sheets[page])body.scrollTop=sheets[page].offsetTop-body.offsetTop}else window.scrollTo(0,savedY)};
 full.onclick=()=>{if(region.classList.contains('court-focus')){if(document.fullscreenElement===region&&document.exitFullscreen){document.exitFullscreen().catch(()=>{});}toggleFocus();return}toggleFocus();if(region.requestFullscreen){try{region.requestFullscreen().catch(()=>{})}catch(e){}}};
 document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&region.classList.contains('court-focus'))toggleFocus()});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&region.classList.contains('court-focus')&&!document.fullscreenElement)toggleFocus()});
 body.addEventListener('scroll',()=>{if(!region.classList.contains('court-focus')||sheets.length<2)return;let i=0;for(let n=0;n<sheets.length;n++){if(sheets[n].getBoundingClientRect().top<=innerHeight*.35)i=n;else break}updatePage(i)},{passive:true});
 $('court-print').onclick=()=>{document.querySelector('.court-more').open=false;window.print()};document.querySelector('.court-menu').addEventListener('click',e=>{if(e.target.closest('button'))document.querySelector('.court-more').open=false});document.addEventListener('click',e=>{const menu=document.querySelector('.court-more');if(!menu.contains(e.target))menu.open=false});
 const panel=$('court-search-panel'),query=$('court-query'),count=$('court-match-count');let matches=[],active=-1;
 const showMatch=i=>{if(!matches.length)return;matches[active]?.classList.remove('current-match');active=(i+matches.length)%matches.length;matches[active].classList.add('current-match');matches[active].scrollIntoView({block:'center'});count.textContent=(active+1)+' of '+matches.length};
 const clearMatches=()=>{for(const mark of matches){const parent=mark.parentNode;mark.replaceWith(document.createTextNode(mark.textContent));parent.normalize()}matches=[];active=-1};
 const find=()=>{clearMatches();const q=query.value.trim();if(!q){count.textContent='';return}const walker=document.createTreeWalker(body,NodeFilter.SHOW_TEXT);const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);for(const node of nodes){const value=node.nodeValue,lower=value.toLowerCase(),needle=q.toLowerCase();let pos=0,i=lower.indexOf(needle);if(i<0)continue;const f=document.createDocumentFragment();while(i>=0){f.append(document.createTextNode(value.slice(pos,i)));const mark=document.createElement('mark');mark.textContent=value.slice(i,i+q.length);f.append(mark);matches.push(mark);pos=i+q.length;i=lower.indexOf(needle,pos)}f.append(document.createTextNode(value.slice(pos)));node.replaceWith(f)}count.textContent=matches.length?matches.length+' matches':'No matches';if(matches.length)showMatch(0)};
 $('court-find').onclick=()=>{panel.hidden=!panel.hidden;$('court-find').setAttribute('aria-expanded',String(!panel.hidden));if(panel.hidden){clearMatches();query.value='';count.textContent=''}else query.focus()};
 query.addEventListener('input',find);$('court-match-prev').onclick=()=>showMatch(active-1);$('court-match-next').onclick=()=>showMatch(active+1);
 document.querySelector('#court-share').onclick=async()=>{const feedback=document.querySelector('#court-feedback');try{if(navigator.share){await navigator.share({title:document.title,url:canonical.href});return}await navigator.clipboard.writeText(canonical.href);feedback.textContent='Link copied.'}catch(e){if(e.name==='AbortError')return;feedback.textContent='Copy the page address from your browser to share.'}feedback.hidden=false};
 // Optional reviewed explanation; a missing record never blocks the original.
 try {
 const response=await fetch('/assets/judgment-explanations/'+id+'.json');
 if(response.ok){
 const item=await response.json();
 if(item.summary && item.source_sha && item.evidence){
 const section=document.createElement('section');section.className='tldr';
 const append=(tag,value)=>{const el=document.createElement(tag);el.textContent=value;section.append(el)};
 append('h2','Summary');append('p',item.summary);
 for(const [label,key] of [['Case background','background'],['Legal issue','issue'],['Court reasoning','reasoning']]){
 if(item[key]){append('h3',label);append('p',item[key]);}
 }
 append('small','AI-written explanation of the archived order. Later appeals and current legal status have not been verified. Reviewed '+item.reviewed+'. Evidence: '+item.evidence);
 const source=document.createElement('a');source.href=item.source;source.textContent='Reviewed archive source';const links=document.createElement('div');links.className='court-summary-links';links.append(source);section.append(links);
 const jump=document.createElement('a');jump.href='#judgment-text';jump.className='court-jump';jump.textContent='Read full judgment ↓';links.append(jump);
 document.querySelector('#court-explanation').append(section);
 description.content=item.summary;
 title(caseName||item.title);
 document.title=(caseName?'':item.title+' · ')+heading+' | Open Law India';
 structured.textContent=JSON.stringify({...JSON.parse(structured.textContent),name:item.title+' · '+heading,description:item.summary});
 }
 }
 }catch{}

 // Track successfully loaded court documents without sending case identifiers.
 try{
 const test=new URLSearchParams(location.search).get('internal')==='1';
 if(!test&&!navigator.webdriver&&!/Lighthouse|PageSpeed|HeadlessChrome/i.test(navigator.userAgent)&&localStorage.getItem('oli-exclude')!=='1'){
 window.dataLayer=window.dataLayer||[];
 window.gtag=function(){window.dataLayer.push(arguments)};
 window.gtag('js',new Date());
 window.gtag('config','G-6PSB6QYQCQ',{page_location:location.origin+location.pathname,page_title:'Court order | Open Law India',page_referrer:document.referrer.split(/[?#]/)[0],allow_google_signals:false,allow_ad_personalization_signals:false});
 const tag=document.createElement('script');tag.async=true;tag.src='https://www.googletagmanager.com/gtag/js?id=G-6PSB6QYQCQ';document.head.append(tag);
 }
 }catch{}
 }catch{fail('This decision could not be loaded. Open the archive source below.')}
})();
</script>"""
    # Publish only reviewed records, partitioned by document ID; no archive-wide download.
    records=json.loads((ROOT/"content/explanations/judgments.json").read_text(encoding="utf-8"))
    for ident,item in records.items():
        if not re.fullmatch(r"[\w/-]+",ident) or ".." in ident or not re.fullmatch(r"[0-9a-f]{40}",item["source_sha"]):
            raise ValueError("Invalid judgment enrichment ID or source revision")
        dest=OUT/"assets/judgment-explanations"/(ident+".json")
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(item,ensure_ascii=False),encoding="utf-8")
    (order/"index.html").write_text(shell.replace("</body>",script+"</body>",1),encoding="utf-8")
    # Frozen 2026-12-21 snapshot. Never traverse the archive on a website build.
    cache=ROOT/".court-snapshot"
    cache.mkdir(exist_ok=True)
    names=["sitemap-courts-supreme-court-0001.xml.gz"]+[
        f"sitemap-courts-high-courts-{n:04}.xml.gz" for n in range(1,314)]
    index="sitemap-courts.xml"
    def restore(name):
        path=cache/name
        for attempt in range(3):
            try:
                if path.is_file():
                    data=path.read_bytes()
                else:
                    with ur.urlopen(SITE+"/"+name,timeout=35) as response:
                        data=response.read(4*1024*1024)
                if name==index:
                    locations=[e.text for e in ET.fromstring(data).findall(".//{*}loc")]
                    if sorted(locations)!=sorted(SITE+"/"+n for n in names):
                        raise ValueError("Unexpected court sitemap index")
                elif len(data)<100 or not data.startswith(b"\x1f\x8b") or len(data)>=4*1024*1024:
                    raise ValueError("Invalid court sitemap "+name)
                if not path.exists():path.write_bytes(data)
                shutil.copyfile(path,OUT/name)
                return
            except Exception:
                path.unlink(missing_ok=True)
                if attempt==2:raise
                time.sleep(1+attempt)
    print("Reusing court snapshot:",sum((cache/n).is_file() for n in [index]+names),"cached files",flush=True)
    restore(index)
    with cf.ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(restore,names))
    return ["/"+n for n in names]

def build():
    add_community_pages()
    dirs={path:contents(path) for path,_ in CATS}
    acts=[x for x in dirs["central/acts"] if x["type"]=="dir"]
    articles=[x for x in dirs["constitution"] if x["type"]=="file" and re.fullmatch(r"art-[\w-]+\.md",x["name"])]
    if not acts or not articles:raise ValueError("Missing archive indexes; refusing incomplete deployment")
    proposal_repo="afsalkhanmdt/open-law-india-proposals"
    proposal_gh="https://github.com/"+proposal_repo
    tasks=[("guide","CONTRIBUTING.md",proposal_repo,"main")]
    tasks += [("laws/"+x["path"],x["path"]+"/README.md",REPO,"main") for x in acts]
    tasks += [("laws/"+x["path"],x["path"],REPO,"main") for x in articles]
    proposals=[]
    for p in snapshot("proposals"):
        if p["state"]!="open": continue
        key="proposals/"+{1:"2",2:"new-2"}.get(p["number"],str(p["number"]))
        proposals.append((key,p))
        tasks.append((key,p["path"],p["repo"],p["sha"]))
    # Fail closed when core content cannot be retrieved. Optional individual
    # source omissions are never advertised as full, indexable document pages.
    texts=fetch_many(tasks)
    # Retry missing enriched archive sources through the independent GitHub contents API.
    # Keep the existing publication validation: never publish a summary without its source.
    import base64
    required=set(json.loads((ROOT/"content/explanations/constitution.json").read_text(encoding="utf-8")))
    for key,archive_path,repo,ref in tasks:
        if key in required and not texts.get(key):
            try:
                record=get("https://api.github.com/repos/"+repo+"/contents/"+encoded(archive_path)+"?ref="+ref,True)
                if record.get("encoding")!="base64":raise ValueError("Unsupported archive encoding")
                texts[key]=base64.b64decode(record["content"]).decode("utf-8")
                print("Recovered enriched source:",key,flush=True)
            except Exception as exc:
                print("Required source recovery failed:",key,type(exc).__name__,flush=True)
    if not texts.get("guide"):raise ValueError("Contribution guide unavailable")
    if sum(bool(texts.get("laws/"+x["path"])) for x in articles)<len(articles)*0.9:
        raise ValueError("Too many constitution articles unavailable")
    if sum(bool(texts.get("laws/"+x["path"])) for x in acts)<len(acts)*0.9:
        raise ValueError("Too many Act summaries unavailable")
    if any(not texts.get(k) for k,_ in proposals):raise ValueError("Proposal text unavailable")
    # Allocate URLs before writing indexes and links.
    for path,name in CATS: ROUTES["laws/"+path]="/laws/"+encoded(path)+"/"
    ROUTES.update({"":"/","laws":"/laws/","proposals":"/proposals/","contribute":"/contribute/","about":"/about/"})
    for x in acts:
        k="laws/"+x["path"]
        if texts.get(k): ROUTES[k]="/"+encoded(k)+"/"
    for x in articles:
        k="laws/"+x["path"]
        if texts.get(k): ROUTES[k]="/"+encoded(k.removesuffix(".md"))+"/"
    for k,p in proposals:ROUTES[k]="/proposals/"+SLUGS.get(k,k.split("/")[1])+"/"
    for x in acts:
        k="laws/"+x["path"]; t=texts.get(k)
        if not t:continue
        name=re.sub(r"^#+\s*","",t.splitlines()[0]).strip() or title(x["path"])
        body=head(name,"Act record in the Open Law India archive")+notice()+link("Browse individual sections","/reader/?path="+up.quote(k,safe=""),"btn")+ " "+link("Original archive",source(x["path"],True))+markdown(t)
        add(k,ROUTES[k],name,f"Read the archive record and source documents for {name}.",body,"laws")
    for x in articles:
        k="laws/"+x["path"];t=texts.get(k)
        if not t:continue
        article_title=title(x["path"]).replace("Art ","Article ",1)
        number, separator, subject=article_title.partition(" — ")
        name=number+" of the Indian Constitution"+(separator+subject if subject else "")
        desc=PLAIN_SUMMARIES.get(k) or f"Read the archived text of {name}, with the original article and version history."
        add(k,ROUTES[k],name,desc,head(name)+notice()+link("Original article and version history",source(x["path"]))+markdown(t),"laws")
    for path,name in CATS:
        k="laws/"+path
        rows=[(title(x["name"]),href("laws/"+x["path"])) for x in dirs[path]]
        if path=="constitution":
            rows=[(label,url) for label,url in rows if label.lower()!="readme"]
            body=head(name)+'<div class="constitution-directory">'+listing(rows)+'</div>'+notice("Independent archive. Verify current law against official sources.")+link("Source directory",source(path,True))
        else:
            body=head(name,"Browse the archive by document or directory.")+notice()+listing(rows)+link("Source directory",source(path,True))
        if path=="courts":
            body+='<h2>Browse selected court archives</h2><p>Explore archived decisions by court and bench.</p>'+"".join(link(label,href("laws/courts/"+folder),"item") for label,folder in [("Supreme Court of India","supreme-court"),("Bombay High Court — Appellate Side","high-courts/bombay/appellate-side"),("Bombay High Court — Original Side","high-courts/bombay/original-side"),("Gujarat High Court — Principal Bench","high-courts/gujarat/principal"),("High Court of Karnataka — Dharwad Bench","high-courts/karnataka/dharwad")])
        if path=="courts":
            body+='<h2>Judgment discovery pilot</h2>'+link("Gujarat High Court — 20 June 2000","/laws/courts/discovery/gujarat/2000/06/20/","item")
        add(k,ROUTES[k],name,f"Browse {name.lower()} in the Indian law archive.",body,"laws")
    pilot_url="/laws/courts/discovery/gujarat/2000/06/20/"
    pilot_ids=["gjhc240003501994-1","gjhc240004761993-1","gjhc240016221982-1","gjhc240020731999-1","gjhc240024221982-1","gjhc240045871981-1","gjhc240047281997-1","gjhc240048201989-1","gjhc240049251989-1","gjhc240049481991-1","gjhc240049571997-1","gjhc240054621989-1","gjhc240055521989-1","gjhc240056751987-1","gjhc240058091989-1","gjhc240059891992-1","gjhc240061121997-1","gjhc240061182000-1","gjhc240061821991-1","gjhc240064421997-1","gjhc240075051991-1","gjhc240075061991-1","gjhc240075071991-1","gjhc240075221990-1","gjhc240075861990-1","gjhc240084671988-1","gjhc240088681987-1","gjhc240090312000-1","gjhc240091881988-1","gjhc240092591987-1","gjhc240093961988-1","gjhc240095711988-1","gjhc240095931988-1","gjhc240095941988-1","gjhc240095951988-1","gjhc240095961988-1","gjhc240095971988-1","gjhc240095981988-1","gjhc240095991988-1","gjhc240096331988-1","gjhc240096341988-1","gjhc240096351988-1","gjhc240096361988-1","gjhc240096371988-1","gjhc240096391988-1","gjhc240096401988-1","gjhc240096411988-1","gjhc240096421988-1","gjhc240096761988-1","gjhc240096771988-1","gjhc240096781988-1","gjhc240096791988-1","gjhc240096801988-1","gjhc240096811988-1","gjhc240096821988-1","gjhc240096831988-1","gjhc240096841988-1","gjhc240096851988-1","gjhc240097682000-1","gjhc240097751988-1","gjhc240097761988-1","gjhc240097771988-1","gjhc240097781988-1","gjhc240097791988-1","gjhc240097801988-1","gjhc240097811988-1","gjhc240099111988-1","gjhc240099121988-1","gjhc240099131988-1","gjhc240099141988-1","gjhc240099651988-1","gjhc240100211988-1","gjhc240104091988-1","gjhc240104101988-1","gjhc240104321989-1","gjhc240105191988-1","gjhc240105201988-1","gjhc240105211988-1","gjhc240110421994-1","gjhc240112481988-1","gjhc240119211988-1","gjhc240128952000-1","gjhc240134761993-1","gjhc240139101999-1","gjhc240143741990-1","gjhc240143811997-1","gjhc240145481999-1","gjhc240171321999-1","gjhc240177381999-1","gjhc240204071996-1","gjhc240220732000-1","gjhc240225951996-1","gjhc240242512000-1"]
    pilot_label="Gujarat High Court orders — 20 June 2000"
    pilot_desc="Browse 93 archived Gujarat High Court orders dated 20 June 2000 by record identifier."
    pilot_rows=[(record.upper(),"/laws/courts/order/?id=high-courts/gujarat/principal/2000/06/20/"+record) for record in pilot_ids]
    add("laws/courts/discovery/gujarat/2000/06/20",pilot_url,pilot_label,pilot_desc,head(pilot_label,pilot_desc)+notice()+listing(pilot_rows)+link("Browse all court archives","/laws/courts/"),"laws")
    add("laws","/laws/","Browse Indian law","Browse constitutional articles, Central Acts and legal archive categories.",head("Browse Indian law")+cards([(name,href("laws/"+path)) for path,name in CATS],compact=True)+notice("Independent archive with incomplete coverage. Verify current law, amendments and commencement dates against official sources."),"laws")
    records=[]
    for key,p in proposals:
        name=re.sub(r"^\[Public Law Proposal\]\s*(India:\s*)?","",p["title"],flags=re.I)
        p["timing"]=draft_timing(texts[key])
        excerpt=next((line for line in texts[key].splitlines() if len(line)>55 and not line.startswith(("#","**","-"))),"Read the citizen draft below.")
        guide=civic.GUIDES.get(p["number"],(excerpt[:320],"Consider who would be affected.","What problem would this address?","What safeguards are missing?",["See the source draft for the proposed wording."]))
        records.append((key,href(key),name,p,guide))
    for record in records:
        key,url,name,p,guide=record
        body=civic.proposal(record,[r for r in records if r!=record],texts[key],markdown,discussion)
        add(key,url,name,"Citizen draft · "+guide[0],body,"proposals")
    promoted=add_snapshots()
    props=head("Public proposals","Read a citizen draft and share your opinion. These drafts have no legal force.")
    props+=link("Raise a public issue","/issues/","btn")+" "+link("Submit a proposal","/contribute/","btn outline")
    props+='<h2>Open for discussion</h2>'+civic.cards(records)+'<section id="saved"></section><div id="participation"></div>'
    if promoted:props+='<h2>Community working drafts</h2>'+cards(promoted)
    props+='<details><summary>How community drafts are selected</summary><p>Working drafts must have a screened clause, an official-domain reference, at least 24 hours for review, two published responses and a proposed amendment of at least 60 characters. Open reports on the draft pause selection. We check the source address only. Publication does not confirm the evidence, independent authorship, legal validity or public support.</p></details>'
    props+='<p>'+link("Start with a public issue","/issues/")+" · "+link("Track a submission","/track/")+'</p>'
    add("proposals","/proposals/","Citizen proposals","Public legislative proposals for India, open for review.",props,"proposals")
    add("ideas","/ideas/","Citizen draft","Read a citizen idea and discuss its draft clause.",head("Citizen draft","Independent citizen suggestion · No official legislative status.")+'<div id="idea-details"></div>'+discussion("idea"),index=False)
    add("contribute","/contribute/","Contribute","Learn how to submit a citizen legislative proposal.",head("Propose a change","Describe one problem and how you would solve it. If your submission passes screening, it will open for discussion with an AI-assisted draft clause. Save your private receipt to check its status. This does not introduce a bill in Parliament.")+"""<section class="community" data-topic="ideas"><h2>Submit an idea</h2><form id="idea"><label>Proposal title<input required maxlength="100" minlength="8" name="title"></label><label>Who is affected and what goes wrong?<textarea required minlength="30" maxlength="800" name="problem"></textarea></label><label>What should change and what safeguards would help?<textarea required minlength="30" maxlength="800" name="change"></textarea></label><p>Include an official reference if possible. Consider who would enforce the change, the costs, rights and safeguards. Screened drafts with evidence and discussion may become searchable working drafts. Leave out personal details and accusations. Read the <a href="/privacy/">participation rules</a> before posting.</p><label><input type="checkbox" id="idea-consent" required> I agree to automated screening and public display of my proposal.</label><div class="actions"><button type="submit" id="idea-submit" class="btn" disabled>Submit proposal</button><button type="button" id="download-copy" class="share">Download a copy</button></div><noscript>Enable JavaScript to submit your proposal or download a copy.</noscript><p id="draft-status" role="status"></p></form></section><details><summary>Optional GitHub contribution guide</summary><p>For contributors who prefer to submit a formal draft through GitHub.</p>"""+link("Fork the citizen proposals repository",proposal_gh+"/fork","btn")+markdown(texts["guide"])+"</details>")
    add("about","/about/","About Open Law India","Independent public initiative for legal transparency and citizen proposals.",head("About Open Law India","An independent, non-partisan citizen initiative.")+"<h2>How the archive works</h2><p>We collect legislative records and link to the available evidence. Check the dated entries and original documents before relying on a summary. Citizen drafts express their authors’ views. Anyone can flag a missing source or suggest a correction on <a href='https://github.com/afsalkhanmdt/open-law-india-web/issues'>the project issue tracker</a>.</p><p>The archive originates from "+link("lexifina/india-law","https://github.com/lexifina/india-law")+". This is not a government website or a source of legal advice.</p>"+notice()+link("Archive methodology and limitations",GH+"/blob/main/README.md"))
    recent_updates(proposals)
    add("recent","/recent/","Legislative updates","Latest bills and proposals.",civic.updates(civic.feed(EVENTS,PAGES)))
    add("","/","Open Law India","Understand India's laws. Discuss changes. Help shape better laws.",civic.home(records,civic.feed(EVENTS[:4],PAGES)))
    add("search","/search/","Search the archive","Search published pages by title, summary or jurisdiction.",'<h1 class="search-heading">Search the archive</h1>'+SEARCH+civic.topics()+"""<div class="search-controls"><p id="total" role="status">Loading index…</p><button type="button" id="open-search-filters" class="share">☷ Filters</button></div><dialog id="search-filters"><div class="search-controls"><h2>Filters</h2><button type="button" id="close-search-filters" class="share" aria-label="Close filters">×</button></div><div class="find"><select id="year" aria-label="Year"><option value="">All years</option></select><select id="status" aria-label="Legislative status"><option value="">All statuses</option></select><select id="kind" aria-label="Document type"><option value="">All types</option><option>Law</option><option>Bill</option><option>Proposal</option></select><select aria-label="Jurisdiction" id="region"><option value="">All states</option></select></div><div class="search-controls"><button type="button" id="reset-search-filters" class="share">Clear filters</button><button type="button" id="apply-search-filters" class="btn">Show results</button></div></dialog><p class="search-scope muted">Search covers indexed records, not the entire court archive.</p><ol id="matches"></ol><button id="more" class="btn" hidden>More results</button><noscript>Enable JavaScript for search or browse the archive from the menu.</noscript>""")
    add("privacy","/privacy/","Privacy and participation","How we handle drafts, analytics and comments.",head("Privacy and participation")+"""<h2>Reading and drafting</h2><p><a href="/analytics-preferences/">Manage analytics on this browser</a>. Receipt checks and preference pages run without Google Analytics. Receipt codes are private. Save yours when you submit.</p><p>GitHub Pages hosts this site. Google Analytics measures page visits and interactions. Your browser may send the page address, device details and network information to these providers. Keep sensitive details out of searches. Theme preferences and followed discussion IDs may be stored on this device. Following works in this browser.</p><p>Draft downloads and text comparisons run in your browser. GitHub contributions are public and subject to GitHub’s terms.</p><h2>Proposal votes</h2><p>Your browser saves a separate random key for each proposal. Cloudflare stores a keyed hash and your choice until you remove your vote. Only totals are public. A temporary code derived from your network address limits repeated voting. Clearing browser data removes your ability to change a saved vote. These counts represent browser votes and may include repeat voters.</p><h2>Community rules</h2><p>Discuss the policy, cite evidence and respect other contributors. Avoid personal information, threats, advertising and allegations about individuals. When posting is enabled, Cloudflare processes submitted text for automated screening and draft generation and stores entries in D1. Draft clauses may contain errors. Reported posts are flagged for review. A short-lived code derived from the network address limits repeated posting. Published text is public. Held entries are visible to project administrators. Automated checks may hold an entry for review or miss a problem. Report concerns with the page URL and entry number via <a href="https://github.com/afsalkhanmdt/open-law-india-web/issues">the issue tracker</a>. Do not repeat sensitive information there.</p>""")
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30))).date()
    start=today-dt.timedelta(days=6)
    digest=[(d,n,u,k) for d,n,u,k in EVENTS if len(d)==10 and str(start)<=d<=str(today)]
    items="".join("<li>"+E(d+" · "+k)+"<br>"+link(n,u)+"</li>" for d,n,u,k in digest)
    add("week","/week/","This week in legislation","Seven days of dated legislative events and citizen drafts.",head("This week in legislation",f"{start} to {today} · India")+notice("Selected records only. Entries without an exact date are excluded.")+("<ol>"+items+"</ol>" if items else "<p>No dated records in this period.</p>")+link("View recent history","/recent/","btn"))
    add("tools","/tools/","Follow and compare","Legislative updates, open data and text comparison.",head("Follow and compare")+"""<h2>Follow legislative updates</h2><p>Read the <a href="/week/">seven-day digest</a> or add the <a href="/updates.xml">RSS feed</a> to your reader for the latest dated records. For research, download the <a href="/catalog.json">JSON catalogue</a> of indexed laws, bills and proposals. Dates may have month precision. Coverage is incomplete.</p><h2>Compare two versions</h2><p>Paste one clause per line. Unchanged clauses are skipped. Check the original sources for context.</p><label>Earlier text<textarea id="before"></textarea></label><label>Revised text<textarea id="after"></textarea></label><button class="btn" id="compare">Compare text</button><div id="changes" aria-live="polite"></div>""")
    # The on-demand reader covers deeper archive paths without declaring every
    # one of the millions of archived documents an indexed page.
    add("@reader","/reader/","Archive reader","Browse documents not pre-rendered in the sitemap.",head("Archive reader","Loading document from the public repository."),index=False)
    template=(ROOT/"index.html").read_text(encoding="utf-8")
    css=re.search(r"<style>(.*?)</style>",template,re.S).group(1)
    js=re.search(r"<script>(.*?)</script>",template,re.S).group(1)
    js=js.replace("const route=(section,path='')=>'#/'+section+(path?'/'+enc(path):'');",
       "const route=(section,path='')=>{if(section==='laws'&&path.startsWith('courts/')&&path.endsWith('.md'))return '/laws/courts/order/?id='+path.slice(7,-3);const key=section+(path?'/'+path:'');return SEO_ROUTES[key]||('/reader/?path='+encodeURIComponent(key))};")
    js=js.replace("function render(){", r"""function render(){
      if(location.hash.startsWith('#/')&&app.hasAttribute('data-static')){
        const target=location.hash.slice(2)
        const path=target.startsWith('laws/')?'/reader/?path='+encodeURIComponent(target):'/'+target+(target?'/':'')
        location.replace(/^\/(?:laws|proposals|about|contribute|recent|reader)\b/.test(path)?path:'/')
        return
      }""")
    js=js.replace("String(v).startsWith('#/')?v:safeURL(v)","String(v).startsWith('#/')||(String(v).startsWith('/')&&!String(v).startsWith('//'))?v:safeURL(v)")
    js=js.replace("href:'#/'","href:'/'")
    js=js.replace("&&/^\\\\d+$/.test(path)","&&/^\\d+$/.test(path)")
    js=js.replace("let g=++generation;app.replaceChildren();let parts=location.hash.replace(/^#\\/?/,'').split('/');",
       """let g=++generation;let legacy=location.hash.startsWith('#/');let normalized=location.pathname.endsWith('/')?location.pathname:location.pathname+'/';let key=legacy?location.hash.slice(2):normalized==='/reader/'?(new URLSearchParams(location.search).get('path')||'laws'):(SEO_REVERSE[normalized]||'');let staticPage=!legacy&&normalized!='/reader/'&&Object.prototype.hasOwnProperty.call(SEO_REVERSE,normalized);if(!legacy&&app.hasAttribute('data-static'))return;if(!staticPage){app.replaceChildren();if(normalized!=='/reader/'&&!legacy&&normalized!=='/'){app.textContent='Page not found. Please return to the archive overview.';return}}let parts=key.split('/');""")
    if "SEO_REVERSE[normalized]" not in js or "return SEO_ROUTES[key]" not in js:raise ValueError("Template routing changed")
    template=re.sub(r"<style>.*?</style>",'<link rel="stylesheet" href="/assets/site.css">',template,flags=re.S)
    template=re.sub(r"<script>.*?</script>",'<script src="/assets/routes.js"></script><script src="/assets/site.js"></script>',template,flags=re.S)
    template=template.replace('href="#/"','href="/"')
    css=(ROOT/"scripts/civic.css").read_text()+"""
#app:has(#matches) .search-heading{font-size:1.25rem;margin:0 0 12px}
main:has(#matches) .topics{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
main:has(#matches) .topics a{flex:none;white-space:nowrap;display:flex;flex-direction:row;align-items:center;gap:6px;padding:8px 12px;min-height:40px}
main:has(#matches) .topics svg{display:block;width:17px;height:17px}
.search-controls{display:flex;align-items:center;justify-content:space-between;gap:12px}
.search-controls p,.search-controls h2{margin:0}
main:has(#matches) .search-controls{margin-top:12px}
#search-filters{color:var(--ink);background:var(--white);border:1px solid var(--line);border-radius:16px;padding:20px;width:min(90vw,480px);max-height:85vh}
#search-filters::backdrop{background:#0008}
@media(max-width:600px){#search-filters{position:fixed;inset:auto 0 0;margin:0;width:100%;max-width:none;box-sizing:border-box;border-radius:16px 16px 0 0}}
#matches li{border:0;border-bottom:1px solid var(--line);border-radius:0;background:transparent;padding:14px 0;margin:0}
#matches a{min-height:0;margin:5px 0}
#matches p{font-size:.9rem;line-height:1.5;margin:6px 0}
.search-scope{font-size:.8rem;margin:8px 0}
.constitution-directory .listing{padding:0;border:0;background:transparent}
.constitution-directory .item{padding:12px 4px}
#app:has(.constitution-directory) .tldr{padding:14px;margin:12px 0}
#app:has(.constitution-directory) .tldr h2{font-size:1rem;margin:0 0 6px}
#app:has(.constitution-directory) .tldr p{font-size:.9rem;margin:0 0 6px}
#app:has(.constitution-directory) .notice{font-size:.8rem;padding:10px}
"""
    template=template.replace("<!--nav-->",civic.nav())
    for name in ("Search","More"):
        template=template.replace("<!--"+name+"-->",civic.icon(name))
    if OUT.exists():shutil.rmtree(OUT)
    (OUT/"assets").mkdir(parents=True)
    (OUT/"favicon.svg").write_text("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 100 100\"><rect width=\"100\" height=\"100\" rx=\"20\" fill=\"#075844\"/><g stroke=\"#fff\" stroke-width=\"4\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\"><path d=\"M50 23V76 M31 77H69 M20 35H80 M29 35L17 58H41Z M71 35L59 58H83Z\"/><path d=\"M17 58Q29 72 41 58 M59 58Q71 72 83 58\"/></g><rect x=\"25\" y=\"85\" width=\"17\" height=\"4\" rx=\"2\" fill=\"#ff9933\"/><rect x=\"42\" y=\"85\" width=\"16\" height=\"4\" fill=\"white\"/><rect x=\"58\" y=\"85\" width=\"17\" height=\"4\" rx=\"2\" fill=\"#138808\"/></svg>",encoding="utf-8")
    shutil.copy(ROOT/"scripts/social.png",OUT/"assets/social.png")
    (OUT/"assets/site.css").write_text(css,encoding="utf-8")
    (OUT/"assets/site.js").write_text(js,encoding="utf-8")
    catalog=[]
    events={url:(date,kind) for date,name,url,kind in EVENTS}
    rss=ET.Element("rss",version="2.0")
    channel=ET.SubElement(rss,"channel")
    for tag,value in [("title","Open Law India"),("link",SITE+"/recent/"),("description","Selected legislative events and public drafts")]:
        ET.SubElement(channel,tag).text=value
    for date,name,url,kind in [e for e in EVENTS if e[0]][:50]:
        item=ET.SubElement(channel,"item")
        ET.SubElement(item,"title").text=name
        ET.SubElement(item,"link").text=SITE+url
        ET.SubElement(item,"description").text=date+" · "+kind
        ET.SubElement(item,"guid",isPermaLink="false").text=url+"|"+date+"|"+kind
    ET.ElementTree(rss).write(OUT/"updates.xml",encoding="utf-8",xml_declaration=True)
    for url,(key,label,desc,body,group,index) in PAGES.items():
        if not index or not key.startswith(("laws/","proposals/","bills/")):continue
        date,event=events.get(url,("",""))
        kind={"laws":"Law","proposals":"Proposal","bills":"Bill"}[key.split("/")[0]]
        catalog.append(dict(title=label,url=url,type=kind,summary=PLAIN_SUMMARIES.get(key,CATEGORY_SUMMARIES.get(key,desc)),date=date,event=event,region=event.split(" · ")[0] if kind=="Bill" else ""))
    (OUT/"catalog.json").write_text(json.dumps(catalog,ensure_ascii=False))
    (OUT/"assets/community.js").write_text("const proposalTopics="+json.dumps({href(k):k for k,_ in proposals})+";\n"+(ROOT/"scripts/compare.js").read_text()+";\n"+(ROOT/"scripts/community.js").read_text()+";\n"+(ROOT/"scripts/participation.js").read_text())
    with (OUT/"assets/community.js").open("a") as bundle:
        bundle.write("\n;"+(ROOT/"scripts/civic.js").read_text())
        bundle.write(r"""
;(function(){
 const dialog=document.getElementById('search-filters');if(!dialog)return;
 document.getElementById('open-search-filters').onclick=()=>dialog.showModal();
 for(const id of ['close-search-filters','apply-search-filters'])document.getElementById(id).onclick=()=>dialog.close();
 document.getElementById('reset-search-filters').onclick=()=>{for(const field of dialog.querySelectorAll('select')){field.value='';field.dispatchEvent(new Event('change'))}};
 const input=document.querySelector('form.find input, .find input');if(!input)return;
 const clear=document.createElement('button');clear.type='button';clear.textContent='×';clear.setAttribute('aria-label','Clear search');clear.style.flex='0 0 44px';input.after(clear);
 clear.onclick=()=>{input.value='';input.dispatchEvent(new Event('input'));input.focus()};
})();
""")
    template=template.replace("</body>",'<script src="/assets/community.js"></script></body>')
    reverse={v:k for k,v in ROUTES.items() if k!="@reader"}
    (OUT/"assets/routes.js").write_text("const SEO_ROUTES="+json.dumps(ROUTES,ensure_ascii=True)+";const SEO_REVERSE="+json.dumps(reverse,ensure_ascii=True)+";",encoding="utf-8")
    template=template.replace('<script src="/assets/','<script defer src="/assets/')
    # Refresh cached scripts when either the route table or router changes.
    for asset in ("routes.js","site.js","community.js","site.css"):
        version=hashlib.sha256((OUT/"assets"/asset).read_bytes()).hexdigest()[:16]
        template=template.replace('/assets/'+asset+'"','/assets/'+asset+'?v='+version+'"')
    enrichment=json.loads((ROOT/"content/explanations/constitution.json").read_text(encoding="utf-8"))
    act_enrichment=json.loads((ROOT/"content/explanations/acts.json").read_text(encoding="utf-8"))
    act_enrichment.update(json.loads((ROOT/"content/explanations/bills.json").read_text(encoding="utf-8")))
    expected_enrichment={"/"+key.removesuffix(".md")+"/":item for key,item in enrichment.items()}
    expected_enrichment.update(act_enrichment)
    groups={"pages":[],"laws":[],"proposals":[]}
    for url,(key,label,desc,body,group,index) in PAGES.items():
        if key not in ('', 'laws') and (key in CATEGORY_SUMMARIES or key in PLAIN_SUMMARIES):
            summary="<section class='tldr' aria-label='TL;DR'><h2>In simple terms</h2><p>"+E(CATEGORY_SUMMARIES.get(key) or PLAIN_SUMMARIES[key])+"</p><small>AI-written explanation of the archived text. Verify the original and current legal status.</small></section>"
            body=body.replace("</h1>","</h1>"+summary,1)
        if url in expected_enrichment:
            item=expected_enrichment[url]
            summary="<section class='tldr' aria-label='TL;DR'><h2>In simple terms</h2><p>"+E(item["summary"])+"</p><small>Explanation, not the original legal text.</small></section>"
            details="<section class='paper'><h2>What does this mean?</h2><p>"+E(item["explanation"])+"</p><h2>Example</h2><p>"+E(item["example"])+"</p><h2>Frequently asked question</h2><h3>"+E(item["question"])+"</h3><p>"+E(item["answer"])+"</p><p><a href='"+E(item["source"],quote=True)+"'>Reviewed source</a> · "+E(item["scope"])+" · Reviewed "+E(item["verified"])+"</p></section>"
            body=re.sub(r"<section class='tldr'[^>]*>.*?</section>","",body,count=1,flags=re.S)
            body=body.replace("</h1>","</h1>"+summary+details,1)
            desc=item["summary"]
        body=reading_order(key,body)
        page=re.sub(r"<title>.*?</title>",lambda _: "<title>"+E(label+(" | Open Law India" if label!="Open Law India" else ""))+"</title>",template,count=1)
        page=re.sub(r'<meta name="description" content="[^"]*">',lambda _: '<meta name="description" content="'+E(desc,quote=True)+'">',page,count=1)
        page=page.replace("</head>", '<link rel="icon" type="image/svg+xml" href="/favicon.svg"></head>',1)
        if key not in ("track","analytics-preferences"):
            page=page.replace("</head>", """<script>
(function(){
  const test=new URLSearchParams(location.search).get('internal')==='1'
  if(test||navigator.webdriver||/Lighthouse|PageSpeed|HeadlessChrome/i.test(navigator.userAgent))return
  try{if(localStorage.getItem('oli-exclude')==='1')return}catch{}
  window.dataLayer=window.dataLayer||[]
  window.gtag=function(){window.dataLayer.push(arguments)}
  window.gtag('js',new Date())
  window.gtag('config','G-6PSB6QYQCQ',{page_location:location.origin+location.pathname,page_referrer:document.referrer.split(/[?#]/)[0],allow_google_signals:false,allow_ad_personalization_signals:false})
  const tag=document.createElement('script')
  tag.async=true
  tag.src='https://www.googletagmanager.com/gtag/js?id=G-6PSB6QYQCQ'
  document.head.append(tag)
})()
</script></head>""",1)
        # Reader query URLs represent distinct documents; do not block rendering with an initial noindex.
        if key!="@reader":
            page=page.replace("</head>",('<link rel="canonical" href="'+E(SITE+url,quote=True)+'">' if index else '<meta name="robots" content="noindex,follow">')+"</head>",1)
        if index:
            meta=json.dumps({"@context":"https://schema.org","@type":"WebPage","name":label,"description":desc,"url":SITE+url},ensure_ascii=True).replace("<",r"\u003c")
            page=page.replace("</head>",'<link rel="alternate" type="application/rss+xml" href="/updates.xml"><meta property="og:title" content="'+E(label)+'"><meta property="og:description" content="'+E(desc)+'"><meta property="og:url" content="'+E(SITE+url)+'"><script type="application/ld+json">'+meta+'</script></head>',1)
        if index:
            page=page.replace("</head>",'<meta property="og:image" content="'+SITE+'/assets/social.png"><meta property="og:locale" content="en_IN"><meta name="twitter:card" content="summary_large_image"></head>')
        if key.startswith(("bills/","laws/","proposals/community-")):
            body=civic.toolbar(*(("Updates","/recent/") if key.startswith("bills/") else ("Laws","/laws/") if key.startswith("laws/") else ("Proposals","/proposals/")))+body
        if key.startswith("laws/") and "<article class='paper'>" in body:
            body=body.replace("<article class='paper'>","<details><summary>Read full archive entry</summary><article class='paper'>",1).replace("</article>","</article></details>",1)
            body+='<h2>Check the current law</h2>'+link("India Code","https://www.indiacode.nic.in/")+" · "+link("Raise a related issue","/issues/")
        if key=="laws":body=body.replace("</h1>","</h1>"+SEARCH,1)
        if key=="@reader":
            page=page.replace("</head>", """<script>
(function(){
 const path=new URLSearchParams(location.search).get('path')||'';
 const valid=/^laws\\/(?:constitution|central|states|union-territories|regulators|courts|tribunals)\\/[A-Za-z0-9_./% -]+\\.md$/i.test(path)&&!path.split('/').some(p=>p==='.'||p==='..');
 if(!valid){const m=document.createElement('meta');m.name='robots';m.content='noindex,follow';document.head.append(m);return}
 const c=document.createElement('link');c.rel='canonical';c.href=location.origin+'/reader/?path='+encodeURIComponent(path);document.head.append(c);
})();
</script></head>""",1)
        if key!="@reader":
            page=re.sub(r'<script defer src="/assets/routes.js[^"]*"></script>', '<script>const SEO_ROUTES={},SEO_REVERSE={};</script>', page)
        marker=' data-static'   if key!='@reader' else ''
        page=page.replace('id="app" aria-live="polite"></div>','id="app" aria-live="polite"'+marker+'>'+body+'</div>',1)
        target=OUT/url.strip("/")/"index.html";target.parent.mkdir(parents=True,exist_ok=True);target.write_text(page,encoding="utf-8")
        if index:groups[group].append(url)
    for key,slug in SLUGS.items():
        if key not in ROUTES:continue
        dest=ROUTES[key]
        if dest=="/"+key+"/":continue
        old=OUT/key
        old.mkdir(exist_ok=True,parents=True)
        (old/"index.html").write_text(f'<!doctype html><html lang="en"><head><title>Open Law India</title><link rel="canonical" href="{SITE}{dest}"><script>location.replace("{dest}"+location.search+location.hash)</script><noscript><meta http-equiv="refresh" content="0;url={dest}"></noscript></head><body><a href="{dest}">Read this proposal</a></body></html>')
    for group,urls in groups.items():write_xml("sitemap-"+group+".xml",urls)
    # Search Console URL Inspection snapshot, 2026-12-21. Only include live canonical pages.
    pending_snapshot = {
        "/laws/central/acts/",
        "/laws/central/acts/actuaries-act-2006/",
        "/laws/central/acts/apprentices-act-1961/",
        "/laws/central/acts/assam-university-act-1989/",
        "/laws/central/acts/bills-of-lading-act-2025/",
        "/laws/central/acts/boilers-act-2025/",
        "/laws/central/acts/citizenship-act-1955/",
        "/laws/central/acts/coastal-shipping-act-2025/",
        "/laws/central/acts/code-on-wages-2019/",
        "/laws/central/acts/companies-act-2013/",
        "/laws/central/acts/competition-act-2002/",
        "/laws/central/acts/dam-safety-act-2021/",
        "/laws/central/acts/delhi-sales-tax-act-1975/",
        "/laws/central/acts/depositories-act-1996/",
        "/laws/central/acts/designs-act-2000/",
        "/laws/central/acts/electricity-act-2003/",
        "/laws/central/acts/haj-committee-act-1959/",
        "/laws/central/acts/haj-committee-act-2002/",
        "/laws/central/acts/income-tax-act-2025/",
        "/laws/central/acts/indian-antarctic-act-2022/",
        "/laws/central/acts/indian-ports-act-2025/",
        "/laws/central/acts/interest-act-1978/",
        "/laws/central/acts/judges-inquiry-act-1968/",
        "/laws/central/acts/limitation-act-1963/",
        "/laws/central/acts/mediation-act-2023/",
        "/laws/central/acts/navy-act-1957/",
        "/laws/central/acts/passports-act-1967/",
        "/laws/central/acts/pharmacy-act-1948/",
        "/laws/central/acts/post-office-act-2023/",
        "/laws/central/acts/public-records-act-1993/",
        "/laws/central/acts/tokyo-convention-act-1975/",
        "/laws/central/amending-acts/",
        "/laws/constitution/",
        "/laws/constitution/art-369/",
        "/laws/constitution/art-371/",
        "/laws/constitution/art-372/",
        "/laws/constitution/art-374/",
        "/laws/constitution/art-378/",
        "/laws/constitution/art-379/",
        "/laws/constitution/art-380/",
        "/laws/constitution/art-381/",
        "/laws/constitution/art-382/",
        "/laws/constitution/art-384/",
        "/laws/constitution/art-386/",
        "/laws/constitution/art-389/",
        "/laws/courts/",
        "/laws/regulators/",
        "/laws/states/",
        "/laws/tribunals/",
        "/laws/union-territories/",
    }
    pending = (pending_snapshot | {"/laws/"}).intersection(groups["laws"])
    maps = ["/sitemap-"+g+".xml" for g in groups]
    if pending:
        write_xml("sitemap-pending.xml", pending)
        maps.append("/sitemap-pending.xml")
    # Preserve the frozen court archive and its separately submitted sitemap index.
    # Keep the primary sitemap focused on fully rendered canonical pages.
    court_maps()
    write_xml("sitemap.xml", maps, True)
    (OUT/"robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: "+SITE+"/sitemap.xml\n",encoding="utf-8")
    (OUT/".nojekyll").touch()
    (OUT/"CNAME").write_text("openlawindia.org\n",encoding="utf-8")
    for url in re.findall(r'<a href="([^"]+)"',PAGES["/recent/"][3]):
        if url.startswith("/") and (url not in PAGES or not (OUT/url.strip("/")/"index.html").is_file()):
            raise ValueError("Missing recent history destination: "+url)
    assert (OUT/"index.html").exists()
    for url in sum(groups.values(),[]):
        target = OUT/url.strip("/")/"index.html"
        assert target.is_file(), url
        html = target.read_text(encoding="utf-8")
        assert '<link rel="canonical" href="'+E(SITE+url,quote=True)+'">' in html, "Missing canonical: "+url
        assert not re.search(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', html, re.I), "Noindex in sitemap: "+url
    for url,item in expected_enrichment.items():
        target=OUT/url.strip("/")/"index.html"
        if not target.is_file() or E(item["summary"]) not in target.read_text(encoding="utf-8") or E(item["explanation"]) not in target.read_text(encoding="utf-8"):
            raise ValueError("Missing published enrichment: "+url)
    print("Verified enriched static pages:",len(expected_enrichment))
    print("Indexed:", {g:len(u) for g,u in groups.items()}, "optional failures:",len(FAILURES))
    if FAILURES:print("\n".join(FAILURES[:20]))
if __name__=="__main__":build()
