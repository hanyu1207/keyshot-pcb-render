# KeyShot PCB Auto V0.5 维护说明

## 1. 目录职责

| 文件 | 维护内容 |
|---|---|
| PCB_KeyShot_Auto.py | 唯一 KeyShot 入口 |
| pcb_auto/scene.py, audit.py | 场景扫描、原始参数导出、候选分类 |
| pcb_auto/assignments.py | 新项目精确关联、指纹对比、预览/复查 |
| pcb_auto/appearance.py, visual.py, details.py, project_ops.py | 保留旧项目粗糙度、几何、LCD/USB 与透明 LED 试用逻辑 |
| pcb_auto/controller.py | 菜单、独立 BIP 确认、执行报告 |
| config/classification.json | 通用位号候选定义（仅分类） |
| config/material_catalog.json | 人工建议材质表（不执行） |
| config/render_presets.json | 摄影试用 HDRI/照明候选及人工参数参考 |
| projects/MS1030/ | 特定原板路径、历史现有材质、LCD/USB 选择器与 66 项细节目标 |
| projects/其他项目/ | 自己的项目元数据、审核后的配置 |
| archive/v0.4.x/ | 原有 9 个脚本、配置、说明及原测试；完整保留而非删除 |
| tools/calibrate.py | 普通 Python 离线创建项目、生成默认禁用的规则草稿 |
| tests/ | 新模块模拟回归 |

**不要修改 archive 中的历史实现作为新功能。** 新功能只改活动模块、当前配置及相关 tests。档案保留了原相对路径关系；用于追溯和测试，不推荐运行历史界面。原来的根目录脚本、JSON、两个分版本 README 已归档；MS1030 配置复制为活动项目规则（后续只维护活动配置），手工最终参数已记录在 material_baseline.json。

## 2. 新项目校准：优先使用离线辅助工具

以下在 PowerShell 中运行（不是 KeyShot 控制台），需要安装普通 Python。不安装额外依赖。

```powershell
cd E:\work\keyshot\pcb-render
$report = "C:\Users\你的用户名\KeyShot_PCB_Auto\PCB_V050_实际时间_audit.json"
python tools/calibrate.py $report scopes
```

将路径替换成真实报告，查看候选模型路径序号。例：第 1 个对应新项目模型：

```powershell
python tools/calibrate.py $report new-project MyBoard --scope 1 --original "E:\work\keyshot\MyBoard\Original.bip" --label "新 PCB"
```

生成 `projects/MyBoard/project.json` 和空的 `assignments.json`。注意原始 BIP 路径必须真实且与测试 BIP 不同。scope 取报告中实际路径（精确三级或人工填写更深的范围）；不要照抄 MS1030。也可手工复制 projects/TEMPLATE，但要改目录名、project.json 的 id、scope_path 和 original_bip。

### 2.1 标准材质基准

选择本板正确外观的对象或经确认的材质包，确保目标已在场景中使用。扫描取得完整材质名及指纹。没有基准时先在 KeyShot 中建立/导入材质，单独使用在测试对象上；V0.5 不自动合成新材质图或导入 KMP。每种物理部位尽可能单独命名，不将所有深色塑料强行共用。

### 2.2 精确目标草稿

先在报告中确认一个或多个相同源材质的目标对象（用 node_id 查找，程序真正匹配的是精确路径+几何而非 node_id）。例如报告中实际节点 ID 为 7172、7177，目标为当前场景内已存在的某材质。命令仅为格式示例，必须换成真实 ID 和已核对的目标材质：

```powershell
python tools/calibrate.py $report draft MyBoard board_body --nodes 7172 7177 --target "PCB_SolderMask_Green"
```

产生 `projects/MyBoard/board_body.draft.json`。默认 `enabled: false`，**不会自动合并进 assignments.json**。打开草稿，核对路径、尺寸、中心、源/目标指纹及真实用途，将确认的对象复制到 assignments.json 的 rules 数组，最后把对应规则 enabled 改成 true。不得复制其他项目的编号或指纹。

字段说明：

```json
{
  "schema_version": 1,
  "rules": [
    {
      "id": "board_body",
      "enabled": false,
      "source_material": "审核报告中的实际源材质",
      "target_material": "场景中已使用的正确材质",
      "source_fingerprint": "从审计报告复制的64字符SHA256",
      "target_fingerprint": "从审计报告复制的64字符SHA256",
      "selectors": [
        {"tree_path": ["lux_root", "Default", "MyBoard", "Board"],
         "size": [1, 1, 0.1], "center": [0, 0, 0]}
      ]
    }
  ]
}
```

