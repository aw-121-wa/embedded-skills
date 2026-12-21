# Firmware Lab

独立试验版。以现有工程的可观察行为和开发需求为起点，使用项目原生命令。没有复制第三方技能包、项目固件或历史仓库。当前版本提供九个工作流程与十一个工具，提供 OpenOCD 烧录与 GDB 调试入口，探针驱动和工具链需单独安装。

| 入口 | 验收问题 |
| --- | --- |
| fw-architecture | 如何划分任务与模块、定义数据所有权、截止时间和故障恢复？ |
| fw-project | 能否区分主机与固件目标，给出可核对的构建、链接和产物证据？ |
| fw-diagnose | 能否识别陈旧反馈、绕回、错位时间戳和通信积压，并提出能排除假设的实验？ |
| fw-debug | 能否发现旧产物、段布局不符、缺失调试信息并还原 PC？ |
| fw-ac6 | 如何从 CubeMX 迁移至 Arm Compiler 6 并检查 CMSIS 工程差异？ |
| fw-driver | 如何分配外设所有权、选择接收策略和恢复传输？ |
| fw-control | 如何区分反馈延迟、饱和与调参问题？ |
| fw-review | 如何查出中断优先级冲突、共享数据竞争与时序风险？ |
| fw-verify | 能否重现失败，比较配置，明确哪些行为尚未验证？ |

## 试用

将 skills 下选定的子目录复制到测试项目的 .agents/skills/，在新会话显式使用对应名称。与旧技能对照时使用相同任务、相同工程快照、独立会话。避免一次同时启用两套自动流程。

脚本使用 Python 3.9+。主机仿真另需 CMake 3.22+、Ninja 和主机编译器。在包根运行 python check.py 检查脚本。运行 python skills/fw-verify/scripts/compare.py <独立主机测试目录> 比较两种配置，按需要设置 CC。临时目录会保留日志与构建产物。仅比较测试名称及通过状态，数值精度需要测试自身断言。

## 建议验证顺序

1. 从同一仓库选择一个主机目标和一个板端目标。要求输出各自编译器、功能宏、产物与链接依据，检查是否误选旧产物。
2. 重放旧零速、单节点掉线、延迟旧帧和新鲜反馈。记录错误确认次数与确认延迟。注入跨 ±180° 和计时器回绕数据，检查角度误差。
3. 对固定输入仅切换单一滤波或时序选项，记录误差分位数、最大延迟、丢帧和 CPU 占用。阈值由项目预先给定。
4. 换一款 MCU 和另一种构建系统，检查是否错误套用地址、探针、工具链或波特率。实机操作单独记录板型和固件版本。

每次记录日期、版本、输入、预期、实际、证据位置和结论。将失败输入保留为下一轮用例。分享记录前移除私有工程标识和本机路径。

## 离线调试

安装 Arm GNU Toolchain 后运行 python check_debug.py。脚本在临时目录编译最小样例，无须连接设备。使用示例：

```sh
python skills/fw-debug/scripts/elf_check.py app.elf --map app.map --section .text --source main.c --require-debug
```

用 --pc 加实际地址定位源码，可重复指定。--prefix 可替换 GNU 工具前缀。脚本仅支持 GNU ld 风格的 MAP 输出段。检查失败时先确认使用的固件版本和文件来源。

## 中断检查

运行 python check_irq.py 验证八种输入。以下示例假设优先级全部用于抢占，且指定的中断会调用 FreeRTOS API。按实际芯片、端口和工程配置替换参数。

```sh
python skills/fw-review/scripts/irq_check.py --bits 4 --threshold 5 --all-preempt --irq UART7_IRQn usart.c
```

退出码 0 表示给出的字面值符合范围，1 表示越界，2 表示需要人工核实或输入错误。源码扫描不执行预处理。请复核编译开关、实际分组和启动后的寄存器。

## 从旧版迁移

本版采用 fw- 前缀，使用目标工程自带的构建与调试环境。旧版 embedded- 入口及工具脚本不随新版安装。按需安装技能，Python 脚本仅使用标准库，外部工具按任务安装。


