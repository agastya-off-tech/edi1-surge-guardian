"""Generate a balanced synthetic teaching dataset (not real captured attack traffic)."""
import csv
import random
from pathlib import Path

random.seed(42)
OUTPUT = Path("data/training_windows.csv")
FIELDS = ["rps", "ip_entropy", "url_entropy", "iat_cv", "max_ip_share", "error_rate", "label"]

def bounded(value, low, high):
    return round(max(low, min(high, value)), 5)

def make_row(label):
    if label == "Normal":
        rps = random.uniform(1, 12)
        ip_entropy = random.uniform(2.5, 5.0)
        url_entropy = random.uniform(1.5, 2.6)
        iat_cv = random.uniform(0.35, 1.5)
        max_ip_share = random.uniform(0.02, 0.15)
        error_rate = random.uniform(0.0, 0.08)
    elif label == "Flash_Crowd":
        rps = random.uniform(15, 45)
        ip_entropy = random.uniform(4.0, 7.0)
        url_entropy = random.uniform(1.5, 2.6)
        iat_cv = random.uniform(0.5, 1.8)
        max_ip_share = random.uniform(0.005, 0.06)
        error_rate = random.uniform(0.0, 0.15)
    else:
        rps = random.uniform(25, 65)
        ip_entropy = random.uniform(2.0, 4.5)
        url_entropy = random.uniform(0.05, 0.65)
        iat_cv = random.uniform(0.02, 0.35)
        max_ip_share = random.uniform(0.08, 0.25)
        error_rate = random.uniform(0.0, 0.20)

    return {
        "rps": bounded(rps, 0, 100),
        "ip_entropy": bounded(ip_entropy, 0, 10),
        "url_entropy": bounded(url_entropy, 0, 10),
        "iat_cv": bounded(iat_cv, 0, 10),
        "max_ip_share": bounded(max_ip_share, 0, 1),
        "error_rate": bounded(error_rate, 0, 1),
        "label": label
    }

def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    labels = ["Normal", "Flash_Crowd", "DDoS_Attack"]
    rows = []
    for label in labels:
        rows.extend(make_row(label) for _ in range(1000))
    random.shuffle(rows)

    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} synthetic rows: {OUTPUT}")
    print("Class balance: 1000 Normal, 1000 Flash_Crowd, 1000 DDoS_Attack")
    print("NOTE: This is synthetic demonstration data, not real captured traffic.")

if __name__ == "__main__":
    main()
