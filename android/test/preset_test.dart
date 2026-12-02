import 'package:codeforge_mobile/backends/presets.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('preset 按 id 命中，自定义不命中内置', () {
    expect(presetById('deepseek')?.label, 'DeepSeek');
    expect(presetById('zhipu')?.defaultModel, 'glm-4-flash');
    expect(presetById('nope'), isNull);
    expect(kCloudPresets.last.id, 'custom');
  });

  test('专用平台占位项地址与模型留空待回填', () {
    final p = presetById('selfhost');
    expect(p, isNotNull);
    expect(p!.label, '我的专用平台');
    expect(p.baseUrl, '');
    expect(p.defaultModel, '');
  });
}
