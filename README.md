# realdata-techstack (Python)

Drop in replacement for `python-Wappalyzer`, `wappalyzer` (wappalyzer-next) and `builtwith`: find what any website is built with, with the same calls and the same result shapes. CMS, ecommerce platform, frameworks, analytics, payments, CRM, chat, CDN and hosting, each with categories and confidence.

| You use | Change |
| --- | --- |
| `python-Wappalyzer` (`from Wappalyzer import Wappalyzer, WebPage`) | `from realdata_techstack import Wappalyzer, WebPage`, same `Wappalyzer.latest()`, `WebPage.new_from_url()`, `analyze()` and `analyze_with_versions_and_categories()` |
| `wappalyzer` (`from wappalyzer import analyze`) | `from realdata_techstack import analyze`, same `analyze(url)` |
| `builtwith` (`builtwith.parse(url)`) | `from realdata_techstack import parse`, same `parse(url)` |

Detection runs on the Real Data Tech Stack API, so there is no browser, no rules file to update and no scraping on your side.

**A paid Real Data API key is needed for every lookup.** There is no trial key. Keys come with a lookup pack: 1,000 lookups for $3, 10,000 for $15 or 50,000 for $60, paid once, no subscription. Buy one at https://realdatahq.com/tech-stack-api?source=pypi#packs ; the key shows right after payment.

Made by Real Data. Not affiliated with or endorsed by Wappalyzer or BuiltWith; those names are used only to say what it replaces.

## Install

```sh
pip install realdata-techstack
export REALDATA_API_KEY=rd_your_key
```

Python 3.10 or later. Standard library only.

## Switch from python-Wappalyzer

```python
# before: from Wappalyzer import Wappalyzer, WebPage
from realdata_techstack import Wappalyzer, WebPage

wappalyzer = Wappalyzer.latest()
webpage = WebPage.new_from_url("https://wordpress.org")
wappalyzer.analyze(webpage)
# {'WordPress', 'Nginx', 'Google Tag Manager', ...}
wappalyzer.analyze_with_versions_and_categories(webpage)
# {'WordPress': {'versions': [], 'categories': ['CMS', 'Blogs']}, ...}
```

## Switch from wappalyzer

```python
# before: from wappalyzer import analyze
from realdata_techstack import analyze

analyze("https://wordpress.org")
# {'https://wordpress.org': {'WordPress': {'version': '', 'confidence': 100, 'categories': [...], 'groups': []}}}
```

`scan_type`, `threads` and `cookie` are accepted and ignored.

## Switch from builtwith

```python
# before: import builtwith; builtwith.parse(url)
from realdata_techstack import parse

parse("https://shopify.com")
# {'cdn': ['Cloudflare'], 'email': ['SendGrid', 'Zendesk', 'Google Workspace'], ...}
```

## Real Data's own answer

```python
from realdata_techstack import Client

client = Client()
client.lookup("stripe.com")   # evidence, first and last seen dates, email provider, SPF, DMARC, SaaS accounts
client.usage()                # lookups used and left, uses no lookups
client.wappalyzer_lookup(["a.com", "b.com"])  # many URLs, 10 per request
client.changes(tech="Intercom", change="removed")
```

## Command line

```sh
realdata-techstack shopify.com --pretty
realdata-techstack stripe.com --native
realdata-techstack usage
```

## Costs and limits

* 1 lookup per URL. `usage()` uses no lookups. `changes()` uses 10 lookups per returned row.
* One request at a time per key; the client queues calls and retries `429` and server errors.
* Errors raise `RealDataError` with `status` and `code`. A missing key fails before any request is sent.

Docs, OpenAPI file, bulk jobs and the MCP server: https://realdatahq.com/docs/tech-stack-api?source=pypi

## License

MIT
