// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'Atul Molders';

  @override
  String get welcome => 'Welcome';

  @override
  String get chooseLanguage => 'Choose language';

  @override
  String get english => 'English';

  @override
  String get hindi => 'Hindi';

  @override
  String get continueText => 'Continue';

  @override
  String get mobileLogin => 'Mobile number login';

  @override
  String get mobileHint => '10-digit mobile number';

  @override
  String get sendOtp => 'Continue';

  @override
  String get otpTitle => 'Enter OTP';

  @override
  String get otpHint => '6-digit OTP';

  @override
  String get verifyOtp => 'Continue';

  @override
  String get registration => 'Customer registration';

  @override
  String get fullName => 'Full name';

  @override
  String get shopName => 'Jewellery shop name';

  @override
  String get shopAddress => 'Shop address';

  @override
  String get submit => 'Continue';

  @override
  String get accountActive => 'Customer account active';

  @override
  String get registrationComplete => 'Registration complete';

  @override
  String get registrationNotSubmitted =>
      'Registration was confirmed by the backend.';

  @override
  String get home => 'Home';

  @override
  String get catalogue => 'Catalogue';

  @override
  String get rates => 'Gold and silver rates';

  @override
  String get ratesPlaceholder =>
      'Metal rates are not available until published by the shop.';

  @override
  String get customRequest => 'Custom design';

  @override
  String get orders => 'Orders';

  @override
  String get account => 'Account';

  @override
  String get contact => 'Contact shop';

  @override
  String get contactPlaceholder => 'Shop contact details will appear here.';

  @override
  String get noLiveRates => 'Live metal rates are not shown.';

  @override
  String get statusUnavailable => 'Status unavailable';

  @override
  String get requiredField => 'This field is required';

  @override
  String get mobileInvalid => 'Enter a 10-digit mobile number';

  @override
  String get otpInvalid => 'Enter a 6-digit OTP';

  @override
  String get orderRequest => 'Submit jewellery order request';

  @override
  String get orderBackendRequired =>
      'Backend connection required. No order was submitted.';

  @override
  String get orderDetails => 'Order details';

  @override
  String get orderStatusSubmitted => 'Submitted';

  @override
  String get orderStatusPendingReview => 'Pending owner review';

  @override
  String get orderStatusApproved => 'Approved';

  @override
  String get orderStatusConfirmed => 'Confirmed';

  @override
  String get orderStatusInProduction => 'In production';

  @override
  String get orderStatusCompleted => 'Completed';

  @override
  String get city => 'City';

  @override
  String get state => 'State';

  @override
  String get pinCode => 'PIN code';

  @override
  String get processing => 'Processing';

  @override
  String get backendNotConfigured => 'Backend confirmation is not configured.';

  @override
  String get registrationBackendError =>
      'Registration could not be completed. No account was activated.';
}
