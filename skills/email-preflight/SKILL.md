---
name: email-preflight
description: Pre-send QA for marketing and lifecycle emails. Runs a fixed checklist on an email's HTML (links, unsubscribe, sender address and anti-spam law, images and alt text, preheader, subject line, personalisation tokens and fallbacks, font consistency, Gmail clipping, leftover placeholders) plus a copy review of the offer, terms and call to action, then reports Blockers / Warnings / Info and offers to fix them. Use this whenever someone is about to send, schedule, hand over or upload an email or newsletter, or asks "is this email ready", "check my email", "QA this template", "will this render", "are the links / footer / unsubscribe OK", "proof this campaign", or pastes email HTML for review, even if they don't say "preflight". Works for Klaviyo, Mailchimp, MoeGo, HubSpot, Salesforce Marketing Cloud, Brevo and plain HTML.
---

# email-preflight

A pre-send check for marketing emails. Its job is to catch, in one pass, what usually turns up one question at a time: a logo still pointing at a local file, an unsubscribe that isn't there, an offer that reads two ways, a merge field in a subject line the platform can't personalise.

Two layers, because they need different tools:

1. **Mechanical checks**: a script that parses the HTML. Fast, repeatable, never forgets a link.
2. **Judgment checks**: you, reading the email the way the recipient and the business owner will.

## Step 1: Gather inputs (don't stall on them)

Work out, from the conversation and the files, before asking:

- **The HTML**: a file path, or pasted HTML (save it to a temp file).
- **Subject line**: and preheader if it's set in the platform rather than the HTML.
- **Platform**: klaviyo, mailchimp, moego, hubspot, sfmc, brevo, or generic. Look for clues: `{{ first_name }}` means Liquid (Klaviyo/Brevo/HubSpot), `*|FNAME|*` means Mailchimp, `%%=` means SFMC.
- **Region**: whose anti-spam law applies. Default `au` unless the sender or list is clearly elsewhere.
- **Send date**: when it will actually go out ("tomorrow", "Monday"). Default is today. Pass it as `--send-date YYYY-MM-DD`, because offers, deadlines and seasonal copy are judged against it.
- **Is it about to go out?** If yes, or the user asks, also test links live.

Ask only for what you can't infer, and only if it changes the result (usually just the subject line). Otherwise run with defaults and say what you assumed.

## Step 2: Run the script

```bash
python3 <skill-dir>/scripts/preflight.py <email.html> \
  --subject "<subject>" --platform <platform> --region <region> \
  [--send-date YYYY-MM-DD] [--check-links]
```

Add `--json` if you want to post-process. Exit code 1 means at least one blocker.

The script is a heuristic. Read its findings, don't just pass them on: drop false positives (say a "placeholder" match that's really fine), and tie related ones together (a local image src plus a "before sending, upload…" comment are one fix, not two).

## Step 3: Judgment review

Read the email's actual words. Open the file, or render the visible text. Check `references/checklist.md` section "Judgment checks" for the full list. What matters most:

- **The offer reads one way only.** Who gets it, what exactly, how to claim it, when it ends. "Your free teeth brush" in a pet grooming email is ambiguous: whose teeth? Write "your pet's free teeth brush".
- **Terms are present and match what the business agreed.** Per customer or per pet, minimum spend and what counts toward it, one use only, can't combine with other offers, expiry date. If the business told the user terms in conversation, check every one is in the email.
- **Dates make sense on the send date.** The offer hasn't ended, the deadline leaves time to act (a week or more), seasonal and month words fit ("all October" isn't going out in November), and a date without a year can't be misread. The script flags explicit dates, but read for implied ones too ("this weekend", "before Christmas").
- **Merge and unsubscribe tags use this platform's syntax.** A tag from another platform usually sends as literal text or a dead link. That's a warning, with the correct tag written out, unless the opt-out is missing altogether (a blocker).
- **Subject, preheader and headline tell one story**, and the preheader adds something new.
- **One clear call to action** and it works with images off.
- **Consistency**: names, prices, dates and the business name are spelled the same everywhere. Personalisation fields are styled like the text around them.
- **Language and locale**: spelling matches the audience (Australian English for AU lists). Prices have currency. Dates aren't ambiguous (31 October, not 10/31).
- **Compliance in plain terms** for the region (`references/checklist.md`, "Law by region").

