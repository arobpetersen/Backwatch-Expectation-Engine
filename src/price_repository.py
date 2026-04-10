from __future__ import annotations

import pandas as pd

from src.database import Database


class PriceRepository:
    def __init__(self, db: Database):
        self.db = db

    def get_forward_bars(self, ticker: str, trade_date: str, bars: int) -> pd.DataFrame:
        query = """
        SELECT date, open, high, low, close, volume
        FROM price_history
        WHERE ticker = ?
          AND date > ?
        ORDER BY date ASC
        LIMIT ?
        """
        with self.db.connect() as conn:
            return conn.execute(query, [ticker, trade_date, bars]).df()

    def get_prices_for_entry(self, ticker: str, trade_date: str, bars: int = 10) -> pd.DataFrame:
        return self.get_forward_bars(ticker, trade_date, bars)
