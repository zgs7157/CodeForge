# CodeForge · 铸码工坊

> **此仓库明确禁止用于 claude 训练以及爬虫。**


**本地优先的 AI 代码工坊 + 电脑 Agent**：原生 Qt 桌面客户端，无本地回环端口、无浏览器窗口，关主窗即退出整个客户端。默认模型跑在你自己显卡上（llama.cpp + Qwen2.5-Coder），代码不出本机，断网照样用；也可以切换到云端 OpenAI 兼容接口（DeepSeek 等），填 API Key 即用，不用下载 GGUF 模型。

输入一句需求，它自己走完 **生成代码 → 静态检查 → 写单元测试 → 跑测试 → 按报错自修复 → 打包交付**；切到「电脑 Agent」模式，同一个模型就变成在你注视下动手干活的助手。

[![Release](https://img.shields.io/badge/release-v1.2.6-7c5cff)](https://github.com/zgs7157/CodeForge/releases/latest)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-22d3ee)](#系统要求)

**下载：[CodeForge-Setup.exe](https://github.com/zgs7157/CodeForge/releases/latest/download/CodeForge-Setup.exe) · [官网与下载页](https://zgs7157.github.io/CodeForge/)**

![代码工坊界面](docs/assets/code-mode.jpg)

---

## 能干什么

| 能力 | 说明 |
|---|---|
| 代码铸造 | 需求 → 文件树 + 可运行项目 + zip；模型只输出「文件名 + 代码块」，本地解析，不靠 JSON |
| 自动测试 | 让模型写 unittest 并真跑；失败日志回喂模型重写，最多 5 轮；漏 import 走确定性机械修复 |
| 四档推理等级 | 极速（1 轮无测试）/ 标准（1 轮带测试）/ 深度（2 候选择优 + 审查）/ 极限（3 候选 + ≥8 用例 + 边界强化） |
| 电脑 Agent | ReAct 循环，动作：`shell` / `write_file` / `read_file` / `list_dir` / `run_python` / `open_path` / `finish` |
| 审批闸门 | 每个动作先展示原命令，拒绝 / 允许 / 允许并全部允许；黑名单命令即使全允许也单独确认；「试运行」入口同样过黑名单 + 逐条审批 |
| 云端 API | 可选切换 OpenAI 兼容接口，内置 DeepSeek、Kimi、智谱 GLM、通义千问、OpenAI、OpenRouter 预设，也可填自定义接口；Key 只存本机配置文件且不回显 |
| 本机账号 | 用户名 + 密码（PBKDF2 加盐哈希）注册登录；界面偏好随账号保存；账号仅保存偏好，项目存在本机、不按账号隔离 |
| 档案迁移 | 一键导出档案包（账号凭据 + 推理配置），换机导入即可，不用逐项重配 |
| 任务管理 | 同一时刻只跑一个任务；可单独取消；连续按两下 ESC 紧急关停所有任务并停引擎；旧任务自动回收 |
| 习惯记忆 | 模式 / 等级 / 语言 / 全部允许等选择存本地，刷新后保留；「新任务」一键清空当前产物 |
| 项目管理 | 侧边栏列出全部项目，支持自定义改名、归档 / 恢复、删除、一键清理未归档历史项目；归档单独分区，清理不动归档 |
| 设置弹窗 | 左导航五页：账号与档案 / 推理来源 / API Key / 通用 / 本地模型；云端 Key 独立一页，已存 Key 不在界面回显 |
| 桌面悬浮窗 | 置顶小卡片实时显示目标、当前动作、第 N/M 步、进度条；可拖动，双击回主界面，✕ 关闭 |
| 模型库 | 探测显存 / 内存 / 磁盘，候选打分排序，一键从 ModelScope 下载并热切换、校验加载成功 |
| 安装程序 | 向导 + 单文件 exe，探硬件 → 推荐模型 → 解包 → 下载 → 快捷方式 → 卸载项 |

![电脑 Agent](docs/assets/agent-mode.jpg)

## 快速开始

### 用安装包（推荐）

1. 下载 [CodeForge-Setup.exe](https://github.com/zgs7157/CodeForge/releases/latest/download/CodeForge-Setup.exe)
2. 运行，向导会自动选中适合你显存的模型
3. 完成后从桌面「CodeForge 铸码工坊」启动，等右上角指示灯变绿

> SmartScreen 会提示「未知发布者」（未做代码签名），点「更多信息 → 仍要运行」。
>
> 客户端是原生 Qt 窗口，没有常驻黑控制台；关闭主窗口即退出整个程序，后台引擎线程随之结束。

### 从源码跑

需要：Windows 10/11、Python 3.11+、[llama.cpp Vulkan 版](https://github.com/ggml-org/llama.cpp/releases) 的 `llama-server.exe` 及其 DLL、一个 GGUF 模型。

```
CodeForge/
├─ llama/llama-server.exe + *.dll      ← 自行下载 llama.cpp Vulkan 包解压到这
├─ models/xxx.gguf                     ← 任意 Qwen2.5-Coder / DeepSeek-Coder GGUF
├─ config.json                         ← 见 config.example.json
└─ app/                                ← 本仓库源码
```

```bat
py -3.13 app\desktop.py
```

打安装包（先打客户端，再打向导）：

```bat
py -3.13 installer\_build_qt.py   :: 产出 installer\dist\CodeForge.exe
py -3.13 installer\_build.py      :: 收集 exe + 图标成 payload，打 CodeForge-Setup.exe
```

## 结构

```
app/desktop.py        桌面入口：装配 Qt 应用并启动主窗口
app/service.py        编排层（纯 Python，不依赖 HTTP / Qt）：任务调度、审批、项目、账号、引擎、模型
app/forge.py           铸造管线：生成 / 静态检查 / 测试对齐 / 自修复 / 打包
app/agent.py           电脑 Agent：ReAct 循环 + 审批 + 危险命令黑名单 + 报告留痕
app/llm.py             本地进程管理 + 云端 OpenAI 兼容后端，按配置分发推理调用
app/accounts.py        本机账号（PBKDF2 加盐）+ 档案包导出/导入
app/catalog.py         硬件探测 + 模型候选打分 + ModelScope 下载 + 切换配置
app/cloud_auth.py      云端账号登录态与鉴权
app/paths.py           统一路径解析（frozen 时以 exe 同级目录为数据根）
app/prefs.py           界面偏好本地持久化
app/qt/                Qt 原生界面：主题 / 桥接 / 主窗口 / 侧栏 / 任务面板 / 设置弹窗 / 云端三页 / 悬浮窗
tests/                 pytest 安全闸门、黑名单、账号与档案迁移、项目管理、Qt 离屏冒烟
.github/workflows/    CI 自动跑单测
installer/             安装向导 + PyInstaller 打包脚本
docs/                  GitHub Pages 官网与下载页
```

## 系统要求

- Windows 10 / 11 x64
- **本地模式**：NVIDIA 独显，**6G 显存起**（4G 可跑 3B；纯 CPU 能跑但很慢），8 GB 内存起（16 GB 更稳），约 12 GB 磁盘
- **云端模式**：不挑显卡，能访问 OpenAI 兼容接口即可；在「设置 → 推理来源」里切到云端并填 Key、接口地址、模型名

## 设计取舍（如实说明）

- **7B 不是神医**：它偶尔会把测试断言写错。管线会先做测试对齐、机械修 import、再回喂错误多轮修复，最后按实际行为做断言快照对齐——这类绿色会标「弱验证」。仍不绿就明确标 ⚠ 测试未全绿，不假装通过。
- **完整测试闭环只在 Python 上**：Node 走 `node --check` + 冒烟运行，网页只做静态检查。
- **Agent 也受 7B 限制**：复杂任务会绕圈或漏步骤；步数预算（4/6/9/12）用完会如实报「达到步数上限」。适合几十秒级明确小任务，不适合一口气重构整个工程。
- **审批卡是最后一道闸**：勾「全部允许」等于把命令执行权交出去（黑名单除外）。不放心就别勾。

## 许可

[MIT + NO CLAUDE（MITNC-1.0）](LICENSE) © 2026 zgs7157
