import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class ApiService {
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );
  static const _storage = FlutterSecureStorage();
  static const _tokenKey = 'access_token';

  static Future<Map<String, dynamic>> login({
    required String userId,
    required String password,
  }) async {
    final response = await http.post(
      Uri.parse('$baseUrl/auth/login'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'user_id': userId.trim(), 'password': password}),
    );
    final data = _decode(response);
    final token = data['access_token'];
    if (token is String && token.isNotEmpty) {
      await _storage.write(key: _tokenKey, value: token);
    }
    return data;
  }

  static Future<void> changePassword({
    required String currentPassword,
    required String newPassword,
  }) async {
    final token = await _storage.read(key: _tokenKey);
    if (token == null || token.isEmpty) {
      throw ApiException('Please log in again.');
    }
    final response = await http.post(
      Uri.parse('$baseUrl/auth/change-password'),
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer $token',
      },
      body: jsonEncode({
        'current_password': currentPassword,
        'new_password': newPassword,
      }),
    );
    _decode(response);
  }

  static Future<void> logout() => _storage.delete(key: _tokenKey);

  static Map<String, dynamic> _decode(http.Response response) {
    dynamic body;
    try {
      body = jsonDecode(response.body);
    } catch (_) {
      throw ApiException('The server returned an unreadable response.');
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      var message = 'Request failed (${response.statusCode}).';
      if (body is Map<String, dynamic>) {
        final detail = body['detail'];
        if (detail is String) {
          message = detail;
        } else if (detail is Map<String, dynamic>) {
          message = (detail['message'] ?? detail['code'] ?? message).toString();
        }
      }
      throw ApiException(message);
    }
    if (body is Map<String, dynamic>) return body;
    throw ApiException('Unexpected response from the server.');
  }
}

class ApiException implements Exception {
  ApiException(this.message);
  final String message;
  @override
  String toString() => message;
}
