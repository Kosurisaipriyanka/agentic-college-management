import 'package:flutter/material.dart';
import 'services/api_service.dart';
import 'student_dashboard.dart';
import 'parent_dashboard.dart';
import 'counsellor_dashboard.dart';
import 'hod_dashboard.dart';

void main() => runApp(const CollegeApp());

class CollegeApp extends StatelessWidget {
  const CollegeApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'College Management',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          useMaterial3: true,
          colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1D3557)),
          scaffoldBackgroundColor: const Color(0xFFF6F8FC),
          inputDecorationTheme: const InputDecorationTheme(
            border: OutlineInputBorder(),
          ),
        ),
        home: const LoginScreen(),
      );
}

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});
  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _userId = TextEditingController();
  final _password = TextEditingController();
  bool _loading = false;
  bool _hidePassword = true;
  String? _error;

  @override
  void dispose() {
    _userId.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _signIn() async {
    FocusScope.of(context).unfocus();
    if (!_formKey.currentState!.validate()) return;
    setState(() { _loading = true; _error = null; });
    try {
      final result = await ApiService.login(
        userId: _userId.text,
        password: _password.text,
      );
      if (!mounted) return;
      final role = (result['role'] ?? '').toString().toLowerCase();
      final mustChange = result['must_change_password'] == true;
      Navigator.of(context).pushReplacement(MaterialPageRoute(
        builder: (_) => mustChange
            ? ChangePasswordScreen(role: role)
            : (role == 'student' ? const StudentDashboardScreen() : role == 'parent' ? const ParentDashboardScreen() : role == 'counsellor' ? const CounsellorDashboardScreen() : role == 'hod' ? const HodDashboardScreen() : RoleDashboardScreen(role: role)),
      ));
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted) setState(() => _error =
          'Could not connect. Check the API URL and make sure FastAPI is running.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: Card(
                  elevation: 0,
                  child: Padding(
                    padding: const EdgeInsets.all(28),
                    child: Form(
                      key: _formKey,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          const CircleAvatar(
                            radius: 32,
                            child: Icon(Icons.school_rounded, size: 34),
                          ),
                          const SizedBox(height: 20),
                          Text('College Management',
                              textAlign: TextAlign.center,
                              style: Theme.of(context).textTheme.headlineSmall
                                  ?.copyWith(fontWeight: FontWeight.bold)),
                          const SizedBox(height: 8),
                          const Text('Sign in to open your dashboard',
                              textAlign: TextAlign.center),
                          const SizedBox(height: 28),
                          TextFormField(
                            controller: _userId,
                            textInputAction: TextInputAction.next,
                            decoration: const InputDecoration(
                              labelText: 'User ID',
                              prefixIcon: Icon(Icons.person_outline),
                            ),
                            validator: (v) => v == null || v.trim().isEmpty
                                ? 'Enter your user ID' : null,
                          ),
                          const SizedBox(height: 16),
                          TextFormField(
                            controller: _password,
                            obscureText: _hidePassword,
                            onFieldSubmitted: (_) => _signIn(),
                            decoration: InputDecoration(
                              labelText: 'Password',
                              prefixIcon: const Icon(Icons.lock_outline),
                              suffixIcon: IconButton(
                                onPressed: () => setState(
                                    () => _hidePassword = !_hidePassword),
                                icon: Icon(_hidePassword
                                    ? Icons.visibility_outlined
                                    : Icons.visibility_off_outlined),
                              ),
                            ),
                            validator: (v) => v == null || v.isEmpty
                                ? 'Enter your password' : null,
                          ),
                          if (_error != null) ...[
                            const SizedBox(height: 16),
                            Text(_error!, style: const TextStyle(color: Colors.red)),
                          ],
                          const SizedBox(height: 24),
                          FilledButton(
                            onPressed: _loading ? null : _signIn,
                            child: Padding(
                              padding: const EdgeInsets.symmetric(vertical: 14),
                              child: _loading
                                  ? const SizedBox(
                                      height: 20, width: 20,
                                      child: CircularProgressIndicator(strokeWidth: 2))
                                  : const Text('Sign in'),
                            ),
                          ),
                          const SizedBox(height: 12),
                          Text('Use the login details provided by your college.',
                              textAlign: TextAlign.center,
                              style: Theme.of(context).textTheme.bodySmall),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      );
}

class ChangePasswordScreen extends StatefulWidget {
  const ChangePasswordScreen({super.key, required this.role});
  final String role;
  @override
  State<ChangePasswordScreen> createState() => _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends State<ChangePasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _newPassword = TextEditingController();
  final _confirm = TextEditingController();
  bool _loading = false;
  String? _error;

  @override
  void dispose() {
    _current.dispose();
    _newPassword.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _change() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() { _loading = true; _error = null; });
    try {
      await ApiService.changePassword(
        currentPassword: _current.text,
        newPassword: _newPassword.text,
      );
      if (!mounted) return;
      Navigator.of(context).pushReplacement(MaterialPageRoute(
        builder: (_) => widget.role == 'student' ? const StudentDashboardScreen() : widget.role == 'parent' ? const ParentDashboardScreen() : widget.role == 'counsellor' ? const CounsellorDashboardScreen() : widget.role == 'hod' ? const HodDashboardScreen() : RoleDashboardScreen(role: widget.role),
      ));
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Could not change password. Try again.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Secure your account')),
        body: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Card(
                elevation: 0,
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        const Icon(Icons.shield_outlined, size: 48),
                        const SizedBox(height: 16),
                        Text('Change your temporary password',
                            textAlign: TextAlign.center,
                            style: Theme.of(context).textTheme.titleLarge),
                        const SizedBox(height: 8),
                        const Text('Use a new password with at least 12 characters.',
                            textAlign: TextAlign.center),
                        const SizedBox(height: 24),
                        TextFormField(
                          controller: _current,
                          obscureText: true,
                          decoration: const InputDecoration(labelText: 'Current password'),
                          validator: (v) => v == null || v.isEmpty
                              ? 'Enter current password' : null,
                        ),
                        const SizedBox(height: 16),
                        TextFormField(
                          controller: _newPassword,
                          obscureText: true,
                          decoration: const InputDecoration(labelText: 'New password'),
                          validator: (v) => v == null || v.length < 12
                              ? 'Use at least 12 characters' : null,
                        ),
                        const SizedBox(height: 16),
                        TextFormField(
                          controller: _confirm,
                          obscureText: true,
                          decoration: const InputDecoration(labelText: 'Confirm new password'),
                          validator: (v) => v != _newPassword.text
                              ? 'Passwords do not match' : null,
                        ),
                        if (_error != null) ...[
                          const SizedBox(height: 16),
                          Text(_error!, style: const TextStyle(color: Colors.red)),
                        ],
                        const SizedBox(height: 24),
                        FilledButton(
                          onPressed: _loading ? null : _change,
                          child: Text(_loading ? 'Updating...' : 'Change password'),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      );
}

class RoleDashboardScreen extends StatelessWidget {
  const RoleDashboardScreen({super.key, required this.role});
  final String role;

  String get title {
    switch (role) {
      case 'student': return 'Student Dashboard';
      case 'parent': return 'Parent Dashboard';
      case 'counsellor': return 'Counsellor Dashboard';
      case 'hod': return 'HOD Dashboard';
      default: return 'College Dashboard';
    }
  }

  String get description {
    switch (role) {
      case 'student': return 'Your attendance, academic progress, and alerts will appear here.';
      case 'parent': return 'View your linked student’s attendance and contact the counsellor.';
      case 'counsellor': return 'Review student concerns, counselling records, and messages.';
      case 'hod': return 'Review department summaries, attendance risk, and academic risk.';
      default: return 'Role-specific features will appear here.';
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(
          title: Text(title),
          actions: [
            IconButton(
              tooltip: 'Log out',
              icon: const Icon(Icons.logout),
              onPressed: () async {
                await ApiService.logout();
                if (!context.mounted) return;
                Navigator.of(context).pushAndRemoveUntil(
                  MaterialPageRoute(builder: (_) => const LoginScreen()),
                  (_) => false,
                );
              },
            ),
          ],
        ),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 560),
              child: Card(
                elevation: 0,
                child: Padding(
                  padding: const EdgeInsets.all(28),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.dashboard_customize_outlined, size: 56),
                      const SizedBox(height: 20),
                      Text('Welcome', style: Theme.of(context).textTheme.headlineSmall),
                      const SizedBox(height: 12),
                      Text(description, textAlign: TextAlign.center),
                      const SizedBox(height: 20),
                      const Text(
                        'Starter screen: the next step is connecting dashboard data to verified backend endpoints.',
                        textAlign: TextAlign.center,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      );
}
