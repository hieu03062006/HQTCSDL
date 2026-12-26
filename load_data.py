# Nap du lieu vao database dbms_index_lab (MongoDB + MySQL) cho thi nghiem E1-E3
# Cach dung:  py -3 load_data.py 100000   hoac   py -3 load_data.py 300000
import csv, os, sys
from pathlib import Path
import pymongo, mysql.connector
from bson import json_util

N = sys.argv[1] if len(sys.argv) > 1 else "100000"
if N not in ("100000", "300000"):
    sys.exit("Chi ho tro 100000 hoac 300000")
ROOT = Path(__file__).resolve().parent
base = next(ROOT.glob("demo*E4 E5")) / f"demo {int(N)//1000}k"
DB = "dbms_index_lab"

print(f"[MongoDB] Dang nap {N} document ...", flush=True)
client = pymongo.MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
col = client[DB]["orders"]
col.drop()
batch = []
with open(base / f"orders_{N}.mongo.jsonl", encoding="utf-8-sig") as f:
    for line in f:
        if line.strip():
            batch.append(json_util.loads(line))
        if len(batch) == 5000:
            col.insert_many(batch); batch.clear()
if batch:
    col.insert_many(batch)
print("[MongoDB] So document:", col.count_documents({}))
client.close()

print(f"[MySQL] Dang nap {N} dong ...", flush=True)
cn = mysql.connector.connect(host="localhost", port=3306, user="root",
                             password=os.environ.get("MYSQL_PASSWORD", "73790508"))
cur = cn.cursor()
cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB} CHARACTER SET utf8mb4")
cur.execute(f"USE {DB}")
cur.execute("DROP TABLE IF EXISTS orders")
cur.execute((base / "schema.sql").read_text(encoding="utf-8"))
with open(base / f"orders_{N}.csv", encoding="utf-8-sig", newline="") as f:
    r = csv.reader(f); next(r); rows = list(r)
sql = "INSERT INTO orders VALUES (" + ",".join(["%s"] * 10) + ")"
for i in range(0, len(rows), 2000):
    cur.executemany(sql, rows[i:i + 2000])
cn.commit()
cur.execute("SELECT COUNT(*) FROM orders")
print("[MySQL] So dong:", cur.fetchone()[0])
cn.close()
print("NAP DU LIEU XONG.")
