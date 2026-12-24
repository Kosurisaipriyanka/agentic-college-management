from pathlib import Path
from fastapi import APIRouter,Depends,File,HTTPException,UploadFile
from app.database import SessionLocal
from app.models.academic_import import AcademicImportBatch,AcademicImportRow
from app.services.academic_import_service import preview_registration_import,approve_registration_import,preview_marks_import,approve_marks_import,preview_src_registration_import,approve_src_registration_import
from app.utils.auth_utils import require_role
import json

router=APIRouter(prefix="/hod/academics/imports",tags=["HOD Academic Imports"])

@router.post("/registrations/preview")
async def preview_registrations(file:UploadFile=File(...),actor=Depends(require_role("hod"))):
    filename=Path(file.filename or "").name
    raw=await file.read(15*1024*1024+1)
    try: return preview_registration_import(filename,raw,actor["user_id"])
    except ValueError as exc: raise HTTPException(status_code=400,detail=str(exc))

@router.get("/{batch_id}")
def get_import_batch(batch_id:int,actor=Depends(require_role("hod"))):
    db=SessionLocal()
    try:
        batch=db.query(AcademicImportBatch).filter(AcademicImportBatch.id==batch_id).first()
        if not batch: raise HTTPException(status_code=404,detail="Import batch not found.")
        rows=db.query(AcademicImportRow).filter(AcademicImportRow.batch_id==batch.id).order_by(AcademicImportRow.source_row).limit(200).all()
        return {"batch_id":batch.id,"filename":batch.source_filename,"status":batch.status,
            "total_rows":batch.total_rows,"valid_rows":batch.valid_rows,"invalid_rows":batch.invalid_rows,
            "rows":[{"source_sheet":r.source_sheet,"source_row":r.source_row,
                "data":json.loads(r.normalized_data),"errors":json.loads(r.validation_errors),"status":r.status} for r in rows]}
    finally: db.close()

@router.post("/{batch_id}/approve")
def approve_import(batch_id:int,actor=Depends(require_role("hod"))):
    try: return approve_registration_import(batch_id,actor["user_id"])
    except LookupError as exc: raise HTTPException(status_code=404,detail=str(exc))
    except ValueError as exc: raise HTTPException(status_code=409,detail=str(exc))

@router.post("/marks/preview")
async def preview_marks(file:UploadFile=File(...),actor=Depends(require_role("hod"))):
    filename=Path(file.filename or "").name
    raw=await file.read(15*1024*1024+1)
    try: return preview_marks_import(filename,raw,actor["user_id"])
    except ValueError as exc: raise HTTPException(status_code=400,detail=str(exc))

@router.post("/marks/{batch_id}/approve")
def approve_marks(batch_id:int,actor=Depends(require_role("hod"))):
    try: return approve_marks_import(batch_id,actor["user_id"])
    except LookupError as exc: raise HTTPException(status_code=404,detail=str(exc))
    except ValueError as exc: raise HTTPException(status_code=409,detail=str(exc))


@router.post("/src-registrations/preview")
async def preview_src_registrations(file:UploadFile=File(...),actor=Depends(require_role("hod"))):
    filename=Path(file.filename or "").name
    raw=await file.read(15*1024*1024+1)
    try: return preview_src_registration_import(filename,raw,actor["user_id"])
    except ValueError as exc: raise HTTPException(status_code=400,detail=str(exc))

@router.post("/src-registrations/{batch_id}/approve")
def approve_src_registrations(batch_id:int,actor=Depends(require_role("hod"))):
    try: return approve_src_registration_import(batch_id,actor["user_id"])
    except LookupError as exc: raise HTTPException(status_code=404,detail=str(exc))
    except ValueError as exc: raise HTTPException(status_code=409,detail=str(exc))
