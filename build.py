#!/usr/bin/env python3
"""Static site generator for NYE in Melbourne.

Edit data/events.json (and the CONFIG block below), then run:
    python3 build.py
The complete site is written to ./docs, which Vercel serves as-is (see vercel.json).
"""
import hashlib
import json
import re
import shutil
from datetime import date
from html import escape
from pathlib import Path

# --------------------------------------------------------------------------------------
# CONFIG: change these before going live
# --------------------------------------------------------------------------------------
CONFIG = {
    "site_name": "NYE in Melbourne",
    "site_url": "https://nyeinmelbourne.com",   # your live domain, no trailing slash
    "contact_email": "aj@metatapdigital.com",
    "listing_price": 450,                     # AUD, + GST
    "top6_price": 1950,                       # AUD, + GST, Top 6 featured placement
    # Listing submissions are emailed to contact_email via FormSubmit (no account needed;
    # the first submission sends a one-time activation email to that inbox).
    "form_endpoint": "https://formsubmit.co/ajax/aj@metatapdigital.com",
    # Stripe Payment Link (or similar) for the $450 + GST listing fee. While it still contains
    # "YOUR_", submitters see a thank-you message and you email them an invoice instead.
    "payment_link": "https://buy.stripe.com/YOUR_PAYMENT_LINK",
    "year": 2027,                 # the New Year's Eve the guide pages target
    "next_year": 2028,
    "past_year": 2026,            # events with no "season" in events.json ran on this NYE
}

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
EVENTS = json.loads((ROOT / "data" / "events.json").read_text())
TODAY = date.today().isoformat()
Y, NY = CONFIG["year"], CONFIG["next_year"]
URL = CONFIG["site_url"]
P = CONFIG["listing_price"]
T6 = f"{CONFIG['top6_price']:,}"
# Content hashes for cache busting: the CSS/JS URLs change whenever the files do.
VER = {f: hashlib.md5((ROOT / "src" / f).read_bytes()).hexdigest()[:10] for f in ("style.css", "main.js")}

CATEGORY_LABELS = {
    "party": "Parties",
    "dining": "Dinners",
    "fine-dining": "Fine dining",
    "cruise": "Cruises",
    "rooftop": "Rooftops",
    "yarra": "Riverside",
    "family": "Family-friendly",
    "budget": "Under $250",
    "vantage": "Vantage points",
    "free": "Free",
    "bay": "Bayside",
}
AREAS = sorted({e["area"] for e in EVENTS})

NAV = [
    ("/#directory", "Events"),
    ("/new-years-eve-dinner-melbourne/", "Dinners"),
    ("/new-years-eve-cruises-melbourne/", "Cruises"),
    ("/new-years-eve-parties-melbourne/", "Parties"),
    ("/melbourne-fireworks-vantage-points/", "Vantage points"),
    ("/plan-your-night/", "Plan"),
]

# Photography: Wikimedia Commons, freely licensed. Resized to WebP in src/img.
PHOTOS = {
    "skyline": {
        "file": "st-kilda-skyline-2014", "w": 1920, "h": 968,
        "alt": "Midnight fireworks bursting from rooftops across the Melbourne skyline, seen across the St Kilda marina",
        "credit": "Chris Phutully", "license": "CC BY 2.0", "license_url": "https://creativecommons.org/licenses/by/2.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Melbourne_New_Year_2014_(11669464283).jpg",
    },
    "yarra": {
        "file": "yarra-princes-bridge-2011", "w": 1920, "h": 970,
        "alt": "New Year's Eve crowds on the Yarra River at Princes Bridge as fireworks go off over the city",
        "credit": "Travellers travel photobook", "license": "CC BY 2.0", "license_url": "https://creativecommons.org/licenses/by/2.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Melbourne_(27251052622).jpg",
    },
    "gold": {
        "file": "st-kilda-gold-2014", "w": 1920, "h": 1001,
        "alt": "Gold fireworks and smoke over the Melbourne city skyline on New Year's Eve, reflected in the water",
        "credit": "Chris Phutully", "license": "CC BY 2.0", "license_url": "https://creativecommons.org/licenses/by/2.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Melbourne_New_Year_2014_(11683530226).jpg",
    },
}
CAT_PHOTO = {"cruise": "skyline", "dining": "yarra", "fine-dining": "yarra", "yarra": "yarra", "party": "gold", "rooftop": "gold", "vantage": "skyline"}


PY = CONFIG["past_year"]
CITY, IN_CITY = "Melbourne", "in Melbourne"


def nye_day(y):
    return date(y, 12, 31).strftime("%A")


NYE_DAY = nye_day(Y)


def is_past(e):
    """Events are past unless events.json gives them "season": <current year>."""
    return e.get("season", PY) < Y


def tidy(text):
    """Drop 'still to be confirmed' wording from events that have already finished."""
    text = re.sub(r"[;,]?\s*(?:\b%d )?(?:prices? |pricing |times? |details )?(?:still )?TBC\b" % PY, "", text)
    text = text.replace(" \u2014 ", ", ")
    return re.sub(r"\(\s*\)", "", text).replace(" )", ")").strip()


STALE = re.compile(r"still to come|presale|on sale|book early|so book|book now|early bird|get in early|get on the|yet to be|to be confirmed|not (?:yet )?(?:been )?(?:announced|released)|\\bTBC\\b|tickets? (?:are )?(?:now|already)|already (?:out|live)|has confirmed it returns", re.I)
for _e in EVENTS:
    if is_past(_e):
        _keep = [x for x in re.split(r"(?<=[.!?]) (?=[A-Z0-9])", _e["blurb"]) if not STALE.search(x)]
        _e["blurb"] = " ".join(_keep) or f"Part of our New Year's Eve {PY} guide {IN_CITY}."
        _e["includes"] = [tidy(x) for x in _e["includes"] if tidy(x)]


def event_heading(e):
    name = e["name"]
    y = PY if is_past(e) else Y
    if str(y) in name:
        return name
    return f"{name} {y}" if ("NYE" in name or "New Year" in name) and not re.search(r"20\d\d", name) else f"{name}, NYE {y}"


def venue_short(e):
    v = e["venue"].split(",")[0].strip()
    return v.split("(")[0].strip() if v.count("(") != v.count(")") else v


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("&", "and").replace("'", "")).strip("-")


AREA_PREP = {
    "Howard Smith Wharves": "at", "North Shore": "on the", "Northern Beaches": "on the", "Eastern Suburbs": "in the",
    "Inner West": "in the", "Inner City": "in the", "Inner North": "in the", "Northern Gold Coast": "on the",
    "Western Suburbs & Coast": "in the", "South of the River": "", "Swan Valley": "in the", "Sydney CBD": "in the",
    "Melbourne CBD": "in the", "CBD & Eagle Street": "in the", "Gay Village & Oxford Road": "in the",
    "Northside & Bayside": "in",
}
GENERIC_AREAS = {"North Shore", "Northern Beaches", "Eastern Suburbs", "Inner West", "Inner City", "Inner North",
                 "Western Suburbs & Coast", "South of the River", "CBD & Eagle Street", "Northside & Bayside"}


def area_path(area):
    return f"/new-years-eve-{slugify(area)}/"


def area_events(area):
    return [e for e in EVENTS if e["area"] == area]


def area_in(area):
    return " ".join(x for x in (AREA_PREP.get(area, "in"), area) if x)


def area_name(area):
    return f"{area}, {CITY}" if area in GENERIC_AREAS else area


def area_facts(area):
    """Facts for an area page, all counted from events.json."""
    ev = [e for e in area_events(area) if is_past(e)]
    subs, cats, fw = {}, {}, {}
    for e in ev:
        subs[e["suburb"]] = subs.get(e["suburb"], 0) + 1
        for c in e["categories"]:
            cats[c] = cats.get(c, 0) + 1
        f = e["fireworks"]
        if not re.search(r"not stated|check|no view stated|not advertised|tbc", f, re.I):
            fw[f] = fw.get(f, 0) + 1
    top = lambda d, n: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])[:n]]
    prices = sorted(e["price_from"] for e in ev if e.get("price_from"))
    free = sum(1 for e in ev if e.get("price_from") == 0)
    return ev, top(subs, 5), cats, [(k, fw[k]) for k in top(fw, 3)], prices, free


def listing(words_):
    words_ = list(words_)
    return words_[0] if len(words_) == 1 else ", ".join(words_[:-1]) + " and " + words_[-1]


def area_copy(area):
    ev, subs, cats, fw, prices, free = area_facts(area)
    where = area_in(area)
    kinds = [f"{cats[c]} {label}" for c, label in (("dining", "dinners"), ("party", "parties"), ("cruise", "cruises"),
             ("rooftop", "rooftops"), ("beach-club", "beach clubs"), ("family", "family-friendly options")) if cats.get(c, 0) > 1]
    suburbs = f" It covers {listing(subs)}." if len(subs) > 1 else ""
    unit = " (approximate AUD)" if CITY == "Bali" else ""
    cost = ""
    if prices:
        cost = (f"Starting prices ran from {money(prices[0])} to {money(prices[-1])} per person{unit} for NYE {PY}"
                if prices[0] != prices[-1] else f"Starting prices were {money(prices[0])} per person{unit} for NYE {PY}")
        cost += f", and {free} {'was' if free == 1 else 'were'} free." if free else "."
    elif free:
        cost = f"{free} of the NYE {PY} events were free."
    intro = (f"Planning New Year's Eve {Y} {where}? Start here.{suburbs} Our NYE {PY} guide had {len(ev)} events {where}"
             + (f", including {listing(kinds)}" if kinds else "") + f". Those nights have finished, but the same venues are a good place to start for {Y}.")
    faq = [
        (f"What's on {where} for New Year's Eve {Y}?",
         f"Venues have not released most NYE {Y} events yet. They usually go on sale from around October. On NYE {PY}, {listing([escape(e['name']) for e in ev[:3]])} were among the {len(ev)} events we listed {where}. New {Y} events are added to this page as they are listed."),
        (f"How much does New Year's Eve {where} cost?",
         (cost + f" Use that as a guide only, because {Y} prices are set by each venue.") if cost else f"Most venues {where} did not publish a price for NYE {PY}. Contact the venue for {Y} prices."),
    ]
    if fw:
        faq.append((f"Can you see fireworks {where}?",
                    f"It depends on the venue. For NYE {PY}, the most common descriptions {where} were: " + "; ".join(f"{escape(k)} ({n})" for k, n in fw)
                    + f". Always ask the venue about its own view before you book for {Y}."))
    return ev, intro, cost, faq


AREA_PAGES = [a for a in sorted({e["area"] for e in EVENTS}) if not a.startswith("On the ") and len(area_events(a)) >= 4]


def j(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1).replace("</", "<\\/")


def money(n):
    return "Free" if n == 0 else f"${n:,.0f}"


def icon(name):
    return f'<i class="ph ph-{name}" aria-hidden="true"></i>'


ARROW = icon("arrow-right")


