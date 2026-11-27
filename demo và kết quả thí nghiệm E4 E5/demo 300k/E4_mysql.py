from collections import Counter
import csv
from datetime import datetime
from getpass import getpass
import json
from pathlib import Path
import platform
from statistics import median
from time import perf_counter_ns
import mysql.connector

ROOT = Path(__file__).resolve().parent
QUERY = """SELECT status, created_at, total_amount FROM orders
WHERE status = 'completed' AND created_at >= '2026-06-01 00:00:00'
AND created_at < '2026-06-08 00:00:00'"""
COLUMNS = 'order_id customer_id status region created_at total_amount item_count payment_method shipping_address note'.split()

def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding='utf-8')

def save_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def run():
    user = input('MySQL user [root]: ').strip() or 'root'
    cn = mysql.connector.connect(host='127.0.0.1', port=3306, user=user,
                                 password=getpass('MySQL password: '), charset='utf8mb4')
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    out = ROOT / ('ket_qua_E4_MySQL_' + stamp)
    out.mkdir()
    database = 'e4_300k_' + stamp
    print('Database:', database, '| Ket qua:', out)
    try:
        cur = cn.cursor()
        cur.execute('SELECT VERSION(), @@innodb_buffer_pool_size')
        version, buffer_size = cur.fetchone()
        save_json(out/'environment.json', dict(database=database, mysql=version,
                  buffer_pool_bytes=buffer_size, os=platform.platform(), cpu=platform.processor(),
                  python=platform.python_version(), driver=mysql.connector.__version__, order=['A','B']))
        cur.execute('CREATE DATABASE ' + database + ' CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci')
        cn.database = database
        cur.execute((ROOT/'schema.sql').read_text(encoding='utf-8'))
        with (ROOT/'orders_300000.csv').open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != COLUMNS:
                raise ValueError('Sai cau truc CSV')
            rows = [tuple(row[c] for c in COLUMNS) for row in reader]
        expected = Counter((r[2], r[4], int(r[5])) for r in rows
                           if r[2]=='completed' and '2026-06-01' <= r[4] < '2026-06-08')
        print('Dang nap 300.000 don ...')
        for offset in range(0, len(rows), 1000):
            cur.executemany('INSERT INTO orders VALUES (' + ','.join(['%s']*10) + ')',
                            rows[offset:offset+1000])
        cn.commit()
        cur.execute('SELECT COUNT(*), SUM(total_amount) FROM orders')
        if cur.fetchone() != (300000,582312972000) or sum(expected.values()) != 1868:
            raise ValueError('Du lieu khong khop moc doi chieu')
        (out/'query.sql').write_text(QUERY, encoding='utf-8')
        timings, summary = [], []
        for label, ddl in [('A','CREATE INDEX idx_status_date ON orders(status,created_at)'),
                           ('B','ALTER TABLE orders DROP INDEX idx_status_date, ADD INDEX idx_status_date_amount(status,created_at,total_amount)')]:
            print('E4-' + label + ': 3 warm-up + 10 luot do')
            (out/f'index_{label}.sql').write_text(ddl, encoding='utf-8')
            cur.execute(ddl)
            cur.execute('ANALYZE TABLE orders')
            cur.fetchall()
            cur.execute('SHOW INDEX FROM orders')
            save_json(out/f'indexes_{label}.json',[dict(zip(cur.column_names,r)) for r in cur.fetchall()])
            samples = []
            for i in range(13):
                start = perf_counter_ns()
                cur.execute(QUERY)
                result = cur.fetchall()
                elapsed = (perf_counter_ns()-start)/1e6
                if Counter((s,str(t),int(v)) for s,t,v in result) != expected:
                    raise ValueError('Ket qua truy van khong trung CSV')
                if i >= 3:
                    samples.append(elapsed)
                    timings.append(dict(dbms='MySQL',N=300000,experiment='E4',config=label,
                                        run_no=i-2,elapsed_ms=elapsed,rows=len(result),valid=True))
            cur.execute('EXPLAIN '+QUERY)
            save_json(out/f'explain_{label}.json',[dict(zip(cur.column_names,r)) for r in cur.fetchall()])
            cur.execute('EXPLAIN ANALYZE '+QUERY)
            (out/f'analyze_{label}.txt').write_text('\n'.join(str(r[0]) for r in cur.fetchall()),encoding='utf-8')
            summary.append(dict(config=label,median_ms=median(samples),min_ms=min(samples),max_ms=max(samples),rows=len(result)))
            save_csv(out/'raw_timings.csv',timings)
            save_csv(out/'summary.csv',summary)
        from shutil import make_archive
        print('HOAN TAT. Gui tep:', make_archive(str(out),'zip',out))
    finally:
        cn.close()

if __name__ == '__main__':
    run()
