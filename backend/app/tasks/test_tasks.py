"""
Celery Tasks for Test Execution
"""
from celery import Task
from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import TestCase, TestResult, TestCaseStatus, Scan
from app.services.test_execution_service import TestExecutionService
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class DatabaseTask(Task):
    """Base task with database session management"""
    _db = None

    @property
    def db(self):
        if self._db is None:
            self._db = SessionLocal()
        return self._db

    def after_return(self, *args, **kwargs):
        if self._db is not None:
            self._db.close()
            self._db = None


@celery_app.task(base=DatabaseTask, bind=True, name="app.tasks.test_tasks.execute_test_case_task")
def execute_test_case_task(self, test_case_id: int, target_url: str):
    """
    Execute a single test case asynchronously.
    
    Args:
        test_case_id: ID of the test case to execute
        target_url: Target URL for the test
        
    Returns:
        dict: Test execution result
    """
    db = self.db
    
    try:
        # Get test case from database
        test_case = db.query(TestCase).filter(TestCase.id == test_case_id).first()
        
        if not test_case:
            logger.error(f"Test case {test_case_id} not found")
            return {
                "success": False,
                "error": "Test case not found"
            }
        
        logger.info(f"Starting execution of test case {test_case_id}: {test_case.name}")
        
        # Update test case status
        test_case.status = TestCaseStatus.RUNNING
        db.commit()
        
        # Update Celery task state
        self.update_state(
            state="PROGRESS",
            meta={
                "test_case_id": test_case_id,
                "status": "Running",
                "message": f"Executing test case: {test_case.name}"
            }
        )
        
        # Execute the test case
        test_result = TestExecutionService.execute_test_case(
            test_case=test_case,
            target_url=target_url,
            db=db
        )
        
        logger.info(f"Test case {test_case_id} execution completed. Passed: {test_result.passed}")
        
        return {
            "success": True,
            "test_result_id": test_result.id,
            "test_case_id": test_case_id,
            "passed": test_result.passed,
            "status": test_result.status,
            "execution_time_ms": test_result.execution_time_ms
        }
        
    except Exception as e:
        logger.error(f"Error executing test case {test_case_id}: {e}", exc_info=True)
        return {
            "success": False,
            "test_case_id": test_case_id,
            "error": str(e)
        }


@celery_app.task(base=DatabaseTask, bind=True, name="app.tasks.test_tasks.execute_test_suite_task")
def execute_test_suite_task(self, scan_id: int):
    """
    Execute all test cases for a scan asynchronously.
    
    Args:
        scan_id: ID of the scan to execute tests for
        
    Returns:
        dict: Test suite execution summary
    """
    db = self.db
    
    try:
        # Get scan from database
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        
        if not scan:
            logger.error(f"Scan {scan_id} not found")
            return {
                "success": False,
                "error": "Scan not found"
            }
        
        # Get all test cases for this scan
        test_cases = db.query(TestCase).filter(TestCase.scan_id == scan_id).all()
        
        if not test_cases:
            logger.warning(f"No test cases found for scan {scan_id}")
            return {
                "success": True,
                "scan_id": scan_id,
                "message": "No test cases to execute"
            }
        
        logger.info(f"Starting test suite execution for scan {scan_id} with {len(test_cases)} test cases")
        
        # Update Celery task state
        self.update_state(
            state="PROGRESS",
            meta={
                "scan_id": scan_id,
                "total_tests": len(test_cases),
                "completed": 0,
                "status": "Initializing test suite"
            }
        )
        
        # Execute test suite
        summary = TestExecutionService.execute_test_suite(
            test_cases=test_cases,
            scan_id=scan_id,
            target_url=scan.target_url,
            db=db
        )
        
        logger.info(f"Test suite execution for scan {scan_id} completed")
        logger.info(f"Results: {summary['passed']} passed, {summary['failed']} failed")
        
        return {
            "success": True,
            **summary
        }
        
    except Exception as e:
        logger.error(f"Error executing test suite for scan {scan_id}: {e}", exc_info=True)
        return {
            "success": False,
            "scan_id": scan_id,
            "error": str(e)
        }


@celery_app.task(base=DatabaseTask, bind=True, name="app.tasks.test_tasks.generate_and_execute_tests_task")
def generate_and_execute_tests_task(self, scan_id: int, threat_model: dict):
    """
    Generate test cases from a threat model and execute them.
    This task integrates the threat modeler → test generator → executor pipeline.
    
    Args:
        scan_id: ID of the scan
        threat_model: Threat model data from threat modeler
        
    Returns:
        dict: Generation and execution results
    """
    db = self.db
    
    try:
        # Get scan from database
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        
        if not scan:
            logger.error(f"Scan {scan_id} not found")
            return {
                "success": False,
                "error": "Scan not found"
            }
        
        logger.info(f"Starting test generation and execution for scan {scan_id}")
        
        # Update Celery task state
        self.update_state(
            state="PROGRESS",
            meta={
                "scan_id": scan_id,
                "step": "Generating test cases",
                "progress": 10
            }
        )
        
        # Import test case generator
        from app.ai_modules.test_case_generator import TestCaseGenerator
        
        # Generate test cases from threat model
        test_generator = TestCaseGenerator()
        generated_tests = test_generator.generate_tests(threat_model)
        
        logger.info(f"Generated {len(generated_tests)} test cases for scan {scan_id}")
        
        # Update Celery task state
        self.update_state(
            state="PROGRESS",
            meta={
                "scan_id": scan_id,
                "step": "Saving test cases to database",
                "progress": 40,
                "generated_tests": len(generated_tests)
            }
        )
        
        # Save generated test cases to database
        saved_test_cases = []
        for test_data in generated_tests:
            test_case = TestCase(
                scan_id=scan_id,
                user_id=scan.user_id,
                name=test_data.get("name", "Generated Test"),
                description=test_data.get("description", ""),
                test_type=test_data.get("test_type", "general"),
                severity=test_data.get("severity", "medium"),
                test_steps=test_data.get("test_steps", []),
                expected_result=test_data.get("expected_result", ""),
                tags=test_data.get("tags", []),
                source_threat_model=threat_model
            )
            db.add(test_case)
            saved_test_cases.append(test_case)
        
        db.commit()
        logger.info(f"Saved {len(saved_test_cases)} test cases to database")
        
        # Update Celery task state
        self.update_state(
            state="PROGRESS",
            meta={
                "scan_id": scan_id,
                "step": "Executing test cases",
                "progress": 50,
                "saved_tests": len(saved_test_cases)
            }
        )
        
        # Execute the test suite
        summary = TestExecutionService.execute_test_suite(
            test_cases=saved_test_cases,
            scan_id=scan_id,
            target_url=scan.target_url,
            db=db
        )
        
        logger.info(f"Test suite execution completed for scan {scan_id}")
        logger.info(f"Results: {summary['passed']} passed, {summary['failed']} failed")
        
        return {
            "success": True,
            "scan_id": scan_id,
            "generated_tests": len(generated_tests),
            "saved_tests": len(saved_test_cases),
            "execution_summary": summary
        }
        
    except ImportError as e:
        logger.error(f"Failed to import TestCaseGenerator: {e}")
        return {
            "success": False,
            "scan_id": scan_id,
            "error": "Test case generator module not found"
        }
    except Exception as e:
        logger.error(f"Error in generate and execute tests for scan {scan_id}: {e}", exc_info=True)
        return {
            "success": False,
            "scan_id": scan_id,
            "error": str(e)
        }
