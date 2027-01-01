abstract final class ApiConfig {
  static const environment =
      String.fromEnvironment('API_ENV', defaultValue: 'emulator');
  static const configuredBaseUrl = String.fromEnvironment('API_BASE_URL');
  static const emulatorBaseUrl =
      String.fromEnvironment('EMULATOR_API_URL', defaultValue:
          'http://10.0.2.2:8000');

  static Uri? get baseUri {
    final raw = environment == 'emulator'
        ? (configuredBaseUrl.isNotEmpty
            ? configuredBaseUrl
            : emulatorBaseUrl)
        : configuredBaseUrl;
    if (raw.isEmpty) return null;

    final uri = Uri.tryParse(raw);
    if (uri == null || !uri.hasScheme || uri.host.isEmpty) return null;
    if (uri.userInfo.isNotEmpty || uri.query.isNotEmpty || uri.fragment.isNotEmpty) {
      return null;
    }

    if (environment == 'production') {
      if (uri.scheme != 'https') return null;
    } else if (uri.scheme != 'http' && uri.scheme != 'https') {
      return null;
    }

    if (uri.port == 0) return null;
    return uri;
  }

  static String? get configurationError {
    if (environment == 'production' && configuredBaseUrl.isEmpty) {
      return 'Production API URL is not configured.';
    }
    if (environment != 'emulator' &&
        environment != 'physical' &&
        environment != 'production') {
      return 'Unsupported API environment.';
    }
    if (baseUri == null) {
      if (environment == 'physical') {
        return 'Physical-device API URL is not configured.';
      }
      if (environment == 'production') {
        return 'Production API URL must be a valid HTTPS URL.';
      }
      return 'The API URL is missing or invalid.';
    }
    return null;
  }

  static bool get isConfigured => configurationError == null;

  static Uri url(String path) {
    final uri = baseUri;
    if (uri == null) {
      throw StateError(configurationError ?? 'API URL is invalid.');
    }
    final normalizedPath = path.startsWith('/') ? path : '/$path';
    return uri.replace(
      path: normalizedPath,
      query: null,
      fragment: null,
    );
  }
}
