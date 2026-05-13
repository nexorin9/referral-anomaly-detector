"""高频往复异常检测器：检测同一患者在两家机构间反复转诊的异常行为。"""

from typing import List, Dict, Set
from dataclasses import dataclass
from collections import defaultdict
from datetime import datetime, timedelta

from ...data.models import ReferralRecord, Institution


@dataclass
class PingPongAnomaly:
    """高频往复异常记录。"""
    patient_id: str
    involved_institutions: List[str]
    referral_count: int
    time_window_days: int
    description: str
    anomaly_type: str = "pingpong"


class PingPongDetector:
    """检测高频往复异常——同一患者在两家机构间反复转诊。

    检测逻辑：
    - 按患者ID分组转诊记录
    - 检测同一患者在时间窗口内（如30天）在两家机构间往复≥3次
    - 返回高频往复记录清单及涉及患者列表
    """

    def __init__(
        self,
        time_window_days: int = 30,
        min_referral_count: int = 3
    ):
        """初始化检测器。

        Args:
            time_window_days: 时间窗口天数（默认30天）
            min_referral_count: 最小往复次数阈值（默认3次，即≥3次往复才视为异常）
        """
        self.time_window_days = time_window_days
        self.min_referral_count = min_referral_count

    def detect(
        self,
        graph,
        records: List[ReferralRecord],
        institutions: List[Institution]
    ) -> List[PingPongAnomaly]:
        """检测高频往复异常。

        Args:
            graph: 转诊有向图（未使用，但保持接口一致）
            records: 转诊记录列表
            institutions: 机构信息列表

        Returns:
            高频往复异常记录列表
        """
        inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

        # 按患者ID分组转诊记录
        patient_records: Dict[str, List[ReferralRecord]] = defaultdict(list)
        for record in records:
            patient_records[record.patient_id].append(record)

        anomalies: List[PingPongAnomaly] = []

        for patient_id, patient_referrals in patient_records.items():
            # 按日期排序
            patient_referrals.sort(key=lambda r: r.date)

            # 找时间窗口内的往复模式
            pingpong_pairs = self._find_pingpong_pairs(
                patient_id, patient_referrals
            )

            for pair_key, count in pingpong_pairs.items():
                if count >= self.min_referral_count:
                    inst_a, inst_b = pair_key.split("--")

                    inst_a_name = inst_map.get(inst_a).name if inst_map.get(inst_a) else inst_a
                    inst_b_name = inst_map.get(inst_b).name if inst_map.get(inst_b) else inst_b

                    anomalies.append(PingPongAnomaly(
                        patient_id=patient_id,
                        involved_institutions=[inst_a, inst_b],
                        referral_count=count,
                        time_window_days=self.time_window_days,
                        description=(
                            f"患者{patient_id}在{inst_a_name}与{inst_b_name}间"
                            f"在{self.time_window_days}天内往复{count}次"
                        )
                    ))

        # 按往复次数降序排列
        anomalies.sort(key=lambda x: x.referral_count, reverse=True)
        return anomalies

    def _find_pingpong_pairs(
        self,
        patient_id: str,
        records: List[ReferralRecord]
    ) -> Dict[str, int]:
        """找患者在两家机构间的往复模式。

        Args:
            patient_id: 患者ID
            records: 该患者的转诊记录（已按日期排序）

        Returns:
            往复对字典 {(机构A--机构B): 往复次数}
        """
        if len(records) < self.min_referral_count:
            return {}

        pingpong_pairs: Dict[str, int] = {}

        for i in range(len(records) - self.min_referral_count + 1):
            # 检查从i开始的滑动窗口
            window_records = records[i:i + self.min_referral_count]

            # 检查时间窗口是否有效
            if not self._is_valid_window(window_records):
                continue

            # 检查往复模式：A→B→A→B...
            pair_count = self._check_alternating_pattern(window_records)
            if pair_count > 0:
                # 获取涉及的机构对
                pair_key = self._get_pair_key(window_records[0], window_records[-1])
                if pair_key:
                    pingpong_pairs[pair_key] = max(
                        pingpong_pairs.get(pair_key, 0),
                        pair_count
                    )

        return pingpong_pairs

    def _is_valid_window(self, window_records: List[ReferralRecord]) -> bool:
        """检查时间窗口是否有效（窗口内总时长不超过阈值）。

        Args:
            window_records: 滑动窗口内的记录

        Returns:
            是否有效
        """
        if len(window_records) < 2:
            return False

        try:
            first_date = datetime.strptime(window_records[0].date, "%Y-%m-%d")
            last_date = datetime.strptime(window_records[-1].date, "%Y-%m-%d")
            days_diff = (last_date - first_date).days
            return days_diff <= self.time_window_days
        except Exception:
            return False

    def _check_alternating_pattern(self, records: List[ReferralRecord]) -> int:
        """检查是否构成往复模式。

        Args:
            records: 转诊记录列表（至少3条）

        Returns:
            往复次数（0表示不是往复模式）
        """
        if len(records) < self.min_referral_count:
            return 0

        # 检查是否在两个机构间往复
        inst_a = records[0].source_id
        inst_b = records[0].target_id

        if inst_a == inst_b:
            return 0

        # 检查后续记录是否构成 A→B→A→B... 模式
        count = 1  # 第一对 A→B
        expected_source = inst_b  # 下一次转出应该是B

        for i in range(1, len(records)):
            if records[i].source_id == expected_source:
                count += 1
                expected_source = inst_a if expected_source == inst_b else inst_b
            else:
                break

        return count

    def _get_pair_key(self, first: ReferralRecord, last: ReferralRecord) -> str:
        """获取机构对的唯一键。

        Args:
            first: 第一条记录
            last: 最后一条记录

        Returns:
            机构对键（如 "A--B"）
        """
        # For a valid alternating pattern, the two institutions are always
        # first.source_id and first.target_id (from records[0])
        inst_a = first.source_id
        inst_b = first.target_id

        # 标准化：较小的ID放前面
        if inst_a > inst_b:
            inst_a, inst_b = inst_b, inst_a

        return f"{inst_a}--{inst_b}"
