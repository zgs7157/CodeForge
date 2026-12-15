import 'package:flutter/material.dart';

import '../app_theme.dart';
import '../backends/presets.dart';
import '../state/chat_controller.dart';
import '../state/settings_store.dart';

class SettingsScreen extends StatefulWidget {
  final ChatController controller;
  const SettingsScreen({super.key, required this.controller});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late EngineMode _mode;
  late final TextEditingController _lanHost;
  late final TextEditingController _lanPort;
  late final TextEditingController _apiKey;
  late final TextEditingController _baseUrl;
  late final TextEditingController _model;
  String _preset = 'deepseek';
  bool _obscureKey = true;

  SettingsStore get _s => widget.controller.settings;

  @override
  void initState() {
    super.initState();
    _mode = _s.engineMode;
    _lanHost = TextEditingController(text: _s.lanHost);
    _lanPort = TextEditingController(text: '${_s.lanPort}');
    _apiKey = TextEditingController(); // 已存 Key 不回显
    _baseUrl = TextEditingController(text: _s.cloudBaseUrl);
    _model = TextEditingController(text: _s.cloudModel);
    _preset = presetById(_s.cloudPresetId) == null
        ? guessPresetId(_s.cloudBaseUrl)
        : _s.cloudPresetId;
  }

  @override
  void dispose() {
    _lanHost.dispose();
    _lanPort.dispose();
    _apiKey.dispose();
    _baseUrl.dispose();
    _model.dispose();
    super.dispose();
  }

  void _applyPreset(String id) {
    final p = presetById(id);
    setState(() {
      _preset = id;
      if (p != null) {
        if (p.baseUrl.isNotEmpty) _baseUrl.text = p.baseUrl;
        if (p.defaultModel.isNotEmpty) _model.text = p.defaultModel;
      }
    });
  }

  /// 当前接口会走哪种协议，和电脑端口径一致。
  String _protocolLabel() {
    if (presetById(_preset)?.anthropic == true ||
        useAnthropic(_preset, _baseUrl.text, _model.text)) {
      return 'Anthropic Messages';
    }
    return 'OpenAI 兼容';
  }

  Future<void> _save() async {
    final port = int.tryParse(_lanPort.text.trim()) ?? 18090;
    await _s.update(
      engineMode: _mode,
      lanHost: _lanHost.text,
      lanPort: port,
      cloudPresetId: _preset,
      cloudApiKey: _apiKey.text,
      cloudBaseUrl: _baseUrl.text,
      cloudModel: _model.text,
    );
    if (mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('设置')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          _section('推理来源'),
          RadioListTile<EngineMode>(
            value: EngineMode.cloud,
            groupValue: _mode,
            onChanged: (v) => setState(() => _mode = v!),
            title: const Text('云端 API'),
            subtitle: const Text('外出时使用，直连 OpenAI 兼容或 Claude 接口'),
            activeColor: AppColors.accent,
          ),
          RadioListTile<EngineMode>(
            value: EngineMode.lan,
            groupValue: _mode,
            onChanged: (v) => setState(() => _mode = v!),
            title: const Text('局域网连电脑'),
            subtitle: const Text('在家连同一 WiFi 下的电脑端 CodeForge'),
            activeColor: AppColors.accent,
          ),
          const SizedBox(height: 16),
          if (_mode == EngineMode.lan) ..._lanSection(),
          if (_mode == EngineMode.cloud) ..._cloudSection(),
          const SizedBox(height: 24),
          ..._accountSection(),
          const SizedBox(height: 16),
          FilledButton(            onPressed: _save,
            style: FilledButton.styleFrom(
              backgroundColor: AppColors.accent,
              padding: const EdgeInsets.symmetric(vertical: 14),
            ),
            child: const Text('保存'),
          ),
        ],
      ),
    );
  }

  Widget _section(String title) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Text(title,
            style: const TextStyle(color: AppColors.muted, fontSize: 13, fontWeight: FontWeight.bold)),
      );

  List<Widget> _lanSection() => [
        _section('电脑端地址'),
        TextField(
          controller: _lanHost,
          decoration: const InputDecoration(labelText: '主机 IP，如 192.168.1.100'),
          keyboardType: TextInputType.datetime,
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _lanPort,
          decoration: const InputDecoration(labelText: '端口'),
          keyboardType: TextInputType.number,
        ),
      ];

  List<Widget> _cloudSection() => [
        _section('云端接口'),
        DropdownButtonFormField<String>(
          value: _preset,
          items: kCloudPresets
              .map((p) => DropdownMenuItem(value: p.id, child: Text(p.label)))
              .toList(),
          onChanged: (v) => _applyPreset(v ?? 'custom'),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _apiKey,
          obscureText: _obscureKey,
          decoration: InputDecoration(
            labelText: 'API Key',
            suffixIcon: IconButton(
              icon: Icon(_obscureKey ? Icons.visibility_off : Icons.visibility),
              onPressed: () => setState(() => _obscureKey = !_obscureKey),
            ),
          ),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _baseUrl,
          decoration: const InputDecoration(labelText: '接口地址 Base URL'),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _model,
          onChanged: (_) => setState(() {}),
          decoration: const InputDecoration(labelText: '模型名（可手填）'),
        ),
        const SizedBox(height: 8),
        if ((presetById(_preset)?.models ?? const []).isNotEmpty)
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: presetById(_preset)!
                .models
                .map((m) => ActionChip(
                      label: Text(m, style: const TextStyle(fontSize: 12)),
                      onPressed: () => setState(() => _model.text = m),
                    ))
                .toList(),
          ),
        const SizedBox(height: 12),
        Text(
          '${presetById(_preset)?.note ?? '任意 OpenAI 兼容接口都可以填。'}\n'
          '当前协议：${_protocolLabel()}；Key 只存在手机本地。',
          style: const TextStyle(color: AppColors.muted, fontSize: 12, height: 1.6),
        ),
      ];

  // 与电脑端保持同一口径：账号出问题只能找管理员，且管理员不是随时在线。
  List<Widget> _accountSection() => [
        _section('账号与找回'),
        SelectableText(
          '账号只在电脑端 CodeForge 使用，手机端不做登录。忘了用户名或密码，请发邮件给管理员：'
          'chenzeyu30@outlook.com。管理员不一定 24 小时在线，发邮件说清用户名和遇到的问题即可，看到会处理；'
          '重置后用新密码在电脑端重新登录。',
          style: const TextStyle(color: AppColors.muted, fontSize: 12, height: 1.6),
        ),
      ];
}
