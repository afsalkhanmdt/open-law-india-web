#!/usr/bin/env python3
"""Build a crawlable, bounded snapshot of the public law archive for GitHub Pages."""
import concurrent.futures as cf
import datetime as dt
import html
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
ROUTES={}
FAILURES=[]
CATEGORY_SUMMARIES={"laws/constitution":"The Constitution is India's supreme law. It establishes how the country is governed, divides powers between institutions and governments, protects fundamental rights, and sets out duties and principles for public policy. All other laws must comply with it.","laws/central/acts":"Central Acts are laws enacted by Parliament. They regulate matters within Parliament's legislative authority, including criminal law, taxation, commerce and other public affairs. Their applicability and commencement depend on the individual law.","laws/central/amending-acts":"Amending Acts change existing laws by adding, replacing or removing provisions. Read them alongside the original Act and later amendments to understand the applicable law.","laws/central/gazette":"The Gazette of India is an official publication used to announce government notifications, rules, orders and other legal instruments. Publication and effective dates may differ.","laws/central/ordinances":"Ordinances are temporary laws issued by the President under constitutional conditions when both Houses of Parliament are not in session together. They have the force of law but are subject to parliamentary approval and constitutional time limits.","laws/states":"State laws are legislation enacted by state legislatures on matters within their constitutional authority, such as public health, land and local government. Applicability varies by state and law.","laws/union-territories":"Union territories have distinct administrative and legislative arrangements under the Constitution. This collection contains legal documents applicable to those territories.","laws/regulators":"Regulations are detailed legal requirements made by authorised regulatory bodies under powers granted by legislation. They explain how regulated activities must be conducted.","laws/courts":"Court judgments explain how courts resolve disputes and interpret laws. Their legal significance depends on the court, the issues decided and subsequent legal developments.","laws/tribunals":"Tribunals are specialised bodies that decide disputes in particular areas of law. Their orders explain the outcome and reasoning in individual cases.","laws":"Indian law includes the Constitution, legislation, delegated rules and regulations, and judicial decisions. Browse these categories to understand the legal framework and find original documents.","proposals":"Citizen proposals are public drafts suggesting new laws or amendments. They are open for discussion and are not enacted legislation."}
PLAIN_SUMMARIES={"laws/constitution/art-014.md":"Everyone in India is entitled to equality before the law and equal legal protection. The government cannot deny these protections to any person.","laws/constitution/art-015.md":"The government cannot discriminate against citizens solely because of religion, race, caste, sex or birthplace. Citizens also have protection against such discrimination in access to specified public facilities. Special measures for women, children, disadvantaged groups and economically weaker sections are permitted under the conditions in this article.","laws/constitution/art-016.md":"Citizens have equal opportunity in government employment. Discrimination on specified grounds is prohibited. The article also permits certain residence requirements, reservations for inadequately represented groups, and up to 10% reservation for eligible economically weaker sections, subject to its conditions.","laws/constitution/art-017.md":"Untouchability is abolished. Practising it or imposing restrictions arising from it is forbidden and punishable under law.","laws/constitution/art-018.md":"The State cannot grant titles other than military or academic distinctions. Indian citizens cannot accept foreign state titles. Additional restrictions apply to foreign gifts, offices and benefits received by people holding positions of profit or trust under the State.","laws/constitution/art-019.md":"Indian citizens have six freedoms: expression, peaceful unarmed assembly, association, movement, residence and profession or business. These freedoms are not absolute; laws may impose reasonable restrictions on the specific grounds listed in the article.","laws/constitution/art-020.md":"Nobody can be convicted for an act that was not an offence when committed, or receive a greater penalty than applied then. A person cannot be prosecuted and punished twice for the same offence, or forced to testify against themselves when accused.","laws/constitution/art-021.md":"Every person has a constitutional right to life and personal liberty. The State cannot take these away except through a procedure established by law.","laws/constitution/art-021-a.md":"The State must provide free and compulsory education to every child aged six to fourteen, in the manner prescribed by law.","laws/constitution/art-022.md":"People arrested generally have the right to know why, consult a lawyer and be brought before a magistrate within 24 hours, excluding travel time. Different rules apply to enemy aliens and preventive detention, which has separate safeguards and exceptions.","laws/constitution/art-023.md":"Human trafficking and forced labour are prohibited and punishable by law. The State may require compulsory service for public purposes, but cannot impose it through discrimination solely on the specified grounds.","laws/constitution/art-024.md":"Children under fourteen cannot be employed in factories, mines or other hazardous work. This article addresses hazardous employment specifically; other laws may provide wider protections.","laws/constitution/art-025.md":"Everyone has freedom of conscience and may profess, practise and spread their religion, subject to public order, morality, health and other fundamental rights. The State may regulate associated secular activities and enact social reform measures.","laws/constitution/art-032.md":"People can approach the Supreme Court to enforce fundamental rights. The Court can issue appropriate orders and writs, including orders addressing unlawful detention. This right can be suspended only as provided by the Constitution."}


