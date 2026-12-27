# 从 32afcbe 基线升级至 V0.5.0 预览版

推荐在已有本地 Git 仓库中使用独立提供的 `keyshot-pcb-v0.5.0.patch`。不要直接将 ZIP 覆盖旧目录，避免旧根目录脚本残留。

1. 将补丁下载保存到 `E:\work\keyshot\keyshot-pcb-v0.5.0.patch`。
2. PowerShell 执行：

```powershell
cd E:\work\keyshot\pcb-render
git status
git rev-parse --short HEAD
```

确认工作区干净且 HEAD 为 32afcbe。如果远程后续已修改代码，先核对差异，不盲目覆盖。

```powershell
git switch -c feature/v0.5-organize
git apply --check --index ..\keyshot-pcb-v0.5.0.patch
git apply --index ..\keyshot-pcb-v0.5.0.patch
git status
git diff --cached --stat
```

如果 check 报错，停止在 check 步骤并反馈报错，不执行后续 apply。正常则运行新测试：

```powershell
python -m unittest discover -s tests -v
python -m unittest discover -s archive/v0.4.x/tests -v
```

测试通过后先在 KeyShot 打开当前完成材质的 BIP，**只读扫描**。

```python
import runpy; _ = runpy.run_path(r"E:\work\keyshot\pcb-render\PCB_KeyShot_Auto.py", run_name="__main__", init_globals={"PCB_MODE":"audit"})
```

确认脚本扫描通过后在 PowerShell 提交开发分支：

```powershell
git commit -m "feat: organize PCB automation v0.5 preview"
git push -u origin feature/v0.5-organize
```

实机回归后再创建 PR 合并 main。本次补丁不修改 BIP，也不删除 Git 历史。新增文件不包含 .git、pycache、BIP 或实际审计数据。

如不使用现有 Git 仓库，可将完整源码 ZIP 解压到一个全新目录，并从那里运行入口脚本；不要覆盖原仓库，不便于保留版本历史。
