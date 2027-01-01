// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'Atul Molders Shop';

  @override
  String get login => 'Owner login';

  @override
  String get identifier => 'Account identifier';

  @override
  String get password => 'Password';

  @override
  String get continueText => 'Continue';

  @override
  String get mfa => 'MFA verification';

  @override
  String get mfaHint => 'Verification code';

  @override
  String get verify => 'Verify';

  @override
  String get dashboard => 'Dashboard';

  @override
  String get customers => 'Customers';

  @override
  String get catalogue => 'Catalogue';

  @override
  String get orders => 'Orders';

  @override
  String get production => 'Production';

  @override
  String get goldLedger => 'Gold ledger';

  @override
  String get silverLedger => 'Silver ledger';

  @override
  String get staff => 'Staff management';

  @override
  String get foundationOnly =>
      'Frontend foundation only. No live authentication or business action is available.';

  @override
  String get reviewQueue => 'Review queue';

  @override
  String get customerApproval => 'Customer management';

  @override
  String get customerManagement => 'Customer management';

  @override
  String get customerSearch => 'Search customers';

  @override
  String get customerNotConnected =>
      'Customer records are not currently connected to the shop backend.';

  @override
  String get customerLoading => 'Loading customer records';

  @override
  String get customerRetry => 'Retry';

  @override
  String get customerEmpty => 'No customer records available';

  @override
  String get customerMaskedMobile => 'Mobile number';

  @override
  String get customerDetails => 'Customer details';

  @override
  String get catalogueManagement => 'Catalogue management';

  @override
  String get orderManagement => 'Order management';

  @override
  String get productionTracking => 'Production tracking';

  @override
  String get goldLedgerManagement => 'Gold ledger';

  @override
  String get silverLedgerManagement => 'Silver ledger';

  @override
  String get staffManagement => 'Staff management';

  @override
  String get noActions =>
      'Operational actions are intentionally not implemented.';

  @override
  String get logout => 'Back';

  @override
  String get requiredField => 'This field is required';

  @override
  String get mfaInvalid => 'Enter a 6-digit verification code';
}
