from __future__ import annotations
import os
from datetime import datetime


class RunContext:
    """V0.1 compatibility implementation migrated from the original script."""

    def init_target_data(self, target_vt):
        """初始化当前目标态的数据目录和存储结构"""
        self.current_target_vt = target_vt
        target_key = f"target_{target_vt:.1f}V"
        self.target_data_dir = os.path.join(self.single_device_ispp_dir, f"target_{target_vt:.1f}V")
        os.makedirs(self.target_data_dir, exist_ok=True)

        if target_key not in self.all_data:
            self.all_data[target_key] = {
                'idvg_data': [],  # (周期, IDVG数据)
                'pulse_threshold_data': []  # (周期, 栅压, 源漏压, 电压和, 阈值)
            }
        print(f"器件{self.device_id} - 目标态{target_vt}V数据目录: {self.target_data_dir}")

    def get_current_time(self):
        """返回当前时间字符串"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

