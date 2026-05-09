#!/usr/bin/env python3
"""Run SQL against the rai Snowflake connection. Usage: ./sf.py "SELECT 1" [--db DB] [--schema S]"""
import sys, argparse, snowflake.connector, json

def connect(db='ERICSSON_ONTOLOGY', schema='PUBLIC'):
    pat = open('/Users/piotrkraus/.snowflake/pat_token').read().strip()
    return snowflake.connector.connect(
        account='ajb85638',
        user='piotr.kraus@relational.ai',
        password=pat,
        role='ACCOUNTADMIN',
        warehouse='RAI_XS',
        database=db,
        schema=schema,
    )

def run(sql, db='ERICSSON_ONTOLOGY', schema='PUBLIC', fmt='table', max_col=80):
    conn = connect(db, schema)
    cur = conn.cursor()
    statements = [s.strip() for s in sql.split(';') if s.strip()]
    out = []
    for stmt in statements:
        cur.execute(stmt)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall() if cur.description else []
        out.append({'sql': stmt, 'columns': cols, 'rows': rows})
    cur.close(); conn.close()
    if fmt == 'json':
        print(json.dumps([{**o, 'rows': [list(map(str, r)) for r in o['rows']]} for o in out], default=str, indent=2))
        return
    for o in out:
        print(f"\n>>> {o['sql'][:200]}")
        if not o['columns']:
            print("(no result set)"); continue
        widths = [min(max_col, max(len(c), *([len(str(r[i])) for r in o['rows']] or [0]))) for i, c in enumerate(o['columns'])]
        def fmt_row(r): return ' | '.join(str(v)[:w].ljust(w) for v, w in zip(r, widths))
        print(fmt_row(o['columns']))
        print('-+-'.join('-' * w for w in widths))
        for r in o['rows']:
            print(fmt_row(r))
        print(f"({len(o['rows'])} rows)")

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('sql', nargs='?', help='SQL to run; if omitted reads stdin')
    ap.add_argument('--db', default='ERICSSON_ONTOLOGY')
    ap.add_argument('--schema', default='PUBLIC')
    ap.add_argument('--fmt', default='table', choices=['table', 'json'])
    ap.add_argument('--max-col', type=int, default=80)
    a = ap.parse_args()
    sql = a.sql if a.sql else sys.stdin.read()
    run(sql, a.db, a.schema, a.fmt, a.max_col)
