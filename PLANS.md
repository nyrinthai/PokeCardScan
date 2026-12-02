# PokeCardScan implementation plan

The webcam scanner is the development and test bench for the [smart-glasses product](GOALS.md). The first wearable milestone is one card scanned from the glasses, correctly identified, and priced aloud.

## Phase 1 — Make the baseline reproducible

- [x] Bring the README in line with `scan_live.py`. Document **Uncertain**, the gap of 8, three-frame agreement, and labeled CSV logging.
- [x] Document the exact detector checkpoint source, revision, filename, and license. Verify setup in a clean environment and keep model weights, webcam captures, and generated results local by default.
- [x] Turn a small set of saved, labeled examples into a repeatable check. Reuse the current evaluator and logs where they fit. Verify the cutoff boundary, missing runner-up, loss of detection, and stable → uncertain → stable transitions.

**Exit check** — A clean setup can prepare and verify one set, reproduce a known identification and an unknown rejection, and follow the documented controls.

## Phase 2 — Prove the glasses-to-scanner connection

- Use Meta’s iOS Wearables Device Access Toolkit camera sample to verify frame access on the paired Wayfarer Gen 2. Verify that the companion app can play a short spoken result through the glasses.
- Start with an explicit scan trigger and send captured frames to the existing Python scanner on the local network. Reuse corner detection, rectification, and matching. Check how the uncertainty rule behaves with glasses footage.
- Return the catalog identity or a short retry prompt to the phone. Measure capture and transfer time separately from recognition so we know where delays come from.

**Exit check** — A known card captured from the glasses is correctly identified and spoken back through the glasses. An uncertain result prompts a retry.

## Phase 3 — Return the latest available market price

- Resolve each stable `product_id` against SQLite and reuse the existing importer for price refreshes. Verify what freshness the source can provide, then refresh on demand or when the cached price ages out.
- Speak a concise result and show the source, currency, finish, and refresh time on the phone. List available finishes when the scan cannot distinguish them. Distinguish missing prices from zero prices and mark cached results during connection loss.
- Test stale and fresh quotes, multiple finishes, missing prices, and source outages. Clear the old price when a new scan begins so it cannot be mistaken for the next card’s price.

**Exit check** — Scan one card from the glasses, hear the correct printing and price, and verify the quote details on the phone. A failed refresh surfaces a clearly labeled cached price or an unavailable result.

## Phase 4 — Validate in real use

- Expand to a few English sets and collect fresh glasses captures covering similar printings, unknown cards, empty scenes, glare, tilt, and movement.
- Record correct results, wrong results, withheld matches, and misses. Adjust the gap rule or add a distance limit only when fresh captures support the change.
- Measure time to the spoken result as the catalog grows. Only cache reference hashes in memory or move recognition onto the phone if measurements identify a bottleneck. Document the supported hardware and a short setup test.

**Exit check** — Document accuracy and time to the spoken result for the supported setup and verify the scan, retry, and price fallback flows in realistic conditions.

## After the first wearable release

Consider continuous scanning with repeat suppression, an in-lens view for compatible glasses, saved scans or a watchlist, and optional OBS output. Add price history or alerts once a source supports them.
