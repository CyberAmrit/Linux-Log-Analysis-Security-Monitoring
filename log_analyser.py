# Project 1: Linux Log Analyzer
# Cybersecurity Internship - Updated Version

import argparse
import re
from collections import defaultdict
from datetime import datetime


def extract_timestamp(line):
    try:
        timestamp_text = " ".join(line.split()[:3])
        return datetime.strptime(timestamp_text + " 2026", "%b %d %H:%M:%S %Y")
    except ValueError:
        return None


def identify_event(line):
    if "session opened" in line:
        return "SESSION OPENED"
    elif "session closed" in line:
        return "SESSION CLOSED"
    elif "sudo[" in line:
        return "SUDO"
    elif "CRON[" in line:
        return "CRON"
    else:
        return "OTHER"


def parse_failed_login(line):
    """Extract (username, ip_address) supporting both IPv4 and IPv6, and 'invalid user'."""
    pattern = re.compile(
        r"failed password for (?:invalid user\s+)?(\S+)\s+from\s+([0-9a-fA-F:.]+)",
        re.IGNORECASE,
    )
    match = pattern.search(line)
    if match:
        return match.group(1), match.group(2)
    return None, None


def has_burst(timestamps, threshold, window_seconds):
    """Return True if at least `threshold` events occur within `window_seconds`."""
    if len(timestamps) < threshold:
        return False
    sorted_times = sorted(timestamps)
    for i in range(len(sorted_times) - threshold + 1):
        delta = (sorted_times[i + threshold - 1] - sorted_times[i]).total_seconds()
        if delta <= window_seconds:
            return True
    return False


def build_timeline(log_file):
    events = []
    with open(log_file, "r", encoding="utf-8", errors="ignore") as file:
        for line in file:
            timestamp = extract_timestamp(line)
            if timestamp is not None:
                events.append({
                    "timestamp": timestamp,
                    "event": identify_event(line),
                    "details": line.strip(),
                })
    events.sort(key=lambda item: item["timestamp"])
    return events


def display_timeline(events):
    print("\nAUTHENTICATION EVENT TIMELINE")
    print("-" * 60)
    for item in events:
        print(
            item["timestamp"].strftime("%b %d %H:%M:%S"),
            "|",
            item["event"],
            "|",
            item["details"],
        )


def analyze_main_log(log_file):
    total_lines = 0
    sudo_events = 0
    session_opened = 0
    session_closed = 0
    cron_events = 0
    auth_failures = 0

    severity_counts = {
        "CRITICAL": 0,
        "ERROR": 0,
        "WARNING": 0,
        "INFO": 0,
    }

    print("\nBuilding event timeline...")
    try:
        events = build_timeline(log_file)
        display_timeline(events)
        print("\nTotal timeline events:", len(events))
    except FileNotFoundError:
        print(f"ERROR: Log file not found: {log_file}")
        return

    print("=" * 45)
    print("LINUX AUTHENTICATION LOG ANALYZER")
    print("=" * 45)

    with open(log_file, "r", encoding="utf-8", errors="ignore") as file:
        for line in file:
            total_lines += 1
            log = line.lower()

            if "sudo[" in line:
                sudo_events += 1
            if "session opened" in line:
                session_opened += 1
            if "session closed" in line:
                session_closed += 1
            if "CRON[" in line:
                cron_events += 1
            if "authentication failure" in log:
                auth_failures += 1

            if "critical" in log or "emergency" in log:
                severity = "CRITICAL"
            elif "error" in log:
                severity = "ERROR"
            elif (
                "warning" in log
                or "authentication failure" in log
                or "failed password" in log
            ):
                severity = "WARNING"
            else:
                severity = "INFO"

            severity_counts[severity] += 1

    print("\nANALYSIS RESULTS")
    print("-" * 45)
    print("Total log lines:", total_lines)
    print("Sudo events:", sudo_events)
    print("Sessions opened:", session_opened)
    print("Sessions closed:", session_closed)
    print("Cron events:", cron_events)
    print("Authentication failure matches:", auth_failures)
    print("\nAnalysis completed successfully.")

    print("=" * 45)
    print("\nLOG SEVERITY CLASSIFICATION")
    print("-" * 45)
    print("\nSEVERITY SUMMARY")
    print("-" * 45)
    for severity, count in severity_counts.items():
        print(severity, ":", count)
    print("\nSeverity classification completed.")


def analyze_suspicious_activity(test_log_file, threshold=3, window_seconds=60):
    failed_attempts_by_ip = defaultdict(int)
    failed_times_by_ip = defaultdict(list)
    failed_times_by_user = defaultdict(list)
    invalid_user_events = 0
    successful_logins = 0

    try:
        with open(test_log_file, "r", encoding="utf-8", errors="ignore") as file:
            for line in file:
                log = line.lower()
                timestamp = extract_timestamp(line)

                if "failed password" in log:
                    username, source_ip = parse_failed_login(line)
                    if source_ip:
                        failed_attempts_by_ip[source_ip] += 1
                        if timestamp:
                            failed_times_by_ip[source_ip].append(timestamp)
                    if username and timestamp:
                        failed_times_by_user[username].append(timestamp)

                if "invalid user" in log:
                    invalid_user_events += 1

                if "accepted password" in log:
                    successful_logins += 1
    except FileNotFoundError:
        print(f"ERROR: Test log file not found: {test_log_file}")
        return

    print("\nSUSPICIOUS ACTIVITY DETECTION")
    print("-" * 45)
    print("Failed login attempts:", sum(failed_attempts_by_ip.values()))
    print("Invalid user events:", invalid_user_events)
    print("Successful logins:", successful_logins)

    print("\nSOURCE IP ANALYSIS (IPv4 & IPv6)")
    print("-" * 45)
    for ip, count in failed_attempts_by_ip.items():
        print(f"{ip} : {count} failed attempts")
        if has_burst(failed_times_by_ip[ip], threshold, window_seconds):
            print(
                f"ALERT: Repeated failed login attempts from {ip} "
                f"(>= {threshold} within {window_seconds}s)!"
            )

    print("\nCROSS-ADDRESS (PER-ACCOUNT) ANALYSIS")
    print("-" * 45)
    cross_ip_alerts = 0
    for username, timestamps in failed_times_by_user.items():
        if has_burst(timestamps, threshold, window_seconds):
            print(
                f"ALERT: Account '{username}' had {len(timestamps)} failed attempts "
                f"(>= {threshold} within {window_seconds}s) across source IPs!"
            )
            cross_ip_alerts += 1
    if cross_ip_alerts == 0:
        print("No per-account brute-force bursts detected.")

    print("\nSuspicious activity analysis completed.")


def main():
    parser = argparse.ArgumentParser(
        description="Linux Authentication Log Analyzer & Suspicious Activity Detector"
    )
    parser.add_argument(
        "--log",
        default="sudo-authentication.txt",
        help="Path to main authentication log file (default: sudo-authentication.txt)",
    )
    parser.add_argument(
        "--test-log",
        default="day-5-test-logs.txt",
        help="Path to SSH test log file (default: day-5-test-logs.txt)",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=3,
        help="Failed login threshold for brute-force alert (default: 3)",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=60,
        help="Time window in seconds for brute-force detection (default: 60)",
    )
    args = parser.parse_args()

    analyze_main_log(args.log)
    analyze_suspicious_activity(args.test_log, args.threshold, args.window)


if __name__ == "__main__":
    main()
