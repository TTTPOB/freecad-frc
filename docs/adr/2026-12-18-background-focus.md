# ADR 2026-12-18：Windows 后台同步执行期间抑制主窗口激活

状态：已被 [ADR 2026-12-18：各平台统一按主窗口状态抑制后台激活](2026-12-18-cross-platform-focus.md) 取代。

## 问题

[Issue #2](https://github.com/TTTPOB/freecad-frc/issues/2) 报告，代理运行 `frc` 时，FreeCAD 偶尔会打断其他应用中的输入。希望建模时仍能看到视图更新，脚本结束后也能照常操作窗口。

## 实验：哪些操作会激活主窗口？

在 Windows 上用 `CreateDesktop` 创建独立桌面，以临时用户目录、独立配置和专用回环端口启动 FreeCAD 1.1.3（Qt 6.8.3）。从 WSL 通过 [FreeCADMCP 固定版本](https://github.com/neka-nat/freecad-mcp/tree/987dfb4b929535db18e69bd5b714b905e94e9af4/addon/FreeCADMCP) 执行同步脚本。

这个桌面没有接收用户输入，`GetForegroundWindow()` 返回空。因此实验测量的是 **FreeCAD GUI 线程的活动窗口**。在同一线程创建一个独立的顶层 `QWidget` 作对照，用 `GetActiveWindow()` 的返回值与两个窗口的 `winId()` 比较。返回主窗口句柄表示 FreeCAD 请求激活并成功切回；返回对照窗口句柄表示活动窗口未变。

### 文档切换与普通建模

先打开 `Test` 和 `Other` 两个文档。基线测试在每项操作前用 `SetActiveWindow` 激活对照窗口，操作后立即读数。截图单独运行 `frc screenshot`，在下一次 RPC 中读数。

| 操作 | 基线：操作后的活动窗口 |
| --- | --- |
| 从 `Other` 切到 `Test`：`App.setActiveDocument("Test")` | FreeCAD 主窗口 |
| 调整视图：`Gui.activeDocument().activeView().fitAll()` | 对照窗口 |
| 添加对象：`d.addObject("Part::Box", "Box")` | 对照窗口 |
| 重算：`d.recompute()` | 对照窗口 |
| 模型树失焦时删除：`d.removeObject("Box")` | 对照窗口 |
| 新建文档：`App.newDocument("Third")` | FreeCAD 主窗口 |
| 关闭当前文档：`App.closeDocument("Third")` | FreeCAD 主窗口 |
| 截取当前 3D 视图：`frc screenshot` | 对照窗口 |

在插件和 `frc` 生成的脚本中未找到显式激活窗口的调用。FreeCAD 的 [MainWindow::setActiveWindow](https://github.com/FreeCAD/FreeCAD/blob/1.1.3/src/Gui/MainWindow.cpp#L1389-L1410) 在切换文档视图时会调用 `view->setFocus()` 并设置活动子窗口。实验中，触发主窗口激活的三项操作都改变了当前文档视图。

### 为什么删除对象有时也会触发？

[Tree.cpp](https://github.com/FreeCAD/FreeCAD/blob/1.1.3/src/Gui/Tree.cpp#L4577-L4583) 只在删除前模型树已有焦点时，才通过零延迟定时器调用 `setFocus()` 和 `activateWindow()`。交换切走和删除的顺序，就能复现两种结果：

1. **先切走，再删除。** 对模型树调用 `setFocus()`，当时 `hasFocus()` 返回假。激活对照窗口后，确认 `QApplication.focusWidget()` 为空，再删除方块。下一次 RPC 读数仍为对照窗口。
2. **先删除，再立即切走。** 确认模型树 `hasFocus()` 为真，删除方块，在同一脚本内立即激活对照窗口。此时读数为对照窗口；控制权交还 Qt 后，下一次 RPC 读数变为 FreeCAD 主窗口。

因此，模型树的延迟回调能解释第二种时序，却解释不了后台切换文档时的即时激活。

## 决定

在 [同步执行脚本](../../frc/snippets/exec.py.txt) 中检查运行 FreeCAD 的主机平台。Windows 主窗口处于后台时，在现有 `QWindow` 上临时设置 `Qt.WindowDoesNotAcceptFocus`。用 `ExitStack` 在退出时撤销本次设置的标志，保留窗口原有标志。这样可以继续更新视图，也不必在脚本结束后猜测用户想回到哪个应用。

## 验证

先在同一实例上开关该标志，每次操作前重新激活对照窗口。切换文档、新建和关闭文档、直接调用 `w.activateWindow()` 都得到相同对照结果：标志开启时对照窗口保持活动，关闭时切回主窗口。

接入 `frc` 后，只在脚本开始前激活一次对照窗口，连续执行以下操作。每步同时读取活动窗口、`App.ActiveDocument.Name` 和 `QMdiArea.activeSubWindow().windowTitle()`。

| 操作 | 活动文档 | 视图标题 | 活动窗口 |
| --- | --- | --- | --- |
| 切到 Test | Test | `Test : 1[*]` | 对照窗口 |
| 新建 Third | Third | `Third : 1[*]` | 对照窗口 |
| 关闭 Third | Test | `Test : 1[*]` | 对照窗口 |
| 切到 Other | Other | `Other : 1[*]` | 对照窗口 |

随后在 `Other` 中添加默认方块、重算、调整视图并截图。体积约为 1,000 mm³，截图写出成功，活动窗口仍是对照窗口。

最后用 `QTimer.singleShot(0, ...)` 在脚本退出后读取窗口标志。正常返回和主动抛出 `ValueError` 后，标志都恢复到原值；异常后的回调调用 `activateWindow()`，主窗口重新获得激活。[回归测试](../../tests/test_rpc.py) 另行检查了前台窗口和原本已设置该标志的窗口，确保脚本不会改变它们的焦点策略。

## 代价

后台同步脚本执行期间，手动激活主窗口可能需要等到脚本结束。保护随脚本退出而解除，不常驻拦截异步作业或模型树的延迟回调。
