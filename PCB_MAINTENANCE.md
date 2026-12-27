# PCB 自动化渲染工具｜维护与升级说明

文档日期：2026-12-27。当前文件尚未审计，本文的目录迁移与配置 schema 均为目标设计，不表示已在当前仓库实现。

## 1. Git 是代码和配置的唯一维护源

建议 GitHub/GitLab 私有仓库 `pcb-render`。上传代码、JSON、测试、文档和经过授权的标准材质资源；原始 BIP、STEP、完整扫描报告、订单/BOM/公司设计资料放在受控的本地或公司存储中。Git 历史也会保存曾经提交的内容，后续删除文件不能消除已公开的历史。

### 首次创建并上传（Windows PowerShell）

先在网站创建空白私有仓库，不初始化 README、.gitignore 或 license。再在本地执行：

```powershell
cd E:\work\keyshot\pcb-render
git --version
git status
```

若尚未初始化且目录不处在其他 Git 仓库中：

```powershell
git init
git branch -M main
```

如果提示提交者身份未配置，可使用自己的姓名/邮箱（按公司规范或 GitHub 隐私邮箱）：

```powershell
git config user.name "你的名字"
git config user.email "你的邮箱"
```

检查现有 .gitignore，只追加所需规则，不覆盖已有配置。建议：

```gitignore
__pycache__/
*.pyc
.venv/
.vscode/
.idea/
.env
.env.*
*.bip
*.ksp
*.step
*.stp
*.zip
reports/
output/
renders/
PCB_*_before.json
PCB_*_analysis.json
PCB_*_preview.json
PCB_*_result.json
PCB_*_part_material.csv
```

不要忽略所有 *.json，因为规则配置需要入库。还应检查其他项目专用数据、密钥和已经被跟踪的文件；.gitignore 不对已跟踪文件自动生效。若已有 Git 仓库，先检查仓库根路径和历史：

```powershell
git rev-parse --show-toplevel
git remote -v
git status --short --untracked-files=all
```

确认文件范围无误并将本文、PCB_USAGE.md 和 CHANGELOG.md 放入根目录后：

```powershell
git add -A
git diff --cached --name-status
git diff --cached --stat
git diff --cached
```

核实没有模型、凭据或不应上传的内容；如果发现误暂存，先取消该文件暂存（有既有提交时可用 git restore --staged 文件名；未有首个提交时可用 git rm --cached 文件名），再修正忽略规则。不要删除源文件。

```powershell
git commit -m "chore: import KeyShot PCB automation baseline"
git remote -v
```

只有不存在 origin 时执行（将示例 URL 换成新建仓库的真实 HTTPS 地址）：

```powershell
git remote add origin https://github.com/你的用户名/pcb-render.git
git push -u origin main
```

若已有 origin，检查是否正确，不随意覆盖；若真实分支不是 main，使用实际分支。推送遇到远程已有提交或冲突，不要强推。GitHub HTTPS 登录按 Git Credential Manager/浏览器授权提示完成，不把 token 或密码粘贴到聊天、脚本和仓库中。

### 如何让 ChatGPT 读取仓库

告诉助手实际仓库 URL、主分支以及想操作的项目。私有 GitHub/GitLab 需要连接对应应用，在授权范围内选定仓库；具体访问权限取决于你的账号和连接状态。连接成功后再请求读取、创建分支、提交或 PR（需相应权限）。公开仓库也需当前环境具备可访问的网络/工具。Gitee 或自建仓库若无法连接，则用授权的可下载源代码文件/ZIP作为备选。不要以公开机密仓库作为解决访问问题的方式。

推荐每次给助手的任务格式：

> 仓库：实际 URL；分支：main；项目：XXX；KeyShot：2025。请先读取最新 README、PCB_USAGE.md、PCB_MAINTENANCE.md、CHANGELOG.md 和相关脚本/配置，记录当前提交号。先分析问题和依赖，再从 main 建工作分支修改，补测试和更新文档；不要直接改 main，不要删除历史脚本，不要覆盖人工材质和原始 BIP。返回修改清单、测试与实机验证步骤。

### 日常更新

本地开始工作前：

```powershell
cd E:\work\keyshot\pcb-render
git status
git switch main
git pull --ff-only origin main
```

有未提交工作应先保存/提交到合适分支，不直接拉取覆盖。若远程更新被合并但本地 main 有独立提交，先解决分歧。

创建自己的改动分支（示例）：

```powershell
git switch -c feature/render-presets
# 修改配置、脚本或文档，并做测试
git status
git diff
git add <实际修改文件>
git diff --cached
git commit -m "feat: add PCB render presets"
git push -u origin feature/render-presets
```

然后在 GitHub/GitLab 创建 PR/MR，核对改动、测试后合并主分支。<实际修改文件> 是占位符，不要原样执行。例如：`git add PCB_USAGE.md PCB_MAINTENANCE.md CHANGELOG.md`。合并后本地切回 main 并 fast-forward 更新。

更换电脑：`git clone 实际仓库URL`。克隆只恢复代码与版本化资源，不恢复被忽略的本地工程与报告。

## 2. 当前文件保留与整理原则

| 文件/目录 | 处理 |
|---|---|
| `__pycache__/`、`*.pyc` | 可删除并忽略；运行脚本会自动生成 |
| `tests/` | 保留，迭代时增加回归测试 |
| `.gitignore` | 保留，按需补充 |
| `material_rules.json` | 保留；实际 schema/调用方待读取核对 |
| `material_style_profile.json` | 保留；实际 schema/调用方待读取核对 |
| `visual_rules.json` | 保留；实际 schema/调用方待读取核对 |
| V0.1/V0.2 | 保留；审计和扫描是基础，其他版本也可能调用 |
| V0.3～V0.4.3 | 先全部保留；审计 import、runpy、配置路径和依赖后再归档 |
| 原有 README*.md | 保留，后续对照真实实现合并 |
| BIP/KSP/STEP/扫描报告/渲染图 | 一般不提交；本地备份并实施保密 |
| 经许可、已验证的 KMP 标准库 | 与项目文件分开管理；若文件很大考虑合适的存储与版本方案 |

