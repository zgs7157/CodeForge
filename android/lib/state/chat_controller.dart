import 'package:flutter/foundation.dart';

import '../backends/backend.dart';
import '../backends/cloud_backend.dart';
import '../backends/lan_backend.dart';
import '../models/chat_message.dart';
import 'settings_store.dart';

class ChatController extends ChangeNotifier {
  final SettingsStore settings;
  ChatController(this.settings);

  final List<ChatMessage> messages = [];
  bool busy = false;
  String? lastError;

  ChatBackend get _backend =>
      settings.engineMode == EngineMode.lan ? LanBackend(settings) : CloudBackend(settings);

  String get backendLabel => _backend.label;

  String _newId() => 'm${DateTime.now().microsecondsSinceEpoch}';

  Future<void> send(String prompt) async {
    final text = prompt.trim();
    if (text.isEmpty || busy) return;

    messages.add(ChatMessage(id: _newId(), role: Role.user, content: text, ts: DateTime.now()));
    final assistant = ChatMessage(
      id: _newId(),
      role: Role.assistant,
      content: '',
      ts: DateTime.now(),
      status: MsgStatus.sending,
    );
    messages.add(assistant);
    busy = true;
    lastError = null;
    notifyListeners();

    try {
      final reply = await _backend.chat(
        messages.where((m) => m.id != assistant.id).toList(),
        text,
      );
      assistant.content = reply;
      assistant.status = MsgStatus.done;
    } catch (e) {
      assistant.status = MsgStatus.error;
      assistant.content = e is BackendException ? e.message : '请求失败：$e';
      lastError = assistant.content;
    } finally {
      busy = false;
      notifyListeners();
    }
  }

  void newChat() {
    messages.clear();
    lastError = null;
    notifyListeners();
  }
}
