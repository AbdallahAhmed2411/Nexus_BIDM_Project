# Python Dashboard - Business Insights, Answers to Business Questions and Recommendations

**Project:** BIDM - ASOS Online Retail Analytics (synthetic data that mimics ASOS) | **Group 5 - Python Dashboard**
**Period:** 2024-01-01 to 2025-12-31 | **Currency:** GBP | **Stakeholders:** Sophie Bennett (Merchandising & Trading), Marcus Hale (Customer & Marketing)

All figures below were computed from the delivered files with the agreed KPI rules (revenue = Delivered lines only; Return Rate = Returned / (Delivered + Returned), Cancelled excluded) and re-checked by `tests/run_checks.py`. They reflect the full period unless a year is stated; the dashboard shows the same numbers and lets you filter.

## Headline numbers (full period)

| KPI | Value |
|---|---|
| Net Revenue | £534,751 (Gross £595,301 - Discounts £60,549) |
| Orders / Units | 8,145 / 15,429 |
| AOV | £65.65 |
| Return Rate | 22.4% (Returned value £183,689, equal to 34% of kept net revenue) |
| Discount Rate / Discounted share of lines | 10.2% / 36.5% |
| Active Customers / Repeat Customer Rate | 2,844 / 68.0% |
| Cancellation Rate | 3.7% |

## Dashboard 1 - Sophie Bennett (Merchandising & Returns)

**BQ1 - Revenue and seasonality.** Net revenue grew from £197.8k (2024) to £336.9k (2025), +70.3%, with orders up from 3,053 to 5,092 and AOV flat (£64.80 to £66.16), so growth is volume-driven. There is clear seasonality: Q4 is 36% of all revenue (£194k), November is the peak month in both years (£30.4k in 2024, £50.3k in 2025, roughly double an average month), January and July form secondary sale peaks, and February is the weakest month.

**BQ2 - Top categories and products.** Footwear is the largest category (£188.8k, 35% of revenue), followed by Menswear (£106.6k) and Womenswear (£75.5k); Beauty is smallest (£36.0k). Trainers (£107.6k) and Boots (£52.4k) lead the sub-categories. The top products are High Top Trainers (£33.6k), Suede Desert Boots (£27.1k) and Retro Runner Trainers (£19.7k).

**BQ3 - Returns.** Return rate varies sharply: Womenswear 38.9%, Footwear 26.9%, Menswear 20.1%, Activewear 18.5%, Accessories 9.3%, Beauty 5.7%. Dresses (43.8%), Jeans (35.7%) and Tops (34.9%) are the worst sub-categories; Wrap Mini Dress (49.0% over 252 lines) and Smock Sundress (48.5%) are the worst products with meaningful volume. In money terms Footwear loses the most (£75.2k returned) because of volume, followed by Womenswear (£52.4k). Two different problems: Womenswear is a rate problem (fit/style uncertainty), Footwear is a volume problem.

**BQ4 - Discounts.** Discounts cost 10.2% of gross sales; discounted lines are 36.5% of lines and bring 28% of net revenue. Return rate rises with discount depth: No discount 21.1%, Low 22.8%, Medium 24.9%, High 26.6% (+5.5 points between no discount and High). By exact discount percentage the pattern is noisy (for example 20% is 20.3%), so the band-level trend is the reliable message. Black Friday: November net revenue is about 2x an average month in both years, but November's return rate (22.3% in 2024, 24.1% in 2025) is close to the other months (23.0% and 21.8%), and only 47-48% of November lines carry a discount against 61-64% in January and 55-59% in July. The November peak is a volume effect, not the deepest discounting.

**BQ5 - Bundles (Association Rules, Apriori, items = sub-categories).** 33 rules; 25 are Strong, 4 Moderate and 4 Weak/chance-level (p > 0.05, ignore). Strongest pairs by lift: Skincare + Hair Care (3.50, 66 baskets), Boots + Jackets (2.80, 153), Hoodies + T-Shirts -> Trainers (2.72, confidence 48.6%, 87 baskets), Sandals + Sunglasses (2.35, 110), Trainers + Hoodies (2.32, the most frequent pair at 492 baskets), Leggings + Sports Tops (2.30, 249). Support is small for most rules (1-3% of baskets), so these are relative, not large-volume, opportunities.

**BQ10 (shared) - Return risk.** See below.

## Dashboard 2 - Marcus Hale (Customer & Market)

**BQ6 - Countries.** The United Kingdom is 39.6% of net revenue (£211.8k), the United States 21.3% (£114.1k), Germany 10.0%, France 7.7%, the other four markets 4-6% each. AOV is very similar everywhere (£63.59 Australia to £68.08 Spain), so market size, not basket value, explains the differences.

