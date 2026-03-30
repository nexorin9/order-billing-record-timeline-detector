"""
支持 python -m order_billing_timeline_detector 调用
"""

import sys

from .cli import main

if __name__ == '__main__':
    sys.exit(main())