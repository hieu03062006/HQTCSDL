import os
import csv
import time
import json
import platform
import statistics
from datetime import datetime, timezone 
import pymongo
import mysql.connector

N_SCALE = 300000
DB_NAME = "dbms_index_lab"
MONGO_URI = "mongodb://localhost:27017/"
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": os.environ.get("MYSQL_PASSWORD", "73790508"),
    "database": DB_NAME,
}

OUT_DIR = "results/E1_E2_E3"
EXPLAIN_DIR = os.path.join(OUT_DIR, "explain")
os.makedirs(EXPLAIN_DIR, exist_ok=True)

DT_START = datetime(2026, 6, 1, 0, 0, 0, tzinfo=timezone.utc)
DT_END = datetime(2026, 6, 8, 0, 0, 0, tzinfo=timezone.utc)
SQL_START = "2026-06-01 00:00:00"
SQL_END = "2026-06-08 00:00:00"

# Số bản ghi đối chứng cho N = 300.000 (Bảng 4.6)
EXPECTED_ROWS_300K = {"E1": 9, "E2": 587, "E3": 100}

# Ma trận cấu hình chỉ mục E1 - E3 (Bảng 4.7 & 4.8)
VARIANTS = [
    {
        "exp": "E1", "cfg": "A", "op": "E1_query",
        "indexes": []
    },
    {
        "exp": "E1", "cfg": "B", "op": "E1_query",
        "indexes": [("idx_customer", [("customer_id", 1)], "customer_id ASC")]
    },
    {
        "exp": "E2", "cfg": "A", "op": "E2_query",
        "indexes": [("idx_status", [("status", 1)], "status ASC")]
    },
    {
        "exp": "E2", "cfg": "B", "op": "E2_query",
        "indexes": [("idx_status_region_date", [("status", 1), ("region", 1), ("created_at", -1)], "status ASC, region ASC, created_at DESC")]
    },
    {
        "exp": "E3", "cfg": "A", "op": "E3_query",
        "indexes": [("idx_status_region_date", [("status", 1), ("region", 1), ("created_at", -1)], "status ASC, region ASC, created_at DESC")]
    },
    {
        "exp": "E3", "cfg": "B", "op": "E3_query",
        "indexes": [("idx_date_status_region", [("created_at", -1), ("status", 1), ("region", 1)], "created_at DESC, status ASC, region ASC")]
    },
]

# ================= QUẢN LÝ INDEX =================
def reset_mongo_indexes(col, indexes):
    col.drop_indexes()  # Xóa toàn bộ secondary index, giữ lại _id_
    for name, keys, _ in indexes:
        col.create_index(keys, name=name)

def reset_mysql_indexes(cur, indexes):
    cur.execute("SHOW INDEX FROM orders")
    existing = {row[2] for row in cur.fetchall() if row[2] != "PRIMARY"}
    for idx_name in existing:
        cur.execute(f"DROP INDEX `{idx_name}` ON orders")
    for name, _, sql_cols in indexes:
        cur.execute(f"CREATE INDEX `{name}` ON orders ({sql_cols})")
    cur.execute("ANALYZE TABLE orders")
    cur.fetchall()

# ================= THỰC THI TRUY VẤN =================
def run_mongo_query(col, exp):
    if exp == "E1":
        cursor = col.find({"customer_id": 15423}, {"_id": 1, "customer_id": 1, "total_amount": 1})
    elif exp == "E2":
        cursor = col.find(
            {"status": "completed", "region": "Hanoi", "created_at": {"$gte": DT_START, "$lt": DT_END}},
            {"_id": 1, "status": 1, "region": 1, "created_at": 1}
        )
    elif exp == "E3":
        cursor = col.find(
            {"status": "completed", "region": "Hanoi"},
            {"_id": 1, "status": 1, "region": 1, "created_at": 1}
        ).sort("created_at", -1).limit(100)
    return list(cursor)

def run_mysql_query(cur, exp):
    if exp == "E1":
        cur.execute("SELECT order_id, customer_id, total_amount FROM orders WHERE customer_id = 15423")
    elif exp == "E2":
        cur.execute(
            "SELECT order_id, status, region, created_at FROM orders "
            "WHERE status = 'completed' AND region = 'Hanoi' AND created_at >= %s AND created_at < %s",
            (SQL_START, SQL_END)
        )
    elif exp == "E3":
        cur.execute(
            "SELECT order_id, status, region, created_at FROM orders "
            "WHERE status = 'completed' AND region = 'Hanoi' ORDER BY created_at DESC LIMIT 100"
        )
    return cur.fetchall()

