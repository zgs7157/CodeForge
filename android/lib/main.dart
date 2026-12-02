import 'package:flutter/material.dart';

import 'app_theme.dart';
import 'screens/chat_screen.dart';
import 'state/chat_controller.dart';
import 'state/settings_store.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final settings = SettingsStore.instance;
  await settings.load();
  final controller = ChatController(settings);
  runApp(CodeForgeApp(controller: controller));
}

class CodeForgeApp extends StatelessWidget {
  final ChatController controller;
  const CodeForgeApp({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'CodeForge 铸码工坊',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(),
      home: ChatScreen(controller: controller),
    );
  }
}
