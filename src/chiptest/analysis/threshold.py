from __future__ import annotations
import numpy as np


class ThresholdAnalysis:
    """V0.1 compatibility implementation migrated from the original script."""

    def extract_threshold_voltage(self, idvg_data):
        """从IDVG数据中提取阈值电压（恒定电流法）"""
        if not idvg_data:
            print(f"器件{self.device_id} - 无IDVG数据提取阈值")
            return None
        try:
            # 双扫数据取正向部分
            if idvg_data['sweep_type'] == 'dual':
                ids = idvg_data['id'][:idvg_data['forward_points']]
                vgs = idvg_data['vg'][:idvg_data['forward_points']]
            else:
                ids = idvg_data['id']
                vgs = idvg_data['vg']

            # 找到最接近目标电流的点并插值
            target_idx = np.argmin(np.abs(ids - self.target_current))
            if target_idx in [0, len(ids) - 1]:
                return vgs[target_idx]
            vg1, vg2 = vgs[target_idx - 1], vgs[target_idx]
            id1, id2 = ids[target_idx - 1], ids[target_idx]
            vt = vg1 + (self.target_current - id1) * (vg2 - vg1) / (id2 - id1)
            print(f"器件{self.device_id} - 周期{idvg_data['cycle']} 阈值电压: {vt:.4f}V")
            return vt
        except Exception as e:
            print(f"器件{self.device_id} - 阈值提取失败: {str(e)}")
            return None


def extract_threshold_voltage(idvg_data, target_current=1e-7):
    """Offline entry point for the unchanged V0.1 constant-current algorithm."""
    from types import SimpleNamespace
    context = SimpleNamespace(target_current=target_current, device_id="offline")
    return ThresholdAnalysis.extract_threshold_voltage(context, idvg_data)
