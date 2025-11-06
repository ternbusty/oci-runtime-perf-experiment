# Container Rutime  Performance Benchmark

containerd を使った低レイヤコンテナランタイムの性能測定ツール

## 測定内容

### 直列起動

`echo hello` で起動オーバーヘッドを測定

- 実行時間: wall time, real, user, system
- メモリ使用量: RSS (Resident Set Size)
- ページフォルト: minor/major
- コンテキストスイッチ: voluntary/involuntary

### 並列起動

1, 2, 4, 8, 16 個のコンテナを同時起動して測定
- 全体の完了時間: 全コンテナが完了するまでの時間
- コンテナあたりの平均時間: 並列化効率の指標
- スループット: 1 秒あたりに起動できるコンテナ数

## 使い方

```bash
sudo ./benchmark_containerd.sh
```

output
```
[INFO] Checking if image exists...
[INFO] Starting serial tests...
[TEST] Serial test: echo (10 iterations)
  Progress: 10/10
[INFO] Starting parallel tests...
[TEST] Parallel test: 1 containers (10 iterations)
  Progress: 10/10
[TEST] Parallel test: 4 containers (10 iterations)
  Progress: 10/10
[INFO] Benchmark completed! Results saved to: benchmark_results_20250115_103045.json
```

### 結果分析

```bash
python3 analyze_results.py benchmark_results_20250115_103045.json
```

## 出力例

```
================================================================================
BENCHMARK METADATA
================================================================================
Timestamp:     2025-01-15T10:30:45+09:00
Hostname:      test-server
Kernel:        5.15.0-160-generic
Iterations:    10
Memory Limit:  128.00 MB
CPU Limit:     0.5

================================================================================
SERIAL TESTS (Container Runtime Overhead)
================================================================================

Workload: ECHO
--------------------------------------------------------------------------------
Total runs: 10

TIMING METRICS
  Wall Time:
    Mean:   1.234 s
    Median: 1.220 s
    StdDev: 0.045 s
    Min:    1.180 s
    Max:    1.310 s
    P95:    1.290 s
    P99:    1.305 s

================================================================================
PARALLEL TESTS (Concurrent Container Launch)
================================================================================

Parallel Count: 4 containers
--------------------------------------------------------------------------------
Total runs: 10

TOTAL TIME (to complete all containers)
  Total Time:
    Mean:   2.456 s
    Median: 2.430 s
    StdDev: 0.089 s

================================================================================
SUMMARY - Parallel Tests
================================================================================
Count      Mean Total      Mean Per Container   Throughput (cont/s)
--------------------------------------------------------------------------------
1          1.234 s         1.234 s              0.81
2          1.567 s         0.783 s              1.28
4          2.456 s         0.614 s              1.63
8          4.123 s         0.515 s              1.94
16         7.890 s         0.493 s              2.03
```