示例几何与指纹仅占位，无实际适配。草稿工具自动写入实际字段，并拒绝不唯一的几何、缺失指纹和隐藏对象。未启用规则不会应用。参数指纹只覆盖可读取的节点参数清单，不能代表材质图拓扑完全一致，也不能判定物理材料；真实外观和共享关系须人工确认。单位为 KeyShot world 坐标；缩放、重新导入、旋转或层级变化后重新扫描校准，不应直接增大容差。已关联材质若被手工精调，其指纹可能变化，预检停止后应重新审核，不盲目把新指纹覆盖进旧规则。

## 3. 通用与项目配置怎么分

- family 候选只由器件位号识别，修改 classification.json 不会触发着色。
- 通用材质推荐值放 material_catalog.json。实际确认的 KeyShot API 色值、图类型、参数、物理用途可通过 audit.json、KMP及人工核对维护；不要把 0-255 RGB 当成 API 归一化值。
- 旧板的 mat_18、mat_51、几何 ID 和坐标仅在 projects/MS1030 配置使用。不要用于新 PCB。
- 保存原始 BIP、最终材质 BIP、摄影 BIP；Git 回滚的是代码，不会恢复已经修改的 BIP。

## 4. Git 日常更新

仓库：https://github.com/hanyu1207/keyshot-pcb-render （用户已公开；公司设计和原始报告仍请谨慎管理）。

```powershell
git status
git switch main
git pull --ff-only origin main
git switch -c feature/next-pcb
# 修改配置、脚本、测试；核对变更
git diff
python -m unittest discover -s tests -v
python -m unittest discover -s archive/v0.4.x/tests -v
git add -A
git diff --cached --name-status
git commit -m "feat: improve PCB automation rules"
git push -u origin feature/next-pcb
```

在 GitHub 创建 PR，经实机验证后合并到 main。合并后切回 main，并用 git pull --ff-only 更新。不要强推。对于已合并的错误优先 git revert；本地未合并实验可保留工作分支。V0.5 实机通过之前不要标记稳定发布标签。

.gitignore 忽略 BIP、STEP、报告、临时缓存、KMP 等。经授权且确需共享的标准材质包可另定存储方案；不要把未审核的项目设计和报告放入公开仓库。不要上传带 .git/ 的 ZIP（可能包含历史或本地身份信息）；以后用 git archive 导出跟踪文件即可。

## 5. 发布前测试

- 普通 Python：运行项目新测试和历史测试。
- KeyShot 2025：打开另存副本，运行默认只读确认对象/参数；再对少量已确认的目标预览、应用、读回、重跑验证幂等；检查其他节点及正反面；确认脚本不自动保存。
- 旧板试用模块：仅在原始/半完成测试副本上分别验证粗糙度、LCD/USB、细节；LED 的材质图转换尤其要实际验证。历史专用规则以源名、几何、基准外观为保护，不能证明所有同名材质未被人工调整；最终手工工程默认只读。
- 摄影场景：相机标准视角取决于模型方向；现有试用操作可能改变活动环境和照明，需在独立摄影副本验证。
- 下一块不同 PCB：检验新项目配置，记录实际自动化覆盖率与人工耗时；不宣称通用全自动。
- 每次改动同步 CHANGELOG.md，区分模拟通过、实机通过、待测和失败。实际渲染参数从最终 BIP 捕获之后才进入正式标准库。


## 6. 实机材质基线的更新（V0.5.0）

2026-12-27 已采集 MS1030 最终手调工程的 28 种材质。运行时脚本仍为 V0.5.0，本次为数据、文档及离线维护工具更新，不会自动套用新参数。

PowerShell 中执行（先确认最新两份报告是同一批次）：

```powershell
$folder = "$env:USERPROFILE\KeyShot_PCB_Auto"
$report = Get-ChildItem $folder -Filter "PCB_V050_*_audit.json" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$csv = $report.FullName -replace '_audit.json$', '_part_material.csv'
python tools/capture_material_baseline.py $report.FullName --csv $csv --out "$folder\material_baseline_candidate.json"
```

如候选文件已存在，换新文件名；工具拒绝覆盖。该工具核对 JSON 与 CSV 的逐分组计数和可读取的材质指纹，排除几何异常/阻塞；输出仅供参考。审核真实用途、颜色与粗糙度后，才人工更新项目内 material_baseline.json 及 MS1030_FINAL_MATERIALS.md。此 JSON 没有运行时写入入口。避免将原始报告、真实路径、节点 ID、坐标或素材文件提交到公开 Git；基线中的材质名和器件位号也先检查权限。参照基线只导出确有复用需求的 KMP 到本机，不必反复扫描已认可且没有变化的 BIP。
