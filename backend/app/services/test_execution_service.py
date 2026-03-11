"""
Test Execution Service - Handles test case execution and result tracking.
"""

import logging
import json
import time
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from app.models import TestCase, TestResult, TestCaseStatus, Vulnerability
from app.database import get_db

logger = logging.getLogger(__name__)


class TestExecutionService:
    """Service for executing test cases and tracking results"""

    @staticmethod
    def execute_test_case(
        test_case: TestCase,
        target_url: str,
        db: Session,
        timeout: int = 30
    ) -> TestResult:
        """
        Execute a single test case against a target.
        
        Args:
            test_case: TestCase object to execute
            target_url: Target URL for the test
            db: Database session
            timeout: Test execution timeout in seconds
            
        Returns:
            TestResult object with execution results
        """
        start_time = time.time()
        passed = False
        error_message = None
        output = None
        status = TestCaseStatus.RUNNING

        try:
            # Execute test steps
            logger.info(f"Starting execution of test case {test_case.id}: {test_case.name}")
            
            result = TestExecutionService._execute_test_steps(
                test_case=test_case,
                target_url=target_url,
                timeout=timeout
            )
            
            passed = result.get("passed", False)
            output = result.get("output", "")
            error_message = result.get("error", None)
            status = TestCaseStatus.PASSED if passed else TestCaseStatus.FAILED

        except Exception as e:
            logger.error(f"Error executing test case {test_case.id}: {e}")
            error_message = str(e)
            status = TestCaseStatus.FAILED
            passed = False

        # Calculate execution time
        execution_time_ms = int((time.time() - start_time) * 1000)

        # Create test result record
        test_result = TestResult(
            test_case_id=test_case.id,
            scan_id=test_case.scan_id,
            user_id=test_case.user_id,
            status=status,
            passed=passed,
            output=output,
            error_message=error_message,
            execution_time_ms=execution_time_ms,
            test_environment={
                "target_url": target_url,
                "test_type": test_case.test_type,
                "executed_at": datetime.utcnow().isoformat()
            }
        )

        # Update test case status
        test_case.status = status
        test_case.actual_result = output
        test_case.execution_count += 1
        test_case.last_executed_at = datetime.utcnow()

        # Save to database
        db.add(test_result)
        db.commit()
        db.refresh(test_result)

        logger.info(f"Test case {test_case.id} execution completed. Passed: {passed}")
        return test_result

    @staticmethod
    def _execute_test_steps(
        test_case: TestCase,
        target_url: str,
        timeout: int
    ) -> Dict[str, Any]:
        """
        Execute the individual test steps for a test case.
        
        Args:
            test_case: TestCase with steps to execute
            target_url: Target URL
            timeout: Execution timeout
            
        Returns:
            Dictionary with test result data
        """
        test_steps = test_case.test_steps
        results = {
            "passed": False,
            "output": "",
            "error": None
        }

        try:
            # Execute each test step
            step_results = []
            for i, step in enumerate(test_steps):
                step_result = TestExecutionService._execute_single_step(
                    step=step,
                    target_url=target_url,
                    step_number=i + 1
                )
                step_results.append(step_result)

            # Evaluate if all steps passed
            all_passed = all(sr.get("passed", False) for sr in step_results)
            
            results["passed"] = all_passed
            results["output"] = json.dumps(step_results, indent=2)

        except Exception as e:
            results["error"] = str(e)
            logger.error(f"Error in test step execution: {e}")

        return results

    @staticmethod
    def _execute_single_step(
        step: Dict[str, Any],
        target_url: str,
        step_number: int
    ) -> Dict[str, Any]:
        """
        Execute a single test step.
        
        Args:
            step: Step configuration from test case
            target_url: Target URL
            step_number: Sequential step number
            
        Returns:
            Dictionary with step execution result
        """
        result = {
            "step": step_number,
            "step_name": step.get("name", f"Step {step_number}"),
            "passed": False,
            "message": ""
        }

        try:
            step_type = step.get("type", "http_request")
            
            if step_type == "http_request":
                result = TestExecutionService._execute_http_step(step, target_url)
            elif step_type == "validation":
                result = TestExecutionService._execute_validation_step(step)
            elif step_type == "injection":
                result = TestExecutionService._execute_injection_step(step, target_url)
            else:
                result["message"] = f"Unknown step type: {step_type}"

            result["step"] = step_number
            result["step_name"] = step.get("name", f"Step {step_number}")

        except Exception as e:
            result["message"] = str(e)
            logger.error(f"Error executing step {step_number}: {e}")

        return result

    @staticmethod
    def _execute_http_step(
        step: Dict[str, Any],
        target_url: str
    ) -> Dict[str, Any]:
        """Execute an HTTP request test step"""
        import requests
        
        result = {"passed": False, "message": ""}

        try:
            method = step.get("method", "GET").upper()
            endpoint = step.get("endpoint", "/")
            headers = step.get("headers", {})
            body = step.get("body", None)
            expected_status = step.get("expected_status", 200)

            url = f"{target_url.rstrip('/')}{endpoint}"
            
            # Execute HTTP request
            if method == "GET":
                response = requests.get(url, headers=headers, timeout=10)
            elif method == "POST":
                response = requests.post(url, json=body, headers=headers, timeout=10)
            elif method == "PUT":
                response = requests.put(url, json=body, headers=headers, timeout=10)
            elif method == "DELETE":
                response = requests.delete(url, headers=headers, timeout=10)
            else:
                result["message"] = f"Unsupported HTTP method: {method}"
                return result

            # Check response
            result["passed"] = response.status_code == expected_status
            result["message"] = f"HTTP {method} {endpoint}: {response.status_code} (expected {expected_status})"

        except requests.exceptions.RequestException as e:
            result["message"] = f"HTTP request failed: {str(e)}"
        except Exception as e:
            result["message"] = f"Error executing HTTP step: {str(e)}"

        return result

    @staticmethod
    def _execute_validation_step(
        step: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a validation/assertion test step"""
        result = {"passed": False, "message": ""}

        try:
            validation_type = step.get("validation_type", "contains")
            expected_value = step.get("expected_value", "")
            actual_value = step.get("actual_value", "")

            if validation_type == "contains":
                result["passed"] = expected_value in str(actual_value)
            elif validation_type == "equals":
                result["passed"] = expected_value == actual_value
            elif validation_type == "not_contains":
                result["passed"] = expected_value not in str(actual_value)
            else:
                result["message"] = f"Unknown validation type: {validation_type}"

            if result["passed"]:
                result["message"] = f"Validation passed: {validation_type}"
            else:
                result["message"] = f"Validation failed: expected '{expected_value}' but got '{actual_value}'"

        except Exception as e:
            result["message"] = f"Error in validation: {str(e)}"

        return result

    @staticmethod
    def _execute_injection_step(
        step: Dict[str, Any],
        target_url: str
    ) -> Dict[str, Any]:
        """Execute an injection attack test step (SQL injection, XSS, etc.)"""
        import requests
        
        result = {"passed": False, "message": ""}

        try:
            injection_type = step.get("injection_type", "sql")
            payload = step.get("payload", "")
            endpoint = step.get("endpoint", "/")
            parameter = step.get("parameter", "id")

            url = f"{target_url.rstrip('/')}{endpoint}"
            
            # Build injection request
            if injection_type == "sql":
                params = {parameter: payload}
                response = requests.get(url, params=params, timeout=10)
            elif injection_type == "xss":
                params = {parameter: payload}
                response = requests.get(url, params=params, timeout=10)
            else:
                result["message"] = f"Unknown injection type: {injection_type}"
                return result

            # Check if injection was successful (vulnerability detected)
            # This is a simplified check - real implementation would be more complex
            result["passed"] = response.status_code in [200, 500]  # Both could indicate vulnerability
            result["message"] = f"{injection_type.upper()} injection test completed. Status: {response.status_code}"

        except requests.exceptions.RequestException as e:
            result["message"] = f"Injection test failed: {str(e)}"
        except Exception as e:
            result["message"] = f"Error executing injection step: {str(e)}"

        return result

    @staticmethod
    def execute_test_suite(
        test_cases: List[TestCase],
        scan_id: int,
        target_url: str,
        db: Session
    ) -> Dict[str, Any]:
        """
        Execute a complete test suite (multiple test cases).
        
        Args:
            test_cases: List of TestCase objects to execute
            scan_id: Associated scan ID
            target_url: Target URL for testing
            db: Database session
            
        Returns:
            Summary of test execution results
        """
        logger.info(f"Starting test suite execution: {len(test_cases)} tests for scan {scan_id}")

        test_results = []
        passed_count = 0
        failed_count = 0

        for test_case in test_cases:
            try:
                result = TestExecutionService.execute_test_case(
                    test_case=test_case,
                    target_url=target_url,
                    db=db
                )
                test_results.append(result)

                if result.passed:
                    passed_count += 1
                else:
                    failed_count += 1

            except Exception as e:
                logger.error(f"Failed to execute test case {test_case.id}: {e}")
                failed_count += 1

        summary = {
            "scan_id": scan_id,
            "total_tests": len(test_cases),
            "passed": passed_count,
            "failed": failed_count,
            "success_rate": (passed_count / len(test_cases) * 100) if test_cases else 0,
            "test_results": [tr.to_dict() for tr in test_results],
            "executed_at": datetime.utcnow().isoformat()
        }

        logger.info(f"Test suite execution completed. Passed: {passed_count}/{len(test_cases)}")
        return summary

    @staticmethod
    def get_test_results(
        scan_id: int,
        db: Session,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """Get test results for a scan with pagination"""
        query = db.query(TestResult).filter(TestResult.scan_id == scan_id)
        
        total = query.count()
        results = query.order_by(TestResult.executed_at.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()

        return {
            "scan_id": scan_id,
            "total": total,
            "page": page,
            "page_size": page_size,
            "results": [r.to_dict() for r in results]
        }

    @staticmethod
    def get_test_statistics(
        scan_id: int,
        db: Session
    ) -> Dict[str, Any]:
        """Get test execution statistics for a scan"""
        test_results = db.query(TestResult).filter(
            TestResult.scan_id == scan_id
        ).all()

        if not test_results:
            return {
                "scan_id": scan_id,
                "total_tests": 0,
                "passed": 0,
                "failed": 0,
                "success_rate": 0,
                "avg_execution_time_ms": 0
            }

        passed = sum(1 for tr in test_results if tr.passed)
        failed = sum(1 for tr in test_results if not tr.passed)
        total = len(test_results)
        avg_time = sum(tr.execution_time_ms or 0 for tr in test_results) / total if total > 0 else 0

        return {
            "scan_id": scan_id,
            "total_tests": total,
            "passed": passed,
            "failed": failed,
            "success_rate": (passed / total * 100) if total > 0 else 0,
            "avg_execution_time_ms": int(avg_time)
        }
