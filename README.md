# PCB KeyShot Auto V0.2.0

适用目标：KeyShot Studio 2025（实机报告 API 14.0.0.176，Python 3.12）。
V0.1 继续保留，负责相机/环境/预览；V0.2 专门负责材质分类、规则预览及关联。
V0.2 已做 Python 3.12 语法、模拟 API 和真实扫描报告回归测试，但尚未在实机验证。

## 安装及首次运行

把 ZIP 内的文件解压到 `E:\work\keyshot\pcb-render\`。
原来的 `PCB_KeyShot_Auto_v0_1.py` 不用删除；两代脚本可并存。
确保 `material_rules.json` 和 V0.2 脚本在同一个文件夹，不要从 KeyShot 脚本目录的旧副本运行。

先将 BIP 手动另存为独立测试工程，并打开测试工程。
在 KeyShot 的“编写脚本 → 控制台”（不是 PowerShell）输入：

```python
import runpy; _ = runpy.run_path(r"E:\work\keyshot\pcb-render\PCB_KeyShot_Auto_v0_2.py", run_name="__main__")
```

第一次保持所有默认选项，点击 OK：只读分析。脚本将读取材质图、零件树、当前材质、状态、候选规则数量。
如果找不到弹窗，可以直接看 KeyShot 控制台的打印信息；如果失败，把完整报错发回来。
报告存到 `%USERPROFILE%\KeyShot_PCB_Auto\`：

- `PCB_V02_*_analysis.json`：材质图参数、场景、候选规则、节点状态和所有部件。
- `PCB_V02_*_part_material.csv`：按零件名称和当前材质统计，可用 Excel 打开。
- `PCB_V02_*_plan.json`：单次试验或已启用规则的精确替换预览。
- `PCB_V02_*_result.json`：人工确认后执行的结果和异常（仅实际执行才生成）。

优先分享 analysis.json 和界面截图。图参数可能因材质类型或版本不支持而读取失败，该失败会记录在报告中。

## 已从真实 PCB 报告验证的规律

总部件 2426，46 种当前材质名称；20 条互不重叠的候选规则匹配 2327 个部件，99 个未覆盖。这里的覆盖是**命名匹配**，不是已经确认的物理材质，更不表示应修改 2327 个部件。

- copper 1487 个：1067 个位于非元器件位号命名的对象；420 个位于元器件位号命名的对象。不能仅凭 copper 推断为裸铜。
- silk_t 658 个：Top。
- Board：core 1，solder_b 2；先核对具体层和外观。
- R2-R17：16 个常规电阻，mat_23 每件 2 个，共 32；mat_22、mat_18、default 各每件 1 个。mat_23 总计 50 个，不能全局用于同一类型。
- C1/C3-C24/C27/C28 中的实际常规电容组（规则明确排除 C2、C25、C26）：25 个，mat_24 每件 2 个，共 50；default 25 个。
- mat_26 #1（U3、U4 共 2 个）和 mat_36 #1（LDO1 共 1 个）仅是疑似命名重复，必须通过实物/材质图和人工确认，不自动合并。
- 当前没有已建立的材质模板、标准目标材质。默认规则均禁用，目标留空。

## 试运行一条材质规则

1. 在独立测试工程内，检查某一小组源对象并确定其实际材质。
2. 为一个合适的参照对象应用、调整并命名所需标准材质（如 PCB_STD_METAL），确保该材质已存在于当前场景，且至少有一对象保留使用它。
3. 运行 V0.2，从候选规则下拉列表选中经过核实的规则，再从目标下拉列表选标准材质。不要因为名称相近就合并。
4. 第一次不勾选允许修改；检查 plan.json 的修改对象、源/目标及数量，以及跳过/报错。此步骤只读。
5. 重跑同样规则，确认已另存，勾选允许进入确认；第二次弹窗再次确认并输入 APPLY，才会对对象调用 setMaterial(target, link=True)。
6. 检查外观与材质共享是否符合预期，核对 result.json，最后由人手动保存。单次试运行不改写规则配置。

注意：阻止隐藏/锁定/已删除或状态无法读取的节点。任何规则冲突、缺少场景目标、链式替换、预览变化都会阻止执行。发生中途失败不保证自动回滚；关闭测试副本且不要保存，再打开测试工程。脚本不修改几何，不删除材料，不自动渲染和不自动保存。

## 长期维护（VS Code / Git）

`material_rules.json` 为 UTF-8 JSON。每条规则用 **完整零件名正则 + 当前材质的精确名称** 匹配，且限定在 scope_path 模型路径下。
`target_material` 必须是当前场景确实存在的精确名称。示例（仅说明格式，名称需要实机核实）：

```json
{
  "id": "c24",
  "label": "常规电容 mat_24（每件2）",
  "enabled": false,
  "part_regex": "C(?:1|[3-9]|1[0-9]|2[0-4]|2[78])",
  "source_material": "mat_24",
  "target_material": "",
  "observed_count": 50,
  "note": "待核实"
}
```

当单条规则在实机确认无误后，将 target_material 填为确实存在的标准材质名称，同时将 enabled 改为 true。重复选第一项默认规则选择和默认目标后，即可批量**预览**已启用规则；再次明确确认才执行。不要在未确认的情况下启用全部规则。

更换 PCB 或重新从 CAD 导入时，先运行 V0.1 扫描模型树；更新 scope_path，并检查原始材质命名是否变化。V0.2 匹配的是当前材质，不是 KeyShot 原始材质名称，已经替换的对象不再匹配旧源。mat_XX 可能随 CAD 导出而变化，不能跨板无条件套用。将来可以结合官方材质模板的原始材质规则，以及预先共享的标准 KMP 材质库减少人工校准。

在本项目目录执行（若此前尚未建立 Git 仓库）：

```powershell
cd E:\work\keyshot\pcb-render
git init
git add PCB_KeyShot_Auto_v0_1.py PCB_KeyShot_Auto_v0_2.py material_rules.json README.md tests .gitignore
git commit -m "feat: PCB material rule preview and linked assignment"
```

如已有 Git 仓库，先 git status，然后只提交本次有意修改的文件。不要将 BIP、原始 CAD、完整日志和渲染图片放入代码仓库。

普通 Python 3.12 环境可运行（无需 KeyShot）：

```powershell
python -m unittest discover -s tests -v
```

实机 API 参考： https://media.keyshot.com/scripting/doc/2025.3/lux.html

## 版本历史
- v0.1：场景扫描、环境、相机、预览风格、原生材质模板入口。
- v0.2.0：按实机报告构建候选规则、材质图诊断、独立规则 JSON、只读预览、双确认、精确场景目标的关联赋材质，以及执行前重校验与结果回读。
