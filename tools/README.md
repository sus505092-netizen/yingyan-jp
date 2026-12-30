# 五页版 Windows 安装包

在 Windows x64 的仓库根目录运行以下 PowerShell 命令。默认读取本机映研 JP 的 Python 3.12、Electron、Node、FFmpeg、Playwright、DTK 和干净预置商品，使用 electron-builder 缓存中的 NSIS 3。

### 离线识别依赖

先将以下公开构建依赖置于仓库根目录下的 .p1-local/product-304/。该目录不进入 Git。构建脚本 [product_model.py](product_model.py) 对照固定 SHA-256 校验每项输入，校验失败即停止。应用运行时无需下载模型。

| 来源 | 本机文件名 |
| --- | --- |
| [CLIP ONNX 图像编码器](https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/onnx/vision_model_quantized.onnx) | vision_model_quantized.onnx |
| [CLIP ONNX 文本编码器](https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/onnx/text_model_quantized.onnx) | text_model_quantized.onnx |
| [分词文件](https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/tokenizer.json) | tokenizer.json |
| [OpenAI CLIP 授权文本](https://raw.githubusercontent.com/openai/CLIP/main/LICENSE) | CLIP-LICENSE |
| [NumPy 1.26.4](https://pypi.org/project/numpy/1.26.4/#files) 的 cp312-cp312-win_amd64.whl | numpy.whl |
| [ONNX Runtime 1.21.0](https://pypi.org/project/onnxruntime/1.21.0/#files) 的 cp312-cp312-win_amd64.whl | onnxruntime.whl |

文本编码器只在构建时为公开的商品类目短语生成特征向量。打包图像编码器、特征向量、CPU 运行库及授权文本，不打包开发机的商品图库。开发时可单独用 product_model.py 构建到新的临时目录，用解包版验证离线推理。本地图库以一级文件夹名表示品类，默认读取 D:\产品图，可设置 JP_PRODUCT_LIBRARY 指向其他目录。

### 离线语音依赖

将下列文件放入 .p1-local/voice-305/，保留原始字节。[voice_model.py](voice_model.py) 校验每个文件的 SHA-256，从压缩包中只取指定的两个可执行文件和四个 DLL。模型、程序及许可文本打包到 resources/app/voice。音频、测试稿、缓存和日志都不能作为构建输入。

| 来源 | 本机文件名 |
| --- | --- |
| [whisper.cpp v1.8.2 Windows x64](https://github.com/ggml-org/whisper.cpp/releases/download/v1.8.2/whisper-bin-x64.zip) | whisper.zip |
| [Whisper small 多语言量化权重](https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-small-q5_1.bin) | ggml-small-q5_1.bin |
| [Silero VAD 6.2.0](https://huggingface.co/ggml-org/whisper-vad/resolve/9ffd54a1e1ee413ddf265af9913beaf518d1639b/ggml-silero-v6.2.0.bin) | vad.bin |
| [Whisper 许可](https://raw.githubusercontent.com/openai/whisper/main/LICENSE) | whisper-LICENSE |
| [whisper.cpp 许可](https://raw.githubusercontent.com/ggml-org/whisper.cpp/v1.8.2/LICENSE) | whisper.cpp-LICENSE |
| [Silero VAD 许可](https://raw.githubusercontent.com/snakers4/silero-vad/master/LICENSE) | silero-vad-LICENSE |

### 桌面交付

交付机已有标准安装时，每次制作或更新完成后使用 PowerShell 7 执行以下命令。它会构建、校验、在隔离目录启动后端测试，然后替换已安装的程序和桌面文件。

~~~powershell
./tools/update-desktop.ps1
~~~

已完成打包和验收时，用 `-VerifiedBuild` 指定本次 `.p1-local/classic-版本号-随机串` 目录，复用原包。脚本核对当前源码、构建记录、安装包和全部解包文件。测试命令为 `& $py -B -X utf8 tests/desktop_update.py`，运行时需要能找到 `pwsh.exe`。

将 `$env:JP_TEST_INSTALLER` 设为已验证安装包的完整路径，可额外测试连续两次使用固定桌面名称的情形。测试只操作临时副本。

桌面固定保留「Codex工作台（启动）」和「Codex工作台（安装包）」。同步更新开始菜单和当前用户的卸载版本。仅归档与本次安装包摘要一致的同版本旧命名文件。工作台仍在使用、检测到便携版、安装位置不符、降级或同名文件冲突时停止替换，正常退出或解决冲突后重试。

旧程序、原快捷方式和安装登记记录保存在 `%LOCALAPPDATA%\YingyanJP3\UpgradeBackups\desktop-*`。切换过程中发生错误会尝试恢复。保留备份以便回退，用户资料目录 `Profile` 独立于程序，不参与替换。

### 仅构建与复核

测试环境可使用下列命令单独构建，不更新桌面。

~~~powershell
& "$env:LOCALAPPDATA\Programs\YingyanJP3\resources\app\runtime\python.exe" -B -X utf8 tools/package.py
~~~

可用 --base 指定含 YingyanJP.exe 的干净 3.0.2 发布目录，用 --nsis 指定 makensis.exe。不要将用户资料目录作为输入。构建期间请保持 classic 目录不变。

每次构建使用独立的 .p1-local/classic-3.0.5-* 目录。仅选用带 verified.json 的目录下的 release/Codex工作台.exe。校验记录包括安装包摘要、字节数、文件数及逐项源码摘要。审核发布前应核对摘要及来源，勿上传整个构建目录。

- 只打包 package.py 的 SOURCES 清单中的仓库文件，运行依赖和预置数据必须通过固定摘要检查。新增源文件需同步清单。
- 先检查七类预置商品、空业务表、扩展配对占位符及脚本语法，再由 NSIS 按明细构建。依赖升级时需重新审核来源和清单。
- 在新目录中静默解包，不创建桌面快捷方式或卸载注册表项。逐个核对文件内容，随后在一次性资料目录和随机本地端口验证后端模块、应用资源与初始商品。
- 此测试不启动完整 Electron 窗口，不连线上账号，不做浏览器上传、模型切换、计费生成或安装升级验收。
