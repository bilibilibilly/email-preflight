# email-preflight

A Claude Code plugin that checks a marketing email **before you hit send**.

Give Claude the email's HTML, and say which platform it's going out through and what the subject line is. You get back:

- a traffic-light **verdict**: 🔴 not ready / 🟡 ready with fixes / 🟢 ready to send
- the **must-fix list**, with each fix written out so you can paste it
- a **fixed copy** of the email (`<name>-fixed.html`), with your original left untouched
- **questions for the business owner**, written as a message you can send (offer terms, dates, audience)

Say "details" to get the full report: warnings, everything that passed, and what to check in a test send.

## What it checks

| | |
|---|---|
| **Links** | placeholder `#` links, relative or localhost links, http; optional live check for 404s |
| **Compliance** | unsubscribe present and in the right platform syntax; sender address. Covers AU Spam Act, CAN-SPAM, GDPR/PECR and CASL |
| **Images** | local file paths, missing alt text or width, base64 images, image-heavy layouts |
| **Inbox view** | subject length, capitals and spam words, preheader, Gmail clipping (~102 KB) |
| **Personalisation** | wrong merge-tag syntax for the platform, mixed syntaxes, missing fallbacks, tokens in subjects that can't be personalised |
| **Dates** | offers that have expired or end within days of the send date; "all October" copy going out in November |
| **Copy** | ambiguous offers, missing or conflicting terms, leftover lorem ipsum and TODOs, one clear call to action |
| **Typography** | too many font sizes, missing fallback fonts, tiny text |

Platforms it knows: **Klaviyo, Mailchimp, MoeGo, HubSpot, Salesforce Marketing Cloud, Brevo**, plus plain HTML.

## Install

In Claude Code:

```
/plugin marketplace add bilibilibilly/email-preflight
/plugin install email-preflight@email-preflight
```

Then restart Claude Code, or run `/reload-plugins`.

## Use

Just ask. The skill triggers on its own:

> about to schedule this klaviyo abandoned cart email, subject is "You left something behind". can you check it? (cart.html)

> Check the first-visit offer email for my grooming client on MoeGo before I upload it. Owner's terms: one per pet, use by 30 Nov.

The checker script also runs on its own (Python 3, no installs):

```bash
python3 skills/email-preflight/scripts/preflight.py email.html \
  --subject "Your subject" --platform klaviyo --region au \
  --send-date 2026-10-01 --check-links
```

It exits with code `1` if there are blockers, so you can use it in CI.

## Notes

- This is a QA aid, not legal advice. Always send yourself a test from the real platform before the campaign goes out.
- Platform quirks change. If you find one that's wrong or missing, please open an issue or a PR against `skills/email-preflight/references/platforms.md`.

## License

MIT
