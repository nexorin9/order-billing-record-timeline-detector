"""
命令行界面模块：提供CLI接口用于执行医嘱计费病历时间线断点检测
"""

import argparse
import logging
import sys
import os
from typing import Optional, List
from tqdm import tqdm

from .data_loader import DataLoader
from .timeline_engine import TimelineEngine
from .breakpoint_detector import BreakpointDetector
from .llm_explainer import LLMExplainer
from .report_generator import ReportGenerator
from .data_converter import DataConverter
from .config import load_config, Config


# Windows兼容的彩色输出
class Colors:
    """Windows兼容的ANSI颜色码"""
    # 颜色码
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    # 背景色
    BG_RED = '\033[41m'
    BG_YELLOW = '\033[43m'
    # 重置
    RESET = '\033[0m'

    # Windows环境检测
    if sys.platform == 'win32':
        # Windows CMD/PowerShell不支持ANSI直接输出，使用os.system设置
        ENABLE = False
    else:
        ENABLE = True


def colored(text: str, color: str, bold: bool = False) -> str:
    """
    为文本添加颜色（Windows兼容）

    Args:
        text: 要上色的文本
        color: 颜色码（使用 Colors 类中的常量）
        bold: 是否加粗

    Returns:
        上色后的文本
    """
    if not Colors.ENABLE:
        return text

    if bold:
        return f"{Colors.BOLD}{color}{text}{Colors.RESET}"
    return f"{color}{text}{Colors.RESET}"


def print_error(message: str, details: Optional[str] = None) -> None:
    """
    打印错误消息（带颜色高亮）

    Args:
        message: 错误消息
        details: 详细信息（可选）
    """
    print(f"\n{colored('❌ 错误', Colors.RED, bold=True)}: {colored(message, Colors.RED)}")
    if details:
        print(f"   {colored('详情:', Colors.YELLOW)} {details}")
    print(flush=True)


def print_warning(message: str) -> None:
    """
    打印警告消息

    Args:
        message: 警告消息
    """
    print(f"{colored('⚠️  警告', Colors.YELLOW, bold=True)}: {colored(message, Colors.YELLOW)}", flush=True)


def print_success(message: str) -> None:
    """
    打印成功消息

    Args:
        message: 成功消息
    """
    print(f"{colored('✅ 成功', Colors.GREEN, bold=True)}: {colored(message, Colors.GREEN)}", flush=True)


def print_info(message: str) -> None:
    """
    打印信息消息

    Args:
        message: 信息消息
    """
    print(f"{colored('ℹ️  信息', Colors.CYAN, bold=True)}: {colored(message, Colors.CYAN)}", flush=True)


def format_validation_errors(validation_results: list) -> str:
    """
    格式化验证错误消息

    Args:
        validation_results: ValidationResult 对象列表

    Returns:
        格式化的错误消息
    """
    lines = []
    for result in validation_results:
        if not result.is_valid:
            lines.append(colored(f"文件: {result.file_path}", Colors.RED, bold=True))
            if result.error_message:
                lines.append(f"  {result.error_message}")
            if result.missing_columns:
                missing_str = ", ".join([colored(col, Colors.YELLOW) for col in result.missing_columns])
                lines.append(f"  {colored('缺失必需列:', Colors.RED)} {missing_str}")
            if result.extra_columns:
                extra_str = ", ".join([colored(col, Colors.BLUE) for col in result.extra_columns])
                lines.append(f"  {colored('多余列（不影响检测）:', Colors.CYAN)} {extra_str}")
            lines.append("")  # 空行分隔

    return "\n".join(lines).strip()

# 配置日志
logger = logging.getLogger(__name__)


def setup_logging(verbose: bool = False) -> None:
    """
    配置日志格式和级别

    Args:
        verbose: 是否输出详细日志
    """
    level = logging.DEBUG if verbose else logging.INFO

    # 配置日志格式
    formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    # 文件处理器（写入 logs/ 目录）
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    file_handler = logging.FileHandler(
        os.path.join(log_dir, 'detector.log'),
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)


