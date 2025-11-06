#!/usr/bin/env python3

import json
import sys
import statistics
from typing import Dict, List, Any

def calculate_stats(values: List[float]) -> Dict[str, float]:
    """Calculate statistical metrics for a list of values"""
    if not values:
        return {}

    return {
        'mean': statistics.mean(values),
        'median': statistics.median(values),
        'stdev': statistics.stdev(values) if len(values) > 1 else 0,
        'min': min(values),
        'max': max(values),
        'p95': statistics.quantiles(values, n=20)[18] if len(values) >= 2 else values[0],
        'p99': statistics.quantiles(values, n=100)[98] if len(values) >= 2 else values[0]
    }

def format_time(seconds: float) -> str:
    """Format time in human-readable format"""
    if seconds < 0.001:
        return f"{seconds * 1000000:.2f} µs"
    elif seconds < 1:
        return f"{seconds * 1000:.2f} ms"
    else:
        return f"{seconds:.3f} s"

def format_memory(kb: float) -> str:
    """Format memory in human-readable format"""
    if kb < 1024:
        return f"{kb:.2f} KB"
    elif kb < 1024 * 1024:
        return f"{kb / 1024:.2f} MB"
    else:
        return f"{kb / (1024 * 1024):.2f} GB"

def print_separator(char='=', length=80):
    """Print a separator line"""
    print(char * length)

def print_metric_stats(name: str, stats: Dict[str, float], formatter=None):
    """Print statistics for a metric"""
    if formatter is None:
        formatter = lambda x: f"{x:.6f}"

    print(f"  {name}:")
    print(f"    Mean:   {formatter(stats['mean'])}")
    print(f"    Median: {formatter(stats['median'])}")
    print(f"    StdDev: {formatter(stats['stdev'])}")
    print(f"    Min:    {formatter(stats['min'])}")
    print(f"    Max:    {formatter(stats['max'])}")
    print(f"    P95:    {formatter(stats['p95'])}")
    print(f"    P99:    {formatter(stats['p99'])}")
    print()

def analyze_serial_tests(serial_tests: Dict[str, Any]):
    """Analyze serial test results"""
    print_separator()
    print("SERIAL TESTS (Container Runtime Overhead)")
    print_separator()
    print()

    for workload_name, measurements in serial_tests.items():
        print(f"Workload: {workload_name.upper()}")
        print("-" * 80)
        print(f"Total runs: {len(measurements)}")
        print()

        # Extract metrics
        wall_times = [m['wall_time'] for m in measurements]
        real_times = [m['real_time'] for m in measurements]
        user_times = [m['user_time'] for m in measurements]
        sys_times = [m['sys_time'] for m in measurements]
        max_rss = [m['max_rss_kb'] for m in measurements]
        minor_faults = [m['minor_faults'] for m in measurements]
        major_faults = [m['major_faults'] for m in measurements]

        # Calculate and print statistics
        print("TIMING METRICS")
        print_metric_stats("Wall Time", calculate_stats(wall_times), format_time)
        print_metric_stats("Real Time", calculate_stats(real_times), format_time)
        print_metric_stats("User Time", calculate_stats(user_times), format_time)
        print_metric_stats("System Time", calculate_stats(sys_times), format_time)

        print("MEMORY METRICS")
        print_metric_stats("Max RSS", calculate_stats(max_rss), format_memory)

        print("FAULT METRICS")
        print_metric_stats("Minor Faults", calculate_stats(minor_faults), lambda x: f"{x:.0f}")
        print_metric_stats("Major Faults", calculate_stats(major_faults), lambda x: f"{x:.0f}")
        print()

