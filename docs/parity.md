# TravelCanary comparison and acceptance

The reference is the local TitanSkies dashboard at b16cd15 with simulated observations. The deployed ba81273 version is a secondary reference. The comparison used a copied build and kept the TitanSkies checkout untouched. The TravelCanary baseline is the aviation-only fb1f227 reader with a research edition. The redesign retains the v1 reader at /legacy.

## Visual and interaction comparison

Use 320×568, 390×844, 430×932, 768×1024, 1280×800, 1440×900 and 1920×1080. Compare the closed page, evidence and explorer at each size. Check the status and support links at both ends of the page. On mobile, ensure the two values stay together, controls wrap, the newest trend is visible, earlier months remain reachable and downloads work by touch. Preserve focus and text equivalents at 200% zoom. Compare with the public production homepage separately. Retain screenshots outside the repository.

The previous TravelCanary page used a large framed introduction and route card. The new layout gives the two values, denominator, reporting caveat and evidence controls the first reading position. Shared tokens are local copies. The canvas is #07121b, body font is Inter, display font is Manrope, maximum reading width is 1060px and the comparison uses 67px numerals at desktop size. Canary yellow #ffda60 marks the first value and primary control. The second value uses #7ed9ed. Borders, focus indicators and labels carry meaning independently of color.

| TitanSkies interaction | TravelCanary interaction |
| --- | --- |
| Featured observation, time and coverage | Fixed WN 247 investigation, publication mode, latest available sources and freshness |
| Reported and calculated measurements | Arrival delay and sum of the five recorded causes |
| Pixel and measurement inspection | Original field disclosure, event buttons, clocks, zones and conditional interpretation |
| Check the Evidence | Source row, attribution arithmetic, rule, JSON and offline replay |
| Explore Scans and history | Explore Flights with keyboard and touch month chart, rates and accessible table |
| Select a scan and move through history | Filter and page flagged records, select, move to previous or next and copy the URL |
| Historical scan link | Edition-pinned flight and airline-month pages, with return to filtered results |
| NOAA file and provenance | BTS archive hash and CSV row, DOT report, source manifest and correction history |
| Reproduce checks | Flight JSON, monthly evidence, SMT-LIB, Lean and exact arithmetic replay |
| Missing or interrupted observation | Unavailable values remain gaps, and explorer retry retains the pinned edition |

## Performance and future checks

The prior full research object was 788,582 bytes. Forty local Node 24 reads had a median of 6.28 ms, a 95th percentile of 8.26 ms and a first read of 24.53 ms. After enriching 548 records, the 503-row study is about 1.13 MB. Its separate current summary is about 15 KB or 3.25 KB gzip. The full study is fetched on demand. Historical URLs still validate their complete edition. Hosted readers cache a single validated immutable edition per origin and process. Current pointers remain uncached. The website sends no visitor analytics.

Run scripts/verify with the isolated generated demo. Also run tests/e2e/v2.spec.ts against a full research or qualified edition. Exercise network interruption, a nonexistent edition, keyboard navigation, touch, browser back, empty results and exports. Record LCP, CLS, interaction timings and transferred bytes on a throttled mobile connection. Keep laboratory measurements separate from observed production results. Check the chronology, allocation, chart and table with a screen reader before approving a release. Automated accessibility checks cannot supply this approval.
