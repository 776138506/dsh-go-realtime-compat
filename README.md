# DSH Go Realtime Compatibility Layer

把实时全双工音频、摄像头／屏幕视频、摄像头预览与前后镜头切换、返回会话后的可拖动悬浮球，以独立源码扩展层应用到 DSH Go。

这不是 DSH Go 的内置插件，也不会修改已经安装的官方 APK。它在单独的 Git 工作树中应用／移除，适合构建与官方 App 并存的测试包。

## 边界

- Flutter UI、Dart 客户端、Android 原生采集和 Host 桥都需要编译进应用，因此不能作为安装后热插拔的普通插件。
- 移除本扩展不会触碰官方已安装应用；在源码树中执行 `remove` 可恢复扩展前的官方行为。
- 上游更新通过 Git 三向合并处理。接口冲突必须人工审查，不能保证所有未来版本无需适配。
- 长期目标是上游通用接口 `ccch1mneyyy/dsh-Go#3869` 与 `#4002`；接口落地后应删除对应兼容代码。

## 基线

`manifest.json` 固定了上游仓库、App 版本、74 个扩展文件、基线内容哈希和补丁哈希。当前基线的 App 版本为 `1.9.2+1`，扩展层将测试 App 标识为 `1.9.3`。

## 应用、检查与移除

```bash
# 先准备官方 DSH Go 的 Git 工作树。
python scripts/compat.py status --target /path/to/dsh-Go
python scripts/compat.py apply --target /path/to/dsh-Go

# 按官方项目说明构建。需要并存测试包时使用项目已有的 side-build 机制。
# 移除扩展：
python scripts/compat.py remove --target /path/to/dsh-Go
```

`status` 的含义：

- `applied`：补丁已完整应用；
- `not-applied`：官方树可以直接接受补丁；
- `manual-review`：上游或本地改动需要三向合并，不能静默覆盖。

建议在独立 worktree 中应用扩展，让另一个工作树始终保持官方版本。这样移除扩展或上游更新失败时，不影响日常使用。

## 上游更新

1. 在扩展工作树中记录当前测试和构建状态。
2. 新建或更新官方工作树，不直接覆盖正在使用的版本。
3. 执行 `apply`；出现冲突时完成人工审查，不强制套用。
4. 运行实时客户端、Host 桥、通话页和 Android 真机测试。
5. 更新扩展版本及 `CHANGELOG.md` 后，再替换自己的测试包。

## 重新生成补丁

扩展文件由 `manifest.json` 明确列出。新增文件时必须同步加入清单。

```bash
python scripts/extract.py \
  --base /path/to/official-baseline \
  --modified /path/to/realtime-dsh-Go
```

生成器会在临时 Git 仓库中验证：

- 应用补丁后，74 个文件与扩展源码逐字节一致；
- 反向移除后，与官方基线逐字节一致；
- 源文件使用 LF，补丁哈希与清单一致。

## 验证范围

当前扩展包含 Flutter、Dart client、Host bridge、插件 SDK 和 Android 原生视频实现及测试。单元测试通过不等于每次官方更新都已通过真机验收；摄像头、前后切换、投屏、最小化、后台与挂断仍需在目标设备复测。

## 许可证

扩展包含 DSH Go 源码的修改，采用 GNU Affero General Public License v3。见 `LICENSE`。
