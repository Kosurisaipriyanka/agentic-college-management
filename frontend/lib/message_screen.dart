import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class MessageScreen extends StatefulWidget {
  const MessageScreen({super.key});

  @override
  State<MessageScreen> createState() => _MessageScreenState();
}

class _MessageScreenState extends State<MessageScreen> {
  static const String _baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );
  static const FlutterSecureStorage _storage = FlutterSecureStorage();

  final TextEditingController _messageController = TextEditingController();
  List<Map<String, dynamic>> _contacts = [];
  List<Map<String, dynamic>> _messages = [];
  String? _selectedUserId;
  String? _selectedName;
  String? _error;
  bool _loadingContacts = true;
  bool _loadingConversation = false;
  bool _sending = false;

  @override
  void initState() {
    super.initState();
    _loadContacts();
  }

  @override
  void dispose() {
    _messageController.dispose();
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

  Future<void> _loadContacts() async {
    setState(() {
      _loadingContacts = true;
      _error = null;
    });
    try {
      final response = await http.get(
        Uri.parse('$_baseUrl/messages/contacts'),
        headers: await _headers(),
      );
      final data = _decode(response) as Map<String, dynamic>;
      final items = (data['contacts'] as List<dynamic>? ?? [])
          .whereType<Map>()
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
      if (!mounted) return;
      setState(() {
        _contacts = items;
        _loadingContacts = false;
      });
      if (_selectedUserId != null &&
          !_contacts.any((item) => item['user_id'] == _selectedUserId)) {
        setState(() {
          _selectedUserId = null;
          _selectedName = null;
          _messages = [];
        });
      }
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _loadingContacts = false;
        _error = error.toString().replaceFirst('Exception: ', '');
      });
    }
  }

  Future<void> _selectContact(Map<String, dynamic> contact) async {
    final id = contact['user_id']?.toString();
    if (id == null || id.isEmpty) return;
    setState(() {
      _selectedUserId = id;
      _selectedName = (contact['name'] ?? id).toString();
      _messages = [];
    });
    await _loadConversation();
  }

  Future<void> _loadConversation() async {
    final id = _selectedUserId;
    if (id == null) return;
    setState(() {
      _loadingConversation = true;
      _error = null;
    });
    try {
      final response = await http.get(
        Uri.parse('$_baseUrl/messages/conversation/${Uri.encodeComponent(id)}'),
        headers: await _headers(),
      );
      final data = _decode(response) as Map<String, dynamic>;
      final items = (data['messages'] as List<dynamic>? ?? [])
          .whereType<Map>()
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
      if (!mounted || _selectedUserId != id) return;
      setState(() {
        _messages = items;
        _loadingConversation = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _loadingConversation = false;
        _error = error.toString().replaceFirst('Exception: ', '');
      });
    }
  }

  Future<void> _sendMessage() async {
    final text = _messageController.text.trim();
    final receiver = _selectedUserId;
    if (receiver == null || text.isEmpty || _sending) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      final response = await http.post(
        Uri.parse('$_baseUrl/messages/send'),
        headers: await _headers(),
        body: jsonEncode({'receiver_user_id': receiver, 'message': text}),
      );
      _decode(response);
      _messageController.clear();
      await _loadConversation();
    } catch (error) {
      if (mounted) {
        setState(() {
          _error = error.toString().replaceFirst('Exception: ', '');
        });
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  String _formatDate(dynamic value) {
    if (value == null) return '';
    final date = DateTime.tryParse(value.toString())?.toLocal();
    if (date == null) return value.toString();
    final hour = date.hour % 12 == 0 ? 12 : date.hour % 12;
    final minute = date.minute.toString().padLeft(2, '0');
    final period = date.hour >= 12 ? 'PM' : 'AM';
    return '${date.day}/${date.month}/${date.year} $hour:$minute $period';
  }

  @override
  Widget build(BuildContext context) {
    final selectedId = _selectedUserId;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Messages'),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: _loadingContacts ? null : _loadContacts,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: Column(
        children: [
          if (_error != null)
            Material(
              color: Theme.of(context).colorScheme.errorContainer,
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Row(
                  children: [
                    const Icon(Icons.error_outline),
                    const SizedBox(width: 8),
                    Expanded(child: Text(_error!)),
                    IconButton(
                      tooltip: 'Dismiss',
                      onPressed: () => setState(() => _error = null),
                      icon: const Icon(Icons.close),
                    ),
                  ],
                ),
              ),
            ),
          if (_loadingContacts)
            const LinearProgressIndicator()
          else if (_contacts.isEmpty)
            const Padding(
              padding: EdgeInsets.all(20),
              child: Text('No approved parent/counsellor contacts were found for your department.'),
            )
          else
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
              child: DropdownButtonFormField<String>(
                key: ValueKey(selectedId),
                initialValue: _contacts.any((c) => c['user_id'] == selectedId)
                    ? selectedId
                    : null,
                isExpanded: true,
                decoration: const InputDecoration(
                  labelText: 'Choose parent or counsellor',
                  prefixIcon: Icon(Icons.person_outline),
                ),
                items: _contacts.map((contact) {
                  final id = contact['user_id'].toString();
                  final name = (contact['name'] ?? id).toString();
                  final role = (contact['role'] ?? '').toString();
                  final student = contact['student_name']?.toString();
                  final suffix = student == null || student.isEmpty
                      ? role
                      : '$role • $student';
                  return DropdownMenuItem<String>(
                    value: id,
                    child: Text('$name ($suffix)', overflow: TextOverflow.ellipsis),
                  );
                }).toList(),
                onChanged: (id) {
                  if (id == null) return;
                  final contact = _contacts.firstWhere(
                    (item) => item['user_id'].toString() == id,
                  );
                  _selectContact(contact);
                },
              ),
            ),
          if (_selectedName != null)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      'Conversation with $_selectedName',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ),
                  IconButton(
                    tooltip: 'Refresh conversation',
                    onPressed: _loadingConversation ? null : _loadConversation,
                    icon: const Icon(Icons.sync),
                  ),
                ],
              ),
            ),
          Expanded(
            child: selectedId == null
                ? const Center(child: Text('Choose a contact to view messages.'))
                : _loadingConversation && _messages.isEmpty
                    ? const Center(child: CircularProgressIndicator())
                    : _messages.isEmpty
                        ? const Center(child: Text('No messages yet. Start the conversation below.'))
                        : ListView.builder(
                            padding: const EdgeInsets.all(12),
                            itemCount: _messages.length,
                            itemBuilder: (context, index) {
                              final item = _messages[index];
                              final mine = item['sender_user_id']?.toString() != selectedId;
                              return Align(
                                alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
                                child: ConstrainedBox(
                                  constraints: BoxConstraints(
                                    maxWidth: MediaQuery.of(context).size.width * 0.78,
                                  ),
                                  child: Card(
                                    color: mine
                                        ? Theme.of(context).colorScheme.primaryContainer
                                        : Theme.of(context).colorScheme.surfaceContainerHighest,
                                    child: Padding(
                                      padding: const EdgeInsets.all(12),
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Text((item['message'] ?? '').toString()),
                                          const SizedBox(height: 4),
                                          Text(
                                            _formatDate(item['sent_at']),
                                            style: Theme.of(context).textTheme.labelSmall,
                                          ),
                                        ],
                                      ),
                                    ),
                                  ),
                                ),
                              );
                            },
                          ),
          ),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(
                    child: TextField(
                      controller: _messageController,
                      enabled: selectedId != null && !_sending,
                      minLines: 1,
                      maxLines: 4,
                      textCapitalization: TextCapitalization.sentences,
                      decoration: const InputDecoration(
                        hintText: 'Write a message...',
                      ),
                      onSubmitted: (_) => _sendMessage(),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    tooltip: 'Send message',
                    onPressed: selectedId == null || _sending ? null : _sendMessage,
                    icon: _sending
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.send),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
