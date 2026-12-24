import 'package:flutter/material.dart';
import 'api_service.dart';

class AcademicCourseCataloguePanel extends StatefulWidget {
  const AcademicCourseCataloguePanel({super.key});
  @override
  State<AcademicCourseCataloguePanel> createState()=>_AcademicCourseCataloguePanelState();
}
class _AcademicCourseCataloguePanelState extends State<AcademicCourseCataloguePanel>{
  List<Map<String,dynamic>> courses=[];
  bool loading=false;
  String error='';
  final search=TextEditingController();
  @override void initState(){super.initState();load();}
  @override void dispose(){search.dispose();super.dispose();}
  Future<void> load() async{
    setState(()=>loading=true);
    try{
      final result=await ApiService.instance.getJson('/hod/academics/courses');
      final raw=result['courses'] as List? ?? [];
      if(mounted)setState(()=>courses=raw.whereType<Map>().map((e)=>Map<String,dynamic>.from(e)).toList());
    }catch(e){if(mounted)setState(()=>error=e.toString());}
    finally{if(mounted)setState(()=>loading=false);}
  }
  Future<void> create() async{
    final code=TextEditingController(),name=TextEditingController(),category=TextEditingController(),reason=TextEditingController(),regular=TextEditingController(),honors=TextEditingController(),semester=TextEditingController(),version=TextEditingController();
    final ok=await showDialog<bool>(context:context,builder:(context)=>AlertDialog(
      title:const Text('Add course to catalogue'),
      content:SizedBox(width:420,child:SingleChildScrollView(child:Column(children:[
        for(final pair in <String,TextEditingController>{'Course code':code,'Course name':name,'Category':category,'Applicable semester':semester,'Regular credits':regular,'Honors credits':honors,'Curriculum version':version,'Reason for change':reason}.entries)
          Padding(padding:const EdgeInsets.only(bottom:8),child:TextField(controller:pair.value,decoration:InputDecoration(labelText:pair.key))),
      ]))),
      actions:[TextButton(onPressed:()=>Navigator.pop(context,false),child:const Text('Cancel')),FilledButton(onPressed:()=>Navigator.pop(context,true),child:const Text('Continue'))]));
    if(ok!=true)return;
    if(code.text.trim().isEmpty||name.text.trim().isEmpty||reason.text.trim().length<8){setState(()=>error='Course code, name and a clear reason are required.');return;}
    try{
      await ApiService.instance.postJson('/hod/academics/courses',{
        'course_code':code.text.trim(),'course_name':name.text.trim(),
        'course_category':category.text.trim().isEmpty?null:category.text.trim(),
        'applicable_semester':semester.text.trim().isEmpty?null:semester.text.trim(),
        'regular_credits':int.tryParse(regular.text),'honors_credits':int.tryParse(honors.text),
        'curriculum_version':version.text.trim().isEmpty?null:version.text.trim(),'reason':reason.text.trim()
      });
      if(mounted)ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content:Text('Course added and audit recorded.')));
      await load();
    }catch(e){if(mounted)setState(()=>error=e.toString());}
  }
  Future<void> archive(Map<String,dynamic> course) async{
    final reason=TextEditingController();
    final ok=await showDialog<bool>(context:context,builder:(context)=>AlertDialog(
      title:Text('Archive ${course['course_code']}?'),
      content:TextField(controller:reason,decoration:const InputDecoration(labelText:'Reason (minimum 8 characters)'),maxLines:2),
      actions:[TextButton(onPressed:()=>Navigator.pop(context,false),child:const Text('Cancel')),FilledButton(onPressed:()=>Navigator.pop(context,true),child:const Text('Archive'))]));
    if(ok!=true)return;
    try{
      final uri='/hod/academics/courses/${course['id']}/archive?reason=${Uri.encodeQueryComponent(reason.text.trim())}';
      await ApiService.instance.postJson(uri,{});
      await load();
    }catch(e){if(mounted)setState(()=>error=e.toString());}
  }
  @override Widget build(BuildContext context)=>Card(child:Padding(padding:const EdgeInsets.all(14),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
    Row(children:[const Expanded(child:Text('Course catalogue',style:TextStyle(fontSize:16,fontWeight:FontWeight.w800))),IconButton(onPressed:loading?null:load,icon:const Icon(Icons.refresh)),FilledButton.icon(onPressed:create,icon:const Icon(Icons.add),label:const Text('Add course'))]),
    const Text('Manage course catalogue records. Student registrations and historical results are preserved when a course is archived.'),
    if(error.isNotEmpty)Text(error,style:const TextStyle(color:Colors.red)),
    if(loading)const LinearProgressIndicator(),
    ...courses.take(30).map((c)=>ListTile(dense:true,title:Text('${c['course_code']} · ${c['course_name']}'),subtitle:Text('Regular: ${c['regular_credits']??'—'} · Honors: ${c['honors_credits']??'—'} · Semester: ${c['applicable_semester']??'—'}'),trailing:IconButton(tooltip:'Archive course',onPressed:()=>archive(c),icon:const Icon(Icons.archive_outlined)))),
    if(courses.isEmpty&&!loading)const Text('No active course catalogue records found.')
  ])));
}