不要仅凭版本号删除旧脚本。V0.4.3 不一定包含 V0.1～V0.4.2 全部功能。首次提交先冻结现状；完成依赖核对、迁移、测试和实机回归后，才将不用的脚本 git mv 到 archive 或删除（Git 历史保留）。移动时同步修正相对路径及README。

## 3. 目标目录（V0.5 规划，不能现阶段直接移动）

```text
pcb-render/
  PCB_KeyShot_Auto.py        # 统一 KeyShot 入口（待开发）
  config/
    material_rules.json     # 通用识别规则
    material_style_profile.json  # 标准材质参数
    visual_rules.json       # 视觉规则
    render_presets.json     # 摄影预设（待开发）
  projects/
    MS1030/
      overrides.json        # 本板规则（待从真实资料沉淀）
      notes.md              # 实物、人工核对记录（无敏感设计）
  tests/
  docs/
  archive/                  # 仅经验证后迁移旧版本
  README.md
  PCB_USAGE.md
  PCB_MAINTENANCE.md
  CHANGELOG.md
  .gitignore
```

配置分三层：通用识别、材质参数、项目覆盖。项目特例优先于通用规则，但明确标记冲突或人为锁定时应停下，不覆盖人工修改。未知材质默认保持原样。

## 4. 每次新材质规则怎么维护

1. 在测试 BIP 中选中具体几何体，确认位号、层级路径、当前材质类型、尺寸、颜色、共享关系及实物部位。
2. 判定适用范围：例如 `mat_51` 不是通用 LED 名称；它仅在某个导入工程中具有意义。优先以语义名称、器件封装、父节点和几何特征组合识别。
3. 标准外观参数只维护一次；如需项目特殊色，写入本板覆写。实际 JSON 字段必须依据当前代码，不能直接复制假设 schema。
4. 首次规则默认禁用或只读预览；核对命中数量、重叠规则、原材质、目标材质、共享关系。
5. 只允许对确认目标应用。验证写入后材质、其他对象未变化、再次执行跳过已完成且不改陌生人工材质。
6. 保存最终手工值并记录可复用材料。素材许可、真实表面工艺、颜色空间需要确认。

推荐记录模板：

| 项目 | 填写 |
|---|---|
| 适用范围 | 通用/特定项目 |
| 位号、封装、部件语义 | |
| 原材质名及完整几何路径 | |
| 几何特征与唯一匹配条件 | |
| 目标材质 ID、类型、RGB/RGBA、粗糙度、IOR | |
| 是否共享、预期影响对象数 | |
| 实物/截图证据 | |
| 预检/实机验证结果 | |
| 对应提交号 | |

## 5. 回归测试与发布

- 查看 tests/ 内容和运行说明，若是标准 unittest，可尝试在装有 Python 的 PowerShell 执行 `python -m unittest discover -s tests -v`；若依赖 pytest 或 KeyShot 专用模块，按实际测试说明运行。
- 普通 Python 可做 JSON、规则、语法和模拟接口测试，但不能代替 KeyShot 内部 lux API 实机验证。
- 覆盖：空场景、唯一匹配、未知对象、重复命名、规则重叠、尺寸偏差、材质重复关联、已修改对象断点续跑、颜色空间和材质类型不支持、原始 BIP 保护、异常后的日志。
- KeyShot 2025 测试：在独立测试 BIP 只读预览 → 对少量目标执行 → 读回材质 → 检查其他对象 → 重跑验证跳过 → 对正反面检查 → 保存并重新打开复核。
- 发布前记录软件版本、Git 提交号、实际测试项目、成功/未测/失败、已知限制；不要把模拟测试标为实机通过。
- 形成备份与回滚：已确认稳定的提交建立标签。未发布变更可弃用分支；对已合并的错误提交优先使用 git revert 并评审，不改写共享历史。若需运行旧代码，可通过 git switch --detach 已确认的标签查看；正常开发仍在分支上。
- 脚本 Git 回滚不恢复已经修改的 BIP；BIP 仍需单独备份。

例如，只有真实 V0.5 发布完成后才创建：

```powershell
git tag -a v0.5.0 -m "PCB automation v0.5.0"
git push origin v0.5.0
```

## 6. 后续任务优先级

| 优先级 | 任务 | 验收标准 |
|---|---|---|
| P0 | Git 仓库和依赖审计 | 代码/规则/测试/文档完整，确认每个入口和相对路径 |
| P0 | 捕获当前最终材质基线 | 实际 BIP 参数与人工修正可追溯，不把试验建议当作实测 |
| P1 | 统一入口、通用识别、独立项目覆写 | 只读默认，明确修改范围、断点续跑，保护手工调整 |
| P1 | 标准材质库与未识别报告 | 正反面板层、焊盘、引脚、器件等已确认规则可复用 |
| P2 | 产品摄影预设 | 白底/深色场景、光照、相机及输出参数，实机复核 |
| P2 | 第二块不同 PCB 验证 | 不依赖上一块 mat_XX；未知保留；对比自动化覆盖率与人工耗时 |
| P3 | 清理历史文件和发布 | 通过回归、README 统一、版本标签、更新记录完整 |

每次修改 CHANGELOG.md，并同步更新使用文档中受影响的步骤。V0.5 待真正实现及验证后再标成正式发布。
