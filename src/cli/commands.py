"""CLI commands for referral anomaly detector."""

import json
import os
import pickle
from pathlib import Path
from typing import Optional

import click
import networkx as nx
import yaml
from rich.console import Console
from rich.table import Table
from rich.tree import Tree

from src.data.importer import ReferralDataset, DataValidationError
from src.data.normalizer import InstitutionNormalizer, NormalizationConfig
from src.data.models import Institution, ReferralRecord
from src.engine.graph_builder import ReferralGraphBuilder
from src.engine.anomaly_engine import AnomalyEngine, ANOMALY_TYPES
from src.visualize.graph_html import generate_graph_html
from src.visualize.anomaly_html import generate_anomaly_html
from src.visualize.institution_html import generate_institution_html


console = Console()


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="详细输出模式")
@click.option("--config", "-c", type=click.Path(exists=True), default=None, help="YAML配置文件路径")
@click.pass_context
def cli(ctx, verbose, config):
    """医联体转诊异常行为图检测器 - CLI工具"""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["config"] = config


@cli.command("import")
@click.option(
    "--institutions",
    type=click.Path(exists=True),
    required=True,
    help="机构信息CSV文件路径"
)
@click.option(
    "--referrals",
    type=click.Path(exists=True),
    required=True,
    help="转诊记录CSV文件路径"
)
@click.option(
    "--output-dir",
    type=click.Path(),
    default="data",
    help="标准化输出目录（默认: data）"
)
@click.pass_context
def import_data(ctx, institutions, referrals, output_dir):
    """导入并标准化机构信息和转诊记录。

    从 CSV 文件加载数据，进行校验和标准化，
    输出 JSON 格式的标准化结果。
    """
    verbose = ctx.obj.get("verbose", False)
    config_path = ctx.obj.get("config")

    if verbose:
        console.print(f"[cyan]正在加载机构信息: {institutions}[/cyan]")
        console.print(f"[cyan]正在加载转诊记录: {referrals}[/cyan]")

    # 创建输出目录
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 加载配置文件（如有）
    norm_config = None
    if config_path:
        with open(config_path, "r", encoding="utf-8") as f:
            config_data = yaml.safe_load(f) or {}
        norm_config = NormalizationConfig(
            chars_to_remove=config_data.get("chars_to_remove", []),
            char_replacements=config_data.get("char_replacements", {}),
            case_insensitive=config_data.get("case_insensitive", True)
        )
        if verbose:
            console.print(f"[cyan]已加载配置文件: {config_path}[/cyan]")

    # 加载数据集
    dataset = ReferralDataset()

    try:
        inst_list = dataset.load_institutions(institutions)
        if verbose:
            console.print(f"[green]✓[/green] 成功加载 {len(inst_list)} 条机构信息[/green]")
    except DataValidationError as e:
        console.print(f"[red]✗ 机构信息加载失败: {e}[/red]")
        raise click.Abort()

    try:
        ref_list = dataset.load_referrals(referrals)
        if verbose:
            console.print(f"[green]✓[/green] 成功加载 {len(ref_list)} 条转诊记录[/green]")
    except DataValidationError as e:
        console.print(f"[red]✗ 转诊记录加载失败: {e}[/red]")
        raise click.Abort()

    # 建立机构编码标准化映射
    normalizer = InstitutionNormalizer(norm_config)
    normalizer.build_mapping(inst_list)

    # 标准化转诊记录
    normalized_records = normalizer.normalize_records(ref_list)

    # 保存标准化后的机构信息
    inst_output = output_path / "normalized_institutions.json"
    inst_data = [inst.to_dict() for inst in inst_list]
    with open(inst_output, "w", encoding="utf-8") as f:
        json.dump(inst_data, f, ensure_ascii=False, indent=2)

    # 保存标准化后的转诊记录
    ref_output = output_path / "normalized_referrals.json"
    ref_data = [rec.to_dict() for rec in normalized_records]
    with open(ref_output, "w", encoding="utf-8") as f:
        json.dump(ref_data, f, ensure_ascii=False, indent=2)

    # 获取日期范围
    try:
        date_range = dataset.get_referral_date_range()
        date_range_str = f"{date_range[0]} ~ {date_range[1]}"
    except ValueError:
        date_range_str = "N/A"

    # 输出统计摘要
    console.print("\n[bold green]数据导入完成！[/bold green]\n")

    table = Table(title="导入统计", show_header=True, header_style="bold magenta")
    table.add_column("指标", style="cyan", width=20)
    table.add_column("值", style="white", width=20)

    table.add_row("机构数量", str(len(inst_list)))
    table.add_row("转诊记录数", str(len(ref_list)))
    table.add_row("独立患者数", str(dataset.get_patient_count()))
    table.add_row("日期范围", date_range_str)

    console.print(table)

    # 转诊方向统计
    dir_stats = dataset.get_direction_stats()
    dir_table = Table(title="转诊方向统计", show_header=True, header_style="bold cyan")
    dir_table.add_column("方向", style="cyan", width=15)
    dir_table.add_column("数量", style="white", width=15)
    dir_table.add_column("占比", style="yellow", width=15)

    total = sum(dir_stats.values()) if sum(dir_stats.values()) > 0 else 1
    for direction, count in dir_stats.items():
        pct = f"{count / total * 100:.1f}%"
        dir_table.add_row(direction, str(count), pct)

    console.print(dir_table)

    # 输出文件路径
    console.print(f"\n[dim]标准化数据已保存至:[/dim]")
    console.print(f"  [blue]{inst_output}[/blue]")
    console.print(f"  [blue]{ref_output}[/blue]")


