/// 云端 OpenAI 兼容接口预设，与桌面端 `CLOUD_PRESETS` 保持一致。
class CloudPreset {
  final String id;
  final String label;
  final String baseUrl;
  final String defaultModel;

  const CloudPreset({
    required this.id,
    required this.label,
    required this.baseUrl,
    required this.defaultModel,
  });
}

const List<CloudPreset> kCloudPresets = [
  CloudPreset(
    id: 'deepseek',
    label: 'DeepSeek',
    baseUrl: 'https://api.deepseek.com',
    defaultModel: 'deepseek-chat',
  ),
  CloudPreset(
    id: 'moonshot',
    label: 'Moonshot Kimi',
    baseUrl: 'https://api.moonshot.cn/v1',
    defaultModel: 'moonshot-v1-8k',
  ),
  CloudPreset(
    id: 'zhipu',
    label: '智谱 GLM',
    baseUrl: 'https://open.bigmodel.cn/api/paas/v4',
    defaultModel: 'glm-4-flash',
  ),
  CloudPreset(
    id: 'qwen',
    label: '通义千问 DashScope',
    baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    defaultModel: 'qwen-plus',
  ),
  CloudPreset(
    id: 'openai',
    label: 'OpenAI',
    baseUrl: 'https://api.openai.com/v1',
    defaultModel: 'gpt-4o-mini',
  ),
  CloudPreset(
    id: 'openrouter',
    label: 'OpenRouter',
    baseUrl: 'https://openrouter.ai/api/v1',
    defaultModel: 'openai/gpt-4o-mini',
  ),
  // 专用平台：用户自建的 CodeForge API 平台，地址与模型待平台就绪后回填。
  CloudPreset(
    id: 'selfhost',
    label: '我的专用平台',
    baseUrl: '',
    defaultModel: '',
  ),
  CloudPreset(
    id: 'custom',
    label: '自定义接口',
    baseUrl: '',
    defaultModel: '',
  ),
];

CloudPreset? presetById(String? id) {
  if (id == null) return null;
  for (final p in kCloudPresets) {
    if (p.id == id) return p;
  }
  return null;
}
