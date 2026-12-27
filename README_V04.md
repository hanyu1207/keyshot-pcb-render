# PCB KeyShot Auto V0.4.0 — 实际外观试用

这版是针对超声波流量计 PCB 的实拍截图与 V0.2/V0.3 几何报告编写的外观方案，不是已经核实的实物 BOM 色彩。
重点改变 LCD、USB、SW1 和 LDO1 这 11 个可明确定位的对象。LED 的实际颜色及其余默认材质尚未确认，暂不修改。保留 V0.3 的基础粗糙度和场景设置功能。

## 安装

解压到 E:\work\keyshot\pcb-render\，保留 V0.2、V0.3.2、material_rules.json 和 material_style_profile.json。其中 V0.2、V0.3.2 是本版的依赖。
V0.4 新增 PCB_KeyShot_Auto_v0_4.py、visual_rules.json、本文及回归测试。

**必须将原始 BIP 另存为新文件**。报告显示原始路径为 E:\work\keyshot\超声波流量计\超声波流量计.bip。
建议另存为 E:\work\keyshot\超声波流量计\超声波流量计_外观测试.bip。不要改变模型树中原来的模型名/布局。
脚本会拒绝对报告中的原始文件执行变更。如果路径仍为原始文件，它只输出预览。

在 KeyShot 脚本控制台（不是 PowerShell）：

```python
import runpy; _ = runpy.run_path(r"E:\work\keyshot\pcb-render\PCB_KeyShot_Auto_v0_4.py", run_name="__main__")
```

控制台预期显示 **预计修改对象: 11**，以及六类材质组和两个屏幕色彩项。
在独立 BIP 测试文件上，确认试用并把 CANCEL 改为 APPLY。默认不执行变化。确认后脚本才执行修改，且不自动保存 BIP。

如 GUI 兼容性再次阻塞，可使用明确指定测试副本路径的直接执行模式（必须先按上面路径另存并打开该 BIP）：

```python
import runpy; _ = runpy.run_path(r"E:\work\keyshot\pcb-render\PCB_KeyShot_Auto_v0_4.py", run_name="__main__", init_globals={"PCB_MODE":"apply","PCB_CONFIRM":"APPLY_TEST_COPY","PCB_TEST_BIP":r"E:\work\keyshot\超声波流量计\超声波流量计_外观测试.bip"})
```

脚本核对当前打开文件和显式确认，仍然执行全套预检。若不是该路径，请更改参数成真实测试文件路径。

## 外观设定

| 分组 | 源材质 | 试用外观 |
|---|---|---|
| LCD 模块 PCB | mat_57 / LCD 中平面 mat_51 | 复制当前绿色 core |
| LCD 外框及内部结构 | mat_59 / LCD 中立体 mat_51 | 复制当前深色塑料 mat_18 |
| LCD 显示底色 | mat_58 | RGB (0.09, 0.15, 0.08)，Alpha 1 |
| LCD 有效显示面 | mat_55 | RGB (0.28, 0.40, 0.20)，Alpha 1 |
| USB 外部候选 | USB1 大尺寸 mat_52 | 复制银灰金属 mat_40 |
| USB 内部候选 | USB1 小尺寸 mat_52、default 大尺寸 | 复制深色塑料 mat_18 |
| SW1 外壳 | mat_53 | 复制深色塑料 mat_18 |
| LDO1 封装 | mat_36 #1 | 复制深色塑料 mat_18 |

LCD 显示未添加虚构文字、数字、背光或发光，需核实实物屏幕颜色再调整。
其他材质，比如 LED 灯罩、USB 端子、阻焊层、U2 与其余默认材料，均不触碰。

每组第一次以 KeyShot SceneNode.setMaterial(anchor, link=False) 创建独立外观副本；后续同组对象才链接至此副本。不同角色不合并为同一个材质。内部名称由 KeyShot 生成，以结果报告的 clone 字段为准。若 API 返回无法确认独立副本，停止执行，不假定成功。
两个显示区域原本是各自独占单一对象的漫反射材质，因此在图节点、具体值、无连接与使用范围校验通过后修改 diffuse 色彩，且回读确认。

## 保守校验

精确匹配 scope_path + 完整零件名称 + 当前材质 + 原报告几何包围盒尺寸（使用 KeyShot 返回的世界坐标单位，不臆测 mm）。
每个选择器必须唯一命中，不允许重叠、隐藏/锁定对象、源/基准材质混淆。若模型尺寸、材料、场景文件发生变化，则停止。应用时重新扫描，确认计划与预览一致。
V0.4 是针对本次导入基线建立的校准预设；并不保证 mat_XX 跨板稳定。如果 V0.4 已成功执行，再次运行原始规则可能因源材质已经改变而安全拒绝，请保留结果报告，按需更新规则或从原始基线的另存副本重新运行。

## 结果与维护

%USERPROFILE%\KeyShot_PCB_Auto\PCB_V04_*_preview.json 和 PCB_V04_*_result.json 保存预检及实际结果、角色副本名称、逐部件回读和错误。
如果执行出现 partial_or_failed：可能已有部分修改，不要保存测试副本，检查结果并反馈；没有自动回滚保证。
只有 complete 才代表全部计划操作已回读确认，仍须肉眼复核外观是否符合实物。
本次通过 8 项模拟测试与两份真实报告交叉回归；未对你的实机执行。实际试用颜色/角色是推断和建议，而非实物材质验证。

维护 visual_rules.json 中的 selectors、anchor_material、target_rgba、enabled。请不要通过放宽容差来绕过校验；先扫描新型号并校准规则。通过 Git 提交新配置及脚本，保留基线和副本 BIP。
普通 Python 可执行 python -m unittest discover -s tests -p test_visual.py -v。