# ================= LƯU EXPLAIN RAW =================
def save_mongo_explain(db, exp, cfg):
    queries = {}
    if exp == "E1":
        queries["main"] = ({"customer_id": 15423}, {"_id": 1, "customer_id": 1, "total_amount": 1}, None, None)
    elif exp == "E2":
        queries["main"] = ({"status": "completed", "region": "Hanoi", "created_at": {"$gte": DT_START, "$lt": DT_END}}, {"_id": 1, "status": 1, "region": 1, "created_at": 1}, None, None)
    elif exp == "E3":
        proj = {"_id": 1, "status": 1, "region": 1, "created_at": 1}
        queries["main"] = ({"status": "completed", "region": "Hanoi"}, proj, [("created_at", -1)], 100)
        queries["E3-P1"] = ({"status": "completed"}, proj, None, None)
        queries["E3-P2"] = ({"created_at": {"$gte": DT_START, "$lt": DT_END}}, proj, None, None)
        queries["E3-R"] = ({"status": "completed", "region": "Hanoi", "created_at": {"$gte": DT_START, "$lt": DT_END}}, proj, None, None)

    for label, (flt, proj, srt, lim) in queries.items():
        cmd = {"find": "orders", "filter": flt, "projection": proj}
        if srt:
            cmd["sort"] = dict(srt)
        if lim:
            cmd["limit"] = lim
        res = db.command({"explain": cmd, "verbosity": "executionStats"})
        fname = f"mongo_N{N_SCALE}_{exp}_{cfg}_{label}.json"
        with open(os.path.join(EXPLAIN_DIR, fname), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, default=str)

def save_mysql_explain(cur, exp, cfg):
    sqls = {}
    if exp == "E1":
        sqls["main"] = "SELECT order_id, customer_id, total_amount FROM orders WHERE customer_id = 15423"
    elif exp == "E2":
        sqls["main"] = f"SELECT order_id, status, region, created_at FROM orders WHERE status = 'completed' AND region = 'Hanoi' AND created_at >= '{SQL_START}' AND created_at < '{SQL_END}'"
    elif exp == "E3":
        sqls["main"] = "SELECT order_id, status, region, created_at FROM orders WHERE status = 'completed' AND region = 'Hanoi' ORDER BY created_at DESC LIMIT 100"
        sqls["E3-P1"] = "SELECT order_id, status, region, created_at FROM orders WHERE status = 'completed'"
        sqls["E3-P2"] = f"SELECT order_id, status, region, created_at FROM orders WHERE created_at >= '{SQL_START}' AND created_at < '{SQL_END}'"
        sqls["E3-R"] = f"SELECT order_id, status, region, created_at FROM orders WHERE status = 'completed' AND region = 'Hanoi' AND created_at >= '{SQL_START}' AND created_at < '{SQL_END}'"

    for label, q in sqls.items():
        cur.execute(f"EXPLAIN {q}")
        cols = [d[0] for d in cur.description]
        exp_rows = cur.fetchall()
        cur.execute(f"EXPLAIN ANALYZE {q}")
        ana_rows = cur.fetchall()

        fname = f"mysql_N{N_SCALE}_{exp}_{cfg}_{label}.txt"
        with open(os.path.join(EXPLAIN_DIR, fname), "w", encoding="utf-8") as f:
            f.write("=== EXPLAIN ===\n")
            f.write("\t".join(cols) + "\n")
            for r in exp_rows:
                f.write("\t".join(str(x) for x in r) + "\n")
            f.write("\n=== EXPLAIN ANALYZE ===\n")
            for r in ana_rows:
                f.write(str(r[0]) + "\n")

def write_csv(filepath, fieldnames, rows):
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

