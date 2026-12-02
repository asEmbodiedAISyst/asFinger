# asFinger Fusion add-in {version}

[中文说明在下面](#中文)

This folder holds the asFinger add-in for Autodesk Fusion (Windows or macOS). It builds a config as a parametric design and updates that design in place. You do not install Python packages into Fusion.

## Install

1. Put this folder `asfinger-fusion` where it can stay, for example in your Documents folder. Fusion keeps the path of the add-in, so do not move the folder afterwards.
2. If the earlier iPush add-in is in the list of Fusion, stop it and clear its "Run on Startup" box. The two add-ins use the same port.
3. In Fusion, open Utilities > Add-Ins > Scripts and Add-Ins, click `+` and select the folder `hardware/cad/fusion/asFingerAddIn` inside this folder.
4. Select asFingerAddIn in the list and run it. The add-in then starts each time Fusion starts.

The button "asFinger" in the Add-Ins panel (Utilities) and in the Create panel (Solid) opens the palette. The first config is `hardware/configs/iphone17pro_default.json`.

To update to a new version, stop the add-in, replace this folder with the folder of the new zip, and run the add-in again.

## Use

- Change the parameters in the palette and click Apply. "Change config…" loads another config, for example one that you exported from the web editor (button "Config JSON"). Put such a file into `hardware/configs/` of this folder so that the add-in finds the meshes in `hardware/assets/`.
- To send a config from the command line, run in this folder `python -m asfinger send hardware/configs/iphone17pro_default.json --set rod_L=150` with `src` on the Python path (macOS: `PYTHONPATH=src python3 -m asfinger send ...`; Windows: `set PYTHONPATH=src` first). Python 3.11 or later; `send` needs no other packages.
- The script `hardware/cad/fusion/asFingerFromJSON` builds a `resolved.json` into a new document. Add it in Scripts and Add-Ins in the same way.

Guide: https://asembodiedaisyst.github.io/asFinger/docs/user/fusion/

---

## 中文

这个目录是 asFinger 的 Autodesk Fusion 插件（Windows 或 macOS）。它把一份配置生成为参数化设计，之后改参数时在原设计上直接更新。不用往 Fusion 里装任何 Python 包。

### 安装

1. 把整个 `asfinger-fusion` 目录放到一个长期不动的地方，比如“文稿”目录。Fusion 记的是插件的路径，放好以后不要再挪。
2. 如果 Fusion 的列表里还有旧的 iPush 插件，先把它停掉，并取消它的“启动时运行”。两个插件用的是同一个端口。
3. 在 Fusion 里打开 实用程序 > 附加模块 > 脚本和附加模块，点 `+`，选这个目录里的 `hardware/cad/fusion/asFingerAddIn`。
4. 在列表里选中 asFingerAddIn 并运行。以后每次启动 Fusion，插件都会自动启动。

“附加模块”面板（实用程序）和“创建”面板（实体）里的“asFinger”按钮打开插件面板。第一次打开的是 `hardware/configs/iphone17pro_default.json`。

升级到新版本时，先停掉插件，用新 zip 里的目录替换这个目录，再运行插件。

### 使用

- 在面板里改参数，点“应用”。“换配置…”可以载入别的配置，比如网页编辑器导出的配置（“配置 JSON”按钮）。这种文件请放进本目录的 `hardware/configs/`，插件才能在 `hardware/assets/` 里找到网格。
- 想从命令行发配置，就在本目录里把 `src` 加到 Python 路径上，运行 `python -m asfinger send hardware/configs/iphone17pro_default.json --set rod_L=150`（macOS：`PYTHONPATH=src python3 -m asfinger send ...`；Windows：先 `set PYTHONPATH=src`）。需要 Python 3.11 或更新的版本，`send` 不需要别的包。
- 脚本 `hardware/cad/fusion/asFingerFromJSON` 把一份 `resolved.json` 生成到新文档里，在“脚本和附加模块”里用同样的办法添加。

使用说明：https://asembodiedaisyst.github.io/asFinger/zh/docs/user/fusion/