def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    """
    解析命令行参数

    Args:
        args: 命令行参数列表（用于测试）

    Returns:
        解析后的参数对象
    """
    parser = argparse.ArgumentParser(
        prog='order-billing-detector',
        description='医嘱计费病历时间线断点检测工具 - 自动对齐医嘱、计费、病历时间轴，检测可疑断点',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    subparsers = parser.add_subparsers(dest='command', help='子命令')

    # 检测命令（默认）
    detect_parser = subparsers.add_parser('detect', help='执行断点检测（默认命令）')
    detect_parser.epilog = '''
使用示例:
  # 基本用法（CSV文件）
  python -m order_billing_timeline_detector detect --orders data/orders.csv --billing data/billing.csv --records data/records.csv

  # 指定输出路径
  python -m order_billing_timeline_detector detect --orders data/orders.csv --billing data/billing.csv --records data/records.csv --output report.html

  # 指定数据格式
  python -m order_billing_timeline_detector detect --orders data/orders.xlsx --billing data/billing.xlsx --records data/records.xlsx --format xlsx

  # 启用LLM归因
  python -m order_billing_timeline_detector detect --orders data/orders.csv --billing data/billing.csv --records data/records.csv --llm-enable

  # 指定医院名称
  python -m order_billing_timeline_detector detect --orders data/orders.csv --billing data/billing.csv --records data/records.csv --hospital-name "某市中心医院"
'''

    detect_parser.add_argument(
        '--orders',
        required=True,
        help='医嘱数据文件路径（支持 CSV、Excel、JSON）'
    )

    detect_parser.add_argument(
        '--billing',
        required=True,
        help='计费数据文件路径（支持 CSV、Excel、JSON）'
    )

    detect_parser.add_argument(
        '--records',
        required=True,
        help='病历数据文件路径（支持 CSV、Excel、JSON）'
    )

    detect_parser.add_argument(
        '--output', '-o',
        default='output/report.html',
        help='输出报告路径（默认: output/report.html）'
    )

    detect_parser.add_argument(
        '--format', '-f',
        choices=['csv', 'xlsx', 'json', 'auto'],
        default='auto',
        help='数据文件格式（默认: auto，自动推断）'
    )

    detect_parser.add_argument(
        '--llm-enable',
        action='store_true',
        help='启用LLM归因功能（需要配置 API key）'
    )

    detect_parser.add_argument(
        '--llm-model',
        default='gpt-4o-mini',
        help='LLM模型名称（默认: gpt-4o-mini）'
    )

    detect_parser.add_argument(
        '--hospital-name',
        default='医院',
        help='报告中的医院名称（默认: 医院）'
    )

    detect_parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='输出详细日志'
    )

    detect_parser.add_argument(
        '--quiet', '-q',
        action='store_true',
        help='关闭进度输出'
    )

    detect_parser.add_argument(
        '--config',
        help='配置文件路径（YAML格式）'
    )

    detect_parser.add_argument(
        '--export-format',
        choices=['html', 'json', 'xlsx', 'all'],
        default='html',
        help='报告导出格式：html（默认）、json（结构化数据）、xlsx（多sheet Excel）、all（导出全部格式）'
    )

    # 转换命令
    convert_parser = subparsers.add_parser('convert', help='转换数据文件格式')
    convert_parser.epilog = '''
使用示例:
  # 转换 Excel 为 CSV
  python -m order_billing_timeline_detector convert --input data/orders.xlsx --output data/orders.csv

  # 转换 JSON 为 CSV
  python -m order_billing_timeline_detector convert --input data/orders.json --output data/orders.csv

  # 批量转换目录
  python -m order_billing_timeline_detector convert --batch --input-dir data/raw --output-dir data/converted
'''

    convert_parser.add_argument(
        '--input', '-i',
        help='输入文件路径（单个文件转换）'
    )

    convert_parser.add_argument(
        '--output', '-o',
        help='输出文件路径（单个文件转换）'
    )

    convert_parser.add_argument(
        '--batch',
        action='store_true',
        help='批量转换模式'
    )

    convert_parser.add_argument(
        '--input-dir',
        help='输入目录（批量转换）'
    )

    convert_parser.add_argument(
        '--output-dir',
        help='输出目录（批量转换）'
    )

    convert_parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='输出详细日志'
    )

    parsed = parser.parse_args(args)

    # 默认命令为 detect
    if parsed.command is None:
        parsed.command = 'detect'

    return parsed


