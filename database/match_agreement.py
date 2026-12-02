MIN_MATCH_GAP = 8
REQUIRED_FRAMES = 3


class MatchAgreement:
    def __init__(self):
        self.previous_product = None
        self.count = 0
        self.gap = None

    def update(self, product_id, distance=None, second_distance=None):
        self.gap = second_distance - distance if second_distance is not None else None
        if product_id is None or self.gap is None or self.gap < MIN_MATCH_GAP:
            self.previous_product = None
            self.count = 0
            return "No valid card detected" if product_id is None else "Uncertain"

        if product_id == self.previous_product:
            self.count = min(self.count + 1, REQUIRED_FRAMES)
        else:
            self.count = 1
        self.previous_product = product_id
        if self.count == REQUIRED_FRAMES:
            return "Stable candidate"
        return f"Checking {self.count}/{REQUIRED_FRAMES}"
