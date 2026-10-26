import 'package:flutter/material.dart';
import 'services/api_service.dart';
import 'services/dashboard_service.dart';
import 'message_screen.dart';
import 'voice_message_screen.dart';
import 'counselling_screen.dart';

class CounsellorDashboardScreen extends StatefulWidget {
 const CounsellorDashboardScreen({super.key});
 @override State<CounsellorDashboardScreen> createState()=>_CounsellorDashboardScreenState();
}
class _CounsellorDashboardScreenState extends State<CounsellorDashboardScreen> {
 late Future<Map<String,dynamic>> future;
 String search='';
 @override void initState(){super.initState();future=DashboardService.load('counsellor');}
 void reload()=>setState(()=>future=DashboardService.load('counsellor'));
 
 Future<void> logout() async { await ApiService.logout(); if (!mounted) return; Navigator.of(context).pushNamedAndRemoveUntil('/', (route) => false); }
 @override Widget build(BuildContext context)=>Scaffold(appBar:AppBar(title:const Text('Counsellor Dashboard'),actions:[IconButton(tooltip:'Messages',onPressed:()=>Navigator.of(context).push(MaterialPageRoute(builder:(_)=>const MessageScreen())),icon:const Icon(Icons.message_outlined)),IconButton(tooltip:'Voice messages',onPressed:()=>Navigator.of(context).push(MaterialPageRoute(builder:(_)=>const VoiceMessageScreen())),icon:const Icon(Icons.mic_none)),IconButton(onPressed:reload,icon:const Icon(Icons.refresh)),IconButton(tooltip:'Log out',onPressed:logout,icon:const Icon(Icons.logout))]),body:FutureBuilder<Map<String,dynamic>>(future:future,builder:(context,snap){
 if(snap.connectionState==ConnectionState.waiting)return const Center(child:CircularProgressIndicator());
 if(snap.hasError)return Center(child:Padding(padding:const EdgeInsets.all(20),child:Column(mainAxisSize:MainAxisSize.min,children:[Text('Could not load dashboard: '+snap.error.toString()),FilledButton(onPressed:reload,child:const Text('Retry'))])));
 final d=snap.data??{}; final students=d['students'] as List<dynamic>? ?? [];
 final filtered=students.where((v){final s=Map<String,dynamic>.from(v as Map);final q=search.toLowerCase();return (s['name']??'').toString().toLowerCase().contains(q)||(s['student_id']??'').toString().toLowerCase().contains(q);}).toList();
 return ListView(padding:const EdgeInsets.all(16),children:[Card(child:ListTile(leading:const CircleAvatar(child:Icon(Icons.support_agent)),title:Text((d['counsellor']??'Counsellor').toString()),subtitle:Text((d['department']??'Department').toString()),trailing:Column(mainAxisAlignment:MainAxisAlignment.center,children:[Text((d['total_students']??students.length).toString(),style:Theme.of(context).textTheme.titleLarge),const Text('Students')]))),const SizedBox(height:12),TextField(decoration:const InputDecoration(prefixIcon:Icon(Icons.search),labelText:'Search by name or registration ID'),onChanged:(v)=>setState(()=>search=v)),const SizedBox(height:12),Text('Students',style:Theme.of(context).textTheme.titleLarge),if(filtered.isEmpty)const Padding(padding:EdgeInsets.all(16),child:Text('No matching students.')),...filtered.map((item){final s=Map<String,dynamic>.from(item as Map);final pct=((s['overall_attendance']??0) as num).toDouble();final subjects=s['subjects'] as List<dynamic>? ?? [];final color=pct>=85?Colors.green:pct>=75?Colors.orange:Colors.red;return Card(child:ExpansionTile(leading:Icon(pct>=85?Icons.check_circle:pct>=75?Icons.warning_amber:Icons.error_outline,color:color),title:Text((s['name']??'Unknown').toString()),subtitle:Text('ID: '+(s['student_id']??'-').toString()+' • Year '+(s['year']??'-').toString()),trailing:Text(pct.toStringAsFixed(1)+'%'),children:[Padding(padding:const EdgeInsets.fromLTRB(16,0,16,12),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[Text('Status: '+(s['status']??'').toString()),const SizedBox(height:8),...subjects.map((v){final sub=Map<String,dynamic>.from(v as Map);final p=((sub['attendance_percentage']??0) as num).toDouble();return ListTile(dense:true,title:Text((sub['subject_name']??sub['subject_code']??'Subject').toString()),subtitle:Text((sub['status']??'').toString()),trailing:Text(p.toStringAsFixed(1)+'%'));}),const SizedBox(height:8),Align(alignment:Alignment.centerLeft,child:FilledButton.tonalIcon(onPressed:()=>Navigator.of(context).push(MaterialPageRoute(builder:(_)=>CounsellingScreen(studentId:(s['student_id']??'').toString(),studentName:(s['name']??'Unknown').toString()))),icon:const Icon(Icons.note_alt_outlined),label:const Text('Counselling records')))]))]));})]);
}));
}
