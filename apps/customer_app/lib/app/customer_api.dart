import 'dart:convert';
import 'dart:async';
import 'dart:io';
import 'package:flutter/foundation.dart';

import 'package:http/http.dart' as http;

import 'api_config.dart';

enum CustomerApiFailure {
  configuration,
  invalidUrl,
  connectionRefused,
  timeout,
  dns,
  cleartextBlocked,
  http400,
  unauthorized,
  forbidden,
  conflict,
  validation,
  rateLimit,
  server,
  invalidJson,
  unknown,
}

class CustomerApiException implements Exception {
  const CustomerApiException(
    this.message, {
    this.failure = CustomerApiFailure.unknown,
  });
  final String message;
  final CustomerApiFailure failure;

  @override
  String toString() => message;
}

class CustomerApi {
  CustomerApi({http.Client? client, Duration? timeout})
      : _client = client ?? http.Client(),
        _timeout = timeout ?? const Duration(seconds: 12);

  final http.Client _client;
  final Duration _timeout;

  Map<String, String> get _headers => const {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-App-Client': 'com.atulmolders.customer',
      };

  Future<bool> checkHealth() async {
    final response = await _get('/health');
    if (response.statusCode != 200) return false;
    try {
      final body = jsonDecode(response.body);
      return body is Map<String, dynamic> && body['status'] == 'ok';
    } on FormatException {
      return false;
    }
  }

  void _logDevelopment(
    String method,
    String path, {
    int? statusCode,
    CustomerApiFailure? failure,
  }) {
    if (kReleaseMode) return;
    final uri = ApiConfig.baseUri;
    final host = uri?.host ?? 'unconfigured';
    final port = uri?.hasPort == true ? uri!.port : 'default';
    debugPrint(
      'CustomerApi $method $path host=$host port=$port '
      '${statusCode != null ? 'status=$statusCode ' : ''}'
      '${failure != null ? 'failure=${failure.name}' : ''}'.trim(),
    );
  }

  Future<http.Response> _get(String path) async {
    if (!ApiConfig.isConfigured) {
      throw CustomerApiException(
        ApiConfig.configurationError ?? 'Backend connection is not configured.',
      );
    }
    try {
      final response = await _client.get(
        ApiConfig.url(path),
        headers: const {'Accept': 'application/json'},
      ).timeout(_timeout);
      _logDevelopment('GET', path, statusCode: response.statusCode);
      return response;
    } on TimeoutException {
      _logDevelopment('GET', path, failure: CustomerApiFailure.timeout);
      throw CustomerApiException(
        'The backend did not respond in time.',
        failure: CustomerApiFailure.timeout,
      );
    } on SocketException catch (error) {
      final refused = error.osError?.errorCode == 111 ||
          error.osError?.errorCode == 10061;
      final failure = refused
          ? CustomerApiFailure.connectionRefused
          : CustomerApiFailure.dns;
      _logDevelopment('GET', path, failure: failure);
      throw CustomerApiException(
        refused
            ? 'The backend server refused the connection.'
            : 'The backend server could not be reached.',
        failure: refused
            ? CustomerApiFailure.connectionRefused
            : CustomerApiFailure.dns,
      );
    } on HandshakeException {
      _logDevelopment('GET', path, failure: CustomerApiFailure.unknown);
      throw CustomerApiException(
        'A secure connection to the backend could not be established.',
        failure: CustomerApiFailure.unknown,
      );
    } on http.ClientException catch (error) {
      final text = error.toString().toLowerCase();
      final failure = text.contains('cleartext') || text.contains('blocked')
          ? CustomerApiFailure.cleartextBlocked
          : CustomerApiFailure.unknown;
      _logDevelopment('GET', path, failure: failure);
      throw CustomerApiException(
        failure == CustomerApiFailure.cleartextBlocked
            ? 'Local HTTP access is blocked by Android networking settings.'
            : 'The backend connection could not be established.',
        failure: failure,
      );
    } on FormatException {
      _logDevelopment('GET', path, failure: CustomerApiFailure.invalidUrl);
      throw const CustomerApiException(
        'The backend URL is invalid.',
        failure: CustomerApiFailure.invalidUrl,
      );
    } catch (_) {
      throw const CustomerApiException(
        'The backend connection could not be established.',
      );
    }
  }

