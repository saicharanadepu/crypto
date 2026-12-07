"""Shadow PostgreSQL adapter. Caller supplies a dedicated psycopg connection."""
import json

class RevisionConflict(RuntimeError):
    pass

def insert_trade(conn, asset, row):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("""INSERT INTO paper_trade_v2
                (setup_id,asset,timeframe,strategy,side,mode,status,filled,signal_close,payload)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
                ON CONFLICT (setup_id) DO NOTHING RETURNING revision""",
                (row["setup_id"],asset,row["timeframe"],row["strategy"],row["side"],
                 row["mode"],row["status"],row["filled"],row["signal_close"],
                 json.dumps(row,allow_nan=False)))
            result=cur.fetchone()
            if result is not None:
                return result[0]
            cur.execute("SELECT asset,payload,revision FROM paper_trade_v2 WHERE setup_id=%s",
                        (row["setup_id"],))
            existing=cur.fetchone()
            if existing is None or existing[0]!=asset or existing[1]!=row:
                raise RevisionConflict("Existing trade differs from import")
            return existing[2]

def update_trade(conn, row, expected_revision):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("""UPDATE paper_trade_v2 SET status=%s,filled=%s,
                payload=%s::jsonb,revision=revision+1,updated_at=now()
                WHERE setup_id=%s AND revision=%s AND status='PENDING'
                AND timeframe=%s AND strategy=%s AND side=%s AND mode=%s AND signal_close=%s
                RETURNING revision""",
                (row["status"],row["filled"],json.dumps(row,allow_nan=False),
                 row["setup_id"],expected_revision,row["timeframe"],row["strategy"],
                 row["side"],row["mode"],row["signal_close"]))
            result=cur.fetchone()
            if result is None:
                raise RevisionConflict("Stale revision, immutable identity mismatch or closed trade")
            return result[0]

def read_trade(conn, setup_id):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SELECT payload,revision FROM paper_trade_v2 WHERE setup_id=%s",(setup_id,))
            return cur.fetchone()
