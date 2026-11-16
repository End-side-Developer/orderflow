#!/usr/bin/env bash
set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

INFRA_DIR="$REPO_ROOT/app/infra"
BACKEND_DIR="$REPO_ROOT/app/backend"
WORKER_DIR="$REPO_ROOT/app/worker"
FRONTEND_DIR="$REPO_ROOT/app/frontend"
INTELLIGENCE_DIR="$REPO_ROOT/app/intelligence"
DATA_PIPELINES_DIR="$REPO_ROOT/app/data-pipelines"
VENV_DIR="$REPO_ROOT/.venv"
LOG_DIR="$REPO_ROOT/tmp/startup-logs"

mkdir -p "$LOG_DIR"

# Colors
CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

step() {
    echo -e "\n${CYAN}==> $1${NC}"
}

success() {
    echo -e "${GREEN}✓ $1${NC}"
}

warn() {
    echo -e "${YELLOW}! $1${NC}"
}

error() {
    echo -e "${RED}✗ $1${NC}" >&2
}

is_port_listening() {
    local port="$1"
    lsof -i :"$port" -sTCP:LISTEN >/dev/null 2>&1
}

# Returns 0 if the port is free, 1 if OrderFlow's own service already holds it.
# Exits if an unrelated process (e.g. another project's dev server) holds it.
ensure_port_available() {
    local port="$1"
    local name="$2"
    local expected_dir="$3"
    local pid cwd

    pid="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | head -1)"
    [ -z "$pid" ] && return 0

    cwd="$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')"
    if [ "$cwd" = "$expected_dir" ]; then
        warn "$name already running on port $port (PID $pid)"
        return 1
    fi

    error "Port $port is held by a process that is not OrderFlow's $name:"
    error "  PID $pid: $(ps -o command= -p "$pid")"
    error "  cwd: ${cwd:-unknown}"
    error "Stop that process (or free port $port) and re-run this script."
    exit 1
}

wait_for_port() {
    local port="$1"
    local name="$2"
    local timeout="${3:-60}"
    local count=0

    while ! is_port_listening "$port"; do
        if [ "$count" -ge "$timeout" ]; then
            error "$name did not start listening on port $port within $timeout seconds."
            return 1
        fi
        sleep 1
        count=$((count + 1))
    done
    success "$name is ready on port $port"
}

get_python() {
    if [ -f "$VENV_DIR/bin/python" ]; then
        echo "$VENV_DIR/bin/python"
    elif command -v python3.12 >/dev/null 2>&1; then
        echo "$(command -v python3.12)"
    elif command -v python3 >/dev/null 2>&1; then
        echo "$(command -v python3)"
    else
        error "Python not found. Please create the root virtual environment first."
        exit 1
    fi
}

ensure_env_files() {
    step "Checking environment configuration files"
    local dirs=("$INFRA_DIR" "$BACKEND_DIR" "$WORKER_DIR" "$FRONTEND_DIR" "$INTELLIGENCE_DIR" "$DATA_PIPELINES_DIR")
    for dir in "${dirs[@]}"; do
        if [ -f "$dir/.env.example" ] && [ ! -f "$dir/.env" ]; then
            cp "$dir/.env.example" "$dir/.env"
            warn "Created $dir/.env from example template"
        fi
    done
    success "Environment files are in place"
}

check_docker() {
    if ! command -v docker >/dev/null 2>&1; then
        error "Docker is not installed or not in PATH."
        exit 1
    fi
    if ! docker info >/dev/null 2>&1; then
        error "Docker daemon is not running. Please start Docker Desktop first."
        exit 1
    fi
}

start_infra() {
    step "Starting infrastructure stack (Docker Compose)"
    check_docker
    cd "$INFRA_DIR"
    docker compose up -d
    
    wait_for_port 5432 "PostgreSQL" 30
    wait_for_port 6379 "Redis" 30
    wait_for_port 9000 "MinIO API" 30
    wait_for_port 7233 "Temporal Server" 60
}

run_migrations() {
    step "Running database migrations (Alembic)"
    local py
    py="$(get_python)"
    cd "$BACKEND_DIR"
    "$py" -m alembic -c alembic.ini upgrade head
    success "Database migrations up to date"
}

seed_demo_data() {
    step "Seeding demo accounts and advocate profiles"
    local py
    py="$(get_python)"
    cd "$BACKEND_DIR"
    "$py" -m scripts.seed_demo_advocates
    success "Demo data seeded"
}

start_detached() {
    local dir="$1"
    local name="$2"
    shift 2
    local py
    py="$(get_python)"
    "$py" -c '
import subprocess, sys
cwd = sys.argv[1]
name = sys.argv[2]
out_log = sys.argv[3]
err_log = sys.argv[4]
pid_file = sys.argv[5]
cmd = sys.argv[6:]
proc = subprocess.Popen(
    cmd,
    cwd=cwd,
    stdin=subprocess.DEVNULL,
    stdout=open(out_log, "w"),
    stderr=open(err_log, "w"),
    start_new_session=True
)
with open(pid_file, "w") as f:
    f.write(str(proc.pid))
' "$dir" "$name" "$LOG_DIR/$name.out.log" "$LOG_DIR/$name.err.log" "$LOG_DIR/$name.pid" "$@"
}

