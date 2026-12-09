from __future__ import annotations
from typing import Dict, List, Tuple
from chiptest.routing.mapping import MappingLoader
from chiptest.routing.resolver import RouteResolver


class ArrayTester(MappingLoader, RouteResolver):
    """V0.1 compatibility implementation migrated from the original script."""

    def __init__(self, device_file: str, port_switch_file: str, instrument_switch_file: str):
        """初始化，读取配置文件"""
        self.device_file = device_file
        self.device_info_list: List[Dict] = self._read_device_info(device_file)
        self.port_switch_map: Dict[Tuple[str, int], Dict] = self._read_port_switch(port_switch_file)
        self.instrument_switch_map: Dict[Tuple[str, str], Dict] = self._read_instrument_switch(instrument_switch_file)

    def get_all_device_ids(self) -> List[int]:
        """获取所有待测器件ID列表"""
        return [d["device_id"] for d in self.device_info_list]

