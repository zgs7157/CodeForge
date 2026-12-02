import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/chat_message.dart';
import '../state/settings_store.dart';
import 'backend.dart';

/// 局域网后端：手机连同一 WiFi 下跑着的电脑端 CodeForge。
///
/// 说明：桌面端路线 C 已去掉本地回环网页服务，局域网通信层由后续补一个
/// 仅监听 LAN 地址的轻量 HTTP 服务。这里先按约定协议实现客户端：
///   POST `http://host:port/api/chat`
///   请求体 { "messages": [...], "prompt": "..." }
///   成功 200：{ "reply": "..." } 或 { "content": "..." }
class LanBackend implements ChatBackend {
  final SettingsStore settings;
  LanBackend(this.settings);

  @override
  String get label => '局域网 · ${settings.lanHost}:${settings.lanPort}';

  Uri get _base => Uri.parse('http://${settings.lanHost}:${settings.lanPort}');

  Future<bool> ping() async {
    try {
      final r = await http.get(_base.replace(path: '/health')).timeout(const Duration(seconds: 5));
      return r.statusCode < 300;
    } catch (_) {
      return false;
    }
  }

  @override
  Future<String> chat(List<ChatMessage> history, String prompt) async {
    final messages = history
        .where((m) => m.role != Role.system && m.content.trim().isNotEmpty)
        .map((m) => m.toApiMessage())
        .toList();

    http.Response resp;
    try {
      resp = await http.post(
        _base.replace(path: '/api/chat'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'messages': messages, 'prompt': prompt}),
      ).timeout(const Duration(seconds: 180));
    } catch (e) {
      throw BackendException('连不上电脑端（${settings.lanHost}:${settings.lanPort}）：$e');
    }

    if (resp.statusCode >= 300) {
      throw BackendException('电脑端返回 HTTP ${resp.statusCode}: ${resp.body.substring(0, resp.body.length.clamp(0, 300))}');
    }

    final dynamic decoded = jsonDecode(resp.body);
    final reply = decoded['reply'] ?? decoded['content'];
    if (reply is String && reply.trim().isNotEmpty) return reply.trim();
    throw BackendException('电脑端返回格式异常：${resp.body.substring(0, resp.body.length.clamp(0, 300))}');
  }
}
