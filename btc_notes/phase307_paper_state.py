"""Isolated paper-only ledger foundation. Caller owns transaction; no exchange calls."""
import json
class PaperState:
    def __init__(self,conn):
        self.conn=conn
    def initialize(self):
        self.conn.execute("""CREATE TABLE IF NOT EXISTS public.btc_phase307_paper_positions (
          portfolio TEXT NOT NULL, signal_id TEXT NOT NULL, configuration TEXT NOT NULL,
          state JSONB NOT NULL, opened_ms BIGINT NOT NULL, closed_ms BIGINT,
          revision BIGINT NOT NULL DEFAULT 0,
          PRIMARY KEY(portfolio,signal_id))""")
        self.conn.execute("""CREATE UNIQUE INDEX IF NOT EXISTS btc_phase307_one_active
          ON public.btc_phase307_paper_positions(portfolio) WHERE closed_ms IS NULL""")
    def open(self,portfolio,signal_id,configuration,state,opened_ms):
        if not portfolio or not signal_id or not configuration or opened_ms<=0:
            raise ValueError("invalid position identity")
        return self.conn.execute("""INSERT INTO public.btc_phase307_paper_positions
          (portfolio,signal_id,configuration,state,opened_ms)
          VALUES (%s,%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING
          RETURNING signal_id""",(portfolio,signal_id,configuration,json.dumps(state,allow_nan=False),opened_ms)).fetchone() is not None
    def active(self,portfolio):
        return self.conn.execute("""SELECT signal_id,configuration,state,opened_ms,revision
          FROM public.btc_phase307_paper_positions WHERE portfolio=%s AND closed_ms IS NULL""",(portfolio,)).fetchone()
    def update(self,portfolio,signal_id,revision,state,closed_ms=None):
        return self.conn.execute("""UPDATE public.btc_phase307_paper_positions
          SET state=%s::jsonb,closed_ms=%s,revision=revision+1
          WHERE portfolio=%s AND signal_id=%s AND revision=%s AND closed_ms IS NULL
          AND (%s::bigint IS NULL OR %s::bigint>=opened_ms)
          RETURNING revision""",(json.dumps(state,allow_nan=False),closed_ms,portfolio,signal_id,revision,closed_ms,closed_ms)).fetchone()
