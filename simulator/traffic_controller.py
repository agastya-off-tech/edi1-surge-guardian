"""Bounded, localhost-only traffic scenarios."""
import argparse
import random
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_URL = "http://127.0.0.1:8000"
URLS = ["/home", "/products", "/search", "/cart", "/checkout", "/login"]
TIMEOUT = 3

def send_one(ip, path, start_at):
    delay = start_at - time.monotonic()
    if delay > 0:
        time.sleep(delay)
    try:
        response = requests.get(
            BASE_URL + path,
            headers={"X-Forwarded-For": ip},
            timeout=TIMEOUT
        )
        return response.status_code
    except requests.RequestException as exc:
        return f"ERROR: {exc}"

def run_jobs(jobs, workers):
    """jobs contains (offset_seconds, simulated_ip, path)."""
    start = time.monotonic()
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(send_one, ip, path, start + offset)
            for offset, ip, path in jobs
        ]
        for future in as_completed(futures):
            results.append(future.result())
    return results

def run_normal():
    # A steady, moderate stream over approximately nine seconds.
    jobs = []
    for i in range(60):
        jobs.append((i * 0.15, f"192.0.2.{(i % 40) + 1}", random.choice(URLS)))
    return run_jobs(jobs, workers=8)

def run_flash_crowd():
    # Many distinct simulated visitor labels arriving irregularly in a short period.
    jobs = []
    for i in range(160):
        offset = random.uniform(0.0, 7.5)
        ip = f"198.18.{(i // 250) + 1}.{(i % 250) + 1}"
        jobs.append((offset, ip, random.choice(URLS)))
    return run_jobs(jobs, workers=16)

def run_ddos():
    # A bounded demonstration: 20 simulated bot labels, 95% targeting /login.
    jobs = []
    for i in range(160):
        offset = random.uniform(0.0, 2.0)
        ip = f"198.51.100.{(i % 20) + 1}"
        path = "/login" if random.random() < 0.95 else random.choice(URLS)
        jobs.append((offset, ip, path))
    return run_jobs(jobs, workers=16)

def check_backend():
    try:
        response = requests.get(BASE_URL + "/health", timeout=TIMEOUT)
        response.raise_for_status()
        return True
    except requests.RequestException:
        return False

def main():
    parser = argparse.ArgumentParser(description="Run bounded localhost traffic.")
    parser.add_argument("scenario", choices=["normal", "flash", "ddos", "all"], nargs="?", default="all")
    args = parser.parse_args()

    if not check_backend():
        print("Backend is not reachable. Start it with:")
        print("python -m uvicorn backend.server:app --reload")
        return

    scenarios = {
        "normal": ("NORMAL", run_normal),
        "flash": ("FLASH CROWD", run_flash_crowd),
        "ddos": ("DDOS PATTERN", run_ddos)
    }
    selected = list(scenarios) if args.scenario == "all" else [args.scenario]

    for key in selected:
        label, function = scenarios[key]
        print(f"\\nRunning {label} against {BASE_URL} ...")
        results = function()
        success = sum(1 for item in results if isinstance(item, int) and item < 400)
        failures = len(results) - success
        print(f"Requests attempted: {len(results)} | Successful: {success} | Errors: {failures}")
        try:
            metrics = requests.get(BASE_URL + "/metrics/latest", timeout=TIMEOUT).json()
            print("Latest metrics:", metrics)
        except requests.RequestException as exc:
            print("Could not read metrics:", exc)

if __name__ == "__main__":
    main()
