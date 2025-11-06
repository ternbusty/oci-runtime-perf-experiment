#!/usr/bin/env python3

import json
import sys
import statistics
from typing import Dict, List, Any

def calculate_mean(values: List[float]) -> float:
    """Calculate mean of values"""
    return statistics.mean(values) if values else 0

def format_time(seconds: float) -> str:
    """Format time in human-readable format"""
    if seconds < 0.001:
        return f"{seconds * 1000000:.2f} µs"
    elif seconds < 1:
        return f"{seconds * 1000:.2f} ms"
    else:
        return f"{seconds:.3f} s"

def format_diff(diff_seconds: float) -> str:
    """Format time difference with sign"""
    sign = "+" if diff_seconds > 0 else ""
    return sign + format_time(abs(diff_seconds))

def format_percent(percent: float) -> str:
    """Format percentage change"""
    sign = "+" if percent > 0 else ""
    return f"{sign}{percent:.1f}%"

def print_separator(char='=', length=100):
    """Print a separator line"""
    print(char * length)

def compare_results(file1: str, file2: str):
    """Compare two benchmark result files"""

    # Load both files
    with open(file1, 'r') as f:
        data1 = json.load(f)

    with open(file2, 'r') as f:
        data2 = json.load(f)

    print_separator()
    print("BENCHMARK COMPARISON")
    print_separator()
    print(f"File 1: {file1}")
    print(f"  Timestamp: {data1['metadata']['timestamp']}")
    print(f"File 2: {file2}")
    print(f"  Timestamp: {data2['metadata']['timestamp']}")
    print()

    # Compare serial tests
    if 'serial_tests' in data1 and 'serial_tests' in data2:
        print_separator()
        print("SERIAL TESTS COMPARISON")
        print_separator()
        print()

        for workload in data1['serial_tests'].keys():
            if workload in data2['serial_tests']:
                measurements1 = data1['serial_tests'][workload]
                measurements2 = data2['serial_tests'][workload]

                times1 = [m['wall_time'] for m in measurements1]
                times2 = [m['wall_time'] for m in measurements2]

                mean1 = calculate_mean(times1)
                mean2 = calculate_mean(times2)
                diff = mean2 - mean1
                percent = ((mean2 - mean1) / mean1 * 100) if mean1 > 0 else 0

                print(f"Workload: {workload.upper()}")
                print(f"  File 1 Mean: {format_time(mean1)}")
                print(f"  File 2 Mean: {format_time(mean2)}")
                print(f"  Difference:  {format_diff(diff)} ({format_percent(percent)})")

                # Show outliers
                max1 = max(times1)
                max2 = max(times2)
                min1 = min(times1)
                min2 = min(times2)
                print(f"  File 1 Range: {format_time(min1)} - {format_time(max1)}")
                print(f"  File 2 Range: {format_time(min2)} - {format_time(max2)}")
                print()

    # Compare parallel tests
    if 'parallel_tests' in data1 and 'parallel_tests' in data2:
        print_separator()
        print("PARALLEL TESTS COMPARISON")
        print_separator()
        print()

        # Get all parallel counts
        parallel_counts = sorted(set(
            data1['parallel_tests'][k][0]['parallel_count']
            for k in data1['parallel_tests'].keys()
        ))

        print(f"{'Count':<10} {'File 1 Mean':<15} {'File 2 Mean':<15} {'Difference':<15} {'Change':<12} {'Throughput 1':<15} {'Throughput 2':<15}")
        print("-" * 100)

        for count in parallel_counts:
            key1 = f"parallel_{count}"

            if key1 in data1['parallel_tests'] and key1 in data2['parallel_tests']:
                measurements1 = data1['parallel_tests'][key1]
                measurements2 = data2['parallel_tests'][key1]

                times1 = [m['total_time'] for m in measurements1]
                times2 = [m['total_time'] for m in measurements2]

                mean1 = calculate_mean(times1)
                mean2 = calculate_mean(times2)
                diff = mean2 - mean1
                percent = ((mean2 - mean1) / mean1 * 100) if mean1 > 0 else 0

                throughput1 = count / mean1 if mean1 > 0 else 0
                throughput2 = count / mean2 if mean2 > 0 else 0

                print(f"{count:<10} {format_time(mean1):<15} {format_time(mean2):<15} "
                      f"{format_diff(diff):<15} {format_percent(percent):<12} "
                      f"{throughput1:<15.2f} {throughput2:<15.2f}")

        print()

        # Detailed comparison for each parallel count
        print_separator()
        print("DETAILED PARALLEL TESTS BREAKDOWN")
        print_separator()
        print()

        for count in parallel_counts:
            key1 = f"parallel_{count}"

            if key1 in data1['parallel_tests'] and key1 in data2['parallel_tests']:
                measurements1 = data1['parallel_tests'][key1]
                measurements2 = data2['parallel_tests'][key1]

                times1 = [m['total_time'] for m in measurements1]
                times2 = [m['total_time'] for m in measurements2]
                avg1 = [m['avg_time_per_container'] for m in measurements1]
                avg2 = [m['avg_time_per_container'] for m in measurements2]

                print(f"Parallel Count: {count} containers")
                print("-" * 100)

                mean_total1 = calculate_mean(times1)
                mean_total2 = calculate_mean(times2)
                mean_avg1 = calculate_mean(avg1)
                mean_avg2 = calculate_mean(avg2)

                print(f"  Total Time:")
                print(f"    File 1: {format_time(mean_total1)} (min: {format_time(min(times1))}, max: {format_time(max(times1))})")
                print(f"    File 2: {format_time(mean_total2)} (min: {format_time(min(times2))}, max: {format_time(max(times2))})")
                print(f"    Change: {format_diff(mean_total2 - mean_total1)} ({format_percent((mean_total2 - mean_total1) / mean_total1 * 100 if mean_total1 > 0 else 0)})")
                print()

                print(f"  Avg Time Per Container:")
                print(f"    File 1: {format_time(mean_avg1)}")
                print(f"    File 2: {format_time(mean_avg2)}")
                print(f"    Change: {format_diff(mean_avg2 - mean_avg1)} ({format_percent((mean_avg2 - mean_avg1) / mean_avg1 * 100 if mean_avg1 > 0 else 0)})")
                print()

    print_separator()
    print("SUMMARY")
    print_separator()

    # Overall assessment
    if 'serial_tests' in data1 and 'serial_tests' in data2:
        for workload in data1['serial_tests'].keys():
            if workload in data2['serial_tests']:
                measurements1 = data1['serial_tests'][workload]
                measurements2 = data2['serial_tests'][workload]

                times1 = [m['wall_time'] for m in measurements1]
                times2 = [m['wall_time'] for m in measurements2]

                mean1 = calculate_mean(times1)
                mean2 = calculate_mean(times2)
                percent = ((mean2 - mean1) / mean1 * 100) if mean1 > 0 else 0

                if percent > 5:
                    print(f"⚠️  Serial test '{workload}' is SLOWER in File 2 by {format_percent(percent)}")
                elif percent < -5:
                    print(f"✅ Serial test '{workload}' is FASTER in File 2 by {format_percent(abs(percent))}")
                else:
                    print(f"➡️  Serial test '{workload}' performance is similar (change: {format_percent(percent)})")

    print_separator()

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 compare_results.py <file1.json> <file2.json>")
        sys.exit(1)

    file1 = sys.argv[1]
    file2 = sys.argv[2]

    try:
        compare_results(file1, file2)
    except FileNotFoundError as e:
        print(f"Error: File not found - {e}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
