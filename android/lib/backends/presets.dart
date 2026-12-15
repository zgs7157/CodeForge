/// 云端接口预设，与桌面端 `app/qt/cloud_panels.py` 的 PROVIDERS 保持一致。
///
/// 协议：OpenAI 兼容（/chat/completions）与 Anthropic Messages（/v1/messages）两套。
class CloudPreset {
  final String id;
  final String label;
  final String baseUrl;
  final List<String> models;
  final String note;

  /// true → 走 Anthropic Messages 协议（x-api-key + anthropic-version）。
  final bool anthropic;

  const CloudPreset({
    required this.id,
    required this.label,
    required this.baseUrl,
    required this.models,
    required this.note,
    this.anthropic = false,
  });

  String get defaultModel => models.isEmpty ? '' : models.first;
}

const List<CloudPreset> kCloudPresets = [
  CloudPreset(
    id: 'deepseek',
    label: 'DeepSeek',
    baseUrl: 'https://api.deepseek.com',
    models: ['deepseek-v4-flash', 'deepseek-v4-pro'],
    note: 'V4 Flash 快且便宜，V4 Pro 更稳更贵；旧版 deepseek-chat / deepseek-reasoner 已下线。',
  ),
  CloudPreset(
    id: 'zhipu',
    label: '智谱 GLM',
    baseUrl: 'https://open.bigmodel.cn/api/paas/v4',
    models: ['glm-5.4', 'glm-5.3', 'glm-5.3-flash', 'glm-4.7', 'glm-4.6'],
    note: 'GLM-5.4 是当前旗舰；GLM-5.3 / 4.7 写代码也够用。',
  ),
  CloudPreset(
    id: 'claude',
    label: 'Claude（Anthropic）',
    baseUrl: 'https://api.anthropic.com',
    models: [
      'claude-sonnet-5-5',
      'claude-opus-5-5',
      'claude-haiku-5-5',
      'claude-sonnet-4-6',
    ],
    note: 'Anthropic Messages 协议，Key 形如 sk-ant-...。Sonnet 性价比最好，Haiku 最快。',
    anthropic: true,
  ),
  CloudPreset(
    id: 'moonshot',
    label: 'Moonshot Kimi',
    baseUrl: 'https://api.moonshot.cn/v1',
    models: ['kimi-k2.6', 'kimi-k2.5', 'kimi-k2-thinking'],
    note: 'Kimi 长上下文强；kimi-k2-thinking 适合需要推理链的活。',
  ),
  CloudPreset(
    id: 'qwen',
    label: '通义千问 DashScope',
    baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    models: ['qwen3.6-plus', 'qwen3.5-plus', 'qwen-plus', 'qwen-turbo'],
    note: 'DashScope 兼容模式；qwen3.6-plus 综合最稳，qwen-turbo 最便宜。',
  ),
  CloudPreset(
    id: 'gemini',
    label: 'Google Gemini',
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai',
    models: ['gemini-3.8-flash', 'gemini-3.6-flash', 'gemini-3.1-flash-lite'],
    note: '走 Gemini 的 OpenAI 兼容端点；Flash 系列延迟低。',
  ),
  CloudPreset(
    id: 'openai',
    label: 'OpenAI',
    baseUrl: 'https://api.openai.com/v1',
    models: ['gpt-5', 'gpt-4.1', 'gpt-4o', 'gpt-4o-mini', 'o4-mini'],
    note: '官方接口；没有稳定直连条件时可以改用 OpenRouter。',
  ),
  CloudPreset(
    id: 'openrouter',
    label: 'OpenRouter',
    baseUrl: 'https://openrouter.ai/api/v1',
    models: [
      'openai/gpt-4o-mini',
      'anthropic/claude-sonnet-4.5',
      'deepseek/deepseek-chat',
      'google/gemini-2.5-flash',
    ],
    note: '一个 Key 调多家模型，模型名写成「厂商/模型」的形式。',
  ),
  CloudPreset(
    id: 'custom',
    label: '自定义接口',
    baseUrl: '',
    models: [],
    note: '任意 OpenAI 兼容接口，或 /anthropic 结尾的 Anthropic 兼容接口都可以填。',
  ),
];

CloudPreset? presetById(String? id) {
  if (id == null) return null;
  for (final p in kCloudPresets) {
    if (p.id == id) return p;
  }
  return null;
}

/// 由 Base URL / 模型名反推预设（老版本配置没存预设 id 时用）。
String guessPresetId(String baseUrl) {
  final b = baseUrl.trim().toLowerCase().replaceAll(RegExp(r'/+$'), '');
  if (b.isEmpty) return 'custom';
  for (final p in kCloudPresets) {
    final preset = p.baseUrl.toLowerCase().replaceAll(RegExp(r'/+$'), '');
    if (preset.isNotEmpty && (b == preset || b.startsWith(preset))) return p.id;
  }
  if (b.contains('anthropic')) return 'claude';
  return 'custom';
}

/// 本次请求该走 Anthropic 协议还是 OpenAI 兼容协议。
bool useAnthropic(String presetId, String baseUrl, String model) {
  final p = presetById(presetId);
  if (p != null && p.anthropic) return true;
  final b = baseUrl.trim().toLowerCase().replaceAll(RegExp(r'/+$'), '');
  if (b.contains('api.anthropic.com') || b.endsWith('/anthropic')) return true;
  return model.trim().toLowerCase().startsWith('claude');
}
