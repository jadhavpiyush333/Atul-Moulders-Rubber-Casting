import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'package:shop_app/main.dart';
import 'package:shop_app/app/app.dart';
import 'package:shop_app/l10n/app_localizations.dart';

void main() {
  testWidgets('shop foundation navigation works', (tester) async {
    await tester.pumpWidget(const ShopApp());
    await tester.pump();

    expect(find.text('Owner login'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('shopIdentifier')), 'owner');
    await tester.enterText(find.byKey(const Key('shopPassword')), 'foundation');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();

    expect(find.text('MFA verification'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('mfaCode')), '123456');
    await tester.tap(find.text('Verify'));
    await tester.pumpAndSettle();

    expect(find.text('Dashboard'), findsOneWidget);
    expect(find.text('Customers'), findsOneWidget);
  });

  testWidgets('Hindi locale is included in supported configuration', (tester) async {
    await tester.pumpWidget(const ShopApp());
    await tester.pump();
    expect(find.text('Owner login'), findsOneWidget);
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(find.text('ओनर लॉगिन'), findsOneWidget);
  });

  testWidgets('invalid login and MFA values block navigation', (tester) async {
    await tester.pumpWidget(const ShopApp());
    await tester.pump();

    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.text('Owner login'), findsOneWidget);
    expect(find.text('This field is required'), findsWidgets);

    await tester.enterText(find.byKey(const Key('shopIdentifier')), 'owner');
    await tester.enterText(find.byKey(const Key('shopPassword')), 'foundation');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();

    await tester.enterText(find.byKey(const Key('mfaCode')), '12');
    await tester.tap(find.text('Verify'));
    await tester.pumpAndSettle();
    expect(find.text('MFA verification'), findsOneWidget);
    expect(find.text('Enter a 6-digit verification code'), findsOneWidget);
  });

  testWidgets('customer management shows loading then disconnected empty state', (tester) async {
    await tester.pumpWidget(const ShopApp());
    await tester.pump();

    await tester.enterText(find.byKey(const Key('shopIdentifier')), 'owner');
    await tester.enterText(find.byKey(const Key('shopPassword')), 'foundation');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('mfaCode')), '123456');
    await tester.tap(find.text('Verify'));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Customers'));
    await tester.pump(const Duration(milliseconds: 400));
    await tester.pumpAndSettle();
    expect(find.text('No customer records available'), findsOneWidget);
    expect(
      find.text('Customer records are not currently connected to the shop backend.'),
      findsOneWidget,
    );

    await tester.enterText(
      find.byKey(const Key('customerSearch')),
      'test',
    );
    await tester.pump();
    expect(find.byKey(const Key('customerSearch')), findsOneWidget);
  });

  testWidgets('customer management loading state is observable', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        localizationsDelegates: [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
        supportedLocales: AppLocalizations.supportedLocales,
        home: CustomerManagementScreen(),
      ),
    );
    await tester.pump();
    expect(find.text('Loading customer records'), findsOneWidget);
    await tester.pump(const Duration(milliseconds: 400));
    await tester.pump();
  });

  testWidgets('customer management error state is visible', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        localizationsDelegates: [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
        supportedLocales: AppLocalizations.supportedLocales,
        home: CustomerManagementScreen(
          initialState: CustomerRecordState.error,
        ),
      ),
    );
    await tester.pump();
    expect(
      find.text('Customer records are not currently connected to the shop backend.'),
      findsOneWidget,
    );
    expect(find.text('Retry'), findsOneWidget);
  });
}
