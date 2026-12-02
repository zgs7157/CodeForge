# CodeForge 铸码工坊 · 安卓端

CodeForge 的安卓支线，仅支持 Android，Flutter 编写，对话式手机界面（底部输入框 + 消息气泡 + 历史会话），与桌面端同仓管理。

## 推理来源（双后端，APP 内可切换）

- **云端 API**：直连 OpenAI 兼容接口，内置 DeepSeek、Moonshot Kimi、智谱 GLM、通义千问、OpenAI、OpenRouter 预设，也可填自定义接口；填 API Key + 接口地址 + 模型名即用，Key 本地保存、不回显。
- **局域网连电脑**：手机与电脑同一 WiFi，连到电脑端 CodeForge 暴露的局域网服务，发需求、取结果。电脑端局域网通信层由桌面端后续补一个仅监听 LAN 地址的轻量 HTTP 服务。

> 端侧不跑本地大模型；手机只做客户端，推理在电脑或云端。

## 目录结构

```
android/
├─ lib/
│  ├─ main.dart                  应用入口与主题挂载
│  ├─ app_theme.dart              深色科技风配色（对齐桌面端）
│  ├─ models/chat_message.dart     消息模型（角色 / 内容 / 状态）
│  ├─ state/
│  │  ├─ settings_store.dart       偏好持久化（来源 / 局域网 / 云端配置）
│  │  └─ chat_controller.dart     对话状态与发送逻辑
│  ├─ backends/
│  │  ├─ backend.dart              后端抽象
│  │  ├─ cloud_backend.dart       OpenAI 兼容云端实现
│  │  ├─ lan_backend.dart          局域网连电脑实现
│  │  └─ presets.dart             云端预设
│  ├─ screens/
│  │  ├─ chat_screen.dart         对话主页
│  │  └─ settings_screen.dart     设置页（来源 / 局域网 / 云端）
│  └─ widgets/
│     ├─ message_bubble.dart      消息气泡
│     └─ input_bar.dart            底部输入栏
├─ test/preset_test.dart          预设查找单测
└─ android/                       Android 平台壳（Gradle / Manifest / 资源）
```

## 局域网协议约定（电脑端待实现）

- `GET  http://<host>:<port>/health` → 200 表示在线
- `POST http://<host>:<port>/api/chat`
  - 请求体：`{ "messages": [...], "prompt": "..." }`
  - 成功 200：`{ "reply": "..." }`（或 `{ "content": "..." }`）

## 打包 APK

前提：JDK 17、Android SDK（platform-tools / build-tools / platform）、Flutter 3.50+。

```bash
cd android
flutter pub get
flutter build apk --release
# 产物：build/app/outputs/flutter-apk/app-release.apk
```

包名：`com.zgs7157.codeforge_mobile`；版本号取自 `pubspec.yaml`。
