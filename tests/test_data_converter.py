"""
数据转换器单元测试
"""

import json
import os
import tempfile
import pytest
import pandas as pd

from src.data_converter import DataConverter


class TestDataConverter:
    """DataConverter 类的单元测试"""

    @pytest.fixture
    def converter(self):
        """创建 DataConverter 实例"""
        return DataConverter()

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def sample_excel_path(self, temp_dir):
        """创建示例 Excel 文件"""
        path = os.path.join(temp_dir, "sample.xlsx")
        df = pd.DataFrame({
            'patient_id': ['P001', 'P002', 'P003'],
            'order_time': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'item_name': ['检查A', '检查B', '检查C'],
            'amount': [100.0, 200.0, 300.0]
        })
        df.to_excel(path, index=False)
        return path

    @pytest.fixture
    def sample_json_path(self, temp_dir):
        """创建示例 JSON 文件"""
        path = os.path.join(temp_dir, "sample.json")
        data = [
            {'patient_id': 'P001', 'order_time': '2024-01-01', 'item_name': '检查A'},
            {'patient_id': 'P002', 'order_time': '2024-01-02', 'item_name': '检查B'},
        ]
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        return path

    @pytest.fixture
    def sample_json_dict_path(self, temp_dir):
        """创建包含键名的 JSON 文件"""
        path = os.path.join(temp_dir, "sample_dict.json")
        data = {
            'orders': [
                {'patient_id': 'P001', 'order_time': '2024-01-01', 'item_name': '检查A'},
                {'patient_id': 'P002', 'order_time': '2024-01-02', 'item_name': '检查B'},
            ]
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        return path

    @pytest.fixture
    def sample_csv_path(self, temp_dir):
        """创建示例 CSV 文件"""
        path = os.path.join(temp_dir, "sample.csv")
        df = pd.DataFrame({
            'patient_id': ['P001', 'P002'],
            'order_time': ['2024-01-01', '2024-01-02'],
            'item_name': ['检查A', '检查B'],
        })
        df.to_csv(path, index=False, encoding='utf-8')
        return path

    def test_convert_excel_to_csv(self, converter, sample_excel_path, temp_dir):
        """测试 Excel 转 CSV"""
        output_path = os.path.join(temp_dir, "output.csv")

        result = converter.convert_excel_to_csv(sample_excel_path, output_path)

        assert result == output_path
        assert os.path.exists(output_path)

        # 验证内容
        df = pd.read_csv(output_path)
        assert len(df) == 3
        assert 'patient_id' in df.columns

    def test_convert_json_to_csv(self, converter, sample_json_path, temp_dir):
        """测试 JSON 转 CSV"""
        output_path = os.path.join(temp_dir, "output.csv")

        result = converter.convert_json_to_csv(sample_json_path, output_path)

        assert result == output_path
        assert os.path.exists(output_path)

        # 验证内容
        df = pd.read_csv(output_path)
        assert len(df) == 2
        assert 'patient_id' in df.columns

    def test_convert_json_to_csv_with_key(self, converter, sample_json_dict_path, temp_dir):
        """测试带键名的 JSON 转 CSV"""
        output_path = os.path.join(temp_dir, "output.csv")

        result = converter.convert_json_to_csv(sample_json_dict_path, output_path, record_key='orders')

        assert result == output_path
        assert os.path.exists(output_path)

        # 验证内容
        df = pd.read_csv(output_path)
        assert len(df) == 2

    def test_convert_to_csv_auto_excel(self, converter, sample_excel_path, temp_dir):
        """测试自动检测并转换 Excel"""
        output_path = os.path.join(temp_dir, "output.csv")

        result = converter.convert_to_csv(sample_excel_path, output_path)

        assert result == output_path
        assert os.path.exists(output_path)

    def test_convert_to_csv_auto_json(self, converter, sample_json_path, temp_dir):
        """测试自动检测并转换 JSON"""
        output_path = os.path.join(temp_dir, "output.csv")

        result = converter.convert_to_csv(sample_json_path, output_path)

        assert result == output_path
        assert os.path.exists(output_path)

    def test_convert_to_csv_csv_file(self, converter, sample_csv_path, temp_dir):
        """测试 CSV 文件复制（不需要转换）"""
        output_path = os.path.join(temp_dir, "output.csv")

        result = converter.convert_to_csv(sample_csv_path, output_path)

        assert result == output_path
        assert os.path.exists(output_path)

    def test_convert_to_csv_unsupported_format(self, converter, temp_dir):
        """测试不支持的文件格式"""
        input_path = os.path.join(temp_dir, "sample.txt")
        output_path = os.path.join(temp_dir, "output.csv")

        with open(input_path, 'w') as f:
            f.write("some text")

        with pytest.raises(ValueError, match="不支持的文件类型"):
            converter.convert_to_csv(input_path, output_path)

    def test_convert_to_csv_file_not_found(self, converter, temp_dir):
        """测试文件不存在"""
        input_path = os.path.join(temp_dir, "not_exist.xlsx")
        output_path = os.path.join(temp_dir, "output.csv")

        with pytest.raises(FileNotFoundError):
            converter.convert_to_csv(input_path, output_path)

    def test_detect_and_convert_excel(self, converter, sample_excel_path, temp_dir):
        """测试自动检测并转换 Excel"""
        result = converter.detect_and_convert(sample_excel_path, temp_dir)

        assert 'converted' in result
        assert result['converted'].endswith('.csv')
        assert os.path.exists(result['converted'])

    def test_detect_and_convert_json(self, converter, sample_json_path, temp_dir):
        """测试自动检测并转换 JSON"""
        result = converter.detect_and_convert(sample_json_path, temp_dir)

        assert 'converted' in result
        assert result['converted'].endswith('.csv')
        assert os.path.exists(result['converted'])

    def test_detect_and_convert_csv(self, converter, sample_csv_path, temp_dir):
        """测试 CSV 文件（无需转换）"""
        result = converter.detect_and_convert(sample_csv_path, temp_dir)

        assert 'converted' in result
        assert 'note' in result
        assert '无需转换' in result['note']

    def test_batch_convert(self, converter, sample_excel_path, sample_json_path, temp_dir):
        """测试批量转换"""
        input_dir = temp_dir
        output_dir = os.path.join(temp_dir, "converted")
        os.makedirs(output_dir, exist_ok=True)

        # 创建更多测试文件
        excel_path2 = os.path.join(temp_dir, "sample2.xlsx")
        df = pd.DataFrame({'a': [1, 2], 'b': [3, 4]})
        df.to_excel(excel_path2, index=False)

        results = converter.batch_convert(input_dir, output_dir)

        assert len(results) >= 2  # 至少有 excel 和 json 文件

        success_results = [r for r in results if r['status'] == 'success']
        assert len(success_results) >= 2

    def test_batch_convert_nonexistent_dir(self, converter, temp_dir):
        """测试批量转换不存在的目录"""
        input_dir = os.path.join(temp_dir, "not_exist")
        output_dir = os.path.join(temp_dir, "converted")

        with pytest.raises(FileNotFoundError):
            converter.batch_convert(input_dir, output_dir)