## 自动烧录与在线调试

需要 OpenOCD、Arm GNU Toolchain 和对应探针。以下为 CMSIS-DAP 与 STM32H7 示例。所有 probe.py 命令默认仅预览。核实芯片、地址和设备后，给需要执行的命令追加 --execute。多探针用 --serial 选定适配器。

```sh
python skills/fw-debug/scripts/probe.py flash --interface cmsis-dap --target stm32h7x --elf app.elf
python skills/fw-debug/scripts/probe.py server --interface cmsis-dap --target stm32h7x
python skills/fw-debug/scripts/probe.py attach --elf app.elf
```

烧录会写入并校验，需要校验后复位运行时再加 --reset-run。调试无需先烧录，分别在两个终端运行 server 和 attach。默认 GDB 端口为本机 3333。附加可能暂停目标。

### PowerShell 7 一键构建、检查、烧录

以下示例在目标项目根目录使用全局安装的脚本。替换预设名和产物路径。最后一行会实际烧录，默认不请求复位运行。

```powershell
$tools = Join-Path $HOME '.agents/skills/fw-debug/scripts'
$elf = 'build/Debug/app.elf'
cmake --preset Debug &&
    cmake --build --preset Debug &&
    python "$tools/elf_check.py" $elf --require-debug &&
    python "$tools/probe.py" flash --interface cmsis-dap --target stm32h7x --elf $elf --execute
```

运行 python check_probe.py 可离线验证命令生成和参数拒绝逻辑。测试不等于实机验证。

## 许可

[MIT](LICENSE) · Copyright 2026 aw-121-wa

## Keil MDK 和 AC6

Windows µVision 单工程模式需要 UV4.exe 和对应编译器、设备包。Python 包装脚本无需 CMake 或 GNU 工具。直接安装 fw-project 即可使用。可用 --uv4 指定程序路径或设置 KEIL_UV4。

```sh
python skills/fw-project/scripts/keil.py list board.uvprojx
python skills/fw-project/scripts/keil.py build board.uvprojx --target Debug --execute
python skills/fw-project/scripts/keil.py rebuild board.uvprojx --target Debug
python skills/fw-project/scripts/keil.py build-flash board.uvprojx --target Debug
```

