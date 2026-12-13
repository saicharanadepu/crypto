"""BTC futures orderflow storage; caller owns connection and transaction."""
class PostgresOrderFlowStore:
    def __init__(self, conn):
        self.conn = conn

    def initialize(self):
        self.conn.execute("""CREATE TABLE IF NOT EXISTS public.btc_orderflow_minute_v1 (
            minute BIGINT PRIMARY KEY,
            buy DOUBLE PRECISION NOT NULL CHECK (buy >= 0),
            sell DOUBLE PRECISION NOT NULL CHECK (sell >= 0),
            notional DOUBLE PRECISION NOT NULL CHECK (notional >= 0),
            trade_count BIGINT NOT NULL CHECK (trade_count > 0))""")

    def save(self, flow):
        rows = [(m,b.buy,b.sell,b.notional,b.count)
                for m,b in flow.buckets.items()
                if b.complete and m < flow.current]
        if rows:
            with self.conn.cursor() as cur:
                cur.executemany("""INSERT INTO public.btc_orderflow_minute_v1
                    (minute,buy,sell,notional,trade_count) VALUES (%s,%s,%s,%s,%s)
                    ON CONFLICT (minute) DO NOTHING""", rows)
        return len(rows)

    def read(self, start, end):
        if end <= start:
            raise ValueError("invalid minute interval")
        rows = self.conn.execute("""SELECT minute,buy,sell,notional,trade_count
            FROM public.btc_orderflow_minute_v1
            WHERE minute >= %s AND minute < %s ORDER BY minute""",
            (start,end)).fetchall()
        if len(rows) != end-start:
            return None
        return rows
