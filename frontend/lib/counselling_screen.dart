import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class CounsellingScreen extends StatefulWidget {
  const CounsellingScreen({
    super.key,
    required this.studentId,
    required this.studentName,
  });

  final String studentId;
  final String studentName;

  @override
  State<CounsellingScreen> createState() => _CounsellingScreenState();
}

class _CounsellingScreenState extends State<CounsellingScreen> {
  static const String _baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );
  static const FlutterSecureStorage _storage = FlutterSecureStorage();

  final _formKey = GlobalKey<FormState>();
  final _parentName = TextEditingController();
  final _reason = TextEditingController();
  final _notes = TextEditingController();

  List<Map<String, dynamic>> _records = [];
  bool _loadingHistory = true;
  bool _saving = false;
  bool _followUp = false;
  String? _error;
  String? _success;

  @override
  void initState() {
    super.initState();
    _loadHistory();
  }

  @override
  void dispose() {
    _parentName.dispose();
    _reason.dispose();
    _notes.dispose();
    super.dispose();
  }

  Future<Map<String, String>> _headers() async {
    final token = await _storage.read(key: 'access_token');
    if (token == null || token.isEmpty) {
      throw Exception('Your session expired. Please sign in again.');
    }
    return {
      'Authorization': 'Bearer $token',
      'Content-Type': 'application/json',
    };
  }

  dynamic _decode(http.Response response) {
    dynamic data;
    try {
      data = jsonDecode(response.body);
    } catch (_) {
      throw Exception('The server returned an unreadable response.');
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final detail = data is Map ? data['detail'] : null;
      throw Exception(detail?.toString() ?? 'Request failed (${response.statusCode}).');
    }
    return data;
  }

  Future<void> _loadHistory() async {
    setState(() {
      _loadingHistory = true;
      _error = null;
    });
    try {
      final response = await http.get(
        Uri.parse('$_baseUrl/counselling/student/${Uri.encodeComponent(widget.studentId)}'),
        headers: await _headers(),
      );
      final data = _decode(response) as Map<String, dynamic>;
      final records = (data['records'] as List<dynamic>? ?? [])
          .whereType<Map>()
          .map((record) => Map<String, dynamic>.from(record))
          .toList();
      if (!mounted) return;
      setState(() {
        _records = records;
        _loadingHistory = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _loadingHistory = false;
        _error = error.toString().replaceFirst('Exception: ', '');
      });
    }
  }

  Future<void> _saveRecord() async {
    if (!_formKey.currentState!.validate() || _saving) return;
    setState(() {
      _saving = true;
      _error = null;
      _success = null;
    });
    try {
      final response = await http.post(
        Uri.parse('$_baseUrl/counselling/record'),
        headers: await _headers(),
        body: jsonEncode({
          'student_id': widget.studentId,
          'parent_name': _parentName.text.trim(),
          'reason': _reason.text.trim(),
          'notes': _notes.text.trim(),
          'follow_up_required': _followUp ? 'YES' : 'NO',
        }),
      );
      final data = _decode(response) as Map<String, dynamic>;
      _parentName.clear();
      _reason.clear();
      _notes.clear();
      setState(() {
        _followUp = false;
        _success = (data['message'] ?? 'Counselling record saved.').toString();
      });
      await _loadHistory();
    } catch (error) {
      if (mounted) {
        setState(() {
          _error = error.toString().replaceFirst('Exception: ', '');
        });
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  String _date(dynamic value) {
    if (value == null) return 'Date unavailable';
    final parsed = DateTime.tryParse(value.toString())?.toLocal();
    if (parsed == null) return value.toString();
    return '${parsed.day.toString().padLeft(2, '0')}/${parsed.month.toString().padLeft(2, '0')}/${parsed.year}';
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(
          title: const Text('Counselling Records'),
          actions: [
            IconButton(
              tooltip: 'Refresh history',
              onPressed: _loadingHistory ? null : _loadHistory,
              icon: const Icon(Icons.refresh),
            ),
          ],
        ),
        body: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Card(
              child: ListTile(
                leading: const CircleAvatar(child: Icon(Icons.school_outlined)),
                title: Text(widget.studentName),
                subtitle: Text('Student ID: ${widget.studentId}'),
              ),
            ),
            const SizedBox(height: 12),
            Text('Add meeting record', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 8),
            Form(
              key: _formKey,
              child: Column(
                children: [
                  TextFormField(
                    controller: _parentName,
                    decoration: const InputDecoration(labelText: 'Parent name'),
                    validator: (value) => value == null || value.trim().isEmpty
                        ? 'Enter parent name'
                        : null,
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: _reason,
                    decoration: const InputDecoration(labelText: 'Meeting reason'),
                    maxLines: 2,
                    validator: (value) => value == null || value.trim().isEmpty
                        ? 'Enter the reason'
                        : null,
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: _notes,
                    decoration: const InputDecoration(labelText: 'Meeting notes'),
                    minLines: 2,
                    maxLines: 5,
                  ),
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    value: _followUp,
                    onChanged: (value) => setState(() => _followUp = value ?? false),
                    title: const Text('Follow-up is required'),
                    controlAffinity: ListTileControlAffinity.leading,
                  ),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton.icon(
                      onPressed: _saving ? null : _saveRecord,
                      icon: _saving
                          ? const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.save_outlined),
                      label: Text(_saving ? 'Saving...' : 'Save counselling record'),
                    ),
                  ),
                ],
              ),
            ),
            if (_success != null) ...[
              const SizedBox(height: 8),
              Text(_success!, style: const TextStyle(color: Colors.green)),
            ],
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
            ],
            const SizedBox(height: 24),
            Text('Previous meetings', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 8),
            if (_loadingHistory)
              const Center(child: Padding(
                padding: EdgeInsets.all(20),
                child: CircularProgressIndicator(),
              ))
            else if (_records.isEmpty)
              const Card(child: Padding(
                padding: EdgeInsets.all(16),
                child: Text('No counselling records found for this student yet.'),
              ))
            else
              ..._records.map((record) => Card(
                    child: ExpansionTile(
                      leading: Icon(
                        record['follow_up_required'] == 'YES'
                            ? Icons.event_repeat
                            : Icons.history,
                      ),
                      title: Text((record['reason'] ?? 'Meeting').toString()),
                      subtitle: Text('${_date(record['meeting_date'])} • Parent: ${record['parent_name'] ?? '-'}'),
                      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                      children: [
                        Align(
                          alignment: Alignment.centerLeft,
                          child: Text((record['notes'] ?? '').toString().isEmpty
                              ? 'No notes added.'
                              : (record['notes'] ?? '').toString()),
                        ),
                        const SizedBox(height: 8),
                        Align(
                          alignment: Alignment.centerLeft,
                          child: Text('Follow-up: ${record['follow_up_required'] ?? 'NO'}'),
                        ),
                      ],
                    ),
                  )),
          ],
        ),
      );
}