默认预览。build-flash 追加 --execute 后会写入硬件，要求工程已配置下载器。flash 单独使用已有产物。编译警告默认阻止组合下载。详见 [µVision 命令行](https://www.keil.com/support/man/docs/uv4cl/uv4cl_commandline.htm)。

CMSIS-Toolbox 是另一条路径，可能使用扩展自带的 CMake 和 Ninja。先读 [fw-ac6](skills/fw-ac6/SKILL.md)。以下命令适用于已配置工具环境的工程。

```sh
python skills/fw-ac6/scripts/audit.py board.cproject.yml board.uvprojx
cbuild list environment
csolution list toolchains
cbuild board.csolution.yml -a Debug
```

审计工具仅扫描部分直接路径，无法解释完整 YAML、变量或条件。清单差异需人工核对。python check_keil.py 离线模拟返回码和清单，不访问设备。

## 自动转换 CubeMX 工程

输入是 CubeMX 生成的 MDK 单工程文件，输出是独立的 CMSIS-Toolbox 工程。转换只需 Python，编译需在已配置 Arm Compiler 6、Pack 和 cbuild 的终端运行。以项目根目录为当前目录，替换脚本路径与工程名称。

```sh
python <skills>/fw-ac6/scripts/convert.py MDK-ARM/board.uvprojx --out AC6-new --user User --scatter MDK-ARM/board.sct --build
```

输出目录不能已存在。只生成时去掉 --build。默认复用现有 FreeRTOS 端口。确认需要后用 --gcc-port 同时替换源与头文件路径。详见 [迁移步骤和限制](skills/fw-ac6/SKILL.md)。运行 python check_convert.py 可在无编译器的环境测试转换逻辑。

## 架构设计

### 让代码生成遵循项目约束

在接手项目时按需合并 [AGENTS.md 片段](skills/fw-architecture/templates/AGENTS.fragment.md)，保留已有规则。技能会引导设计与自检，只有实际执行检查脚本并处理退出码才会阻止后续自动步骤。推荐先阅读[增量检查说明](skills/fw-architecture/references/generation.md)。以下在工程根目录运行，替换工具路径、目录和有界入口。before.json 使用工程外的全新路径，包含本机信息，不提交到 Git。

```sh
python /path/to/gate.py . --scope Core --scope User --periodic Control_Step --save ../before.json
# 修改源码后
python /path/to/gate.py . --scope Core --scope User --periodic Control_Step --baseline ../before.json
```

规则按需阅读 [模块接口](skills/fw-architecture/references/modules.md)、[状态机](skills/fw-architecture/references/machine.md)、[FreeRTOS](skills/fw-architecture/references/rtos.md)。[异步取消示例](skills/fw-architecture/templates/operation.c) 附带主机测试，在本仓库运行 python check_generation.py。示例不访问硬件。


调用 [fw-architecture](skills/fw-architecture/SKILL.md) 设计新工程或审查现有任务边界。例如「追踪一次传感器采样到执行器反馈，给出任务预算、队列容量、超期处理和可验证的改造顺序」。


### 架构检查与验证

从仓库根目录运行以下命令。--deny 由工程自己定义，示例表示驱动不应直接包含应用头文件。目录按扫描根计算。

```sh
python skills/fw-architecture/scripts/scan.py path/to/sources --deny Drivers=App
python check_architecture.py
```

扫描需要 Python，模板自测另需主机 GCC。工具输出为初筛线索，请查阅[覆盖边界](skills/fw-architecture/references/scan.md)。另有[评审模板](skills/fw-architecture/templates/design.md)、[异步事务示例](skills/fw-architecture/templates/transaction.h)和[独立行为评估题](evaluations/architecture.md)。自动测试不衡量模型回答质量。

## 运行中变量观测

使用 Arm GNU nm 读取与设备固件匹配的 ELF 或 AXF。预览无需探针或 pyOCD。连接时使用安装有 pyOCD 的 Python，先运行 pyocd list 检查探针。以下变量为示例。

```sh
python skills/fw-debug/scripts/live.py app.axf uwTick errors offset:i32 gain:f32 --target stm32h750xx
```

追加 --execute 才连接。默认每 100 ms 请求一次，共 50 次。--ms 和 --count 调整间隔与次数，--csv trace.csv 创建新文件，省略时输出到终端。多个探针需通过 --uid 提供精确 ID。仅支持内置目标上可唯一解析、对齐的 4 字节 RAM 数据符号，按小端读取。类型由调用者确认。

调试会话可能改变芯片的调试状态，先关闭其他调试器。禁止将构建成功当作板上版本一致的证据。输出为主机采样时间，读数可能受 D-Cache、探针带宽及单次读取时间影响。关注趋势时先采少量计数器；测微秒时序请用板端计时或外部仪器。

## 可选 Clang 复核

```sh
python skills/fw-review/scripts/ast_review.py driver.c --function step --function receive --flags -Iinclude -DENABLE=1
```

可指定 --clang 和 --target，--flags 必须放最后，路径随编译参数传入。工具仅处理一个翻译单元，在内存解析 Clang JSON，不保存语法树。优先使用已有轻量扫描，只在复核单个 C 文件时开启。间接调用、跨文件数据流与实际抢占需人工核对。python check_optional.py 使用模拟内存和本地 Clang 做离线测试。

### 低成本值守

持续监控时，[fw-debug](skills/fw-debug/references/monitoring.md) 指导主模型根据宿主当前支持的模型和成本信息选择经济型监控代理。没有绑定厂商或内置收费接口。只有宿主支持委派且允许对应数据流时才启用，其他情况下使用本地规则。

```sh
python skills/fw-debug/scripts/monitor.py capture.csv --rise errors --above temp=70 --expected 600
```

也可以从标准输入流式读取 live.py 格式的 CSV。脚本本身只做本地判断，不调用模型。退出码 0、1、2 分别表示未发现异常、发现异常、输入或采集异常。运行 python check_monitor.py 可离线验证。
