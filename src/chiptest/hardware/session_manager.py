from __future__ import annotations
from chiptest.hardware.switch_matrix import SwitchSessions
from chiptest.hardware.smu import SMUSessions
from chiptest.hardware.awg import AWGSessions


class SessionManager(SwitchSessions, SMUSessions, AWGSessions):
    """V0.1 compatibility implementation migrated from the original script."""

    def connect_all_instruments(self, *, programming=True):
        """连接所有仪器（含关断WL配置）"""
        try:
            self.configure_off_WL()  # 配置关断WL

            # 连接漏极/栅极源表
            drain_dcp = self.instrument_config["drain_dcpower"]
            gate_dcp = self.instrument_config["gate_dcpower"]
            self._get_dcpower_session(drain_dcp["resource"])
            self._get_dcpower_session(gate_dcp["resource"])

            # 连接两个关断源表
            off1_dcp = self.instrument_config["off_gate_dcpower1"]
            off2_dcp = self.instrument_config["off_gate_dcpower2"]
            self._get_dcpower_session(off1_dcp["resource"])
            self._get_dcpower_session(off2_dcp["resource"])

            if programming:
                # 连接波形发生器（栅极和漏极）
                waveform_gate = self.instrument_config["waveform"]["gate"]
                waveform_drain = self.instrument_config["waveform"]["drain"]
                if waveform_gate["resource"] == waveform_drain["resource"]:
                    # 同一波形发生器的不同通道
                    self._get_waveform_session(
                        waveform_gate["resource"],
                        [waveform_gate["channel"], waveform_drain["channel"]]
                    )
                else:
                    # 不同波形发生器
                    self._get_waveform_session(waveform_gate["resource"], [waveform_gate["channel"]])
                    self._get_waveform_session(waveform_drain["resource"], [waveform_drain["channel"]])

            print(f"器件{self.device_id} - 所有仪器连接完成")
            return True
        except Exception as e:
            print(f"器件{self.device_id} - 仪器连接失败: {str(e)}")
            self.close_all_instruments()
            return False

    def _safe_disconnect_switches(self):
        """安全断开所有开关连接（用于配置失败后的清理）"""
        try:
            for switch_res, session in self.switch_sessions.items():
                session.disconnect_all()
            print(f"器件{self.device_id} - 开关连接已安全断开")
        except Exception as e:
            print(f"器件{self.device_id} - 开关断开失败: {str(e)}")

    def close_all_instruments(self):
        """Best-effort cleanup: attempt every output shutdown before disconnecting routes.

        Raises if any cleanup step fails; caller must stop the batch. This is not
        a hardware safety certification.
        """
        errors = []
        def attempt(label, action):
            try:
                action()
            except Exception as exc:
                errors.append(f"{label}: {exc}")
        for kind, sessions in (("AWG", self.waveform_sessions), ("SMU", self.dcpower_sessions)):
            for key, session in sessions.items():
                attempt(f"{kind} {key} disable", lambda s=session: setattr(s, "output_enabled", False))
                attempt(f"{kind} {key} abort", session.abort)
        for key, session in self.switch_sessions.items():
            attempt(f"Switch {key} disconnect", session.disconnect_all)
        for sessions in (self.waveform_sessions, self.dcpower_sessions, self.switch_sessions):
            for key, session in sessions.items():
                attempt(f"{key} close", session.close)
            sessions.clear()
        if errors:
            self.cleanup_errors.extend(errors)
            raise RuntimeError("Instrument cleanup failed: " + "; ".join(errors))
        print(f"器件{self.device_id} - 所有仪器已关闭")
