#!/usr/bin/env python3
"""
build.py - static generator for Bhubaneswar Property & Real Estate Index.
Python 3 standard library only. Run:  python3 build.py
Reads data.csv, writes everything to ./dist
"""
import csv
import hashlib
import html
import json
import os
import random
import re
import shutil
import threading
import urllib.request
from datetime import datetime, timezone

# ----------------------------------------------------------------- CONFIG
DOMAIN = "https://bbsr-property.netlify.app"
SITE_NAME = "Bhubaneswar Property & Real Estate Index – Verified Flats, Plots & Builder Rates"
SHORT_NAME = "Bhubaneswar Property Index"
INDEXNOW_KEY = "7eb957f3545445daae0adcbab99f28df"
# Your personal WhatsApp (digits only, with country code) used in the builder/agency card.
EMPIRE_WHATSAPP = os.environ.get("EMPIRE_WHATSAPP", "919999999999")  # <-- SET YOUR NUMBER
COUPON_CODE = "VIP150BBSR"
CSV_FILE = "data.csv"
OUT = "dist"
SITEMAP_CHUNK = 4000
BUILD_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")
BUILD_HUMAN = datetime.now(timezone.utc).strftime("%d %B %Y")

SISTERS = [
    ("bbsr-homefix", "Home Repair"), ("bbsr-dentalcare", "Dental Care"),
    ("bbsr-pgfinder", "PG Finder"), ("bbsr-packers", "Packers & Movers"),
    ("bbsr-interiors", "Interiors"), ("bbsr-ivfclinic", "IVF Clinics"),
    ("bbsr-borewell", "Borewell"), ("bbsr-studyabroad", "Study Abroad"),
]

E = html.escape


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")
    return s or "x"


def digits(s):
    return re.sub(r"\D", "", s or "")


def jsonld(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def write(path, content):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)


