import '../models/chat_message.dart';

/// 对话后端统一接口：把当前上下文 + 新需求发给推理端，返回一次性文本结果。
abstract class ChatBackend {
  /// 后端显示名（用于状态条）。
  String get label;

  /// [history] 此前的对话（含本轮之前的消息），[prompt] 是用户刚发送的内容。
  Future<String> chat(List<ChatMessage> history, String prompt);
}

class BackendException implements Exception {
  final String message;
  BackendException(this.message);
  @override
  String toString() => message;
}
