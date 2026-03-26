"""
Scan management endpoints - CRUD operations for security scans.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional
import logging
from app.database import get_db
from app.models import User, Scan, ScanStatus
from app.schemas.scan import ScanCreate, ScanUpdate, ScanResponse, ScanListResponse
from app.api.deps import get_current_user
from app.services.docker_service import docker_service
from app.tasks.scan_tasks import execute_scan_task  # Import Celery task

router = APIRouter()
logger = logging.getLogger(__name__)


def check_scan_ownership(scan: Scan, current_user: User) -> None:
    """
    Check if the current user owns the scan.
    Raises 403 Forbidden if user doesn't own the scan.
    """
    if scan.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this scan"
        )


@router.post("", response_model=ScanResponse, status_code=status.HTTP_201_CREATED)
def create_scan(
    scan_data: ScanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new security scan and launch it in a Docker container.
    
    - **target_url**: URL to scan (must start with http:// or https://)
    - **scan_type**: Type of scan (sqlmap, nmap, zap, nikto, or full)
    
    The scan is automatically assigned to the authenticated user.
    Initial status is 'pending', then Celery worker picks it up asynchronously.
    """
    # Create new scan assigned to current user
    new_scan = Scan(
        user_id=current_user.id,
        project_id=scan_data.project_id,
        target_url=scan_data.target_url,
        scan_type=scan_data.scan_type,
        status=ScanStatus.PENDING,
        progress=0
    )
    
    db.add(new_scan)
    db.commit()
    db.refresh(new_scan)
    
    # Launch scan asynchronously using Celery
    try:
        print(f"[DEBUG] About to queue scan {new_scan.id}", flush=True)
        logger.info(f"Queuing scan {new_scan.id} for {scan_data.target_url}")
        
        # Queue the task - it will be executed by Celery worker
        print(f"[DEBUG] Calling execute_scan_task.delay({new_scan.id})", flush=True)
        task = execute_scan_task.delay(new_scan.id)
        print(f"[DEBUG] Task queued! Task ID: {task.id}", flush=True)
        
        logger.info(f"Scan {new_scan.id} queued successfully. Task ID: {task.id}")
        
        # Optionally store task ID for tracking
        # new_scan.celery_task_id = task.id
        # db.commit()
            
    except Exception as e:
        logger.error(f"Exception queuing scan {new_scan.id}: {e}")
        new_scan.status = ScanStatus.FAILED
        new_scan.result = {"error": f"Exception queuing scan: {str(e)}"}
        db.commit()
        db.refresh(new_scan)
    
    return new_scan


@router.get("", response_model=ScanListResponse)
def list_scans(
    my_scans: bool = Query(False, description="Filter to show only current user's scans"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by scan status"),
    project_id: Optional[int] = Query(None, description="Filter by project"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all security scans.

    By default, shows ALL scans from ALL users (public dashboard).
    Use `my_scans=true` to filter and show only your scans.

    Supports pagination, status filtering, and project filtering.
    """
    # Base query
    query = db.query(Scan)

    # Filter by current user if requested
    if my_scans:
        query = query.filter(Scan.user_id == current_user.id)

    # Filter by project if provided
    if project_id is not None:
        query = query.filter(Scan.project_id == project_id)

    # Filter by status if provided
    if status_filter:
        try:
            status_enum = ScanStatus(status_filter.lower())
            query = query.filter(Scan.status == status_enum)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status. Must be one of: {[s.value for s in ScanStatus]}"
            )
    
    # Get total count before pagination
    total = query.count()
    
    # Apply pagination and ordering
    scans = query.order_by(Scan.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    # Convert scans to response format with vulnerabilities
    scans_with_vulns = [ScanResponse.from_orm_with_vulnerabilities(scan) for scan in scans]
    
    return {
        "scans": scans_with_vulns,
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/{scan_id}", response_model=ScanResponse)
def get_scan(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get details of a specific scan.
    
    Any authenticated user can view any scan (public dashboard).
    """
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    # Return scan with vulnerabilities included in result
    return ScanResponse.from_orm_with_vulnerabilities(scan)


@router.put("/{scan_id}", response_model=ScanResponse)
def update_scan(
    scan_id: int,
    scan_update: ScanUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a scan's status, progress, or timestamps.
    
    **Only the scan owner can update their scan.**
    
    Cannot update target_url or scan_type (immutable after creation).
    """
    # Find scan
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    # Check ownership
    check_scan_ownership(scan, current_user)
    
    # Update fields if provided
    update_data = scan_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(scan, field, value)
    
    db.commit()
    db.refresh(scan)
    
    return scan


@router.delete("/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scan(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a scan.
    
    **Only the scan owner can delete their scan.**
    """
    # Find scan
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    # Check ownership
    check_scan_ownership(scan, current_user)
    
    # Delete scan
    db.delete(scan)
    db.commit()
    
    return None
