"""回转黑洞异常检测器：检测转出后失踪的异常行为。"""

from typing import List, Dict, Set, Optional
from dataclasses import dataclass
from collections import defaultdict
from datetime import datetime, timedelta
import networkx as nx

from ...data.models import ReferralRecord, Institution


@dataclass
class BlackholeAnomaly:
    """回转黑洞异常记录。"""
    institution_id: str
    institution_name: str
    affected_patients: List[str]
    patient_count: int
    cycle_path: List[str]  # 构成黑洞的循环路径
    time_window_days: int
    description: str
    anomaly_type: str = "blackhole"


class BlackholeDetector:
    """检测回转黑洞异常——患者从A机构转B后，B机构未向下转且无下转记录的患者回溯。

    检测逻辑：
    - 用 networkx.simple_cycles 检测机构间小环（可能形成黑洞的循环）
    - 时间窗口过滤：转出→入已超N天无下游记录视为失踪
    - 统计每个"黑洞机构"涉及的患者数
    """

    def __init__(
        self,
        time_window_days: int = 30,
        min_cycle_length: int = 2,
        max_cycle_length: int = 5
    ):
        """初始化检测器。

        Args:
            time_window_days: 时间窗口天数（转出后N天内无下游记录视为失踪）
            min_cycle_length: 最小循环长度
            max_cycle_length: 最大循环长度
        """
        self.time_window_days = time_window_days
        self.min_cycle_length = min_cycle_length
        self.max_cycle_length = max_cycle_length

    def detect(
        self,
        graph: nx.DiGraph,
        records: List[ReferralRecord],
        institutions: List[Institution]
    ) -> List[BlackholeAnomaly]:
        """检测回转黑洞异常。

        Args:
            graph: 转诊有向图
            records: 转诊记录列表
            institutions: 机构信息列表

        Returns:
            回转黑洞异常机构列表
        """
        inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

        # 1. 用 simple_cycles 检测机构间可能形成黑洞的循环
        cycles = self._detect_cycles(graph)

        # 2. 基于时间窗口，过滤可能构成"失踪黑洞"的循环
        #    思路：若A→B→A形成循环，且A→B的记录后N天内B没有新转出记录，
        #    则B可能是黑洞机构
        blackhole_nodes = self._find_blackhole_nodes(cycles, records, graph)

        # 3. 构建异常列表
        anomalies: List[BlackholeAnomaly] = []

        for node_id, (patient_ids, cycle_path) in blackhole_nodes.items():
            inst = inst_map.get(node_id)
            inst_name = inst.name if inst else node_id

            anomalies.append(BlackholeAnomaly(
                institution_id=node_id,
                institution_name=inst_name,
                affected_patients=patient_ids,
                patient_count=len(patient_ids),
                cycle_path=cycle_path,
                time_window_days=self.time_window_days,
                description=(
                    f"{inst_name} 构成回转黑洞：循环路径{cycle_path}，"
                    f"涉及{len(patient_ids)}名患者在转出后{self.time_window_days}天内无下游记录"
                )
            ))

        # 按受影响患者数降序排列
        anomalies.sort(key=lambda x: x.patient_count, reverse=True)
        return anomalies

    def _detect_cycles(self, graph: nx.DiGraph) -> List[List[str]]:
        """检测图中的所有简单循环。

        Args:
            graph: 转诊有向图

        Returns:
            循环路径列表
        """
        cycles: List[List[str]] = []

        try:
            for cycle in nx.simple_cycles(graph):
                if self.min_cycle_length <= len(cycle) <= self.max_cycle_length:
                    cycles.append(cycle)
        except Exception:
            pass

        return cycles

    def _find_blackhole_nodes(
        self,
        cycles: List[List[str]],
        records: List[ReferralRecord],
        graph: nx.DiGraph
    ) -> Dict[str, tuple]:
        """找出构成黑洞的节点及其涉及的患者。

        Args:
            cycles: 循环路径列表
            records: 转诊记录列表
            graph: 转诊有向图

        Returns:
            黑洞节点字典 {node_id: (患者ID列表, 循环路径)}
        """
        blackhole_nodes: Dict[str, tuple] = {}

        # 构建患者转诊时间线
        patient_timeline: Dict[str, List[tuple]] = defaultdict(list)
        for record in records:
            try:
                date_obj = datetime.strptime(record.date, "%Y-%m-%d")
                patient_timeline[record.patient_id].append(
                    (record.source_id, record.target_id, date_obj)
                )
            except Exception:
                # 日期格式解析失败，跳过该记录
                continue

        # 对每个循环路径，检查是否构成黑洞
        for cycle in cycles:
            if len(cycle) < 2:
                continue

            # 检查循环中每对相邻节点(A→B)
            for i in range(len(cycle)):
                a = cycle[i]
                b = cycle[(i + 1) % len(cycle)]

                # 找所有 A→B 的转诊记录
                ab_records = [
                    (pid, src, tgt, date)
                    for pid, recs in patient_timeline.items()
                    for src, tgt, date in recs
                    if src == a and tgt == b
                ]

                # 对每条记录，检查B在时间窗口内是否有下游转出
                for patient_id, src, tgt, refer_date in ab_records:
                    window_end = refer_date + timedelta(days=self.time_window_days)

                    # 检查患者在时间窗口内是否有从B出发的转出记录
                    has_downstream = any(
                        src == b and date > refer_date and date <= window_end
                        for src, tgt, date in patient_timeline.get(patient_id, [])
                    )

                    if not has_downstream:
                        # B是黑洞节点
                        if b not in blackhole_nodes:
                            blackhole_nodes[b] = ([], list(cycle))
                        blackhole_nodes[b][0].append(patient_id)

        # 去重每个节点的患者列表
        for node_id in blackhole_nodes:
            patient_list = blackhole_nodes[node_id][0]
            blackhole_nodes[node_id] = (list(set(patient_list)), blackhole_nodes[node_id][1])

        return blackhole_nodes
