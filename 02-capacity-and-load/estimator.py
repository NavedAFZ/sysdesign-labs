def estimate(dau, reads_per_user, writes_per_user, avg_kb, latency_sec):
    avg_read_qps = (dau * reads_per_user) / 100_000
    peak_read_qps = avg_read_qps * 3

    avg_write_qps = (dau * writes_per_user) / 100_000
    peak_write_qps = avg_write_qps * 3

    daily_kb = dau * writes_per_user * avg_kb
    five_year_tb = (daily_kb * 365 * 5) / 1_000_000_000

    # Little's Law: Concurrent Workers = Peak QPS * Latency (seconds)
    total_peak_qps = peak_read_qps + peak_write_qps
    workers_needed = round(total_peak_qps * latency_sec)

    print(f"Peak Read QPS:    {peak_read_qps}")
    print(f"Peak Write QPS:   {peak_write_qps}")
    print(f"5-Year Storage:   {five_year_tb:.2f} TB")
    print(f"Workers Needed:   {workers_needed}\n")


# Fast API (50 ms = 0.05s)
print("--- Fast API (50 ms) ---")
estimate(dau=1_000_000, reads_per_user=10, writes_per_user=2, avg_kb=500, latency_sec=0.05)

# Slow LLM API (2.5 seconds)
print("--- Slow LLM (2.5 s) ---")
estimate(dau=1_000_000, reads_per_user=10, writes_per_user=2, avg_kb=500, latency_sec=2.5)