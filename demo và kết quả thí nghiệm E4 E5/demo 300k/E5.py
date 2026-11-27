from pathlib import Path
import csv
import json
import getpass
import platform
import shutil
import statistics
import sys
import traceback
import uuid
from datetime import datetime
from time import perf_counter_ns, sleep

import mysql.connector
import pymongo
from bson import json_util
from pymongo.write_concern import WriteConcern

ROOT = Path(__file__).resolve().parent
N = 300000
TOTAL = 582312972000
INDEXES = {
    'idx_customer': [('customer_id', 1)],
    'idx_status_region_date': [('status', 1), ('region', 1), ('created_at', -1)],
    'idx_status_date_amount': [('status', 1), ('created_at', 1), ('total_amount', 1)]
}
VARIANTS = {'A': [], 'B': ['idx_customer'], 'C': list(INDEXES)}
IDS = {'_id': {'$gte': 1, '$lte': 5000}}
NEW = {'_id': {'$gt': N, '$lte': N + 1000}}

def record(path, row):
    new = not path.exists()
    with path.open('a', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)

def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding='utf-8')

def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

class My:
    name = 'MySQL'
    def __init__(self, conn, rows):
        self.conn = conn
        self.cur = conn.cursor()
        self.source = rows
        self.batch = [(r[0]+N, *r[1:]) for r in rows[:1000]]

    def prepare(self, table, indexes):
        self.t = table
        self.cur.execute((ROOT/'table.sql').read_text().replace('CREATE TABLE orders', 'CREATE TABLE '+table))
        self.insert_sql = f"INSERT INTO {table} VALUES (" + ','.join(['%s']*10) + ')'
        for i in range(0, N, 1000):
            self.cur.executemany(self.insert_sql, self.source[i:i+1000])
        self.conn.commit()
        for name in indexes:
            fields = ','.join(col + (' DESC' if d<0 else '') for col,d in INDEXES[name])
            self.cur.execute(f'CREATE INDEX {name} ON {table} ({fields})')
        self.cur.execute('ANALYZE TABLE '+table)
        self.cur.fetchall()
        self.cur.execute(f'SHOW INDEX FROM {table}')
        return [dict(zip(self.cur.column_names,r)) for r in self.cur.fetchall()]

    def storage(self):
        self.cur.execute('SELECT DATA_LENGTH,INDEX_LENGTH FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name=%s',(self.t,))
        data,idx = self.cur.fetchone()
        return dict(data_bytes=data, secondary_index_bytes=idx, total_index_bytes='', logical_bytes='', index_sizes='')

    def state(self):
        self.cur.execute(f'SELECT COUNT(*), SUM(total_amount), SUM(CASE WHEN order_id BETWEEN 1 AND 5000 THEN total_amount ELSE 0 END) FROM {self.t}')
        return tuple(map(int,self.cur.fetchone()))

    def write(self, op):
        if op=='INSERT':
            self.cur.executemany(self.insert_sql,self.batch)
        else:
            self.cur.execute(f'UPDATE {self.t} SET total_amount=total_amount+1000 WHERE order_id BETWEEN 1 AND 5000')
        n = self.cur.rowcount
        self.conn.commit()
        return n

    def restore(self, op):
        if op=='INSERT':
            self.cur.execute(f'DELETE FROM {self.t} WHERE order_id BETWEEN {N+1} AND {N+1000}')
        else:
            self.cur.execute(f'UPDATE {self.t} SET total_amount=total_amount-1000 WHERE order_id BETWEEN 1 AND 5000')
        n = self.cur.rowcount
        self.conn.commit()
        return n

class Mongo:
    name = 'MongoDB'
    def __init__(self, db, docs):
        self.db = db
        self.source = docs
        self.batch = [dict(d, _id=d['_id']+N) for d in docs[:1000]]

    def prepare(self, table, indexes):
        self.col = self.db.create_collection(table, write_concern=WriteConcern(w=1,j=True))
        for i in range(0,N,1000):
            self.col.insert_many(self.source[i:i+1000],ordered=True)
        for name in indexes:
            self.col.create_index(INDEXES[name],name=name)
        return list(self.col.list_indexes())

    def storage(self):
        print('Cho 65 giay de thu thong ke WiredTiger truoc khi ghi ...',flush=True)
        sleep(65)
        s = next(self.col.aggregate([{'$collStats':{'storageStats':{'scale':1}}}]))['storageStats']
        return dict(data_bytes=s['storageSize'], secondary_index_bytes=sum(v for k,v in s['indexSizes'].items() if k!='_id_'),
                    total_index_bytes=s['totalIndexSize'],logical_bytes=s['size'],index_sizes=json.dumps(s['indexSizes']))

    def state(self):
        r = next(self.col.aggregate([{'$group':{'_id':None,'n':{'$sum':1},'total':{'$sum':'$total_amount'},
            'part':{'$sum':{'$cond':[{'$and':[{'$gte':['$_id',1]},{'$lte':['$_id',5000]}]},'$total_amount',0]}}}}]))
        return r['n'],r['total'],r['part']

    def write(self, op):
        if op=='INSERT':
            return len(self.col.insert_many(self.batch,ordered=True).inserted_ids)
        return self.col.update_many(IDS,{'$inc':{'total_amount':1000}}).modified_count

    def restore(self, op):
        if op=='INSERT':
            return self.col.delete_many(NEW).deleted_count
        return self.col.update_many(IDS,{'$inc':{'total_amount':-1000}}).modified_count

