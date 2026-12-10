from __future__ import annotations
import os
from time import sleep
from typing import Dict, Any
from chiptest.hardware.session_manager import SessionManager
from chiptest.routing.controller import RoutingController
from chiptest.operations.sweep import SweepOperations
from chiptest.operations.pulse import PulseOperations
from chiptest.measurements.idvg import IDVGMeasurement
from chiptest.measurements.ispp import ISPPMeasurement
from chiptest.analysis.threshold import ThresholdAnalysis
from chiptest.visualization.idvg import IDVGPlotting
from chiptest.visualization.ispp import ISPPPlotting
from chiptest.storage.csv_writer import CSVStorage
from chiptest.storage.run_context import RunContext
from chiptest.report.summary import SummaryReport
from chiptest.parameters.defaults import IDVG_DEFAULTS, ISPP_DEFAULTS
from chiptest.safety import SafetyChecks


class DeviceTester(SessionManager, RoutingController, SweepOperations, PulseOperations, IDVGMeasurement, ISPPMeasurement, ThresholdAnalysis, IDVGPlotting, ISPPPlotting, CSVStorage, RunContext, SummaryReport, SafetyChecks):
    """V0.1 compatibility implementation migrated from the original script."""

    def __init__(self, array_device_config: Dict, base_data_dir: str = "array_device_data", *, drivers, wait=sleep, parameters=None):
        """初始化：从ArrayTester传入的配置中提取参数"""
        self.drivers = drivers
        self.wait = wait
        self.cleanup_errors = []
        self.safety_fault = None
        self.array_config = array_device_config
        self.device_id = self.array_config["device_id"]
        self.base_data_dir = base_data_dir

        # 从配置中提取核心参数
        self.test_port_config = self.array_config["test_port_config"]
        self.off_wl_config = self.array_config["off_wl_config"]
        self.instrument_config = self.array_config["instrument_config"]
        self.off_gate_voltage = self.array_config["off_gate_voltage"]

        # 资源会话管理（多开关/多源表/多波形发生器）
        self.switch_sessions: Dict[str, Any] = {}  # {开关资源: 会话}
        self.dcpower_sessions: Dict[str, Any] = {}  # {源表资源: 会话}
        self.waveform_sessions: Dict[str, Any] = {}  # {波形发生器资源: 会话}

        # 数据目录初始化（含器件ID）
        self.single_device_ispp_dir = os.path.join(self.base_data_dir, f"device_{self.device_id}_ispp")
        self.pre_ispp_test_dir = os.path.join(self.single_device_ispp_dir, "pre_ispp_test")
        os.makedirs(self.pre_ispp_test_dir, exist_ok=True)

        # ISPP测试参数（可根据需求调整）
        idvg = parameters.idvg if parameters else IDVG_DEFAULTS
        ispp = (parameters.ispp if parameters else None) or ISPP_DEFAULTS
        self.target_current = idvg.target_current  # 阈值提取的目标电流
        self.gate_current_limit = 1e-5  # 栅极电流异常阈值
        self.base_voltage = ispp.base_voltage
        self.voltage_step = ispp.voltage_step  # 基础编程电压（提高阈值用）
        self.fixed_reduction_voltage = ispp.reduction_voltage  # 固定降低阈值电压
        self.vt_shift_compliance = ispp.vt_tolerance  # 阈值达标容差（V）
        self.program_pulse_width = ispp.pulse_width  # 脉冲宽度（秒）
        self.program_duty_cycle = 0.5  # 占空比
        self.max_program_cycles = ispp.max_cycles  # 最大编程周期
        self.NUMBER_OF_SAMPLES = ispp.number_of_samples  # 波形采样数
        self.POSITIVE_WAVE = [1 if x < (self.NUMBER_OF_SAMPLES / 1000) else 0 for x in range(self.NUMBER_OF_SAMPLES)]
        self.NEGATIVE_WAVE = [-1 if x < (self.NUMBER_OF_SAMPLES / 1000) else 0 for x in range(self.NUMBER_OF_SAMPLES)]

        # 数据存储
        self.all_data = {}
        self.pre_ispp_dualsweep_data = None
        self.current_target_vt = None
        self.target_data_dir = None

