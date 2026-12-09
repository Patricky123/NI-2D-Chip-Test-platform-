from __future__ import annotations


class SafetyChecks:
    """V0.1 compatibility implementation migrated from the original script."""

    def check_gate_current(self, gate_current):
        """检查栅极电流是否异常，异常则终止程序"""
        if abs(gate_current) > self.gate_current_limit:
            error_msg = f"器件{self.device_id} - 栅极电流异常: {gate_current:.2e}A（超过阈值{self.gate_current_limit:.2e}A）"
            print(error_msg)
            self.safety_fault = error_msg
            self.close_all_instruments()
            raise RuntimeError(error_msg)  # 抛出异常