def img(key, cls="", sizes="100vw", eager=False):
    p = PHOTOS[key]
    f = p["file"]
    load = 'fetchpriority="high" loading="eager"' if eager else 'loading="lazy" decoding="async"'
    return (f'<img class="{cls}" src="/img/{f}-1920.webp" srcset="/img/{f}-960.webp 960w, /img/{f}-1920.webp 1920w" '
            f'sizes="{sizes}" width="{p["w"]}" height="{p["h"]}" alt="{escape(p["alt"])}" {load}>')


def words(text, accent=None, start=0):
    """Wrap each word for the staggered headline reveal. `accent` words get the gold colour."""
    out, i = [], start
    for w in text.split():
        cls = ' class="accent"' if accent and w in accent else ""
        out.append(f'<span class="w"><span{cls} style="--i:{i}">{escape(w)}</span></span>')
        i += 1
    return " ".join(out)


def countdown(size="lg", label=None):
    units = [("d", "days"), ("h", "hrs"), ("m", "min"), ("s", "sec")]
    inner = "".join(
        f'<div class="cd-u"><span class="cd-n" data-u="{k}">00</span><span class="cd-l">{v}</span></div>'
        for k, v in units
    )
    lab = f'<p class="cd-cap">{label}</p>' if label else ""
    return (f'<div class="cd cd--{size}"><div class="cd-row" data-countdown role="timer" '
            f'aria-label="Countdown to midnight, New Year\'s Eve {Y} in Melbourne">{inner}</div>{lab}</div>')


def deadline():
    return f'<p class="cd-deadline">{icon("clock")} Midnight AEDT, {NYE_DAY} 31 December {Y}</p>'


# --------------------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------------------
def layout(path, title, description, body, schema=None, og_type="website", active=None, head_extra="", og_image=None):
    canonical = URL + path
    schemas = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": CONFIG["site_name"],
            "url": URL + "/",
            "potentialAction": {
                "@type": "SearchAction",
                "target": URL + "/?q={search_term_string}#directory",
                "query-input": "required name=search_term_string",
            },
        }
    ] if path == "/" else []
    schemas += schema or []
    cur = ' aria-current="page"'
    nav = "".join(f'<li><a href="{h}"{cur if h == (active or path) else ""}>{t}</a></li>' for h, t in NAV)
    ld = "".join(f'<script type="application/ld+json">{j(s)}</script>' for s in schemas)
    og = og_image or f"{URL}/og.jpg"
    credits = " ".join(
        f'<a href="{p["source"]}" rel="noopener" target="_blank">Photo: {escape(p["credit"])}</a> '
        f'(<a href="{p["license_url"]}" rel="noopener license" target="_blank">{p["license"]}</a>), resized.'
        for p in PHOTOS.values()
    )
    return f"""<!doctype html>
<html lang="en-AU">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{canonical}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="geo.region" content="AU-VIC"><meta name="geo.placename" content="Melbourne">
<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="{CONFIG['site_name']}">
<meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{canonical}"><meta property="og:image" content="{og}"><meta property="og:locale" content="en_AU">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{og}">
<meta name="theme-color" content="#080a10">
<script>document.documentElement.classList.add("js")</script>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Geist:wght@400..600&family=Geist+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://unpkg.com/@phosphor-icons/web@2.1.1/src/regular/style.css">
{head_extra}
<link rel="stylesheet" href="/style.css?v={VER['style.css']}">
{ld}
<script>window.va = window.va || function () {{ (window.vaq = window.vaq || []).push(arguments); }};</script>
<script defer src="/_vercel/insights/script.js"></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="nav" data-nav><div class="wrap nav-in">
<a class="logo" href="/" aria-label="NYE in Melbourne, home">NYE <span>in</span> Melbourne</a>
<nav aria-label="Main"><ul id="menu">{nav}</ul></nav>
<a class="btn btn-gold btn-sm nav-cta" href="/list-your-event/">List your event</a>
<button class="menu-btn" aria-label="Open menu" aria-expanded="false" aria-controls="menu">{icon("list")}</button>
</div></header>
<main id="main">
<div class="nav-sentinel" aria-hidden="true"></div>
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="foot-grid">
<div class="foot-brand"><a class="logo" href="/">NYE <span>in</span> Melbourne</a>
<p>The independent guide to New Year's Eve {Y} in Melbourne: fireworks vantage points, Yarra River cruises, dinners and parties in one place.</p>
{countdown("sm")}</div>
<div><h2 class="foot-h">Explore</h2><ul>
<li><a href="/#directory">All NYE events</a></li><li><a href="/new-years-eve-dinner-melbourne/">NYE dinners</a></li>
<li><a href="/new-years-eve-cruises-melbourne/">NYE cruises</a></li><li><a href="/new-years-eve-parties-melbourne/">NYE parties</a></li>
<li><a href="/family-new-years-eve-melbourne/">Family NYE</a></li></ul></div>
<div><h2 class="foot-h">Plan</h2><ul>
<li><a href="/melbourne-fireworks-vantage-points/">Vantage points map</a></li><li><a href="/plan-your-night/">Fireworks times</a></li>
<li><a href="/plan-your-night/#transport">Transport</a></li><li><a href="/#faq">FAQ</a></li></ul></div>
<div><h2 class="foot-h">Venues</h2><ul>
<li><a href="/list-your-event/">List your event, ${P} + GST</a></li>
<li><a href="/about/">About NYE in Melbourne</a></li>
<li><a href="mailto:{CONFIG['contact_email']}">{CONFIG['contact_email']}</a></li></ul></div>
</div>
<p class="fine">NYE in Melbourne is an independent guide and is not affiliated with the City of Melbourne or the official Melbourne New Year's Eve event. Prices and details come from venues or their published information and can change, so confirm with the venue before booking. We acknowledge the Wurundjeri Woi-wurrung and Bunurong peoples of the Kulin Nation, the Traditional Owners of the land and waters on which Melbourne stands. © {Y} {CONFIG['site_name']}.</p>
<p class="fine credits">Photography via Wikimedia Commons. {credits}</p>
</div></footer>
<div class="grain" aria-hidden="true"></div>
<script src="/main.js?v={VER['main.js']}" defer></script>
</body>
</html>"""


def hero(photo, h1, sub, ctas, aside="", kind="full", crumbs="", pos="center"):
    return f"""<section class="hero hero--{kind}" data-hero style="--pos:{pos}">
<div class="hero-media">{img(photo, "hero-img", eager=True)}</div>
<canvas class="fx" data-fireworks aria-hidden="true"></canvas>
<div class="hero-shade" aria-hidden="true"></div>
<div class="wrap hero-grid">
<div class="hero-copy">{crumbs}<h1>{h1}</h1><p class="hero-sub reveal" style="--i:6">{sub}</p>
<div class="hero-ctas reveal" style="--i:7">{ctas}</div></div>
{f'<div class="hero-aside reveal" style="--i:8">{aside}</div>' if aside else ''}
</div></section>"""


# --------------------------------------------------------------------------------------
# Components
# --------------------------------------------------------------------------------------
def card(e, i):
    cats = " ".join(e["categories"])
    search = " ".join([e["name"], e["venue"], e["suburb"], e["area"], " ".join(e["categories"]), e["blurb"]]).lower()
    tags = "".join(f"<li>{CATEGORY_LABELS.get(c, c)}</li>" for c in e["categories"][:2])
    price = e["price_from"]
    price_html = (
        "<b>Free</b><span>ticket required</span>" if price == 0
        else f"<b>{money(price)}</b><span>from, per person</span>" if price
        else "<b>TBA</b><span>see venue</span>"
    )
    loc = e["suburb"] if e["suburb"] in e["area"] else f'{e["suburb"]}, {e["area"]}'
    rank = 2 if e.get("priority") else 1 if e.get("featured") else 0
    label = '<span class="ev-feat ev-prio">Priority</span>' if e.get("priority") else '<span class="ev-feat">Featured</span>' if e.get("featured") else ""
    past = is_past(e)
    if past:
        label = f'<span class="ev-past">Past event · NYE {PY}</span>'
        price_html = price_html.replace("from, per person", f"NYE {PY} price, pp").replace("ticket required", f"on NYE {PY}").replace("see details", f"on NYE {PY}").replace("see entry details", f"on NYE {PY}").replace("see venue", "price not listed").replace("TBA", "n/a")
    action = (f'<a class="btn btn-ghost btn-sm ev-book" href="/events/{e["slug"]}/">Look back</a>' if past else
              f'<a class="btn btn-gold btn-sm ev-book" href="{e["url"]}" target="_blank" rel="noopener sponsored">Book {icon("arrow-up-right")}</a>')
    return f"""<article class="ev reveal{' is-prio' if e.get('priority') else ' is-feat' if e.get('featured') else ''}" style="--i:{i % 6};view-transition-name:ev-{e['slug']}" data-cats="{cats}" data-area="{escape(e['area'])}" data-price="{price if price is not None else ''}" data-featured="{rank}" data-order="{i}" data-search="{escape(search)}">
<div class="ev-top"><span class="ev-loc">{icon("map-pin")} {escape(loc)}</span>{label}</div>
<h3><a class="ev-link" href="/events/{e['slug']}/">{escape(e['name'])}</a></h3>
<p>{escape(e['blurb'])}</p>
<ul class="ev-tags"><li class="ev-fw">{icon("sparkle")} {escape(tidy(e['fireworks']) or 'Not stated')}</li>{tags}</ul>
<div class="ev-foot"><div class="ev-price">{price_html}</div>
{action}</div>
</article>"""


def directory(events, heading, sub, show_filters=True, anchor="directory"):
    upcoming = [e for e in events if not is_past(e)]
    past_events = [e for e in events if is_past(e)]
    lead = upcoming_block(upcoming)
    if not past_events:
        return lead
    events = past_events
    sub = f"{sub} <b>Every event below is a past event from NYE {PY} and has finished.</b> Use them as a guide while {Y} events are announced."
    used = []
    for e in events:
        for c in e["categories"]:
            if c not in used:
                used.append(c)
    order = [c for c in CATEGORY_LABELS if c in used]
    chips = '<button class="chip" data-cat="all" aria-pressed="true">All</button>' + "".join(
        f'<button class="chip" data-cat="{c}" aria-pressed="false">{CATEGORY_LABELS[c]}</button>' for c in order
    )
    areas = '<option value="all">All areas</option>' + "".join(
        f'<option>{escape(a)}</option>' for a in AREAS if any(e["area"] == a for e in events)
    )
    filters = f"""<div class="dir-tools">
<label class="search">{icon("magnifying-glass")}<span class="sr">Search events</span><input id="q" type="search" placeholder="Search venue, suburb or vibe" autocomplete="off"></label>
<label class="sel"><span class="sr">Filter by area</span><select id="area">{areas}</select>{icon("caret-down")}</label>
<label class="sel"><span class="sr">Sort</span><select id="sort"><option value="featured">Featured first</option><option value="low">Price, low to high</option><option value="high">Price, high to low</option></select>{icon("caret-down")}</label>
</div>
<div class="chips" role="group" aria-label="Filter by type">{chips}</div>
<p class="count" aria-live="polite"></p>""" if show_filters else ""
    cards = "".join(card(e, i) for i, e in enumerate(events))
    return lead + f"""<section class="sec" id="{anchor}" data-directory><div class="wrap">
<div class="sec-head split"><h2 class="reveal">{heading}</h2><p class="reveal" style="--i:1">{sub}</p></div>
{filters}
<div class="ev-grid">{cards}</div>
<p class="empty">No events match that search. Try another filter, or <a href="/list-your-event/">list yours</a>.</p>
</div></section>"""


