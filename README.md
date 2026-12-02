# PokeCardScan

Identify English Pokémon trading cards from photos or a webcam using a local SQLite catalog, 256-bit perceptual hashes, and YOLO card-corner detection.

## Features

- Import card metadata and market prices by finish from TCGTracking.
- Download reference images and generate or verify fingerprints.
- Rank the five closest matches for a cropped photo.
- Capture cards with automatic or manual corner selection and perspective correction.
- Scan live video with three-frame candidate stabilization.
- Evaluate saved frames with annotated images, card crops, and timing reports.

Detection and matching run locally on the CPU after the catalog is prepared.

## Setup

Use Python 3.12 (the development environment), `pip`, and internet access for installation and catalog preparation. Webcam tools also require a camera and a desktop display.

From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r database/requirements.txt
cd database
```

On macOS/Linux, create the environment with `python3.12 -m venv .venv` and activate it with `source .venv/bin/activate`.

[requirements.txt](database/requirements.txt) pins ImageHash, Pillow, OpenCV, and Ultralytics. NumPy is supplied through these dependencies; SQLite uses Python's standard library.

### Install the detector checkpoint

The detector uses `card_pose_yolov8n.pt` from `duclvQ/tcg-card-detector` on Hugging Face at revision `419633c3986296bf2e3df93ce94d28b1a3fb965d`. The model is licensed under AGPL-3.0 and predicts corners in **top-left → top-right → bottom-right → bottom-left** order. [Download checkpoint](https://huggingface.co/duclvQ/tcg-card-detector/resolve/419633c3986296bf2e3df93ce94d28b1a3fb965d/card_pose_yolov8n.pt) · [Pinned model card](https://huggingface.co/duclvQ/tcg-card-detector/blob/419633c3986296bf2e3df93ce94d28b1a3fb965d/README.md)

Create `database/models/` and save the file there. From `database/`, run `Get-FileHash models/card_pose_yolov8n.pt -Algorithm SHA256` in PowerShell and compare the result with `7a076c3dc143a210c49d63c3776b5e22b7394ba6f97c1b5c705608ee21587fe6` before running the detector.

### Prepare the catalog

The examples run from `database/`. CLI defaults point into `database/` regardless of where you launch a script. For example, from the repository root, run `python database/import_set.py 24722`. Explicit relative paths such as `--database other.sqlite3` still resolve from your current directory. The local catalog uses TCGTracking set `24722` (`ME: 30th Celebration`).

```powershell
python import_set.py 24722
python download_images.py 24722
python generate_fingerprints.py 24722
```

This creates `catalog.sqlite3`, downloads references to `images/`, and stores fingerprints. Code cards are excluded. Repeat for additional sets, or verify existing data:

```powershell
python download_images.py 24722 --verify-only
python generate_fingerprints.py 24722 --verify-only
```

Reimporting replaces the set's prices and invalidates fingerprints when image URLs change. Rerun downloads and fingerprint generation afterward; back up the database if you need old prices.

## Usage

### Match a photo

```powershell
python match_card.py path/to/cropped_card.jpg
```

Use an upright, closely cropped full-card image; this command does not correct perspective. Output lists rank, name, collector number, product ID, and hash distance. Lower distances mean closer matches.

### Capture a card

```powershell
python capture_frame.py --camera 0
```

Press **Space** to capture, then **Enter** to accept detected corners. For manual selection, press **R**, click **top-left → top-right → bottom-right → bottom-left**, and press **Enter**. **Q** quits.

Pressing **Esc** during corner selection keeps the original PNG and exits before writing a new corrected image.

Completing the capture saves `webcam_frame_original.png` and the corrected `webcam_frame.jpg`, then prints five matches.

### Scan live

```powershell
python scan_live.py --camera 0
```

Press **Q** or **Esc**, or close the window, to stop. Change `--camera` for another device.

**Distance** counts how many of the 256 hash bits differ between the captured card and a catalog reference. Lower means a closer match. The **gap** is the runner-up's distance minus the best distance. For example, a best distance of 64 and a runner-up distance of 92 give a gap of 28. The gap describes how clearly the winner beat the next catalog result. An out-of-catalog card can still produce a large gap if one reference happens to be much closer than the others.

- A gap below **8**, or a missing runner-up, shows **Uncertain** and resets agreement. The preview still shows the scores.
- A gap of **8 or higher** qualifies. Three consecutive qualifying frames with the same product show **Stable candidate**. Switching products restarts agreement at one frame, and losing detection clears it.

To collect labeled observations, pass the actual product ID for a known card from `database/`. For example, 716466 is Marill.

```powershell
python scan_live.py --expected 716466
```

For a card absent from the catalog, use `unknown`. The example below writes to a separate local log.

```powershell
New-Item -ItemType Directory -Force local
python scan_live.py --expected unknown --log local/unknown_test.csv
```

Click the preview and press **S** to append the current observation. The default log is `database/match_observations.csv`. Use `--log` to choose another file. The row records the expected label, best candidate, both distances, gap, agreement count, and whether the candidate matches the expected product. An uncertain guess can still be logged with agreement zero. If there is no candidate or expected label, **S** skips the save. Restart with a new label when you switch cards.

### Evaluate saved frames

Place `*_original.png` frames in `test_images/`:

```powershell
python evaluate_detector.py --directory test_images --output detector_results
```

Produces annotated images, corrected crops, and `summary.csv` with rankings and CPU timings. `pipeline_ms` measures detection, rectification, and matching before rendering or writing files. Older reports omitted rectification from the total. Unreadable images are skipped with a message. Capture and evaluation overwrite outputs with matching filenames.

### Recognize a burst without a camera window

From Python code in `database/`, instantiate `recognition.Recognizer` once with the default catalog and weights or explicit paths. Pass a short burst of decoded 8-bit BGR images from one trigger to `recognizer.scan(frames)`. Each call starts with fresh agreement. A `match` result includes the product ID, name, and collector number. A `retry` result includes the reason, such as `uncertain`, `no_card`, `invalid_frame`, or `insufficient_agreement`. `recognition_ms` measures the work on the supplied frames. Measure capture and transfer separately. Model and catalog failures raise `RecognitionError` and `CatalogError` respectively.

All tools accept `--database`. Download and fingerprint tools accept `--directory`. Camera and evaluation tools accept `--weights`. Use each script's `--help` for options.

### Repeat the scanner checks

From `database/`, run the scanner-rule tests with Python’s standard library. They use synthetic rankings and need no camera, catalog, or model weights.

```powershell
python -m unittest discover -s tests -v
```

After installing the dependencies, run `python -m unittest discover -s tests/integration -v` from `database/` to test the headless recognizer with simulated detector output and a temporary catalog.

For the saved-frame check, prepare only set `24722` in the catalog and install the pinned detector. From `database/`, create the ignored `test_images/phase1/` directory and prepare the two local examples.

1. **Known card.** Copy `test_images/automatic_test4_original.png` to `test_images/phase1/marill_original.png`.
2. **Out-of-catalog card.** Open `test_images/mew.jpg` and apply the orientation saved in the photo. Resize it to fit within 400 × 400 pixels while preserving its proportions, then add a 60-pixel black border on all sides. Save it as `test_images/phase1/mew_vmax_original.png`.

If you use a different out-of-catalog card, choose a printing absent from set `24722`. After running the evaluator, check that it found one valid card crop and that the runner-up’s distance is fewer than 8 bits above the best match. The live scanner reports that result as **Uncertain**.

```powershell
python evaluate_detector.py --directory test_images/phase1 --output detector_results/phase1
```

Compare the first two ranks for each frame with the expected outcome. For the local baseline, both frames produced one valid card crop.

| Local example | Expected result | Baseline distances |
| --- | --- | --- |
| `marill_original.png` | Marill, product `716466`, ranks first with a gap of at least 8 | 84 and 98, gap 14 |
| `mew_vmax_original.png` | The out-of-catalog Mew VMAX photo with a border added produces a gap below 8, which the live scanner treats as **Uncertain** | 106 and 108, gap 2 |

The evaluator reports rankings for individual frames. The scanner-rule tests verify when a qualifying candidate becomes stable across frames. If a different photo of an out-of-catalog card produces a gap of 8 or more, record that result and use a low-gap frame to check withholding.

## Folder structure

```text
PokeCardScan/
├── README.md
├── .gitignore
└── database/
    ├── requirements.txt         # Dependencies
    ├── schema.sql               # SQLite schema
    ├── import_set.py            # Catalog and price import
    ├── download_images.py       # Reference download/verification
    ├── generate_fingerprints.py # Fingerprint generation/verification
    ├── match_card.py            # Shared matcher and photo CLI
    ├── card_geometry.py         # Corner validation and rectification
    ├── capture_frame.py         # Interactive webcam capture
    ├── scan_live.py             # Continuous scanning
    ├── evaluate_detector.py     # Saved-frame evaluation
    ├── catalog.sqlite3          # Local database
    ├── images/                  # Reference images
    ├── models/                  # Model weights
    ├── test_images/             # Evaluation inputs
    └── detector_results/        # Evaluation outputs
```

Git ignores the local database, reference images, model weights, default webcam captures, default scan log, and evaluation inputs and results. Use `database/local/` for saved glasses frames, custom capture filenames, logs, and evaluation outputs.

## License

No project license has been specified. Third-party dependencies, model
weights, artwork, and data remain subject to their respective licenses.