def validate_inputs(args: argparse.Namespace) -> Optional[str]:
    """
    校验必要参数是否存在

    Args:
        args: 解析后的参数对象

    Returns:
        错误信息字符串；如果验证通过返回 None
    """
    command = getattr(args, 'command', 'detect')

    if command == 'detect':
        # 检查文件是否存在
        files_to_check = [
            ('orders', args.orders),
            ('billing', args.billing),
            ('records', args.records),
        ]

        for name, path in files_to_check:
            if not os.path.exists(path):
                return f"文件不存在 [{name}]: {path}"

        # 检查输出目录是否可写
        output_dir = os.path.dirname(args.output)
        if output_dir and not os.path.exists(output_dir):
            try:
                os.makedirs(output_dir, exist_ok=True)
            except Exception as e:
                return f"无法创建输出目录: {output_dir}, 错误: {e}"

    elif command == 'convert':
        if args.batch:
            # 批量模式
            if not args.input_dir:
                return "批量转换模式需要指定 --input-dir"
            if not os.path.exists(args.input_dir):
                return f"输入目录不存在: {args.input_dir}"
        else:
            # 单文件模式
            if not args.input:
                return "单文件转换需要指定 --input"
            if not os.path.exists(args.input):
                return f"文件不存在: {args.input}"
            if not args.output:
                return "单文件转换需要指定 --output"

    return None


def print_summary(report, explanations: dict, quiet: bool = False) -> None:
    """
    在终端打印简要统计

    Args:
        report: 检测报告
        explanations: 断点解释字典
        quiet: 是否安静模式
    """
    if quiet:
        return

    summary = report.get_summary()
    stats = report.timeline_engine.get_timeline_stats()

    print("\n" + "=" * 60)
    print("📊 医嘱计费病历时间线断点检测报告摘要")
    print("=" * 60)

    print(f"\n🏥 检测概况:")
    print(f"   • 被检查患者数: {stats.total_patients}")
    print(f"   • 总事件数: {stats.total_events}")
    print(f"   •   医嘱事件: {stats.order_events}")
    print(f"   •   计费事件: {stats.billing_events}")
    print(f"   •   病历事件: {stats.medical_record_events}")

    print(f"\n⚠️  断点检测结果:")
    print(f"   • 总断点数: {summary['total_breakpoints']}")

    for bp_type, count in summary['breakpoint_counts_by_type'].items():
        if count > 0:
            print(f"   •   {bp_type}: {count}")

    print(f"\n📈 置信度分布:")
    print(f"   • 高置信度 (≥80%): {summary['high_confidence_count']}")
    print(f"   • 中置信度 (50-80%): {summary['medium_confidence_count']}")
    print(f"   • 低置信度 (<50%): {summary['low_confidence_count']}")

    # 计算可疑金额
    total_amount = 0.0
    for event in report.breakpoints_by_type.get('BILLING_WITHOUT_ORDER', []):
        if event.amount:
            total_amount += event.amount
    if total_amount > 0:
        print(f"\n💰 可疑涉及金额: ¥{total_amount:,.2f}")

    print(f"\n⏱️  检测耗时: {report.detection_time:.3f}s")

    print("\n" + "=" * 60)


def error_handler(func):
    """
    异常处理装饰器

    为CLI函数提供友好的错误提示
    """
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except FileNotFoundError as e:
            print_error("文件未找到", str(e))
            logger.error(f"文件未找到: {e}")
            sys.exit(1)
        except ValueError as e:
            print_error("数据格式错误", str(e))
            logger.error(f"数据格式错误: {e}")
            sys.exit(1)
        except Exception as e:
            print_error("执行出错", str(e))
            logger.exception("CLI执行异常")
            sys.exit(1)
    return wrapper


@error_handler
def main(args: Optional[List[str]] = None) -> int:
    """
    CLI主流程

    Args:
        args: 命令行参数列表

    Returns:
        退出码（0=成功，1=失败）
    """
    # 解析参数
    parsed_args = parse_args(args)

    # 根据命令路由
    command = getattr(parsed_args, 'command', 'detect')

    if command == 'convert':
        return main_convert(parsed_args)
    else:
        return main_detect(parsed_args)


