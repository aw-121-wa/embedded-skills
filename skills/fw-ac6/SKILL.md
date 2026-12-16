---
name: fw-ac6
description: 自动转换 STM32CubeMX MDK .uvprojx，生成 CMSIS AC6 工程，迁移至 Arm Compiler 6、Keil MDK 或 CMSIS-Toolbox，排查 armclang、FreeRTOS 移植、分散加载和增量构建问题。
---

先问清目标入口或从工作区的实际构建任务确定。保留能工作的配置和首个错误。默认在隔离副本复现，避免 CubeMX 再生成覆盖手写内容。

## 自动转换

对常规 STM32CubeMX MDK C 工程优先运行本技能下的 scripts/convert.py。仅有 .ioc 时需先用 CubeMX 生成 MDK 工程。先检查目标、业务源树和内存布局。

```sh
python scripts/convert.py MDK-ARM/board.uvprojx --out AC6-new --user User --scatter MDK-ARM/board.sct --build
```

- --out 必须是不存在的同盘目录。生成工程引用原源码。多目标用 --target。--user 可重复，会递归加入 C 文件和有头文件的目录，避开测试和其他板型。
- 确认移植层适配后可传 --gcc-port，将 RVDS 路径与头文件同步切至匹配的 GCC 目录。默认保持原选择。
- 从项目配置或同名文件寻找 scatter。无专用布局且设备包内存配置适用时可选 --pack-layout。自定义 DMA、引导分区或大数组应保留原布局。
- 自动推断常见 STM32 设备包名，用 --pack 覆盖。--cmsis 可指定版本。默认 --optimize size。--build 需要激活 CMSIS 环境，失败时保留输出，改完生成配置后直接运行 cbuild。
- 仅迁移目标级基本宏、包含路径、C/汇编源和布局。逐文件属性、C++、复杂宏和额外编译参数需人工处理。未复刻自定义构建钩子和调试器。交付前核对启动、链接区域、ABI、关键功能宏和板端验证缺口。

## 人工复核

1. 区分 µVision 的 .uvprojx 与 CMSIS 的 .csolution.yml 和 .cproject.yml。前者检查目标 uAC6、设备、源文件、包含路径及分散加载设置，使用 $fw-project 的 keil.py。后者核对 compiler、上下文和工具环境。两种入口的源清单未必相同。
2. 运行 python <技能目录>/scripts/audit.py <工程.cproject.yml> [工程.uvprojx] 筛查直接列出的相对路径。再运行 cbuild list environment、csolution list toolchains。查编译器、设备 Pack、CMake、Ninja 和许可证。转换已有 µVision 工程时先查 uv2csolution --help，保留转换日志。
3. 从生成工程迁移业务源文件、宏、包含目录和链接布局。核对启动汇编语法和唯一向量表、CPU、FPU、浮点 ABI、C 标准、堆栈和库。FreeRTOS 的 port.c 与 portmacro.h 必须来自一致且适配处理器和编译器的移植层。不能只换 include，也不要为解决一次报错批量替换所有工程的 RVDS。
4. 使用 csolution convert <工程.csolution.yml> 定位转换错误，再用 cbuild <工程.csolution.yml> -a <活动目标>。检查实际编译命令和链接 MAP。遇到 L6406E/L6407E 先确定缺空间的执行区、段选择、初始化数据和实际容量。若代码区超限，可在副本比较 optimize: size 与原配置。保留调试信息并验证功能、时序和浮点语义。禁止虚增物理容量。
5. 分别记录新输出目录全量、无改动增量及修改一个源文件后的耗时与重编范围。不能用空构建证明编译器更快。每次 CubeMX 再生成后重复对比源清单和启动配置。把产物及待验项目交给 $fw-debug。

## 实测案例与边界

H750 工程的原生 MDK 描述引用 RVDS，实际通过构建的 CMSIS 描述在源码和头路径两处使用 GCC/ARM_CM4F，并通过自定义 scatter 文件放置 DMA 和大数组。这里只证明特定工程能链接，仍需验证上下文切换、中断和 FPU。迁移提交没有修改 HAL 源码。

Windows 上曾出现 cbuild 能显示版本但 list environment 报找不到路径。检查目录联接，将工具 PATH、CMSIS_COMPILER_ROOT、CMSIS_PACK_ROOT、AC6_TOOLCHAIN_版本号 在当前进程统一为真实路径。另一次转换失败源于已删除驱动仍留在清单中。先比对实际源树，再移除失效引用。调试优化下出现 .ANY 空间不足，改为体积优化后在原容量内完成链接。

