import 'package:brand_ui/brand_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:customer_app/l10n/app_localizations.dart';

import 'app/app.dart';
import 'app/customer_api.dart';
import 'app/api_config.dart';

void main() {
  runApp(const CustomerApp());
}

class CustomerApp extends StatefulWidget {
  const CustomerApp({super.key});

  @override
  State<CustomerApp> createState() => _CustomerAppState();
}

class _CustomerAppState extends State<CustomerApp> {
  Locale _locale = const Locale('en');
  String _mobile = '';
  String _registrationToken = '';

  void _setLocale(Locale locale) {
    setState(() => _locale = locale);
  }

  @override
  void initState() {
    super.initState();
    if (ApiConfig.environment == 'emulator') {
      CustomerApi().checkHealth().catchError((_) => false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      onGenerateTitle: (context) =>
          AppLocalizations.of(context)?.appTitle ?? 'Atul Molders',
      theme: buildAtulTheme(privateApp: false),
      locale: _locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      initialRoute: '/',
      routes: {
        '/': (_) => const CustomerSplashScreen(),
        '/welcome': (_) => CustomerWelcomeScreen(onLocaleChanged: _setLocale),
        '/mobile': (_) => MobileLoginScreen(
              onOtpSent: (mobile) {
                setState(() => _mobile = mobile);
                Navigator.of(context).pushNamed('/otp');
              },
            ),
        '/otp': (_) => OtpScreen(
              mobile: _mobile,
              onVerified: (token) {
                setState(() => _registrationToken = token);
                Navigator.of(context).pushNamed('/registration');
              },
            ),
        '/registration': (_) => RegistrationScreen(
              registrationToken: _registrationToken,
            ),
        '/home': (_) => const CustomerHomeShell(),
      },
    );
  }
}
