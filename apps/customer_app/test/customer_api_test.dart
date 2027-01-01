import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:customer_app/app/customer_api.dart';

void main() {
  test('OTP success is returned without a connection-style error', () async {
    final api = CustomerApi(
      client: MockClient((request) async {
        expect(request.method, 'POST');
        expect(request.url.path, '/v1/auth/customer/otp/send');
        return http.Response(
          jsonEncode({'sent': true}),
          200,
          headers: {'content-type': 'application/json'},
        );
      }),
    );

    await api.sendOtp('+919876543210');
  });

  test('HTTP 401 is classified as unauthorized', () async {
    final api = CustomerApi(
      client: MockClient((_) async => http.Response('{}', 401)),
    );

    await expectLater(
      api.sendOtp('+919876543210'),
      throwsA(
        isA<CustomerApiException>().having(
          (error) => error.failure,
          'failure',
          CustomerApiFailure.unauthorized,
        ),
      ),
    );
  });

  test('HTTP 422 is classified as validation', () async {
    final api = CustomerApi(
      client: MockClient((_) async => http.Response('{}', 422)),
    );

    await expectLater(
      api.sendOtp('+911234'),
      throwsA(
        isA<CustomerApiException>().having(
          (error) => error.failure,
          'failure',
          CustomerApiFailure.validation,
        ),
      ),
    );
  });

  test('HTTP 429 is classified as rate limiting', () async {
    final api = CustomerApi(
      client: MockClient((_) async => http.Response('{}', 429)),
    );

    await expectLater(
      api.sendOtp('+919876543210'),
      throwsA(
        isA<CustomerApiException>().having(
          (error) => error.failure,
          'failure',
          CustomerApiFailure.rateLimit,
        ),
      ),
    );
  });

  test('HTTP 500 is classified as a server failure', () async {
    final api = CustomerApi(
      client: MockClient((_) async => http.Response('{}', 500)),
    );

    await expectLater(
      api.sendOtp('+919876543210'),
      throwsA(
        isA<CustomerApiException>().having(
          (error) => error.failure,
          'failure',
          CustomerApiFailure.server,
        ),
      ),
    );
  });

  test('timeout is classified separately', () async {
    final api = CustomerApi(
      timeout: const Duration(milliseconds: 5),
      client: MockClient((_) async {
        await Future<void>.delayed(const Duration(milliseconds: 50));
        return http.Response('{}', 200);
      }),
    );

    await expectLater(
      api.sendOtp('+919876543210'),
      throwsA(
        isA<CustomerApiException>().having(
          (error) => error.failure,
          'failure',
          CustomerApiFailure.timeout,
        ),
      ),
    );
  });

  test('socket refusal is classified separately', () async {
    final api = CustomerApi(
      client: MockClient((_) async {
        throw const SocketException('Connection refused', osError: OSError('refused', 111));
      }),
    );

    await expectLater(
      api.sendOtp('+919876543210'),
      throwsA(
        isA<CustomerApiException>().having(
          (error) => error.failure,
          'failure',
          CustomerApiFailure.connectionRefused,
        ),
      ),
    );
  });
}
