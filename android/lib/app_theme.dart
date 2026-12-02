import 'package:flutter/material.dart';

/// 与桌面端一致的深色科技风配色。
class AppColors {
  static const bg = Color(0xFF141821);
  static const card = Color(0xFF1A2030);
  static const cardAlt = Color(0xFF232A3A);
  static const fg = Color(0xFFE9EDF8);
  static const muted = Color(0xFF8B93A7);
  static const accent = Color(0xFF7C5CFF);
  static const ok = Color(0xFF34D399);
  static const err = Color(0xFFF87171);
  static const divider = Color(0xFF2A3040);
}

ThemeData buildTheme() {
  final base = ThemeData.dark(useMaterial3: true);
  return base.copyWith(
    scaffoldBackgroundColor: AppColors.bg,
    colorScheme: base.colorScheme.copyWith(
      primary: AppColors.accent,
      surface: AppColors.card,
      secondary: AppColors.accent,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.bg,
      foregroundColor: AppColors.fg,
      elevation: 0,
    ),
    cardColor: AppColors.card,
    textTheme: base.textTheme.apply(
      bodyColor: AppColors.fg,
      displayColor: AppColors.fg,
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: AppColors.card,
      hintStyle: const TextStyle(color: AppColors.muted),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: AppColors.divider),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: AppColors.divider),
      ),
    ),
  );
}
