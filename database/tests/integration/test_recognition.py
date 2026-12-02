import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np

from match_card import CatalogError, read_references
from paths import DATABASE_DIR
from recognition import InvalidFrameError, RecognitionError, Recognizer


class RecognitionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        self.database = folder / "catalog.sqlite3"
        self.weights = folder / "model.pt"
        self.weights.touch()
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executescript((DATABASE_DIR / "schema.sql").read_text(encoding="utf-8"))
            connection.execute("INSERT INTO sets VALUES (24722, 'Test', 'TEST', NULL, NULL)")
            connection.execute("INSERT INTO cards VALUES (716466, 24722, 'Marill', '067/128', 'Common')")
            connection.execute("INSERT INTO card_images VALUES (1, 716466, 'example.jpg')")
            connection.execute("INSERT INTO fingerprints VALUES (1, 'phash', 'full', ?)", (bytes(32),))
        self.frame = np.zeros((16, 16, 3), dtype=np.uint8)
        self.match = [(80, 716466, "Marill", "067/128"), (88, 716464, "Mew", "065/128")]
        self.model = MagicMock(task="pose", model=SimpleNamespace(yaml={"kpt_shape": [4, 3]}))
        detector = patch("recognition.YOLO", return_value=self.model)
        detector.start()
        self.addCleanup(detector.stop)
        self.recognizer = Recognizer(self.weights, self.database)

    def detections(self, corners, confidences):
        boxes = MagicMock()
        boxes.__len__.return_value = len(confidences)
        boxes.conf.cpu.return_value.numpy.return_value = np.array(confidences)
        keypoints = MagicMock()
        keypoints.xy.cpu.return_value.numpy.return_value = np.array(corners, dtype=np.float32)
        self.model.predict.return_value = [SimpleNamespace(boxes=boxes, keypoints=keypoints)]

    def test_best_valid_candidate_and_evaluator_share_geometry(self):
        small = [[1, 1], [4, 1], [6, 2], [3, 2]]
        valid = [[2, 2], [9, 2], [9, 12], [2, 12]]
        self.detections([valid[::-1], small, valid], [0.95, 0.70, 0.90])
        with patch.object(self.recognizer, "rank_crop", return_value=self.match):
            best = self.recognizer.inspect_frame(self.frame)
            all_cards = self.recognizer.inspect_frame(self.frame, all_candidates=True)
        self.assertEqual([candidate.index for candidate in best.candidates], [2])
        self.assertEqual([candidate.index for candidate in all_cards.candidates], [1, 2])
        self.assertGreaterEqual(all_cards.recognition_ms, all_cards.detector_ms)

    def test_bursts_reset_agreement_and_bad_frames_allow_retry(self):
        self.detections([[[1, 1], [8, 1], [8, 12], [1, 12]]], [0.9])
        with patch.object(self.recognizer, "rank_crop", return_value=self.match):
            self.assertEqual(self.recognizer.scan([self.frame] * 2).reason, "insufficient_agreement")
            self.assertEqual(self.recognizer.scan([self.frame]).reason, "insufficient_agreement")
            self.assertEqual(self.recognizer.scan([self.frame, None, self.frame, self.frame]).status,
                             "retry")
            self.assertEqual(self.recognizer.scan([None]).reason, "invalid_frame")
            result = self.recognizer.scan([None, *([self.frame] * 3)])
            self.assertEqual((result.status, result.product_id, result.collector_number),
                             ("match", 716466, "067/128"))
            self.assertGreater(result.recognition_ms, 0)
            with self.assertRaises(InvalidFrameError):
                self.recognizer.inspect_frame(np.zeros((16, 16), dtype=np.uint8))
        self.detections([], [])
        self.assertEqual(self.recognizer.scan([self.frame]).reason, "no_card")

    def test_gap_returns_retry_without_a_product(self):
        self.detections([[[1, 1], [8, 1], [8, 12], [1, 12]]], [0.9])
        runner_up = (82, 716464, "Mew", "065/128")
        with patch.object(self.recognizer, "rank_crop", return_value=[self.match[0], runner_up]):
            result = self.recognizer.scan([self.frame] * 3)
        self.assertEqual((result.status, result.reason, result.product_id), ("retry", "uncertain", None))

    def test_catalog_errors_describe_missing_uninitialized_and_empty_inputs(self):
        missing = self.database.with_name("missing.sqlite3")
        with self.assertRaisesRegex(CatalogError, "Missing catalog"):
            read_references(missing)
        self.assertFalse(missing.exists())
        missing.touch()
        with self.assertRaisesRegex(CatalogError, "Could not read catalog"):
            read_references(missing)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("DELETE FROM fingerprints")
        with self.assertRaisesRegex(CatalogError, "No reference fingerprints"):
            Recognizer(self.weights, self.database)

    def test_incompatible_and_missing_models_fail_clearly(self):
        with self.assertRaisesRegex(RecognitionError, "Missing model weights"):
            Recognizer(self.weights.with_name("missing.pt"), self.database)
        self.model.model.yaml = {"kpt_shape": [17, 3]}
        with self.assertRaisesRegex(RecognitionError, "four-corner pose detector"):
            Recognizer(self.weights, self.database)
        self.detections([[[1, 1], [8, 1], [8, 12], [1, 12]]], [0.9])
        self.model.predict.return_value[0].keypoints = None
        with self.assertRaisesRegex(RecognitionError, "did not return corner keypoints"):
            self.recognizer.scan([self.frame])
