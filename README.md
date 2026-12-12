# 粉色粒子圣诞树

一棵用 Python 绘制的动态圣诞树。粉色礼盒释放光点，光点盘旋、散开，再聚成一层层发光的松枝。螺旋光带爬上树梢，心形树顶亮起，右侧逐行写出祝福。画面和转场根据参考视频重新绘制。

![粉色粒子圣诞树与手写圣诞祝福](preview.jpg)

## 开始播放

需要 Python 3.10 或更新版本。在项目目录打开终端，运行下面两条命令。

```bash
python -m pip install -r requirements.txt
python main.py
```

播放窗口中，按 **空格** 暂停或继续，按 **R** 从头播放，按 **F11** 切换全屏，按 **Esc** 退出。播放窗口需要 Tk，Linux 上可通过系统包管理器安装 `python3-tk` 或发行版提供的对应软件包。

## 换成你的祝福

修改 `greeting.json` 后重新运行程序。可以手动修改，也可以把配置和要求一起发给 AI，让它直接改文件或返回新配置。整个动画在本地运行，改好的 JSON 保存后即可使用，无需 AI API 密钥。

| 配置项 | 用途 |
| --- | --- |
| `title` | 右侧大标题，例如 `Merry Christmas` |
| `recipient` | 收件人，例如 `To：小雨` |
| `message` | 祝福正文，每一行对应数组中的一项 |
| `signature` | 落款，可填空字符串 |
| `accent` | 粒子、光带和文字的主色，例如粉色 `#ffc1d7` |
| `font_paths` | 可选的 `title` 和 `body` 字体文件路径 |

复制 `greeting.json` 为 `my-greeting.json` 可以保留不同版本。可直接复制的 AI 提示词、JSON 示例和配置说明见 [AI 修改指南](AI-EDITING.md)。

## 导出图片或视频

```bash
python main.py snapshot --at 15 --output preview.png
python main.py export --output christmas.mp4
python main.py export --config my-greeting.json --width 1280 --fps 30 --output my-christmas.mp4
```

导出 MP4 需要系统可调用的 `ffmpeg`，或者在同一个 Python 环境执行 `python -m pip install imageio-ffmpeg`。可以用 `--hide-code` 隐藏画面左侧的代码文字。通过 `python main.py --help` 和 `python main.py export --help` 查看参数。

Python 项目代码采用 [MIT 许可证](LICENSE)。随包字体采用 [SIL Open Font License 1.1](fonts/README.md)。
