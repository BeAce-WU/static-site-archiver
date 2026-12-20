# Third-party notices — StaticSiteArchiver v0.7.0

布局参考（仅参考公开界面结构与交互习惯，不复制品牌、图标、截图、源码）：

- Motrix — https://github.com/agalwood/Motrix
- AriaNg — https://github.com/mayswind/AriaNg
- 图吧工具箱 TubaWinUi3 — https://github.com/luolangaga/tubatools
- 7-Zip Add to Archive dialog — https://7-zip.opensource.jp/chm/fm/plugins/7-zip/add.htm

应用/项目图标与界面图形为本项目自绘或由本项目标准库脚本生成，不使用上述项目素材。`FolderPicker.exe` 为本项目自写 C# 源码，使用 Windows 自带 .NET Framework 编译器构建。

随便携运行时提供的新增 UI 依赖（未修改系统 Python/PATH/注册表）：

| 包 | 版本 | 许可（元数据） | 来源 | 文件大小 | SHA-256 |
|---|---|---|---|---|---|
| pywebview | 6.2.1 | BSD-3-Clause | PyPI | 525,463 B | 9d07275f53894ab4d5e2e0e996227193e7187dec276d9b624dcccbc029216b46 |
| pythonnet | 3.2.1 | MIT | PyPI | 222,572 B | dd5668b74b0c903d9a24e1ba86f728fc490f8e919d56b3c24bf06739b9ee2b7f |
| clr_loader | 0.3.1 | MIT | PyPI | 55,730 B | cbad189de20d202a7d621956b0fc38049e13c9bf7ca2923441eff725cd121aa1 |
| cffi | 2.1.1 | MIT | PyPI | 185,919 B | f53e442b08449d42821fa4a4fba000095af9f62742a500f978a9f557ec44339a |
| pycparser | 3.12 | BSD-3-Clause | PyPI | 62,600 B | a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e |
| bottle | 0.13.5 | MIT | PyPI | 104,846 B | 34b4b21ca35a387d7870a5d05550620eb4eedc19210b8746040f809358f7ffa8 |
| proxy_tools | 0.1.0 | MIT | PyPI | 2,978 B | ccb3751f529c047e2d8a58440d86b205303cf0fe8146f784d1cbcd94f0a28010 |

既有 CPython 与 requirements.lock 中已锁定的运行依赖仍按其原始许可提供。WebView2 Runtime 与 .NET Framework 为 Windows 系统组件，未随成品重分发。
