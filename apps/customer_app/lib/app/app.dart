import 'package:brand_ui/brand_ui.dart';
import 'package:flutter/material.dart';
import 'package:customer_app/l10n/app_localizations.dart';
import 'package:customer_app/application/registration_validation.dart';
import 'package:customer_app/app/customer_api.dart';

class CustomerSplashScreen extends StatefulWidget {
  const CustomerSplashScreen({super.key});

  @override
  State<CustomerSplashScreen> createState() => _CustomerSplashScreenState();
}

class _CustomerSplashScreenState extends State<CustomerSplashScreen> {
  @override
  void initState() {
    super.initState();
    Future<void>.delayed(const Duration(milliseconds: 900), () {
      if (mounted) Navigator.of(context).pushReplacementNamed('/welcome');
    });
  }

  @override
  Widget build(BuildContext context) {
    return const Scaffold(
      body: Center(child: BrandLogo(height: 230)),
    );
  }
}

class CustomerWelcomeScreen extends StatelessWidget {
  const CustomerWelcomeScreen({super.key, required this.onLocaleChanged});

  final ValueChanged<Locale> onLocaleChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const SizedBox(height: AppBrand.spaceLg),
              const BrandLogo(height: 150),
              const Spacer(),
              Text(l10n.welcome, style: Theme.of(context).textTheme.headlineLarge),
              const SizedBox(height: AppBrand.spaceSm),
              Text(l10n.chooseLanguage, style: Theme.of(context).textTheme.bodyLarge),
              const SizedBox(height: AppBrand.spaceMd),
              OutlinedButton(
                onPressed: () => onLocaleChanged(const Locale('en')),
                child: Text(l10n.english),
              ),
              const SizedBox(height: AppBrand.spaceSm),
              OutlinedButton(
                onPressed: () => onLocaleChanged(const Locale('hi')),
                child: Text(l10n.hindi),
              ),
              const SizedBox(height: AppBrand.spaceLg),
              ElevatedButton(
                onPressed: () => Navigator.of(context).pushNamed('/mobile'),
                child: Text(l10n.continueText),
              ),
              const SizedBox(height: AppBrand.spaceLg),
            ],
          ),
        ),
      ),
    );
  }
}

class MobileLoginScreen extends StatefulWidget {
  const MobileLoginScreen({super.key, required this.onOtpSent});

  final ValueChanged<String> onOtpSent;

  @override
  State<MobileLoginScreen> createState() => _MobileLoginScreenState();
}

