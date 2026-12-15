import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/chat_message.dart';
import '../state/settings_store.dart';
import 'backend.dart';
import 'presets.dart';

/// 云端后端：OpenAI 兼容（DeepSeek / GLM / Kimi / 千问 / Gemini / OpenAI / OpenRouter）
/// 与 Anthropic Messages（Claude），与桌面端协议行为保持一致。
class CloudBackend implements ChatBackend {
  final SettingsStore settings;
  CloudBackend(this.settings);

  static const String anthropicVersion = '2023-06-01';

  @override
  String get label {
    final m = settings.cloudModel;
    final proto = _isAnthropic ? ' · Anthropic' : '';
    return '云端 · ${m.isNotEmpty ? m : '未配置模型'}$proto';
  }

  bool get _isAnthropic => useAnthropic(
        settings.cloudPresetId,
        settings.cloudBaseUrl,
        settings.cloudModel,
      );

  static String _trim(String base) => base.trim().replaceAll(RegExp(r'/+$'), '');

  /// base 已带 /v1、/v4、/openai、/compatible-mode/v1 时不再重复加版本段。
  static String openAiEndpoint(String base) {
    final b = _trim(base);
    for (final tail in const ['/v1', '/v4', '/openai', '/compatible-mode/v1']) {
      if (b.endsWith(tail)) return '$b/chat/completions';
    }
    return '$b/v1/chat/completions';
  }

  static String anthropicEndpoint(String base) {
    final b = _trim(base);
    if (b.endsWith('/v1')) return '$b/messages';
    return '$b/v1/messages';
  }

  @override
  Future<String> chat(List<ChatMessage> history, String prompt) async {
    final key = settings.cloudApiKey.trim();
    final base = settings.cloudBaseUrl.trim();
    final model = settings.cloudModel.trim();
    if (key.isEmpty) throw BackendException('云端模式还没填 API Key');
    if (base.isEmpty) throw BackendException('请选择云端预设或填写接口地址');
    if (model.isEmpty) throw BackendException('请填写模型名');

    final turns = <Map<String, String>>[];
    final systemParts = <String>[];
    for (final m in history) {
      if (m.content.trim().isEmpty) continue;
      if (m.role == Role.system) {
        systemParts.add(m.content);
        continue;
      }
      turns.add(m.toApiMessage());
    }
    turns.add({'role': 'user', 'content': prompt});

    return _isAnthropic
        ? _chatAnthropic(key, base, model, turns, systemParts)
        : _chatOpenAi(key, base, model, turns);
  }

  Future<String> _chatOpenAi(String key, String base, String model,
      List<Map<String, String>> turns) async {
    final resp = await _post(
      openAiEndpoint(base),
      {
        'model': model,
        'messages': turns,
        'temperature': 0.2,
        'max_tokens': 2048,
        'stream': false,
      },
      {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer $key',
      },
    );
    try {
      final choices = jsonDecode(resp)['choices'] as List;
      return (choices.first['message']['content'] as String).trim();
    } catch (_) {
      throw BackendException('云端返回格式异常：${_snippet(resp)}');
    }
  }

  Future<String> _chatAnthropic(String key, String base, String model,
      List<Map<String, String>> turns, List<String> systemParts) async {
    // Anthropic 要求首条为 user：必要时补一句。
    if (turns.isEmpty) throw BackendException('缺少用户消息');
    if (turns.first['role'] != 'user') {
      turns.insert(0, {'role': 'user', 'content': '继续'});
    }
    final payload = <String, dynamic>{
      'model': model,
      'max_tokens': 2048,
      'temperature': 0.2,
      'messages': turns,
    };
    if (systemParts.isNotEmpty) {
      payload['system'] = systemParts.join('\n\n');
    }
    final resp = await _post(
      anthropicEndpoint(base),
      payload,
      {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'x-api-key': key,
        'anthropic-version': anthropicVersion,
      },
    );
    try {
      final blocks = jsonDecode(resp)['content'] as List;
      final text = blocks
          .whereType<Map>()
          .where((b) => b['type'] == 'text')
          .map((b) => '${b['text'] ?? ''}')
          .join();
      if (text.isNotEmpty) return text.trim();
    } catch (_) {
      // 落到下面的格式异常提示
    }
    throw BackendException('云端返回格式异常：${_snippet(resp)}');
  }

  Future<String> _post(
      String url, Map<String, dynamic> payload, Map<String, String> headers) async {
    http.Response resp;
    try {
      resp = await http
          .post(Uri.parse(url), headers: headers, body: jsonEncode(payload))
          .timeout(const Duration(seconds: 120));
    } catch (e) {
      throw BackendException('云端请求失败：$e');
    }
    if (resp.statusCode >= 300) {
      throw BackendException(
          '云端推理失败 HTTP ${resp.statusCode}: ${_snippet(resp.body)}');
    }
    return resp.body;
  }

  static String _snippet(String body) =>
      body.length <= 300 ? body : body.substring(0, 300);
}
