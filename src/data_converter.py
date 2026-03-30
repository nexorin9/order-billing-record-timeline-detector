"""
数据格式转换模块：将不同格式的数据文件转换为统一格式，方便医院信息科处理非标准导出的数据
"""

import json
import os
from pathlib import Path
from typing import Optional, Literal

import pandas as pd


class DataConverter:
    """数据格式转换器，支持 Excel/JSON 转 CSV"""

    def __init__(self):
        """初始化数据转换器"""
        pass

    def convert_excel_to_csv(self, input_path: str, output_path: str, sheet_name: Optional[str] = None) -> str:
        """
        将 Excel 文件转换为 CSV 文件

        Args:
            input_path: Excel 文件路径
            output_path: 输出 CSV 文件路径
            sheet_name: 指定的工作表名称（默认为第一个工作表）

        Returns:
            输出的 CSV 文件路径

        Raises:
            FileNotFoundError: 输入文件不存在
            ValueError: 文件格式错误
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"文件不存在: {input_path}")

        try:
            # 读取 Excel 文件
            if sheet_name:
                df = pd.read_excel(input_path, sheet_name=sheet_name)
            else:
                df = pd.read_excel(input_path)

            # 确保输出目录存在
            output_dir = os.path.dirname(output_path)
            if output_dir:
                os.makedirs(output_dir, exist_ok=True)

            # 保存为 CSV
            df.to_csv(output_path, index=False, encoding='utf-8-sig')

            return output_path

        except Exception as e:
            raise ValueError(f"Excel 转 CSV 失败: {e}")

    def convert_json_to_csv(self, input_path: str, output_path: str, record_key: Optional[str] = None) -> str:
        """
        将 JSON 文件转换为 CSV 文件

        Args:
            input_path: JSON 文件路径
            output_path: 输出 CSV 文件路径
            record_key: JSON 中记录列表的键名（如果为 None，自动推断）

        Returns:
            输出的 CSV 文件路径

        Raises:
            FileNotFoundError: 输入文件不存在
            ValueError: 文件格式错误
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"文件不存在: {input_path}")

        try:
            with open(input_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 提取记录列表
            records = None

            if isinstance(data, list):
                records = data
            elif isinstance(data, dict):
                # 优先使用指定的 record_key
                if record_key and record_key in data:
                    records = data[record_key]
                else:
                    # 自动推断：查找常见的键名
                    for key in ['orders', 'billing', 'records', 'data', 'items', 'results']:
                        if key in data and isinstance(data[key], list):
                            records = data[key]
                            break

                if records is None:
                    # 如果找不到列表，尝试将整个字典转为单条记录
                    records = [data]

            if not isinstance(records, list):
                raise ValueError(f"JSON 数据格式不支持，无法提取记录列表")

            # 转为 DataFrame
            df = pd.DataFrame(records)

            # 确保输出目录存在
            output_dir = os.path.dirname(output_path)
            if output_dir:
                os.makedirs(output_dir, exist_ok=True)

            # 保存为 CSV
            df.to_csv(output_path, index=False, encoding='utf-8-sig')

            return output_path

        except json.JSONDecodeError as e:
            raise ValueError(f"JSON 解析失败: {e}")
        except Exception as e:
            raise ValueError(f"JSON 转 CSV 失败: {e}")

    def convert_to_csv(
        self,
        input_path: str,
        output_path: str,
        target_format: Literal['csv', 'excel', 'json'] = 'csv'
    ) -> str:
        """
        将文件转换为 CSV 格式

        Args:
            input_path: 输入文件路径
            output_path: 输出 CSV 文件路径
            target_format: 目标格式（目前仅支持 csv）

        Returns:
            输出的 CSV 文件路径
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"文件不存在: {input_path}")

        ext = Path(input_path).suffix.lower()

        if ext in ['.xlsx', '.xls']:
            return self.convert_excel_to_csv(input_path, output_path)
        elif ext == '.json':
            return self.convert_json_to_csv(input_path, output_path)
        elif ext == '.csv':
            # CSV 不需要转换，直接复制
            df = pd.read_csv(input_path)
            output_dir = os.path.dirname(output_path)
            if output_dir:
                os.makedirs(output_dir, exist_ok=True)
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
            return output_path
        else:
            raise ValueError(f"不支持的文件类型: {ext}，支持的类型：.csv, .xlsx, .xls, .json")

    def detect_and_convert(self, input_path: str, output_dir: Optional[str] = None) -> dict:
        """
        自动检测文件格式并转换为 CSV

        Args:
            input_path: 输入文件路径
            output_dir: 输出目录（默认为输入文件所在目录）

        Returns:
            包含转换结果的字典 {'orders': output_path, 'billing': output_path, 'records': output_path}
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"文件不存在: {input_path}")

        if output_dir is None:
            output_dir = os.path.dirname(input_path)

        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

        ext = Path(input_path).suffix.lower()
        base_name = Path(input_path).stem

        if ext in ['.xlsx', '.xls', '.json']:
            output_path = os.path.join(output_dir, f"{base_name}.csv")
            result = self.convert_to_csv(input_path, output_path)
            return {'converted': result}
        elif ext == '.csv':
            # CSV 文件不做转换
            return {'converted': input_path, 'note': '已是 CSV 格式，无需转换'}
        else:
            raise ValueError(f"不支持的文件类型: {ext}")

    def batch_convert(
        self,
        input_dir: str,
        output_dir: str,
        file_types: Optional[list] = None
    ) -> list:
        """
        批量转换目录下的所有支持的文件

        Args:
            input_dir: 输入目录
            output_dir: 输出目录
            file_types: 要转换的文件类型列表（默认为 ['.xlsx', '.xls', '.json']）

        Returns:
            转换结果列表
        """
        if file_types is None:
            file_types = ['.xlsx', '.xls', '.json']

        if not os.path.exists(input_dir):
            raise FileNotFoundError(f"目录不存在: {input_dir}")

        os.makedirs(output_dir, exist_ok=True)

        results = []

        for root, _, files in os.walk(input_dir):
            for filename in files:
                ext = Path(filename).suffix.lower()
                if ext in file_types:
                    input_path = os.path.join(root, filename)
                    rel_path = os.path.relpath(input_path, input_dir)
                    output_path = os.path.join(output_dir, rel_path)
                    output_path = Path(output_path).with_suffix('.csv')

                    try:
                        # 确保输出子目录存在
                        os.makedirs(os.path.dirname(output_path), exist_ok=True)
                        result = self.convert_to_csv(input_path, str(output_path))
                        results.append({
                            'input': input_path,
                            'output': result,
                            'status': 'success'
                        })
                    except Exception as e:
                        results.append({
                            'input': input_path,
                            'output': None,
                            'status': 'failed',
                            'error': str(e)
                        })

        return results


def convert_to_csv(input_path: str, output_path: str, target_format: Literal['csv', 'excel', 'json'] = 'csv') -> str:
    """
    便捷函数：将文件转换为 CSV 格式

    Args:
        input_path: 输入文件路径
        output_path: 输出 CSV 文件路径
        target_format: 目标格式（目前仅支持 csv）

    Returns:
        输出的 CSV 文件路径
    """
    converter = DataConverter()
    return converter.convert_to_csv(input_path, output_path, target_format)
