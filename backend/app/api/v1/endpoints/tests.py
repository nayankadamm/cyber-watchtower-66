"""
Test Execution Endpoints
Handles security test case execution and results
"""
from fastapi import APIRouter, HTTPException, Depends, status, Query
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
import logging
import json
from celery.result import AsyncResult

from app.database import get_db
from app.models import User, TestCase, TestResult, TestExecutionStatus
from app.api.deps import get_current_user
from app.tasks.test_tasks import execute_test_case_task

router = APIRouter()
logger = logging.getLogger(__name__)


from typing import Optional, Dict, Any
from pydantic import BaseModel

class ExecuteTestRequest(BaseModel):
    variables: Optional[Dict[str, Any]] = {}
    test_case: Optional[Dict[str, Any]] = None


class TaskStatusResponse(BaseModel):
    """Response model for task status"""
    status: str  # PENDING, PROGRESS, SUCCESS, FAILURE
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class TestResultResponse(BaseModel):
    """Response model for test result"""
    id: int
    test_case_id: str
    status: str
    result: Optional[Dict[str, Any]]
    error: Optional[str]
    created_at: str


class TestStatisticsResponse(BaseModel):
    """Response model for test statistics"""
    total_tests: int
    passed: int
    failed: int
    pending: int
    success_rate: float
    by_risk_level: Dict[str, int]


# Endpoints

