from __future__ import annotations


class RoutingController:
    """V0.1 compatibility implementation migrated from the original script."""

    def configure_off_WL(self):
        """配置所有关断WL：按开关矩阵连接对应的关断源表并施加电压"""
        print(f"器件{self.device_id} - 配置关断WL（共{len(self.off_wl_config)}个开关资源）")

        # 为每个开关矩阵配置关断WL
        for switch_res, config in self.off_wl_config.items():
            switch_session = self._get_switch_session(switch_res)
            switch_session.disconnect_all()
            for wl_ch in config["output_channels"]:
                switch_session.connect(
                    config["input_channel"],  # 关断源表到开关的输入通道
                    wl_ch  # 开关到关断WL的输出通道
                )
                #print(switch_session.get_path(config["input_channel"],wl_ch))
            print(
                f"开关矩阵{switch_res} - 关断WL配置完成（电压：{self.off_gate_voltage}V，数量：{len(config['output_channels'])}）")

    def configure_switch_for_measurement(self):
        """配置开关为测量模式（源极接GND，漏极/栅极接源表）
        返回：True-配置成功，False-配置失败
        """
        try:
            print(f"器件{self.device_id} - 配置测量模式开关")
            sl_config = self.test_port_config["SL"]
            bl_config = self.test_port_config["BL"]
            wl_config = self.test_port_config["WL"]

            # 1. 验证开关矩阵资源是否存在（避免空配置）
            if not all([sl_config.get("switch_resource"),
                       bl_config.get("switch_resource"),
                       wl_config.get("switch_resource")]):
                raise ValueError("测量模式开关配置缺失（switch_resource为空）")

            # 打印用于实际connect()的三条路线，便于现场排查。
            for label, route, input_key in [
                ("SL", sl_config, "input_channel"),
                ("BL", bl_config, "dcpower_input_channel"),
                ("WL", wl_config, "dcpower_input_channel"),
            ]:
                print(f"器件{self.device_id} - {label}路由: "
                      f"{route['switch_resource']} "
                      f"{route[input_key]} -> {route['output_channel']}")

            # 2. 获取开关会话（若连接失败会触发异常）
            try:
                sl_switch = self._get_switch_session(sl_config["switch_resource"])
                bl_switch = self._get_switch_session(bl_config["switch_resource"])
                wl_switch = self._get_switch_session(wl_config["switch_resource"])
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接失败: {str(e)}")

            # 3. 执行开关操作（断开所有连接→建立新连接）
            try:
                # 断开所有现有连接（避免残留连接干扰）
                sl_switch.disconnect_all()
                bl_switch.disconnect_all()
                wl_switch.disconnect_all()
                self.configure_off_WL()

                # 建立测量模式连接
                sl_switch.connect(
                    sl_config["input_channel"],  # ,源极接GND的输入通道'r5',#
                    sl_config["output_channel"]  # 源极到器件的输出通道'c50'#
                )
                #print(sl_switch.get_path(sl_config["input_channel"], sl_config["output_channel"]))
                bl_switch.connect(
                    bl_config["dcpower_input_channel"],  # 漏极接源表的输入通道'r4',#
                    bl_config["output_channel"]          # 漏极到器件的输出通道'c58'#
                )
                #print(bl_switch.get_path(bl_config["dcpower_input_channel"],bl_config["output_channel"]))
                wl_switch.connect(
                    wl_config["dcpower_input_channel"],  # 栅极接源表的输入通道'r3',#
                    wl_config["output_channel"]          # 栅极到器件的输出通道'c48'#
                )
                #print(wl_switch.get_path(wl_config["dcpower_input_channel"],wl_config["output_channel"] ))
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接配置失败: {str(e)}")
            #print(wl_switch.get_path('r5','c30'))
            #print(niswitch.Session('2532_16_32').get_path('r1', 'c5'))
            # 4. 配置漏极/栅极源表参数（确保源表状态正常）
                #             # 获取当前开关矩阵对应的关断源表
            off_gate_dcp_config1 = self.instrument_config["off_gate_dcpower1"]
            off_gate_dcp_config2 = self.instrument_config["off_gate_dcpower2"]
                # off_gate_dcp_session.output_enabled = True
            drain_dcp = self.instrument_config["drain_dcpower"]
            gate_dcp = self.instrument_config["gate_dcpower"]
            print(off_gate_dcp_config1,off_gate_dcp_config2,drain_dcp,gate_dcp)
            try:
                # 配置关断源表参数
                off_gate_dcp_session1 = self._get_dcpower_session(off_gate_dcp_config1["resource"])
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].abort()
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].source_mode = self.drivers.nidcpower.SourceMode.SINGLE_POINT
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].voltage_level = self.off_gate_voltage
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].current_limit = 1e-6
                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].current_limit_range = 1e-6

                off_gate_dcp_session1.channels[off_gate_dcp_config1["channel"]].initiate()

                off_gate_dcp_session2 = self._get_dcpower_session(off_gate_dcp_config2["resource"])
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].abort()
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].source_mode = self.drivers.nidcpower.SourceMode.SINGLE_POINT
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].voltage_level = self.off_gate_voltage
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].current_limit = 1e-6
                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].current_limit_range = 1e-6

                off_gate_dcp_session2.channels[off_gate_dcp_config2["channel"]].initiate()
                # 漏极源表配置
                drain_session = self._get_dcpower_session(drain_dcp["resource"])
                drain_session.channels[drain_dcp["channel"]].abort()  # 终止可能的运行状态
                drain_session.channels[drain_dcp["channel"]].source_mode = self.drivers.nidcpower.SourceMode.SINGLE_POINT
                drain_session.channels[drain_dcp["channel"]].voltage_level = 0.0
                drain_session.channels[drain_dcp["channel"]].current_limit = 1e-4
                drain_session.channels[drain_dcp["channel"]].current_limit_range = 1e-4
                drain_session.channels[drain_dcp["channel"]].voltage_limit = 10.0
                #drain_session.abort()
                drain_session.channels[drain_dcp["channel"]].initiate()
                #专门为4_32阵列设计的源表启动，用于充当SL
                gnd_session = self._get_dcpower_session('PXIe-4163')
                gnd_session.channels[19].abort()
                gnd_session.channels[19].source_mode = self.drivers.nidcpower.SourceMode.SINGLE_POINT
                gnd_session.channels[19].voltage_level = 0.1
                gnd_session.channels[19].current_limit = 1e-4
                gnd_session.channels[19].current_limit_range = 1e-4
                gnd_session.channels[19].voltage_limit = 10.0
                # gate_session.abort()
                gnd_session.channels[19].initiate()
                # 栅极源表配置
                gate_session = self._get_dcpower_session(gate_dcp["resource"])
                gate_session.channels[gate_dcp["channel"]].abort()  # 终止可能的运行状态
                gate_session.channels[gate_dcp["channel"]].source_mode = self.drivers.nidcpower.SourceMode.SINGLE_POINT
                gate_session.channels[gate_dcp["channel"]].voltage_level = 0.0
                gate_session.channels[gate_dcp["channel"]].current_limit = 1e-6
                gate_session.channels[gate_dcp["channel"]].current_limit_range = 1e-6
                gate_session.channels[gate_dcp["channel"]].voltage_limit = 10.0
                #gate_session.abort()
                gate_session.channels[gate_dcp["channel"]].initiate()
            except Exception as e:
                raise RuntimeError(f"源表配置失败: {str(e)}")

            self.wait(0.5)
            print(f"器件{self.device_id} - 测量模式配置成功")
            return True

        except Exception as e:
            print(f"器件{self.device_id} - 测量模式配置失败: {str(e)}")
            # 失败时尝试断开所有开关连接，避免影响后续操作
            self.close_all_instruments()
            return False

    def configure_switch_for_programming(self):
        """配置开关为编程模式（源极接GND，栅极/漏极接波形发生器）
        返回：True-配置成功，False-配置失败
        """
        try:
            print(f"器件{self.device_id} - 配置编程模式开关")
            sl_config = self.test_port_config["SL"]
            bl_config = self.test_port_config["BL"]
            wl_config = self.test_port_config["WL"]
            waveform_source_config = self.instrument_config["waveform"]["source"]

            # 编程需要栅极与漏极各有独立的AWG信号路径。
            if not wl_config.get("waveform_gate_input") or not bl_config.get("waveform_drain_input"):
                print(f"器件{self.device_id} - 编程模式不可用: "
                      f"WL波形行={wl_config.get('waveform_gate_input')}, "
                      f"BL波形行={bl_config.get('waveform_drain_input')}。"
                      "请核实物理接线后再编程。")
                return False
            if (wl_config["switch_resource"] == bl_config["switch_resource"] and
                    wl_config["waveform_gate_input"] == bl_config["waveform_drain_input"]):
                print(f"器件{self.device_id} - 编程模式不可用: "
                      "WL与BL在同一矩阵内共用AWG输入行，无法施加两路独立脉冲。")
                return False

            # 1. 验证开关矩阵资源是否存在
            if not all([sl_config.get("switch_resource"),
                        bl_config.get("switch_resource"),
                        wl_config.get("switch_resource"),
                        waveform_source_config.get("switch_resource")]):
                raise ValueError("编程模式开关配置缺失（switch_resource为空）")

            # 2. 获取开关会话（若连接失败会触发异常）
            try:
                sl_switch = self._get_switch_session(sl_config["switch_resource"])
                bl_switch = self._get_switch_session(bl_config["switch_resource"])
                wl_switch = self._get_switch_session(wl_config["switch_resource"])
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接失败: {str(e)}")

            # 3. 执行开关操作（断开所有连接→建立新连接）
            try:
                # 断开所有现有连接
                sl_switch.disconnect_all()
                bl_switch.disconnect_all()
                wl_switch.disconnect_all()

                # 建立编程模式连接
                sl_switch.connect(
                    waveform_source_config["input_channel"],  # 源极接GND的输入通道
                    sl_config["output_channel"]  # 源极到器件的输出通道
                )
                bl_switch.connect(
                    bl_config["waveform_drain_input"],  # 漏极接波形发生器的输入通道（BL所在矩阵）
                    bl_config["output_channel"]  # 漏极到器件的输出通道
                )
                wl_switch.connect(
                    wl_config["waveform_gate_input"],  # 栅极接波形发生器的输入通道
                    wl_config["output_channel"]  # 栅极到器件的输出通道
                )
            except Exception as e:
                raise RuntimeError(f"开关矩阵连接配置失败: {str(e)}")

            print(f"器件{self.device_id} - 编程模式配置成功")
            return True

        except Exception as e:
            print(f"器件{self.device_id} - 编程模式配置失败: {str(e)}")
            # 失败时尝试断开所有开关连接
            self.close_all_instruments()
            return False

