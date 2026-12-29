"""Run three bounded local scenarios and save their metric comparison."""
import csv
import time
from pathlib import Path
import requests
from simulator.traffic_controller import BASE_URL, run_normal, run_flash_crowd, run_ddos

METRICS = ["rps", "ip_entropy", "url_entropy", "iat_cv", "max_ip_share", "error_rate", "request_count"]

def main():
    try:
        requests.get(BASE_URL + "/health", timeout=3).raise_for_status()
    except requests.RequestException:
        print("Backend is not running. Start it in another terminal first.")
        return

    scenarios = [
        ("Normal", run_normal),
        ("Flash_Crowd", run_flash_crowd),
        ("DDoS_Attack", run_ddos)
    ]
    rows = []

    for name, runner in scenarios:
        print(f"\nWaiting 11 seconds for a clean 10-second metrics window before {name}...")
        time.sleep(11)
        print(f"Running {name}...")
        outcomes = runner()
        time.sleep(0.2)
        response = requests.get(BASE_URL + "/metrics/latest", timeout=5)
        response.raise_for_status()
        metrics = response.json()
        row = {"scenario": name}
        row.update({key: metrics.get(key, 0) for key in METRICS})
        rows.append(row)
        print(f"Finished {name}: {len(outcomes)} requests attempted")

    Path("data").mkdir(exist_ok=True)
    output = Path("data/scenario_comparison.csv")
    fields = ["scenario"] + METRICS
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print("\nSCENARIO COMPARISON")
    print("-" * 112)
    print(f"{'Scenario':<18}{'RPS':>9}{'IP Entropy':>14}{'URL Entropy':>14}{'IAT CV':>12}{'Max IP Share':>16}{'Error Rate':>13}")
    print("-" * 112)
    for row in rows:
        print(
            f"{row['scenario']:<18}{row['rps']:>9.2f}"
            f"{row['ip_entropy']:>14.3f}{row['url_entropy']:>14.3f}"
            f"{row['iat_cv']:>12.3f}{row['max_ip_share']:>16.3f}"
            f"{row['error_rate']:>13.3f}"
        )
    print("-" * 112)
    print(f"Saved table data to {output}")

    try:
        import matplotlib.pyplot as plt
        metrics_to_plot = ["rps", "ip_entropy", "url_entropy", "iat_cv", "max_ip_share", "error_rate"]
        for metric in metrics_to_plot:
            plt.figure()
            plt.bar([row["scenario"] for row in rows], [row[metric] for row in rows])
            plt.title(f"Scenario comparison: {metric}")
            plt.ylabel(metric)
            plt.xlabel("Traffic scenario")
            plt.tight_layout()
            safe_name = metric.replace("/", "_")
            plt.savefig(f"data/{safe_name}_comparison.png", dpi=150)
            plt.close()
        print("Saved six metric comparison graphs in the data folder.")
    except ImportError:
        print("matplotlib not installed; CSV table was still saved.")

if __name__ == "__main__":
    main()
