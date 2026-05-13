"""绕行异常检测器：检测患者绕开协议机构直接转诊到非邻居机构的异常行为。"""

from typing import List, Dict, Optional
from dataclasses import dataclass
import networkx as nx

from ...data.models import ReferralRecord, Institution


@dataclass
class BypassAnomaly:
    """绕行异常记录。"""
    record: ReferralRecord
    description: str
    involved_institutions: List[str]
    severity: str  # high/medium/low
    anomaly_type: str = "bypass"


class BypassDetector:
    """检测绕开协议机构的异常转诊行为。

    检测逻辑：
    - 若无协议路径ground truth，退化为检测「跨超过1级机构直接转诊」
    - 等级层级：province(1) > city(2) > county(3) > township(4)
    - 例如：省医院直接转县医院（跳过市医院）视为绕行
    """

    # 机构等级层级（数值越小级别越高）
    LEVEL_ORDER = {
        'province': 1,
        'city': 2,
        'county': 3,
        'township': 4,
        'unknown': 5
    }

    def __init__(self, level_order: Optional[Dict[str, int]] = None):
        """初始化检测器。

        Args:
            level_order: 可选的等级排序字典，用于覆盖默认层级
        """
        if level_order:
            self.LEVEL_ORDER = level_order

    def detect(
        self,
        graph: nx.DiGraph,
        records: List[ReferralRecord],
        institutions: List[Institution]
    ) -> List[BypassAnomaly]:
        """检测绕行异常。

        Args:
            graph: 转诊有向图
            records: 转诊记录列表
            institutions: 机构信息列表

        Returns:
            绕行异常记录列表
        """
        # 建立机构ID到Institution的映射
        inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

        # 建立节点邻居集合（用于检测是否跨过中间机构）
        neighbors: Dict[str, set] = {}
        for node in graph.nodes():
            neighbors[node] = set(graph.successors(node))
            neighbors[node].update(graph.predecessors(node))

        anomalies: List[BypassAnomaly] = []

        for record in records:
            # 跳过自环
            if record.source_id == record.target_id:
                continue

            source_inst = inst_map.get(record.source_id)
            target_inst = inst_map.get(record.target_id)

            # 跳过机构信息不完整的记录
            if not source_inst or not target_inst:
                continue

            # 检测跨级转诊（跳过1级或以上）
            level_gap = self._get_level_gap(source_inst.level, target_inst.level)
            if level_gap <= 1:
                # 未跨级或同级转诊，非绕行
                continue

            # 跨级转诊：检查是否是直接邻居
            is_direct = graph.has_edge(record.source_id, record.target_id)
            severity = self._compute_severity(level_gap, is_direct, record.source_id, record.target_id, neighbors)

            description = (
                f"转诊跨{level_gap}级：{source_inst.name}({source_inst.level})"
                f" → {target_inst.name}({target_inst.level})"
                f"{'，直接相邻' if is_direct else '，存在中间机构'}"
            )

            anomalies.append(BypassAnomaly(
                record=record,
                description=description,
                involved_institutions=[record.source_id, record.target_id],
                severity=severity
            ))

        return anomalies

    def _get_level_gap(self, source_level: str, target_level: str) -> int:
        """计算机构等级差。

        Args:
            source_level: 转出机构等级
            target_level: 转入机构等级

        Returns:
            等级差（正值表示下转，负值表示上转）
        """
        source_order = self.LEVEL_ORDER.get(source_level.lower(), 5)
        target_order = self.LEVEL_ORDER.get(target_level.lower(), 5)
        return target_order - source_order

    def _compute_severity(
        self,
        level_gap: int,
        is_direct: bool,
        source_id: str,
        target_id: str,
        neighbors: Dict[str, set]
    ) -> str:
        """计算绕行严重程度。

        Args:
            level_gap: 等级差
            is_direct: 是否直接相邻
            source_id: 转出机构ID
            target_id: 转入机构ID
            neighbors: 邻居字典

        Returns:
            严重程度（high/medium/low）
        """
        if abs(level_gap) >= 3:
            return "high"
        elif abs(level_gap) == 2:
            return "medium"
        else:
            return "low"

    def _has_intermediate_institutions(
        self,
        source_id: str,
        target_id: str,
        neighbors: Dict[str, set]
    ) -> bool:
        """检查两个机构之间是否存在中间机构。

        Args:
            source_id: 转出机构ID
            target_id: 转入机构ID
            neighbors: 邻居字典

        Returns:
            是否存在中间机构
        """
        source_neighbors = neighbors.get(source_id, set())
        return target_id not in source_neighbors
