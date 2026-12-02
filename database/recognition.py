from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO

from card_geometry import rectify_card
from match_agreement import MatchAgreement, REQUIRED_FRAMES
from match_card import match_card, read_references
from paths import DEFAULT_DATABASE, DEFAULT_WEIGHTS


class RecognitionError(RuntimeError):
    pass


class InvalidFrameError(ValueError):
    pass


RankedMatch = tuple[int, int, str, str]


@dataclass
class Candidate:
    index: int
    confidence: float
    corners: np.ndarray
    crop: np.ndarray
    matches: list[RankedMatch]


@dataclass
class FrameResult:
    detections: int
    detector_ms: float
    recognition_ms: float
    candidates: list[Candidate]


@dataclass
class ScanResult:
    status: str
    recognition_ms: float
    product_id: int | None = None
    name: str | None = None
    collector_number: str | None = None
    reason: str | None = None


def update_agreement(agreement, matches):
    if not matches:
        return agreement.update(None)
    distance, product_id, _, _ = matches[0]
    second_distance = matches[1][0] if len(matches) > 1 else None
    return agreement.update(product_id, distance, second_distance)


class Recognizer:
    def __init__(self, weights=DEFAULT_WEIGHTS, database=DEFAULT_DATABASE, *, confidence=0.25):
        if not 0 < confidence <= 1:
            raise RecognitionError("Confidence must be between 0 and 1")
        weights = Path(weights)
        if not weights.is_file():
            raise RecognitionError(f"Missing model weights: {weights}")
        read_references(database)
        try:
            self.model = YOLO(str(weights), task="pose")
        except Exception as error:
            raise RecognitionError(f"Could not load model weights {weights}: {error}") from error
        model_config = getattr(self.model.model, "yaml", None) or {}
        keypoint_shape = model_config.get("kpt_shape")
        if self.model.task != "pose" or (keypoint_shape and keypoint_shape[0] != 4):
            raise RecognitionError(f"Model must be a four-corner pose detector: {weights}")
        self.database = Path(database).resolve()
        self.confidence = confidence

    def rank_crop(self, crop):
        image = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        return match_card(image, self.database)

    def inspect_frame(self, frame, *, all_candidates=False, rank=True):
        started = perf_counter()
        if (not isinstance(frame, np.ndarray) or frame.dtype != np.uint8
                or frame.ndim != 3 or frame.shape[2] != 3 or not frame.size):
            raise InvalidFrameError("Expected a nonempty 8-bit BGR image")
        try:
            result = self.model.predict(frame, imgsz=480, conf=self.confidence,
                                        device="cpu", verbose=False)[0]
        except (IndexError, OSError, RuntimeError, ValueError, cv2.error) as error:
            raise RecognitionError(f"Detector failed: {error}") from error
        detector_ms = (perf_counter() - started) * 1000
        if result.boxes is None:
            raise RecognitionError("Model did not return pose detections")
        detections = len(result.boxes)
        candidates = []
        if detections:
            if result.keypoints is None:
                raise RecognitionError("Model did not return corner keypoints")
            corners = result.keypoints.xy.cpu().numpy()
            if corners.shape != (detections, 4, 2):
                raise RecognitionError("Model must return four corner keypoints per detection")
            scores = result.boxes.conf.cpu().numpy()
            indices = range(detections) if all_candidates else np.argsort(-scores, kind="stable")
            for index in indices:
                quad = corners[index]
                try:
                    crop = rectify_card(frame, quad)
                except ValueError:
                    continue
                candidates.append(Candidate(int(index), float(scores[index]), quad, crop,
                                            self.rank_crop(crop) if rank else []))
                if not all_candidates:
                    break
        return FrameResult(detections, detector_ms, (perf_counter() - started) * 1000, candidates)

    def scan(self, frames):
        """Recognize one short burst of decoded BGR frames from a single trigger."""
        agreement = MatchAgreement()
        recognition_ms = 0.0
        reason = "no_frames"
        for frame in frames:
            started = perf_counter()
            try:
                result = self.inspect_frame(frame)
            except InvalidFrameError:
                agreement.update(None)
                reason = "invalid_frame"
            else:
                matches = result.candidates[0].matches if result.candidates else []
                update_agreement(agreement, matches)
                if agreement.count == REQUIRED_FRAMES:
                    _, product_id, name, number = matches[0]
                    recognition_ms += (perf_counter() - started) * 1000
                    return ScanResult("match", recognition_ms, product_id, name, number)
                if not matches:
                    reason = "no_card"
                else:
                    reason = "insufficient_agreement" if agreement.count else "uncertain"
            recognition_ms += (perf_counter() - started) * 1000
        return ScanResult("retry", recognition_ms, reason=reason)
