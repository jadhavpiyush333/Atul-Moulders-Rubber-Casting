import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'package:customer_app/main.dart';
import 'package:customer_app/app/app.dart';
import 'package:customer_app/l10n/app_localizations.dart';

void main() {
  testWidgets('customer startup and primary navigation work', (tester) async {
    await tester.pumpWidget(const CustomerApp());
    await tester.pump(const Duration(seconds: 1));
    await tester.pump();

    expect(find.text('Welcome'), findsOneWidget);

    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.text('Mobile number login'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('mobileField')), '9876543210');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.text('Mobile number login'), findsOneWidget);
  });

  testWidgets('Hindi locale is available', (tester) async {
    await tester.pumpWidget(const CustomerApp());
    await tester.pump(const Duration(seconds: 1));
    await tester.pump();

    await tester.tap(find.text('Hindi'));
    await tester.pumpAndSettle();
    expect(find.text('स्वागत है'), findsOneWidget);
  });

  testWidgets('invalid mobile and OTP values remain on their screens', (tester) async {
    await tester.pumpWidget(const CustomerApp());
    await tester.pump(const Duration(seconds: 1));
    await tester.pump();

    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('mobileField')), '123');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.text('Mobile number login'), findsOneWidget);
    expect(find.text('Enter a 10-digit mobile number'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('mobileField')), '9876543210');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.text('Mobile number login'), findsOneWidget);

    await tester.pumpWidget(
      MaterialApp(
        localizationsDelegates: const [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
        supportedLocales: AppLocalizations.supportedLocales,
        home: OtpScreen(
          mobile: '+919876543210',
          onVerified: (_) {},
        ),
      ),
    );
    await tester.enterText(find.byKey(const Key('otpField')), '12');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.text('Enter OTP'), findsOneWidget);
    expect(find.text('Enter a 6-digit OTP'), findsOneWidget);
  });

  testWidgets('invalid registration details do not proceed to completion', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        localizationsDelegates: [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
        supportedLocales: AppLocalizations.supportedLocales,
        home: RegistrationScreen(registrationToken: 'test-token'),
      ),
    );
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.text('Customer registration'), findsOneWidget);
    expect(find.text('This field is required'), findsWidgets);
  });
}
