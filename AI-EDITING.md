# 用 AI 改祝福

项目通过 `greeting.json` 读取标题、收件人、正文、署名和色彩。把这个文件交给能修改本地文件的 AI，或者将它的文本粘贴到聊天工具里。保存改好的 JSON，再启动项目即可预览。

## 可直接复制的提示词

```text
请根据我提供的 greeting.json 为这棵圣诞树改一份祝福。

送给：小雨，我的好朋友
想说：谢谢她这一年的陪伴，希望新的一年平安顺利
口吻：像朋友当面说话，温暖、自然
署名：小林
颜色：保留原来的淡粉色

请保留现有 JSON 字段和数据类型，仅修改需要的值。写一个短标题、一行收件人、3 到 5 行简短祝福和一行署名。message 必须是字符串数组，accent 必须是 #RRGGBB 格式。请勿修改 Python 代码。能直接访问项目时，把结果保存为 my-greeting.json。否则只输出合法 JSON，不加代码围栏或解释。
```

## 配置示例

把下面的内容保存成 UTF-8 编码的 `my-greeting.json`。

```json
{
  "title": "Merry Christmas",
  "recipient": "To：小雨",
  "message": [
    "圣诞快乐，小雨！",
    "谢谢你陪我度过这一年。",
    "愿新的一年，我们常见面，",
    "也各自平安、顺顺利利。"
  ],
  "signature": "小林",
  "accent": "#ffc1d7"
}
```

```bash
python main.py --config my-greeting.json
python main.py snapshot --config my-greeting.json --at 18 --output my-preview.png
```

16:9 画面右侧留给祝福文字，用 3 到 5 个短句更容易一眼读完。`message` 最多 10 行，合计最多 360 个字符。`title` 最多 64 个字符，`recipient` 和 `signature` 各最多 44 个字符。`signature` 填 `""` 即可隐藏。

需要指定字体时，在 JSON 对象里添加 `"font_paths": {"title": "fonts/my-title.ttf", "body": "fonts/my-body.ttf"}`。相对路径从这份 JSON 所在的目录解析，填写的文件需要真实存在。可以只指定其中一项。
