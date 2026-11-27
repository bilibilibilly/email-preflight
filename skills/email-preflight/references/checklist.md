# Preflight checklist

## Contents
- Mechanical checks (what the script covers)
- Judgment checks (what you cover)
- Law by region

## Mechanical checks (script)

| Area | Check | Why it matters |
|---|---|---|
| Size | HTML under ~102 KB | Gmail clips bigger messages behind "View entire message", often hiding the footer and unsubscribe. Platforms add tracking code, so leave headroom. |
| Links | Every `<a>` has a real absolute href; no `#`, example.com, localhost, relative paths; https | Broken or placeholder links are the most common pre-send miss. |
| Unsubscribe | Link or platform tag present | Required by law almost everywhere; missing one also raises spam complaints. |
| Address | Postal/business address in visible text | CAN-SPAM requires it. AU/UK/EU require clear sender identification. |
| Images | Hosted https src, alt attribute, explicit width, no base64 | Local paths break in every inbox. Missing alt hurts accessibility and the images-off view. Outlook needs width. |
| Text vs images | At least ~50 words of live text | Image-only emails look empty with images off and score worse with spam filters. |
| Preheader | Present, 40-110 chars, not a copy of the subject | Otherwise the inbox preview shows leftover text. |
| Subject | Length, !, capitals, spam phrases, tokens the platform can't fill | First thing anyone reads. |
| Tokens | One syntax, matching the platform, with fallbacks | Wrong syntax sends as literal `{{ first_name }}`. Missing fallbacks give "Hi ,". |
| Leftovers | TODO, lorem ipsum, [insert], instruction comments | Notes to self that ship. |
| Typography | Few font sizes, fallbacks in every font stack, body 14-16px+ | Consistency, and how it looks when web fonts are dropped. |
| Dark mode | color-scheme meta or dark CSS | Dark-mode clients may invert colours unpredictably. |
| Live links | `--check-links` status codes | Catches 404s and dead domains. |

## Judgment checks (you)

**Offer and terms**
- The offer has one reading: who, what, how to claim, by when.
- Terms the business stated are all present: per customer or per item/pet, minimum spend (and whether add-ons count), single use, not combinable with other offers, expiry, how to redeem (code, show at reception, auto-applied).
- Terms are short, plain and near the offer or in a clear footnote, not hidden.
- Numbers are consistent: the same amount and date in subject, headline, body and terms.

**Message**
- Subject, preheader and headline work together. The preheader adds a second reason to open.
- The first screen says what it is and why it matters to this reader.
- One primary CTA, with a button that says what happens ("Book your groom", not "Click here").
- The CTA destination matches the promise (a booking page, not the homepage).
- Tone fits the brand and the relationship (a local business owner writes like a person).

**Correctness**
- Business name, people's names, product names, prices with currency, dates written out.
- Spelling for the audience's locale.
- No claims the business can't back up (fake scarcity, invented reviews or numbers).
- Personalised lines still read well if the field is blank.

**Accessibility**
- Body text at least 14px, ideally 16px. Line height around 1.5.
- Text contrast readable (dark on light, or the reverse); no light grey body text.
- Alt text describes the image's purpose. Decorative images get `alt=""`.
- Links make sense out of context.

**Can't check from HTML: tell the user to check these in the platform**
- Footer, unsubscribe or address that the platform injects at send time.
- What merge fields actually output for a real contact.
- Rendering in Outlook desktop, Gmail app and Apple Mail dark mode.
- Audience or segment, send time and time zone, A/B split settings.

## Law by region

Not legal advice: a practical summary for a pre-send check.

- **Australia (Spam Act 2003, ACMA)**: consent (express, or inferred from an existing relationship), accurate sender identification (business name and how to contact them), and a working unsubscribe honoured within 5 business days. The unsubscribe must be free and simple, with no login.
- **United States (CAN-SPAM)**: no misleading headers or subject lines, a valid physical postal address, a clear way to opt out, opt-outs honoured within 10 business days.
- **EU / UK (GDPR + ePrivacy / PECR)**: prior consent for marketing to individuals (with the soft opt-in exception for existing customers in the UK), sender identity, and an easy opt-out in every message.
- **Canada (CASL)**: express or implied consent, sender identification with a mailing address and one other contact method, an unsubscribe that works for 60 days after sending, actioned within 10 business days.
- **Bulk sender rules (Gmail / Yahoo, 2024 onward)**: senders of high volume need SPF, DKIM and DMARC, a one-click unsubscribe header, and spam complaints under 0.3%. The platform usually handles the header; the domain records are the sender's job.
