# Platform notes

Quirks that change what "ready to send" means. If you're not sure a quirk still applies, tell the user to check it in the platform's preview rather than asserting it.

## Klaviyo
- Tokens are Django/Liquid-style: `{{ first_name|default:'there' }}`. Always use `|default:`.
- Unsubscribe: `{% unsubscribe %}` (full link) or `{% unsubscribe_url %}` (URL only, for an href). `{{ unsubscribe_link }}` is not Klaviyo syntax. Address: `{{ organization.full_address }}`.
- Flows and campaigns may add UTM parameters automatically (account setting).

## Mailchimp
- Merge tags: `*|FNAME|*`. Fallbacks need conditional blocks (`*|IF:FNAME|* … *|ELSE:|* … *|END:IF|*`) or a default value set in the audience field settings.
- Unsubscribe `*|UNSUB|*`. Address `*|HTML:LIST_ADDRESS_HTML|*`. Mailchimp requires both in the footer.

## MoeGo (pet-grooming CRM)
- Email marketing on the lower plans is one-off sends from templates or plain HTML. Automated flows may need a higher plan.
- Personalisation fields seen in use: `{First name}`, `{Pet}`, `{Unsubscribe link}` (single braces). Check the exact field names in the editor.
- Subject lines don't support personalisation. A token there sends as literal text.
- Images must be uploaded to MoeGo (or another host), with the src replaced by the hosted URL.
- Merge fields inserted in the editor may take the editor's default font size. Match it to the body size so names don't look different.
- Offers without codes ("show this email at reception") need clear terms in the email, because staff will be reading it on a customer's phone.

## HubSpot
- HubL tokens: `{{ contact.firstname }}`, with defaults set in the personalisation token picker or `{{ contact.firstname|default('there') }}`.
- Footer with address and unsubscribe comes from the account's office location settings. Confirm it's filled in.

## Salesforce Marketing Cloud
- AMPscript: `%%=v(@firstName)=%%`, or `%%FirstName%%` for profile attributes. Use `IIF(Empty(@x), 'there', @x)` for fallbacks.
- Unsubscribe: `%%unsub_center_url%%` or `%%profile_center_url%%`. The address is in the Sender Profile or Delivery Profile.
- Commercial sends require a profile centre link and the physical address. Content Builder validation errors on send if they're missing.

## Brevo (Sendinblue)
- `{{ contact.FIRSTNAME | default : "there" }}`. Unsubscribe `{{ unsubscribe }}`. Brevo adds its own footer if you don't.

## Generic / hand-coded HTML
- Assume nothing is injected: the HTML must carry the unsubscribe, the address and all hosted images itself.