def list_band():
    return f"""<section class="sec sec--tight"><div class="wrap"><div class="band reveal">
<div><h2>Selling NYE tickets in Melbourne?</h2><p>October to December is when Melbourne searches for its New Year's Eve plans. Be in front of them for ${P} + GST, no commission.</p></div>
<a class="btn btn-ink" href="/list-your-event/">List your event {ARROW}</a></div></div></section>"""


def item_list(events, name):
    return {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": name,
        "numberOfItems": len(events),
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": f"{URL}/events/{e['slug']}/", "name": e["name"]}
            for i, e in enumerate(events)
        ],
    }


def breadcrumbs(*pairs):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": URL + p} for i, (n, p) in enumerate(pairs)
        ],
    }


def crumb_html(*pairs):
    parts = [f'<a href="{p}">{escape(n)}</a>' for n, p in pairs[:-1]] + [f'<span aria-current="page">{escape(pairs[-1][0])}</span>']
    return f'<nav class="crumbs reveal" aria-label="Breadcrumb">{" / ".join(parts)}</nav>'


# --------------------------------------------------------------------------------------
# Content: FAQ, timeline, vantage points
# --------------------------------------------------------------------------------------
FAQ = [
    (f"What time are the Melbourne New Year's Eve fireworks in {Y}?",
     f"Based on recent years, there are two displays on {NYE_DAY} 31 December {Y}: family-friendly fireworks at 9:30pm and the main fireworks at midnight to welcome {NY}. In 2025 the midnight show used fireworks and lasers on 27 rooftops across the city skyline, designed to be seen from all over Melbourne. The City of Melbourne confirms the {Y} program closer to the night."),
    ("Where is the best place to watch the Melbourne fireworks?",
     "The City of Melbourne's free Celebration Zones (Docklands, Kings Domain, Treasury Gardens and Flagstaff Gardens in 2025) have entertainment, food trucks and good views of both shows. Federation Square, Birrarung Marr and the Southbank Promenade put you on the river but get very crowded. Further out, Ruckers Hill in Northcote, St Kilda foreshore and Williamstown give skyline views with more space. See our <a href=\"/melbourne-fireworks-vantage-points/\">Melbourne fireworks vantage points</a> guide."),
    ("Are the Melbourne NYE fireworks free to watch?",
     "Yes. The City of Melbourne's fireworks and Celebration Zones are free and need no booking. Because the midnight fireworks launch from rooftops across the skyline, you can also watch for free from parks, hills and beaches with a clear view of the CBD. Paid options such as rooftop parties, riverside dinners, cruises and the Melbourne Skydeck give you a guaranteed spot."),
    ("How much does a New Year's Eve cruise in Melbourne cost?",
     "NYE cruises on the Yarra River and from Docklands ranged for NYE 2026 from about $125 for a short family twilight cruise timed for the 9:30pm fireworks, to around $209 for a midnight-only cruise, $230 to $375 for party cruises with drinks, and about $575 for a four-course dinner cruise. Smaller boats and dinner cruises sell out first. Compare them on our <a href=\"/new-years-eve-cruises-melbourne/\">NYE cruises in Melbourne</a> page."),
    ("Where can I have dinner with a fireworks view in Melbourne?",
     f"Southbank and South Wharf are the best bets for a riverside table: Ludlow, BearBrass, P.J. O'Brien's, Hophaus and Ruby Riviera all run NYE menus, and Strato on level 40 looks across the whole skyline. Early sittings are cheaper and family-friendly. See our <a href=\"/new-years-eve-dinner-melbourne/\">NYE dinners in Melbourne</a> list."),
    ("What time should I arrive at a free vantage point?",
     "The Celebration Zones opened at 6pm in 2025, and riverside spots like Southbank Promenade, Federation Square and Birrarung Marr get very busy by 8pm. Several Yarra bridges and city streets close to pedestrians during the evening, so plan your route and arrive well before the 9:30pm fireworks."),
    ("Is public transport free on New Year's Eve in Melbourne?",
     "In 2025, all Victorian public transport was free from 6pm on New Year's Eve until 6am on New Year's Day, with extra trains, trams and buses running all night. Flinders Street and Southern Cross stations stayed open all night, while Parliament, Flagstaff and Melbourne Central were open until 3am. Check ptv.vic.gov.au for the confirmed 2027 arrangements closer to the date."),
    ("Can I bring alcohol to the Melbourne fireworks?",
     "No, not to the official event. The City of Melbourne's New Year's Eve is an alcohol-free event and fines apply, so the Celebration Zones are alcohol-free. Other councils set their own rules: Footscray Park's event is alcohol-free, and St Kilda's foreshore has a glass ban. Licensed venues, cruises and parties are the way to have a drink."),
    ("What are the best family-friendly NYE options in Melbourne?",
     "The 9:30pm fireworks are made for kids. The free Celebration Zones have family entertainment, food trucks and accessible toilets, Footscray Park runs its own 9:30pm fireworks with lost-kids wristbands, and there are family twilight cruises and early dinner sittings with kids' prices at Ludlow, BearBrass, Byblós and Ruby Riviera."),
    ("Is NYE in Melbourne the official Melbourne New Year's Eve website?",
     "No. NYE in Melbourne is an independent guide and event directory. The official event is produced by the City of Melbourne at nye.melbourne.vic.gov.au. We bring together official information and bookable dinners, cruises and parties so you can plan the whole night in one place."),
    ("How do I list my New Year's Eve event on NYE in Melbourne?",
     f"It's a one-off ${P} + GST fee with no commission, or ${T6} + GST for a Top 6 featured spot. Your event gets its own optimised page, a place in our directory and category pages, and a direct link to your booking page. <a href=\"/list-your-event/\">List your event here</a>."),
]


def faq_block(items, heading, sub):
    qs = "".join(
        f'<details class="reveal" style="--i:{i % 6}"><summary>{escape(q)}{icon("plus")}</summary><div class="ans"><p>{a}</p></div></details>'
        for i, (q, a) in enumerate(items)
    )
    return f"""<section class="sec" id="faq"><div class="wrap faq-grid">
<div class="faq-side"><h2 class="reveal">{heading}</h2><p class="reveal" style="--i:1">{sub}</p></div>
<div class="faq">{qs}</div></div></section>"""


def faq_schema(items):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items
        ],
    }


# (label, description, sky 0 day / 1 dusk / 2 night / 3 midnight, burst: "", "family", "midnight")
# Times follow the 2025 City of Melbourne event; the 2027 program is confirmed closer to the night.
TIMELINE = [
    ("Afternoon", "Road closures begin around the CBD from about 4pm, and access to the Docklands Victoria Harbour Promenade is restricted (2025).", 0, ""),
    ("6:00pm", "Free public transport starts statewide. The Celebration Zones open with DJs, silent discos, dance workshops and food trucks.", 1, ""),
    ("7:00pm", "Northbank and Southbank pedestrian bridges and Sandridge Bridge close for the night (2025).", 1, ""),
    ("9:30pm", "The family fireworks, made for kids and early nights.", 2, "family"),
    ("10:30pm", "Swanston Street from Hamer Hall to Collins Street, including Princes Bridge, and parts of Flinders Street close to pedestrians (2025).", 2, ""),
    ("Midnight", f"The midnight fireworks and lasers launch from rooftops across the city skyline to welcome {NY}.", 3, "midnight"),
    ("1:00am", "The Celebration Zones close. Allow time for the crowds to clear.", 2, ""),
    ("Until 6:00am", "Free public transport keeps running. Flinders Street and Southern Cross stayed open all night in 2025.", 2, ""),
]


def night_story(heading, sub):
    steps = "".join(
        f'<li class="step" data-step data-sky="{sky}" data-burst="{burst}" data-clock="{escape(t)}"><h3>{escape(t)}</h3><p>{escape(d)}</p></li>'
        for t, d, sky, burst in TIMELINE
    )
    return f"""<section class="sec night" id="night"><div class="wrap">
<div class="sec-head split"><h2 class="reveal">{heading}</h2><p class="reveal" style="--i:1">{sub}</p></div>
<div class="night-grid">
<div class="stage" aria-hidden="true">
<div class="sky sky-0"></div><div class="sky sky-1"></div><div class="sky sky-2"></div><div class="sky sky-3"></div>
<canvas class="fx" data-fireworks="story"></canvas>
<div class="stage-clock" data-stage-clock>Morning</div>
<div class="stage-water"></div>
</div>
<ol class="steps">{steps}</ol>
</div></div></section>"""


# name, area, view, entry type, note, lat, lng
VANTAGE = [
    ("Docklands (Victoria Harbour)", "Docklands", "Fireworks over the harbour and skyline", "zone", "Official Celebration Zone, alcohol-free. Promenade access restricted from 4pm (2025)", -37.8195, 144.9410),
    ("Kings Domain", "Beside the Royal Botanic Gardens", "City skyline from the south", "zone", "Official Celebration Zone on grassy slopes", -37.8268, 144.9741),
    ("Treasury Gardens", "East Melbourne", "Eastern edge of the CBD", "zone", "Official Celebration Zone with food trucks and bands", -37.8141, 144.9764),
    ("Flagstaff Gardens", "West Melbourne", "Northern edge of the CBD", "zone", "Official Celebration Zone in the city's oldest park", -37.8106, 144.9545),
    ("Federation Square", "Melbourne CBD", "Right in the middle of the city", "free", "Free DJs and both fireworks shows. Very crowded", -37.8180, 144.9691),
    ("Birrarung Marr", "Beside the Yarra", "River reflections", "free", "Expect heavy crowds", -37.8185, 144.9735),
    ("Southbank Promenade and Queensbridge Square", "Southbank", "River and skyline", "free", "Very busy. Arrive by 8pm", -37.8207, 144.9617),
    ("Alexandra Gardens", "Southbank", "Across the Yarra to the city", "free", "Close to the Princes Bridge closures, so plan your exit", -37.8212, 144.9720),
    ("Melbourne Skydeck", "Southbank, level 88", "Above the rooftop fireworks", "paid", "Ticketed party with drinks. Book ahead", -37.8214, 144.9645),
    ("Ruckers Hill", "Northcote", "Elevated, uninterrupted skyline", "free", "Local favourite. Bring a rug", -37.7752, 144.9931),
    ("Edinburgh Gardens", "Fitzroy North", "Distant skyline", "check", "Check City of Yarra alcohol rules for the night", -37.7867, 144.9822),
    ("St Kilda foreshore", "St Kilda", "Skyline across the bay", "check", "Glass banned. Check Port Phillip alcohol rules", -37.8668, 144.9738),
    ("Williamstown Beach and The Strand", "Williamstown", "Skyline across Hobsons Bay", "check", "Quieter. Council alcohol-free zones apply", -37.8628, 144.8960),
    ("Footscray Park", "Footscray", "Its own 9:30pm fireworks", "free", "Alcohol- and pet-free family event", -37.7925, 144.9045),
]
PILL = {
    "free": ("Free", "free"),
    "zone": ("Free, official zone", "free"),
    "paid": ("Paid ticket", "paid"),
    "check": ("Free, check rules", "check"),
}


