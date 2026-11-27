import os
import csv
import matplotlib.pyplot as plt
import numpy as np

OUT_DIR = "results/E1_E2_E3"
CSV_PATH = os.path.join(OUT_DIR, "summary_100k.csv")

rows = []
with open(CSV_PATH, "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        rows.append(r)

TITLES = {
    "E1": "Thí nghiệm E1 (N = 100.000): Không Index (A) vs Single-field Index (B)",
    "E2": "Thí nghiệm E2 (N = 100.000): Index đơn status (A) vs Compound Index (B)",
    "E3": "Thí nghiệm E3 (N = 100.000): Thứ tự trường Compound Index (A vs B) với ORDER BY + LIMIT"
}

for exp in ["E1", "E2", "E3"]:
    sub = [r for r in rows if r["operation"] == f"{exp}_query"]
    dbms_list = ["MongoDB", "MySQL"]
    x = np.arange(len(dbms_list))
    width = 0.34

    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=300)

    for cfg, offset, color in [("A", -width / 2, "#4C72B0"), ("B", width / 2, "#DD8452")]:
        medians, err_low, err_high = [], [], []
        for db in dbms_list:
            item = next(r for r in sub if r["DBMS"] == db and r["config"] == cfg)
            med = float(item["median_ms"])
            mn = float(item["min_ms"])
            mx = float(item["max_ms"])
            medians.append(med)
            err_low.append(med - mn)
            err_high.append(mx - med)

        bars = ax.bar(
            x + offset, medians, width,
            yerr=[err_low, err_high], capsize=5,
            label=f"Cấu hình {cfg}", color=color, alpha=0.92
        )
        for bar, med, high in zip(bars, medians, err_high):
            ax.annotate(
                f"{med:.2f} ms",
                xy=(bar.get_x() + bar.get_width() / 2, bar.get_height() + high),
                xytext=(0, 4), textcoords="offset points",
                ha="center", va="bottom", fontsize=8.5, fontweight="bold"
            )

    ax.set_title(TITLES[exp], fontsize=10.5, fontweight="bold", pad=12)
    ax.set_ylabel("Thời gian thực thi client - Median (ms) [Min–Max]", fontsize=9.5)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{db}\n(N = 100.000)" for db in dbms_list], fontsize=9.5)
    ax.set_ylim(0, max(float(r["max_ms"]) for r in sub) * 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, f"chart_{exp}_100k.png"))
    plt.close()

print("Đã xuất xong chart_E1_100k.png, chart_E2_100k.png, chart_E3_100k.png vào", OUT_DIR)