# ================= CHƯƠNG TRÌNH CHÍNH =================
def main():
    raw_records = []
    summary_records = []
    env_lines = [
        f"OS: {platform.platform()}",
        f"Processor: {platform.processor()}",
        f"Python: {platform.python_version()} | PyMongo: {pymongo.__version__} | mysql-connector: {mysql.connector.__version__}",
        f"N_SCALE: {N_SCALE}"
    ]

    # 1. Đo MongoDB
    m_client = pymongo.MongoClient(MONGO_URI)
    m_db = m_client[DB_NAME]
    m_col = m_db["orders"]
    actual_mongo = m_col.count_documents({})
    assert actual_mongo == N_SCALE, f"Lỗi: MongoDB đang có {actual_mongo} bản ghi, không phải {N_SCALE}!"

    srv_status = m_db.command("serverStatus")
    wt_cache = srv_status["wiredTiger"]["cache"]["maximum bytes configured"]
    env_lines.append(f"MongoDB: {srv_status['version']} | Engine: {srv_status['storageEngine']['name']} | WiredTiger Cache: {wt_cache} bytes")

    for v in VARIANTS:
        exp, cfg, op = v["exp"], v["cfg"], v["op"]
        reset_mongo_indexes(m_col, v["indexes"])
        print(f"[MongoDB | N={N_SCALE}] Đang chạy {exp}-{cfg}...")

        for _ in range(3):  # 3 warm-up
            run_mongo_query(m_col, exp)

        times = []
        for run_no in range(1, 11):  # 10 đo chính thức
            t0 = time.perf_counter_ns()
            rows = run_mongo_query(m_col, exp)
            t1 = time.perf_counter_ns()
            ms = (t1 - t0) / 1_000_000.0
            valid = (len(rows) == EXPECTED_ROWS_300K[exp])
            assert valid, f"Sai số dòng ở MongoDB {exp}-{cfg}: nhận {len(rows)}, kỳ vọng {EXPECTED_ROWS_300K[exp]}"
            times.append(ms)
            raw_records.append({
                "experiment": exp, "dbms": "MongoDB", "N": N_SCALE,
                "config": cfg, "operation": op, "run_no": run_no,
                "elapsed_ms": f"{ms:.6f}", "rows": len(rows), "valid": valid
            })

        save_mongo_explain(m_db, exp, cfg)
        summary_records.append({
            "DBMS": "MongoDB", "N": N_SCALE, "config": cfg, "operation": op,
            "median_ms": round(statistics.median(times), 4),
            "min_ms": round(min(times), 4),
            "max_ms": round(max(times), 4),
            "throughput": "", "note": f"indexes={[x[0] for x in v['indexes']]}"
        })

    reset_mongo_indexes(m_col, [])
    m_client.close()

    # 2. Đo MySQL
    sql_conn = mysql.connector.connect(**MYSQL_CONFIG)
    sql_cur = sql_conn.cursor()
    sql_cur.execute("SELECT COUNT(*) FROM orders")
    actual_mysql = sql_cur.fetchone()[0]
    assert actual_mysql == N_SCALE, f"Lỗi: MySQL đang có {actual_mysql} bản ghi, không phải {N_SCALE}!"

    sql_cur.execute("SELECT VERSION(), @@innodb_buffer_pool_size, @@innodb_flush_log_at_trx_commit, @@sync_binlog")
    v_sql, bp_size, flush_trx, sync_bin = sql_cur.fetchone()
    env_lines.append(f"MySQL: {v_sql} | InnoDB Buffer Pool: {bp_size} bytes | flush_log={flush_trx}, sync_binlog={sync_bin}")

    for v in VARIANTS:
        exp, cfg, op = v["exp"], v["cfg"], v["op"]
        reset_mysql_indexes(sql_cur, v["indexes"])
        print(f"[MySQL   | N={N_SCALE}] Đang chạy {exp}-{cfg}...")

        for _ in range(3):  # 3 warm-up
            run_mysql_query(sql_cur, exp)

        times = []
        for run_no in range(1, 11):  # 10 đo chính thức
            t0 = time.perf_counter_ns()
            rows = run_mysql_query(sql_cur, exp)
            t1 = time.perf_counter_ns()
            ms = (t1 - t0) / 1_000_000.0
            valid = (len(rows) == EXPECTED_ROWS_300K[exp])
            assert valid, f"Sai số dòng ở MySQL {exp}-{cfg}: nhận {len(rows)}, kỳ vọng {EXPECTED_ROWS_300K[exp]}"
            times.append(ms)
            raw_records.append({
                "experiment": exp, "dbms": "MySQL", "N": N_SCALE,
                "config": cfg, "operation": op, "run_no": run_no,
                "elapsed_ms": f"{ms:.6f}", "rows": len(rows), "valid": valid
            })

        save_mysql_explain(sql_cur, exp, cfg)
        summary_records.append({
            "DBMS": "MySQL", "N": N_SCALE, "config": cfg, "operation": op,
            "median_ms": round(statistics.median(times), 4),
            "min_ms": round(min(times), 4),
            "max_ms": round(max(times), 4),
            "throughput": "", "note": f"indexes={[x[0] for x in v['indexes']]}"
        })

    reset_mysql_indexes(sql_cur, [])
    sql_cur.close()
    sql_conn.close()

    # Xuất toàn bộ file kết quả
    write_csv(
        os.path.join(OUT_DIR, "raw_timings.csv"),
        ["experiment", "dbms", "N", "config", "operation", "run_no", "elapsed_ms", "rows", "valid"],
        raw_records
    )
    write_csv(
        os.path.join(OUT_DIR, "summary.csv"),
        ["DBMS", "N", "config", "operation", "median_ms", "min_ms", "max_ms", "throughput", "note"],
        summary_records
    )
    with open(os.path.join(OUT_DIR, "environment.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(env_lines) + "\n")

    print("\n=== HOÀN TẤT BƯỚC 4 ===")
    print(f"Đã xuất raw_timings.csv, summary.csv, environment.txt và 24 file explain vào: {OUT_DIR}")

if __name__ == "__main__":
    main()