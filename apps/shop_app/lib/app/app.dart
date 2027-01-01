import 'package:brand_ui/brand_ui.dart';
import 'package:flutter/material.dart';
import 'package:shop_app/l10n/app_localizations.dart';

class ShopLoginScreen extends StatefulWidget {
  const ShopLoginScreen({super.key, required this.onLocaleChanged});

  final ValueChanged<Locale> onLocaleChanged;

  @override
  State<ShopLoginScreen> createState() => _ShopLoginScreenState();
}

class _ShopLoginScreenState extends State<ShopLoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _identifier = TextEditingController();
  final _password = TextEditingController();

  @override
  void dispose() {
    _identifier.dispose();
    _password.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const BrandLogo(height: 150),
                const SizedBox(height: AppBrand.spaceLg),
                Text(l10n.login, style: Theme.of(context).textTheme.headlineMedium),
                const SizedBox(height: AppBrand.spaceSm),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: () => widget.onLocaleChanged(const Locale('en')),
                        child: const Text('English'),
                      ),
                    ),
                    const SizedBox(width: AppBrand.spaceSm),
                    Expanded(
                      child: OutlinedButton(
                        onPressed: () => widget.onLocaleChanged(const Locale('hi')),
                        child: const Text('हिन्दी'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('shopIdentifier'),
                  controller: _identifier,
                  decoration: InputDecoration(labelText: l10n.identifier),
                  validator: (value) =>
                      (value?.trim().isNotEmpty ?? false) ? null : l10n.requiredField,
                ),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('shopPassword'),
                  controller: _password,
                  obscureText: true,
                  autofillHints: const [AutofillHints.password],
                  decoration: InputDecoration(labelText: l10n.password),
                  validator: (value) =>
                      (value?.isNotEmpty ?? false) ? null : l10n.requiredField,
                ),
                const SizedBox(height: AppBrand.spaceLg),
                ElevatedButton(
                  onPressed: () {
                    if (_formKey.currentState!.validate()) {
                      Navigator.of(context).pushNamed('/mfa');
                    }
                  },
                  child: Text(l10n.continueText),
                ),
                const SizedBox(height: AppBrand.spaceMd),
                Text(l10n.foundationOnly, textAlign: TextAlign.center),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class MfaScreen extends StatefulWidget {
  const MfaScreen({super.key});

  @override
  State<MfaScreen> createState() => _MfaScreenState();
}

class _MfaScreenState extends State<MfaScreen> {
  final _formKey = GlobalKey<FormState>();
  final _code = TextEditingController();

  @override
  void dispose() {
    _code.dispose();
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
                Text(l10n.mfa, style: Theme.of(context).textTheme.headlineMedium),
                const SizedBox(height: AppBrand.spaceMd),
                TextFormField(
                  key: const Key('mfaCode'),
                  controller: _code,
                  keyboardType: TextInputType.number,
                  obscureText: true,
                  maxLength: 6,
                  autofillHints: const [AutofillHints.oneTimeCode],
                  decoration: InputDecoration(labelText: l10n.mfaHint),
                  validator: (value) =>
                      (value?.length == 6) ? null : l10n.mfaInvalid,
                ),
                const SizedBox(height: AppBrand.spaceLg),
                ElevatedButton(
                  onPressed: () {
                    if (_formKey.currentState!.validate()) {
                      Navigator.of(context).pushReplacementNamed('/dashboard');
                    }
                  },
                  child: Text(l10n.verify),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class ShopDashboardScreen extends StatelessWidget {
  const ShopDashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final entries = [
      (Icons.person_search_outlined, l10n.customers, l10n.customerApproval),
      (Icons.diamond_outlined, l10n.catalogue, l10n.catalogueManagement),
      (Icons.receipt_long_outlined, l10n.orders, l10n.orderManagement),
      (Icons.precision_manufacturing_outlined, l10n.production, l10n.productionTracking),
      (Icons.hexagon_outlined, l10n.goldLedger, l10n.goldLedgerManagement),
      (Icons.circle_outlined, l10n.silverLedger, l10n.silverLedgerManagement),
      (Icons.groups_outlined, l10n.staff, l10n.staffManagement),
    ];

    return Scaffold(
      appBar: AppBar(title: Text(l10n.dashboard)),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final columns = constraints.maxWidth > 720 ? 3 : 2;
            return GridView.builder(
              padding: const EdgeInsets.all(AppBrand.spaceMd),
              gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: columns,
                crossAxisSpacing: AppBrand.spaceMd,
                mainAxisSpacing: AppBrand.spaceMd,
                childAspectRatio: 1.08,
              ),
              itemCount: entries.length,
              itemBuilder: (context, index) {
                final entry = entries[index];
                return Card(
                  child: InkWell(
                    onTap: () => Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => index == 0
                            ? const CustomerManagementScreen()
                            : ShopFoundationPage(
                                title: entry.$2,
                                description: entry.$3,
                              ),
                      ),
                    ),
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
}

enum CustomerRecordState { loading, disconnected, error }

class CustomerManagementScreen extends StatefulWidget {
  const CustomerManagementScreen({
    super.key,
    this.initialState = CustomerRecordState.loading,
  });

  final CustomerRecordState initialState;

  @override
  State<CustomerManagementScreen> createState() =>
      _CustomerManagementScreenState();
}

class _CustomerManagementScreenState
    extends State<CustomerManagementScreen> {
  final _search = TextEditingController();
  late CustomerRecordState _state;

  @override
  void initState() {
    super.initState();
    _state = widget.initialState;
    if (_state == CustomerRecordState.loading) {
      Future<void>.delayed(const Duration(milliseconds: 300), () {
        if (mounted) {
          setState(() => _state = CustomerRecordState.disconnected);
        }
      });
    }
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.customerManagement)),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppBrand.spaceMd),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextField(
                key: const Key('customerSearch'),
                controller: _search,
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(
                  labelText: l10n.customerSearch,
                  prefixIcon: const Icon(Icons.search),
                ),
              ),
              const SizedBox(height: AppBrand.spaceMd),
              Expanded(child: _buildState(context, l10n)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildState(BuildContext context, AppLocalizations l10n) {
    if (_state == CustomerRecordState.loading) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const CircularProgressIndicator(),
            const SizedBox(height: AppBrand.spaceMd),
            Text(l10n.customerLoading),
          ],
        ),
      );
    }

    if (_state == CustomerRecordState.error) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.cloud_off_outlined, size: 48),
            const SizedBox(height: AppBrand.spaceMd),
            Text(l10n.customerNotConnected, textAlign: TextAlign.center),
            const SizedBox(height: AppBrand.spaceMd),
            OutlinedButton(
              onPressed: () =>
                  setState(() => _state = CustomerRecordState.loading),
              child: Text(l10n.customerRetry),
            ),
          ],
        ),
      );
    }

    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.people_outline, size: 48, color: AppBrand.slate),
          const SizedBox(height: AppBrand.spaceMd),
          Text(l10n.customerEmpty, style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: AppBrand.spaceSm),
          Text(l10n.customerNotConnected, textAlign: TextAlign.center),
        ],
      ),
    );
  }
}

class ShopFoundationPage extends StatelessWidget {
  const ShopFoundationPage({super.key, required this.title, required this.description});

  final String title;
  final String description;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppBrand.spaceLg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(AppBrand.spaceLg),
                  child: Text(description, style: Theme.of(context).textTheme.titleLarge),
                ),
              ),
              const SizedBox(height: AppBrand.spaceMd),
              Text(l10n.noActions),
              const Spacer(),
              OutlinedButton(
                onPressed: () => Navigator.of(context).pop(),
                child: Text(l10n.logout),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
