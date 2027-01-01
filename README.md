# NYE in Melbourne

An independent guide to Melbourne New Year's Eve: a live countdown, an events directory with filters, fireworks vantage points, a planning guide (times, free PTV, road and bridge closures), and a paid **List your event** page ($450 + GST, or $1,950 + GST for Top 6).

## How it works

- `data/events.json`: every listing (name, venue, suburb, area, categories, price, inclusions, booking URL, `featured`, optional `priority`).
- `src/style.css`: the design system shared with the other NYE city sites (ink base, bone text, one gold accent; Bricolage Grotesque, Geist and Geist Mono; Phosphor icons).
- `src/main.js`: the rolling countdown, the canvas fireworks engine (hero bursts, click to launch, and the scroll-driven "night story"), scroll reveals, directory filters, featured rail, vantage map (Leaflet + OpenStreetMap), the listing form, the listing pop-up and the floating WhatsApp/email contact. Every animation has a `prefers-reduced-motion` fallback.
- `src/img/`: Melbourne New Year's Eve photography from Wikimedia Commons (CC BY 2.0, credited in the site footer). `src/og.jpg` is the social share image (a screenshot of `docs/og.html`).
- `build.py`: generates the full static site into `docs/`.

```bash
python3 build.py                     # rebuild docs/
cd docs && python3 -m http.server    # preview at http://localhost:8000
```

`build.py` generates:

- Home page: hero with countdown and listing pop-up, area marquee, featured rail, category bento, filterable directory, hour-by-hour night story, vantage points and FAQ
- Category landing pages: dinners, cruises, parties and family
- Vantage points page with an interactive map
- About page
- Planning guide: times, free public transport, road and bridge closures, alcohol rules and accessibility
- List-your-event page with the $450 + GST and $1,950 + GST Top 6 offers and a short intake form (email or WhatsApp)
- One SEO page per event, with `Event` schema
- `sitemap.xml`, `robots.txt`, `404.html` and the OG image

## Before going live: edit `CONFIG` in `build.py`

| Key | What to set |
| --- | --- |
| `site_url` | `https://nyeinmelbourne.com` (used for canonical URLs, the sitemap and OG tags) |
| `contact_email` | `aj@metatapdigital.com`: the inbox for listing requests |
| `form_endpoint` | `https://formsubmit.co/ajax/aj@metatapdigital.com`: emails each listing request to that inbox |
| `payment_link` | A Stripe Payment Link for $450 + GST. After the form saves, the buyer is redirected here with their email prefilled |

The first submission triggers a one-time FormSubmit activation email to `aj@metatapdigital.com`. Click the link in it, and every request after that arrives as a formatted email. Until `payment_link` is set, submitters see a thank-you message and you send them an invoice.

## Adding a paid listing

Add an entry to `data/events.json`. Set `"featured": true` if you want it pinned to the top with a badge. Then run `python3 build.py` and deploy.

## Deploying (Vercel)

`vercel.json` tells Vercel to serve the pre-built `docs/` folder. No build step runs, so always run `python3 build.py` and commit `docs/` before pushing.

1. On vercel.com, choose **Add New → Project**, import `adwordsmanagergc-wq/nyeinmelbourne` and click **Deploy**. No settings need changing.
2. Under **Project → Settings → Domains**, add `nyeinmelbourne.com` and `www.nyeinmelbourne.com`, then set the DNS records Vercel shows at your registrar (usually an A record `76.76.21.21` for the apex and a CNAME `cname.vercel-dns.com` for `www`). `vercel.json` already redirects `www` to the apex.
3. Every push to the production branch redeploys the site automatically.

After launch, submit `https://nyeinmelbourne.com/sitemap.xml` in Google Search Console.

To regenerate `og.png`, open `docs/og.html` at 1200×630 and screenshot it.

## Data notes

Listings in `data/events.json` were researched in October 2026. Where a venue had not yet published 2026 details, the `price_text` says which year the price comes from (for example "(2025 prices, 2026 TBC)") or shows TBA. Fireworks times, Celebration Zones, free public transport and closures are based on the City of Melbourne's 2025 event; update `FAQ`, `TIMELINE`, `VANTAGE` and the plan page in `build.py` once the 2026 program is announced at nye.melbourne.vic.gov.au.

## Seasons and past events

The guide pages target `CONFIG["year"]` (2027). Every event without a `season` ran on `CONFIG["past_year"]` (2026) and is shown as a past event: a "Past event" badge, a thank you note, no booking button and no offer in the schema.

To list an event for the coming NYE, add `"season": 2027` to its entry in `data/events.json`, update its price, times and URL, then rebuild. It moves into "New Year's Eve 2027 events", with its Book button and offer schema back on.