def analyze_parallel_tests(parallel_tests: Dict[str, Any]):
    """Analyze parallel test results"""
    print_separator()
    print("PARALLEL TESTS (Concurrent Container Launch)")
    print_separator()
    print()

    for test_name, measurements in parallel_tests.items():
        parallel_count = measurements[0]['parallel_count']
        print(f"Parallel Count: {parallel_count} containers")
        print("-" * 80)
        print(f"Total runs: {len(measurements)}")

        # Check for failures
        total_failures = sum(m.get('failed_count', 0) for m in measurements)
        if total_failures > 0:
            print(f"⚠️  Total failures: {total_failures}")
        print()

        # Extract metrics
        total_times = [m['total_time'] for m in measurements]
        avg_times = [m['avg_time_per_container'] for m in measurements]

        # Calculate and print statistics
        print("TOTAL TIME (to complete all containers)")
        print_metric_stats("Total Time", calculate_stats(total_times), format_time)

        print("AVERAGE TIME PER CONTAINER")
        print_metric_stats("Avg Time", calculate_stats(avg_times), format_time)
        print()

def analyze_results(data: Dict[str, Any]):
    """Analyze benchmark results"""

    # Print metadata
    print_separator()
    print("BENCHMARK METADATA")
    print_separator()
    metadata = data['metadata']
    print(f"Timestamp:     {metadata['timestamp']}")
    print(f"Hostname:      {metadata['hostname']}")
    print(f"Kernel:        {metadata['kernel']}")
    print(f"Iterations:    {metadata['iterations']}")
    print(f"Memory Limit:  {format_memory(metadata['container_config']['memory_limit'] / 1024)}")
    print(f"CPU Limit:     {metadata['container_config']['cpu_limit']}")
    print(f"Image:         {metadata['container_config']['image']}")
    print()

    # Analyze serial tests
    if 'serial_tests' in data:
        analyze_serial_tests(data['serial_tests'])

    # Analyze parallel tests
    if 'parallel_tests' in data:
        analyze_parallel_tests(data['parallel_tests'])

    # Summary comparison
    print_separator()
    print("SUMMARY - Serial Tests (Wall Time)")
    print_separator()
    print(f"{'Workload':<20} {'Mean':<12} {'Median':<12} {'StdDev':<12} {'P95':<12}")
    print("-" * 80)

    if 'serial_tests' in data:
        for workload_name, measurements in data['serial_tests'].items():
            wall_times = [m['wall_time'] for m in measurements]
            stats = calculate_stats(wall_times)
            print(f"{workload_name:<20} {format_time(stats['mean']):<12} "
                  f"{format_time(stats['median']):<12} {format_time(stats['stdev']):<12} "
                  f"{format_time(stats['p95']):<12}")

    print()

    # Parallel tests summary
    if 'parallel_tests' in data:
        print_separator()
        print("SUMMARY - Parallel Tests")
        print_separator()
        print(f"{'Count':<10} {'Mean Total':<15} {'Mean Per Container':<20} {'Throughput (cont/s)':<20} {'Failures':<10}")
        print("-" * 95)

        for test_name, measurements in data['parallel_tests'].items():
            parallel_count = measurements[0]['parallel_count']
            total_times = [m['total_time'] for m in measurements]
            avg_times = [m['avg_time_per_container'] for m in measurements]
            total_failures = sum(m.get('failed_count', 0) for m in measurements)

            total_stats = calculate_stats(total_times)
            avg_stats = calculate_stats(avg_times)
            throughput = parallel_count / total_stats['mean']

            failure_str = f"{total_failures}" if total_failures > 0 else "-"
            print(f"{parallel_count:<10} {format_time(total_stats['mean']):<15} "
                  f"{format_time(avg_stats['mean']):<20} {throughput:<20.2f} {failure_str:<10}")

    print_separator()

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 analyze_results.py <results_file.json>")
        sys.exit(1)

    results_file = sys.argv[1]

    try:
        with open(results_file, 'r') as f:
            data = json.load(f)

        analyze_results(data)

    except FileNotFoundError:
        print(f"Error: File '{results_file}' not found")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in file '{results_file}': {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