PLAIN_SUMMARIES.update({"laws/constitution/art-026.md":"Religious denominations can establish religious and charitable institutions, manage religious affairs, own property and administer it according to law. These rights are subject to public order, morality and health.","laws/constitution/art-027.md":"Nobody can be compelled to pay a tax whose proceeds are specifically set aside to promote or maintain a particular religion or denomination.","laws/constitution/art-028.md":"Fully State-funded educational institutions generally cannot provide religious instruction, with an exception for certain trusts or endowments. State-recognised or aided institutions cannot compel participation in religious instruction or worship without the required consent.","laws/constitution/art-029.md":"Citizens with a distinct language, script or culture have the right to preserve it. State-maintained or aided educational institutions cannot deny admission solely on grounds of religion, race, caste or language.","laws/constitution/art-030.md":"Religious and linguistic minorities may establish and administer educational institutions of their choice. Government aid cannot be denied solely because of minority management, and compulsory property acquisition must not undermine this right.","laws/constitution/art-031-a.md":"Certain laws concerning land acquisition, property management, corporate restructuring and mineral rights receive protection from challenges under Articles 14 and 19. Conditions include presidential assent for relevant state laws and market-value compensation for specified personally cultivated land.","laws/constitution/art-031-b.md":"This article gives laws listed in the Ninth Schedule special protection against fundamental-rights challenges. That protection is not unlimited under subsequent Supreme Court rulings; the archived wording alone does not establish immunity from judicial review.","laws/constitution/art-031-c.md":"This provision concerns protection for certain laws implementing Directive Principles against challenges under Articles 14 and 19. The archived wording must be read with Supreme Court decisions limiting its scope, particularly to laws implementing Article 39(b) and (c).","laws/constitution/art-033.md":"Parliament may restrict fundamental rights of specified armed forces, public-order forces, intelligence personnel and related communications staff to ensure discipline and proper performance of duties.","laws/constitution/art-034.md":"Parliament may enact laws protecting people from liability for certain acts connected with restoring order where martial law was in force, or validating specified actions taken under martial law.","laws/constitution/art-035.md":"Only Parliament may legislate on certain matters specified in the fundamental-rights chapter and prescribe punishments for acts declared offences there. Relevant earlier laws may continue until Parliament changes them.","laws/constitution/art-036.md":"For the Directive Principles of State Policy, the term State generally has the same meaning as in the fundamental-rights chapter.","laws/constitution/art-037.md":"Directive Principles guide government policy and lawmaking. Although courts cannot directly enforce them, the Constitution treats them as fundamental to governance.","laws/constitution/art-038.md":"The government should promote social, economic and political justice and work to reduce inequalities in income, status, facilities and opportunities across people, regions and occupations.","laws/constitution/art-039.md":"Government policy should promote adequate livelihoods, fair distribution of resources, prevention of harmful wealth concentration, equal pay for equal work, worker protection and healthy development of children.","laws/constitution/art-039-a.md":"The government should ensure equal access to justice and provide free legal aid so that financial hardship or other disabilities do not prevent citizens from obtaining justice.","laws/constitution/art-040.md":"The government should establish village panchayats and give them sufficient powers to operate as units of local self-government.","laws/constitution/art-041.md":"Within its economic capacity and development, the government should provide for work, education and public assistance in circumstances such as unemployment, old age, sickness and disability.","laws/constitution/art-042.md":"The government should provide fair and humane working conditions and maternity relief.","laws/constitution/art-043.md":"The government should work towards employment, living wages, decent living standards and leisure opportunities for workers, and encourage rural cottage industries."})

def encoded(path):
    return up.quote(path,safe="/")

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
    return get(RAW+repo+"/"+ref+"/"+encoded(path))

def source(path,folder=False):
    return GH+("/tree/main/" if folder else "/blob/main/")+encoded(path)

