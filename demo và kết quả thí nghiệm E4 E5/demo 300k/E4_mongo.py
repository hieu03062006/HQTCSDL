import csv
import json
import platform
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from uuid import uuid4

import pymongo
from bson import json_util
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent
START = datetime(2026, 6, 1)
END = datetime(2026, 6, 8)
QUERY = {"status": "completed", "created_at": {"$gte": START, "$lt": END}}
PROJECTION = {"_id": 0, "status": 1, "created_at": 1, "total_amount": 1}

def key(row):
    return (row["status"], row["created_at"], row["total_amount"])

def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def write_json(path, data):
    path.write_text(json_util.dumps(data, indent=2), encoding="utf-8")

def load_source(collection):
    expected = Counter()
    batch = []
    count = total = 0
    with (ROOT / "orders_300000.mongo.jsonl").open(encoding="utf-8-sig") as stream:
        for line in stream:
            row = json_util.loads(line)
            batch.append(row)
            count += 1
            total += row["total_amount"]
            if row["status"] == "completed" and START <= row["created_at"] < END:
                expected[key(row)] += 1
            if len(batch) == 1000:
                collection.insert_many(batch)
                batch.clear()
    if batch:
        collection.insert_many(batch)
    if (count, total, sum(expected.values())) != (300000, 582312972000, 1868):
        raise ValueError("Sai du lieu nguon.")
    if collection.count_documents({}) != count:
        raise ValueError("Sai so document sau khi nap.")
    return expected

def main():
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid4().hex[:8]
    with MongoClient("mongodb://127.0.0.1:27017", serverSelectionTimeoutMS=5000) as client:
        client.admin.command("ping")
        db = client["e4_300k_" + stamp]
        orders = db.create_collection("orders")
        out = ROOT / ("ket_qua_MongoDB_" + stamp)
        out.mkdir()
        print("Database:", db.name, "| Thu muc:", out, flush=True)
        print("Dang nap 300.000 don ...", flush=True)
        expected = load_source(orders)
        write_json(out / "environment.json", dict(database=db.name,
                   mongodb=client.server_info()["version"], python=platform.python_version(),
                   driver=pymongo.version, platform=platform.platform(), cpu=platform.processor(),
                   order=["A","B"], warmups=3, measured=10))
        find = {"find":"orders", "filter":QUERY, "projection":PROJECTION}
        write_json(out / "query.json", find)
        timings, summary = [], []
        for variant, name, fields in [
            ("A","idx_status_date",["status","created_at"]),
            ("B","idx_status_date_amount",["status","created_at","total_amount"])
        ]:
            if variant == "B":
                orders.drop_index("idx_status_date")
            orders.create_index([(field,1) for field in fields],name=name)
            write_json(out / f"indexes_{variant}.json", list(orders.list_indexes()))
            print("E4-" + variant + ": 3 warm-up + 10 luot do", flush=True)
            samples = []
            for turn in range(13):
                start = perf_counter_ns()
                result = list(orders.find(QUERY, PROJECTION))
                elapsed = (perf_counter_ns() - start) / 1e6
                if Counter(map(key,result)) != expected:
                    raise ValueError("Ket qua truy van khong khop JSONL.")
                if turn >= 3:
                    samples.append(elapsed)
                    timings.append(dict(dbms="MongoDB",N=300000,experiment="E4",config=variant,
                                        run_no=turn-2,elapsed_ms=elapsed,rows=len(result),valid=True))
            plan = db.command("explain",find,verbosity="executionStats")
            write_json(out / f"explain_{variant}.json",plan)
            stats = plan["executionStats"]
            summary.append(dict(config=variant, median_ms=median(samples),min_ms=min(samples),
                                max_ms=max(samples),rows=stats["nReturned"],
                                keys_examined=stats["totalKeysExamined"],docs_examined=stats["totalDocsExamined"]))
            write_csv(out / "raw_timings.csv",timings)
            write_csv(out / "summary.csv",summary)
        from shutil import make_archive
        archive = make_archive(str(out),"zip",root_dir=out)
        print("HOAN TAT. Gui tep:",archive)

if __name__ == "__main__":
    main()
