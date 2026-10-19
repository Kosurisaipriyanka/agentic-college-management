import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class DashboardService {
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );
  static const FlutterSecureStorage _storage = FlutterSecureStorage();

  static Future<Map<String, dynamic>> load(String role) async {
    const paths = {
      'student': '/student/dashboard',
      'parent': '/parent/dashboard',
      'counsellor': '/counsellor/dashboard',
      'hod': '/hod/dashboard',
    };
    final path = paths[role];
    if (path == null) throw Exception('Unsupported account role.');

    final token = await _storage.read(key: 'access_token');
    if (token == null || token.isEmpty) {
      throw Exception('Your session expired. Please sign in again.');
    }

    return request(path, token);
  }

  static Future<Map<String, dynamic>> loadEndpoint(String path) async {
    final token = await _storage.read(key: 'access_token');
    if (token == null || token.isEmpty) throw Exception('Your session expired. Please sign in again.');
    final response = await http.get(
      Uri.parse(baseUrl + path),
      headers: {'Authorization': 'Bearer ' + token},
    );

    dynamic decoded;
    try {
      decoded = jsonDecode(response.body);
    } catch (_) {
      throw Exception('The server returned an unreadable response.');
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      var message = 'Could not load dashboard ('
          + response.statusCode.toString() + ').';
      if (decoded is Map<String, dynamic>) {
        final detail = decoded['detail'];
        if (detail is String) {
          message = detail;
        } else if (detail is Map<String, dynamic>) {
          message = (detail['message'] ?? detail['code'] ?? message).toString();
        }
      }
      throw Exception(message);
    }

    if (decoded is Map<String, dynamic>) return decoded;
    throw Exception('Unexpected dashboard response.');
  }
}
