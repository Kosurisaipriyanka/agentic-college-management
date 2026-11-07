import 'package:audio_session/audio_session.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'package:speech_to_text/speech_to_text.dart' as stt;
import 'package:audioplayers/audioplayers.dart';
import 'package:just_audio/just_audio.dart' as just_audio;
import 'api_service.dart';
import 'hod_tools.dart';
import 'agent_review.dart';
import 'voice_recording.dart';

void main() => runApp(const CollegeApp());

class CollegeApp extends StatelessWidget {
  const CollegeApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
      title: 'Agentic College Management',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF2457C5)),
        scaffoldBackgroundColor: const Color(0xFFF4F7FC),
        appBarTheme: const AppBarTheme(
          backgroundColor: Color(0xFF173B78),
          foregroundColor: Colors.white,
          centerTitle: false,
          elevation: 0,
        ),
        cardTheme: CardThemeData(
          color: Colors.white,
          elevation: 1,
          margin: const EdgeInsets.only(bottom: 12),
          shape:
              RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
        ),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: Colors.white,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(12),
            borderSide: const BorderSide(color: Color(0xFFDCE4F0)),
          ),
          contentPadding:
              const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        ),
      ),
      home: const LoginPage());
}

class LoginPage extends StatefulWidget {
  final Future<Map<String, dynamic>> Function(String, String)? onLogin;

