#!/usr/bin/env python3
"""
arXiv 定时检测脚本
每天UTC时间定时检测arXiv是否有更新，如果有更新则执行main程序
"""

import os
import sys
import time
import logging
import subprocess
import signal
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 添加项目路径
project_dir = os.path.dirname(__file__)  # 当前文件就在项目目录中
sys.path.insert(0, project_dir)

from config import load_settings
from arxiv_fetch import fetch_new_page, extract_header_date_and_ids

# 全局变量
running = True

# 信号处理函数
def signal_handler(signum, frame):
    """处理退出信号"""
    global running
    # 使用print而不是logger，因为logger可能还没有初始化
    print(f"收到信号 {signum}，准备优雅退出...")
    running = False

# 配置日志
def setup_logging():
    """配置日志系统"""
    # 创建logs目录
    log_dir = os.path.join(project_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    
    # 日志文件路径
    log_file = os.path.join(log_dir, "arxiv_monitor.log")
    
    # 自定义UTC时间格式化器
    class UTCTimeFormatter(logging.Formatter):
        def formatTime(self, record, datefmt=None):
            # 使用UTC时间格式化时间戳
            dt = datetime.fromtimestamp(record.created, timezone.utc)
            if datefmt:
                return dt.strftime(datefmt) + ' UTC+0'
            else:
                return dt.strftime('%Y-%m-%d %H:%M:%S') + ' UTC+0'
    
    # 配置日志格式
    formatter = UTCTimeFormatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 获取根日志器
    logger = logging.getLogger()
    
    # 清除现有的处理器，避免重复添加
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # 文件处理器（记录所有日志）
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    # 控制台处理器（只记录关键信息）
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    # 配置根日志器
    logger.setLevel(logging.DEBUG)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger

logger = setup_logging()

class ArxivMonitor:
    def __init__(self, skip_wait=False):
        """初始化监控器"""
        try:
            self.settings = load_settings()
            self.main_script = os.path.join(project_dir, "main.py")
            self.max_retry_hours = 3  # 最大重试3小时
            self.check_interval = 10  # 每10分钟检查一次
            self.skip_wait = skip_wait  # 是否跳过等待UTC 0点
            
            # 验证配置
            if not self.settings.ai_api_key:
                logger.warning("⚠️ AI API密钥未配置")
            if not self.settings.smtp_host:
                logger.warning("⚠️ SMTP配置未完成")
                
            logger.info("✅ 监控器初始化成功")
        except Exception as e:
            logger.error(f"❌ 监控器初始化失败: {e}")
            raise
        
    def get_current_date(self):
        """获取当前UTC日期字符串"""
        return datetime.now(timezone.utc).strftime('%Y-%m-%d')
    
    def get_utc_time_str(self):
        """获取格式化的UTC时间字符串"""
        return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC+0')
    
    def has_today_file(self):
        """检查是否已经有今天的文件"""
        current_date = self.get_current_date()
        data_dir = os.path.join(project_dir, "data")
        
        # 检查是否有今天的CSV文件（支持多种分类名称）
        import glob
        csv_pattern = os.path.join(data_dir, f"arxiv_*_{current_date}.csv")
        csv_files = glob.glob(csv_pattern)
        if csv_files:
            logger.info(f"✅ 发现今天的CSV文件: {csv_files[0]}")
            return True
            
        # 检查是否有今天的AI筛选结果文件
        ai_files = glob.glob(os.path.join(data_dir, f"ai_filter_result_{current_date.replace('-', '')}*.json"))
        if ai_files:
            logger.info(f"✅ 发现今天的AI筛选结果文件: {ai_files[0]}")
            return True
            
        logger.info(f"📁 未发现今天的文件，需要处理")
        return False
    
    def check_arxiv_update(self):
        """检查arXiv是否有更新"""
        try:
            logger.info("🔍 检查arXiv更新...")
            
            # 获取arXiv页面
            html = fetch_new_page(self.settings.arxiv_new_url)
            header_day, ids = extract_header_date_and_ids(html)
            
            current_date = self.get_current_date()
            logger.info(f"📅 当前UTC日期: {current_date}, arXiv页面日期: {header_day}")
            
            # 检查日期是否匹配
            if header_day == current_date:
                logger.info(f"✅ 发现今日更新！抓取到 {len(ids)} 条论文")
                return True, header_day, ids
            else:
                logger.info(f"⏳ 暂无今日更新，arXiv页面日期: {header_day}")
                return False, header_day, ids
                
        except Exception as e:
            logger.error(f"❌ 检查arXiv更新失败: {e}")
            return False, None, []
    
    def run_main_program(self):
        """运行主程序"""
        try:
            logger.info("🚀 启动主程序...")
            
            # 切换到项目目录
            original_dir = os.getcwd()
            os.chdir(project_dir)
            
            # 运行main.py，实时显示输出
            logger.info("=" * 50)
            logger.info("📋 主程序输出:")
            logger.info("=" * 50)
            
            result = subprocess.run(
                [sys.executable, "-u", "main.py"],  # -u 参数禁用输出缓冲
                capture_output=False,  # 不捕获输出，让它直接显示
                text=True,
                timeout=600,  # 10分钟超时
                bufsize=0  # 无缓冲
            )
            
            # 恢复原目录
            os.chdir(original_dir)
            
            logger.info("=" * 50)
            logger.info("📋 主程序输出结束")
            logger.info("=" * 50)
            
            if result.returncode == 0:
                logger.info("✅ 主程序执行成功")
                return True
            else:
                logger.error(f"❌ 主程序执行失败 (返回码: {result.returncode})")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("❌ 主程序执行超时 (10分钟)")
            return False
        except Exception as e:
            logger.error(f"❌ 运行主程序时出错: {e}")
            return False
    
    def should_skip_today(self):
        """检查是否应该跳过今天"""
        current_time = datetime.now(timezone.utc)
        current_hour = current_time.hour
        
        # 首先检查是否已经有今天的文件
        if self.has_today_file():
            logger.info("✅ 今天已经处理过，跳过")
            return True
        
        # 如果UTC时间超过5点，检查arXiv是否有更新
        if current_hour >= 5:
            try:
                logger.info("🔍 UTC时间已超过5点，检查arXiv是否有更新...")
                
                # 获取arXiv页面
                html = fetch_new_page(self.settings.arxiv_new_url)
                header_day, ids = extract_header_date_and_ids(html)
                
                current_date = self.get_current_date()
                logger.info(f"📅 当前UTC日期: {current_date}, arXiv页面日期: {header_day}")
                
                # 如果arXiv页面日期不是今天，说明今天没有更新
                if header_day != current_date:
                    logger.info(f"⏭️ UTC时间已过5点且arXiv无更新，跳过今天")
                    logger.info(f"📊 arXiv页面显示日期: {header_day}，当前日期: {current_date}")
                    return True
                else:
                    logger.info(f"✅ 虽然UTC时间已过5点，但arXiv页面显示今天有更新，继续监控")
                    return False
                    
            except Exception as e:
                logger.error(f"❌ 检查arXiv更新状态失败: {e}")
                # 出错时保守处理，继续监控
                return False
        
        logger.info("✅ 当前时间未过5点，继续监控等待arXiv更新")
        return False

    def wait_until_utc_midnight(self):
        """等待到UTC时间0点"""
        now = datetime.now(timezone.utc)
        target_time = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        wait_seconds = (target_time - now).total_seconds()
        
        if wait_seconds > 0:
            wait_hours = int(wait_seconds // 3600)
            wait_minutes = int((wait_seconds % 3600) // 60)
            logger.info(f"⏰ 等待到UTC+0时间0点，还需等待 {wait_hours}小时{wait_minutes}分钟")
            # logger.info(f"⏰ 当前时间: {self.get_utc_time_str()}")
            
            # 分段等待，每10分钟检查一次退出标志
            while wait_seconds > 0 and running:
                sleep_time = min(600, wait_seconds)  # 最多等待10分钟
                time.sleep(sleep_time)
                wait_seconds -= sleep_time
                
                if not running:
                    logger.info("⏹️ 等待被中断")
                    return
        
        logger.info("🎉 UTC+0时间0点已到，开始监控arXiv更新")
    
    def monitor_loop(self):
        """监控循环 - 使用迭代循环确保长期稳定运行"""
        logger.info("🔄 开始arXiv监控循环")
        
        while running:  # 检查全局运行标志
            try:
                logger.info("=" * 50)
                logger.info(f"🔄 开始新的监控周期 - {self.get_utc_time_str()}")
                
                # 检查是否需要重置计数器（每10天重置一次）
                current_date = self.get_current_date()
                # 移除自动重启逻辑，由shell脚本管理
                
                # 检查是否应该跳过今天
                if self.should_skip_today():
                    logger.info("⏭️ 跳过今天，等待新一天UTC 0点")
                    # 等待到新一天UTC 0点
                    self.wait_until_utc_midnight()
                    if not running:  # 检查是否应该退出
                        break
                    logger.info("🔄 新一天已到，开始新的监控周期")
                    continue  # 继续下一个循环，而不是递归调用
                
                # 如果当前时间已经过了UTC 0点，立即开始监控
                current_hour = datetime.now(timezone.utc).hour
                if current_hour > 0 or not self.skip_wait:
                    logger.info("✅ 当前时间已过UTC 0点，立即开始监控")
                else:
                    logger.info("⚠️ 跳过等待UTC 0点，立即开始监控（测试模式）")
                
                # 开始当天的监控
                success = self.monitor_single_day()
                
                if success:
                    logger.info("✅ 当天任务完成，等待新一天继续")
                    # 等待到新一天UTC 0点，然后继续下一个循环
                    self.wait_until_utc_midnight()
                    if not running:  # 检查是否应该退出
                        break
                    logger.info("🔄 新一天已到，开始新的监控周期")
                    continue
                else:
                    logger.warning("⚠️ 当天任务未完成，等待新一天重试")
                    # 即使失败也等待到新一天，避免无限重试
                    self.wait_until_utc_midnight()
                    if not running:  # 检查是否应该退出
                        break
                    logger.info("🔄 新一天已到，开始新的监控周期")
                    continue
                    
            except KeyboardInterrupt:
                logger.info("⚠️ 收到中断信号，退出监控")
                break
            except Exception as e:
                logger.error(f"❌ 监控循环出现严重错误: {e}")
                import traceback
                logger.error(f"详细错误信息: {traceback.format_exc()}")
                
                # 即使出现严重错误，也等待一段时间后重试，而不是退出
                logger.info("⏳ 等待30分钟后重试...")
                for i in range(30):  # 30分钟，每分钟检查一次退出标志
                    if not running:
                        break
                    time.sleep(60)
                if not running:
                    break
                continue
        
        logger.info("🏁 监控循环结束")
    
    def monitor_single_day(self):
        """监控单天的arXiv更新"""
        """返回True表示成功完成任务，False表示未完成任务"""
        start_time = datetime.now(timezone.utc)
        check_count = 0
        consecutive_failures = 0  # 连续失败次数
        
        logger.info(f"📅 开始监控 {self.get_current_date()} 的arXiv更新")
        
        while running:  # 检查全局运行标志
            check_count += 1
            current_time = datetime.now(timezone.utc)
            
            logger.info(f"📊 第 {check_count} 次检查 - {self.get_utc_time_str()}")
            
            try:
                # 检查是否应该跳过今天（在监控过程中UTC时间可能超过5点）
                if self.should_skip_today():
                    logger.info("⏭️ 监控过程中检测到应该跳过今天")
                    return False  # 返回False，让外层循环等待新一天
                
                # 检查是否有更新
                has_update, header_day, ids = self.check_arxiv_update()
                
                if has_update:
                    logger.info("🎉 检测到更新，执行主程序")
                    success = self.run_main_program()
                    if success:
                        logger.info("✅ 任务完成")
                        return True  # 返回True，表示成功完成任务
                    else:
                        consecutive_failures += 1
                        logger.warning(f"⚠️ 主程序执行失败 (连续失败: {consecutive_failures})")
                        
                        # 如果连续失败3次，增加等待时间
                        if consecutive_failures >= 3:
                            logger.warning("⚠️ 连续失败3次，增加等待时间到30分钟")
                            # 分段等待，每分钟检查退出标志
                            for i in range(30):
                                if not running:
                                    return False
                                time.sleep(60)
                            consecutive_failures = 0  # 重置失败计数
                            continue
                else:
                    consecutive_failures = 0  # 重置失败计数
                
                # 检查是否超过最大重试时间
                elapsed_hours = (current_time - start_time).total_seconds() / 3600
                if elapsed_hours >= self.max_retry_hours:
                    logger.info(f"⏰ 已监控 {elapsed_hours:.1f} 小时，未发现更新")
                    return False  # 返回False，让外层循环等待新一天
                
                # 等待下次检查
                logger.info(f"⏳ 等待 {self.check_interval} 分钟后进行下次检查...")
                # 分段等待，每分钟检查退出标志
                for i in range(self.check_interval):
                    if not running:
                        return False
                    time.sleep(60)
                
            except Exception as e:
                consecutive_failures += 1
                logger.error(f"❌ 监控循环出错: {e}")
                
                # 如果连续出错，增加等待时间
                if consecutive_failures >= 5:
                    logger.error("❌ 连续出错5次，当天监控失败")
                    return False  # 返回False，让外层循环等待新一天
                
                # 分段等待，每分钟检查退出标志
                for i in range(60):
                    if not running:
                        return False
                    time.sleep(1)
        
        logger.info("⏹️ 单天监控被中断")
        return False
    
    def run(self):
        """运行监控器"""
        logger.info("=" * 60)
        logger.info("🚀 arXiv 定时监控器启动")
        logger.info(f"📁 项目目录: {project_dir}")
        logger.info(f"⏰ 检查间隔: {self.check_interval} 分钟")
        logger.info(f"⏱️ 最大重试时间: {self.max_retry_hours} 小时")
        logger.info(f"🕐 启动时间: {self.get_utc_time_str()}")
        logger.info("=" * 60)
        
        # 设置信号处理
        # signal.signal(signal.SIGTERM, signal_handler) # 移至main函数
        # signal.signal(signal.SIGINT, signal_handler) # 移至main函数
        
        try:
            self.monitor_loop()
        except KeyboardInterrupt:
            logger.info("⚠️ 收到中断信号，退出监控")
        except RecursionError:
            logger.error("❌ 递归调用过深，退出监控")
        except Exception as e:
            logger.error(f"❌ 监控器运行出错: {e}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
        finally:
            logger.info(f"🏁 监控器退出 - {self.get_utc_time_str()}")

def main():
    """主函数"""
    import sys
    
    # 尽早设置信号处理
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    # 检查是否有 --test 参数
    skip_wait = "--test" in sys.argv
    
    monitor = ArxivMonitor(skip_wait=skip_wait)
    monitor.run()

if __name__ == "__main__":
    main() 