# ----------------------------------------------------------------- CSS / JS
CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#111827;background:#f8fafc;padding-bottom:78px}
a{color:#15803d}.wrap{max-width:860px;margin:0 auto;padding:14px}
h1{font-size:1.55rem;line-height:1.25;margin:.4rem 0}h2{font-size:1.2rem;margin:1.4rem 0 .6rem}
.crumbs{font-size:.8rem;color:#475569}.crumbs a{color:#475569}
.badge{display:inline-block;background:#dcfce7;color:#14532d;border-radius:99px;padding:3px 10px;font-size:.78rem;font-weight:600;margin:2px 4px 2px 0}
.answer{background:#fff;border-left:5px solid #16a34a;padding:12px 14px;border-radius:8px;margin:12px 0;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.card{background:#fff;border-radius:12px;padding:14px;margin:12px 0;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.price{font-size:1.6rem;font-weight:800;color:#16a34a}
.btn{display:block;text-align:center;background:#16a34a;color:#fff!important;font-weight:700;padding:13px;border-radius:10px;text-decoration:none;border:0;width:100%;font-size:1rem;cursor:pointer;margin:8px 0}
.btn.alt{background:#fff;color:#16a34a!important;border:2px solid #16a34a}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:8px}.opts button{padding:12px;border:2px solid #cbd5e1;background:#fff;border-radius:10px;font-weight:600;cursor:pointer}
.opts button:hover,.opts button.on{border-color:#16a34a;background:#f0fdf4}
table{width:100%;border-collapse:collapse;font-size:.9rem}th,td{border:1px solid #e2e8f0;padding:8px;text-align:left}th{background:#f1f5f9}
.ok{color:#15803d;font-weight:700}.no{color:#b91c1c;font-weight:700}
ul.links{padding-left:18px}ul.grid{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
ul.grid a{display:block;background:#fff;padding:10px;border-radius:8px;text-decoration:none;box-shadow:0 1px 2px rgba(0,0,0,.08)}
details{background:#fff;border-radius:8px;padding:10px 12px;margin:8px 0}summary{font-weight:600;cursor:pointer}
.coupon{border:2px dashed #16a34a;background:#f0fdf4;border-radius:12px;padding:14px;text-align:center}
.code{font-size:1.4rem;font-weight:800;letter-spacing:2px;color:#14532d}
.sponsor{background:#fffbeb;border:2px solid #f59e0b;border-radius:12px;padding:14px;margin:12px 0}
footer{font-size:.85rem;color:#475569;margin-top:24px}footer a{margin-right:8px;white-space:nowrap}
.sticky{position:fixed;left:0;right:0;bottom:0;display:flex;gap:8px;padding:8px;background:#fff;box-shadow:0 -2px 8px rgba(0,0,0,.15);z-index:50}
.sticky a{flex:1;text-align:center;padding:12px;border-radius:10px;font-weight:700;text-decoration:none;color:#fff;background:#16a34a}
.sticky a.call{background:#111827}
"""

JS = r"""
(function(){
  var b=document.body, D=b.dataset;
  window.EMPIRE_ACTIVE_WA=digits(D.defaultWa||"");
  window.EMPIRE_ACTIVE_PHONE=digits(D.defaultPhone||D.defaultWa||"");
  window.EMPIRE_COUPON="";
  function digits(s){return String(s||"").replace(/\D/g,"");}
  var state={budget:"",timeline:""};
  function message(){
    var l=["🔥 NEW PRIORITY PROPERTY BUYER",
      "Property type: "+(D.service||""),"Locality: "+(D.locality||"")+(D.pincode?" ("+D.pincode+")":""),
      "Near: "+(D.landmark||"")];
    if(state.budget)l.push("Budget: "+state.budget);
    if(state.timeline)l.push("Site visit: "+state.timeline);
    if(window.EMPIRE_COUPON)l.push("Coupon: "+window.EMPIRE_COUPON);
    l.push("Page: "+location.href);
    return l.join("\n");
  }
  window.updateLead=function(){
    var wa="https://wa.me/"+window.EMPIRE_ACTIVE_WA+"?text="+encodeURIComponent(message());
    var tel="tel:+"+window.EMPIRE_ACTIVE_PHONE;
    [].forEach.call(document.querySelectorAll(".js-wa"),function(a){a.href=wa;});
    [].forEach.call(document.querySelectorAll(".js-call"),function(a){a.href=tel;});
  };
  /* 2-step lead builder */
  var s1=document.getElementById("step1"),s2=document.getElementById("step2"),s3=document.getElementById("step3");
  if(s1){
    [].forEach.call(s1.querySelectorAll("button"),function(x){x.onclick=function(){
      state.budget=x.textContent;s1.style.display="none";s2.style.display="block";window.updateLead();};});
    [].forEach.call(s2.querySelectorAll("button"),function(x){x.onclick=function(){
      state.timeline=x.textContent;s2.style.display="none";s3.style.display="block";window.updateLead();};});
  }
  /* share-to-unlock coupon (reveals after the share button is tapped) */
  var sb=document.getElementById("share-btn"),box=document.getElementById("coupon-code");
  if(sb){sb.onclick=function(){
    var txt="🏠 भुवनेश्वर प्रॉपर्टी रेट गाइड ("+(D.locality||"")+"): "+location.href+
      "\nदलाल के चक्कर में पैसे मत गँवाओ — पहले रेट देखो!";
    window.open("https://wa.me/?text="+encodeURIComponent(txt),"_blank");
    setTimeout(function(){
      box.textContent=window.EMPIRE_COUPON=(document.getElementById("coupon-box").dataset.code);
      document.getElementById("coupon-note").textContent="कूपन अनलॉक! WhatsApp पर भेजते समय यह कोड अपने आप जुड़ जाएगा।";
      window.updateLead();
    },2500);};}
  window.updateLead();
})();
"""

# --------------------------------------------------------------- HTML PARTS
def head(title, desc, canonical, graph):
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{E(SHORT_NAME)}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{canonical}"><meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">{jsonld({"@context": "https://schema.org", "@graph": graph})}</script>
<style>{CSS}</style></head>"""


def footer_html():
    links = " ".join(
        f'<a href="https://{s}.netlify.app/">{E(n)}</a>' for s, n in SISTERS)
    return (f'<footer><p><strong>Our Bhubaneswar network:</strong> {links}</p>'
            f'<p>Prices shown are indicative ranges from our dataset (last updated {BUILD_HUMAN}) and not an offer. '
            f'Always verify RERA registration at <a href="https://rera.odisha.gov.in" rel="noopener">rera.odisha.gov.in</a> '
            f'and land records before paying any token amount.</p>'
            f'<p><a href="/">Home</a></p></footer>')


def sticky_bar():
    return ('<div class="sticky"><a class="call js-call" href="#">📞 Call Now</a>'
            '<a class="js-wa" href="#">💬 WhatsApp</a></div>')


def sponsor_slot(loc):
    wa = f"https://wa.me/{EMPIRE_WHATSAPP}?text=" + urllib.request.quote(
        f"Hi, I am a builder/agency and want my project listed on the {loc} page.")
    return f"""<div id="empire-sponsor-slot"><div class="sponsor">
<strong>📢 बिल्डर / एजेंसी? Builder or Agency in {E(loc)}?</strong>
<p>इस पेज पर आपका प्रोजेक्ट दिखाया जा सकता है — खरीदार सीधे आपके WhatsApp पर आएंगे।<br>
Feature your project on this {E(loc)} page and receive buyer enquiries directly on WhatsApp.</p>
<ul><li>Your project name, price range and contact shown at the top of this page</li>
<li>Enquiries go straight to your phone — no middleman</li>
<li>Listing for this locality is offered to one builder/agency at a time</li></ul>
<a class="btn" href="{wa}">💬 WhatsApp us about {E(loc)} listing</a></div></div>"""


def lead_builder():
    return """<div class="card"><h2>🔥 Site Visit &amp; Brochure Request (2 steps)</h2>
<div id="step1"><p><strong>Step 1: Your budget</strong></p><div class="opts">
<button type="button">Under ₹50L</button><button type="button">₹50L–₹90L</button>
<button type="button">₹90L+</button><button type="button">Plot Investment</button></div></div>
<div id="step2" style="display:none"><p><strong>Step 2: When can you visit?</strong></p><div class="opts">
<button type="button">This week</button><button type="button">Within 2 weeks</button>
<button type="button">This month</button><button type="button">Just exploring</button></div></div>
<div id="step3" style="display:none"><p><strong>✅ Done! Send your pre-filled request on WhatsApp.</strong></p>
<a class="btn js-wa" href="#">💬 Send on WhatsApp</a></div></div>"""


def comparison_and_checklist():
    return """<div class="card"><h2>Direct Builder vs Commission Broker</h2><table>
<tr><th></th><th>Direct builder</th><th>Commission broker</th></tr>
<tr><td>Brokerage</td><td class="ok">Usually none</td><td class="no">Typically 1–2% of deal value</td></tr>
<tr><td>Documents</td><td class="ok">Ask for RERA &amp; sanction plan directly</td><td class="no">Second-hand information</td></tr>
<tr><td>Price discussion</td><td class="ok">With the decision maker</td><td class="no">Via an intermediary</td></tr></table>
<p style="font-size:.8rem;color:#475569">General comparison; terms vary by project.</p></div>
<div class="card"><h2>✅ 3-Point Legal Verification Checklist</h2><ol>
<li><strong>ORERA:</strong> search the project's registration number on rera.odisha.gov.in and match promoter and validity.</li>
<li><strong>Gharabari / land title:</strong> for plots, check the Record of Rights (RoR), mutation and conversion status with the Tahasil / BDA.</li>
<li><strong>Sanction &amp; encumbrance:</strong> confirm approved building plan and get an encumbrance certificate before paying a token.</li></ol></div>"""


def coupon_box():
    return f"""<div class="coupon" id="coupon-box" data-code="{COUPON_CODE}">
<strong>🔒 VIP कूपन कोड</strong>
<p>इस भुवनेश्वर प्रॉपर्टी रेट गाइड को अपने परिवार / ऑफिस WhatsApp ग्रुप में शेयर करें और दोस्तों को दलालों की मनमानी से बचाएं।
शेयर करने के बाद अनलॉक करें <b>{COUPON_CODE}</b> — Zero Brokerage Pass + Free Legal Document Check.</p>
<div class="code" id="coupon-code">••••••••</div>
<button class="btn" id="share-btn" type="button">📲 WhatsApp ग्रुप में शेयर करें</button>
<small id="coupon-note">शेयर करने के कुछ सेकंड बाद कोड दिखेगा।</small></div>"""


def body_open(slug, loc, svc, pin, landmark, wa, phone):
    return (f'<body data-slug="{E(slug)}" data-locality="{E(loc)}" data-service="{E(svc)}" '
            f'data-pincode="{E(pin)}" data-landmark="{E(landmark)}" data-default-wa="{E(wa)}" '
            f'data-default-phone="{E(phone)}">')


def crumb_ld(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u}
        for i, (n, u) in enumerate(items)]}


def faq_ld(pairs):
    return {"@type": "FAQPage", "dateModified": BUILD_DATE, "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
        for q, a in pairs]}


GENERIC_FAQ = [
    ("How do I verify a Bhubaneswar flat is ORERA approved?",
     "Search the project name or registration number on the Odisha RERA portal (rera.odisha.gov.in) and confirm promoter name, validity and project status before paying any token."),
    ("Are the prices on this site final?",
     "No. They are indicative ranges from our dataset. Final price depends on the project, floor, facing and builder; confirm with the builder in writing."),
]

# --------------------------------------------------------------- LOAD DATA
def load_rows():
    rows, seen = [], set()
    with open(CSV_FILE, mode="r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            r = {k: (v or "").strip() for k, v in r.items()}
            s = slugify(r.get("slug"))
            if s in seen or not r.get("locality"):
                continue
            seen.add(s)
            r["slug"] = s
            rows.append(r)
    return rows


# --------------------------------------------------------------- PAGES
def listing_page(r, by_loc, by_svc):
    slug, loc, svc = r["slug"], r["locality"], r["service"]
    city = r["city"] or "Bhubaneswar"
    pin, lm = r["pincode"], r["landmark"]
    url = f"{DOMAIN}/{slug}/"
    area_url = f"{DOMAIN}/area/{slugify(loc)}/"
    wa = digits(r["whatsapp"]) or digits(r["phone"]) or EMPIRE_WHATSAPP
    phone = digits(r["phone"]) or wa
    title = f"{svc} in {loc}, {city} {pin} – Rates & Site Visit | {SHORT_NAME}"[:120]
    desc = (f"{svc} in {loc}, {city} ({pin}) near {lm}. Indicative price: {r['price_range']}. "
            f"Site-visit turnaround: {r['turnaround']}. Check ORERA status before booking.")[:300]
    answer = (f"{svc} in {loc}, {city} (PIN {pin}): indicative price {r['price_range']}. "
              f"Close to {lm}. Site visits arranged in {r['turnaround']}. "
              f"Verify the ORERA registration on rera.odisha.gov.in before paying a token.")

    rnd = random.Random(slug)
    same_loc = [x for x in by_loc[loc] if x["slug"] != slug and x["service"] != svc]
    seen_s, picks_a = set(), []
    rnd.shuffle(same_loc)
    for x in same_loc:
        if x["service"] not in seen_s:
            seen_s.add(x["service"]); picks_a.append(x)
        if len(picks_a) == 3:
            break
    same_svc = [x for x in by_svc[svc] if x["locality"] != loc]
    rnd.shuffle(same_svc)
    seen_l, picks_b = set(), []
    for x in same_svc:
        if x["locality"] not in seen_l:
            seen_l.add(x["locality"]); picks_b.append(x)
        if len(picks_b) == 3:
            break
    mesh = "".join(f'<li><a href="/{x["slug"]}/">{E(x["service"])} in {E(x["locality"])}</a></li>'
                   for x in picks_a + picks_b)

    graph = [
        crumb_ld([("Home", DOMAIN + "/"), (loc, area_url), (f"{svc} in {loc}", url)]),
        {"@type": "WebPage", "@id": url + "#page", "url": url, "name": title,
         "dateModified": BUILD_DATE, "inLanguage": "en-IN"},
        {"@type": "RealEstateAgent", "@id": url + "#agent", "name": f"{SHORT_NAME} – {loc}",
         "url": url, "telephone": "+" + phone,
         "areaServed": [{"@type": "Place", "name": f"{loc}, {city}", "address": {
             "@type": "PostalAddress", "postalCode": pin, "addressLocality": city,
             "addressRegion": "Odisha", "addressCountry": "IN"}},
             {"@type": "City", "name": "Bhubaneswar"}],
         "priceRange": r["price_range"], "description": desc},
        faq_ld([(r["faq_q"], r["faq_a"])] if r["faq_q"] and r["faq_a"] else GENERIC_FAQ),
    ]
    faq_html = (f'<details open><summary>{E(r["faq_q"])}</summary><p>{E(r["faq_a"])}</p></details>'
                if r["faq_q"] and r["faq_a"] else "")
    faq_html += "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in GENERIC_FAQ)

    return (head(title, desc, url, graph) + body_open(slug, loc, svc, pin, lm, wa, phone) +
            f'<div class="wrap"><nav class="crumbs"><a href="/">Home</a> › <a href="/area/{slugify(loc)}/">{E(loc)}</a> › {E(svc)}</nav>'
            + sponsor_slot(loc) +
            f'<h1>{E(svc)} in {E(loc)}, {E(city)} – {E(pin)}</h1>'
            f'<span class="badge">Data updated: {BUILD_HUMAN}</span><span class="badge">Verify ORERA before booking</span>'
            f'<div class="answer"><strong>Quick answer:</strong> {E(answer)}</div>'
            f'<div class="card"><div class="price">{E(r["price_range"])}</div>'
            f'<div>📍 Near {E(lm)} · PIN {E(pin)}<br>⏱ Site-visit turnaround: {E(r["turnaround"])}</div>'
            f'<a class="btn js-wa" href="#">💬 Get Brochure on WhatsApp</a>'
            f'<a class="btn alt js-call" href="#">📞 Call Now</a></div>'
            + lead_builder() + comparison_and_checklist() + coupon_box() +
            f'<h2>Frequently asked questions</h2>{faq_html}'
            f'<h2>More in and around {E(loc)}</h2><ul class="links">{mesh}</ul>'
            f'<p><a href="/area/{slugify(loc)}/">All listings in {E(loc)}</a> · '
            f'<a href="/pincode/{E(pin)}/">PIN {E(pin)} listings</a></p>'
            + footer_html() + '</div>' + sticky_bar() + f'<script>{JS}</script></body></html>')


def hub_page(kind, key, rows):
    """kind: 'area' or 'pincode'"""
    r0 = rows[0]
    if kind == "area":
        slug_part, name = slugify(key), key
        url = f"{DOMAIN}/area/{slug_part}/"
        title = f"Property in {name}, Bhubaneswar – Flats, Plots & Villas | {SHORT_NAME}"
        h1 = f"Property in {name}, Bhubaneswar"
        pin = r0["pincode"]
    else:
        slug_part, name = key, key
        url = f"{DOMAIN}/pincode/{key}/"
        title = f"Property in PIN {key}, Bhubaneswar – Flats, Plots & Villas | {SHORT_NAME}"
        h1 = f"Property in PIN {key}, Bhubaneswar"
        pin = key
    desc = (f"Browse {len(rows)} property listings across {name}, Bhubaneswar: ORERA flats, plots, "
            f"duplex villas and builders with indicative rates.")[:300]
    services = sorted({x["service"] for x in rows})
    answer = (f"{name}, Bhubaneswar has {len(rows)} listings in our index covering "
              f"{', '.join(services[:4])}. Verify ORERA registration before booking.")
    items = "".join(f'<li><a href="/{x["slug"]}/">{E(x["service"])} – {E(x["locality"])} ({E(x["price_range"])})</a></li>'
                    for x in rows[:150])
    graph = [crumb_ld([("Home", DOMAIN + "/"), (h1, url)]),
             {"@type": "CollectionPage", "url": url, "name": title, "dateModified": BUILD_DATE},
             {"@type": "RealEstateAgent", "name": f"{SHORT_NAME} – {name}", "url": url,
              "areaServed": {"@type": "Place", "name": f"{name}, Bhubaneswar",
                             "address": {"@type": "PostalAddress", "postalCode": pin,
                                         "addressLocality": "Bhubaneswar", "addressRegion": "Odisha",
                                         "addressCountry": "IN"}}},
             faq_ld(GENERIC_FAQ)]
    wa = digits(r0["whatsapp"]) or EMPIRE_WHATSAPP
    return (head(title, desc, url, graph) +
            body_open(f"{kind}-{slug_part}", name, "Property", pin, r0["landmark"], wa, digits(r0["phone"]) or wa) +
            f'<div class="wrap"><nav class="crumbs"><a href="/">Home</a> › {E(h1)}</nav>' + sponsor_slot(name) +
            f'<h1>{E(h1)}</h1><span class="badge">Data updated: {BUILD_HUMAN}</span>'
            f'<div class="answer"><strong>Quick answer:</strong> {E(answer)}</div>'
            f'<a class="btn js-wa" href="#">💬 Ask on WhatsApp</a>'
            f'<h2>Listings</h2><ul class="links">{items}</ul>'
            + "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in GENERIC_FAQ)
            + footer_html() + '</div>' + sticky_bar() + f'<script>{JS}</script></body></html>')


def home_page(rows, locs, pins):
    url = DOMAIN + "/"
    desc = ("Index of ORERA-registered flats, Gharabari plots, duplex villas and builders in "
            "Bhubaneswar & Khordha with indicative rates by locality and PIN code.")
    graph = [crumb_ld([("Home", url)]),
             {"@type": "WebSite", "url": url, "name": SITE_NAME, "inLanguage": "en-IN", "dateModified": BUILD_DATE},
             {"@type": "RealEstateAgent", "name": SHORT_NAME, "url": url,
              "areaServed": [{"@type": "City", "name": "Bhubaneswar"}, {"@type": "AdministrativeArea", "name": "Khordha, Odisha"}]},
             faq_ld(GENERIC_FAQ)]
    top_l = sorted(locs, key=lambda k: -len(locs[k]))[:50]
    top_p = sorted(pins, key=lambda k: -len(pins[k]))[:25]
    lg = "".join(f'<li><a href="/area/{slugify(k)}/">{E(k)}</a></li>' for k in sorted(top_l))
    pg = "".join(f'<li><a href="/pincode/{E(k)}/">{E(k)}</a></li>' for k in sorted(top_p))
    return (head(SITE_NAME[:120], desc, url, graph) +
            body_open("home", "Bhubaneswar", "Property", "", "", EMPIRE_WHATSAPP, EMPIRE_WHATSAPP) +
            '<div class="wrap">' + sponsor_slot("Bhubaneswar") +
            f'<h1>{E(SITE_NAME)}</h1><span class="badge">Data updated: {BUILD_HUMAN}</span>'
            f'<div class="answer"><strong>Overview:</strong> {len(rows):,} property listings across '
            f'{len(locs)} Bhubaneswar &amp; Khordha localities — flats, plots, duplex villas and builders with '
            f'indicative price ranges. Verify ORERA registration before booking.</div>'
            f'<a class="btn js-wa" href="#">💬 Talk to a property advisor</a>'
            f'<h2>Browse by locality</h2><ul class="grid">{lg}</ul>'
            f'<h2>Browse by PIN code</h2><ul class="grid">{pg}</ul>'
            + coupon_box() + footer_html() + '</div>' + sticky_bar() + f'<script>{JS}</script></body></html>')


# --------------------------------------------------------------- SEO FILES
def sitemaps(urls):
    chunks = [urls[i:i + SITEMAP_CHUNK] for i in range(0, len(urls), SITEMAP_CHUNK)]
    names = []
    for i, ch in enumerate(chunks, 1):
        body = "".join(f"<url><loc>{E(u)}</loc><lastmod>{BUILD_DATE}</lastmod></url>" for u in ch)
        write(f"sitemap-{i}.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
              f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>')
        names.append(f"sitemap-{i}.xml")
    idx = "".join(f"<sitemap><loc>{DOMAIN}/{n}</loc><lastmod>{BUILD_DATE}</lastmod></sitemap>" for n in names)
    write("sitemap-index.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{idx}</sitemapindex>')


def indexnow(urls):
    payload = json.dumps({"host": "bbsr-property.netlify.app", "key": INDEXNOW_KEY,
                          "keyLocation": f"{DOMAIN}/{INDEXNOW_KEY}.txt",
                          "urlList": urls[:10000]}).encode("utf-8")

    def go():
        try:
            req = urllib.request.Request("https://api.indexnow.org/indexnow", data=payload, method="POST",
                                         headers={"Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                print(f"IndexNow ping: HTTP {resp.status}")
        except Exception as exc:  # never fail the build
            print(f"IndexNow ping skipped: {exc}")

    t = threading.Thread(target=go, daemon=True)
    t.start()
    return t


# --------------------------------------------------------------- MAIN
def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    rows = load_rows()
    by_loc, by_svc, pins = {}, {}, {}
    for r in rows:
        by_loc.setdefault(r["locality"], []).append(r)
        by_svc.setdefault(r["service"], []).append(r)
        if r["pincode"]:
            pins.setdefault(r["pincode"], []).append(r)

    urls = [DOMAIN + "/"]
    for k, v in sorted(by_loc.items()):
        write(f"area/{slugify(k)}/index.html", hub_page("area", k, v))
        urls.append(f"{DOMAIN}/area/{slugify(k)}/")
    for k, v in sorted(pins.items()):
        write(f"pincode/{k}/index.html", hub_page("pincode", k, v))
        urls.append(f"{DOMAIN}/pincode/{k}/")
    write("index.html", home_page(rows, by_loc, pins))
    for r in rows:
        write(f"{r['slug']}/index.html", listing_page(r, by_loc, by_svc))
        urls.append(f"{DOMAIN}/{r['slug']}/")

    sitemaps(urls)
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap-index.xml\n")
    write("_headers", "/*\n  X-Robots-Tag: index, follow\n  X-Content-Type-Options: nosniff\n"
          "  Cache-Control: public, max-age=0, must-revalidate\n")
    write(f"{INDEXNOW_KEY}.txt", INDEXNOW_KEY)
    print(f"Built {len(rows)} pages, {len(by_loc)} area hubs, {len(pins)} pincode hubs.")
    if not os.environ.get("NO_PING"):
        indexnow(urls).join(timeout=20)


if __name__ == "__main__":
    main()