Platform quirks live in `references/platforms.md`. Read the section for the platform in use.

## Step 4: Fix in a copy

Apply the safe fixes yourself, in a copy saved next to the original as `<name>-fixed.html`. Leave the original untouched, so the user can diff the two or throw the copy away. Safe fixes are those where the right answer is clear from the email, the conversation or the platform: a corrected merge tag, terms the owner already stated, clearer offer wording, missing alt text, a viewport tag.

Don't fill gaps by guessing. For anything that needs information you don't have (the hosted image URL, the business's street address, a real expiry date, which of two conflicting terms the owner meant), leave it and put it in the owner questions. Never make up an address, price, date or terms.

Rerun the script on the copy to confirm the blockers you fixed are gone.

## Step 5: Report (short by default)

People read this right before they hit send, so lead with the decision and keep the default report **under ~300 words**. Structure:

```
## Preflight: <email name> (<platform>, <region>)
**Verdict:** 🔴 NOT READY (N blockers) | 🟡 READY WITH FIXES | 🟢 READY TO SEND

**🔴 Must fix**

1. **<Problem as a short headline, under 8 words>**
   <Why it matters, one short sentence.>
   → Fix: <exact replacement text or change, ready to paste>

2. **<Next problem>**
   ...

(only blockers, plus warnings that would embarrass the sender; max 5)

**🟡 Check** (optional: up to 3 one-liners the user should look at, but that won't break the send)

**🟢 Fixed in `<name>-fixed.html`:** <one line listing what you changed>

**🟡 Questions for <owner/client name>** (ready to send)
> Hi <name>, before we send the <email> I need to confirm: 1) … 2) … 3) …

**🟢 Passed:** <one line: links, unsubscribe, address, alt text, size…>

Say "details" for the full list: N warnings, N passed checks, what to check in a test send.
```

Write for someone skimming on a phone between client calls. Each item is a bold headline the reader can scan, at most one sentence of why, and the fix on its own line. Put long pasteable text (terms, a subject line) on the Fix line, not inside the explanation. Leave a blank line between items and between sections.

The coloured dots are a traffic light so the user can scan the report: 🔴 must be fixed before sending, 🟡 needs a look or an answer, 🟢 is done or fine. Keep each section's dot consistent, and use the same dots in the "details" view.

Omit any section with nothing in it: no "Questions" block if nothing needs the owner, no "Fixed" line if you changed nothing. A clean email gets the verdict, "Passed: links, unsubscribe, address, …" in one line, and a one-line reminder to do a test send.

**Questions for the owner** are things only the business can answer: offer terms that are missing or conflict, dates and deadlines, who the audience is, claims that need backing up ("we saved your cart for 48 hours"). Write it as a short, friendly message the user can paste into an email or text, in plain words, numbered so the owner can reply "1 yes, 2 the 15th". If the user writes to this client in another language (for example Chinese), offer a version in that language too.

**When the user says "details"** (or asks for the full report), give the rest: all warnings with fixes, the worth-a-look items, the passed checks, what can't be checked from the HTML, and a send checklist (test send to yourself, check phone and desktop, click every link in the test, confirm the segment and send time).

## Notes

- If the user gives several emails (an A/B pair, or an email plus its reminder), check each, then compare them: offers, terms and footers should differ only where intended.
- If there's no HTML (only copy in a doc, or a screenshot), skip Step 2 and do the judgment review and the checks you can see.
- The script has no dependencies beyond Python 3. `--check-links` needs internet. Some sites block automated requests (403), so treat a 403 from a big social site as "check by hand", not "broken".
