import 'dart:io';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'api_service.dart';

class AcademicImportPanel extends StatefulWidget {
  final String importType;
  const AcademicImportPanel({super.key, this.importType='registrations'});
  @override
  State<AcademicImportPanel> createState() => _AcademicImportPanelState();
}
class _AcademicImportPanelState extends State<AcademicImportPanel> {
  String get endpoint => '/hod/academics/imports/${widget.importType}';
  String get heading => widget.importType=='marks'?'Academic marks import':'Academic registration import';
  String get columns => widget.importType=='marks'?'student_id, course_code, academic_year, semester, assessment_name, marks_obtained, maximum_marks, grade, result':'student_id, course_code, academic_year, semester';
  Map<String,dynamic>? preview;
  bool busy=false;
  String error='';
  Future<void> chooseFile() async {
    final picked=await FilePicker.pickFiles(type:FileType.custom,allowedExtensions:['csv','xlsx']);
    if(picked.isEmpty||picked.first.path==null)return;
    setState(() { busy=true; error=''; preview=null; });
    try {
      final result=await ApiService.instance.uploadRoster('${endpoint}/preview',File(picked.first.path!));
      if(mounted)setState(()=>preview=result);
    } catch(e) {
      if(mounted)setState(()=>error=e.toString().replaceFirst('Exception: ',''));
    } finally {if(mounted)setState(()=>busy=false);}
  }
  Future<void> approve() async {
    final id=preview?['batch_id'];
    if(id==null)return;
    final confirmed=await showDialog<bool>(context:context,builder:(context)=>AlertDialog(
      title:Text(widget.importType=='marks'?'Approve academic marks?':'Approve academic registrations?'),
      content:Text(widget.importType=='marks'?'This will save ${preview?['valid_rows']} assessment marks against existing registrations.':'This will create ${preview?['valid_rows']} student-course registrations.'),
      actions:[TextButton(onPressed:()=>Navigator.pop(context,false),child:const Text('Cancel')),
        FilledButton(onPressed:()=>Navigator.pop(context,true),child:const Text('Approve import'))]));
    if(confirmed!=true)return;
    setState(()=>busy=true);
    try {
      final result=await ApiService.instance.postJson('${endpoint}/$id/approve',{});
      if(mounted)ScaffoldMessenger.of(context).showSnackBar(SnackBar(content:Text('Imported ${result['imported_rows']} rows.')));
      if(mounted)setState(()=>preview=null);
    } catch(e) {
      if(mounted)setState(()=>error=e.toString().replaceFirst('Exception: ',''));
    } finally {if(mounted)setState(()=>busy=false);}
  }
  @override
  Widget build(BuildContext context)=>Card(child:Padding(padding:const EdgeInsets.all(16),child:Column(
    crossAxisAlignment:CrossAxisAlignment.start,children:[
      Text(heading,style:const TextStyle(fontWeight:FontWeight.w800,fontSize:16)),
      const SizedBox(height:6),
      Text('Upload CSV/XLSX, review row-level validation, then explicitly approve. Required columns: ${columns}. ${widget.importType=='marks'?'Marks must match an existing student course registration.':'Course codes must already exist in the approved catalogue.'}'),
      const SizedBox(height:12),
      Wrap(spacing:8,children:[
        OutlinedButton.icon(onPressed:busy?null:chooseFile,icon:const Icon(Icons.upload_file),label:const Text('Choose file')),
        if(preview!=null) FilledButton.icon(onPressed:busy||preview!['invalid_rows']!=0?null:approve,icon:const Icon(Icons.verified),label:const Text('Approve valid rows')),
      ]),
      if(busy)const Padding(padding:EdgeInsets.all(12),child:LinearProgressIndicator()),
      if(error.isNotEmpty)Padding(padding:const EdgeInsets.only(top:8),child:Text(error,style:const TextStyle(color:Colors.red))),
      if(preview!=null)...[
        const SizedBox(height:12),
        Text('Batch #${preview!['batch_id']} · ${preview!['status']}'),
        Text('Total: ${preview!['total_rows']} · Valid: ${preview!['valid_rows']} · Invalid: ${preview!['invalid_rows']}'),
        const SizedBox(height:8),
        ...((preview!['rows'] as List? ?? []).take(8)).map((raw){
          final row=Map<String,dynamic>.from(raw as Map);
          final errors=(row['errors'] as List? ?? []).join('; ');
          return ListTile(dense:true,leading:Icon(row['status']=='VALID'?Icons.check_circle:Icons.error,color:row['status']=='VALID'?Colors.green:Colors.red),
            title:Text('Source row ${row['source_row']} · ${row['data']['student_id']} · ${row['data']['course_code']}'),
            subtitle:Text(errors.isEmpty?'Ready for approval':errors));
        }),
        if(preview!['truncated_preview']==true)const Text('Only the first 100 source rows are shown.')
      ]
    ])));
}
