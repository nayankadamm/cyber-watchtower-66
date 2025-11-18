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
    Initial status is 'pending', then transitions to 'running' when container starts.
    """
    # Create new scan assigned to current user
    new_scan = Scan(
        user_id=current_user.id,
        target_url=scan_data.target_url,
        scan_type=scan_data.scan_type,
        status=ScanStatus.PENDING,
        progress=0
    )
    
    db.add(new_scan)
    db.commit()
    db.refresh(new_scan)
    
    # Launch Docker container for the scan
    try:
        logger.info(f"Launching scan {new_scan.id} for {scan_data.target_url}")
        
        result = docker_service.run_scan(
            scan_id=str(new_scan.id),
            target_url=scan_data.target_url,
            scan_type=scan_data.scan_type
        )
        
        if result["success"]:
            # Update scan status to running
            new_scan.status = ScanStatus.RUNNING
            new_scan.container_id = result["container_id"]
            db.commit()
            db.refresh(new_scan)
            
            logger.info(f"Scan {new_scan.id} started successfully in container {result['container_id']}")
        else:
            # If Docker launch failed, mark scan as failed
            new_scan.status = ScanStatus.FAILED
            new_scan.result = {"error": result.get("error", "Failed to start scan container")}
            db.commit()
            db.refresh(new_scan)
            
            logger.error(f"Failed to start scan {new_scan.id}: {result.get('error')}")
            
    except Exception as e:
        logger.error(f"Exception launching scan {new_scan.id}: {e}")
        new_scan.status = ScanStatus.FAILED
        new_scan.result = {"error": f"Exception launching scan: {str(e)}"}
        db.commit()
        db.refresh(new_scan)
    
    return new_scan


@router.get("", response_model=ScanListResponse)
def list_scans(
    my_scans: bool = Query(False, description="Filter to show only current user's scans"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by scan status"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all security scans.
    
    By default, shows ALL scans from ALL users (public dashboard).
    Use `my_scans=true` to filter and show only your scans.
    
    Supports pagination and status filtering.
    """
    # Base query
    query = db.query(Scan)
    
    # Filter by current user if requested
    if my_scans:
        query = query.filter(Scan.user_id == current_user.id)
    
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
    
    return {
        "scans": scans,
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
    
    return scan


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
