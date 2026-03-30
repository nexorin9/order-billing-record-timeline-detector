"""
日志模块：配置日志格式和输出（控制台+文件日志）
"""

import logging
import sys
import os
from typing import Optional


# 默认日志配置
DEFAULT_LOG_CONFIG = {
    "level": "INFO",
    "log_dir": "logs",
    "log_file": "detector.log",
    "console_output": True,
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S",
}


class Logger:
    """日志管理器类"""

    _instance: Optional['Logger'] = None
    _initialized: bool = False

    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化日志管理器"""
        if Logger._initialized:
            return
        self._logger: Optional[logging.Logger] = None
        self._log_dir: str = DEFAULT_LOG_CONFIG["log_dir"]
        self._log_file: str = DEFAULT_LOG_CONFIG["log_file"]
        Logger._initialized = True

    def setup(
        self,
        level: str = DEFAULT_LOG_CONFIG["level"],
        log_dir: Optional[str] = None,
        log_file: Optional[str] = None,
        console_output: bool = True,
        format_string: Optional[str] = None,
        date_format: Optional[str] = None,
        verbose: bool = False
    ) -> 'Logger':
        """
        配置日志系统

        Args:
            level: 日志级别 ('DEBUG', 'INFO', 'WARNING', 'ERROR')
            log_dir: 日志目录路径
            log_file: 日志文件名
            console_output: 是否输出到控制台
            format_string: 日志格式字符串
            date_format: 日期格式字符串
            verbose: 是否详细输出（等同于 level='DEBUG'）

        Returns:
            Logger实例
        """
        if verbose:
            level = "DEBUG"

        # 创建logger
        logger = logging.getLogger("order_billing_detector")
        logger.setLevel(getattr(logging, level.upper(), logging.INFO))
        logger.handlers.clear()

        # 设置格式
        fmt = format_string or DEFAULT_LOG_CONFIG["format"]
        datefmt = date_format or DEFAULT_LOG_CONFIG["date_format"]
        formatter = logging.Formatter(fmt=fmt, datefmt=datefmt)

        # 控制台处理器
        if console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.DEBUG if verbose else getattr(logging, level.upper(), logging.INFO))
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

        # 文件处理器
        if log_dir or log_file:
            self._log_dir = log_dir or DEFAULT_LOG_CONFIG["log_dir"]
            self._log_file = log_file or DEFAULT_LOG_CONFIG["log_file"]

            # 确保日志目录存在
            abs_log_dir = os.path.abspath(self._log_dir)
            os.makedirs(abs_log_dir, exist_ok=True)

            # 创建文件处理器
            file_handler = logging.FileHandler(
                os.path.join(abs_log_dir, self._log_file),
                encoding='utf-8'
            )
            file_handler.setLevel(logging.DEBUG)  # 文件记录所有级别的日志
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        self._logger = logger
        return self

    def get_logger(self) -> logging.Logger:
        """
        获取日志记录器

        Returns:
            Logger实例
        """
        if self._logger is None:
            self.setup()
        return self._logger

    def debug(self, message: str, *args, **kwargs) -> None:
        """记录DEBUG级别日志"""
        if self._logger:
            self._logger.debug(message, *args, **kwargs)

    def info(self, message: str, *args, **kwargs) -> None:
        """记录INFO级别日志"""
        if self._logger:
            self._logger.info(message, *args, **kwargs)

    def warning(self, message: str, *args, **kwargs) -> None:
        """记录WARNING级别日志"""
        if self._logger:
            self._logger.warning(message, *args, **kwargs)

    def error(self, message: str, *args, **kwargs) -> None:
        """记录ERROR级别日志"""
        if self._logger:
            self._logger.error(message, *args, **kwargs)

    def exception(self, message: str, *args, **kwargs) -> None:
        """记录异常日志（包含堆栈信息）"""
        if self._logger:
            self._logger.exception(message, *args, **kwargs)


# 模块级函数，方便使用


def setup_logging(
    verbose: bool = False,
    log_dir: Optional[str] = None,
    log_file: Optional[str] = None,
    level: str = "INFO"
) -> logging.Logger:
    """
    快速配置日志（模块级函数）

    Args:
        verbose: 是否详细输出
        log_dir: 日志目录
        log_file: 日志文件
        level: 日志级别

    Returns:
        Logger实例
    """
    logger_manager = Logger()
    logger_manager.setup(
        level=level,
        log_dir=log_dir,
        log_file=log_file,
        verbose=verbose
    )
    return logger_manager.get_logger()


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    获取日志记录器

    Args:
        name: 日志记录器名称（默认为'order_billing_detector'）

    Returns:
        Logger实例
    """
    if name:
        return logging.getLogger(f"order_billing_detector.{name}")
    return Logger().get_logger()