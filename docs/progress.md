# 进度

## chain2 字段的游戏名（分支 `field-names-game`）

依据：REE-Modding-Skill `drafts/re9-chain2-field-names.md`（RE9 chain2 v15）。只改名称、tooltip、键名与读写宽度，求解相关的默认值与行为不变。

### 已完成
- 文件头：+0x74 u8 改为 High FPS Calculate Mode（键 `highFpsCalculateMode`，枚举 Default / LimitedVariableStepTime / VariableStepTime）；+0x72 u16 的键 `highFPSCalculateMode` 改为 `restartDampingHoldIterations`，面板名仍为 Restart Damping Hold Iterations。+0x70、+0x72、+0x75 的 tooltip 注明游戏中无对应名称。文件模块中的字段同名改动，读写偏移不变。
- settings：Reduce Distance、Second Reduce Distance、Elastic Coef、Spring Calc Type、Motion Force Calc Type、Wind Effect Coef、Env Wind Effect Coef；无 getter 的字段在 tooltip 注明。chain2 的属性对话框中 Virtual Ground 改为 Virtual Ground Type。
- group：Node Interpolation Count；属性位 AngleLimit 显示为 Angle Limit，AngleLimitRestitution 保留 Angle Limit Bounce，tooltip 说明与运行时开关的区别。Exe Order、Enabled Scale Animation、Stretch Both、Stretch Both Auto Scale 原已是游戏名。Group Name Hash 不是面板字段（导出时由末节点的骨骼名计算），只在文件模块中注明。
- wind：+0x14 按 u32 读写（键 `unknown14`，不在面板显示，不进预设）；RE9 文件中 Wind Direction 为 2 时可以导入并原样写回。
- 枚举：chain2 的 SpringCalcType 选项名去掉 `Chain` 前缀；High FPS Calculate Mode 与 Wind Direction 中文件里的枚举外数值按原值保留并以数字列出。
- 兼容：打开旧 .blend 时把 `highFPSCalculateMode`、`wilds_unkn1` 移到新键（剪贴板同样处理），启用插件时也执行一次。预设不含文件头字段，无需迁移。偏好设置 Original RE Chain Editor names 切回各字段的旧名与旧选项名。
- `wd_api.API_VERSION` 升为 3，`docs/wd-interface.md` 记录改名。

### 测试
- 文件模块往返（无 Blender）：RE9 ch0100_44_00、wp3800_00 与原文件逐字节相同。MHWilds 3277 个 chain2：2656 个相同，621 个与原文件不同，改动前后输出逐字节一致（未改变）。
- Blender 5.1.2 后台导入→导出（替身骨架）：结果与 `main` 一致；wp3800 在 `main` 上导入失败，现在可以导入，文件头与 wind 记录逐字节相同。旧键迁移、旧名切换已验证。
- 未做游戏内测试，未部署。

### 未处理
- MHWilds 621 个文件往返不一致（改动前已存在）：117 个是输出缺少文件末尾的字节；504 个与文件头的 chain sub data 区有关，其中 492 个的 `chainSubDataCount` 为 0 而原文件的 `chainSubDataOffset` 非 0，12 个的计数非 0，写出时这一区被丢掉，其后的布局随之缩短。