@cli.command("build-graph")
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    default="data",
    help="标准化数据目录（默认: data）"
)
@click.option(
    "--graph-file",
    type=click.Path(),
    default=None,
    help="图文件输出路径（默认: data/referral_graph.gpickle）"
)
@click.pass_context
def build_graph(ctx, data_dir, graph_file):
    """从标准化数据构建转诊有向图。

    读取 normalized_institutions.json 和 normalized_referrals.json，
    构建有向图并保存为 gpickle 格式。
    """
    verbose = ctx.obj.get("verbose", False)
    data_path = Path(data_dir)

    # 读取标准化数据
    inst_file = data_path / "normalized_institutions.json"
    ref_file = data_path / "normalized_referrals.json"

    if not inst_file.exists():
        console.print(f"[red]✗ 机构信息文件不存在: {inst_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    if not ref_file.exists():
        console.print(f"[red]✗ 转诊记录文件不存在: {ref_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    if verbose:
        console.print(f"[cyan]正在读取机构信息: {inst_file}[/cyan]")
        console.print(f"[cyan]正在读取转诊记录: {ref_file}[/cyan]")

    with open(inst_file, "r", encoding="utf-8") as f:
        inst_data = json.load(f)

    with open(ref_file, "r", encoding="utf-8") as f:
        ref_data = json.load(f)

    # 转换为模型对象
    institutions = [Institution(**item) for item in inst_data]
    records = ReferralRecord.from_dicts(ref_data)

    if verbose:
        console.print(f"[green]✓[/green] 成功加载 {len(institutions)} 条机构信息和 {len(records)} 条转诊记录[/green]")

    # 构建图
    builder = ReferralGraphBuilder()
    graph = builder.build_graph(records, institutions)

    if verbose:
        console.print(f"[cyan]正在构建有向图...[/cyan]")

    # 计算基本统计
    node_count = graph.number_of_nodes()
    edge_count = graph.number_of_edges()
    total_referrals = sum(graph.edges[u, v].get('weight', 1) for u, v in graph.edges())
    avg_out_degree = sum(graph.out_degree(n) for n in graph.nodes()) / node_count if node_count > 0 else 0

    # 边权重统计
    weights = [graph.edges[u, v].get('weight', 1) for u, v in graph.edges()]
    max_weight = max(weights) if weights else 0
    min_weight = min(weights) if weights else 0

    # 保存图
    if graph_file is None:
        graph_file = data_path / "referral_graph.gpickle"
    graph_path = Path(graph_file)
    graph_path.parent.mkdir(parents=True, exist_ok=True)

    pickle.dump(graph, open(graph_path, 'wb'))

    # 输出统计信息
    console.print("\n[bold green]图构建完成！[/bold green]\n")

    stats_table = Table(title="图统计信息", show_header=True, header_style="bold magenta")
    stats_table.add_column("指标", style="cyan", width=25)
    stats_table.add_column("值", style="white", width=20)

    stats_table.add_row("节点数（机构）", str(node_count))
    stats_table.add_row("边数（转诊关系）", str(edge_count))
    stats_table.add_row("总转诊次数", str(total_referrals))
    stats_table.add_row("平均出度", f"{avg_out_degree:.2f}")
    stats_table.add_row("边权重范围", f"{min_weight} ~ {max_weight}")

    console.print(stats_table)

    # 额外统计：各类型机构数
    level_counts = {}
    for inst in institutions:
        level_counts[inst.level] = level_counts.get(inst.level, 0) + 1

    level_table = Table(title="机构等级分布", show_header=True, header_style="bold cyan")
    level_table.add_column("等级", style="cyan", width=15)
    level_table.add_column("数量", style="white", width=15)

    for level, count in sorted(level_counts.items()):
        level_table.add_row(level, str(count))

    console.print(level_table)

    console.print(f"\n[dim]图文件已保存至:[/dim]")
    console.print(f"  [blue]{graph_path}[/blue]")


@cli.command("analyze-institution")
@click.option(
    "--institution-id",
    type=str,
    required=True,
    help="机构ID"
)
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    default="data",
    help="标准化数据目录（默认: data）"
)
@click.option(
    "--graph-file",
    type=click.Path(exists=True),
    default=None,
    help="图文件路径（默认: data/referral_graph.gpickle）"
)
@click.pass_context
def analyze_institution(ctx, institution_id, data_dir, graph_file):
    """单机构深入分析：转入/转出统计、TOP转诊对象、异常记录汇总。"""
    from src.engine.graph_stats import ReferralGraphStats

    verbose = ctx.obj.get("verbose", False)
    data_path = Path(data_dir)

    # 读取标准化数据
    inst_file = data_path / "normalized_institutions.json"
    ref_file = data_path / "normalized_referrals.json"

    if not inst_file.exists():
        console.print(f"[red]✗ 机构信息文件不存在: {inst_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    if not ref_file.exists():
        console.print(f"[red]✗ 转诊记录文件不存在: {ref_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    # 读取图文件
    if graph_file is None:
        graph_file = data_path / "referral_graph.gpickle"
    graph_path = Path(graph_file)

    if not graph_path.exists():
        console.print(f"[red]✗ 图文件不存在: {graph_path}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands build-graph[/yellow]")
        raise click.Abort()

    with open(inst_file, "r", encoding="utf-8") as f:
        inst_data = json.load(f)

    with open(ref_file, "r", encoding="utf-8") as f:
        ref_data = json.load(f)

    institutions = [Institution(**item) for item in inst_data]
    records = ReferralRecord.from_dicts(ref_data)

    # 构建ID→机构名称映射
    inst_map = {inst.id: inst for inst in institutions}

    if institution_id not in inst_map:
        console.print(f"[red]✗ 机构ID不存在: {institution_id}[/red]")
        raise click.Abort()

    inst_name = inst_map[institution_id].name

    graph = pickle.load(open(graph_path, 'rb'))

    if institution_id not in graph:
        console.print(f"[red]✗ 机构ID不在图中: {institution_id}[/red]")
        raise click.Abort()

    # 计算统计信息
    stats = ReferralGraphStats(graph, institutions)
    in_deg = graph.in_degree(institution_id)
    out_deg = graph.out_degree(institution_id)

    # 获取该机构的转入/转出邻居及权重
    in_neighbors = {}  # {source_id: weight}
    out_neighbors = {}  # {target_id: weight}

    for source, target, data in graph.in_edges(institution_id, data=True):
        in_neighbors[source] = data.get("weight", 1)

    for source, target, data in graph.out_edges(institution_id, data=True):
        out_neighbors[target] = data.get("weight", 1)

    # TOP转入/转出
    top_in = sorted(in_neighbors.items(), key=lambda x: x[1], reverse=True)[:10]
    top_out = sorted(out_neighbors.items(), key=lambda x: x[1], reverse=True)[:10]

    # 运行异常检测并过滤该机构
    engine = AnomalyEngine()
    all_results = engine.run(institutions, records, graph)
    inst_anomalies = [r for r in all_results if r.institution_id == institution_id]

    # 输出分析结果
    console.print(f"\n[bold cyan]机构分析报告: {inst_name} ({institution_id})[/bold cyan]\n")

    # 基本统计
    basic_table = Table(title="基本统计", show_header=True, header_style="bold magenta")
    basic_table.add_column("指标", style="cyan", width=25)
    basic_table.add_column("值", style="white", width=20)

    basic_table.add_row("机构名称", inst_name)
    basic_table.add_row("机构等级", inst_map[institution_id].level)
    basic_table.add_row("转入次数（入度）", str(in_deg))
    basic_table.add_row("转出次数（出度）", str(out_deg))
    basic_table.add_row("异常记录数", str(len(inst_anomalies)))

    console.print(basic_table)

    # TOP转入机构
    if top_in:
        in_table = Table(title="TOP转入机构（转入量降序）", show_header=True, header_style="bold green")
        in_table.add_column("机构ID", style="cyan", width=15)
        in_table.add_column("机构名称", style="white", width=20)
        in_table.add_column("转入次数", style="yellow", width=15)

        for nid, weight in top_in:
            name = inst_map.get(nid, type("obj", (), {"name": nid})()).name
            in_table.add_row(nid, name, str(weight))

        console.print(in_table)

    # TOP转出机构
    if top_out:
        out_table = Table(title="TOP转出机构（转出量降序）", show_header=True, header_style="bold blue")
        out_table.add_column("机构ID", style="cyan", width=15)
        out_table.add_column("机构名称", style="white", width=20)
        out_table.add_column("转出次数", style="yellow", width=15)

        for nid, weight in top_out:
            name = inst_map.get(nid, type("obj", (), {"name": nid})()).name
            out_table.add_row(nid, name, str(weight))

        console.print(out_table)

    # 异常记录汇总
    if inst_anomalies:
        anomaly_table = Table(title="异常记录", show_header=True, header_style="bold red")
        anomaly_table.add_column("异常类型", style="cyan", width=15)
        anomaly_table.add_column("患者ID", style="magenta", width=15)
        anomaly_table.add_column("描述", style="white", width=50)

        for r in inst_anomalies[:20]:
            desc = r.description[:50] + "..." if len(r.description) > 50 else r.description
            anomaly_table.add_row(r.anomaly_type, r.patient_id or "-", desc)

        console.print(anomaly_table)

        if len(inst_anomalies) > 20:
            console.print(f"[dim]... 还有 {len(inst_anomalies) - 20} 条异常记录[/dim]")

    # 异常类型分布
    anomaly_counts = {}
    for r in inst_anomalies:
        anomaly_counts[r.anomaly_type] = anomaly_counts.get(r.anomaly_type, 0) + 1

    if anomaly_counts:
        console.print("\n[bold]异常类型分布：[/bold]")
        for atype, count in sorted(anomaly_counts.items(), key=lambda x: x[1], reverse=True):
            console.print(f"  [cyan]{atype}[/cyan]: [yellow]{count}[/yellow] 条")


@cli.command("stats")
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    default="data",
    help="标准化数据目录（默认: data）"
)
@click.option(
    "--graph-file",
    type=click.Path(exists=True),
    default=None,
    help="图文件路径（默认: data/referral_graph.gpickle）"
)
@click.pass_context
def stats(ctx, data_dir, graph_file):
    """全网统计报告：机构数、边数、平均度数、PageRank TOP10、转诊密度等。"""
    from src.engine.graph_stats import ReferralGraphStats

    verbose = ctx.obj.get("verbose", False)
    data_path = Path(data_dir)

    # 读取标准化数据
    inst_file = data_path / "normalized_institutions.json"
    ref_file = data_path / "normalized_referrals.json"

    if not inst_file.exists():
        console.print(f"[red]✗ 机构信息文件不存在: {inst_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    if not ref_file.exists():
        console.print(f"[red]✗ 转诊记录文件不存在: {ref_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    # 读取图文件
    if graph_file is None:
        graph_file = data_path / "referral_graph.gpickle"
    graph_path = Path(graph_file)

    if not graph_path.exists():
        console.print(f"[red]✗ 图文件不存在: {graph_path}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands build-graph[/yellow]")
        raise click.Abort()

    with open(inst_file, "r", encoding="utf-8") as f:
        inst_data = json.load(f)

    institutions = [Institution(**item) for item in inst_data]

    graph = pickle.load(open(graph_path, 'rb'))
    stats_calc = ReferralGraphStats(graph, institutions)

    console.print("\n[bold green]全网统计报告[/bold green]\n")

    # 基本统计
    node_count = graph.number_of_nodes()
    edge_count = graph.number_of_edges()
    total_weight = sum(graph.edges[u, v].get("weight", 1) for u, v in graph.edges())

    basic_tree = Tree("[bold]基本指标[/bold]")
    basic_tree.add(f"机构总数: [cyan]{node_count}[/cyan]")
    basic_tree.add(f"转诊关系总数: [cyan]{edge_count}[/cyan]")
    basic_tree.add(f"总转诊次数: [cyan]{total_weight}[/cyan]")
    basic_tree.add(f"网络密度: [cyan]{stats_calc.density():.4f}[/cyan]")
    basic_tree.add(f"弱连通分量数: [cyan]{stats_calc.weakly_connected_components()}[/cyan]")

    console.print(basic_tree)

    # 度分布
    dist = stats_calc.degree_distribution()
    degree_tree = Tree("[bold]度分布统计[/bold]")
    degree_tree.add(f"平均入度: [cyan]{dist.avg_in_degree:.2f}[/cyan]")
    degree_tree.add(f"平均出度: [cyan]{dist.avg_out_degree:.2f}[/cyan]")
    degree_tree.add(f"平均度: [cyan]{dist.avg_total_degree:.2f}[/cyan]")

    console.print(degree_tree)

    # TOP转出机构
    top_sources = stats_calc.top_sources(10)
    if top_sources:
        sources_tree = Tree("[bold]TOP10 转出机构（转出量降序）[/bold]")
        for i, inst in enumerate(top_sources, 1):
            sources_tree.add(f"{i}. [cyan]{inst.name}[/cyan] ({inst.node_id}): [yellow]{inst.value}[/yellow]")
        console.print(sources_tree)

    # TOP转入机构
    top_targets = stats_calc.top_targets(10)
    if top_targets:
        targets_tree = Tree("[bold]TOP10 转入机构（转入量降序）[/bold]")
        for i, inst in enumerate(top_targets, 1):
            targets_tree.add(f"{i}. [cyan]{inst.name}[/cyan] ({inst.node_id}): [yellow]{inst.value}[/yellow]")
        console.print(targets_tree)

    # PageRank TOP10
    top_pr = stats_calc.top_pagerank(10)
    if top_pr:
        pr_tree = Tree("[bold]TOP10 PageRank 机构（影响力降序）[/bold]")
        for i, inst in enumerate(top_pr, 1):
            pr_tree.add(f"{i}. [cyan]{inst.name}[/cyan] ({inst.node_id}): [yellow]{inst.value}[/yellow]")
        console.print(pr_tree)


@cli.command("detect")
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    default="data",
    help="标准化数据目录（默认: data）"
)
@click.option(
    "--graph-file",
    type=click.Path(exists=True),
    default=None,
    help="图文件路径（默认: data/referral_graph.gpickle）"
)
@click.option(
    "--type",
    "anomaly_type",
    type=click.Choice(["all"] + ANOMALY_TYPES),
    default="all",
    help="异常类型过滤（默认: all）"
)
@click.option(
    "--output",
    type=click.Path(),
    default=None,
    help="CSV导出路径（可选）"
)
@click.pass_context
def detect(ctx, data_dir, graph_file, anomaly_type, output):
    """执行全量异常检测。

    读取已构建的图和标准化数据，运行四类异常检测器，
    输出各类型异常统计摘要。支持按类型过滤和CSV导出。
    """
    from src.engine.anomaly_engine import AnomalyEngine

    verbose = ctx.obj.get("verbose", False)
    data_path = Path(data_dir)

    # 读取标准化数据
    inst_file = data_path / "normalized_institutions.json"
    ref_file = data_path / "normalized_referrals.json"

    if not inst_file.exists():
        console.print(f"[red]✗ 机构信息文件不存在: {inst_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    if not ref_file.exists():
        console.print(f"[red]✗ 转诊记录文件不存在: {ref_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    # 读取图文件
    if graph_file is None:
        graph_file = data_path / "referral_graph.gpickle"
    graph_path = Path(graph_file)

    if not graph_path.exists():
        console.print(f"[red]✗ 图文件不存在: {graph_path}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands build-graph[/yellow]")
        raise click.Abort()

    if verbose:
        console.print(f"[cyan]正在读取数据...[/cyan]")

    with open(inst_file, "r", encoding="utf-8") as f:
        inst_data = json.load(f)

    with open(ref_file, "r", encoding="utf-8") as f:
        ref_data = json.load(f)

    institutions = [Institution(**item) for item in inst_data]
    records = ReferralRecord.from_dicts(ref_data)

    if verbose:
        console.print(f"[cyan]正在加载图...[/cyan]")

    graph = pickle.load(open(graph_path, 'rb'))

    # 运行异常检测
    if verbose:
        console.print(f"[cyan]正在运行异常检测...[/cyan]")

    engine = AnomalyEngine()
    all_results = engine.run(institutions, records, graph)

    # 按类型过滤
    if anomaly_type != "all":
        results = engine.filter_by_type(anomaly_type)
    else:
        results = all_results

    # 输出统计摘要
    console.print("\n[bold green]异常检测完成！[/bold green]\n")

    # 总体统计
    summary = engine.summary()
    total_table = Table(title="异常检测统计", show_header=True, header_style="bold magenta")
    total_table.add_column("异常类型", style="cyan", width=20)
    total_table.add_column("数量", style="white", width=15)
    total_table.add_column("说明", style="dim", width=30)

    type_descriptions = {
        "bypass": "上转绕行（绕开协议机构）",
        "blockage": "下转截流（应下转但未下）",
        "blackhole": "回转黑洞（转出后失踪）",
        "pingpong": "高频往复（同一患者反复转）"
    }

    for atype in ANOMALY_TYPES:
        count = summary.get(atype, 0)
        desc = type_descriptions.get(atype, "")
        total_table.add_row(atype, str(count), desc)

    total_table.add_row("[bold]合计[/bold]", str(summary.get("total", 0)), "")
    console.print(total_table)

    # 过滤后的详情（如果指定了类型）
    if anomaly_type != "all" and len(results) > 0:
        console.print(f"\n[bold cyan]{anomaly_type.upper()} 异常详情：[/bold cyan]")
        detail_table = Table(show_header=True, header_style="bold cyan")
        detail_table.add_column("机构ID", style="cyan", width=15)
        detail_table.add_column("机构名称", style="white", width=20)
        detail_table.add_column("患者ID", style="magenta", width=15)
        detail_table.add_column("描述", style="white", width=40)

        for r in results[:20]:  # 最多显示20条
            detail_table.add_row(
                r.institution_id,
                r.institution_name or "-",
                r.patient_id or "-",
                r.description[:60] + "..." if len(r.description) > 60 else r.description
            )

        console.print(detail_table)

        if len(results) > 20:
            console.print(f"\n[dim]... 还有 {len(results) - 20} 条异常记录[/dim]")

    # CSV导出
    if output:
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        df = engine.to_dataframe()
        if anomaly_type != "all":
            df = df[df["anomaly_type"] == anomaly_type]

        df.to_csv(output_path, index=False, encoding="utf-8-sig")
        console.print(f"\n[green]✓[/green] 异常记录已导出至: [blue]{output_path}[/blue]")

    console.print(f"\n[dim]共检测出 {len(results)} 条异常（总计 {len(all_results)} 条）[/dim]")


@cli.command("report")
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    default="data",
    help="标准化数据目录（默认: data）"
)
@click.option(
    "--graph-file",
    type=click.Path(exists=True),
    default=None,
    help="图文件路径（默认: data/referral_graph.gpickle）"
)
@click.option(
    "--output-dir",
    type=click.Path(),
    default="output",
    help="报告输出目录（默认: output）"
)
@click.option(
    "--institution",
    type=str,
    default=None,
    help="单独生成某机构的详情页（可选）"
)
@click.option(
    "--open",
    "auto_open",
    is_flag=True,
    help="自动用浏览器打开生成的HTML文件"
)
@click.pass_context
def report(ctx, data_dir, graph_file, output_dir, institution, auto_open):
    """生成HTML可视化报告。

    生成交互式转诊关系网络图、异常报告页面和机构详情页面。
    支持单独生成某机构的详情页。
    """
    import webbrowser
    import subprocess

    verbose = ctx.obj.get("verbose", False)
    data_path = Path(data_dir)
    output_path = Path(output_dir)

    # 读取标准化数据
    inst_file = data_path / "normalized_institutions.json"
    ref_file = data_path / "normalized_referrals.json"

    if not inst_file.exists():
        console.print(f"[red]✗ 机构信息文件不存在: {inst_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    if not ref_file.exists():
        console.print(f"[red]✗ 转诊记录文件不存在: {ref_file}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands import --institutions <file> --referrals <file>[/yellow]")
        raise click.Abort()

    # 读取图文件
    if graph_file is None:
        graph_file = data_path / "referral_graph.gpickle"
    graph_path = Path(graph_file)

    if not graph_path.exists():
        console.print(f"[red]✗ 图文件不存在: {graph_path}[/red]")
        console.print("[yellow]请先运行: python -m src.cli.commands build-graph[/yellow]")
        raise click.Abort()

    if verbose:
        console.print(f"[cyan]正在读取数据...[/cyan]")

    with open(inst_file, "r", encoding="utf-8") as f:
        inst_data = json.load(f)

    with open(ref_file, "r", encoding="utf-8") as f:
        ref_data = json.load(f)

    institutions = [Institution(**item) for item in inst_data]
    records = ReferralRecord.from_dicts(ref_data)

    if verbose:
        console.print(f"[cyan]正在加载图...[/cyan]")

    graph = pickle.load(open(graph_path, 'rb'))

    # 创建输出目录
    output_path.mkdir(parents=True, exist_ok=True)

    # 如果指定了单独机构ID，先生成该机构详情页
    if institution:
        inst_map = {inst.id: inst for inst in institutions}
        if institution not in inst_map:
            console.print(f"[red]✗ 机构ID不存在: {institution}[/red]")
            raise click.Abort()

        # 运行异常检测获取该机构的异常记录
        if verbose:
            console.print(f"[cyan]正在运行异常检测...[/cyan]")

        engine = AnomalyEngine()
        all_results = engine.run(institutions, records, graph)
        inst_anomalies = [r for r in all_results if r.institution_id == institution]

        # 生成机构详情页
        if verbose:
            console.print(f"[cyan]正在生成机构详情页...[/cyan]")

        institution_output = output_path / f"institution_{institution}.html"
        generate_institution_html(
            institution_id=institution,
            graph=graph,
            anomalies=inst_anomalies,
            institutions=institutions,
            output_path=str(institution_output),
        )

        console.print(f"[green]✓[/green] 机构详情页已生成: [blue]{institution_output}[/blue]")

        if auto_open:
            webbrowser.open(f"file:///{institution_output.absolute()}")
        return

    # 生成全量报告

    # 1. 生成转诊关系网络图
    if verbose:
        console.print(f"[cyan]正在生成转诊关系网络图...[/cyan]")

    # 运行异常检测获取异常结果
    engine = AnomalyEngine()
    all_results = engine.run(institutions, records, graph)

    graph_output = output_path / "graph.html"
    generate_graph_html(
        graph=graph,
        institutions=institutions,
        output_path=str(graph_output),
        anomaly_results=all_results,
    )
    console.print(f"[green]✓[/green] 转诊关系网络图已生成: [blue]{graph_output}[/blue]")

    # 2. 生成异常报告页面
    if verbose:
        console.print(f"[cyan]正在生成异常报告页面...[/cyan]")

    anomaly_output = output_path / "anomaly_report.html"
    generate_anomaly_html(
        anomalies=all_results,
        institutions=institutions,
        output_path=str(anomaly_output),
    )
    console.print(f"[green]✓[/green] 异常报告页面已生成: [blue]{anomaly_output}[/blue]")

    # 3. 生成机构详情页（批量）
    if verbose:
        console.print(f"[cyan]正在生成机构详情页...[/cyan]")

    inst_dir = output_path / "institutions"
    inst_dir.mkdir(exist_ok=True)

    for inst in institutions[:50]:  # 最多生成50个机构的详情页
        try:
            inst_anomalies = [r for r in all_results if r.institution_id == inst.id]
            inst_output = inst_dir / f"institution_{inst.id}.html"
            generate_institution_html(
                institution_id=inst.id,
                graph=graph,
                anomalies=inst_anomalies,
                institutions=institutions,
                output_path=str(inst_output),
            )
        except Exception as e:
            if verbose:
                console.print(f"[yellow]⚠ 机构 {inst.id} 详情页生成失败: {e}[/yellow]")

    console.print(f"[green]✓[/green] 机构详情页已生成至: [blue]{inst_dir}/[/blue]")

    # 生成总览index.html
    index_content = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医联体转诊异常检测报告</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 40px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; }
        h1 { color: #333; }
        .card { background: white; border-radius: 10px; padding: 20px; margin: 20px 0; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .card h2 { margin-top: 0; color: #667eea; }
        .link-card { display: block; padding: 15px; margin: 10px 0; background: #f8f9fa; border-radius: 8px; text-decoration: none; color: #333; }
        .link-card:hover { background: #e9ecef; }
        .badge { background: #3498db; color: white; padding: 2px 10px; border-radius: 10px; font-size: 12px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>医联体转诊异常检测报告</h1>
        <div class="card">
            <h2>可视化报告</h2>
            <a class="link-card" href="graph.html">转诊关系网络图 <span class="badge">交互式</span></a>
            <a class="link-card" href="anomaly_report.html">异常报告 <span class="badge">统计</span></a>
        </div>
        <div class="card">
            <h2>机构详情 <span class="badge">批量</span></h2>
            <div id="institution-links"></div>
        </div>
    </div>
    <script>
        // 动态加载机构链接
        fetch('institutions/')
            .then(r => r.text())
            .then(html => {
                // 提取所有.html文件
                const matches = html.match(/institution_[^"]+\.html/g) || [];
                const container = document.getElementById('institution-links');
                matches.forEach(file => {
                    const id = file.replace('institution_', '').replace('.html', '');
                    container.innerHTML += '<a class="link-card" href="institutions/' + file + '">' + id + '</a>';
                });
            })
            .catch(() => {
                document.getElementById('institution-links').innerHTML = '<p>请先运行完整报告生成</p>';
            });
    </script>
</body>
</html>"""

    index_file = output_path / "index.html"
    with open(index_file, "w", encoding="utf-8") as f:
        f.write(index_content)

    console.print(f"[green]✓[/green] 总览页面已生成: [blue]{index_file}[/blue]")

    console.print(f"\n[bold green]报告生成完成！[/bold green]")
    console.print(f"[dim]输出目录:[/dim] [blue]{output_path}[/blue]")

    if auto_open:
        webbrowser.open(f"file:///{index_file.absolute()}")