def pill(t):
    label, cls = PILL[t]
    return f'<span class="pill pill--{cls}">{label}</span>'


# --------------------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------------------
def marquee():
    links = "".join(
        f'<a href="{area_path(a) if a in AREA_PAGES else f"/?area={escape(a)}#directory"}">{escape(a)}</a>{icon("sparkle")}' for a in AREAS
    )
    dup = re.sub(r'<a ', '<a tabindex="-1" ', links)
    return f"""<nav class="marquee" aria-label="Browse events by area"><div class="mq-track">{links}</div><div class="mq-track" aria-hidden="true">{dup}</div></nav>"""


def priority_spotlight(prio):
    if not prio:
        return ""
    cells = ""
    for i, e in enumerate(prio[:3]):
        photo = next((CAT_PHOTO[c] for c in e["categories"] if c in CAT_PHOTO), "skyline")
        price = "Free" if e["price_from"] == 0 else f"From {money(e['price_from'])}" if e["price_from"] else "See venue"
        inc = "".join(f"<li>{icon('check')}{escape(x)}</li>" for x in e["includes"][:3])
        loc = e["suburb"] if e["suburb"] in e["area"] else f'{e["suburb"]}, {e["area"]}'
        cells += f"""<article class="pr pr-{i} reveal" style="--i:{i}">
<div class="pr-media">{img(photo, "", sizes="(max-width: 900px) 100vw, 60vw")}</div>
<div class="pr-copy">
<span class="pr-kicker">{icon("star")} {f"Past event · NYE {PY}" if is_past(e) else "Priority listing"}</span>
<h3><a href="/events/{e['slug']}/">{escape(e['name'])}</a></h3>
<p class="pr-loc">{icon("map-pin")} {escape(loc)} · {icon("sparkle")} {escape(e['fireworks'])}</p>
<p class="pr-blurb">{escape(e['blurb'])}</p>
<ul class="pr-inc">{inc}</ul>
<div class="pr-foot"><span class="pr-price">{price}<small>{escape(e['price_text'])}</small></span>
<span class="pr-ctas">{"" if is_past(e) else f'<a class="btn btn-gold btn-sm" href="{e["url"]}" target="_blank" rel="noopener sponsored">Book {icon("arrow-up-right")}</a>'}<a class="btn btn-ghost btn-sm" href="/events/{e['slug']}/">Details</a></span></div>
</div></article>"""
    return f"""<section class="sec sec--prio" aria-labelledby="prio-h"><div class="wrap">
<div class="sec-head split"><h2 id="prio-h" class="reveal">NYE {PY} highlights</h2><p class="reveal" style="--i:1">Three nights that helped make NYE {PY}. They have finished. Venues can <a href="/list-your-event/">claim a priority spot for {Y}</a>.</p></div>
<div class="prio">{cells}</div></div></section>"""


def featured_rail(featured):
    cards = "".join(
        f"""<a class="rc reveal" style="--i:{i};--gx:{(i * 37) % 100}%;--gy:{(i * 53) % 100}%" href="/events/{e['slug']}/">
<span class="rc-loc">{icon("map-pin")} {escape(e['suburb'])}</span>{f'<span class="ev-past">Past event · NYE {PY}</span>' if is_past(e) else ""}
<h3>{escape(e['name'])}</h3>
<p>{escape(e['blurb'])}</p>
<span class="rc-foot"><span class="rc-price">{money(e['price_from']) if e['price_from'] is not None else 'TBA'}</span><span class="rc-fw">{icon("sparkle")} {escape(e['fireworks'])}</span></span>
</a>""" for i, e in enumerate(featured)
    )
    return f"""<section class="sec sec--rail"><div class="wrap rail-head">
<h2 class="reveal">Featured on NYE {PY}</h2>
<div class="rail-btns"><button class="icon-btn" data-rail="-1" aria-label="Previous featured events">{icon("arrow-left")}</button><button class="icon-btn" data-rail="1" aria-label="Next featured events">{icon("arrow-right")}</button></div>
</div>
<div class="rail" data-rail-track tabindex="0" role="region" aria-label="Featured events">{cards}</div></section>"""


def bento():
    cells = [
        ("b-dinner", "yarra", "/new-years-eve-dinner-melbourne/", "Dinners with a view", "From riverside tables at Southbank and South Wharf to fine dining at Society and Maison Bâtard.", "See dinners"),
        ("b-cruise", "skyline", "/new-years-eve-cruises-melbourne/", "Out on the water", "Yarra River and Docklands cruises timed for the 9:30pm and midnight fireworks.", "See cruises"),
        ("b-party", "gold", "/new-years-eve-parties-melbourne/", "Parties and rooftops", "Rooftop at QT, Riverland, the Skydeck and New Year's at the Bowl.", "See parties"),
        ("b-family", None, "/family-new-years-eve-melbourne/", "Home before midnight", "The 9:30pm fireworks, free Celebration Zones and Footscray Park.", "See family picks"),
    ]
    out = ""
    for i, (cls, photo, href, h, p, cta) in enumerate(cells):
        media = f'<div class="b-media">{img(photo, "", sizes="(max-width: 768px) 100vw, 50vw")}</div>' if photo else '<div class="b-glow" aria-hidden="true"></div>'
        out += f'<a class="b {cls} reveal" style="--i:{i}" href="{href}">{media}<div class="b-copy"><h3>{h}</h3><p>{p}</p><span class="b-go">{cta} {ARROW}</span></div></a>'
    return f"""<section class="sec"><div class="wrap">
<div class="sec-head split"><h2 class="reveal">Pick your kind of night</h2><p class="reveal" style="--i:1">Four ways to see in {NY}, from a riverside table to a picnic rug in Kings Domain.</p></div>
<div class="bento">{out}</div></div></section>"""


def vantage_teaser():
    rows = "".join(
        f'<li><div><b>{escape(n)}</b><span>{escape(a)}</span></div>{pill(t)}</li>' for n, a, v, t, note, *_ in VANTAGE[:6]
    )
    return f"""<section class="sec"><div class="wrap zig">
<figure class="zig-media reveal">{img("gold", "", sizes="(max-width: 768px) 100vw, 50vw")}</figure>
<div class="zig-copy"><h2 class="reveal">Where to watch for free</h2>
<p class="reveal" style="--i:1">The midnight fireworks launch from rooftops across the city, so you can watch from all over Melbourne. Here's where to set up.</p>
<ul class="vlist reveal" style="--i:2">{rows}</ul>
<a class="btn btn-ghost reveal" style="--i:3" href="/melbourne-fireworks-vantage-points/">Open the vantage map {ARROW}</a></div>
</div></section>"""


def quick_form(fid, heading, prices=False):
    """Short listing form: event URL, company, contact, email, phone. Sends by email or WhatsApp."""
    pkg = (f'<fieldset class="qf-pkg"><legend>Package</legend>'
           f'<label class="qf-opt"><input type="radio" name="package" value="Standard listing, ${P} + GST" checked>'
           f'<span><b>${P}</b><small>+ GST</small><em>Standard listing</em></span></label>'
           f'<label class="qf-opt qf-top6"><input type="radio" name="package" value="Top 6 featured, ${T6} + GST">'
           f'<span><b>${T6}</b><small>+ GST</small><em>Top 6 featured</em></span></label></fieldset>')
    sub = (f'No commission. Live within one business day.' if prices
           else f'From ${P} + GST. No commission. Live within one business day.')
    return f"""<form class="listing qf" id="{fid}" data-endpoint="{CONFIG['form_endpoint']}" data-payment="{CONFIG['payment_link']}" data-email="{CONFIG['contact_email']}">
<div class="qf-head"><p class="qf-title" id="{fid}-title">{heading}</p><p class="qf-sub">{sub}</p></div>
{pkg}
<div class="fld full"><label for="{fid}-url">Event URL *</label><input id="{fid}-url" name="event_url" type="url" required placeholder="https://"></div>
<div class="fld full"><label for="{fid}-co">Company name *</label><input id="{fid}-co" name="company" required autocomplete="organization"></div>
<div class="fld full"><label for="{fid}-contact">Contact name *</label><input id="{fid}-contact" name="contact_name" required autocomplete="name"></div>
<div class="fld"><label for="{fid}-email">Email *</label><input id="{fid}-email" name="email" type="email" required autocomplete="email"></div>
<div class="fld"><label for="{fid}-phone">Phone *</label><input id="{fid}-phone" name="phone" type="tel" required autocomplete="tel"></div>
<input type="hidden" name="_subject" value="New NYE in Melbourne listing request">
<input type="hidden" name="_template" value="table"><input type="text" name="_honey" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="fld full"><button class="btn btn-gold" type="submit">Send my listing request {ARROW}</button>
<p class="form-status" aria-live="polite"></p></div>
</form>"""


def preload(key):
    f = PHOTOS[key]["file"]
    return (f'<link rel="preload" as="image" href="/img/{f}-1920.webp" '
            f'imagesrcset="/img/{f}-960.webp 960w, /img/{f}-1920.webp 1920w" imagesizes="100vw">')


def page_home():
    prio = [e for e in EVENTS if e.get("priority")]
    featured = [e for e in EVENTS if e.get("featured") and not e.get("priority")]
    rest = [e for e in EVENTS if not e.get("featured") and not e.get("priority")]
    ordered = prio + featured + rest
    n = len(EVENTS)
    h1 = words("NYE in Melbourne", start=0) + " " + words(str(Y), accent={str(Y)}, start=3)
    body = f"""
{hero("skyline", h1, f"Plan New Year's Eve {Y} in Melbourne: dinners, cruises, parties and vantage points for Melbourne New Year's Eve. Every NYE {PY} event is now a past event, and {Y} events are added as they are announced.",
      f'<a class="btn btn-gold" href="#directory">See the NYE {PY} events {ARROW}</a><a class="btn btn-ghost" href="/melbourne-fireworks-vantage-points/">Vantage points</a></div>'
      f'<div><button type="button" class="list-pill" data-open-list>{icon("megaphone-simple")}<span>List your event <b>from ${P} + GST</b></span></button>',
      aside=countdown("lg") + deadline(), pos="50% 45%")}
<dialog class="list-modal" id="list-modal" aria-labelledby="hero-list-title">
<button type="button" class="list-close" data-close-list aria-label="Close">&times;</button>
{quick_form("hero-list", "List your NYE event")}
</dialog>
{marquee()}
{area_links()}
{thanks_home()}
{priority_spotlight(prio)}
{featured_rail(featured)}
{bento()}
{directory(ordered, f"Every Melbourne NYE {PY} event", "Filter by type, area or budget. Every listing shows the published price, what was included and the fireworks view.")}
{night_story("The night, hour by hour", "Scroll through 31 December. Timings follow the 2025 event and are confirmed by the City of Melbourne closer to the night.")}
{vantage_teaser()}
{list_band()}
{faq_block(FAQ, "Questions, answered", "The things people ask most before the big night.")}
"""
    return layout(
        "/",
        f"NYE in Melbourne {Y}: New Year's Eve Fireworks, Events & Dinners",
        f"NYE in Melbourne {Y}: the live countdown, 9:30pm and midnight fireworks times, the best vantage points plus New Year's Eve dinners, Yarra cruises and parties.",
        body,
        head_extra=preload("skyline"),
        schema=[item_list(ordered, f"Melbourne New Year's Eve {PY} past events"), faq_schema(FAQ),
                {"@context": "https://schema.org", "@type": "Organization", "name": CONFIG["site_name"], "url": URL + "/",
                 "logo": URL + "/favicon.svg", "email": CONFIG["contact_email"]}],
    )


