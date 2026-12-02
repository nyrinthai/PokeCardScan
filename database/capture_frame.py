import argparse
from pathlib import Path

import cv2
import numpy as np
from card_geometry import rectify_card
from match_card import CatalogError
from paths import DATABASE_DIR, DEFAULT_DATABASE, DEFAULT_WEIGHTS
from recognition import InvalidFrameError, RecognitionError, Recognizer

def collect_corner(event, x, y, flags, points):
    if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
        points.append((x, y))
        print(f"Corner {len(points)}: ({x}, {y})")

def main():
    parser = argparse.ArgumentParser(description="Capture one webcam frame")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument(
        "output",
        type=Path,
        nargs="?",
        default=DATABASE_DIR / "webcam_frame.jpg",
    )
    args = parser.parse_args()

    try:
        recognizer = Recognizer(args.weights, args.database)
    except (CatalogError, RecognitionError) as error:
        parser.error(str(error))

    camera = cv2.VideoCapture(args.camera)
    try:
        if not camera.isOpened():
            raise SystemExit(f"Could not open camera {args.camera}")

        while True:
            success, frame = camera.read()
            if not success:
                raise SystemExit("Could not read a frame")

            cv2.imshow("PokeCardScan - Space: capture, Q: quit", frame)
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                return
            if key == ord(" "):
                break

        original_path = args.output.with_name(f"{args.output.stem}_original.png")
        if not cv2.imwrite(str(original_path), frame):
            raise SystemExit(f"Could not save {original_path}")
        print(f"Saved original frame to {original_path}")

        window = "Corners: TL, TR, BR, BL - Enter: confirm, R: reset, Esc: cancel"
        points = []
        result = recognizer.inspect_frame(frame, rank=False)
        if result.candidates:
            automatic = result.candidates[0]
            points.extend(automatic.corners.tolist())
            print("Automatic corners found. Enter: accept; R: select manually.")
        else:
            automatic = None
            print("No valid automatic corners. Click TL, TR, BR, BL; Enter: confirm.")
        cv2.namedWindow(window)
        cv2.setMouseCallback(window, collect_corner, points)

        while True:
            preview = frame.copy()
            for number, point in enumerate(points, start=1):
                point = tuple(np.rint(point).astype(int).tolist())
                cv2.circle(preview, point, 5, (0, 255, 0), -1)
                cv2.putText(preview, str(number), (point[0] + 8, point[1] + 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.imshow(window, preview)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                return
            if key == ord("r"):
                points.clear()
                automatic = None
            if key in (10, 13) and len(points) == 4:
                break

        try:
            frame = automatic.crop if automatic is not None else rectify_card(frame, points)
        except ValueError as error:
            raise SystemExit(str(error)) from error

        if not cv2.imwrite(str(args.output), frame):
            raise SystemExit(f"Could not save {args.output}")
        print(f"Saved {frame.shape[1]}x{frame.shape[0]} frame to {args.output}")

        matches = recognizer.rank_crop(frame)

        for rank, match in enumerate(matches[:5], start=1):
            distance, product_id, name, collector_number = match
            print(rank, name, collector_number, product_id, distance)
    except (CatalogError, InvalidFrameError, RecognitionError, cv2.error) as error:
        raise SystemExit(str(error)) from error
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