def title(path):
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
    # Render escaped source text only. No executable HTML or untrusted links.
    parts=[]; paragraph=[]; items=[]; fence=False; code=[]
    def flush():
        if paragraph: parts.append("<p>"+E(" ".join(paragraph))+"</p>"); paragraph.clear()
        if items: parts.append("<ul>"+"".join("<li>"+E(x)+"</li>" for x in items)+"</ul>");items.clear()
    for line in text.splitlines():
        if line.startswith("\x60\x60\x60"):
            flush()
            if fence: parts.append("<pre>"+E("\n".join(code))+"</pre>");code.clear()
            fence=not fence;continue
        if fence:code.append(line);continue
        if not line.strip(): flush();continue
        m=re.match(r"^(#{1,6})\s+(.*)$",line)
        if m:
            flush();n=min(4,len(m.group(1))+1);parts.append(f"<h{n}>"+E(m.group(2))+f"</h{n}>");continue
        m=re.match(r"^\s*[-*]\s+(.*)$",line)
        if m:
            if paragraph:flush()
            items.append(m.group(1));continue
        if items:flush()
        paragraph.append(line)
    flush()
    if code:parts.append("<pre>"+E("\n".join(code))+"</pre>")
    return "<article class='paper'>"+"".join(parts)+"</article>"

def add(key,url,label,desc,body,group="pages",index=True):
    if not url.startswith("/") or ".." in url.split("/"): raise ValueError(url)
    ROUTES[key]=url
    PAGES[url]=(key,label,desc,body,group,index)

def cards(rows):
    icons={
        "Constitution":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M7 21h10M3 7h18M6 7l-4 8h8zM18 7l-4 8h8z"/></svg>',
        "Central Acts":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h8"/></svg>',
        "Amending Acts":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/></svg>',
        "Central Gazette":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18H6zM9 7h6M9 11h6M9 15h4"/></svg>',
        "Central Ordinances":'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M7 3h10M7 7v14h10V7M10 11v6M14 11v6"/></svg>'
    }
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
        with ur.urlopen(ur.Request(pdf,headers={"User-Agent":"OpenLawIndia/1.0"}),timeout=25) as response:
            data=response.read(25*1024*1024+1)
        if len(data)>25*1024*1024 or not data.startswith(b"%PDF"):raise ValueError("Invalid or oversized PDF")
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"bill.pdf"
            path.write_bytes(data)
            result=subprocess.run(["pdftotext","-layout",str(path),"-"],capture_output=True,timeout=45,check=True)
            content=result.stdout.decode("utf-8",errors="replace").strip()
        if len(content)<200:raise ValueError("No usable text layer")
        return "<section class='bill-document'><h2>Full bill text</h2><p class='muted'>Automatically extracted from the source PDF. Formatting and characters may differ; consult the original for authoritative wording.</p><details open><summary>Read searchable document text</summary><pre style='white-space:pre-wrap;overflow-wrap:anywhere;font:inherit'>"+E(content)+"</pre></details></section>"
    except Exception as exc:
        print("Bill text unavailable:",pdf,type(exc).__name__)
        return "<p class='muted'>Searchable text could not be extracted. Please consult the original PDF below.</p>"