CATEGORY_PAGES = [
    {
        "path": "/new-years-eve-dinner-melbourne/", "more": "Want to compare a dinner with a cruise or a party? Our {link} puts every option side by side.", "anchor": 1, "photo": "yarra", "pos": "50% 40%",
        "filter": lambda e: "dining" in e["categories"] or "fine-dining" in e["categories"],
        "title": f"New Year's Eve Dinner Melbourne {Y}: Restaurants with Fireworks Views",
        "h1": ("New Year's Eve dinners in Melbourne", None),
        "short": "Riverside tables on Southbank and South Wharf, skyline views, fine dining and early family sittings.",
        "desc": f"The best New Year's Eve dinners in Melbourne {Y}: riverside restaurants on Southbank and South Wharf with fireworks views, family sittings, fine dining and set menus. See who was on for NYE {PY} and plan ahead for {Y}.",
        "intro": "A riverside table is the most comfortable way to see in the new year: no crowds to fight, and a long dinner while you wait for midnight. Early sittings are cheaper and often family-friendly, while late sittings take you through to the midnight fireworks.",
        "tips": ["Book early. Riverside tables on Southbank and South Wharf go first.", "Early sittings are the best-value option and many welcome kids.", "Ask whether your table has a view of the fireworks or only the venue does.", "Allow extra travel time: streets and Yarra bridges close during the evening."],
    },
    {
        "path": "/new-years-eve-cruises-melbourne/", "more": "Not sold on the water? Browse {link}, from riverside dinners to free vantage points.", "anchor": 2, "photo": "skyline", "pos": "50% 45%",
        "filter": lambda e: "cruise" in e["categories"],
        "title": f"New Year's Eve Cruises Melbourne {Y}: Yarra River & Docklands Fireworks Cruises",
        "h1": ("New Year's Eve cruises in Melbourne", None),
        "short": "Yarra River dinner cruises, party boats, a family twilight cruise and Docklands boats out to the bay.",
        "desc": f"Compare New Year's Eve cruises in Melbourne for {Y}: Yarra River dinner cruises, party cruises, a family twilight cruise for the 9:30pm fireworks and Docklands boats to the bay.",
        "intro": "Being on the water means a front-row seat without the crowds on the banks. Yarra River cruises board at Southbank Promenade or Federation Wharf, while Docklands boats can head out towards Williamstown and the bay. Most are timed for the midnight fireworks, and one family cruise lines up with the 9:30pm show.",
        "tips": ["Check the boarding point and check-in time: boats leave on time.", "Plan your trip home, as bridges and streets near the river close.", "Most party and midnight cruises are 18+. Check before booking for families.", "Dinner cruises sell out early, so book well ahead."],
    },
    {
        "path": "/new-years-eve-parties-melbourne/", "more": "Looking for something calmer? The {link} also covers dinners, cruises and family picks.", "anchor": 3, "photo": "gold", "pos": "50% 40%",
        "filter": lambda e: "party" in e["categories"] or "rooftop" in e["categories"],
        "title": f"Melbourne NYE Parties {Y}: Best New Year's Eve Parties & Rooftop Bars",
        "h1": ("The best New Year's Eve parties in Melbourne", None),
        "short": "Rooftop bars, riverside parties, the Skydeck and New Year's at the Bowl, with prices and tickets.",
        "desc": f"Melbourne's best New Year's Eve parties for {Y}: rooftop bars, riverside all-inclusive parties, the Skydeck and New Year's at the Bowl. See who was on for NYE {PY} and plan ahead for {Y}.",
        "intro": "From rooftops in the CBD to bars on the Yarra and a full festival at the Sidney Myer Music Bowl, these are the best NYE parties in Melbourne. Because the midnight fireworks launch from rooftops all over the city, a high terrace or a riverside bar can give you a great view.",
        "tips": ["Many parties release tickets in tiers, so early bird is cheapest.", "Check whether drinks are all-inclusive or pay as you go.", "Most parties are 18+ with ID checks.", "Look for venues that promise fireworks views if the view matters to you."],
    },
    {
        "path": "/family-new-years-eve-melbourne/", "more": "For grown-up plans after the kids are asleep, see all the {link} in one place.", "anchor": 4, "photo": "skyline", "pos": "30% 50%",
        "filter": lambda e: "family" in e["categories"] or "vantage" in e["categories"],
        "title": f"Family New Year's Eve Melbourne {Y}: Kid-Friendly NYE & 9:30pm Fireworks",
        "h1": ("Family-friendly New Year's Eve in Melbourne", None),
        "short": "The 9:30pm family fireworks, free alcohol-free Celebration Zones, Footscray Park and early dinners.",
        "desc": f"Kid-friendly ways to celebrate New Year's Eve {Y} in Melbourne: the 9:30pm family fireworks, free Celebration Zones, Footscray Park, family cruises and early dinner sittings.",
        "intro": "The 9:30pm fireworks are designed for kids, so you can see a full show and be home before midnight. The free Celebration Zones are alcohol-free with entertainment, food trucks and accessible toilets, which makes a big difference with little ones.",
        "tips": ["Aim for the 9:30pm fireworks with younger kids.", "The Celebration Zones are alcohol-free and family-focused.", "Pack hats, sunscreen, water, a picnic rug and ear protection for little ones.", "Agree on a meeting point in case anyone gets separated."],
    },
]


HOME_ANCHORS = ["NYE in Melbourne", "NYE in Melbourne guide", "every NYE in Melbourne event", "full NYE in Melbourne directory", "NYE in Melbourne events"]


def home_link(i):
    return f'<a href="/">{HOME_ANCHORS[i % len(HOME_ANCHORS)]}</a>'


def lede(intro, tips, side_title, more=""):
    t = "".join(f'<li class="reveal" style="--i:{i}">{icon("check")}<span>{x}</span></li>' for i, x in enumerate(tips))
    return f"""<section class="sec sec--tight"><div class="wrap lede">
<div><p class="lede-text reveal">{intro}</p>{f'<p class="lede-more reveal" style="--i:1">{more}</p>' if more else ''}</div>
<div class="lede-tips"><h2 class="reveal">{side_title}</h2><ul class="ticks">{t}</ul></div>
</div></section>"""


def price_key(e):
    return e["price_from"] if e.get("price_from") is not None else 1e9


def page_category(c):
    events = [e for e in EVENTS if c["filter"](e)]
    events.sort(key=lambda e: (not e.get("priority"), not e.get("featured"), price_key(e)))
    h1 = words(c["h1"][0]) + " " + words(str(Y), accent={str(Y)}, start=len(c["h1"][0].split()))
    body = f"""
{hero(c["photo"], h1, c["short"], f'<a class="btn btn-gold" href="#directory">See the NYE {PY} events {ARROW}</a><a class="btn btn-ghost" href="/list-your-event/">List your event</a>',
      aside=countdown("md") + deadline(), kind="page", pos=c["pos"], crumbs=crumb_html(("Home", "/"), (c["h1"][0], c["path"])))}
{lede(c["intro"], c["tips"], "Booking tips", c["more"].format(link=home_link(c["anchor"])))}
{directory(events, f"{len(events)} events from NYE {PY}", f"Prices are per person, as published for NYE {PY}.")}
{list_band()}"""
    return layout(
        c["path"], c["title"] + " | NYE in Melbourne", c["desc"], body,
        head_extra=preload(c["photo"]),
        schema=[item_list(events, f"{c['h1'][0]}: NYE {PY} past events"), breadcrumbs(("Home", "/"), (c["h1"][0], c["path"]))],
    )


