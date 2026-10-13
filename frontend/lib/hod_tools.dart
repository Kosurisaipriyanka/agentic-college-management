import 'package:flutter/material.dart';
import 'api_service.dart';

class HodTools extends StatefulWidget {
  const HodTools({super.key});
  @override
  State<HodTools> createState() => _HodToolsState();
}

class _HodToolsState extends State<HodTools> {
  String role = 'student';
  String program = 'REGULAR';
  final userId = TextEditingController();
  final name = TextEditingController();
  final password = TextEditingController();
  final registration = TextEditingController();
  final creditStudent = TextEditingController();
  final credits = TextEditingController();
  final assignmentStudent = TextEditingController();
  final counsellorId = TextEditingController();

  @override
  void dispose() {
    userId.dispose(); name.dispose(); password.dispose(); registration.dispose();
    creditStudent.dispose(); credits.dispose(); assignmentStudent.dispose(); counsellorId.dispose();
    super.dispose();
  }

  void showMessage(String message) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> saveAccount() async {
    if (userId.text.trim().isEmpty || name.text.trim().isEmpty || password.text.length < 12) {
      showMessage('Enter user ID, name, and a password of at least 12 characters.'); return;
    }
    final body = <String, dynamic>{
      'role': role, 'user_id': userId.text.trim(), 'name': name.text.trim(), 'password': password.text
    };
    if (role != 'counsellor') body['registration_number'] = registration.text.trim();
    if (role == 'counsellor') body['department'] = 'Internet of Things';
    try {
      final result = await ApiService.instance.postJson('/hod/provision-account', body);
      password.clear();
      showMessage((result['message'] ?? 'Account saved').toString());
    } catch (e) { showMessage(e.toString().replaceFirst('Exception: ', '')); }
  }

  Future<void> saveCredits() async {
    final id = creditStudent.text.trim();
    final completed = int.tryParse(credits.text.trim());
    if (id.isEmpty || completed == null) { showMessage('Enter registration number and whole-number credits.'); return; }
    try {
      final result = await ApiService.instance.putJson('/credits/' + Uri.encodeComponent(id),
        {'program_type': program, 'completed_credits': completed});
      showMessage('Credits saved for ' + (result['student_id'] ?? id).toString());
    } catch (e) { showMessage(e.toString().replaceFirst('Exception: ', '')); }
  }

  Future<void> saveAssignment() async {
    if (assignmentStudent.text.trim().isEmpty || counsellorId.text.trim().isEmpty) {
      showMessage('Enter both verified IDs.'); return;
    }
    try {
      final result = await ApiService.instance.postJson('/hod/assign-counsellor', {
        'student_id': assignmentStudent.text.trim(),
        'counsellor_user_id': counsellorId.text.trim()
      });
      showMessage((result['message'] ?? 'Assignment saved').toString());
    } catch (e) { showMessage(e.toString().replaceFirst('Exception: ', '')); }
  }

  @override
  Widget build(BuildContext context) => Column(children: [
    Card(child: ExpansionTile(title: const Text('Provision / reset account'), subtitle: const Text('Use verified IDs; passwords are stored as hashes.'), children: [
      Padding(padding: const EdgeInsets.all(16), child: Column(children: [
        DropdownButtonFormField<String>(value: role, decoration: const InputDecoration(labelText: 'Account role'), items: const [
          DropdownMenuItem(value: 'student', child: Text('Student')),
          DropdownMenuItem(value: 'parent', child: Text('Parent')),
          DropdownMenuItem(value: 'counsellor', child: Text('Counsellor')),
        ], onChanged: (value) { if (value != null) setState(() => role = value); }),
        TextField(controller: userId, decoration: const InputDecoration(labelText: 'User ID (student = registration; parent = PAR_registration; counsellor = verified 4-digit ID)')),
        TextField(controller: name, decoration: const InputDecoration(labelText: 'Display name')),
        if (role != 'counsellor') TextField(controller: registration, decoration: const InputDecoration(labelText: 'Linked student registration number')),
        TextField(controller: password, obscureText: true, decoration: const InputDecoration(labelText: 'Password (minimum 12 characters)')),
        const SizedBox(height: 8), FilledButton(onPressed: saveAccount, child: const Text('Save account'))
      ]))
    ])),
    Card(child: ExpansionTile(title: const Text('Update degree credits'), children: [
      Padding(padding: const EdgeInsets.all(16), child: Column(children: [
        TextField(controller: creditStudent, decoration: const InputDecoration(labelText: 'Student registration number')),
        DropdownButtonFormField<String>(value: program, decoration: const InputDecoration(labelText: 'Program'), items: const [
          DropdownMenuItem(value: 'REGULAR', child: Text('Regular · 165 credits')),
          DropdownMenuItem(value: 'HONORS', child: Text('Honors · 185 credits')),
        ], onChanged: (value) { if (value != null) setState(() => program = value); }),
        TextField(controller: credits, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Verified completed credits')),
        const SizedBox(height: 8), FilledButton(onPressed: saveCredits, child: const Text('Save verified credits'))
      ]))
    ])),
    Card(child: ExpansionTile(title: const Text('Assign counsellor'), children: [
      Padding(padding: const EdgeInsets.all(16), child: Column(children: [
        TextField(controller: assignmentStudent, decoration: const InputDecoration(labelText: 'Student registration number')),
        TextField(controller: counsellorId, decoration: const InputDecoration(labelText: 'Verified counsellor employee ID')),
        const SizedBox(height: 8), FilledButton(onPressed: saveAssignment, child: const Text('Save assignment'))
      ]))
    ]))
  ]);
}
