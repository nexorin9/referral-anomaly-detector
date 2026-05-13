"""截流异常检测器：检测应下转但未下转的机构。"""

from typing import List, Dict, Optional
from dataclasses import dataclass
import networkx as nx

from ...data.models import ReferralRecord, Institution


@dataclass
class BlockageAnomaly:
    """截流异常记录。"""
    institution_id: str
    institution_name: str
    in_degree: int
    expected_out_degree: float
    actual_out_degree: int
    blockage_score: float  # 0-100, higher means more severe
    description: str
    anomaly_type: str = "blockage"


class BlockageDetector:
    """检测截流异常——机构入度正常但出度为0或显著偏低。

    检测逻辑：
    - 计算期望出度 = 入度 × 联盟平均下转比例
    - 实际出度显著低于期望出度时，视为截流
    - 截流程度评分 = (期望出度 - 实际出度) / 期望出度 × 100
    """

    def __init__(
        self,
        down_referral_ratio: float = 0.6,
        min_in_degree: int = 3,
        blockage_threshold: float = 0.5
    ):
        """初始化检测器。

        Args:
            down_referral_ratio: 联盟平均下转比例（默认0.6，即60%转诊应向下）
            min_in_degree: 最小入度阈值，低于此值不做检测（避免样本过少）
            blockage_threshold: 截流阈值，评分超过此值视为截流（默认0.5即50%）
        """
        self.down_referral_ratio = down_referral_ratio
        self.min_in_degree = min_in_degree
        self.blockage_threshold = blockage_threshold

    def detect(
        self,
        graph: nx.DiGraph,
        records: List[ReferralRecord],
        institutions: List[Institution]
    ) -> List[BlockageAnomaly]:
        """检测截流异常。

        Args:
            graph: 转诊有向图
            records: 转诊记录列表
            institutions: 机构信息列表

        Returns:
            截流异常机构列表
        """
        inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

        # 计算联盟平均下转比例（从记录中统计）
        actual_ratio = self._compute_actual_down_referral_ratio(records)

        anomalies: List[BlockageAnomaly] = []

        for node in graph.nodes():
            in_degree = graph.in_degree(node)
            out_degree = graph.out_degree(node)

            # 跳过入度过低的节点（样本不足）
            if in_degree < self.min_in_degree:
                continue

            # 计算期望出度
            expected_out_degree = self.compute_expected_outdegree(
                in_degree, actual_ratio
            )

            # 检测截流：实际出度显著低于期望出度
            if expected_out_degree > 0:
                blockage_score = self._compute_blockage_score(
                    out_degree, expected_out_degree
                )

                if blockage_score >= self.blockage_threshold * 100:
                    inst = inst_map.get(node)
                    inst_name = inst.name if inst else node

                    anomalies.append(BlockageAnomaly(
                        institution_id=node,
                        institution_name=inst_name,
                        in_degree=in_degree,
                        expected_out_degree=expected_out_degree,
                        actual_out_degree=out_degree,
                        blockage_score=blockage_score,
                        description=(
                            f"{inst_name} 入度{in_degree}，期望出度{expected_out_degree:.1f}，"
                            f"实际出度{out_degree}，截流评分{blockage_score:.0f}%"
                        )
                    ))

        # 按截流评分降序排列
        anomalies.sort(key=lambda x: x.blockage_score, reverse=True)
        return anomalies

    def compute_expected_outdegree(
        self,
        in_degree: int,
        down_referral_ratio: Optional[float] = None
    ) -> float:
        """计算期望出度。

        Args:
            in_degree: 入度
            down_referral_ratio: 下转比例，若为None则使用默认值

        Returns:
            期望出度
        """
        ratio = down_referral_ratio if down_referral_ratio is not None else self.down_referral_ratio
        return in_degree * ratio

    def _compute_actual_down_referral_ratio(self, records: List[ReferralRecord]) -> float:
        """从记录中统计实际下转比例。

        Args:
            records: 转诊记录列表

        Returns:
            下转比例
        """
        if not records:
            return self.down_referral_ratio

        down_count = sum(1 for r in records if r.direction == "down")
        total = len(records)

        if total == 0:
            return self.down_referral_ratio

        return down_count / total

    def _compute_blockage_score(
        self,
        actual_out_degree: int,
        expected_out_degree: float
    ) -> float:
        """计算截流评分。

        Args:
            actual_out_degree: 实际出度
            expected_out_degree: 期望出度

        Returns:
            截流评分（0-100）
        """
        if expected_out_degree <= 0:
            return 0.0

        # 评分 = (期望 - 实际) / 期望 × 100
        score = (expected_out_degree - actual_out_degree) / expected_out_degree * 100
        return max(0.0, min(100.0, score))