def page_event(e):
    path = f"/events/{e['slug']}/"
    past = is_past(e)
    EY = PY if past else Y
    venue = e["venue"].split(",")[0]
    e = {**e, "price_text": tidy(e["price_text"]), "time": tidy(e["time"]), "fireworks": tidy(e["fireworks"]) or "Not stated"} if past else e
    inc = "".join(f'<li class="reveal" style="--i:{i}">{icon("check")}<span>{escape(x)}</span></li>' for i, x in enumerate(e["includes"]))
    cats = ", ".join(CATEGORY_LABELS.get(c, c) for c in e["categories"])
    related = [x for x in EVENTS if x["slug"] != e["slug"] and (x["area"] == e["area"] or set(x["categories"]) & set(e["categories"]))][:3]
    photo = next((CAT_PHOTO[c] for c in e["categories"] if c in CAT_PHOTO), "skyline")
    offer = {"@type": "Offer", "url": e["url"], "priceCurrency": "AUD", "availability": "https://schema.org/InStock",
             "validFrom": f"{EY}-01-01"}
    if e["price_from"] is not None:
        offer["price"] = e["price_from"]
    schema = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": f"{e['name']}: New Year's Eve {EY}",
        "description": e["blurb"] + " Includes: " + "; ".join(e["includes"]) + ".",
        "startDate": f"{EY}-12-31",
        "endDate": f"{EY + 1}-01-01",
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "image": [f"{URL}/img/{PHOTOS[photo]['file']}-1920.webp", f"{URL}/og.jpg"],
        "location": {
            "@type": "Place", "name": e["venue"],
            "address": {"@type": "PostalAddress", "addressLocality": e["suburb"], "addressRegion": "VIC", "addressCountry": "AU"},
        },
        "organizer": {"@type": "Organization", "name": e["venue"].split(",")[0], "url": e["url"]},
        "offers": offer,
    }
    if past:
        del schema["offers"]   # finished, so nothing is on sale
    price_big = "Free" if e["price_from"] == 0 else money(e["price_from"]) if e["price_from"] else "TBA"
    body = f"""
{hero(photo, words(e['name']), escape(e['blurb']),
      (f'<a class="btn btn-gold" href="/">Plan NYE {Y} {ARROW}</a><a class="btn btn-ghost" href="/nye-{PY}/">All NYE {PY} events</a>' if past else
       f'<a class="btn btn-gold" href="{e["url"]}" target="_blank" rel="noopener sponsored">Book with the venue {icon("arrow-up-right")}</a><a class="btn btn-ghost" href="/#directory">All events</a>'),
      kind="page", crumbs=crumb_html(("Home", "/"), ("Events", "/#directory"), (e["name"], path)))}
{thanks_event(e) if past else ""}
<section class="sec sec--tight"><div class="wrap event-layout">
<div class="event-main">
<h2 class="reveal">{"What was included" if past else "What's included"}</h2>
<ul class="ticks ticks--lg">{inc}</ul>
<div class="prose reveal">
<h2>About {escape(e['name'])}</h2>
<p>{escape(e['name'])} {'was' if past else 'is'} at {escape(e['venue'])} in {escape(e['suburb'])} ({escape(e['area'])}). {"It was" if past else "It's"} one of the {escape(cats.lower())} options for New Year's Eve {EY} in Melbourne. Fireworks: <b>{escape(e['fireworks'])}</b>. Age: <b>{escape(e['age'])}</b>.</p>
{"" if past else f"""<p>Still deciding? Compare it with {home_link([x["slug"] for x in EVENTS].index(e["slug"]))} or browse <a href="/melbourne-fireworks-vantage-points/">fireworks vantage points around Melbourne</a>. For the night itself, check the <a href="/plan-your-night/">fireworks timeline and transport tips</a>.</p>"""}
{f'<p>Planning ahead? See <a href="{area_path(e["area"])}">New Year&#39;s Eve {Y} {escape(area_in(e["area"]))}</a>.</p>' if e["area"] in AREA_PAGES else ""}
{past_notice(e) if past else f"""<p class="notice">Details are based on the venue's published NYE information and can change. Confirm the price, times and inclusions with {escape(venue_short(e))} before booking. Are you the venue? <a href="/list-your-event/">Claim and upgrade this listing</a>.</p>"""}
</div></div>
<aside class="side reveal" style="--i:2">
<div class="side-price"><b>{price_big}</b><span>{escape(e['price_text'])}{f' (NYE {PY} price, event finished)' if past else ''}</span></div>
<dl><dt>Date</dt><dd>{nye_day(EY)} 31 December {EY}</dd><dt>Time</dt><dd>{escape(e['time'])}</dd>
<dt>Where</dt><dd>{escape(e['venue'])}</dd><dt>Fireworks</dt><dd>{escape(e['fireworks'])}</dd><dt>Age</dt><dd>{escape(e['age'])}</dd></dl>
{f'<a class="btn btn-ghost btn-block" href="{e["url"]}" target="_blank" rel="noopener sponsored nofollow">Venue or event website {icon("arrow-up-right")}</a>' if past else f'<a class="btn btn-gold btn-block" href="{e["url"]}" target="_blank" rel="noopener sponsored">Book with the venue {icon("arrow-up-right")}</a>'}
{countdown("sm", f"until New Year's Eve {Y}")}
</aside>
</div></section>
<section class="sec"><div class="wrap"><div class="sec-head"><h2 class="reveal">{f"More from NYE {PY}" if past else "You might also like"}</h2></div>
<div class="ev-grid">{''.join(card(x, i) for i, x in enumerate(related))}</div></div></section>
{list_band()}"""
    return layout(
        path,
        event_heading(e) + (" (Past Event)" if past else "")
        + f", {e['suburb']} | NYE in Melbourne",
        (f"Past event: {e['name']} was part of New Year's Eve {PY} in {e['suburb']}. See what was on and the NYE {PY} price, then plan New Year's Eve {Y} {IN_CITY}." if past else
        f"{e['name']} New Year's Eve {EY} in {e['suburb']}: {e['price_text']}. {e['blurb']}"[:300]),
        body, og_type="article", active="/#directory",
        schema=[schema, breadcrumbs(("Home", "/"), ("NYE events", "/#directory"), (e["name"], path))],
    )


def page_vantage():
    vp = [e for e in EVENTS if "vantage" in e["categories"]]
    faq = FAQ[1:3] + FAQ[5:6] + FAQ[7:8]
    points = [{"n": n, "a": a, "v": v, "t": PILL[t][0], "k": PILL[t][1], "note": note, "lat": lat, "lng": lng}
              for n, a, v, t, note, lat, lng in VANTAGE]
    rows = "".join(
        f'<li><button class="vp" data-vp="{i}"><span class="vp-top"><b>{escape(n)}</b>{pill(t)}</span><span class="vp-meta">{escape(a)}. {escape(v)}.</span><span class="vp-note">{escape(note)}</span></button></li>'
        for i, (n, a, v, t, note, *_) in enumerate(VANTAGE)
    )
    body = f"""
{hero("skyline", words("Melbourne fireworks vantage points") + " " + words(str(Y), accent={str(Y)}, start=4),
      "Free Celebration Zones, riverside spots in the city, and hills, parks and beaches with skyline views, mapped.",
      f'<a class="btn btn-gold" href="#map">Open the map {ARROW}</a><a class="btn btn-ghost" href="#ticketed">Free zones</a>',
      aside=countdown("md") + deadline(), kind="page", pos="40% 50%",
      crumbs=crumb_html(("Home", "/"), ("Vantage points", "/melbourne-fireworks-vantage-points/")))}
<section class="sec" id="map"><div class="wrap">
<div class="sec-head split"><h2 class="reveal">The city, mapped</h2><p class="reveal" style="--i:1">Pick a spot to fly to it. Celebration Zones and closures are set by the City of Melbourne each year, and other councils set their own rules. The {Y} zones are announced closer to the night, so check official updates before you go.</p></div>
<div class="map-wrap reveal"><div id="vmap" class="vmap" role="region" aria-label="Map of Melbourne fireworks vantage points"></div>
<ol class="vps">{rows}</ol></div>
<script type="application/json" id="vp-data">{j(points)}</script>
</div></section>
{directory(vp, "Free zones and guaranteed spots", "The official Celebration Zones need no booking. For a guaranteed view from above, the Skydeck sells tickets for a party on level 88.", show_filters=False, anchor="ticketed")}
<section class="sec sec--tight"><div class="wrap lede">
<div class="prose reveal">
<h2>How to choose a vantage point</h2>
<p><b>For entertainment and facilities</b>, pick one of the official Celebration Zones. In 2025 they were Docklands, Kings Domain, Treasury Gardens and Flagstaff Gardens, with DJs, food trucks and accessible toilets from 6pm.</p>
<p><b>To be on the river</b>, try Federation Square, Birrarung Marr or the Southbank Promenade. These are the busiest spots in the city, and bridges and streets around them close to pedestrians as the night goes on.</p>
<p><b>For space and a quieter night</b>, head out of the CBD. The midnight fireworks launch from rooftops across the skyline, so Ruckers Hill in Northcote, Edinburgh Gardens, St Kilda foreshore and Williamstown all give a wide view of the city.</p>
<p><b>With kids</b>, make the 9:30pm fireworks your main event. The Celebration Zones and Footscray Park are alcohol-free and family-focused.</p>
<p><b>Rather have a table or a deck?</b> Our <a href="/">NYE in Melbourne guide</a> lists every riverside dinner, cruise and rooftop party with a fireworks view.</p></div>
<div class="lede-tips"><h2 class="reveal">What to bring</h2><ul class="ticks">
<li>{icon("check")}<span>Picnic rug and low chair</span></li><li>{icon("check")}<span>Water, snacks, a hat and sunscreen</span></li>
<li>{icon("check")}<span>An umbrella or light jacket: the event goes ahead rain or shine</span></li><li>{icon("check")}<span>Charged phone and a power bank</span></li><li>{icon("check")}<span>No alcohol at the official event, and no glass on the St Kilda foreshore</span></li></ul></div>
</div></section>
{faq_block(faq, "Vantage point questions", "Zones, hills or the river: what to know before you pick a spot.")}
{list_band()}"""
    head = ('<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin="">'
            '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin="" defer></script>')
    return layout(
        "/melbourne-fireworks-vantage-points/",
        f"Melbourne Fireworks New Year's Eve {Y}: Best Free Vantage Points | NYE in Melbourne",
        f"The best places to watch the Melbourne New Year's Eve fireworks in {Y}: a map of the free Celebration Zones, riverside spots, Ruckers Hill, St Kilda and Williamstown, plus alcohol rules and when to arrive.",
        body, head_extra=head, schema=[faq_schema(faq), item_list(vp, "Melbourne NYE vantage points"),
                                       breadcrumbs(("Home", "/"), ("Vantage points", "/melbourne-fireworks-vantage-points/"))],
    )


def page_plan():
    faq = [FAQ[0], FAQ[6], FAQ[7], FAQ[8]]
    body = f"""
{hero("yarra", words("Plan your Melbourne NYE") + " " + words(str(Y), accent={str(Y)}, start=4),
      "Fireworks times, the night's run sheet, free public transport, road and bridge closures, and what to bring.",
      f'<a class="btn btn-gold" href="#night">See the timeline {ARROW}</a><a class="btn btn-ghost" href="#transport">Transport</a>',
      aside=countdown("md") + deadline(), kind="page", crumbs=crumb_html(("Home", "/"), ("Plan your night", "/plan-your-night/")))}
{night_story("Fireworks times and the night's schedule", f"Based on the 2025 event. The City of Melbourne publishes the final {Y} program at nye.melbourne.vic.gov.au closer to the night.")}
<section class="sec sec--tight" id="transport"><div class="wrap prose prose--wide reveal">
<p>Once you know how you're getting there, pick where you're going from <a href="/">every NYE in Melbourne event</a> in our directory.</p>
<h2>Getting there: free public transport</h2>
<p>Public transport is the best way in and out of the city on New Year's Eve. In 2025, all Victorian public transport was free from 6pm on 31 December until 6am on 1 January, so you didn't need to touch on with a myki. Hundreds of extra trains, trams and buses ran through the night, with trains every 10 to 20 minutes in the evening and after midnight.</p>
<ul><li>Plan your trip on <a href="https://www.ptv.vic.gov.au" rel="noopener" target="_blank">ptv.vic.gov.au</a> and check the special NYE timetable.</li>
<li>In 2025, Flinders Street and Southern Cross stations stayed open all night, and Parliament, Flagstaff and Melbourne Central were open until 3am. The new Metro Tunnel stations closed from 7pm.</li>
<li>Many CBD tram stops close from mid-afternoon. Allow extra time and have a back-up station in mind.</li>
<li>After midnight, expect queues. Wait for the first wave to clear before heading for the station.</li></ul>
<h2 id="roads">Road and bridge closures</h2>
<p>In 2025, CBD road closures began around 4pm, with restricted access to the Docklands Victoria Harbour Promenade. From 7pm the Northbank and Southbank pedestrian bridges and Sandridge Bridge closed, and from 10:30pm Swanston Street between Hamer Hall and Collins Street (including Princes Bridge) and Flinders Street between Elizabeth and Russell Streets closed to pedestrians. Taxis and rideshare are hard to find near the city, so if you have to drive, park well outside the CBD and finish by public transport.</p>
<h2 id="alcohol">Alcohol rules</h2>
<p>The City of Melbourne's New Year's Eve is an alcohol-free event and fines apply, including in every Celebration Zone. Other councils set their own rules: Footscray Park's event is alcohol-free, Hobsons Bay has alcohol-free zones in Williamstown, and glass is banned on the St Kilda foreshore. For a drink with a view, book a licensed venue, party or <a href="/new-years-eve-cruises-melbourne/">NYE cruise</a>.</p>
<h2 id="accessibility">Accessibility</h2>
<p>In 2025 all Celebration Zones were accessible and had accessible toilets, though the grassy, sloping ground at Flagstaff Gardens, Treasury Gardens and Kings Domain can be harder to get around. Registered service animals are allowed (fireworks noise can affect them), and staff are trained to help people wearing the Hidden Disabilities Sunflower. Many venues in our directory have step-free access. Contact the venue to confirm.</p>
<h2>Safety and wellbeing</h2>
<ul><li>Drink plenty of water. It can be a hot day and a long night.</li><li>Agree on a meeting point with your group.</li><li>Expect a large police presence. In 2025 the CBD and St Kilda foreshore were designated search areas.</li><li>Follow police and staff directions, and look after your mates.</li></ul>
</div></section>
{faq_block(faq, "Planning questions", "Times, transport and the rules on the night.")}
{list_band()}"""
    return layout(
        "/plan-your-night/",
        f"Melbourne NYE {Y} Fireworks Times, Free Transport & Road Closures | NYE in Melbourne",
        f"Melbourne New Year's Eve {Y} planning guide: 9:30pm and midnight fireworks times, the schedule for the night, free public transport, road and bridge closures, alcohol rules and accessibility.",
        body, schema=[faq_schema(faq), breadcrumbs(("Home", "/"), ("Plan your night", "/plan-your-night/"))],
    )


def season_section():
    # Relative interest only: the bars show the typical seasonal shape, not search volumes.
    months = [
        ("October", "Building", "Planning begins", "Big parties, cruises and rooftops release tickets, and Melbourne starts searching \"NYE in Melbourne\". Early birds lock in plans and groups start comparing options.", "List now and you're live for the whole season."),
        ("November", "Rising", "Comparing and booking", "Searchers compare prices, inclusions and fireworks views side by side. Premium tables, cruises and party tickets get booked.", "Your price, inclusions and Book button win the comparison."),
        ("December", "Peak", "Peak searches, last-minute rush", "Search interest hits its peak in the final weeks. People chase the last tables, final release tiers and late tickets right up to 31 December.", "Sell your remaining tickets while demand is at its highest."),
    ]
    cols = "".join(
        f"""<div class="mo mo-{i} reveal" style="--i:{i}"><div class="mo-bar" aria-hidden="true"><span></span></div>