def main_convert(args: argparse.Namespace) -> int:
    """
    数据格式转换主流程

    Args:
        args: 解析后的参数对象

    Returns:
        退出码（0=成功，1=失败）
    """
    # 配置日志
    setup_logging(verbose=getattr(args, 'verbose', False))

    logger.info("=" * 50)
    logger.info("数据格式转换工具启动")
    logger.info("=" * 50)

    converter = DataConverter()

    if args.batch:
        # 批量转换模式
        logger.info(f"批量转换: {args.input_dir} -> {args.output_dir}")

        if not args.output_dir:
            print("\n❌ 批量转换需要指定 --output-dir", file=sys.stderr)
            return 1

        results = converter.batch_convert(args.input_dir, args.output_dir)

        print(f"\n📁 批量转换完成: {len(results)} 个文件")
        success_count = sum(1 for r in results if r['status'] == 'success')
        failed_count = sum(1 for r in results if r['status'] == 'failed')

        print(f"   ✅ 成功: {success_count}")
        print(f"   ❌ 失败: {failed_count}")

        for r in results:
            if r['status'] == 'failed':
                print(f"   • {r['input']}: {r.get('error', '未知错误')}")
                logger.error(f"转换失败: {r['input']} - {r.get('error', '未知错误')}")
            else:
                logger.info(f"转换成功: {r['input']} -> {r['output']}")

        print("\n✅ 批量转换任务完成！\n")
        return 0
    else:
        # 单文件转换模式
        validation_error = validate_inputs(args)
        if validation_error:
            print_error("输入验证失败", validation_error)
            logger.error(f"输入验证失败: {validation_error}")
            return 1

        print(f"\n📄 正在转换: {args.input} -> {args.output}")

        try:
            result = converter.convert_to_csv(args.input, args.output)
            print(f"   ✅ 转换成功: {result}")
            logger.info(f"转换成功: {args.input} -> {result}")
            print("\n✅ 转换任务完成！\n")
            return 0
        except Exception as e:
            print(f"\n❌ 转换失败: {e}", file=sys.stderr)
            logger.error(f"转换失败: {e}")
            return 1


