import json
import os
from datetime import datetime

LEDGER_FILE = "migration_ledger.json"

# Estimated cross-cloud egress rate ($ per GB). Set to 0.0 for local-only runs.
DEFAULT_EGRESS_PER_GB = 0.09


def calculate_migration_cost(
    src_cloud: str,
    dst_cloud: str,
    src_rate_per_hr: float,
    dst_rate_per_hr: float,
    duration_sec: float,
    checkpoint_mb: float = 0.0,
    egress_per_gb: float = DEFAULT_EGRESS_PER_GB,
    fixed_overhead_usd: float = 0.0,
    horizons_hr=(1, 6, 24, 72),
) -> dict:
    # 1. One-time migration overhead
    downtime_cost = src_rate_per_hr * (duration_sec / 3600.0)
    transfer_cost = (checkpoint_mb / 1024.0) * egress_per_gb
    total_migration_cost = downtime_cost + transfer_cost + fixed_overhead_usd

    # 2. Break-even horizon (hours)
    hourly_savings = src_rate_per_hr - dst_rate_per_hr
    if hourly_savings > 0:
        break_even_hr = round(total_migration_cost / hourly_savings, 4)
    else:
        break_even_hr = None  # Never breaks even if destination is not cheaper

    # 3. Net savings across multiple operating horizons
    horizon_results = {}
    for h in horizons_hr:
        stay_cost = src_rate_per_hr * h
        migrate_and_run_cost = (dst_rate_per_hr * h) + total_migration_cost
        horizon_results[f"{h}h"] = {
            "stay_cost": round(stay_cost, 6),
            "migrate_cost": round(migrate_and_run_cost, 6),
            "net_savings": round(stay_cost - migrate_and_run_cost, 6),
            "cost_effective": (stay_cost - migrate_and_run_cost) > 0,
        }

    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "from_cloud": src_cloud,
        "to_cloud": dst_cloud,
        "src_rate_per_hr": round(src_rate_per_hr, 4),
        "dst_rate_per_hr": round(dst_rate_per_hr, 4),
        "duration_sec": round(duration_sec, 3),
        "checkpoint_mb": round(checkpoint_mb, 2),
        "downtime_cost_usd": round(downtime_cost, 6),
        "transfer_cost_usd": round(transfer_cost, 6),
        "total_migration_cost_usd": round(total_migration_cost, 6),
        "break_even_hours": break_even_hr,
        "horizons": horizon_results,
    }


def append_to_ledger(record: dict, ledger_path: str = LEDGER_FILE) -> None:
    records = []
    if os.path.exists(ledger_path):
        try:
            with open(ledger_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, list):
                    records = loaded
        except (OSError, json.JSONDecodeError):
            records = []

    records.append(record)
    with open(ledger_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


if __name__ == "__main__":
    # Quick standalone test using sample rates
    result = calculate_migration_cost(
        src_cloud="AWS",
        dst_cloud="GCP",
        src_rate_per_hr=0.21,
        dst_rate_per_hr=0.09,
        duration_sec=13.53,
        checkpoint_mb=45.0,
    )
    print(json.dumps(result, indent=2))
