import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from match_agreement import MatchAgreement
from match_card import CatalogError
from paths import DATABASE_DIR, DEFAULT_DATABASE, DEFAULT_WEIGHTS
from recognition import InvalidFrameError, RecognitionError, Recognizer, update_agreement


def main():
    parser = argparse.ArgumentParser(description="Continuously detect and match card candidates")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--expected", help="Expected product ID, or 'unknown' for a card outside the catalog")
    parser.add_argument("--log", type=Path, default=DATABASE_DIR / "match_observations.csv")
    args = parser.parse_args()
    if args.expected is not None and args.expected != "unknown":
        try:
            expected_id = int(args.expected)
        except ValueError:
            parser.error("expected must be a positive product ID or 'unknown'")
        if expected_id <= 0:
            parser.error("expected must be a positive product ID or 'unknown'")
        args.expected = str(expected_id)
    try:
        recognizer = Recognizer(args.weights, args.database)
    except (CatalogError, RecognitionError) as error:
        parser.error(str(error))
    camera = cv2.VideoCapture(args.camera)
    window = "PokeCardScan - S: log observation, Q: quit"
    agreement = MatchAgreement()
    try:
        if not camera.isOpened():
            raise SystemExit(f"Could not open camera {args.camera}")
        while True:
            success, frame = camera.read()
            if not success:
                raise SystemExit("Could not read a frame")
            result = recognizer.inspect_frame(frame)
            preview = frame.copy()
            matches = []
            observation = None
            if result.candidates:
                candidate = result.candidates[0]
                matches = candidate.matches
                points = np.rint(candidate.corners).astype(np.int32)
                cv2.polylines(preview, [points], True, (0, 255, 0), 2)
            status = update_agreement(agreement, matches)
            if matches:
                distance, product_id, name, _ = matches[0]
                second_distance = matches[1][0] if len(matches) > 1 else None
                gap = str(agreement.gap) if agreement.gap is not None else "N/A"
                if agreement.count:
                    lines = [f"{status}: {name}",
                             f"Product: {product_id} | distance: {distance}/256 | gap: {gap}"]
                else:
                    lines = [status, f"Distance: {distance}/256 | gap: {gap}"]
                observation = [
                    datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                    args.expected, product_id, name, distance, second_distance,
                    agreement.gap, agreement.count,
                    str(product_id) == args.expected if args.expected is not None else None,
                ]
            else:
                lines = [status]
            for row, text in enumerate(lines):
                location = (10, 25 + row * 25)
                cv2.putText(preview, text, location, cv2.FONT_HERSHEY_SIMPLEX,
                            0.5, (0, 0, 0), 3)
                cv2.putText(preview, text, location, cv2.FONT_HERSHEY_SIMPLEX,
                            0.5, (255, 255, 255), 1)
            cv2.imshow(window, preview)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                return
            if key == ord("s"):
                if args.expected is None:
                    print("Not saved: restart with --expected PRODUCT_ID or --expected unknown")
                elif observation is None:
                    print("Not saved: no valid card candidate in this frame")
                else:
                    try:
                        with args.log.open("a", newline="", encoding="utf-8") as file:
                            writer = csv.writer(file)
                            if file.tell() == 0:
                                writer.writerow(["timestamp_utc", "expected", "predicted_product_id",
                                                 "name", "distance", "second_distance", "gap",
                                                 "agreement", "correct"])
                            writer.writerow(observation)
                        print(f"Saved observation to {args.log}: product {product_id}, gap {gap}")
                    except OSError as error:
                        print(f"Could not save observation: {error}")
            if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                return
    except (CatalogError, InvalidFrameError, RecognitionError) as error:
        raise SystemExit(str(error)) from error
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
