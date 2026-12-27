# KeyShot PCB Auto V0.5.0（工程化预览版）

面向 KeyShot Studio 2025 的 PCB 材质初始化工具。目标是自动处理重复工作，保留人工最终判断。**当前版本默认只读；所有写入必须明确选择操作并确认独立测试 BIP。**

本次以仓库基线 `32afcbe` 的上传文件为基础整理。2026-12-27 已在用户 KeyShot（API 14.0.0.176）实机通过 V0.5.0 只读扫描。详见 MS1030 材质基线；材质写入及摄影仍待实际测试。

## 立即使用

在 KeyShot 中打开已另存的 PCB 工程，打开「编写脚本 → 控制台」，输入：

```python
import runpy; _ = runpy.run_path(r"E:\work\keyshot\pcb-render\PCB_KeyShot_Auto.py", run_name="__main__")
```

首次或当前手工精调完的 PCB：选择「新 PCB / 全场景」或项目 MS1030，操作选「只读扫描 / 最终材质基线」，确定。报告保存在 `%USERPROFILE%\KeyShot_PCB_Auto`，不会修改 BIP。对已手调完的工程，暂时仅需此步骤，不要重跑旧板试用规则。

```python
# 无弹窗、强制只读方式
import runpy; _ = runpy.run_path(r"E:\work\keyshot\pcb-render\PCB_KeyShot_Auto.py", run_name="__main__", init_globals={"PCB_MODE": "audit"})
```

## 文档

- [PCB_USAGE.md](PCB_USAGE.md)：操作、报告、当前 PCB 与新 PCB 流程。
- [PCB_MAINTENANCE.md](PCB_MAINTENANCE.md)：配置、规则维护、离线校准、Git 更新、回滚。
- [docs/MS1030_FINAL_MATERIALS.md](docs/MS1030_FINAL_MATERIALS.md)：实机最终材质基线（28 种）、逐器件统计、蓝色待核查项。
- [docs/MATERIAL_PARAMETERS.md](docs/MATERIAL_PARAMETERS.md)：真实历史 API 参数、试用参数和人工推荐值。
- [docs/AUDIT_V05.md](docs/AUDIT_V05.md)：源码核对、测试记录、限制。
- [CHANGELOG.md](CHANGELOG.md)：更新记录。

## 目录

```text
PCB_KeyShot_Auto.py        # 唯一用户运行入口
pcb_auto/                 # 通用扫描、规则引擎、项目试用引擎、报告
config/                   # 通用候选分类、人工材质参考、摄影试用配置
projects/MS1030/          # 超声波 PCB 专用真实历史配置
projects/TEMPLATE/        # 新项目空模板
tools/calibrate.py        # 普通 Python 离线辅助，不依赖 lux
tests/                    # 新模块模拟回归
archive/v0.4.x/           # 9 个原始脚本、原配置、旧 README、旧测试（不再是正式运行入口）
docs/
```

### 测试（普通 Python）

```powershell
python -m unittest discover -s tests -v
python -m unittest discover -s archive/v0.4.x/tests -v
```

当前活动测试 44 项（含新增基线工具 8 项）、历史测试 32 项通过。所有自动写入仍需要 KeyShot 2025 独立 BIP 实机验证；未宣称 V0.5 为稳定生产版本。
