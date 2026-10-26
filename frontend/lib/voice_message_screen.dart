import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:just_audio/just_audio.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

class VoiceMessageScreen extends StatefulWidget {
  const VoiceMessageScreen({super.key});

  @override
  State<VoiceMessageScreen> createState() => _VoiceMessageScreenState();
}

class _VoiceMessageScreenState extends State<VoiceMessageScreen> {
  static const String _baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );
  static const FlutterSecureStorage _storage = FlutterSecureStorage();
  final AudioRecorder _recorder = AudioRecorder();
  final AudioPlayer _player = AudioPlayer();

  List<Map<String, dynamic>> _contacts = [];
  List<Map<String, dynamic>> _received = [];
  List<Map<String, dynamic>> _sent = [];
  String? _selectedUserId;
  bool _loading = true;
  bool _recording = false;
  bool _uploading = false;
  int? _playingId;
  String? _error;
  String? _notice;
  String? _recordingPath;
  final Map<int, bool> _transcribing = {};

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  @override
  void dispose() {
    _recorder.dispose();
    _player.dispose();
    super.dispose();
  }

  Future<String> _token() async {
    final token = await _storage.read(key: 'access_token');
    if (token == null || token.isEmpty) {
      throw Exception('Your session expired. Please sign in again.');
    }
    return token;
  }

  Map<String, dynamic> _json(http.Response response) {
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
    if (data is! Map<String, dynamic>) {
      throw Exception('Unexpected server response.');
    }
    return data;
  }

  Future<void> _loadData() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final token = await _token();
      final headers = {'Authorization': 'Bearer $token'};
      final results = await Future.wait([
        http.get(Uri.parse('$_baseUrl/messages/contacts'), headers: headers),
        http.get(Uri.parse('$_baseUrl/voice-messages/received'), headers: headers),
        http.get(Uri.parse('$_baseUrl/voice-messages/sent'), headers: headers),
      ]);
      final contactsData = _json(results[0]);
      final receivedData = _json(results[1]);
      final sentData = _json(results[2]);
      if (!mounted) return;
      setState(() {
        _contacts = (contactsData['contacts'] as List<dynamic>? ?? [])
            .whereType<Map>()
            .map((item) => Map<String, dynamic>.from(item))
            .toList();
        _received = (receivedData['messages'] as List<dynamic>? ?? [])
            .whereType<Map>()
            .map((item) => Map<String, dynamic>.from(item))
            .toList();
        _sent = (sentData['messages'] as List<dynamic>? ?? [])
            .whereType<Map>()
            .map((item) => Map<String, dynamic>.from(item))
            .toList();
        if (_selectedUserId != null &&
            !_contacts.any((c) => c['user_id'].toString() == _selectedUserId)) {
          _selectedUserId = null;
        }
        _loading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = error.toString().replaceFirst('Exception: ', '');
      });
    }
  }

  Future<void> _startRecording() async {
    try {
      if (!await _recorder.hasPermission()) {
        throw Exception('Microphone permission was not granted.');
      }
      final directory = await getTemporaryDirectory();
      _recordingPath = '${directory.path}/voice_${DateTime.now().millisecondsSinceEpoch}.m4a';
      await _recorder.start(
        const RecordConfig(encoder: AudioEncoder.aacLc),
        path: _recordingPath!,
      );
      if (mounted) setState(() {
        _recording = true;
        _error = null;
        _notice = 'Recording… tap Stop when you finish.';
      });
    } catch (error) {
      if (mounted) setState(() => _error = error.toString().replaceFirst('Exception: ', ''));
    }
  }

  Future<void> _stopAndSend() async {
    final receiver = _selectedUserId;
    if (receiver == null) {
      setState(() => _error = 'Choose a parent or counsellor first.');
      return;
    }
    try {
      final path = await _recorder.stop();
      if (mounted) setState(() {
        _recording = false;
        _uploading = true;
        _notice = null;
        _error = null;
      });
      final actualPath = path ?? _recordingPath;
      if (actualPath == null || !await File(actualPath).exists()) {
        throw Exception('Recording file was not created. Please try again.');
      }
      final token = await _token();
      final request = http.MultipartRequest(
        'POST',
        Uri.parse('$_baseUrl/voice-messages/upload'),
      )
        ..headers['Authorization'] = 'Bearer $token'
        ..fields['receiver_user_id'] = receiver
        ..files.add(await http.MultipartFile.fromPath('audio_file', actualPath));
      final streamed = await request.send();
      final response = await http.Response.fromStream(streamed);
      _json(response);
      if (!mounted) return;
      setState(() => _notice = 'Voice message sent successfully.');
      await _loadData();
    } catch (error) {
      if (mounted) setState(() => _error = error.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() {
        _recording = false;
        _uploading = false;
      });
    }
  }

  Future<void> _playMessage(Map<String, dynamic> message) async {
    final id = int.tryParse(message['voice_message_id'].toString());
    if (id == null) return;
    try {
      if (_playingId == id && _player.playing) {
        await _player.pause();
        if (mounted) setState(() => _playingId = null);
        return;
      }
      final token = await _token();
      await _player.setUrl(
        '$_baseUrl/voice-messages/$id/audio',
        headers: {'Authorization': 'Bearer $token'},
      );
      if (mounted) setState(() => _playingId = id);
      await _player.play();
      if (mounted) setState(() => _playingId = null);
    } catch (error) {
      if (mounted) setState(() {
        _playingId = null;
        _error = error.toString().replaceFirst('Exception: ', '');
      });
    }
  }

  Future<void> _transcribe(Map<String, dynamic> message, String language) async {
    final id = int.tryParse(message['voice_message_id'].toString());
    if (id == null || _transcribing[id] == true) return;
    setState(() { _transcribing[id] = true; _error = null; _notice = null; });
    try {
      final token = await _token();
      final response = await http.post(Uri.parse('$_baseUrl/voice-messages/$id/transcribe?language=$language'), headers: {'Authorization': 'Bearer $token'});
      final data = _json(response);
      if (!mounted) return;
      setState(() { message['transcript'] = data['transcript']; _notice = 'Transcription completed. Please review it for accuracy.'; });
    } catch (error) {
      if (mounted) setState(() => _error = error.toString().replaceFirst('Exception: ', ''));
    } finally { if (mounted) setState(() => _transcribing.remove(id)); }
  }

  Future<void> _editTranscript(Map<String, dynamic> message) async {
    final id = int.tryParse(message['voice_message_id'].toString());
    if (id == null) return;
    final controller = TextEditingController(text: (message['transcript'] ?? '').toString());
    final updatedText = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Review transcript'),
        content: TextField(controller: controller, minLines: 3, maxLines: 8, maxLength: 5000, decoration: const InputDecoration(hintText: 'Correct any transcription mistakes', border: OutlineInputBorder())),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(dialogContext, controller.text.trim()), child: const Text('Save transcript')),
        ],
      ),
    );
    controller.dispose();
    if (updatedText == null || updatedText.trim().isEmpty) return;
    try {
      final token = await _token();
      final response = await http.put(Uri.parse('$_baseUrl/voice-messages/$id/transcript'), headers: {'Authorization': 'Bearer $token', 'Content-Type': 'application/json'}, body: jsonEncode({'transcript': updatedText.trim()}));
      final data = _json(response);
      if (!mounted) return;
      setState(() { message['transcript'] = data['transcript']; _notice = 'Transcript saved.'; _error = null; });
    } catch (error) {
      if (mounted) setState(() => _error = error.toString().replaceFirst('Exception: ', ''));
    }
  }
  Future<void> _sendTranscript(Map<String, dynamic> message) async {
    final id = int.tryParse(message['voice_message_id'].toString());
    if (id == null) return;
    try {
      final token = await _token();
      final response = await http.post(Uri.parse('$_baseUrl/voice-messages/$id/send-transcript'), headers: {'Authorization': 'Bearer $token'});
      _json(response);
      if (!mounted) return;
      setState(() { _notice = 'Reviewed transcript sent as a text message.'; _error = null; });
    } catch (error) {
      if (mounted) setState(() => _error = error.toString().replaceFirst('Exception: ', ''));
    }
  }
  String _formatDate(dynamic value) {
    final date = DateTime.tryParse(value?.toString() ?? '')?.toLocal();
    if (date == null) return '';
    final hour = date.hour % 12 == 0 ? 12 : date.hour % 12;
    final minute = date.minute.toString().padLeft(2, '0');
    return '${date.day}/${date.month}/${date.year} $hour:$minute ${date.hour >= 12 ? 'PM' : 'AM'}';
  }

  Widget _voiceCard(Map<String, dynamic> message, {required bool sent}) {
    final id = int.tryParse(message['voice_message_id'].toString());
    final otherUser = (sent ? message['receiver_user_id'] : message['sender_user_id'])?.toString() ?? 'Contact';
    final transcript = message['transcript']?.toString();
    return Card(
      child: ListTile(
        leading: IconButton(tooltip: _playingId == id ? 'Pause audio' : 'Play audio', onPressed: () => _playMessage(message), icon: Icon(_playingId == id ? Icons.pause_circle : Icons.play_circle)),
        title: Text(sent ? 'To $otherUser' : 'From $otherUser'),
        subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(_formatDate(message['sent_at'])),
          if (transcript != null && transcript.trim().isNotEmpty) Padding(padding: const EdgeInsets.only(top: 6), child: Text('Transcript: $transcript')),
          Wrap(spacing: 8, runSpacing: 4, children: [
            PopupMenuButton<String>(
              tooltip: 'Transcribe audio',
              onSelected: (language) => _transcribe(message, language),
              itemBuilder: (_) => const [PopupMenuItem(value: 'auto', child: Text('Detect language')), PopupMenuItem(value: 'en', child: Text('English')), PopupMenuItem(value: 'te', child: Text('Telugu'))],
              child: const Padding(padding: EdgeInsets.symmetric(vertical: 8, horizontal: 4), child: Row(mainAxisSize: MainAxisSize.min, children: [Icon(Icons.translate, size: 18), SizedBox(width: 4), Text('Transcribe')])),
            ),
            TextButton.icon(onPressed: transcript == null || transcript.trim().isEmpty ? null : () => _editTranscript(message), icon: const Icon(Icons.edit_note), label: const Text('Review')),
            if (sent) TextButton.icon(onPressed: transcript == null || transcript.trim().isEmpty ? null : () => _sendTranscript(message), icon: const Icon(Icons.send), label: const Text('Send transcript as text')),
          ]),
          if (_transcribing[id] == true) const LinearProgressIndicator(),
        ]),
      ),
    );
  }
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Voice Messages'),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: _loading || _uploading ? null : _loadData,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_error != null)
                  Card(
                    color: Theme.of(context).colorScheme.errorContainer,
                    child: Padding(
                      padding: const EdgeInsets.all(12),
                      child: Text(_error!),
                    ),
                  ),
                if (_notice != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text(_notice!, style: TextStyle(color: Theme.of(context).colorScheme.primary)),
                  ),
                Text('Send a voice message', style: Theme.of(context).textTheme.titleLarge),
                const SizedBox(height: 8),
                DropdownButtonFormField<String>(
                  key: ValueKey(_selectedUserId),
                  initialValue: _contacts.any((c) => c['user_id'].toString() == _selectedUserId)
                      ? _selectedUserId
                      : null,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Choose parent or counsellor',
                    border: OutlineInputBorder(),
                  ),
                  items: _contacts.map((contact) {
                    final id = contact['user_id'].toString();
                    final name = (contact['name'] ?? id).toString();
                    final role = (contact['role'] ?? '').toString();
                    return DropdownMenuItem(value: id, child: Text('$name ($role)', overflow: TextOverflow.ellipsis));
                  }).toList(),
                  onChanged: _recording || _uploading ? null : (id) => setState(() => _selectedUserId = id),
                ),
                const SizedBox(height: 12),
                if (_contacts.isEmpty)
                  const Text('No approved parent/counsellor contacts found for your department.')
                else
                  FilledButton.icon(
                    onPressed: _uploading
                        ? null
                        : _recording
                            ? _stopAndSend
                            : _selectedUserId == null
                                ? null
                                : _startRecording,
                    icon: _uploading
                        ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                        : Icon(_recording ? Icons.stop_circle_outlined : Icons.mic),
                    label: Text(_uploading ? 'Sending…' : _recording ? 'Stop and send recording' : 'Record voice message'),
                  ),
                const Divider(height: 32),
                Text('Your sent voice messages', style: Theme.of(context).textTheme.titleLarge),
                const SizedBox(height: 8),
                if (_sent.isEmpty) const Text('You have not sent any voice messages yet.')
                else ..._sent.map((message) => _voiceCard(message, sent: true)),
                const Divider(height: 32),
                Text('Received voice messages', style: Theme.of(context).textTheme.titleLarge),
                const SizedBox(height: 8),
                if (_received.isEmpty)
                  const Text('No voice messages received yet.')
                else
                  ..._received.map((message) => _voiceCard(message, sent: false)),
              ],
            ),
    );
  }
}
