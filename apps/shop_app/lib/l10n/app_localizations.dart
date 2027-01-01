import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_hi.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations? of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations);
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegates.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        ...GlobalMaterialLocalizations.delegates,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('hi'),
  ];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'Atul Molders Shop'**
  String get appTitle;

  /// No description provided for @login.
  ///
  /// In en, this message translates to:
  /// **'Owner login'**
  String get login;

  /// No description provided for @identifier.
  ///
  /// In en, this message translates to:
  /// **'Account identifier'**
  String get identifier;

  /// No description provided for @password.
  ///
  /// In en, this message translates to:
  /// **'Password'**
  String get password;

  /// No description provided for @continueText.
  ///
  /// In en, this message translates to:
  /// **'Continue'**
  String get continueText;

  /// No description provided for @mfa.
  ///
  /// In en, this message translates to:
  /// **'MFA verification'**
  String get mfa;

  /// No description provided for @mfaHint.
  ///
  /// In en, this message translates to:
  /// **'Verification code'**
  String get mfaHint;

  /// No description provided for @verify.
  ///
  /// In en, this message translates to:
  /// **'Verify'**
  String get verify;

  /// No description provided for @dashboard.
  ///
  /// In en, this message translates to:
  /// **'Dashboard'**
  String get dashboard;

  /// No description provided for @customers.
  ///
  /// In en, this message translates to:
  /// **'Customers'**
  String get customers;

  /// No description provided for @catalogue.
  ///
  /// In en, this message translates to:
  /// **'Catalogue'**
  String get catalogue;

  /// No description provided for @orders.
  ///
  /// In en, this message translates to:
  /// **'Orders'**
  String get orders;

  /// No description provided for @production.
  ///
  /// In en, this message translates to:
  /// **'Production'**
  String get production;

  /// No description provided for @goldLedger.
  ///
  /// In en, this message translates to:
  /// **'Gold ledger'**
  String get goldLedger;

  /// No description provided for @silverLedger.
  ///
  /// In en, this message translates to:
  /// **'Silver ledger'**
  String get silverLedger;

  /// No description provided for @staff.
  ///
  /// In en, this message translates to:
  /// **'Staff management'**
  String get staff;

  /// No description provided for @foundationOnly.
  ///
  /// In en, this message translates to:
  /// **'Frontend foundation only. No live authentication or business action is available.'**
  String get foundationOnly;

  /// No description provided for @reviewQueue.
  ///
  /// In en, this message translates to:
  /// **'Review queue'**
  String get reviewQueue;

  /// No description provided for @customerApproval.
  ///
  /// In en, this message translates to:
  /// **'Customer management'**
  String get customerApproval;

  /// No description provided for @customerManagement.
  ///
  /// In en, this message translates to:
  /// **'Customer management'**
  String get customerManagement;

  /// No description provided for @customerSearch.
  ///
  /// In en, this message translates to:
  /// **'Search customers'**
  String get customerSearch;

  /// No description provided for @customerNotConnected.
  ///
  /// In en, this message translates to:
  /// **'Customer records are not currently connected to the shop backend.'**
  String get customerNotConnected;

  /// No description provided for @customerLoading.
  ///
  /// In en, this message translates to:
  /// **'Loading customer records'**
  String get customerLoading;

  /// No description provided for @customerRetry.
  ///
  /// In en, this message translates to:
  /// **'Retry'**
  String get customerRetry;

  /// No description provided for @customerEmpty.
  ///
  /// In en, this message translates to:
  /// **'No customer records available'**
  String get customerEmpty;

  /// No description provided for @customerMaskedMobile.
  ///
  /// In en, this message translates to:
  /// **'Mobile number'**
  String get customerMaskedMobile;

  /// No description provided for @customerDetails.
  ///
  /// In en, this message translates to:
  /// **'Customer details'**
  String get customerDetails;

  /// No description provided for @catalogueManagement.
  ///
  /// In en, this message translates to:
  /// **'Catalogue management'**
  String get catalogueManagement;

  /// No description provided for @orderManagement.
  ///
  /// In en, this message translates to:
  /// **'Order management'**
  String get orderManagement;

  /// No description provided for @productionTracking.
  ///
  /// In en, this message translates to:
  /// **'Production tracking'**
  String get productionTracking;

  /// No description provided for @goldLedgerManagement.
  ///
  /// In en, this message translates to:
  /// **'Gold ledger'**
  String get goldLedgerManagement;

  /// No description provided for @silverLedgerManagement.
  ///
  /// In en, this message translates to:
  /// **'Silver ledger'**
  String get silverLedgerManagement;

  /// No description provided for @staffManagement.
  ///
  /// In en, this message translates to:
  /// **'Staff management'**
  String get staffManagement;

  /// No description provided for @noActions.
  ///
  /// In en, this message translates to:
  /// **'Operational actions are intentionally not implemented.'**
  String get noActions;

  /// No description provided for @logout.
  ///
  /// In en, this message translates to:
  /// **'Back'**
  String get logout;

  /// No description provided for @requiredField.
  ///
  /// In en, this message translates to:
  /// **'This field is required'**
  String get requiredField;

  /// No description provided for @mfaInvalid.
  ///
  /// In en, this message translates to:
  /// **'Enter a 6-digit verification code'**
  String get mfaInvalid;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'hi'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'hi':
      return AppLocalizationsHi();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
