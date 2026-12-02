import unittest

from match_agreement import MatchAgreement


class MatchAgreementTests(unittest.TestCase):
    def test_gap_seven_is_uncertain_and_gap_eight_qualifies(self):
        agreement = MatchAgreement()
        self.assertEqual(agreement.update(716466, 80, 87), "Uncertain")
        self.assertEqual((agreement.gap, agreement.count), (7, 0))
        self.assertEqual(agreement.update(716466, 80, 88), "Checking 1/3")
        self.assertEqual((agreement.gap, agreement.count), (8, 1))

    def test_stability_requires_three_consecutive_frames_after_each_reset(self):
        reset_frames = (
            ((716466, 80, 87), "Uncertain", 7),
            ((716466, 80), "Uncertain", None),
            ((None,), "No valid card detected", None),
        )
        for frame, reset_status, gap in reset_frames:
            with self.subTest(frame=frame):
                agreement = MatchAgreement()
                expected = ["Checking 1/3", "Checking 2/3", "Stable candidate", "Stable candidate"]
                self.assertEqual([agreement.update(716466, 80, 88) for _ in expected], expected)
                self.assertEqual(agreement.count, 3)
                self.assertEqual(agreement.update(*frame), reset_status)
                self.assertEqual((agreement.gap, agreement.count), (gap, 0))
                self.assertEqual([agreement.update(716466, 80, 88) for _ in expected], expected)

    def test_switching_products_restarts_agreement(self):
        agreement = MatchAgreement()
        agreement.update(716466, 80, 88)
        agreement.update(716466, 81, 89)
        self.assertEqual(agreement.update(716464, 78, 90), "Checking 1/3")
        self.assertEqual(agreement.update(716466, 80, 88), "Checking 1/3")