**BQ7 - Device and payment.** Mobile App is the best channel: highest revenue (£223.9k), highest AOV (£67.55) and the lowest return rate (18.8% vs 24.5% Desktop and 25.1% Mobile Web). Klarna is the problem payment method: 31.0% return rate against 21.0% for other methods (+10 points) and a 4.9% cancellation rate against 3.5%, with the same category mix as PayPal, so the gap is not explained by what Klarna customers buy. Klarna on Desktop or Mobile Web returns 34-35% of lines; Credit/Debit Card on the App returns 17.3%.

**BQ8 - Customer segments (K-Means on RFM, snapshot 2026-01-01).**

| Segment | Customers | Share of customers | Share of revenue | Avg orders | Avg days since last order |
|---|---|---|---|---|---|
| Champions | 560 | 18.7% | 45.8% | 6.3 | 47 |
| At-Risk Regulars | 814 | 27.1% | 31.0% | 3.0 | 234 |
| Promising / Recent | 529 | 17.6% | 13.3% | 2.1 | 36 |
| Lost / One-Time Buyers | 941 | 31.4% | 9.9% | 1.1 | 322 |
| No Delivered Orders | 156 | 5.2% | 0% | 0 | n/a |

Champions are under a fifth of customers but almost half of revenue (£437 per customer); the Lost / One-Time group is the largest by headcount and the smallest paying group.

**BQ9 - Repeat purchase.** 68.0% of customers placed two or more orders. At-Risk Regulars (814 customers, £165.5k historical revenue, about 8 months since their last order) are the largest recoverable value pool; Champions need protection because losing them costs far more than losing any other group.

## Return prediction (BQ10, both stakeholders)

On the held-out test split (3,207 lines, actual return rate 22.4%) the model has ROC-AUC 0.69, and at the file's threshold (about 0.24) flags 42% of lines with precision 33.5% and recall 63.1%. It is a useful ranking tool, not a precise one. The risk bands are well calibrated and monotonic: Low 12.6%, Medium 25.0%, High 41.3% actual return rate. Reviewing the riskiest 30% of lines catches 51% of real returns (lift 1.7x). Observed drivers on scored lines match the descriptive analysis (category, discount depth, Klarna payment, device). The model's own feature importance is in Group 2's Model_Evaluation_Report.

## Recommendations

1. **Attack Womenswear and Dresses returns first** (Sophie): size and fit guidance, better imagery/video, size-recommendation prompts on Dresses, Jeans and Tops; review the Wrap Mini Dress and Smock Sundress listings. Target: bring Womenswear below 30% and track it on the dashboard monthly.
2. **Add a quality/fit check for Footwear** (Sophie): it is 35% of revenue and the largest returned value (£75k). Even a 2-point drop in Footwear return rate recovers roughly £5k of kept revenue on this period's volume.
3. **Cap deep discounts** (Sophie): High-discount lines return 5.5 points more than undiscounted lines and sell at roughly half the AOV. Keep Medium/High discounts for clearance and for the November/January/July peaks, and test whether Low discounts keep the revenue lift without the return penalty.
4. **Launch bundles from the strongest, well-supported pairs** (Sophie): Trainers + Hoodies (+ T-Shirts), Boots + Jackets, Leggings + Sports Tops, Sandals + Sunglasses, Skincare + Hair Care. Run an A/B test; do not use the four weak rules.
5. **Treat Klarna as a risk channel** (Marcus/Sophie): test return-aware messaging (fit guidance, free-return conditions) or a confirmation step for high-risk Klarna lines; track Klarna return rate against the 21% benchmark.
6. **Push shoppers to the App** (Marcus): it earns the best AOV and the lowest return rate. App-install incentives and app-only early access to sales are the cheapest levers.
7. **Segment-based CRM** (Marcus): protect Champions (early access, loyalty, no blanket discounts); run a win-back journey for the 814 At-Risk Regulars; give Promising/Recent customers a second-purchase prompt within 30 days; keep Lost/One-Time activation cheap; investigate the 156 customers with only cancelled/returned orders before marketing to them.
8. **Use return risk operationally** (both): route High-risk lines (41% return rate) to proactive fit/quality messaging or pre-shipment checks rather than blocking orders, given the model's moderate precision. Re-train and re-evaluate before any automated decision.
9. **Plan around seasonality** (Sophie): stock and campaign capacity for Q4 (36% of revenue; November about 2x an average month) and the January/July sales; February is the natural window for full-price, low-risk activity.

## Caveats

- The data is synthetic; the +70% growth, the Klarna effect and similar patterns describe this dataset and should be validated on real data before decisions.
- Segments, rules and predictions are computed by Group 2 over the full history; the dashboard filters do not change them. Rule support is small, and the return model is moderate (AUC 0.69).
- Average rating uses all non-null ratings (46% of Delivered and 30% of Returned lines carry one); no rating exists for Cancelled lines.
- Money columns are used as stored in the warehouse extract. Re-computing discounts from `unit_price x quantity x discount_pct` gives £10.65 (0.002%) more net revenue because of per-line rounding; the stored values reconcile exactly with Group 2's segment totals.