@router.post("/execute/{test_case_id}")
def execute_test_case(
    test_case_id: str,
    body: ExecuteTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not body.test_case:
            raise HTTPException(400, "Test case data must be provided")
        test_case_data = body.test_case

        # Check if test case exists, if not create it
        test_case = db.query(TestCase).filter(TestCase.id == test_case_id).first()
        if not test_case:
            # Store execution as JSON - ensure it's a dict, not a list
            execution_data = test_case_data.get("execution")
            if isinstance(execution_data, list):
                # Convert list format to structured format
                commands = [item.get("command") if isinstance(item, dict) else item for item in execution_data]
                execution_to_store = {
                    "mode": "automated",
                    "tool": {
                        "command": commands
                    }
                }
            else:
                execution_to_store = execution_data
            
            # Create and save test case
            test_case = TestCase(
                id=test_case_id,
                user_id=current_user.id,
                title=test_case_data.get("title", f"Test {test_case_id}"),
                category=test_case_data.get("category"),
                risk_level=test_case_data.get("risk_level", "medium"),
                execution=execution_to_store,
                preconditions=test_case_data.get("preconditions"),
                assertions=test_case_data.get("assertions"),
                expected_results=test_case_data.get("expected_results"),
                description=test_case_data.get("description")
            )
            db.add(test_case)
            db.commit()
            db.refresh(test_case)
            logger.info(f"Created test case {test_case_id}")

        # Create test result record
        test_result = TestResult(
            test_case_id=test_case_id,
            user_id=current_user.id,
            status=TestExecutionStatus.PENDING.value
        )
        db.add(test_result)
        db.commit()
        db.refresh(test_result)

        # Normalize test_case_data for execution
        if "test_type" not in test_case_data:
            test_case_data["test_type"] = "automated"
        
        # Normalize execution format
        if "execution" in test_case_data:
            execution = test_case_data["execution"]
            if isinstance(execution, list):
                # Convert list format to proper config
                commands = []
                for item in execution:
                    if isinstance(item, dict) and "command" in item:
                        commands.append(item["command"])
                    elif isinstance(item, str):
                        commands.append(item)
                test_case_data["execution"] = {
                    "mode": "automated",
                    "tool": {
                        "command": commands
                    }
                }
            elif isinstance(execution, dict) and "mode" not in execution:
                # Wrap dict without mode
                test_case_data["execution"] = {
                    "mode": "automated",
                    "tool": execution
                }
        
        # Queue test execution task, pass test_case data
        logger.info(f"Queuing test execution for {test_case_id}")
        task = execute_test_case_task.delay(
            test_result_id=test_result.id,
            test_case_data=test_case_data,
            variables=body.variables or {}
        )

        # Store Celery task ID
        test_result.celery_task_id = task.id
        db.commit()

        logger.info(f"Test {test_case_id} queued with task {task.id}")

        return {
            "task_id": task.id,
            "test_result_id": test_result.id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error executing test: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error executing test: {str(e)}"
        )


@router.get("/", response_model=list)
def list_test_cases(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all test cases (imported or generated).
    
    - **skip**: Number of items to skip (pagination)
    - **limit**: Max items to return (default 100, max 500)
    
    Returns list of test cases with their details.
    """
    try:
        test_cases = db.query(TestCase).offset(skip).limit(limit).all()
        
        result = []
        for tc in test_cases:
            result.append({
                "id": tc.id,
                "title": tc.title,
                "category": tc.category,
                "risk_level": tc.risk_level,
                "description": tc.description,
                "created_at": tc.created_at.isoformat() if tc.created_at else None,
                "execution": tc.execution if isinstance(tc.execution, dict) else (
                    json.loads(tc.execution) if tc.execution and isinstance(tc.execution, str) else {"mode": "automated"}
                )
            })
        
        logger.info(f"Listed {len(result)} test cases for user {current_user.id}")
        return result
        
    except Exception as e:
        logger.error(f"Error listing test cases: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error listing test cases: {str(e)}"
        )


@router.get("/task-status/{task_id}", response_model=TaskStatusResponse)
def get_task_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get the status of a test execution task.
    
    - **task_id**: Celery task ID returned from execute endpoint
    
    Returns the current status: PENDING, PROGRESS, SUCCESS, FAILURE
    """
    try:
        # Get task result from Celery
        task_result = AsyncResult(task_id)
        
        logger.info(f"Checking task {task_id} status: {task_result.state}")
        
        # Try to find test result in database for more details
        test_result = db.query(TestResult).filter(
            TestResult.celery_task_id == task_id,
            TestResult.user_id == current_user.id
        ).first()
        
        if not test_result:
            # If no database record, just return Celery state
            if task_result.state == "PENDING":
                return {"status": "PENDING"}
            elif task_result.state == "PROGRESS":
                return {"status": "PROGRESS"}
            else:
                return {"status": task_result.state}
        
        # Map test result status
        status_map = {
            TestExecutionStatus.PENDING: "PENDING",
            TestExecutionStatus.PROGRESS: "PROGRESS",
            TestExecutionStatus.SUCCESS: "SUCCESS",
            TestExecutionStatus.FAILURE: "FAILURE"
        }
        
        response = {"status": status_map.get(test_result.status, "PENDING")}
        
        if test_result.result:
            response["result"] = test_result.result
        
        if test_result.error:
            response["error"] = test_result.error
        
        return response
        
    except Exception as e:
        logger.error(f"Error getting task status: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting task status: {str(e)}"
        )


@router.post("/execute/scan/{scan_id}")
def execute_test_suite(
    scan_id: int,
    variables: Optional[Dict[str, Any]] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Execute all test cases associated with a security scan.
    
    - **scan_id**: ID of the scan
    - **variables**: Optional variables for test execution
    
    Returns list of task IDs for polling.
    """
    if variables is None:
        variables = {}
    
    try:
        # TODO: Get test cases associated with scan
        # For now, return empty list until test-scan association is defined
        
        logger.info(f"Executing test suite for scan {scan_id}")
        
        return {
            "task_ids": [],
            "message": "Test suite execution started"
        }
        
    except Exception as e:
        logger.error(f"Error executing test suite: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error executing test suite: {str(e)}"
        )


@router.get("/results/{scan_id}")
def get_test_results(
    scan_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get paginated test results for a scan.
    
    - **scan_id**: ID of the scan
    - **page**: Page number (default 1)
    - **page_size**: Items per page (default 10, max 100)
    
    Returns list of test results with pagination metadata.
    """
    try:
        # TODO: Get results associated with scan
        # For now, return empty placeholder
        
        return {
            "results": [],
            "page": page,
            "page_size": page_size,
            "total": 0
        }
        
    except Exception as e:
        logger.error(f"Error getting test results: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting test results: {str(e)}"
        )


@router.get("/statistics/{scan_id}", response_model=TestStatisticsResponse)
def get_test_statistics(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get aggregated test statistics for a scan.
    
    - **scan_id**: ID of the scan
    
    Returns test pass/fail statistics and breakdown by risk level.
    """
    try:
        # TODO: Calculate statistics for tests associated with scan
        # For now, return zeros
        
        return {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "pending": 0,
            "success_rate": 0.0,
            "by_risk_level": {}
        }
        
    except Exception as e:
        logger.error(f"Error getting test statistics: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting test statistics: {str(e)}"
        )
