#!/usr/bin/env python3
"""Reproducible synthetic orders for a MongoDB vs MySQL/InnoDB indexing study.

Produces equivalent CSV (MySQL) and MongoDB Extended JSON Lines (mongoimport).
MongoDB _id maps 1:1 to MySQL order_id. All timestamps are UTC.
"""
import argparse
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

FIELDS = ["order_id", "customer_id", "status", "region", "created_at", "total_amount", "item_count", "payment_method", "shipping_address", "note"]
STATUS = ["completed", "pending", "cancelled", "confirmed"]
STATUS_WEIGHTS = [60, 17, 8, 15]
REGIONS = ["Hanoi", "HoChiMinh", "DaNang", "HaiPhong", "CanTho", "Other"]
REGION_WEIGHTS = [30, 30, 12, 10, 8, 10]
PAYMENTS = ["card", "cash", "transfer", "ewallet"]
START = datetime(2025, 1, 1, tzinfo=timezone.utc)
END = datetime(2026, 11, 1, tzinfo=timezone.utc)
DURATION_SEC = int((END - START).total_seconds())


def make_order(rng, i, customer_count):
    region = rng.choices(REGIONS, weights=REGION_WEIGHTS, k=1)[0]
    status = rng.choices(STATUS, weights=STATUS_WEIGHTS, k=1)[0]
    created = START + timedelta(seconds=rng.randrange(DURATION_SEC))
    item_count = rng.randint(1, 8)
    total_amount = (item_count * rng.randint(45, 800) + rng.randint(0, 80)) * 1000
    return {
        "order_id": i,
        "customer_id": rng.randint(1, customer_count),
        "status": status,
        "region": region,
        "created_at": created.strftime("%Y-%m-%d %H:%M:%S"),
        "total_amount": total_amount,
        "item_count": item_count,
        "payment_method": rng.choice(PAYMENTS),
        "shipping_address": f"Street {rng.randint(1, 320)}, Ward {rng.randint(1, 28)}, {region}",
        "note": rng.choice(["standard-delivery", "doorstep-delivery", "call-before-delivery", "fragile-package", "gift-order", "weekday-only"]),
    }


def main():
    p = argparse.ArgumentParser(description="Generate matching MySQL CSV + MongoDB JSONL datasets")
    p.add_argument("--count", type=int, default=20000, help="number of orders")
    p.add_argument("--seed", type=int, default=20261122)
    p.add_argument("--customers", type=int, default=50000, help="range of unique customer IDs; keep fixed across scale tiers")
    p.add_argument("--out", default=".", help="output folder")
    args = p.parse_args()
    if args.count < 1 or args.customers < 1:
        p.error("--count and --customers must be positive")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / f"orders_{args.count}.csv"
    jsonl_path = out / f"orders_{args.count}.mongo.jsonl"
    rng = random.Random(args.seed)
    with csv_path.open("w", newline="", encoding="utf-8") as csv_f, jsonl_path.open("w", encoding="utf-8") as json_f:
        writer = csv.DictWriter(csv_f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for order_id in range(1, args.count + 1):
            row = make_order(rng, order_id, args.customers)
            writer.writerow(row)
            doc = {"_id": row["order_id"], **{key: val for key, val in row.items() if key != "order_id"}}
            doc["created_at"] = {"$date": row["created_at"].replace(" ", "T") + "Z"}
            json_f.write(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
    manifest = {
        "data_type": "synthetic; not real customer transactions",
        "seed": args.seed,
        "order_count": args.count,
        "customer_id_range": [1, args.customers],
        "time_zone": "UTC",
        "time_window": [START.isoformat(), END.isoformat()],
        "mysql_primary_key": "order_id",
        "mongodb_id_mapping": "_id == order_id",
        "format": {"mysql": csv_path.name, "mongodb": jsonl_path.name},
        "note": "Rows generated once and exported twice; values correspond 1:1, except date storage types and primary key name.",
    }
    (out / f"orders_{args.count}.manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Created {csv_path}, {jsonl_path}; rows={args.count}, seed={args.seed}")


if __name__ == "__main__":
    main()
