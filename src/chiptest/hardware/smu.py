from __future__ import annotations
from typing import Any


class SMUSessions:
    """V0.1 compatibility implementation migrated from the original script."""

    def _get_dcpower_session(self, dcpower_resource: str) -> Any:
        """获取源表会话（缓存复用，支持多源表）"""
        if dcpower_resource not in self.dcpower_sessions:
            try:
                session = self.drivers.nidcpower.Session(dcpower_resource)
                self.dcpower_sessions[dcpower_resource] = session
                print(f"器件{self.device_id} - 连接源表: {dcpower_resource}")
            except Exception as e:
                raise RuntimeError(f"源表{dcpower_resource}连接失败: {str(e)}")
        return self.dcpower_sessions[dcpower_resource]