start_backend() {
    step "Starting Backend API service (port 8000)"
    if ! ensure_port_available 8000 "Backend" "$BACKEND_DIR"; then
        return 0
    fi
    local py
    py="$(get_python)"
    start_detached "$BACKEND_DIR" "backend" "$py" -m uvicorn orderflow_api.main:app --host 0.0.0.0 --port 8000
    wait_for_port 8000 "Backend API" 30
}

start_worker() {
    step "Starting Worker service"
    if pgrep -f "orderflow_worker.main" >/dev/null 2>&1; then
        warn "Worker is already running"
        return 0
    fi
    local py
    py="$(get_python)"
    start_detached "$WORKER_DIR" "worker" "$py" -m orderflow_worker.main
    success "Worker service started (PID $(cat "$LOG_DIR/worker.pid"))"
}

start_frontend() {
    step "Starting Frontend service (port 3000)"
    if ! ensure_port_available 3000 "Frontend" "$FRONTEND_DIR"; then
        return 0
    fi
    start_detached "$FRONTEND_DIR" "frontend" ./node_modules/.bin/next dev -p 3000
    wait_for_port 3000 "Frontend" 60
}

stop_stack() {
    step "Stopping OrderFlow stack"
    
    for proc in backend worker frontend; do
        if [ -f "$LOG_DIR/$proc.pid" ]; then
            local pid
            pid="$(cat "$LOG_DIR/$proc.pid")"
            if kill -0 "$pid" >/dev/null 2>&1; then
                kill "$pid" 2>/dev/null || true
                success "Stopped $proc (PID $pid)"
            fi
            rm -f "$LOG_DIR/$proc.pid"
        fi
    done

    # Kill any lingering listeners on 8000 or 3000
    pkill -f "uvicorn orderflow_api.main:app" 2>/dev/null || true
    pkill -f "orderflow_worker.main" 2>/dev/null || true
    pkill -f "next dev" 2>/dev/null || true

    if command -v docker >/dev/null 2>&1; then
        cd "$INFRA_DIR"
        docker compose down 2>/dev/null || true
        success "Docker containers stopped"
    fi

    success "OrderFlow stack stopped completely."
}

show_status() {
    step "OrderFlow Status"
    echo "Containers:"
    docker compose -f "$INFRA_DIR/docker-compose.yml" ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}" 2>/dev/null || echo "Docker not running"

    echo -e "\nServices:"
    for port_info in "3000:Frontend" "8000:Backend API" "7233:Temporal" "5432:PostgreSQL" "6379:Redis" "9000:MinIO API" "9001:MinIO Console" "5001:LibreTranslate" "16686:Jaeger UI"; do
        port="${port_info%%:*}"
        name="${port_info##*:}"
        if is_port_listening "$port"; then
            echo -e "  $name (port $port): ${GREEN}RUNNING${NC}"
        else
            echo -e "  $name (port $port): ${RED}STOPPED${NC}"
        fi
    done
}

case "${1:-}" in
    --stop)
        stop_stack
        exit 0
        ;;
    --status)
        show_status
        exit 0
        ;;
    --infra-only)
        ensure_env_files
        start_infra
        run_migrations
        seed_demo_data
        exit 0
        ;;
    --backend-only)
        ensure_env_files
        start_infra
        run_migrations
        seed_demo_data
        start_backend
        exit 0
        ;;
    *)
        ensure_env_files
        start_infra
        run_migrations
        seed_demo_data
        start_backend
        start_worker
        start_frontend
        
        echo -e "\n${GREEN}======================================================${NC}"
        echo -e "${GREEN}       OrderFlow Local Environment is Ready!          ${NC}"
        echo -e "${GREEN}======================================================${NC}"
        echo -e "  Frontend Web UI:   ${CYAN}http://localhost:3000${NC}"
        echo -e "  Backend API:       ${CYAN}http://localhost:8000/health${NC}"
        echo -e "  Backend OpenAPI:   ${CYAN}http://localhost:8000/docs${NC}"
        echo -e "  MinIO Console:     ${CYAN}http://localhost:9001${NC} (minioadmin / minioadmin)"
        echo -e "  Jaeger Tracing:    ${CYAN}http://localhost:16686${NC}"
        echo -e "  Temporal Server:   ${CYAN}localhost:7233${NC}"
        echo -e "  Log Directory:     ${CYAN}$LOG_DIR${NC}"
        echo -e "\n${YELLOW}Demo Seed Credentials:${NC}"
        echo -e "  All accounts use password: Orderflow@123"
        echo -e "  Government Reviewer:  gov.reviewer@orderflow.example"
        echo -e "  Judge:                judge.demo@orderflow.example"
        echo -e "  Citizen:              citizen.demo@orderflow.example"
        echo -e "  Advocates (verified): adv.approved@ adv.criminal@ adv.tax@ adv.ipr@ adv.family@ (orderflow.example)"
        echo -e "  Advocate (pending):   adv.pending@orderflow.example"
        echo -e "\nTo stop all services anytime, run: ${CYAN}./scripts/start-orderflow.sh --stop${NC}"
        ;;
esac
