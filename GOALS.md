# PokeCardScan goals

## Product goal

Help a wearer identify a physical English Pokémon card with smart glasses and get its latest available market price hands-free. The first hardware target is the Ray-Ban Meta Wayfarer Gen 2 with an iPhone. The glasses read a short result aloud and the phone shows the details. An in-lens view is a follow-on for display-equipped glasses.

## What already works

- The catalog tools import one English set at a time into SQLite, store prices by finish, download references under URL-based filenames, and generate 256-bit full-card perceptual hashes.
- The scanner detects four corners with a pretrained YOLO pose model, straightens the card, and ranks reference hashes. The capture tool also supports manual corners. The offline evaluator saves overlays, rectified crops, rankings, and timing measurements.
- The live scanner shows a stable candidate after three consecutive qualifying frames for the same product. A runner-up gap below 8 or a missing runner-up shows **Uncertain** and resets agreement. Pressing **S** with an expected label records scores for evaluation.
- Small live tests covered known matches, unknown guesses, and recovery after a low-gap frame. This establishes the workflow on the local setup. Accuracy and latency across a larger catalog and longer live sessions still need measurement.

## First release outcomes

- A wearer can trigger one scan from the glasses, hear the printing and latest available market price, and see the set, collector number, and price details on the paired phone.
- The price includes its source, currency, finish, and refresh time. If the phone loses connectivity, the last available price is marked as cached. If the finish is ambiguous, the phone shows the available finish-specific prices.
- An uncertain scan prompts the wearer to retry. Labeled webcam and glasses captures measure how often the scanner accepts the right card, accepts a wrong card, or withholds a result.
- The setup is reproducible from documented commands and model weights. Measure the time from triggering a scan to hearing the answer on the target hardware.

## Later scope

Potential follow-ons include continuous scanning with repeat suppression, an in-lens display, saved scans or a watchlist, and price history or alerts where the data source supports them. OBS can reuse the same result as an optional output. Custom detector training and automatic finish recognition depend on what field testing shows.

See [PLANS.md](PLANS.md) for implementation order and exit checks.
