# antigravity-desktop-bridge

[English](README.md)

这是一个 Claude Code 的 skill。Claude 可以用它把任务（或任务的一部分）交给 **Windows 上的 Google Antigravity 桌面应用**去做，再把回答拿回来。对话会出现在你的 Antigravity 窗口里，不用你点发送就会开始，模型由 Claude 指定（比如 Gemini 4 Neon 或 Carbon）。可以用来让 Gemini 给第二个意见，或者让两边做同一个任务再比较。

> **非官方项目，风险自负。** 它用的是 Antigravity 应用没有公开文档的本地接口，Google 的条款可能把这种用法算作违规，你的 Antigravity 使用权限可能因此被停用。安装前请先读[风险](#风险)一节。本项目与 Google 和 Anthropic 无关，也没有得到它们的认可。只支持 Windows。

## 风险

- **服务条款。** [Antigravity 条款](https://antigravity.google/terms)第 6 节把“与非 Google 提供的产品一起使用本服务”（包括第三方工具访问本服务）视为滥用，Google 可以因此停用你的 Antigravity 和 Gemini CLI 权限。这个 skill 就属于这类第三方工具。
- **目前已知的情况。** 公开报道的封号案例，都是第三方工具把 Antigravity 的登录凭证拿到别的机器或服务器上去用。这个 skill 的做法不一样：它操作的是你自己电脑上正在运行的应用，用的也是你自己的登录。但这不能排除它被判违规的可能，而且据报道申诉机会有限。
- **没有公开文档的接口。** `agentapi` 没有公开文档，应用任何一次更新都可能改掉或删掉它。
- **建议：**
  - 不要用你丢不起的账号，比如别人也要依赖的工作或学校账号。
  - 少量使用：一次一个对话，不要循环，也不要无人值守地批量跑。skill 也要求 Claude 这样做。
  - 如果想用官方支持的方式通过脚本调用 Antigravity，请用 Google 官方的 Antigravity CLI（`agy`），它有无界面（headless）模式。

## 可以这样跟 Claude 说

- “让 Antigravity 也检查一遍这个推导，然后和你的比较。”
- “用 Gemini 4 Neon 的超高思考强度跑一下。”
- “让 Gemini 总结这三个文件，文件夹是 D:\Work\notes。”
- “在刚才那个 Antigravity 对话里接着问：再写短一点。”

只有你明确提到 Antigravity 或 Gemini 时，Claude 才会用这个 skill，不会主动用。

## 需要什么

- Windows 10 或 11。
- 已安装并登录的 Antigravity 桌面应用。Claude 使用它时，应用窗口必须**开着**。
- [Claude Code](https://claude.com/claude-code)。
- PATH 里有 Python 3.8 或更新版本（`python` 或 `py -3`）。只用标准库。

## 安装

在 Claude Code 里作为插件安装：

```
/plugin marketplace add Ruiqi-Ding-chem/antigravity-desktop-bridge
/plugin install antigravity-desktop-bridge@antigravity-desktop-bridge
```

或者手动安装：把 `skills/antigravity-bridge` 文件夹复制到 `%USERPROFILE%\.claude\skills\`。

装好后，在 Antigravity 窗口开着的情况下检查一下：

```powershell
python -I "$env:USERPROFILE\.claude\skills\antigravity-bridge\scripts\agy_task.py" status
```

## 工作原理

- 运行中的应用会在 `%USERPROFILE%\.gemini\antigravity\daemon\` 里留一个小记录，里面有它的本地端口和本地访问令牌。脚本读取这个记录，再通过环境变量把端口和令牌交给应用自带的命令行客户端 `language_server.exe agentapi`。令牌只通过环境变量传递，不会被打印出来。
- `agentapi new-conversation --model=<型号名>` 开始对话，`send-message` 发送追问。这些和应用内部工具用的是同样的调用。
- 回答和实际使用的模型，从 `%USERPROFILE%\.gemini\antigravity\brain\<id>\` 里的对话记录读取。如果实际模型和要求的不同，结果里会带一条警告。

## 模型

`--model` 必须写应用模型菜单里现有模型的完整型号名（slug）。其他写法 agentapi 都会不报错地丢掉，改用后备模型（Hydrogen）。这包括 `neon` 这样的简称、agentapi 帮助里列出的 `flash`/`pro` 别名、内部的 `MODEL_PLACEHOLDER_*` 编号，以及已经从菜单里移除的模型。脚本会拒绝简称和已知被移除的型号名；加 `--force` 可以强行发送。

默认是 `gemini-4-neon-high`。Antigravity 2.39（2026 年 12 月）菜单里的型号名有：`gemini-4-neon-xhigh`、`-high`、`-medium`、`-low`；`gemini-4-carbon-high`、`-medium`、`-low`；`gemini-4-hydrogen-tiered-high`、`-xhigh`。Gemini 3.8 Flash 和 Gemini 4 Argon 在 2.34 的菜单里有，2.39 里已经没有了，所以 `gemini-3.8-flash-high` 和 `gemini-4-argon-high` 现在会跑成 Hydrogen。不同订阅方案的菜单可能不同。

想知道应用菜单里某个模型的型号名：在应用里选中它，随便发一条消息，然后让 Claude 运行 `models`。

## 限制

- 用这种方式开的对话没有工作区，所以 skill 要求 Claude 每次都在提示词里写明工作文件夹。
- Antigravity 可能不经确认就执行命令，所以 skill 要求 Claude 每次都在提示词里写明 agent 可以改什么。
- 通过 `agentapi` 发的追问，Antigravity 会记成系统消息（“not actually sent by the user”，意思是不是用户本人发的），它的窗口里也不会显示成你发的消息。所以 `send` 会要求 agent 在回复开头原文引用这条追问；如果没有引用，结果里会带 `echo_warning`（加 `--no-echo` 可关闭）。`agentapi send-message --as-user` 本可以让追问显示成你发的，但 Antigravity 只允许它自己的定时任务这样用。到目前为止 agent 都照样回答了追问；如果哪次不回答，Claude 会改为新开一个对话。
- 如果 language server 的版本和检查这些限制时的版本（2.40.0）不同，`status` 会加一条提醒，提示重新检查。
- 测试环境：Windows 11，Antigravity 2.34、2.39 和 2.40（language server 2.40.0）。

## 相关项目

- [codex-desktop-bridge](https://github.com/Ruiqi-Ding-chem/codex-desktop-bridge)：同样的思路，用于 OpenAI Codex 桌面应用。它基于 `codex exec`，这是 OpenAI 为脚本调用写了文档的命令。

## 开发

```powershell
python -m unittest discover -s tests -v
```

测试只用虚构的对话记录和一个假的 language server，不用真实数据。欢迎提 issue 和 pull request。没有计划支持 macOS 和 Linux。

## 许可证

[MIT](LICENSE)。Google、Gemini 和 Antigravity 是 Google LLC 的商标，Claude 是 Anthropic 的商标。
