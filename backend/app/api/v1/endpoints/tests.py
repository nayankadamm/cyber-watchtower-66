"""
Test Execution API Endpoints
Handles test case management and execution
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional, List
import logging

from app.database import get_db
from app.models import User, TestCase, TestResult, TestCaseStatus, Scan
from app.api.deps import get_current_user
from app.services.test_execution_service import TestExecutionService
from app.tasks.test_tasks import execute_test_case_task, execute_test_suite_task

logger = logging.getLogger(__name__)

router = APIRouter()


# Request/Response Models
class TestCaseCreate(dict):
    """Schema for creating a test case"""
    name: str
    description: Optional[str] = None
    test_type: str
    severity: str  # "info", "low", "medium", "high", "critical"
    test_steps: List[dict]
    expected_result: str
    tags: Optional[List[str]] = []
    scan_id: int


class TestCaseResponse(dict):
    """Schema for test case response"""
    id: int
    scan_id: int
    user_id: int
    name: str
    description: Optional[str]
    test_type: str
    severity: str
    status: str
    execution_count: int
    created_at: str


class TestResultResponse(dict):
    """Schema for test result response"""
    id: int
    test_case_id: int
    scan_id: int
    status: str
    passed: bool
    output: Optional[str]
    error_message: Optional[str]
    execution_time_ms: int
    executed_at: str


class TestStatistics(dict):
    """Schema for test statistics"""
    scan_id: int
    total_tests: int
    passed: int
    failed: int
    success_rate: float
    avg_execution_time_ms: int


@router.post("/cases", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_test_case(
    test_case_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new test case manually.
    
    - **name**: Test case name
    - **description**: Description of the test
    - **test_type**: Type of test (sql_injection, xss, authentication, etc.)
    - **severity**: Severity level (info, low, medium, high, critical)
    - **test_steps**: Array of test steps to execute
    - **expected_result**: Expected result description
    - **scan_id**: Associated scan ID
    """
    try:
        # Verify scan belongs to current user
        scan = db.query(Scan).filter(
            Scan.id == test_case_data.get("scan_id"),
            Scan.user_id == current_user.id
        ).first()
        
        if not scan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scan not found or access denied"
            )
        
        # Create new test case
        new_test_case = TestCase(
            scan_id=scan.id,
            user_id=current_user.id,
            name=test_case_data.get("name"),
            description=test_case_data.get("description"),
            test_type=test_case_data.get("test_type"),
            severity=test_case_data.get("severity"),
            test_steps=test_case_data.get("test_steps", []),
            expected_result=test_case_data.get("expected_result"),
            tags=test_case_data.get("tags", [])
        )
        
        db.add(new_test_case)
        db.commit()
        db.refresh(new_test_case)
        
        logger.info(f"Created test case {new_test_case.id} by user {current_user.id}")
        
        return {
            "success": True,
            "test_case": new_test_case.to_dict()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating test case: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/cases/{scan_id}")
def list_test_cases(
    scan_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List test cases for a scan with pagination.
    
    - **scan_id**: Scan ID to list test cases for
    - **page**: Page number (starting from 1)
    - **page_size**: Items per page
    - **status_filter**: Optional status filter (pending, running, passed, failed)
    """
    try:
        # Verify scan belongs to current user
        scan = db.query(Scan).filter(
            Scan.id == scan_id,
            Scan.user_id == current_user.id
        ).first()
        
        if not scan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scan not found or access denied"
            )
        
        # Build query
        query = db.query(TestCase).filter(TestCase.scan_id == scan_id)
        
        # Apply status filter if provided
        if status_filter:
            try:
                status_enum = TestCaseStatus(status_filter.lower())
                query = query.filter(TestCase.status == status_enum)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid status. Must be one of: pending, running, passed, failed, skipped"
                )
        
        # Get total count
        total = query.count()
        
        # Apply pagination
        test_cases = query.order_by(TestCase.created_at.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()
        
        return {
            "success": True,
            "scan_id": scan_id,
            "test_cases": [tc.to_dict() for tc in test_cases],
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing test cases: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/cases/{test_case_id}/details")
def get_test_case(
    test_case_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get details of a specific test case"""
    try:
        test_case = db.query(TestCase).filter(
            TestCase.id == test_case_id,
            TestCase.user_id == current_user.id
        ).first()
        
        if not test_case:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test case not found or access denied"
            )
        
        return {
            "success": True,
            "test_case": test_case.to_dict()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting test case: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/execute/{test_case_id}")
def execute_single_test(
    test_case_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Execute a single test case immediately (or queue it for async execution).
    
    - **test_case_id**: ID of the test case to execute
    
    Returns task ID if executed asynchronously
    """
    try:
        # Get test case
        test_case = db.query(TestCase).filter(
            TestCase.id == test_case_id,
            TestCase.user_id == current_user.id
        ).first()
        
        if not test_case:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test case not found or access denied"
            )
        
        # Get associated scan for target URL
        scan = db.query(Scan).filter(Scan.id == test_case.scan_id).first()
        if not scan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Associated scan not found"
            )
        
        # Execute test case asynchronously
        task = execute_test_case_task.delay(test_case_id, scan.target_url)
        
        logger.info(f"Queued execution of test case {test_case_id}, task_id={task.id}")
        
        return {
            "success": True,
            "message": "Test case execution queued",
            "task_id": task.id,
            "test_case_id": test_case_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error queuing test execution: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/execute/scan/{scan_id}")
def execute_test_suite(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Execute all test cases for a scan.
    
    - **scan_id**: Scan ID to execute tests for
    
    Returns task ID for async execution
    """
    try:
        # Verify scan belongs to current user
        scan = db.query(Scan).filter(
            Scan.id == scan_id,
            Scan.user_id == current_user.id
        ).first()
        
        if not scan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scan not found or access denied"
            )
        
        # Queue test suite execution
        task = execute_test_suite_task.delay(scan_id)
        
        logger.info(f"Queued execution of test suite for scan {scan_id}, task_id={task.id}")
        
        return {
            "success": True,
            "message": "Test suite execution queued",
            "task_id": task.id,
            "scan_id": scan_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error queuing test suite execution: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/results/{scan_id}")
def list_test_results(
    scan_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List test results for a scan.
    
    - **scan_id**: Scan ID to get results for
    - **page**: Page number
    - **page_size**: Results per page
    """
    try:
        # Verify scan belongs to current user
        scan = db.query(Scan).filter(
            Scan.id == scan_id,
            Scan.user_id == current_user.id
        ).first()
        
        if not scan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scan not found or access denied"
            )
        
        # Get test results
        results = TestExecutionService.get_test_results(
            scan_id=scan_id,
            db=db,
            page=page,
            page_size=page_size
        )
        
        return {
            "success": True,
            **results
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting test results: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/statistics/{scan_id}")
def get_test_statistics(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get test execution statistics for a scan.
    
    - **scan_id**: Scan ID to get statistics for
    """
    try:
        # Verify scan belongs to current user
        scan = db.query(Scan).filter(
            Scan.id == scan_id,
            Scan.user_id == current_user.id
        ).first()
        
        if not scan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scan not found or access denied"
            )
        
        # Get statistics
        stats = TestExecutionService.get_test_statistics(
            scan_id=scan_id,
            db=db
        )
        
        return {
            "success": True,
            **stats
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting test statistics: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/task-status/{task_id}")
def get_task_status(task_id: str):
    """
    Get status of a Celery task (test execution).
    
    - **task_id**: Celery task ID returned from execute endpoint
    """
    from celery.result import AsyncResult
    
    try:
        task = AsyncResult(task_id)
        
        return {
            "success": True,
            "task_id": task_id,
            "state": task.state,
            "progress": task.info if task.state == "PROGRESS" else None,
            "result": task.result if task.state == "SUCCESS" else None,
            "error": str(task.info) if task.state == "FAILURE" else None
        }
        
    except Exception as e:
        logger.error(f"Error getting task status: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
