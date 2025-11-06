#!/bin/bash

# Containerd Performance Benchmark Script
# Usage: sudo ./benchmark_containerd.sh [iterations] [output_file]

set -e

# Configuration
ITERATIONS=${1:-10}
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT_FILE=${2:-"benchmark_results_${TIMESTAMP}.json"}
TEMP_DIR=$(mktemp -d)
PARALLEL_COUNTS=(1 2 4 8 16)  # Number of parallel containers to test
BENCHMARK_COMPLETED=false

# Cleanup function
cleanup_and_close_json() {
    if [ "$BENCHMARK_COMPLETED" = false ] && [ -f "$OUTPUT_FILE" ]; then
        log_warn "Benchmark interrupted. Closing JSON file..."
        # Close any open arrays and objects
        echo "" >> "$OUTPUT_FILE"
        echo "    ]" >> "$OUTPUT_FILE"
        echo "  }" >> "$OUTPUT_FILE"
        echo "}" >> "$OUTPUT_FILE"
    fi
    rm -rf "$TEMP_DIR"
}

# Set trap to cleanup on exit
trap cleanup_and_close_json EXIT INT TERM

# Container configuration
IMAGE="docker.io/library/alpine:latest"
CONTAINER_NAME_PREFIX="bench-test"
MEMORY_LIMIT=134217728  # 128MB
CPU_LIMIT=0.5
UID_MAP="0:100000:65536"
GID_MAP="0:100000:65536"
USER="1000:1000"
HOSTNAME="benchmark-container"

# Lightweight test workloads (runtime overhead measurement)
declare -A WORKLOADS=(
    ["echo"]="echo hello"
)

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_test() {
    echo -e "${BLUE}[TEST]${NC} $1"
}

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    log_error "Please run as root (use sudo)"
    exit 1
fi

# Check if ctr is available
if ! command -v ctr &> /dev/null; then
    log_error "ctr command not found. Please install containerd"
    exit 1
fi

# Pull image if not exists
log_info "Checking if image exists..."
if ! ctr image ls | grep -q "$IMAGE"; then
    log_info "Pulling image $IMAGE..."
    ctr image pull "$IMAGE"
fi

# Initialize results file
echo "{" > "$OUTPUT_FILE"
echo "  \"metadata\": {" >> "$OUTPUT_FILE"
echo "    \"timestamp\": \"$(date -Iseconds)\"," >> "$OUTPUT_FILE"
echo "    \"hostname\": \"$(hostname)\"," >> "$OUTPUT_FILE"
echo "    \"kernel\": \"$(uname -r)\"," >> "$OUTPUT_FILE"
echo "    \"iterations\": $ITERATIONS," >> "$OUTPUT_FILE"
echo "    \"container_config\": {" >> "$OUTPUT_FILE"
echo "      \"memory_limit\": $MEMORY_LIMIT," >> "$OUTPUT_FILE"
echo "      \"cpu_limit\": $CPU_LIMIT," >> "$OUTPUT_FILE"
echo "      \"image\": \"$IMAGE\"" >> "$OUTPUT_FILE"
echo "    }" >> "$OUTPUT_FILE"
echo "  }," >> "$OUTPUT_FILE"
echo "  \"serial_tests\": {" >> "$OUTPUT_FILE"

first_workload=true

# ========================================
# SERIAL TESTS (one container at a time)
# ========================================
log_info "Starting serial tests..."

for workload_name in "${!WORKLOADS[@]}"; do
    workload_cmd="${WORKLOADS[$workload_name]}"

    if [ "$first_workload" = true ]; then
        first_workload=false
    else
        echo "," >> "$OUTPUT_FILE"
    fi

    echo "    \"$workload_name\": [" >> "$OUTPUT_FILE"

    log_test "Serial test: $workload_name ($ITERATIONS iterations)"

    for i in $(seq 1 $ITERATIONS); do
        CONTAINER_NAME="${CONTAINER_NAME_PREFIX}-serial-${workload_name}-${i}"

        # Create temporary files for metrics
        TIME_FILE="$TEMP_DIR/time_${i}.txt"

        # Run container with time measurement
        START_TIME=$(date +%s.%N)

        if ! /usr/bin/time -f "real=%e\nuser=%U\nsys=%S\nmaxrss=%M\navgrss=%t\nminflt=%R\nmajflt=%F\nnvcsw=%w\nnivcsw=%c" \
            -o "$TIME_FILE" \
            ctr run --rm \
            --seccomp \
            --read-only \
            --memory-limit "$MEMORY_LIMIT" \
            --cpus "$CPU_LIMIT" \
            --uidmap "$UID_MAP" \
            --gidmap "$GID_MAP" \
            --user "$USER" \
            --hostname "$HOSTNAME" \
            "$IMAGE" \
            "$CONTAINER_NAME" \
            sh -c "$workload_cmd" > /dev/null 2>&1; then
            log_warn "Container failed: $CONTAINER_NAME (iteration $i)"
            continue  # Skip this iteration
        fi

        END_TIME=$(date +%s.%N)
        WALL_TIME=$(echo "$END_TIME - $START_TIME" | bc)

        # Parse time output
        declare -A metrics
        while IFS='=' read -r key value; do
            metrics[$key]=$value
        done < "$TIME_FILE"

        # Add to results
        if [ $i -gt 1 ]; then
            echo "," >> "$OUTPUT_FILE"
        fi

        cat >> "$OUTPUT_FILE" << EOF
      {
        "iteration": $i,
        "wall_time": $WALL_TIME,
        "real_time": ${metrics[real]},
        "user_time": ${metrics[user]},
        "sys_time": ${metrics[sys]},
        "max_rss_kb": ${metrics[maxrss]},
        "minor_faults": ${metrics[minflt]},
        "major_faults": ${metrics[majflt]},
        "voluntary_context_switches": ${metrics[nvcsw]},
        "involuntary_context_switches": ${metrics[nivcsw]}
      }