class _MobileLoginScreenState extends State<MobileLoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _mobileController = TextEditingController();
  bool _submitting = false;

  @override
  void dispose() {
    _mobileController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(l10n.mobileLogin, style: Theme.of(context).textTheme.headlineMedium),
                const SizedBox(height: AppBrand.spaceLg),
                TextFormField(
                  key: const Key('mobileField'),
                  controller: _mobileController,
                  keyboardType: TextInputType.phone,
                  autofillHints: const [AutofillHints.telephoneNumber],
                  decoration: InputDecoration(
                    labelText: l10n.mobileHint,
                    prefixText: '+91 ',
                  ),
                  validator: (value) {
                    final digits = value?.replaceAll(RegExp(r'\D'), '') ?? '';
                    return digits.length == 10 ? null : l10n.mobileInvalid;
                  },
                ),
                const SizedBox(height: AppBrand.spaceLg),
                ElevatedButton(
                  onPressed: _submitting
                      ? null
                      : () async {
                    if (_formKey.currentState!.validate()) {
                      setState(() => _submitting = true);
                      try {
                        final mobile = '+91${_mobileController.text.trim()}';
                        await CustomerApi().sendOtp(mobile);
                        if (!mounted) return;
                        widget.onOtpSent(mobile);
                      } on CustomerApiException catch (error) {
                        if (!mounted) return;
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(content: Text(error.message)),
                        );
                      } finally {
                        if (mounted) setState(() => _submitting = false);
                      }
                    }
                  },
                  child: Text(_submitting ? l10n.processing : l10n.sendOtp),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class OtpScreen extends StatefulWidget {
  const OtpScreen({super.key, required this.mobile, required this.onVerified});

  final String mobile;
  final ValueChanged<String> onVerified;

  @override
  State<OtpScreen> createState() => _OtpScreenState();
}

class _OtpScreenState extends State<OtpScreen> {
  final _formKey = GlobalKey<FormState>();
  final _otpController = TextEditingController();
  bool _submitting = false;

  @override
  void dispose() {
    _otpController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(l10n.otpTitle, style: Theme.of(context).textTheme.headlineMedium),
                const SizedBox(height: AppBrand.spaceLg),
                TextFormField(
                  key: const Key('otpField'),
                  controller: _otpController,
                  keyboardType: TextInputType.number,
                  obscureText: true,
                  maxLength: 6,
                  autofillHints: const [AutofillHints.oneTimeCode],
                  decoration: InputDecoration(labelText: l10n.otpHint),
                  validator: (value) =>
                      (value?.length == 6) ? null : l10n.otpInvalid,
                ),
                const SizedBox(height: AppBrand.spaceLg),
                ElevatedButton(
                  onPressed: _submitting
                      ? null
                      : () async {
                    if (_formKey.currentState!.validate()) {
                      setState(() => _submitting = true);
                      try {
                        final result = await CustomerApi().verifyOtp(
                          widget.mobile,
                          _otpController.text.trim(),
                        );
                        final token = result['access_token'];
                        if (!mounted || token is! String) {
                          throw const CustomerApiException(
                            'The backend did not confirm registration verification.',
                          );
                        }
                        widget.onVerified(token);
                      } on CustomerApiException catch (error) {
                        if (!mounted) return;
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(content: Text(error.message)),
                        );
                      } finally {
                        if (mounted) setState(() => _submitting = false);
                      }
                    }
                  },
                  child: Text(_submitting ? l10n.processing : l10n.verifyOtp),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class RegistrationScreen extends StatefulWidget {
  const RegistrationScreen({super.key, required this.registrationToken});

  final String registrationToken;

  @override
  State<RegistrationScreen> createState() => _RegistrationScreenState();
}

class _RegistrationScreenState extends State<RegistrationScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _shopNameController = TextEditingController();
  final _addressController = TextEditingController();
  final _cityController = TextEditingController();
  final _stateController = TextEditingController();
  final _pinController = TextEditingController();
  bool _submitting = false;

  @override
  void dispose() {
    _nameController.dispose();
    _shopNameController.dispose();
    _addressController.dispose();
    _cityController.dispose();
    _stateController.dispose();
    _pinController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.registration)),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextFormField(
                  key: const Key('nameField'),
                  controller: _nameController,
                  textInputAction: TextInputAction.next,
                  autovalidateMode: AutovalidateMode.onUserInteraction,
                  decoration: InputDecoration(labelText: l10n.fullName),
                  validator: RegistrationValidation.customerName,
                ),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('shopNameField'),
                  controller: _shopNameController,
                  autovalidateMode: AutovalidateMode.onUserInteraction,
                  decoration: InputDecoration(labelText: l10n.shopName),
                  validator: RegistrationValidation.shopName,
                ),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('shopAddressField'),
                  controller: _addressController,
                  autovalidateMode: AutovalidateMode.onUserInteraction,
                  decoration: InputDecoration(labelText: l10n.shopAddress),
                  minLines: 2,
                  maxLines: 4,
                  validator: RegistrationValidation.address,
                ),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('cityField'),
                  controller: _cityController,
                  autovalidateMode: AutovalidateMode.onUserInteraction,
                  decoration: InputDecoration(labelText: l10n.city),
                  validator: RegistrationValidation.customerName,
                ),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('stateField'),
                  controller: _stateController,
                  autovalidateMode: AutovalidateMode.onUserInteraction,
                  decoration: InputDecoration(labelText: l10n.state),
                  validator: RegistrationValidation.customerName,
                ),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('cityPinField'),
                  controller: _pinController,
                  keyboardType: TextInputType.number,
                  autovalidateMode: AutovalidateMode.onUserInteraction,
                  decoration: InputDecoration(labelText: l10n.pinCode),
                  validator: RegistrationValidation.pinCode,
                ),
                const SizedBox(height: AppBrand.spaceLg),
                ElevatedButton(
                  onPressed: _submitting
                      ? null
                      : () async {
                    if (_formKey.currentState!.validate()) {
                      setState(() => _submitting = true);
                      try {
                        final result = await CustomerApi().completeRegistration(
                          registrationToken: widget.registrationToken,
                          fullName: _nameController.text,
                          shopName: _shopNameController.text,
                          shopAddress: _addressController.text,
                          city: _cityController.text,
                          state: _stateController.text,
                          pinCode: _pinController.text,
                          preferredLanguage:
                              Localizations.localeOf(context).languageCode,
                        );
                        if (!mounted) return;
                        if (result['status'] == 'APPROVED') {
                          Navigator.of(context).push(
                            MaterialPageRoute<void>(
                              builder: (_) =>
                                  const RegistrationCompletionScreen(),
                            ),
                          );
                        }
                      } on CustomerApiException catch (error) {
                        if (!mounted) return;
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(content: Text(error.message)),
                        );
                      } finally {
                        if (mounted) setState(() => _submitting = false);
                      }
                    }
                  },
                  child: Text(_submitting ? l10n.processing : l10n.submit),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class RegistrationCompletionScreen extends StatelessWidget {
  const RegistrationCompletionScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.registrationComplete)),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const SizedBox(height: AppBrand.spaceXl),
              const Icon(Icons.check_circle_outline, size: 64, color: AppBrand.approved),
              const SizedBox(height: AppBrand.spaceMd),
              Text(
                l10n.accountActive,
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.headlineMedium,
              ),
              const SizedBox(height: AppBrand.spaceMd),
              Text(l10n.registrationNotSubmitted, textAlign: TextAlign.center),
              const Spacer(),
              ElevatedButton(
                onPressed: () =>
                    Navigator.of(context).pushNamedAndRemoveUntil(
                      '/home',
                      (_) => false,
                    ),
                child: Text(l10n.continueText),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class CustomerHomeShell extends StatefulWidget {
  const CustomerHomeShell({super.key});

  @override
  State<CustomerHomeShell> createState() => _CustomerHomeShellState();
}

class _CustomerHomeShellState extends State<CustomerHomeShell> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final pages = [
      const CustomerHomePage(),
      const OrdersPage(),
      const AccountPage(),
    ];
    return Scaffold(
      body: pages[_index],
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (index) => setState(() => _index = index),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.home_outlined), selectedIcon: const Icon(Icons.home), label: l10n.home),
          NavigationDestination(icon: const Icon(Icons.receipt_long_outlined), selectedIcon: const Icon(Icons.receipt_long), label: l10n.orders),
          NavigationDestination(icon: const Icon(Icons.person_outline), selectedIcon: const Icon(Icons.person), label: l10n.account),
        ],
      ),
    );
  }
}