  Future<void> sendOtp(String mobile) async {
    final response = await _post('/v1/auth/customer/otp/send', {
      'mobile_e164': mobile,
    });
    if (response.statusCode != 200) {
      throw _safeException(response);
    }
  }

  Future<Map<String, dynamic>> verifyOtp(
    String mobile,
    String otp,
  ) async {
    final response = await _post('/v1/auth/customer/otp/verify', {
      'mobile_e164': mobile,
      'otp': otp,
    });
    if (response.statusCode != 200) {
      throw _safeException(response);
    }
    try {
      final decoded = jsonDecode(response.body);
      if (decoded is! Map<String, dynamic>) {
        throw const CustomerApiException(
          'The backend returned an unexpected response.',
          failure: CustomerApiFailure.invalidJson,
        );
      }
      return decoded;
    } on FormatException {
      throw const CustomerApiException(
        'The backend returned an unexpected response.',
        failure: CustomerApiFailure.invalidJson,
      );
    }
  }

  Future<Map<String, String>> fetchPolicyIds() async {
    final response = await _get('/v1/public/policies/current');
    if (response.statusCode != 200) {
      throw _safeException(response);
    }
    dynamic decoded;
    try {
      decoded = jsonDecode(response.body);
    } on FormatException {
      throw const CustomerApiException(
        'Backend policies are unavailable.',
        failure: CustomerApiFailure.invalidJson,
      );
    }
    if (decoded is! Map<String, dynamic>) {
      throw const CustomerApiException(
        'Backend policies are unavailable.',
        failure: CustomerApiFailure.invalidJson,
      );
    }
    final body = decoded;
    final rows = body['policies'] as List<dynamic>? ?? const [];
    final result = <String, String>{};
    for (final row in rows) {
      if (row is Map<String, dynamic>) {
        final type = row['doc_type'];
        final id = row['id'];
        if (type is String && id is String) {
          result[type] = id;
        }
      }
    }
    for (final required in [
      'PRIVACY_POLICY',
      'TERMS',
      'CORE_PROCESSING_NOTICE',
    ]) {
      if (!result.containsKey(required)) {
        throw const CustomerApiException(
          'Required registration policies are unavailable.',
        );
      }
    }
    return result;
  }

  Future<Map<String, dynamic>> completeRegistration({
    required String registrationToken,
    required String fullName,
    required String shopName,
    required String shopAddress,
    required String city,
    required String state,
    required String pinCode,
    required String preferredLanguage,
  }) async {
    final policies = await fetchPolicyIds();
    final response = await _post(
      '/v1/customer/onboarding',
      {
        'preferred_language': preferredLanguage,
        'privacy_policy_version_id': policies['PRIVACY_POLICY'],
        'privacy_policy_ack': true,
        'terms_version_id': policies['TERMS'],
        'terms_acceptance': true,
        'core_notice_version_id': policies['CORE_PROCESSING_NOTICE'],
        'core_processing_consent': true,
        'full_name': fullName,
        'shop_name': shopName,
        'shop_address_line1': shopAddress,
        'city': city,
        'state': state,
        'pin_code': pinCode,
        'country': 'India',
      },
      authorization: 'Bearer $registrationToken',
    );
    if (response.statusCode != 200) {
      throw _safeException(response);
    }
    try {
      final decoded = jsonDecode(response.body);
      if (decoded is! Map<String, dynamic>) {
        throw const CustomerApiException(
          'The backend returned an unexpected response.',
          failure: CustomerApiFailure.invalidJson,
        );
      }
      return decoded;
    } on FormatException {
      throw const CustomerApiException(
        'The backend returned an unexpected response.',
        failure: CustomerApiFailure.invalidJson,
      );
    }
  }

