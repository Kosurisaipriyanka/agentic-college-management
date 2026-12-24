import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class ApiService {
  ApiService._();
  static final instance = ApiService._();
  static const baseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000');
  static const storage = FlutterSecureStorage();
  String? _token;

  Future<Map<String, dynamic>> login(String id, String password) async {
    final response = await http.post(Uri.parse(baseUrl + '/auth/login'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'user_id': id, 'password': password}));
    final data = _decode(response);
    _token = data['access_token'] as String?;
    if (_token == null) throw Exception('No access token returned.');
    await storage.write(key: 'access_token', value: _token);
    await storage.write(key: 'role', value: data['role'] as String? ?? '');
    await storage.write(key: 'user_id', value: id);
    return data;
  }

  Future<Map<String, dynamic>> getJson(String path) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final uri = Uri.parse(baseUrl + path);
    final response = await http.get(uri, headers: {'Authorization': 'Bearer ' + _token!});
    return _decode(response);
  }


  Future<Map<String, dynamic>> postJson(String path, Map<String, dynamic> body) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final response = await http.post(Uri.parse(baseUrl + path),
      headers: {'Authorization': 'Bearer ' + _token!, 'Content-Type': 'application/json'},
      body: jsonEncode(body));
    return _decode(response);
  }



  Future<Map<String, dynamic>> putJson(String path, Map<String, dynamic> body) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final response = await http.put(Uri.parse(baseUrl + path), headers: {'Authorization': 'Bearer ' + _token!, 'Content-Type': 'application/json'}, body: jsonEncode(body));
    return _decode(response);
  }

  Future<Map<String, dynamic>> uploadAttendance(File file) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final req = http.MultipartRequest('POST', Uri.parse(baseUrl + '/attendance/upload'));
    req.headers['Authorization'] = 'Bearer ' + _token!;
    req.files.add(await http.MultipartFile.fromPath('file', file.path));
    return _decode(await http.Response.fromStream(await req.send()));
  }


  Future<Map<String, dynamic>> uploadRoster(String path, File file) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final req = http.MultipartRequest('POST', Uri.parse(baseUrl + path));
    req.headers['Authorization'] = 'Bearer ' + _token!;
    req.files.add(await http.MultipartFile.fromPath('file', file.path));
    return _decode(await http.Response.fromStream(await req.send()));
  }


  Future<Map<String, dynamic>> uploadVoice(String receiver, File audio) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final req = http.MultipartRequest('POST', Uri.parse(baseUrl + '/voice-messages/upload'));
    req.headers['Authorization'] = 'Bearer ' + _token!;
    req.fields['receiver_user_id'] = receiver;
    req.files.add(await http.MultipartFile.fromPath('audio_file', audio.path));
    return _decode(await http.Response.fromStream(await req.send()));
  }

  Future<Uint8List> getBytes(String path) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final response = await http.get(Uri.parse(baseUrl + path), headers: {'Authorization': 'Bearer ' + _token!});
    if (response.statusCode < 200 || response.statusCode >= 300) throw Exception('Could not load audio.');
    return response.bodyBytes;
  }

  Future<Map<String, dynamic>> sendImage(String receiver, String studentId, File image, String caption) async {
    _token ??= await storage.read(key: 'access_token');
    if (_token == null) throw Exception('Please sign in.');
    final req = http.MultipartRequest('POST', Uri.parse(baseUrl + '/messages/send-image'));
    req.headers['Authorization'] = 'Bearer ' + _token!;
    req.fields['receiver_user_id'] = receiver;
    req.fields['student_registration_number'] = studentId;
    req.fields['caption'] = caption;
    req.files.add(await http.MultipartFile.fromPath('image_file', image.path));
    return _decode(await http.Response.fromStream(await req.send()));
  }

  Future<void> logout() async {
    _token = null;
    await storage.deleteAll();
  }

  Map<String, dynamic> _decode(http.Response response) {
    dynamic body;
    try { body = jsonDecode(response.body); } catch (_) { body = {'detail': response.body}; }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw Exception(body is Map ? (body['detail'] ?? body['error'] ?? 'Request failed').toString() : 'Request failed');
    }
    if (body is Map<String, dynamic>) return body;
    throw Exception('Unexpected server response.');
  }
}