def main_detect(args: argparse.Namespace) -> int:
    """
    断点检测主流程

    Args:
        args: 解析后的参数对象

    Returns:
        退出码（0=成功，1=失败）
    """
    # 配置日志
    setup_logging(verbose=getattr(args, 'verbose', False))

    logger.info("=" * 50)
    logger.info("医嘱计费病历时间线断点检测工具启动")
    logger.info("=" * 50)

    # 验证输入
    validation_error = validate_inputs(args)
    if validation_error:
        print_error("输入验证失败", validation_error)
        logger.error(f"输入验证失败: {validation_error}")
        return 1

    logger.info(f"医嘱数据: {args.orders}")
    logger.info(f"计费数据: {args.billing}")
    logger.info(f"病历数据: {args.records}")
    logger.info(f"输出报告: {args.output}")

    # 确定文件格式
    file_format = None if args.format == 'auto' else args.format

    # 加载配置
    config = load_config(args.config)

    loader = DataLoader(config=config)

    # 验证数据文件（列名检查）
    if not args.quiet:
        print("\n🔍 正在验证数据文件...")

    orders_valid = loader.validate_data(args.orders, 'orders')
    billing_valid = loader.validate_data(args.billing, 'billing')
    records_valid = loader.validate_data(args.records, 'medical_records')

    validation_results = [orders_valid, billing_valid, records_valid]
    invalid_results = [r for r in validation_results if not r.is_valid]

    if invalid_results:
        error_msg = format_validation_errors(invalid_results)
        print_error("数据文件验证失败", error_msg)
        logger.error(f"数据文件验证失败: {len(invalid_results)} 个文件有问题")
        return 1

    if not args.quiet:
        print_success("数据文件验证通过")

    # 加载数据
    if not args.quiet:
        print("\n📂 正在加载数据...")

    try:
        # 显示加载进度
        data_sources = [
            ("医嘱", args.orders),
            ("计费", args.billing),
            ("病历", args.records),
        ]

        results = {}
        for name, path in tqdm(data_sources, desc="加载数据", disable=args.quiet, leave=False):
            if name == "医嘱":
                results["orders"] = loader.load_orders(path, file_format)
            elif name == "计费":
                results["billing"] = loader.load_billing(path, file_format)
            elif name == "病历":
                results["medical_records"] = loader.load_medical_records(path, file_format)

        orders = results["orders"]
        billing = results["billing"]
        medical_records = results["medical_records"]

    except Exception as e:
        logger.error(f"数据加载失败: {e}")
        raise ValueError(f"数据加载失败: {e}")

    logger.info(f"加载完成: 医嘱 {len(orders)} 条, 计费 {len(billing)} 条, 病历 {len(medical_records)} 条")

    if not args.quiet:
        print(f"   • 医嘱记录: {len(orders)} 条")
        print(f"   • 计费记录: {len(billing)} 条")
        print(f"   • 病历记录: {len(medical_records)} 条")

    # 构建时间线
    if not args.quiet:
        print("\n🔗 正在构建时间线...")

    timeline_engine = TimelineEngine(
        orders=orders,
        billing=billing,
        medical_records=medical_records
    )

    # 使用进度条显示索引构建
    with tqdm(total=1, desc="构建索引", disable=args.quiet, leave=False) as pbar:
        timeline_engine.build_index()
        pbar.update(1)

    patient_ids = timeline_engine.get_all_patient_ids()
    timeline_stats = timeline_engine.get_timeline_stats()

    logger.info(f"时间线构建完成: {len(patient_ids)} 位患者, {timeline_stats.total_events} 个事件")

    if not args.quiet:
        print(f"   • 患者数: {len(patient_ids)}")
        print(f"   • 事件数: {timeline_stats.total_events}")

    # 检测断点
    if not args.quiet:
        print("\n🔍 正在检测断点...")

    detector = BreakpointDetector(timeline_engine)

    # 使用进度条显示检测进度
    with tqdm(total=len(patient_ids), desc="检测断点", disable=args.quiet, leave=False) as pbar:
        report = detector.detect_all()
        pbar.update(len(patient_ids))

    logger.info(f"断点检测完成: 发现 {report.total_breakpoints} 个断点")

    if not args.quiet:
        print(f"   • 检测到 {report.total_breakpoints} 个断点")
        for bp_type, events in report.breakpoints_by_type.items():
            if len(events) > 0:
                print(f"     - {bp_type.value}: {len(events)}")

    # LLM归因
    explanations = {}

    # 使用进度条显示归因生成
    with tqdm(total=report.total_breakpoints if report.total_breakpoints > 0 else 1,
              desc="🤖 LLM归因" if args.llm_enable else "📝 规则归因",
              disable=args.quiet, leave=False) as pbar:
        if args.llm_enable:
            if not args.quiet:
                print("\n🤖 正在生成LLM归因...")

            explainer = LLMExplainer()

            if explainer.is_available():
                logger.info(f"LLM归因已启用，使用模型: {explainer.get_model_name()}")
                explanations = explainer.explain_report(report)

                if not args.quiet:
                    print(f"   • 已为 {len(explanations)} 个断点生成解释")
            else:
                logger.warning("未配置 API key，LLM归因降级为规则归因")
                if not args.quiet:
                    print("   ⚠️ 未检测到 API key，使用规则归因模式")

                explanations = explainer.explain_report(report)
        else:
            # 使用规则归因
            if not args.quiet:
                print("\n📝 正在生成规则归因...")

            explainer = LLMExplainer()
            explanations = explainer.explain_report(report)

            if not args.quiet:
                print(f"   • 已为 {len(explanations)} 个断点生成解释")

        pbar.update(report.total_breakpoints if report.total_breakpoints > 0 else 1)

    # 生成报告
    if not args.quiet:
        print("\n📄 正在生成报告...")

    report_generator = ReportGenerator(
        report=report,
        explanations=explanations,
        hospital_name=args.hospital_name,
        output_path=args.output
    )

    # 根据导出格式生成报告
    export_format = getattr(args, 'export_format', 'html')
    output_paths = []

    # 计算导出任务数
    if export_format == 'all':
        export_tasks = ['html', 'json', 'xlsx']
    else:
        export_tasks = [export_format]

    # 使用进度条显示报告生成
    with tqdm(total=len(export_tasks), desc="生成报告", disable=args.quiet, leave=False) as pbar:
        if export_format in ['html', 'all']:
            output_path = report_generator.save()
            output_paths.append(output_path)
            pbar.update(1)
            if not args.quiet:
                print(f"   ✅ HTML 报告已保存: {output_path}")

        if export_format in ['json', 'all']:
            json_path = report_generator.export_json()
            output_paths.append(json_path)
            pbar.update(1)
            if not args.quiet:
                print(f"   ✅ JSON 报告已保存: {json_path}")

        if export_format in ['xlsx', 'all']:
            excel_path = report_generator.export_excel()
            output_paths.append(excel_path)
            pbar.update(1)
            if not args.quiet:
                print(f"   ✅ Excel 报告已保存: {excel_path}")

    logger.info(f"报告已生成: {output_paths}")

    # 打印摘要
    print_summary(report, explanations, quiet=args.quiet)

    logger.info("检测完成")
    if not args.quiet:
        print("\n✅ 检测任务完成！\n")

    return 0


if __name__ == '__main__':
    sys.exit(main())