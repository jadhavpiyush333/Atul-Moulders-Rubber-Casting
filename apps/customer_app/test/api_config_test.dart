import 'package:flutter_test/flutter_test.dart';
import 'package:customer_app/app/api_config.dart';

void main() {
  test('emulator environment has the host gateway default', () {
    expect(ApiConfig.environment, 'emulator');
    expect(ApiConfig.baseUri?.toString(), 'http://10.0.2.2:8000');
  });

  test('emulator HTTP configuration is accepted only for development', () {
    expect(ApiConfig.isConfigured, isTrue);
    expect(ApiConfig.baseUri?.scheme, 'http');
  });
}