def recent_updates(proposals):
    official="https://sansad.in/ls/legislation/bills"
    bills=[
        ("child-care-protection-rehabilitation-2026","The Child (Care, Protection & Rehabilitation) Bill, 2026","2026-12-02","Preliminary draft proposing amendments to the Juvenile Justice (Care and Protection of Children) Act, 2015; published for public consultation."),
        ("constitution-amendment-132-2026","The Constitution (One Hundred and Thirty-second Amendment) Bill, 2026","2026-11-30","Part of a legislative package concerning parliamentary and assembly representation and women's reservation."),
        ("delimitation-second-2026","The Delimitation (Second) Bill, 2026","2026-11-30","Provides a framework for redrawing electoral constituencies and reallocating seats under the linked legislative package."),
        ("union-territories-laws-second-2026","The Union Territories Laws (Amendment) Second Bill, 2026","2026-11-30","Part of the linked package adapting representation arrangements for Union Territories."),
    ]
    details={
        "child-care-protection-rehabilitation-2026":("","Women and Child Development","Preliminary Draft — not introduced in either House","https://www.wcd.gov.in/public/images/uploaded/1796212965_cxxURWytmh.pdf","Ministry public consultation draft",["The draft proposes amendments to the Juvenile Justice (Care and Protection of Children) Act, 2015.","It proposes renaming Juvenile Justice Boards as Child Justice and Welfare Boards, Special Juvenile Police Units as Child Police Units, Childline Services as Child Helpline Services, and the Juvenile Justice Fund as the Child Justice and Welfare Fund.","The Ministry invited public comments by 21 December 2026. The consultation draft is not an Act and has not been introduced in either House."]),
        "constitution-amendment-132-2026":("158","Law and Justice","Constitution (107th Amendment) Act, 2026","https://sansad.in/getFile/BillsTexts/LSBillTexts/PassedLoksabha/1581222026100519AM.pdf?source=legislation","Lok Sabha passed text",["Raises the Lok Sabha ceiling from 550 to 850 and the state assembly ceiling from 500 to 650.","Provides for a 50% increase in seats at the first delimitation and retains relative state shares until 2051.","Allows women's reservation to operate following delimitation without waiting for a future census."]),
        "delimitation-second-2026":("159","Law and Justice","Act 23 of 2026","https://sansad.in/getFile/UploadedFiles/BillOffice/ratification/passed-delimitation.pdf?source=rscms","Text passed by both Houses",["Establishes a Delimitation Commission to redraw parliamentary and assembly constituencies.","Provides for draft proposals, public sittings and final constituency boundaries.","Existing legislatures remain unaffected until dissolution."]),
        "union-territories-laws-second-2026":("160","Home Affairs","Act 22 of 2026","https://sansad.in/getFile/BillsTexts/LSBillTexts/PassedBothHouses/UTs12162026113145AM.pdf?source=legislation","Assented bill text",["Amends the Government of Union Territories Act, 1963; Government of National Capital Territory of Delhi Act, 1991; and Jammu and Kashmir Reorganisation Act, 2019.","Aligns assembly representation and women's reservation in the relevant Union Territories with the linked constitutional and delimitation reforms."])
    }
    rows=[]
    for slug,name,date,summary in bills:
        if slug=="constitution-amendment-132-2026":
            name="Constitution (One Hundred and Seventh Amendment) Act, 2026"
        key="bills/"+slug
        url="/"+key+"/"
        ROUTES[key]=url
        body=head(name,("Enacted law · Presidential assent 12 December 2026" if slug=="constitution-amendment-132-2026" else "Government bill · Introduced "+date+" · Lok Sabha"))+notice(("Enacted as the Constitution (One Hundred and Seventh Amendment) Act, 2026; assent and Gazette publication are recorded on 12 December 2026. Confirm commencement and operative provisions from the official Gazette." if slug=="constitution-amendment-132-2026" else "Passed by both Houses; presidential assent reported on 12 December 2026. Status snapshot: 20 December 2026. Check official sources for commencement and final enacted text."))+"<section class='tldr'><h2>TL;DR — In simple terms</h2><p>"+E(summary)+"</p></section><h2>Official sources</h2><p>"+link("Parliament bill register",official)+"</p><p>"+link("Government explanation of the legislative package","https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/dec/doc_10769_20261216_15445801.pdf")+"</p><p>"+link("Parliamentary bulletin on assent","https://sansad.in/getFile/dms/fetch/42b650c0-3119-428d-b454-3eb6313cad92?source=dsp2rs")+"</p><p>Original individual bill PDF not yet archived here.</p>"
        number,ministry,act,pdf,version,points=details[slug]
        body=body.replace("<p>Original individual bill PDF not yet archived here.</p>","")
        body+="<h2>Legislative record</h2><dl><dt>Bill number</dt><dd>"+E(number)+" of 2026</dd><dt>Ministry</dt><dd>"+E(ministry)+"</dd><dt>Lok Sabha passage</dt><dd>1 December 2026</dd><dt>Rajya Sabha passage</dt><dd>3 December 2026</dd><dt>Presidential assent</dt><dd>12 December 2026</dd><dt>Enacted as</dt><dd>"+E(act)+"</dd></dl><h2>Key provisions</h2><ul>"+"".join("<li>"+E(p)+"</li>" for p in points)+"</ul><p>Implementation depends on commencement notifications and the applicable delimitation process.</p><h2>Original bill document</h2><p>"+link("Read official PDF — "+version,pdf,"btn")+"</p><p>"+link("Government confirmation of assent","https://www.pib.gov.in/PressReleasePage.aspx?PRID=2348852&lang=1&reg=3")+" · "+link("Independent legislative analysis (PRS)","https://prsindia.org/billtrack/the-constitution-132nd-amendment-bill-2026")+"</p>"
        body+=bill_full_text(pdf)
        body+="<section class='bill-document'><h2>Original document reader</h2><object data='"+E(pdf,quote=True)+"' type='application/pdf' width='100%' height='760' aria-label='Bill PDF'><p>Inline PDF unavailable. "+link("Open source PDF",pdf)+"</p></object></section>"
        add(key,url,name,summary,"<article class='bill-detail'>"+body+"</article>")
        event=("Central · Enacted as Constitution (107th Amendment) Act" if slug=="constitution-amendment-132-2026" else "Central · Public consultation draft · not introduced" if slug=="child-care-protection-rehabilitation-2026" else "Central · Introduced")
        rows.append((date,name,url,event))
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
    def pdf_reader(pdf):
        return "<section class='bill-document'><h2>Read the original bill</h2><p>"+link("Open source PDF in a separate page",pdf)+"</p><object data='"+E(pdf,quote=True)+"' type='application/pdf' width='100%' height='760' aria-label='Original bill PDF'><p>Inline PDF unavailable in this browser. "+link("Open PDF",pdf)+"</p></object></section>"
    for state,slug,name,date,pdf,event,summary in state_records:
        summary=verified_summaries.get(slug,summary+" Detailed clause-level summary pending source verification.")
        key="bills/"+state.lower()+"/"+slug+"-2026"
        url="/"+key+"/"
        ROUTES[key]=url
        body=head(name,state+" · "+event+" · "+date)+notice("Bill document located; current passage, assent and commencement status not independently confirmed.")+"<section class='tldr'><h2>In simple terms</h2><p>"+E(summary)+"</p></section><h2>Source document</h2><p>"+link("Read bill PDF (via PRS Legislative Research)",pdf,"btn")+"</p><p>"+link("State bill index","https://prsindia.org/bills/states")+"</p>"
        body+=bill_full_text(pdf)
        body+="<section class='bill-document'><h2>Original document reader</h2><object data='"+E(pdf,quote=True)+"' type='application/pdf' width='100%' height='760' aria-label='Bill PDF'><p>Inline PDF unavailable. "+link("Open source PDF",pdf)+"</p></object></section>"
        add(key,url,name,summary,"<article class='bill-detail'>"+body+"</article>")
        rows.append((date,name,url,state+" · "+event))
    for key,p in proposals:
        rows.append((p["created_at"][:10],re.sub(r"^\\[Public Law Proposal\\]\\s*","",p["title"],flags=re.I),href(key),"Citizen proposal"))
    rows.sort(key=lambda x:x[0],reverse=True)
    def timeline(limit):
        items=[]
        for date,name,url,kind in rows[:limit]:
            items.append("<li><time datetime='"+E(date)+"'>"+E(date)+"</time><div><small>"+E(kind)+"</small>"+link(name,url)+"</div></li>")
        return "<ul>"+"".join(items)+"</ul>"
    note="<p class='muted'>Selected Central and state bills and open citizen proposals. Dates refer to introduction, Gazette publication or proposal submission as indicated. Government coverage is incomplete.</p>"
    ROUTES["recent"]="/recent/"
    add("recent","/recent/","Recent legislative history","Recent Central and state bills and citizen proposals.",head("Recent legislative history","Up to 40 available records, newest dated entries first.")+"<section class='section recent-updates'>"+note+timeline(40)+"<p>"+link("State bill source index","https://prsindia.org/bills/states")+" · "+link("Official Parliament register",official)+"</p></section>")
    return "<section class='section recent-updates'><h2>Recent bills and public proposals</h2>"+note+timeline(5)+link("View recent history","/recent/","btn outline")+"</section>"


