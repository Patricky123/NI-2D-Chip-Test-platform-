from __future__ import annotations
from typing import Any


class SwitchSessions:
    """V0.1 compatibility implementation migrated from the original script."""

    def _get_switch_session(self, switch_resource: str) -> Any:
        """获取开关会话（缓存复用，支持多开关）"""
        if switch_resource not in self.switch_sessions:
            try:
                session = self.drivers.niswitch.Session(switch_resource)
                self.switch_sessions[switch_resource] = session
                print(f"器件{self.device_id} - 连接开关: {switch_resource}")
            except Exception as e:
                raise RuntimeError(f"开关{switch_resource}连接失败: {str(e)}")
        return self.switch_sessions[switch_resource]

