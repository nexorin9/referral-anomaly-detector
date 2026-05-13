"""异常检测汇总引擎：并行运行四类检测器并汇总结果。"""

from typing import List, Dict, Optional
from dataclasses import dataclass
import pandas as pd

from ..data.models import ReferralRecord, Institution
from .detectors.bypass_detector import BypassDetector, BypassAnomaly
from .detectors.blockage_detector import BlockageDetector, BlockageAnomaly
from .detectors.blackhole_detector import BlackholeDetector, BlackholeAnomaly
from .detectors.pingpong_detector import PingPongDetector, PingPongAnomaly

# 所有异常类型
ANOMALY_TYPES = ["bypass", "blockage", "blackhole", "pingpong"]


@dataclass
class AnomalyResult:
    """统一的异常结果容器。"""
    anomaly_type: str
    institution_id: str
    institution_name: str
    patient_id: Optional[str] = None
    description: str = ""
    severity: Optional[str] = None
    extra_data: Optional[Dict] = None

    def to_dict(self) -> dict:
        return {
            "anomaly_type": self.anomaly_type,
            "institution_id": self.institution_id,
            "institution_name": self.institution_name,
            "patient_id": self.patient_id,
            "description": self.description,
            "severity": self.severity,
            "extra_data": self.extra_data or {}
        }


class AnomalyEngine:
    """异常检测汇总引擎。

    并行运行四类检测器（Bypass/Blockage/Blackhole/PingPong），
    汇总结果并提供过滤、导出功能。
    """

    def __init__(self):
        """初始化引擎，创建四个检测器实例。"""
        self.bypass_detector = BypassDetector()
        self.blockage_detector = BlockageDetector()
        self.blackhole_detector = BlackholeDetector()
        self.pingpong_detector = PingPongDetector()
        self._results: List[AnomalyResult] = []

    def run(
        self,
        institutions: List[Institution],
        records: List[ReferralRecord],
        graph
    ) -> List[AnomalyResult]:
        """并行运行四类检测器。

        Args:
            institutions: 机构信息列表
            records: 转诊记录列表
            graph: 转诊有向图

        Returns:
            汇总后的异常结果列表
        """
        results: List[AnomalyResult] = []

        # 1. Bypass异常（绕行）
        bypass_anomalies = self.bypass_detector.detect(graph, records, institutions)
        for anomaly in bypass_anomalies:
            results.append(AnomalyResult(
                anomaly_type="bypass",
                institution_id=anomaly.record.source_id,
                institution_name=anomaly.involved_institutions[0] if anomaly.involved_institutions else "",
                patient_id=anomaly.record.patient_id,
                description=anomaly.description,
                severity=anomaly.severity,
                extra_data={
                    "target_id": anomaly.record.target_id,
                    "involved_institutions": anomaly.involved_institutions
                }
            ))

        # 2. Blockage异常（截流）
        blockage_anomalies = self.blockage_detector.detect(graph, records, institutions)
        for anomaly in blockage_anomalies:
            results.append(AnomalyResult(
                anomaly_type="blockage",
                institution_id=anomaly.institution_id,
                institution_name=anomaly.institution_name,
                description=anomaly.description,
                severity=None,
                extra_data={
                    "in_degree": anomaly.in_degree,
                    "expected_out_degree": anomaly.expected_out_degree,
                    "actual_out_degree": anomaly.actual_out_degree,
                    "blockage_score": anomaly.blockage_score
                }
            ))

        # 3. Blackhole异常（回转黑洞）
        blackhole_anomalies = self.blackhole_detector.detect(graph, records, institutions)
        for anomaly in blackhole_anomalies:
            results.append(AnomalyResult(
                anomaly_type="blackhole",
                institution_id=anomaly.institution_id,
                institution_name=anomaly.institution_name,
                description=anomaly.description,
                severity=None,
                extra_data={
                    "affected_patients": anomaly.affected_patients,
                    "patient_count": anomaly.patient_count,
                    "cycle_path": anomaly.cycle_path,
                    "time_window_days": anomaly.time_window_days
                }
            ))

        # 4. PingPong异常（高频往复）
        pingpong_anomalies = self.pingpong_detector.detect(graph, records, institutions)
        for anomaly in pingpong_anomalies:
            results.append(AnomalyResult(
                anomaly_type="pingpong",
                institution_id=anomaly.involved_institutions[0] if anomaly.involved_institutions else "",
                institution_name="",
                patient_id=anomaly.patient_id,
                description=anomaly.description,
                severity=None,
                extra_data={
                    "involved_institutions": anomaly.involved_institutions,
                    "referral_count": anomaly.referral_count,
                    "time_window_days": anomaly.time_window_days
                }
            ))

        self._results = results
        return results

    def filter_by_type(self, anomaly_type: str) -> List[AnomalyResult]:
        """按异常类型过滤。

        Args:
            anomaly_type: 异常类型（bypass/blockage/blackhole/pingpong）

        Returns:
            过滤后的异常结果列表
        """
        if anomaly_type == "all":
            return self._results
        return [r for r in self._results if r.anomaly_type == anomaly_type]

    def filter_by_institution(self, institution_id: str) -> List[AnomalyResult]:
        """按机构ID过滤。

        Args:
            institution_id: 机构ID

        Returns:
            过滤后的异常结果列表
        """
        return [r for r in self._results if r.institution_id == institution_id]

    def to_dataframe(self) -> pd.DataFrame:
        """导出为pandas DataFrame。

        Returns:
            异常结果DataFrame，包含 anomaly_type, institution_id, institution_name,
            patient_id, description, severity, extra_data
        """
        if not self._results:
            return pd.DataFrame(columns=[
                "anomaly_type", "institution_id", "institution_name",
                "patient_id", "description", "severity"
            ])

        data = [r.to_dict() for r in self._results]
        df = pd.DataFrame(data)

        # 展平 extra_data 中的嵌套字段（如果存在）
        if "extra_data" in df.columns:
            for col in ["in_degree", "expected_out_degree", "actual_out_degree",
                        "blockage_score", "patient_count", "referral_count"]:
                if col in df["extra_data"].iloc[0] if len(df) > 0 else False:
                    df[col] = df["extra_data"].apply(lambda x: x.get(col) if isinstance(x, dict) else None)

        return df

    def summary(self) -> Dict[str, int]:
        """返回各类型异常数量统计。

        Returns:
            字典 {anomaly_type: count}
        """
        summary = {anomaly_type: 0 for anomaly_type in ANOMALY_TYPES}
        for result in self._results:
            if result.anomaly_type in summary:
                summary[result.anomaly_type] += 1
        summary["total"] = len(self._results)
        return summary