<p class="mo-num"><b>{n}</b> search interest</p><h3><span>{m}</span>{t}</h3><p>{d}</p><p class="mo-win">{icon("arrow-right")} {w}</p></div>""" for i, (m, n, t, d, w) in enumerate(months)
    )
    return f"""<section class="sec" id="season"><div class="wrap">
<div class="sec-head split"><h2 class="reveal">Melbourne books New Year's Eve in three months</h2>
<p class="reveal" style="--i:1">Every year, searches like "NYE in Melbourne", "Melbourne New Year's Eve" and "New Year's Eve dinner Melbourne" climb from October and peak in the final weeks of December. That's when people choose a venue and buy tickets, mostly on their phones.</p></div>
<div class="months">{cols}</div>
<p class="fineprint reveal">Bars show the typical seasonal pattern of relative search interest for Melbourne New Year's Eve, not exact search volumes.</p>
</div></section>"""


def page_list():
    has_pay = "YOUR_" not in CONFIG["payment_link"]
    faq = [
        ("What do I get for $" + str(P) + " + GST?", "A dedicated event page built for search, with Google Event structured data. You also get a listing in our main directory and the matching category pages (dinners, cruises, parties, family), a direct link to your own booking page, and edits until 31 December."),
        ("What is the Top 6 package?", "For $" + T6 + " + GST your event takes one of only six featured spots at the top of the home page and the directory, with a Featured badge, top placement on its category pages and everything in the standard listing. Spots are first come, first served."),
        ("Why should I list now rather than in December?", "Search interest in Melbourne New Year's Eve builds from October and peaks in the final weeks of December. Listing early means your page is live and indexed by Google for the whole season, not just the last-minute rush. New pages can take days or weeks to rank, so the earlier you're in, the more of the season you capture. It's the same $" + str(P) + " + GST whenever you list."),
        ("Do you take commission on bookings?", "No. Guests book directly with you through your own link, and you keep 100% of every ticket."),
        ("How long does my listing stay live?", f"Your listing stays live until New Year's Day {NY}, then rolls into our archive. Previous listers get first right to renew for next year."),
        ("How fast will my listing go live?", "Usually within one business day of payment. We'll email you the link."),
        ("Can I update prices or details?", "Yes. Email us any changes (sold-out tiers, price releases, new acts) and we'll update your page."),
    ]
    why = [
        ("target", "High-intent visitors", "People only visit a NYE guide when they're about to book."),
        ("magnifying-glass", "Our name is the search", '<a href="/">NYE in Melbourne</a> is built around the exact phrases people type into Google.'),
        ("file-text", "Your own SEO page", "A dedicated page with Google Event schema, eligible for event rich results."),
        ("squares-four", "Listed where people browse", "The main directory plus every matching category page."),
        ("hand-coins", "Zero commission", "Guests click straight through to your booking page."),
        ("pencil-simple", "Updates until NYE", "Change prices, add tiers or mark sold-out tiers any time."),
    ]
    why_html = "".join(
        f'<li class="reveal" style="--i:{i}">{icon(ic)}<div><b>{t}</b><span>{d}</span></div></li>' for i, (ic, t, d) in enumerate(why)
    )
    h1 = words("List your New Year's Eve event")
    body = f"""
{hero("gold", h1, "October to December is when Melbourne searches for its New Year's Eve plans. Be the event they find.",
      f'<a class="btn btn-gold" href="#form">List your event {ARROW}</a><a class="btn btn-ghost" href="#season">See the season</a></div><div class="hero-cd">' + countdown("md", "left to sell this season") + deadline(),
      aside=quick_form("form", "Choose your package", prices=True), kind="page hero--form", pos="50% 40%",
      crumbs=crumb_html(("Home", "/"), ("List your event", "/list-your-event/")))}
{season_section()}
<section class="sec"><div class="wrap offer">
<div class="offer-why"><h2 class="reveal">Why venues list here</h2><ul class="why">{why_html}</ul>
<p class="payoff reveal">At typical riverside NYE prices of $150 to $350 a head, a handful of bookings covers your ${P} + GST listing. Everything after that is yours.</p></div>
<div class="tickets">
<div class="ticket reveal" style="--i:2">
<div class="ticket-main">
<p class="ticket-kicker">Admit one listing, NYE {Y}</p>
<div class="ticket-amt"><sup>$</sup>{P}</div>
<p class="ticket-sub">AUD + GST. One-off. No commission.</p>
<ul class="ticks">
<li>{icon("check")}<span>Dedicated event page with Google Event schema</span></li>
<li>{icon("check")}<span>Directory and category page placement</span></li>
<li>{icon("check")}<span>Book button straight to your site</span></li>
<li>{icon("check")}<span>Unlimited edits until 31 December</span></li>
<li>{icon("check")}<span>Live within one business day</span></li>
</ul></div>
<div class="ticket-stub"><span>Valid to 31 December {Y}</span><a class="btn btn-gold btn-block" href="#form">List your event {ARROW}</a></div>
</div>
<div class="ticket ticket-top6 reveal" style="--i:3">
<div class="ticket-main">
<p class="ticket-kicker">Top 6 featured, only 6 spots</p>
<div class="ticket-amt"><sup>$</sup>{T6}</div>
<p class="ticket-sub">AUD + GST. One-off. No commission.</p>
<ul class="ticks">
<li>{icon("check")}<span>One of 6 featured spots at the top of the home page</span></li>
<li>{icon("check")}<span>Top of the directory and your category pages</span></li>
<li>{icon("check")}<span>Featured badge on your listing</span></li>
<li>{icon("check")}<span>Everything in the standard listing</span></li>
</ul></div>
<div class="ticket-stub"><span>First come, first served</span><a class="btn btn-gold btn-block" href="#form">Get a Top 6 spot {ARROW}</a></div>
</div>
</div>
</div></section>
{faq_block(faq, "Listing questions", "Everything venues ask before they list.")}"""
    service = {
        "@context": "https://schema.org", "@type": "Service", "name": f"NYE {Y} event listing",
        "provider": {"@type": "Organization", "name": CONFIG["site_name"], "url": URL + "/"},
        "areaServed": "Melbourne, VIC",
        "offers": [{"@type": "Offer", "name": "Standard listing", "price": P, "priceCurrency": "AUD", "url": URL + "/list-your-event/", "priceSpecification": {"@type": "PriceSpecification", "price": P, "priceCurrency": "AUD", "valueAddedTaxIncluded": False}},
                   {"@type": "Offer", "name": "Top 6 featured", "price": CONFIG["top6_price"], "priceCurrency": "AUD", "url": URL + "/list-your-event/", "priceSpecification": {"@type": "PriceSpecification", "price": CONFIG["top6_price"], "priceCurrency": "AUD", "valueAddedTaxIncluded": False}}],
    }
    return layout(
        "/list-your-event/",
        f"List Your New Year's Eve Event in Melbourne, ${P} + GST | NYE in Melbourne",
        f"Promote your Melbourne New Year's Eve {Y} party, dinner or cruise. ${P} + GST flat fee or ${T6} + GST for a Top 6 spot, no commission: a dedicated SEO event page, directory placement and a direct booking link.",
        body, schema=[service, faq_schema(faq), breadcrumbs(("Home", "/"), ("List your event", "/list-your-event/"))],
    )


def page_about():
    body = f"""
{hero("yarra", words("About NYE in Melbourne"), "An independent guide to Melbourne's biggest night of the year, built for people planning it.",
      f'<a class="btn btn-gold" href="/">See the NYE {PY} events {ARROW}</a><a class="btn btn-ghost" href="/list-your-event/">List your event</a>',
      kind="page", crumbs=crumb_html(("Home", "/"), ("About", "/about/")))}
<section class="sec sec--tight"><div class="wrap lede">
<div class="prose reveal">
<h2>What we do</h2>
<p>NYE in Melbourne brings every way to see in the new year in Melbourne into one place. That means riverside dinners, Yarra River and Docklands cruises, rooftop parties, family picks and the free Celebration Zones, each with its price, what's included and which fireworks you'll see.</p>
<p>Start with the <a href="/">NYE in Melbourne</a> directory, then filter by area, budget or type. Every listing links straight to the venue to book. We don't take commission, so the price you see is the venue's price.</p>
<h2>Independent, not official</h2>
<p>We're an independent guide. The fireworks and Celebration Zones are run by the City of Melbourne, which publishes the final program closer to the night. We follow its announcements and update our <a href="/plan-your-night/">planning guide</a> and <a href="/melbourne-fireworks-vantage-points/">vantage points map</a> as details are confirmed.</p>
<h2>For venues</h2>
<p>If you run a New Year's Eve event in Melbourne, you can <a href="/list-your-event/">list it for ${P} + GST</a>. You get your own event page, a place in the directory and a direct booking link, with no commission.</p>
</div>
<div class="lede-tips"><h2 class="reveal">Get in touch</h2><ul class="ticks">
<li>{icon("envelope-simple")}<span><a href="mailto:{CONFIG['contact_email']}">{CONFIG['contact_email']}</a></span></li>
<li>{icon("whatsapp-logo")}<span><a href="https://wa.me/61488898835" target="_blank" rel="noopener">WhatsApp +61 488 898 835</a></span></li>
<li>{icon("clock")}<span>We reply within one business day</span></li></ul></div>
</div></section>
{list_band()}"""
    return layout(
        "/about/",
        "About NYE in Melbourne: Independent Melbourne New Year's Eve Guide",
        f"About NYE in Melbourne, the independent guide to Melbourne New Year's Eve {Y}: how we list dinners, cruises, parties and vantage points, and how venues can list their event.",
        body, schema=[breadcrumbs(("Home", "/"), ("About", "/about/")),
                      {"@context": "https://schema.org", "@type": "AboutPage", "name": "About NYE in Melbourne", "url": URL + "/about/"}],
    )


def page_404():
    body = hero("gold", words("This page fizzled out"), "The page you're after isn't here, but the fireworks still are.",
                f'<a class="btn btn-gold" href="/">Back to all events {ARROW}</a>', aside=countdown("md") + deadline(), kind="page")
    return layout("/404.html", "Page not found | NYE in Melbourne", "Page not found.", body).replace(
        'content="index,follow', 'content="noindex,follow')


FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#0b0e15"/><g stroke="#e3ac4c" stroke-linecap="round" stroke-width="3.5"><path d="M32 30V10"/><path d="M33.5 30.5 47 17"/><path d="M34 32h20"/><path d="M33.5 33.5 47 47"/><path d="M32 34v20"/><path d="M30.5 33.5 17 47"/><path d="M30 32H10"/><path d="M30.5 30.5 17 17"/></g><circle cx="32" cy="32" r="3.5" fill="#f2ead9"/></svg>"""