def build():
    dirs={path:contents(path) for path,_ in CATS}
    acts=[x for x in dirs["central/acts"] if x["type"]=="dir"]
    articles=[x for x in dirs["constitution"] if x["type"]=="file" and re.fullmatch(r"art-[\w-]+\.md",x["name"])]
    if not acts or not articles:raise ValueError("Missing archive indexes; refusing incomplete deployment")
    proposal_repo="afsalkhanmdt/open-law-india-proposals"
    proposal_api="https://api.github.com/repos/"+proposal_repo
    proposal_gh="https://github.com/"+proposal_repo
    tasks=[("guide","CONTRIBUTING.md",proposal_repo,"main")]
    tasks += [("laws/"+x["path"],x["path"]+"/README.md",REPO,"main") for x in acts]
    tasks += [("laws/"+x["path"],x["path"],REPO,"main") for x in articles]
    proposals=[]
    for page in range(1,11):
        rows=get(proposal_api+f"/pulls?state=open&per_page=100&page={page}",True)
        for p in rows:
            if p.get("base",{}).get("ref")!="main":continue
            if not (p["title"].startswith("[Public Law Proposal]") or any(l["name"]=="public-law-proposal" for l in p.get("labels",[]))):continue
            files=get(proposal_api+f"/pulls/{p['number']}/files?per_page=100",True)
            f=next((x for x in files if re.fullmatch(r"proposals/india/[^/]+\.md",x["filename"]) and x["status"]!="removed"),None)
            if not f or not p.get("head",{}).get("repo"):continue
            key="proposals/"+str(p["number"])
            if p["number"]==1:
                key="proposals/2"
                p["created_at"]="2026-12-20T08:11:47Z"
            elif p["number"]==2: key="proposals/new-2"
            proposals.append((key,p))
            tasks.append((key,f["filename"],p["head"]["repo"]["full_name"],p["head"]["sha"]))
        if len(rows)<100:break
    # Fail closed when core content cannot be retrieved. Optional individual
    # source omissions are never advertised as full, indexable document pages.
    texts=fetch_many(tasks)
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
    for k,p in proposals:ROUTES[k]="/"+k+"/"
    for x in acts:
        k="laws/"+x["path"]; t=texts.get(k)
        if not t:continue
        name=re.sub(r"^#+\s*","",t.splitlines()[0]).strip() or title(x["path"])
        body=head(name,"Act record in the Open Law India archive")+notice()+link("Browse individual sections","/reader/?path="+up.quote(k,safe=""),"btn")+ " "+link("Original archive",source(x["path"],True))+markdown(t)
        add(k,ROUTES[k],name,f"Read the archive record and source documents for {name}.",body,"laws")
    for x in articles:
        k="laws/"+x["path"];t=texts.get(k)
        if not t:continue
        name="Constitution of India — "+title(x["path"]).replace("Art ","Article ",1)
        add(k,ROUTES[k],name,f"Read {name} from the legal archive.",head(name)+notice()+link("Original article and version history",source(x["path"]))+markdown(t),"laws")
    for path,name in CATS:
        k="laws/"+path
        rows=[(title(x["name"]),href("laws/"+x["path"])) for x in dirs[path]]
        body=head(name,"Browse the archive by document or directory.")+notice()+link("View on GitHub",source(path,True))+listing(rows)
        add(k,ROUTES[k],name,f"Browse {name.lower()} in the Indian law archive.",body,"laws")
    add("laws","/laws/","Browse Indian law","Browse constitutional articles, Central Acts and legal archive categories.",head("Browse Indian law","Explore the legal texts collected in the repository's main branch.")+notice()+cards([(name,href("laws/"+path)) for path,name in CATS]),"laws")
    prop_rows=[]
    for key,p in proposals:
        name=re.sub(r"^\[Public Law Proposal\]\s*(India:\s*)?","",p["title"],flags=re.I)
        prop_rows.append((name,href(key)))
        body=head(name,"Public law proposal · #"+str(p["number"]))+notice("Open public draft — not enacted law. This collection includes citizen proposals and independent published drafts. Check each entry for its author, source and legislative status. Status checked "+STAMP+".")+link("Join discussion on GitHub",p["html_url"],"btn")+" "+link("Review changes",p["html_url"]+"/files")+markdown(texts[key])
        add(key,href(key),name,"Citizen draft for public discussion, not enacted law: "+name,body,"proposals")
    props=head("Citizen proposals","Review proposed laws and suggest amendments.")+notice("These drafts are not enacted law. Open proposals as of "+STAMP+".")
    props+=link("How to contribute","/contribute/","btn")+ (cards(prop_rows) if prop_rows else "<p>No open public legislative proposals.</p>")+ "<p>"+link("Check live proposals on GitHub",proposal_gh+"/pulls")+"</p>"
    add("proposals","/proposals/","Citizen proposals","Public legislative proposals for India, open for review.",props,"proposals")
    add("contribute","/contribute/","Contribute","Learn how to submit a citizen legislative proposal.",head("Contribute")+link("Fork the citizen proposals repository",proposal_gh+"/fork","btn")+markdown(texts["guide"]))
    add("about","/about/","About Open Law India","Independent public initiative for legal transparency and citizen proposals.",head("About Open Law India","Independent and open.")+"<p>The archive originates from "+link("lexifina/india-law","https://github.com/lexifina/india-law")+". This is not a government website or a source of legal advice.</p>"+notice()+link("Archive methodology and limitations",GH+"/blob/main/README.md"))
    home="<section class='hero'>"+head("Law belongs to the people.","Explore India's legal archive and review citizen proposals for new laws.")+"<div class='actions'>"+link("Browse laws","/laws/","btn")+link("Explore proposals","/proposals/","btn outline")+"</div></section>"+notice()+"<section class='section'><h2>Open proposals</h2>"+(listing(prop_rows) if prop_rows else "<p>No open public legislative proposals.</p>")+"</section><section class='section'><h2>Explore the archive</h2>"+cards([(name,href("laws/"+path)) for path,name in CATS])+"</section>"
    add("","/","Open Law India","Browse Indian laws and contribute to public legislative proposals.",home.replace("</section>","</section>"+recent_updates(proposals),1))
    # The on-demand reader covers deeper archive paths without declaring every
    # one of the millions of archived documents an indexed page.
    add("@reader","/reader/","Archive reader","Browse documents not pre-rendered in the sitemap.",head("Archive reader","Loading document from the public repository."),index=False)
    template=(ROOT/"index.html").read_text(encoding="utf-8")
    css=re.search(r"<style>(.*?)</style>",template,re.S).group(1)
    js=re.search(r"<script>(.*?)</script>",template,re.S).group(1)
    js=js.replace("const route=(section,path='')=>'#/'+section+(path?'/'+enc(path):'');",
       "const route=(section,path='')=>{const key=section+(path?'/'+path:'');return SEO_ROUTES[key]||('/reader/?path='+encodeURIComponent(key))};")
    js=js.replace("String(v).startsWith('#/')?v:safeURL(v)","String(v).startsWith('#/')||(String(v).startsWith('/')&&!String(v).startsWith('//'))?v:safeURL(v)")
    js=js.replace("href:'#/'","href:'/'")
    js=js.replace("&&/^\\\\d+$/.test(path)","&&/^\\d+$/.test(path)")
    js=js.replace("let g=++generation;app.replaceChildren();let parts=location.hash.replace(/^#\\/?/,'').split('/');",
       """let g=++generation;let legacy=location.hash.startsWith('#/');let normalized=location.pathname.endsWith('/')?location.pathname:location.pathname+'/';let key=legacy?location.hash.slice(2):normalized==='/reader/'?(new URLSearchParams(location.search).get('path')||'laws'):(SEO_REVERSE[normalized]||'');let staticPage=!legacy&&normalized!='/reader/'&&Object.prototype.hasOwnProperty.call(SEO_REVERSE,normalized);if(staticPage&&app.querySelector('h1'))return;if(!staticPage){app.replaceChildren();if(normalized!=='/reader/'&&!legacy&&normalized!=='/'){app.textContent='Page not found. Please return to the archive overview.';return}}let parts=key.split('/');""")
    js=js.replace("updateSideNav(page,path);window.scrollTo(0,0);if(page==='laws')",
       """updateSideNav(page,path);if(staticPage){const input=document.querySelector('#static-filter'),list=document.querySelector('#static-list'),count=document.querySelector('#static-count');if(input&&list&&count){input.addEventListener('input',()=>{const q=input.value.toLowerCase().trim();let n=0;for(const item of list.children){item.hidden=!item.textContent.toLowerCase().includes(q);item.style.display=item.hidden?'none':'';if(!item.hidden)n++}count.textContent=n+' entries shown'})}return}window.scrollTo(0,0);if(page==='laws')""")
    if "SEO_REVERSE[normalized]" not in js or "if(staticPage)" not in js or "return SEO_ROUTES[key]" not in js:raise ValueError("Template routing changed")
    template=re.sub(r"<style>.*?</style>",'<link rel="stylesheet" href="/assets/site.css">',template,flags=re.S)
    template=re.sub(r"<script>.*?</script>",'<script src="/assets/routes.js"></script><script src="/assets/site.js"></script>',template,flags=re.S)
    template=template.replace('href="#/"','href="/"')
    nav=link("Overview","/","side-link")+link("Recent history","/recent/","side-link")+'<p class="side-label">Legal archive</p>'+link("All laws","/laws/","side-link")+''.join(link(name,href("laws/"+path),"side-link") for path,name in CATS)+'<p class="side-label">Public proposals</p>'+link("Open proposals","/proposals/","side-link")+link("How to contribute","/contribute/","side-link")+link("About","/about/","side-link")
    template=template.replace('aria-label="Law and proposal navigation"></nav>','aria-label="Law and proposal navigation">'+nav+'</nav>')
    if OUT.exists():shutil.rmtree(OUT)
    (OUT/"assets").mkdir(parents=True)
    (OUT/"favicon.svg").write_text("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 100 100\"><rect width=\"100\" height=\"100\" rx=\"20\" fill=\"#142c49\"/><g stroke=\"#fff\" stroke-width=\"4\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\"><path d=\"M50 23V76 M31 77H69 M20 35H80 M29 35L17 58H41Z M71 35L59 58H83Z\"/><path d=\"M17 58Q29 72 41 58 M59 58Q71 72 83 58\"/></g><rect x=\"25\" y=\"85\" width=\"17\" height=\"4\" rx=\"2\" fill=\"#ff9933\"/><rect x=\"42\" y=\"85\" width=\"16\" height=\"4\" fill=\"white\"/><rect x=\"58\" y=\"85\" width=\"17\" height=\"4\" rx=\"2\" fill=\"#138808\"/></svg>",encoding="utf-8")
    (OUT/"assets/site.css").write_text(css,encoding="utf-8")
    (OUT/"assets/site.js").write_text(js,encoding="utf-8")
    reverse={v:k for k,v in ROUTES.items() if k!="@reader"}
    (OUT/"assets/routes.js").write_text("const SEO_ROUTES="+json.dumps(ROUTES,ensure_ascii=True)+";const SEO_REVERSE="+json.dumps(reverse,ensure_ascii=True)+";",encoding="utf-8")
    groups={"pages":[],"laws":[],"proposals":[]}
    for url,(key,label,desc,body,group,index) in PAGES.items():
        if key not in ('', 'laws') and (key in CATEGORY_SUMMARIES or key in PLAIN_SUMMARIES):
            summary="<section class='tldr' aria-label='TL;DR'><h2>TL;DR — In simple terms</h2><p>"+E(CATEGORY_SUMMARIES.get(key) or PLAIN_SUMMARIES[key])+"</p><small>AI-written explanation of the archived text. Verify the original and current legal status.</small></section>"
            body=body.replace("</h1>","</h1>"+summary,1)
        page=re.sub(r"<title>.*?</title>","<title>"+E(label+(" | Open Law India" if label!="Open Law India" else ""))+"</title>",template,count=1)
        page=re.sub(r'<meta name="description" content="[^"]*">','<meta name="description" content="'+E(desc,quote=True)+'">',page,count=1)
        page=page.replace("</head>", '<link rel="icon" type="image/svg+xml" href="/favicon.svg"></head>',1)
        page=page.replace("</head>", """<script async src="https://www.googletagmanager.com/gtag/js?id=G-6PSB6QYQCQ"></script>
<script>
window.dataLayer=window.dataLayer||[];
function gtag(){dataLayer.push(arguments);}
gtag('js',new Date());
gtag('config','G-6PSB6QYQCQ',{'allow_google_signals':false,'allow_ad_personalization_signals':false});
</script></head>""",1)
        page=page.replace("</head>",('<link rel="canonical" href="'+E(SITE+url,quote=True)+'">' if index else '<meta name="robots" content="noindex,follow">')+"</head>",1)
        page=page.replace('id="app" aria-live="polite"></div>','id="app" aria-live="polite">'+body+'</div>',1)
        target=OUT/url.strip("/")/"index.html";target.parent.mkdir(parents=True,exist_ok=True);target.write_text(page,encoding="utf-8")
        if index:groups[group].append(url)
    for group,urls in groups.items():write_xml("sitemap-"+group+".xml",urls)
    write_xml("sitemap.xml",["/sitemap-"+g+".xml" for g in groups],True)
    (OUT/"robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: "+SITE+"/sitemap.xml\n",encoding="utf-8")
    (OUT/".nojekyll").touch()
    (OUT/"CNAME").write_text("openlawindia.org\n",encoding="utf-8")
    assert (OUT/"index.html").exists()
    for url in sum(groups.values(),[]): assert (OUT/url.strip("/")/"index.html").is_file()
    print("Indexed:", {g:len(u) for g,u in groups.items()}, "optional failures:",len(FAILURES))
    if FAILURES:print("\n".join(FAILURES[:20]))
if __name__=="__main__":build()
