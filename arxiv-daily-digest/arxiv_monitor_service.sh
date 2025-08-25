#!/bin/bash

# arXiv 监控服务脚本 - 统一管理监控、重启和内存管理

SERVICE_NAME="arxiv_monitor"
PROJECT_DIR="."
LOG_DIR="logs"
PID_FILE="/tmp/${SERVICE_NAME}.pid"
RESTART_LOG="$LOG_DIR/restart.log"
MAX_RUNTIME_DAYS=10  # 最大运行天数，超过后自动重启
DAEMON_PID_FILE="/tmp/${SERVICE_NAME}_daemon.pid"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 全局变量
DAEMON_MODE=false

# 信号处理函数
cleanup() {
    echo -e "${GREEN}[INFO]${NC} 收到退出信号，正在清理..." | tee -a "$RESTART_LOG"
    
    # 停止监控器
    if get_process_info > /dev/null; then
        echo -e "${YELLOW}[WARN]${NC} 停止监控器..." | tee -a "$RESTART_LOG"
        stop_monitor
    fi
    
    # 清理PID文件
    rm -f "$PID_FILE"
    rm -f "$DAEMON_PID_FILE"
    
    echo -e "${GREEN}[INFO]${NC} 清理完成，退出" | tee -a "$RESTART_LOG"
    exit 0
}

# 设置信号处理
trap cleanup SIGTERM SIGINT

# 日志函数
log_info() {
    # 确保日志目录存在
    mkdir -p "$LOG_DIR"
    echo -e "${GREEN}[INFO]${NC} $1" | tee -a "$RESTART_LOG"
}

log_warn() {
    # 确保日志目录存在
    mkdir -p "$LOG_DIR"
    echo -e "${YELLOW}[WARN]${NC} $1" | tee -a "$RESTART_LOG"
}

log_error() {
    # 确保日志目录存在
    mkdir -p "$LOG_DIR"
    echo -e "${RED}[ERROR]${NC} $1" | tee -a "$RESTART_LOG"
}

log_debug() {
    # 确保日志目录存在
    mkdir -p "$LOG_DIR"
    echo -e "${BLUE}[DEBUG]${NC} $1" | tee -a "$RESTART_LOG"
}

# 日志文件管理
manage_logs() {
    # 限制重启日志大小（最大10MB）
    if [ -f "$RESTART_LOG" ]; then
        LOG_SIZE=$(stat -c%s "$RESTART_LOG" 2>/dev/null || echo 0)
        if [ "$LOG_SIZE" -gt 10485760 ]; then  # 10MB
            log_info "重启日志文件过大，正在清理..."
            tail -1000 "$RESTART_LOG" > "${RESTART_LOG}.tmp" && mv "${RESTART_LOG}.tmp" "$RESTART_LOG"
        fi
    fi
    
    # 限制监控器日志大小（最大50MB）
    MONITOR_LOG="$LOG_DIR/arxiv_monitor.log"
    if [ -f "$MONITOR_LOG" ]; then
        LOG_SIZE=$(stat -c%s "$MONITOR_LOG" 2>/dev/null || echo 0)
        if [ "$LOG_SIZE" -gt 52428800 ]; then  # 50MB
            log_info "监控器日志文件过大，正在清理..."
            tail -5000 "$MONITOR_LOG" > "${MONITOR_LOG}.tmp" && mv "${MONITOR_LOG}.tmp" "$MONITOR_LOG"
        fi
    fi
}

# 检查环境
check_environment() {
    log_info "检查运行环境..."
    
    # 检查环境变量文件
    if [ ! -f "$PROJECT_DIR/.env" ]; then
        log_error "未找到 $PROJECT_DIR/.env 文件"
        log_error "请复制 $PROJECT_DIR/.env.example 为 .env 并配置相关参数"
        exit 1
    fi
    
    # 检查Python环境
    if ! command -v python3 &> /dev/null; then
        log_error "未安装 Python3"
        exit 1
    fi
    
    # 创建日志目录
    mkdir -p "$LOG_DIR"
    
    # 管理日志文件
    manage_logs
    
    log_info "环境检查通过"
}

# 获取进程信息
get_process_info() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            echo "$PID"
            return 0
        else
            rm -f "$PID_FILE"
            return 1
        fi
    fi
    return 1
}

# 计算内存使用（不依赖bc）
calculate_memory() {
    local memory_kb="$1"
    if [ -n "$memory_kb" ] && [ "$memory_kb" -gt 0 ]; then
        # 简单的整数除法
        local memory_mb=$((memory_kb / 1024))
        echo "${memory_mb} MB"
    else
        echo "未知"
    fi
}

# 启动监控器
start_monitor() {
    log_info "启动 arXiv 监控器..."
    
    # 检查是否已在运行
    if get_process_info > /dev/null; then
        PID=$(get_process_info)
        log_warn "监控器已在运行 (PID: $PID)"
        return 0
    fi
    
    # 检查PID文件是否被锁定
    if [ -f "$PID_FILE" ]; then
        log_warn "发现旧的PID文件，正在清理..."
        rm -f "$PID_FILE"
    fi
    
    # 启动监控器
    nohup python3 arxiv_monitor.py > "$LOG_DIR/arxiv_monitor.log" 2>&1 &
    PID=$!
    
    # 等待一小段时间确保进程启动
    sleep 1
    
    # 检查进程是否真的在运行
    if ! kill -0 "$PID" 2>/dev/null; then
        log_error "监控器启动失败，进程立即退出"
        return 1
    fi
    
    # 保存PID（原子操作）
    echo "$PID" > "$PID_FILE"
    
    # 等待启动
    sleep 3
    
    # 检查是否启动成功
    if kill -0 "$PID" 2>/dev/null; then
        log_info "监控器启动成功 (PID: $PID)"
        return 0
    else
        log_error "监控器启动失败"
        rm -f "$PID_FILE"
        return 1
    fi
}

