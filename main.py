#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
医嘱计费病历时间线断点检测工具 - 便捷入口

支持直接运行 python main.py 或双击运行
"""

import sys
import os

# 确保 src 目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.cli import main

if __name__ == '__main__':
    sys.exit(main())