def bench(engine, out, base, insert_sum):
    for cfg,indexes in VARIANTS.items():
        for op in ('INSERT','UPDATE'):
            label = f'{engine.name}_{cfg}_{op}'
            print(label, 'nap ban sach 300.000 don ...', flush=True)
            meta = engine.prepare(f'orders_{cfg.lower()}_{op.lower()}',indexes)
            save(out/(label+'_indexes.json'),meta)
            require(engine.state()==base,label+' initial state')
            if op=='INSERT':
                record(out/'storage.csv',dict(dbms=engine.name,N=N,config=cfg,**engine.storage()))
            n = 1000 if op=='INSERT' else 5000
            after = (N+n,TOTAL+insert_sum,base[2]) if op=='INSERT' else (N,TOTAL+5000000,base[2]+5000000)
            times = []
            for turn in range(13):
                start = perf_counter_ns()
                changed = engine.write(op)
                elapsed = (perf_counter_ns()-start)/1e6
                require(changed==n and engine.state()==after,label+' write verification failed')
                require(engine.restore(op)==n and engine.state()==base,label+' restore verification failed')
                if turn>=3:
                    times.append(elapsed)
                    record(out/'raw_timings.csv',dict(dbms=engine.name,N=N,config=cfg,operation=op,run=turn-2,
                        elapsed_ms=elapsed,changed=n,rows_per_second=n*1000/elapsed,valid=True))
            median = statistics.median(times)
            record(out/'summary.csv',dict(dbms=engine.name,N=N,config=cfg,operation=op,median_ms=median,
                min_ms=min(times),max_ms=max(times),throughput_at_median_rows_s=n*1000/median))
            print(label,'OK',flush=True)

def main(out):
    user=input('MySQL user [root]: ').strip() or 'root'
    password=getpass.getpass('MySQL password: ')
    name='e5_300k_'+out.name.split('ket_qua_E5_')[-1]
    with pymongo.MongoClient('mongodb://127.0.0.1:27017',serverSelectionTimeoutMS=5000) as mc, mysql.connector.connect(
            host='127.0.0.1',port=3306,user=user,password=password,charset='utf8mb4') as cn:
        mc.admin.command('ping')
        with (ROOT/'orders_300000.csv').open(encoding='utf-8-sig',newline='') as f:
            rows=[(int(r[0]),*r[1:]) for r in list(csv.reader(f))[1:]]
        with (ROOT/'orders_300000.mongo.jsonl').open(encoding='utf-8') as f:
            docs=[json_util.loads(line) for line in f]
        rows.sort(key=lambda r:r[0]); docs.sort(key=lambda d:d['_id'])
        require(len(rows)==len(docs)==N,'Sai kich thuoc')
        for i,(r,d) in enumerate(zip(rows,docs),1):
            require(r[0]==d['_id']==i and int(r[5])==d['total_amount'],'Sai ma hoac so tien')
        require(sum(int(r[5]) for r in rows)==TOTAL,'Sai tong tien')
        cur=cn.cursor()
        cur.execute("SELECT VERSION(),@@innodb_buffer_pool_size,@@innodb_flush_log_at_trx_commit,@@sync_binlog,@@log_bin")
        settings=dict(zip(cur.column_names,cur.fetchone()))
        db=mc[name]
        settings.update(mongodb=mc.server_info()['version'],database=name,platform=platform.platform(),
            cpu=platform.processor(),python=sys.version,pymongo=pymongo.version,mysql_connector=mysql.connector.__version__,
            write_concern={'w':1,'j':True},warmup=3,measured=10,order='MySQL then MongoDB; A,B,C; INSERT then UPDATE')
        save(out/'environment.json',settings)
        cur.execute('CREATE DATABASE '+name+' CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci')
        cn.database=name
        cur.execute('SET SESSION information_schema_stats_expiry=0')
        base=(N,TOTAL,sum(int(r[5]) for r in rows[:5000]))
        insert_sum=sum(int(r[5]) for r in rows[:1000])
        for engine in (My(cn,rows),Mongo(db,docs)):
            bench(engine,out,base,insert_sum)
    print('HOAN TAT. Gui tep:',shutil.make_archive(str(out),'zip',out))

if __name__=='__main__':
    out=ROOT/('ket_qua_E5_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])
    out.mkdir()
    try:
        main(out)
    except Exception:
        (out/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
        raise
