import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

/// 推理来源：云端 OpenAI 兼容接口 / 局域网连电脑 CodeForge。
enum EngineMode { cloud, lan }

String engineModeId(EngineMode m) => m == EngineMode.lan ? 'lan' : 'cloud';
EngineMode engineModeFromId(String? id) =>
    id == 'lan' ? EngineMode.lan : EngineMode.cloud;

/// 本地偏好存储，键名与桌面端配置语义对齐（engine_mode / cloud_*）。
class SettingsStore {
  static final SettingsStore instance = SettingsStore._();
  SettingsStore._();

  SharedPreferences? _prefs;

  EngineMode engineMode = EngineMode.cloud;
  String lanHost = '192.168.1.100';
  int lanPort = 18090;
  String cloudPresetId = 'deepseek';
  String cloudApiKey = '';
  String cloudBaseUrl = '';
  String cloudModel = '';

  // 专用平台账号预留：平台就绪后由登录流程写入；未对接前保持为空。
  String accountName = '';
  String accountToken = '';

  Future<void> load() async {
    _prefs ??= await SharedPreferences.getInstance();
    final p = _prefs!;
    engineMode = engineModeFromId(p.getString('engine_mode'));
    lanHost = p.getString('lan_host') ?? lanHost;
    lanPort = p.getInt('lan_port') ?? lanPort;
    cloudPresetId = p.getString('cloud_preset') ?? cloudPresetId;
    cloudApiKey = p.getString('cloud_api_key') ?? '';
    cloudBaseUrl = p.getString('cloud_base_url') ?? '';
    cloudModel = p.getString('cloud_model') ?? '';
    accountName = p.getString('account_name') ?? '';
    accountToken = p.getString('account_token') ?? '';
  }

  Future<void> _save() async {
    final p = _prefs!;
    await p.setString('engine_mode', engineModeId(engineMode));
    await p.setString('lan_host', lanHost);
    await p.setInt('lan_port', lanPort);
    await p.setString('cloud_preset', cloudPresetId);
    await p.setString('cloud_api_key', cloudApiKey);
    await p.setString('cloud_base_url', cloudBaseUrl);
    await p.setString('cloud_model', cloudModel);
    await p.setString('account_name', accountName);
    await p.setString('account_token', accountToken);
  }

  Future<void> update({
    EngineMode? engineMode,
    String? lanHost,
    int? lanPort,
    String? cloudPresetId,
    String? cloudApiKey,
    String? cloudBaseUrl,
    String? cloudModel,
    String? accountName,
    String? accountToken,
  }) async {
    if (engineMode != null) this.engineMode = engineMode;
    if (lanHost != null) this.lanHost = lanHost.trim();
    if (lanPort != null) this.lanPort = lanPort;
    if (cloudPresetId != null) this.cloudPresetId = cloudPresetId;
    // Key 留空不覆写（对齐桌面端「空串不覆写 Key」）。
    if (cloudApiKey != null && cloudApiKey.isNotEmpty) {
      this.cloudApiKey = cloudApiKey.trim();
    }
    if (cloudBaseUrl != null) this.cloudBaseUrl = cloudBaseUrl.trim();
    if (cloudModel != null) this.cloudModel = cloudModel.trim();
    if (accountName != null) this.accountName = accountName.trim();
    // 令牌留空不覆写，避免登出/清框把已存令牌抹掉。
    if (accountToken != null && accountToken.isNotEmpty) {
      this.accountToken = accountToken.trim();
    }
    await _save();
  }

  Map<String, dynamic> toDebugJson() => {
        'engine_mode': engineModeId(engineMode),
        'lan_host': lanHost,
        'lan_port': lanPort,
        'cloud_preset': cloudPresetId,
        'cloud_base_url': cloudBaseUrl,
        'cloud_model': cloudModel,
        'cloud_api_key': cloudApiKey.isEmpty ? '' : '***',
        'account_name': accountName,
        'account_token': accountToken.isEmpty ? '' : '***',
      };

  @override
  String toString() => jsonEncode(toDebugJson());
}
