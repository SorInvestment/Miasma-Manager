class Item:
    def __init__(self, name, quantity, reorder_at=5):
        self.name = name
        self.quantity = quantity
        self.reorder_at = reorder_at

    def is_low(self):
        return self.quantity <= self.reorder_at
