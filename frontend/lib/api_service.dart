import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class ApiService {
  ApiService._();
  static final instance = ApiService._();
  static const configuredBaseUrl = String.fromEnvironment('API_BASE_URL');
  static String get baseUrl => configuredBaseUrl.isNotEmpty
      ? configuredBaseUrl
      : defaultTargetPlatform == TargetPlatform.android
          ? 'http://10.0.2.2:8000'
          : 'http://127.0.0.1:8000';
  static const storage = FlutterSecureStorage();
  String? _token;

  Future<void> _storeAccessToken(String token) async {
    _token = token;
    await storage.write(key: 'access_token', value: token);
  }

  Future<Map<String, dynamic>> login(String id, String password) async {
    final response = await http.post(Uri.parse(baseUrl + '/auth/login'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'user_id': id, 'password': password}));
    final data = _decode(response);
    final token = data['access_token'] as String?;
    if (token == null) throw Exception('No access token returned.');
    await _storeAccessToken(token);
    await storage.write(key: 'role', value: data['role'] as String? ?? '');
    await storage.write(key: 'user_id', value: id);
    return data;
  }

  Future<Map<String, dynamic>> getJson(String path) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final response = await http.get(Uri.parse(baseUrl + path),
        headers: {'Authorization': 'Bearer ' + _token!});
    return _decode(response);
  }

  Future<Map<String, dynamic>> postJson(
      String path, Map<String, dynamic> body) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final response = await http.post(Uri.parse(baseUrl + path),
        headers: {
          'Authorization': 'Bearer ' + _token!,
          'Content-Type': 'application/json'
        },
        body: jsonEncode(body));
    final data = _decode(response);
    final refreshedToken = data['access_token'];
    if (path == '/auth/change-password' && refreshedToken is String) {
      await _storeAccessToken(refreshedToken);
    }
    return data;
  }

  Future<Map<String, dynamic>> putJson(
      String path, Map<String, dynamic> body) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final response = await http.put(Uri.parse(baseUrl + path),
        headers: {
          'Authorization': 'Bearer ' + _token!,
          'Content-Type': 'application/json'
        },
        body: jsonEncode(body));
    return _decode(response);
  }

  Future<Map<String, dynamic>> uploadAttendance(
      String filename, Uint8List bytes) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final req = http.MultipartRequest(
        'POST', Uri.parse(baseUrl + '/attendance/upload'));
    req.headers['Authorization'] = 'Bearer ' + _token!;
    req.files
        .add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    return _decode(await http.Response.fromStream(await req.send()));
  }

  Future<Map<String, dynamic>> uploadRoster(
      String path, String filename, Uint8List bytes) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final req = http.MultipartRequest('POST', Uri.parse(baseUrl + path));
    req.headers['Authorization'] = 'Bearer ' + _token!;
    req.files
        .add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    return _decode(await http.Response.fromStream(await req.send()));
  }

  Future<Map<String, dynamic>> uploadVoice(
    String receiver,
    Uint8List audio, {
    required String filename,
  }) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final req = http.MultipartRequest(
        'POST', Uri.parse(baseUrl + '/voice-messages/upload'));
    req.headers['Authorization'] = 'Bearer ' + _token!;
    req.fields['receiver_user_id'] = receiver;
    req.files.add(http.MultipartFile.fromBytes(
      'audio_file',
      audio,
      filename: filename,
    ));
    return _decode(await http.Response.fromStream(await req.send()));
  }

  Future<AudioMessageData> getAudio(String path) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final requestUri = Uri.parse(path);
    final response = await http.get(
      requestUri.hasScheme ? requestUri : Uri.parse(baseUrl + path),
      headers: {'Authorization': 'Bearer ' + _token!},
    );
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw Exception('Could not load audio.');
    }
    if (response.bodyBytes.isEmpty) {
      throw Exception('The audio response was empty.');
    }

    final declaredContentType =
        response.headers['content-type']?.split(';').first.trim().toLowerCase();
    final contentType = declaredContentType == 'video/webm'
        ? 'audio/webm'
        : declaredContentType;
    final mimeType = contentType == 'application/octet-stream'
        ? _audioMimeTypeFromDisposition(
            response.headers['content-disposition'],
          )
        : contentType;
    if (mimeType == null || !mimeType.startsWith('audio/')) {
      throw Exception('The server returned a non-audio response.');
    }
    return AudioMessageData(bytes: response.bodyBytes, mimeType: mimeType);
  }

  String? _audioMimeTypeFromDisposition(String? disposition) {
    final filename = RegExp(
      r'''filename\*?=(?:UTF-8'')?"?([^";]+)''',
      caseSensitive: false,
    ).firstMatch(disposition ?? '')?.group(1);
    if (filename == null) return null;
    switch (filename.split('.').last.toLowerCase()) {
      case 'm4a':
      case 'mp4':
        return 'audio/mp4';
      case 'mp3':
        return 'audio/mpeg';
      case 'wav':
        return 'audio/wav';
      case 'ogg':
      case 'opus':
        return 'audio/ogg';
      case 'webm':
        return 'audio/webm';
      default:
        return null;
    }
  }

  Future<void> logout() async {
    _token = null;
    await storage.deleteAll();
  }

  Map<String, dynamic> _decode(http.Response response) {
    dynamic body;
    try {
      body = jsonDecode(response.body);
    } catch (_) {
      body = {'detail': response.body};
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw Exception(body is Map
          ? (body['detail'] ?? body['error'] ?? 'Request failed').toString()
          : 'Request failed');
    }
    if (body is Map<String, dynamic>) return body;
    throw Exception('Unexpected server response.');
  }
}

class AudioMessageData {
  final Uint8List bytes;
  final String mimeType;

  const AudioMessageData({required this.bytes, required this.mimeType});

  Uri get dataUri => Uri.dataFromBytes(bytes, mimeType: mimeType);
}