OG_HTML = f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700..800&family=Geist:wght@500&display=swap" rel="stylesheet">
<style>body{{margin:0;width:1200px;height:630px;background:#080a10;color:#f2ead9;font-family:Geist,sans-serif;position:relative;overflow:hidden}}
img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:65% 45%}}
.s{{position:absolute;inset:0;background:linear-gradient(90deg,rgba(8,10,16,.94) 0%,rgba(8,10,16,.75) 45%,rgba(8,10,16,.1) 100%)}}
.t{{position:absolute;left:72px;top:96px;width:660px}}h1{{font-family:'Bricolage Grotesque',sans-serif;font-size:88px;line-height:.95;letter-spacing:-.03em;margin:0}}
h1 span{{color:#e3ac4c}}p{{font-size:30px;color:#cfc6b4;margin:28px 0 0;line-height:1.35}}
.b{{position:absolute;left:72px;bottom:72px;font-size:24px;color:#e3ac4c;letter-spacing:.02em}}</style></head><body>
<img src="/img/{PHOTOS['skyline']['file']}-1920.webp" alt=""><div class="s"></div>
<div class="t"><h1>Melbourne New Year's Eve <span>{Y}</span></h1><p>Dinners, cruises, parties and vantage points for Melbourne's biggest night.</p></div>
<div class="b">nyeinmelbourne.com</div>
</body></html>"""


# Photos that are safe to use on any page, in rotation
PHOTO_KEYS = ["yarra", "skyline", "gold"]


def upcoming_block(events):
    if not events:
        return ""
    cards = "".join(card(e, i) for i, e in enumerate(events))
    return f"""<section class="sec" id="nye-{Y}"><div class="wrap">
<div class="sec-head split"><h2 class="reveal">New Year's Eve {Y} events</h2><p class="reveal" style="--i:1">Confirmed for {NYE_DAY} 31 December {Y}.</p></div>
<div class="ev-grid">{cards}</div></div></section>"""


def thanks_event(e):
    return f"""<section class="thanks"><div class="wrap"><div class="thanks-in reveal">
<span class="ev-past">Past event · NYE {PY}</span>
<h2>Thank you, {escape(venue_short(e))}</h2>
<p>Thank you to everyone at {escape(e['name'])} for being part of an amazing NYE {PY} {IN_CITY}. This event has finished. We'll add New Year's Eve {Y} details here if the venue lists its next one.</p>
</div></div></section>"""


def past_notice(e):
    return f"""<p class="notice">This is a past event from New Year's Eve {PY}. Prices, times and inclusions are what was published for that night and are not an offer for {Y}. Are you the venue? <a href="/list-your-event/">Bring this listing back for NYE {Y}</a>.</p>"""


def thanks_home():
    n = sum(1 for e in EVENTS if is_past(e))
    return f"""<section class="thanks thanks--home" id="thank-you"><div class="wrap"><div class="thanks-in reveal">
<h2>Thank you for an amazing NYE {PY}</h2>
<p>To every venue, crew, performer and guest at the {n} events in our NYE {PY} guide: thank you. Those nights have finished and are marked as past events. Next up is New Year's Eve {Y}, on {NYE_DAY} 31 December {Y}.</p>
<div class="thanks-ctas"><a class="btn btn-gold" href="/nye-{PY}/">See every event we're thanking {ARROW}</a><a class="btn btn-ghost" href="/list-your-event/">List your NYE {Y} event</a></div>
</div></div></section>"""


def area_links():
    links = "".join(f'<li><a href="{area_path(a)}"><b>{escape(a)}</b><span>New Year\'s Eve {Y}</span></a></li>' for a in AREA_PAGES)
    return f"""<section class="sec sec--tight" id="areas"><div class="wrap">
<div class="sec-head split"><h2 class="reveal">New Year's Eve {Y} by area</h2><p class="reveal" style="--i:1">Pick where you want to be at midnight and see what each part of {CITY} is like on the night.</p></div>
<ul class="areas reveal">{links}</ul></div></section>"""


def page_area(a):
    ev, intro, cost, faq = area_copy(a)
    photo = PHOTO_KEYS[AREA_PAGES.index(a) % len(PHOTO_KEYS)]
    title = f"New Year's Eve {area_in(a)}"
    label = area_name(a)
    tips = [cost] if cost else []
    tips += [f"Most venues release NYE tickets from around October, so check back then for {Y}.", "Ask whether a fireworks view is guaranteed for your table or ticket.", "Check transport and road closures before you lock in an area."]
    body = f"""
{hero(photo, words(title) + " " + words(str(Y), accent={str(Y)}, start=len(title.split())), f"NYE {Y} events, dinners and parties {escape(area_in(a))}, plus a look back at who made NYE {PY}.",
      f'<a class="btn btn-gold" href="#directory">See the NYE {PY} events {ARROW}</a><a class="btn btn-ghost" href="/list-your-event/">List your event</a>',
      aside=countdown("md") + deadline(), kind="page", crumbs=crumb_html(("Home", "/"), (title, area_path(a))))}
{lede(escape(intro), tips, f"Planning NYE {Y}", f'See <a href="/">{CONFIG["site_name"]} {Y}</a> for the whole city, or read the <a href="/plan-your-night/">fireworks times and transport guide</a>.')}
{directory(area_events(a), f"NYE {PY} {escape(area_in(a))}", "A look back at who was on.")}
{faq_block(faq, f"NYE {escape(area_in(a))}", f"Quick answers for New Year's Eve {Y}.")}
{list_band()}"""
    return layout(area_path(a), f"New Year's Eve {label} {Y}" + (f": NYE Events & Dinners" if len(label) < 26 else f" | {CONFIG['site_name']}"),
                  f"New Year's Eve {Y} {area_in(a)}, {CITY}: what to expect, typical prices, fireworks views and the {len(ev)} venues and events that made NYE {PY}.",
                  body, schema=[faq_schema(faq), item_list(ev, f"Past NYE {PY} events {area_in(a)}"), breadcrumbs(("Home", "/"), (title, area_path(a)))])


def page_thanks():
    groups = ""
    past = [e for e in EVENTS if is_past(e)]
    for a in AREAS:
        rows = "".join(f'<li><a href="/events/{e["slug"]}/">{escape(e["name"])}</a><span>{escape(venue_short(e))}</span></li>' for e in past if e["area"] == a)
        if rows:
            groups += f'<section class="ty-group"><h2>{escape(a)}</h2><ul>{rows}</ul></section>'
    path = f"/nye-{PY}/"
    body = f"""
{hero(PHOTO_KEYS[0], words("Thank you for an amazing NYE") + " " + words(str(PY), accent={str(PY)}, start=6),
      f"Every one of the {len(past)} events in our NYE {PY} guide, with our thanks. These are past events.",
      f'<a class="btn btn-gold" href="/">Plan NYE {Y} {ARROW}</a><a class="btn btn-ghost" href="/list-your-event/">List your {Y} event</a>',
      kind="page", crumbs=crumb_html(("Home", "/"), (f"NYE {PY}", path)))}
<section class="sec sec--tight"><div class="wrap ty">
<p class="lede-text">To the venues, kitchens, bar teams, crews, DJs, performers, security and everyone who came out: thank you. All of the events below ran in our New Year's Eve {PY} guide and have finished.</p>
{groups}</div></section>
{list_band()}"""
    return layout(path, f"NYE {PY} {IN_CITY}: Past Events and Thank You | {CONFIG['site_name']}",
                  f"Thank you to all {len(past)} venues and events in our New Year's Eve {PY} guide {IN_CITY}. A list of past NYE {PY} events, and how to plan for {Y}.",
                  body, schema=[item_list(past, f"Past NYE {PY} events {IN_CITY}"), breadcrumbs(("Home", "/"), (f"NYE {PY}", path))])


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    pages = {"/": page_home(), "/melbourne-fireworks-vantage-points/": page_vantage(),
             "/plan-your-night/": page_plan(), "/list-your-event/": page_list(), "/about/": page_about()}
    for c in CATEGORY_PAGES:
        pages[c["path"]] = page_category(c)
    for a in AREA_PAGES:
        pages[area_path(a)] = page_area(a)
    pages[f"/nye-{PY}/"] = page_thanks()
    for e in EVENTS:
        pages[f"/events/{e['slug']}/"] = page_event(e)
    for path, html in pages.items():
        f = OUT / path.strip("/") / "index.html" if path != "/" else OUT / "index.html"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(html)
    (OUT / "404.html").write_text(page_404())
    shutil.copy(ROOT / "src" / "style.css", OUT / "style.css")
    shutil.copy(ROOT / "src" / "main.js", OUT / "main.js")
    (OUT / "keep").mkdir(exist_ok=True)
    shutil.copy(ROOT / "src" / "keep.html", OUT / "keep" / "index.html")
    shutil.copytree(ROOT / "src" / "img", OUT / "img")
    (OUT / "favicon.svg").write_text(FAVICON)
    (OUT / "og.html").write_text(OG_HTML)
    if (ROOT / "src" / "og.jpg").exists():
        shutil.copy(ROOT / "src" / "og.jpg", OUT / "og.jpg")
    (OUT / ".nojekyll").write_text("")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /og.html\n\nSitemap: {URL}/sitemap.xml\n")
    prio = lambda p: "1.0" if p == "/" else "0.4" if p.startswith("/events/") or p == f"/nye-{PY}/" else "0.8"
    sm = "".join(
        f"<url><loc>{URL}{p}</loc><lastmod>{TODAY}</lastmod><changefreq>weekly</changefreq><priority>{prio(p)}</priority></url>\n"
        for p in pages
    )
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n')
    print(f"Built {len(pages)} pages into {OUT}")


if __name__ == "__main__":
    build()
