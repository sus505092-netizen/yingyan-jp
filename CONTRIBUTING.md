# 测试与发布

## 验证

在 Windows PowerShell 进入仓库根目录，使用已安装的 Windows 五页版运行环境。不要在当前使用的用户目录中启动第二个后端。

~~~powershell
$app = "$env:LOCALAPPDATA\Programs\YingyanJP3\resources\app"
$py = "$app\runtime\python.exe"
$env:Path = "$app\runtime;$env:Path"
& $py -B -X utf8 tests/product_match.py
& $py -B -X utf8 tests/product_intake.py
& $py -B -X utf8 tests/product_form.py
& $py -B -X utf8 tests/director_unit.py
& $py -B -X utf8 tests/speech_unit.py
& $py -B -X utf8 tests/render_voice.py
& $py -B -X utf8 tests/model_cache.py
& $py -B -X utf8 tests/desktop_update.py
& "$app\node.exe" tests/model_dom.cjs $app
~~~

构建后可用 `tests/product_form.py --packaged <app目录>` 在解包后的程序上复验，目录须包含经过校验的干净种子。加 `--capture` 才会更新建档截图。`tests/product_generalization.py <app目录> <分品类图库>` 仅在本机诊断离线分类，按图排除自身后统计建议、弃权和目录名吻合数。同一商品的其他角度仍可能留在参考集中，目录标签未必准确，此结果不能作为新商品的通用识别率。

有授权、离线的备份时，可额外运行以下测试。请将变量替换为备份的 data 目录、其中有本地原片的短视频稿件编号和双段稿件编号。两个脚本在临时工作区写入，来源数据库只读。

~~~powershell
& $py -B -X utf8 tests/director_replay.py $backup $short $long
& $py -B -X utf8 tests/studio_offline.py $backup $short $long
~~~

验证历史口播时，令 `$pkg` 指向经过校验的解包版 resources/app，`$doc` 为三段都有商品讲解、未转写的历史稿件编号。使用授权的隔离副本，需已保存开启音频的生成参数。回放比较编辑、保存、预览及启动浏览器之前的任务内容，拦截真实提交。

~~~powershell
& "$pkg\runtime\python.exe" -B -X utf8 tests/voice_replay.py $backup $doc "$pkg\voice" --app $pkg
& "$pkg\runtime\python.exe" -B -X utf8 tests/studio_offline.py $backup $doc --voice-engine "$pkg\voice" --app $pkg
~~~

`tests/screenshots.py` 仅接受经过校验的干净预置包。生成截图后逐张复核，再补录 `tools/images.sha256`。保留旧版本已审核的摘要，发布检查覆盖整个提交历史。离线回归无法证明登录态、实时模型、报价或视频生成成功。付费提交、发布、生产写入须另行获得允许。

## 每次修复

1. 从 main 检查本地改动，只暂存该修复涉及的文件。运行相应测试，记录未验证的外部条件。
2. 每个独立修复单独提交并建立带说明的 Git 标签。不要移动已发布的标签。版本发布时更新日志、软件版本和构建脚本。同步最新界面图。
3. 在交付机按[桌面更新说明](tools/README.md#桌面交付)执行 `./tools/update-desktop.ps1`。如本次已经打包验收，传入 `-VerifiedBuild` 指定同一构建目录。检查正式安装、固定启动入口和固定安装包，记录备份位置。
4. 检查即将公开的差异、历史、截图及配对占位符。禁止上传个人业务资料、原片、成品、会话、运行时或任何密钥。
5. 用已授权 Git 身份执行下列命令，目标为公开仓库 [yingyan-jp](https://github.com/sus505092-netizen/yingyan-jp)。脚本推送指定标签和 main，并比对远端对象。最后一个标签必须指向当前提交。

~~~powershell
$tag = 'fix/short-description-v2'
git tag -a $tag -m 'Describe the verified fix'
.\tools\publish.ps1 -Tags $tag -CheckOnly
.\tools\publish.ps1 -Tags $tag
~~~

多项修复可按顺序传入标签数组。远端冲突、认证、检查或推送失败时保留本地提交并报告阻塞，不使用强制推送。
