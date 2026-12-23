# Brand Storefronts & Vendor Pages

Golok Technology · Odoo 20 Community · 20.0.1.0.0

Give each brand its own catalogue and let your team curate vendor collections. A vendor page is a selection made by your store. Suppliers receive no accounts, selling rights or commissions. Changes to supplier prices and purchasing records do not select products.

## Install and grant access

Place `gt_brand_storefronts` on the addons path, restart Odoo, update the Apps list and clear the Apps filter. Search for the technical name and install it. Odoo installs eCommerce (`website_sale`) with its dependencies. Set each website's company and domain and check the system base URL before publishing.

In Settings, open the staff member's access rights and choose a Storefronts role. Storefront User can inspect brands and pages. Storefront Manager can maintain company brands, pages and campaigns. Shared Data Administrator can also maintain shared brands. Grant the appropriate Website configuration menu access and product editing rights separately. Enable the relevant companies in the company switcher.

## Set up a brand

1. Open Website → Configuration → Storefronts → Brands. Enter a name and code. Codes are trimmed and uppercased. Each company has its own namespace and shared brands have another. Add a logo and translated description suitable for customers.
2. On the product template choose Brand and save. All variants use that template. A company brand requires a matching product company. Use a shared brand for shared products.
3. For a batch, select templates in the product list and use Actions → Assign Brand. Check how many will change. Confirm replacement if any have a different brand. A product you cannot edit or an incompatible company blocks the batch.
4. Use the brand's Products button to inspect active templates you can read. The website count can be lower.

## Publish a page

Under Storefronts choose Brand Storefronts or Vendor Pages. Enter an internal name, website, public title and short URL slug such as `northstar`. Choose a brand or an internal vendor. On a vendor page select products in Collection. Only curated items qualify, and one product can appear in multiple collections.

Add a summary, cover and page description. On a brand page, enable **Show brand description** to use the shared text instead. A page logo overrides the brand logo. Review all customer-facing fields for private details. Use Featured and sequence to order the directories.

Use the SEO tab to set a title, description, social text and indexing preference. The cover or logo supplies the sharing image. Translate the public fields for each website language. Sign in on the destination domain to preview as a manager. Preview uses public product visibility. Links into the live shop leave the simulation.

Publish when ready. Add menu entries in the website menu editor for `/brands` and `/vendors`, or link directly to `/brands/northstar`. Each website needs its own page. Only one page per brand per website is allowed, including archived pages. First publication locks the slug, website, type and owner. Attaching campaigns also locks these fields. Keep the original page to reuse its address.

Unpublish to withdraw a page. Unpublish every affected page before archiving its brand. Restoring an archived record leaves publication off. Referenced brands cannot be deleted or transferred. Detach dependencies before changing ownership.

## Shop and promotions

Open Brands in the shop to select up to twelve brands. Combine selections with category, keyword and native filters. Clear brands keeps other filters. Storefront category totals reflect the collection before keyword filtering.

Membership updates on the next request. Archived, unpublished, non-saleable and out-of-scope products are excluded. Availability, variant selection, prices, discounts, taxes, cart and checkout follow the installed Odoo shop configuration.

Open Campaigns from the page or Storefronts menu. Select the page, enter start and end in your timezone, and add a headline, optional banner and button. Choose the product list, a visible category or an eligible product. Preview the campaign before enabling it. If a destination becomes unavailable the fallback points to the catalogue. Promotional copy does not apply a discount.

The start is inclusive and the end exclusive. Higher priority wins, then later start, then newer record. The schedule status alone does not guarantee display. The parent must be public and the campaign must win. Reload an open page to see a change. When the winner expires, the next eligible campaign or ordinary hero returns.

## Troubleshooting and maintenance

* **Page missing** — check the current website domain, eCommerce access, publication, active brand, company and normalized slug. For preview check your session, enabled companies and manager rights.
* **Missing product** — check the template brand or curated selection, sale eligibility, publication, website, category visibility and current filters. Test with a signed-out browser.
* **Old search result** — Odoo can cache sitemap XML for 12 hours. Crawlers and social networks refresh independently. Indexing is never guaranteed. Configure proxies to respect private, no-store responses.
* **Upgrade** — back up the database and filestore, test the update on a staging copy, then upgrade the installed module. Check URLs, campaign dates, permissions and a sample cart. Uninstall removes module configuration and brand associations. Reinstall does not restore them. Remove custom navigation links to retired pages.

[Request Demo](mailto:patelyash.gokul@gmail.com?subject=Schedule%20Demo%20-%20Brand%20Storefronts%20%26%20Vendor%20Pages&body=Hello%20Golok%20Technology%2C%0D%0A%0D%0AI%20would%20like%20to%20schedule%20a%20demonstration%20of%20Brand%20Storefronts%20%26%20Vendor%20Pages.) · [Support](mailto:patelyash.gokul@gmail.com?subject=Support%20-%20Brand%20Storefronts%20%26%20Vendor%20Pages) · patelyash.gokul@gmail.com