class CustomerHomePage extends StatelessWidget {
  const CustomerHomePage({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final entries = [
      (Icons.diamond_outlined, l10n.catalogue),
      (Icons.scale_outlined, l10n.rates),
      (Icons.auto_awesome_outlined, l10n.customRequest),
      (Icons.receipt_long_outlined, l10n.orders),
      (Icons.person_outline, l10n.account),
      (Icons.phone_outlined, l10n.contact),
    ];
    return Scaffold(
      appBar: AppBar(title: Text(l10n.appTitle)),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final columns = constraints.maxWidth > 600 ? 3 : 2;
            return GridView.builder(
              padding: const EdgeInsets.all(AppBrand.spaceMd),
              gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: columns,
                crossAxisSpacing: AppBrand.spaceMd,
                mainAxisSpacing: AppBrand.spaceMd,
                childAspectRatio: 1.12,
              ),
              itemCount: entries.length,
              itemBuilder: (context, index) {
                final entry = entries[index];
                return Card(
                  child: InkWell(
                    onTap: () => _openEntry(context, index),
                    borderRadius: BorderRadius.circular(AppBrand.radiusMd),
                    child: Padding(
                      padding: const EdgeInsets.all(AppBrand.spaceMd),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(entry.$1, size: 34, color: AppBrand.champagneDark),
                          const SizedBox(height: AppBrand.spaceSm),
                          Text(entry.$2, textAlign: TextAlign.center),
                        ],
                      ),
                    ),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }

  void _openEntry(BuildContext context, int index) {
    final l10n = AppLocalizations.of(context)!;
    final titles = [l10n.catalogue, l10n.rates, l10n.customRequest, l10n.orders, l10n.account, l10n.contact];
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => PlaceholderFeaturePage(title: titles[index], index: index),
      ),
    );
  }
}

class PlaceholderFeaturePage extends StatelessWidget {
  const PlaceholderFeaturePage({super.key, required this.title, required this.index});

  final String title;
  final int index;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    String body = l10n.noLiveRates;
    if (index == 1) body = l10n.ratesPlaceholder;
    if (index == 5) body = l10n.contactPlaceholder;
    if (index != 1 && index != 5) body = 'Foundation screen';
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.all(AppBrand.spaceLg),
            child: Text(body, textAlign: TextAlign.center),
          ),
        ),
      ),
    );
  }
}

class OrdersPage extends StatelessWidget {
  const OrdersPage({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.orders)),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(AppBrand.spaceLg),
                  child: Text(
                    l10n.orderBackendRequired,
                    textAlign: TextAlign.center,
                  ),
                ),
              ),
              const SizedBox(height: AppBrand.spaceMd),
              Expanded(
                child: ListView(
                  children: [
                    ListTile(
                      leading: const Icon(Icons.schedule, color: AppBrand.pending),
                      title: Text(l10n.orderStatusPendingReview),
                      subtitle: Text(l10n.orderDetails),
                    ),
                    ListTile(
                      leading: const Icon(Icons.verified_outlined, color: AppBrand.approved),
                      title: Text(l10n.orderStatusApproved),
                      subtitle: Text(l10n.orderDetails),
                    ),
                  ],
                ),
              ),
              ElevatedButton(
                onPressed: () {
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(content: Text(l10n.orderBackendRequired)),
                  );
                },
                child: Text(l10n.orderRequest),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class AccountPage extends StatelessWidget {
  const AccountPage({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.account)),
      body: ListView(
        padding: const EdgeInsets.all(AppBrand.spaceMd),
        children: [
          const ListTile(
            leading: Icon(Icons.person_outline),
            title: Text('Customer profile foundation'),
          ),
        ],
      ),
    );
  }
}
