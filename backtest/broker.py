class MockBroker:
    def __init__(self, data):
        self.data = data
        self.index = 0

    def get_quote(self, symbol):
        """
        Returns the current quote for the given symbol.
        """
        if self.index < len(self.data):
            quote = self.data.iloc[self.index]
            self.index += 1
            return {symbol: {'last_price': quote['last_price']}}
        else:
            return None

    def place_order(self, symbol, quantity, price, transaction_type, order_type, variety, exchange, product, tag):
        """
        Simulates placing an order.
        """
        return "mock_order_id"
