import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/chat_message.dart';
import '../state/settings_store.dart';
import 'backend.dart';

/// 云端 OpenAI 兼容接口后端（DeepSeek / Kimi / 智谱 / 通义 / OpenAI / OpenRouter）。
class CloudBackend implements ChatBackend {
  final SettingsStore settings;
  CloudBackend(this.settings);

  @override
  String get label => '云端 · ${settings.cloudModel.isNotEmpty ? settings.cloudModel : '未配置模型'}';

  String _endpoint(String base) {
    var b = base.trim().replaceAll(RegExp(r'/+$'), '');
    if (b.contains('/v1')) return '$b/chat/completions';
    return '$b/v1/chat/completions';
  }

  @override
  Future<String> chat(List<ChatMessage> history, String prompt) async {
    // 优先使用专用平台下发的账号令牌，回退到手动填写的 API Key。
    final credential = settings.accountToken.isNotEmpty
        ? settings.accountToken.trim()
        : settings.cloudApiKey.trim();
    final base = settings.cloudBaseUrl.trim();
    final model = settings.cloudModel.trim();
    if (credential.isEmpty) throw BackendException('云端模式还没填 API Key 或登录账号');
    if (base.isEmpty) throw BackendException('请选择云端预设或填写接口地址');
    if (model.isEmpty) throw BackendException('请填写模型名');

    final messages = history
        .where((m) => m.role != Role.system && m.content.trim().isNotEmpty)
        .map((m) => m.toApiMessage())
        .toList();
    messages.add({'role': 'user', 'content': prompt});

    final body = jsonEncode({
      'model': model,
      'messages': messages,
      'temperature': 0.2,
      'max_tokens': 2048,
      'stream': false,
    });

    http.Response resp;
    try {
      resp = await http.post(
        Uri.parse(_endpoint(base)),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $credential',
        },
        body: body,
      ).timeout(const Duration(seconds: 120));
    } catch (e) {
      throw BackendException('云端请求失败：$e');
    }

    if (resp.statusCode >= 300) {
      throw BackendException('云端推理失败 HTTP ${resp.statusCode}: ${resp.body.substring(0, resp.body.length.clamp(0, 300))}');
    }

    final dynamic decoded = jsonDecode(resp.body);
    try {
      final choices = decoded['choices'] as List;
      final content = choices.first['message']['content'];
      return (content as String).trim();
    } catch (_) {
      throw BackendException('云端返回格式异常：${resp.body.substring(0, resp.body.length.clamp(0, 300))}');
    }
  }
}