  Future<http.Response> _post(
    String path,
    Map<String, dynamic> body, {
    String? authorization,
  }) async {
    if (!ApiConfig.isConfigured) {
      throw CustomerApiException(
        ApiConfig.configurationError ?? 'Backend connection is not configured.',
      );
    }
    final headers = Map<String, String>.from(_headers);
    if (authorization != null) {
      headers['Authorization'] = authorization;
    }
    try {
      final response = await _client.post(
        ApiConfig.url(path),
        headers: headers,
        body: jsonEncode(body),
      ).timeout(_timeout);
      _logDevelopment('POST', path, statusCode: response.statusCode);
      return response;
    } on TimeoutException {
      _logDevelopment('POST', path, failure: CustomerApiFailure.timeout);
      throw const CustomerApiException(
        'The backend did not respond in time.',
        failure: CustomerApiFailure.timeout,
      );
    } on SocketException catch (error) {
      final refused = error.osError?.errorCode == 111 ||
          error.osError?.errorCode == 10061;
      final failure = refused
          ? CustomerApiFailure.connectionRefused
          : CustomerApiFailure.dns;
      _logDevelopment('POST', path, failure: failure);
      throw CustomerApiException(
        refused
            ? 'The backend server refused the connection.'
            : 'The backend server could not be reached.',
        failure: refused
            ? CustomerApiFailure.connectionRefused
            : CustomerApiFailure.dns,
      );
    } on HandshakeException {
      _logDevelopment('POST', path, failure: CustomerApiFailure.unknown);
      throw const CustomerApiException(
        'A secure connection to the backend could not be established.',
        failure: CustomerApiFailure.unknown,
      );
    } on http.ClientException catch (error) {
      final text = error.toString().toLowerCase();
      final failure = text.contains('cleartext') || text.contains('blocked')
          ? CustomerApiFailure.cleartextBlocked
          : CustomerApiFailure.unknown;
      _logDevelopment('POST', path, failure: failure);
      throw CustomerApiException(
        failure == CustomerApiFailure.cleartextBlocked
            ? 'Local HTTP access is blocked by Android networking settings.'
            : 'The backend connection could not be established.',
        failure: failure,
      );
    } on FormatException {
      _logDevelopment('POST', path, failure: CustomerApiFailure.invalidUrl);
      throw const CustomerApiException(
        'The backend URL is invalid.',
        failure: CustomerApiFailure.invalidUrl,
      );
    } catch (_) {
      _logDevelopment('POST', path, failure: CustomerApiFailure.unknown);
      throw const CustomerApiException(
        'The backend connection could not be established.',
        failure: CustomerApiFailure.unknown,
      );
    }
  }

  CustomerApiException _safeException(http.Response response) {
    final status = response.statusCode;
    _logDevelopment(
      'HTTP',
      'response',
      statusCode: status,
      failure: status == 429
          ? CustomerApiFailure.rateLimit
          : status == 401
              ? CustomerApiFailure.unauthorized
              : status == 403
                  ? CustomerApiFailure.forbidden
                  : status == 409
                      ? CustomerApiFailure.conflict
                      : status == 422
                          ? CustomerApiFailure.validation
                          : status >= 500
                              ? CustomerApiFailure.server
                              : status == 400
                                  ? CustomerApiFailure.http400
                                  : CustomerApiFailure.unknown,
    );
    if (status == 400) {
      return const CustomerApiException(
        'The request could not be validated.',
        failure: CustomerApiFailure.http400,
      );
    }
    if (status == 429) {
      return const CustomerApiException(
        'Too many attempts. Please wait and try again.',
        failure: CustomerApiFailure.rateLimit,
      );
    }
    if (status == 403) {
      return const CustomerApiException(
        'This request is not allowed.',
        failure: CustomerApiFailure.forbidden,
      );
    }
    if (status == 401) {
      return const CustomerApiException(
        'The verification code could not be confirmed.',
        failure: CustomerApiFailure.unauthorized,
      );
    }
    if (status == 422) {
      return const CustomerApiException(
        'Some registration details are not valid.',
        failure: CustomerApiFailure.validation,
      );
    }
    if (status == 409) {
      return const CustomerApiException(
        'This registration conflicts with an existing registration.',
        failure: CustomerApiFailure.conflict,
      );
    }
    if (status >= 500) {
      return const CustomerApiException(
        'The registration service is temporarily unavailable.',
        failure: CustomerApiFailure.server,
      );
    }
    return const CustomerApiException(
      'The request could not be completed.',
      failure: CustomerApiFailure.unknown,
    );
  }
}
