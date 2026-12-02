import 'package:flutter/material.dart';

import '../app_theme.dart';
import '../state/chat_controller.dart';
import '../state/settings_store.dart';
import '../widgets/input_bar.dart';
import '../widgets/message_bubble.dart';
import 'settings_screen.dart';

class ChatScreen extends StatefulWidget {
  final ChatController controller;
  const ChatScreen({super.key, required this.controller});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _scroll = ScrollController();

  void _scrollToBottom() {
    if (_scroll.hasClients) {
      _scroll.animateTo(
        _scroll.position.maxScrollExtent,
        duration: const Duration(milliseconds: 200),
        curve: Curves.easeOut,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('CodeForge · 铸码工坊'),
        actions: [
          IconButton(
            tooltip: '新任务',
            onPressed: widget.controller.newChat,
            icon: const Icon(Icons.edit_square),
          ),
          IconButton(
            tooltip: '设置',
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => SettingsScreen(controller: widget.controller)),
            ),
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: Column(
        children: [
          _ModePill(controller: widget.controller),
          Expanded(
            child: ListenableBuilder(
              listenable: widget.controller,
              builder: (context, _) {
                final msgs = widget.controller.messages;
                if (msgs.isEmpty) return const _EmptyState();
                WidgetsBinding.instance.addPostFrameCallback((_) => _scrollToBottom());
                return ListView.builder(
                  controller: _scroll,
                  itemCount: msgs.length,
                  itemBuilder: (_, i) => MessageBubble(message: msgs[i]),
                );
              },
            ),
          ),
          InputBar(
            busy: widget.controller.busy,
            onSubmit: (t) => widget.controller.send(t),
          ),
        ],
      ),
    );
  }
}

class _ModePill extends StatelessWidget {
  final ChatController controller;
  const _ModePill({required this.controller});

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final mode = controller.settings.engineMode == EngineMode.lan ? '局域网' : '云端';
        return Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          child: Row(
            children: [
              Icon(
                controller.settings.engineMode == EngineMode.lan
                    ? Icons.lan_outlined
                    : Icons.cloud_outlined,
                size: 16,
                color: AppColors.muted,
              ),
              const SizedBox(width: 8),
              Text(
                '$mode · ${controller.backendLabel}',
                style: const TextStyle(color: AppColors.muted, fontSize: 12),
              ),
            ],
          ),
        );
      },
    );
  }
}

class _EmptyState extends StatelessWidget {
  const _EmptyState();

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.auto_awesome, size: 44, color: AppColors.accent),
          SizedBox(height: 12),
          Text('输入一句需求，开始铸造代码', style: TextStyle(color: AppColors.muted)),
          SizedBox(height: 6),
          Text('在家连电脑，外出走云端', style: TextStyle(color: AppColors.muted, fontSize: 12)),
        ],
      ),
    );
  }
}