  const LoginPage({super.key, this.onLogin});

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final id = TextEditingController();
  final password = TextEditingController();
  bool loading = false;
  String error = '';
  Future<void> login() async {
    setState(() {
      loading = true;
      error = '';
    });

    try {
      final result = await (widget.onLogin ?? ApiService.instance.login)(
        id.text.trim(),
        password.text,
      );

      if (!mounted) return;

      final availableRoles = (result['roles'] is List)
          ? (result['roles'] as List)
              .map((value) => value.toString().toLowerCase())
              .toSet()
              .toList()
          : [(result['role'] as String).toLowerCase()];
      final userId = id.text.trim();
      var role = (result['role'] as String).toLowerCase();

      if (availableRoles.length > 1 && result['must_change_password'] != true) {
        final selectedRole = await showDialog<String>(
          context: context,
          barrierDismissible: false,
          builder: (dialogContext) => AlertDialog(
            title: const Text('Choose dashboard'),
            content: const Text(
              'This account has more than one role. Which dashboard would you like to open?',
            ),
            actions: [
              if (availableRoles.contains('hod'))
                TextButton(
                  onPressed: () => Navigator.pop(dialogContext, 'hod'),
                  child: const Text('HOD Dashboard'),
                ),
              if (availableRoles.contains('counsellor'))
                FilledButton(
                  onPressed: () => Navigator.pop(dialogContext, 'counsellor'),
                  child: const Text('Counsellor Dashboard'),
                ),
            ],
          ),
        );
        if (!mounted || selectedRole == null) return;
        role = selectedRole;
      }

      if (result['must_change_password'] == true) {
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(
            builder: (_) => ChangePasswordPage(
              role: role,
              userId: userId,
              currentPassword: password.text,
            ),
          ),
        );
      } else {
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(
            builder: (_) => DashboardPage(
              role: role,
              userId: userId,
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          error = e.toString().replaceFirst('Exception: ', '');
        });
      }
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  void dispose() {
    id.dispose();
    password.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: Container(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFEAF0FF), Color(0xFFF7F8FC), Color(0xFFF1ECFF)],
            ),
          ),
          child: SafeArea(
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 430),
                child: SingleChildScrollView(
                  padding: const EdgeInsets.all(22),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Container(
                        padding: const EdgeInsets.fromLTRB(22, 28, 22, 26),
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [Color(0xFF173B78), Color(0xFF4B5ED7)],
                          ),
                          borderRadius: BorderRadius.circular(26),
                          boxShadow: const [
                            BoxShadow(
                              color: Color(0x22173B78),
                              blurRadius: 22,
                              offset: Offset(0, 10),
                            )
                          ],
                        ),
                        child: const Column(
                          children: [
                            CircleAvatar(
                              radius: 34,
                              backgroundColor: Color(0x33FFFFFF),
                              child: Icon(Icons.school_rounded,
                                  size: 38, color: Colors.white),
                            ),
                            SizedBox(height: 16),
                            Text(
                              'College Connect',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                  color: Colors.white,
                                  fontSize: 25,
                                  fontWeight: FontWeight.w800),
                            ),
                            SizedBox(height: 7),
                            Text(
                              'Attendance • Support • Student progress',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                  color: Color(0xFFDCE8FF), fontSize: 12),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 22),
                      Card(
                        margin: EdgeInsets.zero,
                        child: Padding(
                          padding: const EdgeInsets.all(20),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              const Text('Welcome back',
                                  style: TextStyle(
                                      fontSize: 22,
                                      fontWeight: FontWeight.w800,
                                      color: Color(0xFF172B4D))),
                              const SizedBox(height: 6),
                              const Text(
                                  'Sign in using the account provided by your college.',
                                  style: TextStyle(
                                      color: Color(0xFF64748B), height: 1.4)),
                              const SizedBox(height: 22),
                              TextField(
                                controller: id,
                                textInputAction: TextInputAction.next,
                                decoration: const InputDecoration(
                                  labelText: 'College user ID',
                                  prefixIcon: Icon(Icons.badge_outlined),
                                ),
                              ),
                              const SizedBox(height: 13),
                              TextField(
                                controller: password,
                                obscureText: true,
                                decoration: const InputDecoration(
                                  labelText: 'Password',
                                  prefixIcon: Icon(Icons.lock_outline_rounded),
                                ),
                                onSubmitted: (_) => login(),
                              ),
                              if (error.isNotEmpty)
                                Padding(
                                  padding: const EdgeInsets.only(top: 12),
                                  child: Text(error,
                                      style: const TextStyle(
                                          color: Color(0xFFB42318))),
                                ),
                              const SizedBox(height: 20),
                              SizedBox(
                                height: 50,
                                child: FilledButton.icon(
                                  onPressed: loading ? null : login,
                                  icon: loading
                                      ? const SizedBox(
                                          width: 18,
                                          height: 18,
                                          child: CircularProgressIndicator(
                                              strokeWidth: 2))
                                      : const Icon(Icons.login_rounded),
                                  label: Text(loading
                                      ? 'Signing in…'
                                      : 'Sign in securely'),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),
                      const Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.shield_outlined,
                              size: 16, color: Color(0xFF64748B)),
                          SizedBox(width: 6),
                          Flexible(
                            child: Text(
                              'Student • Parent • Counsellor • HOD',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                  fontSize: 12,
                                  color: Color(0xFF64748B),
                                  fontWeight: FontWeight.w600),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      const Text(
                        'Need access? Contact your college administrator to activate your account.',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                            fontSize: 12,
                            color: Color(0xFF64748B),
                            height: 1.4),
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

class ChangePasswordPage extends StatefulWidget {
  final String role;
  final String userId;
  final String currentPassword;

  const ChangePasswordPage({
    super.key,
    required this.role,
    required this.userId,
    required this.currentPassword,
  });

  @override
  State<ChangePasswordPage> createState() => _ChangePasswordPageState();
}

class _ChangePasswordPageState extends State<ChangePasswordPage> {
  final newPassword = TextEditingController();
  final confirmPassword = TextEditingController();

  bool loading = false;
  String error = '';

  Future<void> changePassword() async {
    final next = newPassword.text;
    final confirm = confirmPassword.text;

    if (next.length < 12) {
      setState(() => error = 'Password must be at least 12 characters.');
      return;
    }
    if (next != confirm) {
      setState(() => error = 'Passwords do not match.');
      return;
    }
    if (next == widget.currentPassword) {
      setState(() => error = 'Choose a different password.');
      return;
    }

    setState(() {
      loading = true;
      error = '';
    });

    try {
      await ApiService.instance.postJson('/auth/change-password', {
        'current_password': widget.currentPassword,
        'new_password': next,
      });

      if (!mounted) return;
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(
          builder: (_) => DashboardPage(
            role: widget.role,
            userId: widget.userId,
          ),
        ),
      );
    } catch (e) {
      if (mounted) {
        setState(() {
          error = e.toString().replaceFirst('Exception: ', '');
        });
      }
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  void dispose() {
    newPassword.dispose();
    confirmPassword.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Change your password')),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Icon(Icons.lock_reset, size: 64),
                const SizedBox(height: 16),
                const Text(
                  'Set a new password',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                const Text(
                  'For your security, change your temporary password before continuing. Use at least 12 characters.',
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 24),
                TextField(
                  controller: newPassword,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'New password',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: confirmPassword,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'Confirm new password',
                    border: OutlineInputBorder(),
                  ),
                  onSubmitted: (_) {
                    if (!loading) changePassword();
                  },
                ),
                if (error.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  Text(error, style: const TextStyle(color: Colors.red)),
                ],
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: loading ? null : changePassword,
                  child: loading
                      ? const SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text('Change password and continue'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class DashboardPage extends StatefulWidget {
  final String role;
  final String userId;
  const DashboardPage({super.key, required this.role, required this.userId});
  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  Map<String, dynamic>? data;
  bool loading = true;
  String error = '';
  final messageReceiver = TextEditingController();
  final messageText = TextEditingController();
  String importReport = '';
  String rosterReport = '';
  List<Map<String, dynamic>> receivedMessages = [];
  bool messagesLoading = false;
  final speech = stt.SpeechToText();
  bool listening = false;
  final recorder = VoiceRecording();
  final player = AudioPlayer();
  final androidPlayer = just_audio.AudioPlayer();
  RecordedVoice? recordedVoice;
  bool recordingVoice = false;
  bool voiceLoading = false;
  List<Map<String, dynamic>> receivedVoiceMessages = [];

  String get endpoint {
    if (widget.role == 'student') return '/student/dashboard';
    if (widget.role == 'parent') return '/parent/dashboard';
    if (widget.role == 'counsellor') return '/counsellor/dashboard';
    if (widget.role == 'hod') return '/hod/dashboard';
    return '/auth/me';
  }

  @override
  void initState() {
    super.initState();
    load();
  }

  @override
  void dispose() {
    messageReceiver.dispose();
    messageText.dispose();
    recorder.dispose();
    player.dispose();
    androidPlayer.dispose();
    super.dispose();
  }

  Future<void> load() async {
    setState(() {
      loading = true;
      error = '';
    });
    try {
      final d = await ApiService.instance.getJson(endpoint);
      if (mounted) setState(() => data = d);
    } catch (e) {
      if (mounted)
        setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> logout() async {
    await ApiService.instance.logout();
    if (mounted)
      Navigator.pushAndRemoveUntil(context,
          MaterialPageRoute(builder: (_) => const LoginPage()), (_) => false);
  }

  void notice(String s) {
    if (mounted)
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s)));
  }

  Future<void> uploadAttendance() async {
    final picked = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['csv', 'xlsx'],
    );
    if (picked.isEmpty) return;
    try {
      final file = picked.first;
      final bytes = await file.readAsBytes();
      final result =
          await ApiService.instance.uploadAttendance(file.name, bytes);
      final errors = (result['errors'] as List?)
              ?.map((e) => e.toString())
              .take(5)
              .join('\n') ??
          '';
      setState(() => importReport = 'File: ' +
          (result['filename'] ?? '').toString() +
          '\nRows: ' +
          (result['total_rows'] ?? 0).toString() +
          ' · Created: ' +
          (result['created'] ?? 0).toString() +
          ' · Updated: ' +
          (result['updated'] ?? 0).toString() +
          ' · Skipped: ' +
          (result['skipped'] ?? 0).toString() +
          (errors.isEmpty ? '' : '\nFirst row errors:\n' + errors));
      notice('Attendance import finished.');
      await load();
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Future<void> speechInput(TextEditingController target) async {
    final available = await speech.initialize();
    if (!available) {
      notice('Speech recognition is not available on this device.');
      return;
    }
    setState(() => listening = true);
    await speech.listen(
        localeId: 'te_IN',
        onResult: (r) => setState(() => target.text = r.recognizedWords));
  }

  Widget creditCard() {
    final value = data?['credits'];
    if (value is! Map) return const SizedBox.shrink();
    if (value['status'] != 'VERIFIED')
      return const Card(
          child: ListTile(
              leading: Icon(Icons.info_outline),
              title: Text('Degree credits pending verification'),
              subtitle: Text(
                  'The college must verify your program and completed credits.')));
    final p = ((value['progress_percentage'] as num).toDouble() / 100)
        .clamp(0.0, 1.0);
    return Card(
        child: Padding(
            padding: const EdgeInsets.all(16),
            child:
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(
                  'Degree credit progress · ' +
                      value['program_type'].toString(),
                  style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(height: 8),
              LinearProgressIndicator(value: p),
              const SizedBox(height: 8),
              Text(value['completed_credits'].toString() +
                  ' / ' +
                  value['required_credits'].toString() +
                  ' credits · ' +
                  value['remaining_credits'].toString() +
                  ' remaining')
            ])));
  }

  Widget attendanceCards() {
    final raw = data?['subjects'];
    if (raw is! List) return const SizedBox.shrink();
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('Subject-wise attendance',
          style: Theme.of(context).textTheme.titleLarge),
      ...raw.whereType<Map>().map((item) {
        final s = Map<String, dynamic>.from(item);
        final p = (s['attendance_percentage'] as num?)?.toDouble() ?? 0;
        final color = p >= 85
            ? Colors.green
            : p >= 75
                ? Colors.orange
                : Colors.red;
        return Card(
            child: ListTile(
                leading: Icon(Icons.menu_book, color: color),
                title: Text(
                    (s['subject_name'] ?? s['subject_code'] ?? 'Subject')
                        .toString()),
                subtitle: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(p.toStringAsFixed(1) +
                          '% · ' +
                          (s['status'] ?? '').toString()),
                      Text((s['classes_attended'] ?? '—').toString() +
                          ' attended / ' +
                          (s['classes_conducted'] ?? '—').toString() +
                          ' conducted'),
                      const SizedBox(height: 5),
                      LinearProgressIndicator(
                          value: (p / 100).clamp(0.0, 1.0), color: color)
                    ])));
      })
    ]);
  }

  Future<void> uploadRoster(String endpoint) async {
    final picked = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['csv', 'xlsx'],
    );
    if (picked.isEmpty) return;
    try {
      final file = picked.first;
      final bytes = await file.readAsBytes();
      final result =
          await ApiService.instance.uploadRoster(endpoint, file.name, bytes);
      final errors = (result['errors'] as List?)
              ?.map((e) => e.toString())
              .take(5)
              .join('\n') ??
          '';
      setState(() => rosterReport = 'File: ' +
          (result['filename'] ?? '').toString() +
          '\nRows: ' +
          (result['total_rows'] ?? 0).toString() +
          ' · Created: ' +
          (result['created'] ?? 0).toString() +
          ' · Updated: ' +
          (result['updated'] ?? 0).toString() +
          ' · Skipped: ' +
          (result['skipped'] ?? 0).toString() +
          (errors.isEmpty ? '' : '\nFirst row errors:\n' + errors));
      await load();
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Widget rosterImporter() {
    if (widget.role != 'hod') return const SizedBox.shrink();
    return Card(
        child: ExpansionTile(
            title: const Text('Import student and subject rosters'),
            children: [
          Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Text(
                        'Student file columns: student_uni_id, name, year. New accounts are locked until passwords are set by the HOD.'),
                    OutlinedButton.icon(
                        onPressed: () => uploadRoster('/hod/import-students'),
                        icon: const Icon(Icons.people),
                        label: const Text('Import student roster')),
                    const SizedBox(height: 8),
                    const Text(
                        'Subject file columns: coursecode, course_name, year. Use verified course names from the ERP.'),
                    OutlinedButton.icon(
                        onPressed: () => uploadRoster('/hod/import-subjects'),
                        icon: const Icon(Icons.menu_book),
                        label: const Text('Import subject roster')),
                  ]))
        ]));
  }

  Widget attendanceImporter() {
    if (widget.role != 'hod') return const SizedBox.shrink();
    return Card(
        child: Padding(
            padding: const EdgeInsets.all(16),
            child:
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Import ERP attendance',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              const Text(
                  'Choose one course CSV or XLSX file downloaded from the ERP. Review the report after import.'),
              FilledButton.icon(
                  onPressed: uploadAttendance,
                  icon: const Icon(Icons.upload_file),
                  label: const Text('Upload attendance file')),
              if (importReport.isNotEmpty)
                Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text(importReport)),
              if (rosterReport.isNotEmpty)
                Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text(rosterReport))
            ])));
  }

  Future<void> sendTextMessage() async {
    if (messageReceiver.text.trim().isEmpty ||
        messageText.text.trim().isEmpty) {
      notice('Enter the recipient user ID and a message.');
      return;
    }
    try {
      await ApiService.instance.postJson('/messages/send', {
        'receiver_user_id': messageReceiver.text.trim(),
        'message': messageText.text.trim()
      });
      messageText.clear();
      notice('Message sent.');
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Future<void> loadMessages() async {
    setState(() => messagesLoading = true);
    try {
      final result = await ApiService.instance.getJson('/messages/received');
      final raw = result['messages'];
      if (mounted)
        setState(() => receivedMessages = raw is List
            ? raw
                .whereType<Map>()
                .map((m) => Map<String, dynamic>.from(m))
                .toList()
            : []);
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => messagesLoading = false);
    }
  }

  Widget messageInbox() {
    if (widget.role != 'parent' && widget.role != 'counsellor')
      return const SizedBox.shrink();
    return Card(
        child: ExpansionTile(
            title: const Text('Received messages'),
            subtitle: Text(receivedMessages.length.toString() + ' loaded'),
            children: [
          Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: OutlinedButton.icon(
                  onPressed: messagesLoading ? null : loadMessages,
                  icon: const Icon(Icons.refresh),
                  label: Text(messagesLoading ? 'Loading…' : 'Refresh inbox'))),
          if (receivedMessages.isEmpty)
            const Padding(
                padding: EdgeInsets.all(12),
                child: Text('Tap refresh to load messages.')),
          ...receivedMessages.map((message) => ListTile(
                leading: const Icon(Icons.message),
                title: Text((message['sender_user_id'] ?? 'Sender').toString()),
                subtitle: Text((message['message'] ?? '').toString()),
                trailing: Text(
                    (message['sent_at'] ?? '').toString().split('T').first),
              ))
        ]));
  }

  Future<void> startVoiceRecording() async {
    try {
      await recorder.start();
      if (mounted)
        setState(() {
          recordingVoice = true;
          recordedVoice = null;
        });
    } catch (e) {
      notice('Could not start recording: ' + e.toString());
    }
  }

  Future<void> stopVoiceRecording() async {
    try {
      final result = await recorder.stop();
      if (!mounted) return;
      setState(() {
        recordingVoice = false;
        recordedVoice = result;
      });
      notice('Voice recording ready to send.');
    } catch (e) {
      notice('Could not stop recording: ' + e.toString());
    }
  }

  Future<void> sendVoiceRecording() async {
    final recording = recordedVoice;
    if (messageReceiver.text.trim().isEmpty || recording == null) {
      notice('Enter recipient user ID and record a voice message first.');
      return;
    }
    try {
      await ApiService.instance.uploadVoice(
        messageReceiver.text.trim(),
        recording.bytes,
        filename: recording.filename,
      );
      if (mounted) setState(() => recordedVoice = null);
      notice('Voice message sent.');
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Future<void> loadVoiceMessages() async {
    setState(() => voiceLoading = true);
    try {
      final result =
          await ApiService.instance.getJson('/voice-messages/received');
      final raw = result['messages'];
      if (mounted)
        setState(() => receivedVoiceMessages = raw is List
            ? raw
                .whereType<Map>()
                .map((m) => Map<String, dynamic>.from(m))
                .toList()
            : []);
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => voiceLoading = false);
    }
  }

  Future<void> playVoice(Map<String, dynamic> voice) async {
    try {
      final url = (voice['audio_url'] ?? '').toString();
      if (url.isEmpty) {
        notice('Audio URL is missing.');
        return;
      }
      final audio = await ApiService.instance.getAudio(url);
      if (defaultTargetPlatform == TargetPlatform.android) {
        final session = await AudioSession.instance;
        await session.configure(const AudioSessionConfiguration.speech());
        await androidPlayer.setVolume(1);
        await androidPlayer.setAudioSource(
          just_audio.AudioSource.uri(audio.dataUri),
        );
        await androidPlayer.play();
      } else {
        await player.play(
          BytesSource(audio.bytes, mimeType: audio.mimeType),
          volume: 1,
          mode: PlayerMode.mediaPlayer,
          ctx: AudioContextConfig(
            route: AudioContextConfigRoute.system,
            focus: AudioContextConfigFocus.gain,
          ).build(),
        );
      }
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Future<void> transcribeVoice(Map<String, dynamic> voice) async {
    final id = voice['voice_message_id'];
    if (id == null) return;
    try {
      await ApiService.instance.postJson(
          '/voice-messages/' + id.toString() + '/transcribe?language=te', {});
      await loadVoiceMessages();
      notice('Telugu transcription completed. Please review the transcript.');
    } catch (e) {
      notice(e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Widget voiceMessagesWidget() {
    if (widget.role != 'parent' && widget.role != 'counsellor')
      return const SizedBox.shrink();
    return Card(
        child: ExpansionTile(
            title: const Text('Voice messages'),
            subtitle: const Text(
                'Record, send, play, or transcribe Telugu voice notes'),
            children: [
          Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    LayoutBuilder(builder: (context, constraints) {
                      final recordButton = OutlinedButton.icon(
                        onPressed: recordingVoice
                            ? stopVoiceRecording
                            : startVoiceRecording,
                        icon: Icon(recordingVoice ? Icons.stop : Icons.mic),
                        label: Text(recordingVoice
                            ? 'Stop recording'
                            : 'Start recording'),
                      );
                      final sendButton = FilledButton.icon(
                        onPressed:
                            recordedVoice == null ? null : sendVoiceRecording,
                        icon: const Icon(Icons.send),
                        label: const Text('Send voice'),
                      );
                      if (constraints.maxWidth < 380) {
                        return Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [recordButton, sendButton],
                        );
                      }
                      return Row(children: [
                        Expanded(child: recordButton),
                        const SizedBox(width: 8),
                        Expanded(child: sendButton),
                      ]);
                    }),
                    if (recordedVoice != null)
                      Text('Recording ready: ${recordedVoice!.filename}'),
                    OutlinedButton.icon(
                        onPressed: voiceLoading ? null : loadVoiceMessages,
                        icon: const Icon(Icons.refresh),
                        label: Text(voiceLoading
                            ? 'Loading…'
                            : 'Refresh received voice')),
                    ...receivedVoiceMessages.map((voice) => ListTile(
                        leading: const Icon(Icons.audio_file),
                        title: Text(
                            (voice['sender_user_id'] ?? 'Sender').toString()),
                        subtitle: Text(
                            (voice['transcript'] ?? 'No transcript yet')
                                .toString()),
                        trailing: Wrap(spacing: 2, children: [
                          IconButton(
                              tooltip: 'Play voice',
                              onPressed: () => playVoice(voice),
                              icon: const Icon(Icons.play_arrow)),
                          IconButton(
                              tooltip: 'Transcribe Telugu',
                              onPressed: () => transcribeVoice(voice),
                              icon: const Icon(Icons.translate))
                        ])))
                  ]))
        ]));
  }

  Widget messagingComposer() {
    if (widget.role != 'parent' && widget.role != 'counsellor')
      return const SizedBox.shrink();
    return Card(
        child: Padding(
            padding: const EdgeInsets.all(16),
            child:
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Messages', style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              TextField(
                  controller: messageReceiver,
                  decoration: const InputDecoration(
                      labelText: 'Recipient user ID',
                      border: OutlineInputBorder())),
              const SizedBox(height: 8),
              TextField(
                  controller: messageText,
                  maxLines: 4,
                  decoration: InputDecoration(
                      labelText: 'Type your message',
                      border: const OutlineInputBorder(),
                      suffixIcon: IconButton(
                          tooltip: 'Speak Telugu message',
                          onPressed: listening
                              ? () async {
                                  await speech.stop();
                                  setState(() => listening = false);
                                }
                              : () => speechInput(messageText),
                          icon: Icon(listening ? Icons.mic : Icons.mic_none)))),
              const SizedBox(height: 8),
              FilledButton.icon(
                  onPressed: sendTextMessage,
                  icon: const Icon(Icons.send),
                  label: const Text('Send message')),
              const SizedBox(height: 4),
              const Text(
                  'Speech input uses Telugu (India). Your device must support speech recognition.')
            ])));
  }

  Widget staffList() {
    final raw = data?['students'];
    if (raw is! List) return const SizedBox.shrink();
    final students =
        raw.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(widget.role == 'hod' ? 'IoT students' : 'Assigned students',
              style: Theme.of(context)
                  .textTheme
                  .titleMedium
                  ?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          if (students.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: Text(
                  'No student records available yet. Import the verified roster to get started.'),
            ),
          ...students.map((s) {
            final name = (s['name'] ?? 'Student').toString();
            final id =
                (s['student_id'] ?? s['student_uni_id'] ?? '').toString();
            final year = (s['year'] ?? '-').toString();
            final attendance = s['overall_attendance'];
            final pct = attendance is num ? attendance.toDouble() : null;
            final status = pct == null
                ? 'NOT AVAILABLE'
                : pct >= 85
                    ? 'GOOD'
                    : pct >= 75
                        ? 'NEEDS ATTENTION'
                        : 'ALERT';
            final color = pct == null
                ? const Color(0xFF64748B)
                : pct >= 85
                    ? const Color(0xFF16804A)
                    : pct >= 75
                        ? const Color(0xFFB86A08)
                        : const Color(0xFFC62828);
            final subtitle = [
              if (id.isNotEmpty) id,
              'Year ' + year,
              if (pct != null) pct.toStringAsFixed(1) + '% attendance'
            ].join('  ·  ');
            final avatar = CircleAvatar(
              backgroundColor: const Color(0xFFE5EDFF),
              foregroundColor: const Color(0xFF2457C5),
              child: Text(name.isNotEmpty ? name[0].toUpperCase() : 'S'),
            );
            final statusBadge = Container(
              constraints: const BoxConstraints(maxWidth: 125),
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
              decoration: BoxDecoration(
                color: color.withValues(alpha: 0.10),
                borderRadius: BorderRadius.circular(20),
              ),
              child: Text(status,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                      color: color, fontSize: 10, fontWeight: FontWeight.w800)),
            );
            return Container(
              margin: const EdgeInsets.only(top: 8),
              decoration: BoxDecoration(
                color: const Color(0xFFF8FAFE),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: const Color(0xFFE6ECF5)),
              ),
              child: LayoutBuilder(builder: (context, constraints) {
                if (constraints.maxWidth < 400) {
                  return Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(children: [
                          avatar,
                          const SizedBox(width: 12),
                          Expanded(
                              child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(name,
                                  style: const TextStyle(
                                      fontWeight: FontWeight.w600)),
                              const SizedBox(height: 4),
                              Text(subtitle),
                            ],
                          )),
                        ]),
                        const SizedBox(height: 8),
                        Align(
                            alignment: Alignment.centerRight,
                            child: statusBadge),
                      ],
                    ),
                  );
                }
                return ListTile(
                  leading: avatar,
                  title: Text(name,
                      style: const TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: Text(subtitle),
                  ),
                  trailing: statusBadge,
                );
              }),
            );
          }),
        ]),
      ),
    );
  }

  Widget riskDetailsWidget() {
    if (widget.role != 'hod') return const SizedBox.shrink();
    final rawRisks = data?['risk_students'];
    final risks = rawRisks is List
        ? rawRisks
            .whereType<Map>()
            .map((e) => Map<String, dynamic>.from(e))
            .toList()
        : <Map<String, dynamic>>[];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      sectionHeading(
          'Students needing attention',
          'Students with verified attendance below 75%',
          Icons.warning_amber_rounded),
      Card(
          child: Padding(
        padding: const EdgeInsets.all(12),
        child: risks.isEmpty
            ? const Text(
                'No students are currently below 75% based on imported attendance.')
            : Column(
                children: risks.map((s) {
                final name = (s['name'] ?? 'Student').toString();
                final id = (s['student_id'] ?? '').toString();
                final pct = (s['attendance'] as num?)?.toDouble();
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const CircleAvatar(
                      backgroundColor: Color(0xFFFCE7E7),
                      child: Icon(Icons.warning_amber_rounded,
                          color: Color(0xFFC62828))),
                  title: Text(name,
                      style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text(
                      '${id.isEmpty ? 'Registration unavailable' : id} · Year ${s['year'] ?? '-'}'),
                  trailing: Text(
                      pct == null ? '—' : '${pct.toStringAsFixed(1)}%',
                      style: const TextStyle(
                          color: Color(0xFFC62828),
                          fontWeight: FontWeight.w800)),
                );
              }).toList()),
      )),
    ]);
  }

  Widget sectionHeading(String title, String subtitle, IconData icon) =>
      Padding(
        padding: const EdgeInsets.fromLTRB(4, 14, 4, 8),
        child: Row(children: [
          Container(
              width: 40,
              height: 40,
              decoration: BoxDecoration(
                  color: const Color(0xFFE5EDFF),
                  borderRadius: BorderRadius.circular(12)),
              child: Icon(icon, color: const Color(0xFF2457C5))),
          const SizedBox(width: 12),
          Expanded(
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                Text(title,
                    style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w800,
                        color: Color(0xFF172B4D))),
                const SizedBox(height: 2),
                Text(subtitle,
                    style: const TextStyle(
                        fontSize: 12, color: Color(0xFF64748B))),
              ])),
        ]),
      );

  Widget hodOverview() {
    if (widget.role != 'hod') return const SizedBox.shrink();
    final rawStudents = data?['students'];
    final students = rawStudents is List
        ? rawStudents
            .whereType<Map>()
            .map((e) => Map<String, dynamic>.from(e))
            .toList()
        : <Map<String, dynamic>>[];
    final total = (data?['total_students'] as num?)?.toInt() ?? students.length;
    final risks = data?['risk_students'];
    final alertCount = risks is List ? risks.length : 0;
    final years = <int, List<Map<String, dynamic>>>{
      for (var year = 1; year <= 4; year++) year: []
    };
    for (final student in students) {
      final year = int.tryParse((student['year'] ?? '').toString());
      if (year != null && years.containsKey(year)) years[year]!.add(student);
    }
    Widget metric(String label, String value, IconData icon, Color color) =>
        Expanded(
          child: Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
                color: color.withValues(alpha: 0.08),
                borderRadius: BorderRadius.circular(16)),
            child:
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Icon(icon, color: color, size: 22),
              const SizedBox(height: 10),
              Text(value,
                  style: const TextStyle(
                      fontSize: 22, fontWeight: FontWeight.w800)),
              const SizedBox(height: 3),
              Text(label,
                  style: const TextStyle(
                      fontSize: 11, fontWeight: FontWeight.w600),
                  maxLines: 2),
            ]),
          ),
        );
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      sectionHeading('Department overview', 'A quick view of student records',
          Icons.dashboard_outlined),
      Row(children: [
        metric('Total students', total.toString(), Icons.groups_2_outlined,
            const Color(0xFF2457C5)),
        const SizedBox(width: 10),
        metric('Below 75%', alertCount.toString(), Icons.warning_amber_rounded,
            const Color(0xFFC62828)),
      ]),
      const SizedBox(height: 14),
      const Text('Students by year',
          style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w800,
              color: Color(0xFF172B4D))),
      const SizedBox(height: 8),
      Wrap(spacing: 8, runSpacing: 8, children: [
        for (var year = 1; year <= 4; year++)
          Container(
            width: 145,
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: const Color(0xFFE2E8F0))),
            child:
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Year $year',
                  style: const TextStyle(
                      fontWeight: FontWeight.w700, color: Color(0xFF2457C5))),
              const SizedBox(height: 6),
              Text('${years[year]!.length} students',
                  style: const TextStyle(
                      fontSize: 18, fontWeight: FontWeight.w800)),
              Text(
                  '${years[year]!.where((s) => s['overall_attendance'] is num).length} with attendance data',
                  style:
                      const TextStyle(fontSize: 11, color: Color(0xFF64748B))),
            ]),
          ),
      ]),
      const SizedBox(height: 8),
      const Text(
          'Attendance status is calculated from imported class counts. Students without imported attendance remain marked as not available; they are not treated as 0% attendance.',
          style:
              TextStyle(fontSize: 11, color: Color(0xFF64748B), height: 1.35)),
    ]);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
      appBar: AppBar(
          title: Text(widget.role == 'hod'
              ? 'HOD Dashboard'
              : widget.role[0].toUpperCase() +
                  widget.role.substring(1) +
                  ' Dashboard'),
          actions: [
            IconButton(
                tooltip: 'Refresh dashboard',
                onPressed: load,
                icon: const Icon(Icons.refresh)),
            IconButton(
                tooltip: 'Sign out',
                onPressed: logout,
                icon: const Icon(Icons.logout))
          ]),
      body: loading
          ? const Center(child: CircularProgressIndicator())
          : error.isNotEmpty
              ? Center(
                  child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(mainAxisSize: MainAxisSize.min, children: [
                        Text(error, textAlign: TextAlign.center),
                        const SizedBox(height: 12),
                        FilledButton(
                            onPressed: load, child: const Text('Try again'))
                      ])))
              : RefreshIndicator(
                  onRefresh: load,
                  child: ListView(
                      padding: MediaQuery.sizeOf(context).width < 400
                          ? const EdgeInsets.fromLTRB(12, 8, 12, 24)
                          : const EdgeInsets.fromLTRB(16, 8, 16, 28),
                      children: [
                        Container(
                          width: double.infinity,
                          padding: MediaQuery.sizeOf(context).width < 400
                              ? const EdgeInsets.fromLTRB(16, 18, 16, 18)
                              : const EdgeInsets.fromLTRB(20, 20, 20, 22),
                          decoration: BoxDecoration(
                            gradient: const LinearGradient(
                              begin: Alignment.topLeft,
                              end: Alignment.bottomRight,
                              colors: [
                                Color(0xFF173B78),
                                Color(0xFF3159C9),
                                Color(0xFF6656CE)
                              ],
                            ),
                            borderRadius: BorderRadius.circular(24),
                            boxShadow: const [
                              BoxShadow(
                                color: Color(0x1F173B78),
                                blurRadius: 18,
                                offset: Offset(0, 8),
                              )
                            ],
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(children: [
                                Container(
                                  width: 48,
                                  height: 48,
                                  decoration: BoxDecoration(
                                    color: Colors.white.withValues(alpha: 0.16),
                                    borderRadius: BorderRadius.circular(15),
                                    border: Border.all(
                                        color: Colors.white
                                            .withValues(alpha: 0.18)),
                                  ),
                                  child: Icon(
                                    widget.role == 'student'
                                        ? Icons.school_rounded
                                        : widget.role == 'parent'
                                            ? Icons.family_restroom_rounded
                                            : widget.role == 'counsellor'
                                                ? Icons.support_agent_rounded
                                                : Icons
                                                    .admin_panel_settings_rounded,
                                    color: Colors.white,
                                    size: 27,
                                  ),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                    child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      widget.role == 'hod'
                                          ? 'Department portal'
                                          : widget.role == 'counsellor'
                                              ? 'Counsellor portal'
                                              : widget.role == 'parent'
                                                  ? 'Parent portal'
                                                  : 'Student portal',
                                      style: const TextStyle(
                                          color: Color(0xFFDCE8FF),
                                          fontSize: 12,
                                          fontWeight: FontWeight.w600),
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      (data?['name'] ??
                                              data?['student_name'] ??
                                              data?['hod'] ??
                                              data?['counsellor'] ??
                                              widget.userId)
                                          .toString(),
                                      maxLines: 2,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(
                                          color: Colors.white,
                                          fontSize: 18,
                                          fontWeight: FontWeight.w800),
                                    ),
                                  ],
                                )),
                                Container(
                                  padding: const EdgeInsets.symmetric(
                                      horizontal: 10, vertical: 6),
                                  decoration: BoxDecoration(
                                      color:
                                          Colors.white.withValues(alpha: 0.16),
                                      borderRadius: BorderRadius.circular(20)),
                                  child: Text(widget.role.toUpperCase(),
                                      style: const TextStyle(
                                          color: Colors.white,
                                          fontSize: 10,
                                          fontWeight: FontWeight.w800)),
                                ),
                              ]),
                              const SizedBox(height: 18),
                              Text(
                                widget.role == 'student'
                                    ? 'Your attendance and progress, all in one place.'
                                    : widget.role == 'parent'
                                        ? 'Stay connected with your student and college support team.'
                                        : widget.role == 'counsellor'
                                            ? 'Support assigned students and stay connected with parents.'
                                            : 'Review attendance trends and manage verified college records.',
                                style: const TextStyle(
                                    color: Colors.white,
                                    fontSize: 13,
                                    height: 1.4),
                              ),
                              const SizedBox(height: 14),
                              Row(children: [
                                const Icon(Icons.verified_user_outlined,
                                    size: 15, color: Color(0xFFDCE8FF)),
                                const SizedBox(width: 6),
                                Expanded(
                                    child: Text(
                                        'Signed in · Account ' + widget.userId,
                                        style: const TextStyle(
                                            color: Color(0xFFDCE8FF),
                                            fontSize: 11))),
                                if (data?['student_id'] != null)
                                  Flexible(
                                      child: Text(
                                          'ID: ' +
                                              data!['student_id'].toString(),
                                          overflow: TextOverflow.ellipsis,
                                          style: const TextStyle(
                                              color: Color(0xFFDCE8FF),
                                              fontSize: 11))),
                              ]),
                            ],
                          ),
                        ),
                        const SizedBox(height: 6),
                        hodOverview(),
                        riskDetailsWidget(),
                        if (data?['overall_attendance'] is num)
                          Card(
                              child: ListTile(
                                  leading: const Icon(Icons.fact_check,
                                      color: Color(0xFF2457C5)),
                                  title: const Text('Overall attendance',
                                      style: TextStyle(
                                          fontWeight: FontWeight.w700)),
                                  subtitle: Text(
                                      (data!['overall_attendance'] as num)
                                              .toStringAsFixed(2) +
                                          '% · ' +
                                          (data?['overall_status'] ?? '')
                                              .toString()))),
                        if (widget.role != 'hod') creditCard(),
                        if (widget.role != 'hod' &&
                            ((data?['subjects'] as List?)?.isNotEmpty ?? false))
                          sectionHeading(
                              'Attendance',
                              'Subject-wise attendance summary',
                              Icons.fact_check_outlined),
                        attendanceCards(),
                        if (widget.role == 'hod' || widget.role == 'counsellor')
                          sectionHeading(
                              'Students',
                              'Browse available student records',
                              Icons.groups_outlined),
                        if (widget.role == 'hod' || widget.role == 'counsellor')
                          staffList(),
                        if (widget.role == 'hod' || widget.role == 'counsellor')
                          const AgentReviewWidget(),
                        if (widget.role == 'hod')
                          sectionHeading(
                              'Data management',
                              'Import verified college records',
                              Icons.upload_file_outlined),
                        rosterImporter(),
                        attendanceImporter(),
                        if (widget.role == 'hod') const HodTools(),
                        if (widget.role == 'counsellor')
                          sectionHeading(
                              'Parent communication',
                              'Send text and voice updates securely',
                              Icons.forum_outlined),
                        messagingComposer(),
                        messageInbox(),
                        voiceMessagesWidget(),
                        const SizedBox(height: 12),
                        const Text(
                            'GOOD ≥85%  ·  NEEDS ATTENTION 75–84.99%  ·  ALERT <75%',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                                fontSize: 11,
                                color: Color(0xFF64748B),
                                fontWeight: FontWeight.w600))
                      ])));
}
