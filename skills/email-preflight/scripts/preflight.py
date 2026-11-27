#!/usr/bin/env python3
"""email-preflight: mechanical QA checks for a marketing email's HTML.

Standard library only. Prints a report grouped by severity, or JSON with --json.

Usage:
  python3 preflight.py email.html [--subject "..."] [--preheader "..."]
                       [--platform generic|klaviyo|mailchimp|moego|hubspot|sfmc|brevo]
                       [--region au|us|eu|uk|ca] [--send-date YYYY-MM-DD]
                       [--check-links] [--json]

Severities:
  blocker  - will break, bounce, clip, or breach anti-spam law if sent as is
  warn     - likely to hurt rendering, deliverability, accessibility or trust
  info     - worth a look; often fine
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import date
from html.parser import HTMLParser

GMAIL_CLIP_BYTES = 102 * 1024

# Personalisation token syntaxes, by platform.
TOKEN_PATTERNS = {
    "liquid": r"\{\{\s*[^{}]+?\s*\}\}",          # Klaviyo, Brevo, HubSpot ({{ contact.firstname }})
    "liquid_tag": r"\{%\s*[^%]+?\s*%\}",
    "mailchimp": r"\*\|[A-Z0-9_:]+\|\*",
    "ampscript": r"%%=?[^%]+?=?%%",               # Salesforce Marketing Cloud
    "single_brace": r"(?<!\{)\{[A-Za-z][A-Za-z0-9_ ]{0,30}\}(?!\})",  # e.g. {Pet}, {FirstName}
    "square": r"\[(?:first_?name|firstname|name|FNAME|email)\]",
}
PLATFORM_TOKENS = {
    "klaviyo": {"liquid", "liquid_tag"},
    "brevo": {"liquid", "liquid_tag"},
    "hubspot": {"liquid", "liquid_tag"},
    "mailchimp": {"mailchimp"},
    "sfmc": {"ampscript"},
    "moego": {"single_brace"},
}
UNSUB_TAGS = [
    r"\{%\s*unsubscribe", r"\{\{\s*unsubscribe", r"unsubscribe_link", r"\*\|UNSUB\|\*",
    r"%%unsub_center_url%%", r"%%=RedirectTo\(@?unsub", r"\{\{\s*unsubscribe_link",
    r"\[unsubscribe\]", r"\{\{\s*mirror\s*\}\}",
]
PLATFORM_UNSUB = {  # (regex the tag must match, human-readable expected form)
    "klaviyo": (r"^\{%\s*(unsubscribe|unsubscribe_url|unsubscribe_link|manage_preferences)", "{% unsubscribe %} or {% unsubscribe_url %}"),
    "mailchimp": (r"^\*\|UNSUB\|\*$", "*|UNSUB|*"),
    "sfmc": (r"^%%", "%%unsub_center_url%% or %%profile_center_url%%"),
    "brevo": (r"^\{\{\s*unsubscribe\s*\}\}$", "{{ unsubscribe }}"),
    "moego": (r"^\{Unsubscribe link\}$", "{Unsubscribe link}"),
}
FALLBACK_HINTS = r"\|\s*default|\|\s*fallback|default:|IIF\(|Empty\(|\*\|IF:"
SPAMMY = [
    "free!!!", "act now", "100% free", "risk-free", "winner", "cash bonus", "click here",
    "urgent", "limited time!!!", "guarantee", "no obligation", "$$$", "100% satisfied",
]
PLACEHOLDER_TEXT = re.compile(
    r"lorem ipsum|\bTODO\b|\bTBC\b|\bTBD\b|\bXXX+\b|\[insert[^\]]*\]|\[link\]|\[url\]|INSERT_|REPLACE_ME|<<.+?>>",
    re.I)
PLACEHOLDER_HREF = re.compile(
    r"^(#|#\s*$|javascript:|about:blank|https?://(www\.)?example\.(com|org)|https?://localhost|https?://127\.|file:|"
    r".*\b(TODO|REPLACE|INSERT|your-?link|link-?here|url-?here)\b)",
    re.I)
AU_STATES = r"\b(VIC|NSW|QLD|WA|SA|TAS|ACT|NT)\b\s*\d{4}"
US_ZIP = r"\b[A-Z]{2}\s+\d{5}(-\d{4})?\b"
UK_POST = r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b"
STREET = r"\b\d{1,5}[A-Za-z]?\s+(?:[A-Z][a-z]+\s){1,3}(St|Street|Rd|Road|Ave|Avenue|Blvd|Lane|Ln|Dr|Drive|Pde|Parade|Hwy|Highway|Way|Ct|Court|Pl|Place|Tce|Terrace|Cres|Crescent)\b"
INSTRUCTION_COMMENT = re.compile(r"before send|replace (the )?src|upload|todo|fixme|change this|update this|placeholder", re.I)


class EmailParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.images, self.comments = [], [], []
        self.font_sizes, self.font_families = Counter(), Counter()
        self.text_chunks, self.hidden_text = [], []
        self.title, self.lang, self.has_viewport = "", None, False
        self.meta = {}
        self._in_title = False
        self._a_stack = []          # open <a> dicts collecting text
        self._skip = 0              # depth inside <style>/<script>
        self._hidden_depth = 0      # depth inside display:none
        self._stack = []
        self.headings = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        style = a.get("style", "")
        hidden = bool(re.search(r"display\s*:\s*none", style, re.I))
        self._stack.append((tag, hidden))
        if hidden:
            self._hidden_depth += 1
        if tag in ("style", "script"):
            self._skip += 1
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            if a.get("name", "").lower() == "viewport":
                self.has_viewport = True
            if a.get("name"):
                self.meta[a["name"].lower()] = a.get("content", "")
        if tag in ("h1", "h2", "h3"):
            self.headings.append(tag)
        if not hidden:  # skip the 1px preheader trick and other hidden text
            for m in re.finditer(r"font-size\s*:\s*([\d.]+)\s*(px|pt|em|rem|%)", style, re.I):
                if m.group(2).lower() == "px" and float(m.group(1)) <= 2:
                    continue
                self.font_sizes[f"{m.group(1)}{m.group(2).lower()}"] += 1
        for m in re.finditer(r"font-family\s*:\s*([^;\"]+)", style, re.I):
            self.font_families[m.group(1).strip().strip("'")] += 1
        if tag == "a":
            link = {"href": a.get("href", "").strip(), "text": "", "line": self.getpos()[0],
                    "has_img": False, "img_alt": ""}
            self.links.append(link)
            self._a_stack.append(link)
        if tag == "img":
            img = {"src": a.get("src", "").strip(), "alt": a.get("alt"), "width": a.get("width"),
                   "height": a.get("height"), "line": self.getpos()[0], "style": style}
            self.images.append(img)
            for l in self._a_stack:
                l["has_img"] = True
                l["img_alt"] = img["alt"] or ""

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in ("style", "script") and self._skip:
            self._skip -= 1
        if tag == "a" and self._a_stack:
            self._a_stack.pop()
        # pop to matching tag
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                for _, hid in self._stack[i:]:
                    if hid:
                        self._hidden_depth -= 1
                del self._stack[i:]
                break

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._skip:
            return
        if self._hidden_depth:
            self.hidden_text.append(data)
            return
        self.text_chunks.append(data)
        for l in self._a_stack:
            l["text"] += data

    def handle_comment(self, data):
        if data.strip().startswith("[if") or data.strip().startswith("<![endif"):
            return
        self.comments.append((self.getpos()[0], data.strip()))


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DATE_RE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?(?:,?\s+(\d{4}))?\b"
                     r"|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b", re.I)


def find_dates(text, today):
    out = []
    for m in DATE_RE.finditer(text):
        try:
            if m.group(1):
                d, mon, y = int(m.group(1)), m.group(2), m.group(3)
            else:
                mon, d, y = m.group(4), int(m.group(5)), m.group(6)
            month = MONTHS[mon.lower()[:3]]
            year = int(y) if y else today.year
            when = date(year, month, d)
            if not y and (when - today).days < -183:  # no year given: assume the next occurrence
                when = date(year + 1, month, d)
            out.append((when, m.group(0)))
        except (ValueError, KeyError):
            continue
    return out


def check(html, args):
    findings = []

    def add(sev, area, msg, line=None):
        findings.append({"severity": sev, "area": area, "message": msg, "line": line})

    p = EmailParser()
    p.feed(html)
    visible = clean(" ".join(p.text_chunks))
    preheader = clean(args.preheader) if args.preheader else clean(" ".join(p.hidden_text)).replace("​", "").strip()
    preheader = re.sub(r"[​‌ ͏\s]+$", "", preheader)
    region = args.region

    # ---- Size / structure
    size = len(html.encode("utf-8"))
    if size > GMAIL_CLIP_BYTES:
        add("blocker", "size", f"HTML is {size/1024:.0f} KB. Gmail clips messages over ~102 KB, hiding the footer and unsubscribe link.")
    elif size > 80 * 1024:
        add("warn", "size", f"HTML is {size/1024:.0f} KB, close to Gmail's ~102 KB clipping limit (platforms add tracking code on send).")
    if not p.lang:
        add("warn", "accessibility", "<html> has no lang attribute; screen readers may mispronounce the email.")
    if not p.has_viewport:
        add("warn", "mobile", "No viewport meta tag; some mobile clients will render the email zoomed out.")
    if not p.headings:
        add("info", "accessibility", "No <h1>-<h3> headings; screen-reader users can't skim the structure.")

    # ---- Subject / preheader
    subj = clean(args.subject) if args.subject else ""
    if subj:
        bare = subj
        for pat in TOKEN_PATTERNS.values():
            bare = re.sub(pat, "Name", bare)  # count a filled-in token as ~4 chars
        n = len(bare)
        if n > 60:
            add("warn", "subject", f"Subject is {n} characters; mobile inboxes usually cut off around 35-50, so front-load the hook.")
        elif n < 15:
            add("info", "subject", f"Subject is only {n} characters; make sure it says what's inside.")
        if subj.count("!") > 1:
            add("warn", "subject", "Subject has more than one '!'; reads as spammy.")
        letters = [c for c in subj if c.isalpha()]
        if letters and sum(c.isupper() for c in letters) / len(letters) > 0.5:
            add("warn", "subject", "Subject is mostly CAPITALS; spam filters and readers dislike it.")
        for w in SPAMMY:
            if w in subj.lower():
                add("info", "subject", f"Subject contains '{w}', a common spam-filter trigger phrase.")
        subj_tokens = [k for k, pat in TOKEN_PATTERNS.items() if re.search(pat, subj)]
        if subj_tokens and args.platform == "moego":
            add("blocker", "subject", "Subject contains a personalisation token, but MoeGo subject lines don't support personalisation (it will send literally).")
    else:
        add("info", "subject", "No subject given (--subject). Subject wasn't checked." + (f" <title> is: '{clean(p.title)}'" if p.title.strip() else ""))
    if not preheader:
        add("warn", "preheader", "No preheader found. Inboxes will show the first text in the email (often 'View in browser' or alt text) as the preview.")
    else:
        n = len(preheader)
        if n < 35:
            add("info", "preheader", f"Preheader is {n} characters; 40-110 is the useful range for most inboxes.")
        elif n > 140:
            add("info", "preheader", f"Preheader is {n} characters; anything past ~110 is rarely shown.")
        if subj and preheader.lower().startswith(subj.lower()[:25]):
            add("warn", "preheader", "Preheader repeats the subject; use it to add a second reason to open.")

    # ---- Links
    unsub_link = False
    seen_hrefs = Counter(l["href"] for l in p.links)
    vague = re.compile(r"^(click here|here|read more|learn more|link|this)$", re.I)
    for l in p.links:
        href, text = l["href"], clean(l["text"])
        label = text or (f"[image: {l['img_alt']}]" if l["has_img"] else "[no text]")
        if not href:
            add("blocker", "links", f"Link '{label}' has no href.", l["line"])
            continue
        if PLACEHOLDER_HREF.search(href):
            add("blocker", "links", f"Link '{label}' points to a placeholder: {href}", l["line"])
        elif not re.match(r"^(https?:|mailto:|tel:|sms:|\{|\*\||%%|\[)", href, re.I):
            add("blocker", "links", f"Link '{label}' is relative or local ({href}); it won't work in an inbox.", l["line"])
        elif href.lower().startswith("http:"):
            add("warn", "links", f"Link '{label}' uses http:// not https:// ({href}).", l["line"])
        if "unsub" in href.lower() or "unsub" in text.lower() or "opt out" in text.lower() or "opt-out" in text.lower():
            unsub_link = True
        if vague.match(text):
            add("info", "accessibility", f"Link text '{text}' is vague; screen readers list links out of context ({href[:60]}).", l["line"])
        if l["has_img"] and not text and not l["img_alt"]:
            add("warn", "accessibility", f"Image link to {href[:60]} has no alt text, so it's announced as just the URL.", l["line"])
    unsub_tag = any(re.search(t, html, re.I) for t in UNSUB_TAGS)
    expected_unsub = PLATFORM_UNSUB.get(args.platform)
    if expected_unsub:
        used = set(re.findall(r"(\{\{[^{}]*unsub[^{}]*\}\}|\{%[^%]*unsub[^%]*%\}|\*\|UNSUB\|\*|%%[^%]*unsub[^%]*%%|\{[^{}]*unsub[^{}]*\})", html, re.I))
        bad = [u for u in used if not re.search(expected_unsub[0], u, re.I)]
        if bad:
            add("warn", "compliance", f"Unsubscribe tag {', '.join(sorted(bad))} isn't the documented {args.platform} syntax ({expected_unsub[1]}). It may send blank or broken; swap it, or click it in a test send to confirm.")
    if not (unsub_link or unsub_tag):
        if args.platform in ("moego",):
            add("warn", "compliance", "No unsubscribe link or tag in the HTML. Confirm in the MoeGo preview that the platform footer adds one; the law requires it.")
        else:
            add("blocker", "compliance", "No unsubscribe link or unsubscribe merge tag found. Spam Act (AU), CAN-SPAM (US), GDPR/PECR (EU/UK) and CASL (CA) all require a working opt-out.")
    if not p.links:
        add("warn", "links", "Email has no links at all; there's no call to action.")
    dup = [h for h, c in seen_hrefs.items() if c > 3 and h and not h.startswith(("mailto", "tel"))]
    for h in dup:
        add("info", "links", f"{seen_hrefs[h]} links go to the same URL ({h[:60]}); fine for one CTA, but check none were meant to go elsewhere.")
    if not any("utm_" in l["href"] for l in p.links if l["href"].startswith("http")):
        add("info", "tracking", "No UTM parameters on any link; website analytics won't attribute traffic to this email (some platforms add these automatically).")

    # ---- Sender identification / address
    text_for_addr = visible
    has_addr = (re.search(STREET, text_for_addr) or re.search(AU_STATES, text_for_addr) or
                re.search(US_ZIP, text_for_addr) or re.search(UK_POST, text_for_addr) or
                re.search(r"\{\{\s*organization\.|\*\|LIST:ADDRESS|\*\|HTML:LIST_ADDRESS", html))
    if not has_addr:
        sev = "blocker" if region == "us" else "warn"
        why = {"us": "CAN-SPAM requires a valid physical postal address.",
               "au": "The Spam Act requires the sender to be clearly identified with accurate contact details; a business address is best practice.",
               }.get(region, "Most anti-spam laws require clear sender identification; a business address is standard.")
        add(sev, "compliance", f"No postal/business address found in the visible text. {why}")

    # ---- Images
    for im in p.images:
        src, alt = im["src"], im["alt"]
        name = src.rsplit("/", 1)[-1][:50] or "[no src]"
        if not src:
            add("blocker", "images", "An <img> has no src.", im["line"])
        elif src.startswith("data:"):
            kb = len(src) * 3 / 4 / 1024
            add("blocker" if kb > 30 else "warn", "images", f"Image embedded as base64 data ({kb:.0f} KB). Gmail and Outlook often block these; host the image instead.", im["line"])
        elif not re.match(r"^(https?:|\{|\*\||%%|cid:)", src, re.I):
            add("blocker", "images", f"Image '{name}' uses a local/relative path ({src}). Upload it to the platform or a CDN and use the hosted https URL.", im["line"])
        elif src.lower().startswith("http:"):
            add("warn", "images", f"Image '{name}' is served over http://; some clients block it.", im["line"])
        if alt is None:
            add("warn", "accessibility", f"Image '{name}' has no alt attribute. Use alt=\"\" for decorative images, real words otherwise.", im["line"])
        if not im["width"] and "width" not in im["style"]:
            add("info", "images", f"Image '{name}' has no width; Outlook may show it at full native size.", im["line"])
    words = len(visible.split())
    if p.images and words < 50:
        add("warn", "deliverability", f"Only {words} words of live text with {len(p.images)} image(s). Image-heavy emails look blank when images are off and score worse with spam filters.")

    # ---- Personalisation tokens
    found = {}
    for k, pat in TOKEN_PATTERNS.items():
        ms = set(re.findall(pat, html))
        if k == "single_brace":
            # skip CSS-ish false positives
            ms = {m for m in ms if not re.search(r"[:;]", m)}
        ms = {m for m in ms if not re.search(r"unsub|mirror|view.?in.?browser|organization\.|LIST:|ADDRESS", m, re.I)}
        if ms:
            found[k] = sorted(ms)
    if found:
        all_tokens = sorted({t for v in found.values() for t in v})
        add("info", "personalisation", "Tokens found: " + ", ".join(all_tokens[:15]) + (" ..." if len(all_tokens) > 15 else ""))
        if len(found) > 1 and not ({"liquid", "liquid_tag"} >= set(found)):
            add("warn", "personalisation", f"Mixed token syntaxes ({', '.join(found)}). Usually a sign of copy pasted from another platform.")
        expected = PLATFORM_TOKENS.get(args.platform)
        if expected and not set(found) <= expected:
            wrong = set(found) - expected
            add("blocker", "personalisation", f"Token syntax {', '.join(sorted(wrong))} doesn't match {args.platform}; those tokens will send as literal text.")
        if args.platform in ("klaviyo", "brevo", "hubspot", "mailchimp", "sfmc") and not re.search(FALLBACK_HINTS, html, re.I):
            add("warn", "personalisation", "No fallback/default on personalisation tokens. Contacts with a blank field will see 'Hi ,'.")
        elif args.platform in ("moego", "generic"):
            add("info", "personalisation", "Check what the platform shows when a field is blank (e.g. a pet or first name missing). Write copy that still reads well if the token is empty.")
    if re.search(r"\{\{\s*\}\}|\{\s*\}|\*\|\|\*", html):
        add("blocker", "personalisation", "Empty personalisation token found ({{ }}, { } or *||*).")

    # ---- Placeholder text / leftover notes
    for m in PLACEHOLDER_TEXT.finditer(visible):
        add("blocker", "copy", f"Placeholder text in the email: '{m.group(0)}'.")
    for line, c in p.comments:
        if INSTRUCTION_COMMENT.search(c):
            add("warn", "leftovers", f"HTML comment with an unfinished instruction: \"{clean(c)[:140]}\". Do it, then delete the comment.", line)

    # ---- Fonts / consistency
    px_sizes = []
    for s in p.font_sizes:
        m = re.match(r"([\d.]+)px", s)
        if m:
            px_sizes.append(float(m.group(1)))
    if p.font_sizes:
        dist = ", ".join(f"{k} x{v}" for k, v in p.font_sizes.most_common(8))
        add("info", "typography", f"Font sizes used: {dist}.")
    if len(p.font_sizes) > 6:
        add("warn", "typography", f"{len(p.font_sizes)} different font sizes; inconsistent sizing looks unpolished. Aim for 3-5 (headline, body, small).")
    small = sorted({s for s in px_sizes if 1 < s < 13})
    if small:
        add("info", "accessibility", f"Text at {', '.join(f'{s:g}px' for s in small)}. Under 13px is hard to read on phones; keep it to footers and legal lines.")
    body_size = p.font_sizes.most_common(1)[0][0] if p.font_sizes else None
    if body_size:
        add("info", "typography", f"Most common font size is {body_size}. If the platform inserts merge fields or blocks in its own editor, match them to this size so they don't stand out.")
    for fam in p.font_families:
        parts = [x.strip().strip("'\"").lower() for x in fam.split(",")]
        generic = {"serif", "sans-serif", "monospace", "cursive", "system-ui"}
        if not (set(parts) & generic):
            add("warn", "typography", f"font-family '{fam[:60]}' has no generic fallback (serif/sans-serif).")
    if "fonts.googleapis.com" in html:
        add("info", "typography", "Uses Google web fonts. Gmail and Outlook ignore them and fall back to the next font in the stack; make sure the fallback looks right.")

    # ---- Dates vs send date
    today = date.fromisoformat(args.send_date) if args.send_date else date.today()
    seen_dates = set()
    for when, raw in find_dates(visible + " " + subj + " " + preheader, today):
        if when in seen_dates:
            continue
        seen_dates.add(when)
        days = (when - today).days
        if days < 0:
            add("blocker", "dates", f"'{raw}' is already in the past on the send date ({today:%d %b %Y}). Update the offer dates or the send date.")
        elif days <= 7:
            add("warn", "dates", f"'{raw}' is only {days} day(s) after the send date ({today:%d %b %Y}). Readers get very little time to act; confirm or extend.")
    for mname in set(re.findall(r"\b(?:all|this|in|during|throughout)\s+(January|February|March|April|May|June|July|August|September|October|November|December)\b", visible + " " + subj, re.I)):
        m = MONTHS[mname.lower()[:3]]
        if m != today.month and (m < today.month or (m - today.month) % 12 > 6):
            add("warn", "dates", f"Copy talks about '{mname}', but the send date is {today:%d %b %Y}. Check the email isn't going out after that month.")

    # ---- Dark mode
    if "color-scheme" not in p.meta and "prefers-color-scheme" not in html:
        add("info", "dark-mode", "No color-scheme meta or dark-mode CSS. Dark-mode clients may invert colours; check logos and dark text on dark backgrounds.")

    # ---- Live links (optional)
    if args.check_links:
        checked = {}
        for l in p.links:
            h = l["href"]
            if not h.lower().startswith(("http://", "https://")) or h in checked:
                continue
            checked[h] = live_status(h)
        for h, (status, note) in checked.items():
            if status is None or status >= 400:
                add("blocker", "links-live", f"{h[:90]} -> {note}")
            elif 300 <= status < 400:
                add("info", "links-live", f"{h[:90]} -> {note}")
        ok = sum(1 for s, _ in checked.values() if s and s < 400)
        add("info", "links-live", f"Checked {len(checked)} unique URL(s) live; {ok} OK.")
    return findings, {"bytes": size, "words": words, "links": len(p.links), "images": len(p.images),
                      "preheader": preheader[:160], "title": clean(p.title), "subject": subj}


def live_status(url):
    headers = {"User-Agent": "Mozilla/5.0 (email-preflight link check)"}
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as r:
                final = r.geturl()
                note = f"{r.status}" + (f" (redirects to {final[:80]})" if final != url else "")
                return r.status, note
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 400, 501):
                continue
            return e.code, f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            if method == "HEAD":
                continue
            return None, f"unreachable ({type(e).__name__}: {str(e)[:60]})"
    return None, "unreachable"


def render(findings, stats):
    order = ["blocker", "warn", "info"]
    title = {"blocker": "BLOCKERS (fix before sending)", "warn": "WARNINGS (should fix)", "info": "INFO (check, often fine)"}
    out = [f"email-preflight: {stats['bytes']/1024:.1f} KB, {stats['words']} words, {stats['links']} links, {stats['images']} images",
           f"subject: {stats['subject'] or '(not given)'} | preheader: {stats['preheader'] or '(none)'}", ""]
    for sev in order:
        items = [f for f in findings if f["severity"] == sev]
        if not items:
            continue
        out.append(f"## {title[sev]}: {len(items)}")
        for f in items:
            loc = f" (line {f['line']})" if f.get("line") else ""
            out.append(f"- [{f['area']}] {f['message']}{loc}")
        out.append("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="HTML file, or - for stdin")
    ap.add_argument("--subject")
    ap.add_argument("--preheader", help="override the preheader detected in the HTML")
    ap.add_argument("--platform", default="generic",
                    choices=["generic", "klaviyo", "mailchimp", "moego", "hubspot", "sfmc", "brevo"])
    ap.add_argument("--send-date", help="YYYY-MM-DD; defaults to today")
    ap.add_argument("--region", default="au", choices=["au", "us", "eu", "uk", "ca"])
    ap.add_argument("--check-links", action="store_true", help="request every http(s) link live")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    html = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8", errors="replace").read()
    findings, stats = check(html, args)
    if args.json:
        print(json.dumps({"stats": stats, "findings": findings}, indent=2))
    else:
        print(render(findings, stats))
    sys.exit(1 if any(f["severity"] == "blocker" for f in findings) else 0)


if __name__ == "__main__":
    main()