EOF

        # Progress indicator
        echo -ne "\r  Progress: $i/$ITERATIONS"
    done

    echo ""  # New line after progress
    echo "" >> "$OUTPUT_FILE"
    echo -n "    ]" >> "$OUTPUT_FILE"
done

echo "" >> "$OUTPUT_FILE"
echo "  }," >> "$OUTPUT_FILE"
echo "  \"parallel_tests\": {" >> "$OUTPUT_FILE"

# ========================================
# PARALLEL TESTS (multiple containers)
# ========================================
log_info "Starting parallel tests..."

first_parallel=true
for parallel_count in "${PARALLEL_COUNTS[@]}"; do
    if [ "$first_parallel" = true ]; then
        first_parallel=false
    else
        echo "," >> "$OUTPUT_FILE"
    fi

    echo "    \"parallel_${parallel_count}\": [" >> "$OUTPUT_FILE"

    log_test "Parallel test: ${parallel_count} containers ($ITERATIONS iterations)"

    for i in $(seq 1 $ITERATIONS); do
        # Run multiple containers in parallel
        START_TIME=$(date +%s.%N)

        pids=()
        failed_count=0
        for j in $(seq 1 $parallel_count); do
            CONTAINER_NAME="${CONTAINER_NAME_PREFIX}-parallel-${parallel_count}-${i}-${j}"
            (
                ctr run --rm \
                    --seccomp \
                    --read-only \
                    --memory-limit "$MEMORY_LIMIT" \
                    --cpus "$CPU_LIMIT" \
                    --uidmap "$UID_MAP" \
                    --gidmap "$GID_MAP" \
                    --user "$USER" \
                    --hostname "$HOSTNAME" \
                    "$IMAGE" \
                    "$CONTAINER_NAME" \
                    sh -c "echo hello" 2>&1 | tee -a "$TEMP_DIR/container_${parallel_count}_${i}_${j}.log" > /dev/null
            ) &
            pids+=($!)
        done

        # Wait for all containers to complete, track failures
        for pid in "${pids[@]}"; do
            if ! wait $pid; then
                ((failed_count++)) || true
            fi
        done

        END_TIME=$(date +%s.%N)
        TOTAL_TIME=$(echo "$END_TIME - $START_TIME" | bc)
        AVG_TIME=$(echo "$TOTAL_TIME / $parallel_count" | bc -l)

        # Log failures if any
        if [ $failed_count -gt 0 ]; then
            log_warn "Iteration $i: $failed_count/$parallel_count containers failed"
        fi

        # Add to results
        if [ $i -gt 1 ]; then
            echo "," >> "$OUTPUT_FILE"
        fi

        cat >> "$OUTPUT_FILE" << EOF
      {
        "iteration": $i,
        "parallel_count": $parallel_count,
        "total_time": $TOTAL_TIME,
        "avg_time_per_container": $AVG_TIME,
        "failed_count": $failed_count
      }
EOF

        # Progress indicator
        echo -ne "\r  Progress: $i/$ITERATIONS"
    done

    echo ""  # New line after progress
    echo "" >> "$OUTPUT_FILE"
    echo -n "    ]" >> "$OUTPUT_FILE"
done

# Close JSON
echo "" >> "$OUTPUT_FILE"
echo "  }" >> "$OUTPUT_FILE"
echo "}" >> "$OUTPUT_FILE"

# Mark as completed to prevent cleanup from modifying the file
BENCHMARK_COMPLETED=true

log_info "Benchmark completed! Results saved to: $OUTPUT_FILE"
log_info "Run 'python3 analyze_results.py $OUTPUT_FILE' to see statistics"

# Check if there were any container logs with errors
if ls "$TEMP_DIR"/container_*.log > /dev/null 2>&1; then
    if grep -q -i "error\|failed" "$TEMP_DIR"/container_*.log 2>/dev/null; then
        log_warn "Some container errors were logged. Check logs in: $TEMP_DIR"
        log_warn "Keeping temp directory for inspection: $TEMP_DIR"
    else
        rm -rf "$TEMP_DIR"
    fi
else
    rm -rf "$TEMP_DIR"
fi