# 停止监控器
stop_monitor() {
    log_info "停止 arXiv 监控器..."
    
    if get_process_info > /dev/null; then
        PID=$(get_process_info)
        log_info "找到运行中的监控器 (PID: $PID)"
        
        # 优雅停止
        kill "$PID"
        
        # 等待进程结束，最多等待10秒
        for i in {1..10}; do
            if ! kill -0 "$PID" 2>/dev/null; then
                break
            fi
            sleep 1
        done
        
        # 检查是否停止
        if kill -0 "$PID" 2>/dev/null; then
            log_warn "进程仍在运行，强制终止..."
            kill -9 "$PID"
            sleep 2
            
            if kill -0 "$PID" 2>/dev/null; then
                log_error "无法停止监控器进程"
                return 1
            fi
        fi
        
        log_info "监控器已停止"
    else
        log_info "没有找到运行中的监控器"
    fi
    
    # 无论是否找到进程，都清理PID文件
    if [ -f "$PID_FILE" ]; then
        rm -f "$PID_FILE"
        log_info "已清理PID文件"
    fi
}

# 重启监控器
restart_monitor() {
    log_info "重启 arXiv 监控器..."
    stop_monitor
    sleep 2
    start_monitor
}

# 检查监控器状态
check_status() {
    if get_process_info > /dev/null; then
        PID=$(get_process_info)
        log_info "监控器正在运行 (PID: $PID)"
        
        # 显示运行时间
        if command -v ps > /dev/null; then
            RUNTIME=$(ps -o etime= -p "$PID" 2>/dev/null)
            if [ -n "$RUNTIME" ]; then
                log_info "运行时间: $RUNTIME"
            fi
        fi
        
        # 显示内存使用
        if command -v ps > /dev/null; then
            MEMORY=$(ps -o rss= -p "$PID" 2>/dev/null)
            if [ -n "$MEMORY" ]; then
                MEMORY_MB=$(calculate_memory "$MEMORY")
                log_info "内存使用: $MEMORY_MB"
            fi
        fi
        
        return 0
    else
        log_warn "监控器未运行"
        return 1
    fi
}

# 检查是否需要重启（基于运行时间）
check_restart_needed() {
    if get_process_info > /dev/null; then
        PID=$(get_process_info)
        
        # 获取运行时间（秒）
        if command -v ps > /dev/null; then
            RUNTIME_SEC=$(ps -o etimes= -p "$PID" 2>/dev/null)
            if [ -n "$RUNTIME_SEC" ] && [ "$RUNTIME_SEC" -gt 0 ]; then
                RUNTIME_DAYS=$((RUNTIME_SEC / 86400))
                
                if [ "$RUNTIME_DAYS" -ge "$MAX_RUNTIME_DAYS" ]; then
                    log_warn "监控器已运行 $RUNTIME_DAYS 天，超过最大运行时间 $MAX_RUNTIME_DAYS 天"
                    log_info "执行自动重启以防止内存泄漏..."
                    restart_monitor
                    return 0
                fi
            fi
        fi
    fi
    
    return 1
}

# 显示日志
show_logs() {
    log_info "显示最近的日志..."
    
    if [ -f "$LOG_DIR/arxiv_monitor.log" ]; then
        echo "=== arXiv 监控器日志 ==="
        tail -30 "$LOG_DIR/arxiv_monitor.log"
    else
        log_warn "日志文件不存在: $LOG_DIR/arxiv_monitor.log"
    fi
}

# 显示帮助信息
show_help() {
    echo "arXiv 监控服务管理脚本"
    echo ""
    echo "用法: $0 [命令]"
    echo ""
    echo "命令:"
    echo "  start     启动监控器"
    echo "  stop      停止监控器"
    echo "  restart   重启监控器"
    echo "  status    检查监控器状态"
    echo "  logs      显示最近日志"
    echo "  daemon    以守护进程模式运行（自动重启）"
    echo "  help      显示此帮助信息"
    echo ""
    echo "示例:"
    echo "  $0 start      # 启动监控器"
    echo "  $0 status     # 检查状态"
    echo "  $0 daemon     # 守护进程模式"
}

# 守护进程模式
daemon_mode() {
    DAEMON_MODE=true
    log_info "启动守护进程模式..."
    log_info "监控器将自动重启以防止内存泄漏"
    log_info "最大运行时间: $MAX_RUNTIME_DAYS 天"
    
    # 保存守护进程PID
    echo $$ > "$DAEMON_PID_FILE"
    
    # 启动监控器
    start_monitor
    
    # 守护进程循环
    while true; do  # 使用无限循环，通过信号处理退出
        sleep 3600  # 每小时检查一次
        
        # 管理日志文件
        manage_logs
        
        # 检查监控器是否还在运行
        if ! get_process_info > /dev/null; then
            log_warn "监控器已停止，重新启动..."
            start_monitor
            continue
        fi
        
        # 检查是否需要重启
        if check_restart_needed; then
            log_info "自动重启完成"
        fi
    done
    
    log_info "守护进程模式退出"
}

# 主函数
main() {
    case "${1:-help}" in
        start)
            check_environment
            start_monitor
            ;;
        stop)
            stop_monitor
            ;;
        restart)
            check_environment
            restart_monitor
            ;;
        status)
            check_status
            ;;
        logs)
            show_logs
            ;;
        daemon)
            check_environment
            daemon_mode
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            log_error "未知命令: $1"
            show_help
            exit 1
            ;;
    esac
}

# 执行主函数
main "$@"
