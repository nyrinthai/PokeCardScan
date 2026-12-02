"""Evaluate duclvQ/tcg-card-detector (AGPL-3.0), revision 419633c."""
import argparse
import csv
import sys
from pathlib import Path
from statistics import median

import cv2
import numpy as np
from match_card import CatalogError
from paths import DATABASE_DIR, DEFAULT_DATABASE, DEFAULT_WEIGHTS
from recognition import InvalidFrameError, RecognitionError, Recognizer


def main():
    parser = argparse.ArgumentParser(description="Draw pretrained card-corner predictions")
    parser.add_argument("--directory", type=Path, default=DATABASE_DIR / "test_images")
    parser.add_argument("--output", type=Path, default=DATABASE_DIR / "detector_results")
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--confidence", type=float, default=0.25)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    if not 0 < args.confidence <= 1:
        parser.error("confidence must be between 0 and 1")
    paths = sorted(args.directory.glob("*_original.png"))
    if not paths:
        parser.error("no *_original.png images found")
    if args.output.resolve() == args.directory.resolve():
        parser.error("output must differ from the input directory")
    try:
        recognizer = Recognizer(args.weights, args.database, confidence=args.confidence)
        recognizer.inspect_frame(np.zeros((480, 640, 3), dtype=np.uint8), rank=False)
        args.output.mkdir(parents=True, exist_ok=True)
    except (CatalogError, RecognitionError, OSError) as error:
        parser.error(str(error))
    timings = []
    pipeline_timings = []
    with (args.output / "summary.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["image", "detections", "valid_quads", "detector_ms", "pipeline_ms", "corners", "matches"])
        for path in paths:
            frame = cv2.imread(str(path))
            try:
                result = recognizer.inspect_frame(frame, all_candidates=True)
            except InvalidFrameError:
                print(f"Skipping unreadable frame: {path}", file=sys.stderr)
                continue
            except (CatalogError, RecognitionError) as error:
                parser.exit(1, f"{path}: {error}\n")
            timings.append(result.detector_ms)
            pipeline_timings.append(result.recognition_ms)
            preview = frame.copy()
            quads = []
            rankings = []
            for candidate in result.candidates:
                quads.append(candidate.corners.tolist())
                matches = candidate.matches[:5]
                rankings.append(matches)
                crop_path = args.output / f"{path.stem}_card{candidate.index + 1}.png"
                if not cv2.imwrite(str(crop_path), candidate.crop):
                    parser.exit(1, f"Could not save {crop_path}\n")
                for rank, (distance, product_id, name, _) in enumerate(matches, 1):
                    print(f"  {rank}. {name} | product {product_id} | distance {distance}")
                pixels = np.rint(candidate.corners).astype(np.int32)
                cv2.polylines(preview, [pixels], True, (0, 255, 0), 2)
                for label, point in zip(("TL", "TR", "BR", "BL"), pixels):
                    location = tuple(map(int, point))
                    cv2.circle(preview, location, 4, (0, 255, 0), -1)
                    cv2.putText(preview, label, location, cv2.FONT_HERSHEY_SIMPLEX,
                                0.45, (0, 255, 0), 1)
                print(f"  candidate {candidate.index + 1}: confidence {candidate.confidence:.3f}")
            if not cv2.imwrite(str(args.output / path.name), preview):
                parser.exit(1, f"Could not save preview for {path}\n")
            writer.writerow([path.name, result.detections, len(quads), round(result.detector_ms, 2),
                             round(result.recognition_ms, 2), quads, rankings])
            print(f"{path.name}: {result.detections} detections, {len(quads)} valid quads, {result.detector_ms:.1f} ms")
    if not timings:
        parser.exit(1, "No readable frames to evaluate\n")
    print(f"CPU median: {median(timings):.1f} ms; previews and summary: {args.output}")
    print(f"Detection + rectification + matching median: {median(pipeline_timings):.1f} ms (excludes file I/O)")


if __name__ == "__main__":
    main()
