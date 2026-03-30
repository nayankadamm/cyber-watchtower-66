"""
Celery Tasks for Test Execution
"""
from celery import Task
from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import TestCase, TestResult, TestExecutionStatus
import logging
import json
import subprocess
import time
import re
from datetime import datetime
from typing import Dict, Any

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


def replace_variables_in_command(command: str, variables: Dict[str, str]) -> str:
    """
    Replace variable placeholders in command string.
    
    Supports both {{VAR}} and ${VAR} formats.
    
    Args:
        command: Command string with placeholders
        variables: Dictionary of variable values
        
    Returns:
        Command string with variables replaced
    """
    result = command
    
    # Replace {{VAR}} format
    def replace_double_brace(match):
        var_name = match.group(1)
        return variables.get(var_name, match.group(0))
    
    result = re.sub(r'\{\{([^}]+)\}\}', replace_double_brace, result)
    
    # Replace ${VAR} format
    def replace_dollar_brace(match):
        var_name = match.group(1)
        return variables.get(var_name, match.group(0))
    
    result = re.sub(r'\$\{([^}]+)\}', replace_dollar_brace, result)
    
    return result


def execute_command(command: str, variables: Dict[str, str], timeout: int = 30) -> Dict[str, Any]:
    """
    Execute a shell command with variable substitution.
    
    Args:
        command: Command to execute (may contain variable placeholders)
        variables: Dictionary of variables to substitute
        timeout: Command timeout in seconds
        
    Returns:
        Dictionary with execution result:
        {
            "passed": bool,
            "output": "stdout or error message",
            "execution_time_ms": int,
            "variables_used": dict
        }
    """
    try:
        # Replace variables in command
        resolved_command = replace_variables_in_command(command, variables)
        logger.info(f"Executing: {resolved_command}")
        
        # Record start time
        start_time = time.time()
        
        # Execute command
        result = subprocess.run(
            resolved_command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        # Calculate execution time
        execution_time_ms = int((time.time() - start_time) * 1000)
        
        # Determine if test passed (exit code 0 = success)
        passed = result.returncode == 0
        output = result.stdout if passed else result.stderr
        
        return {
            "passed": passed,
            "output": output[:5000],  # Limit output to 5000 chars
            "execution_time_ms": execution_time_ms,
            "variables_used": variables
        }
        
    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "output": f"Command timed out after {timeout} seconds",
            "execution_time_ms": timeout * 1000,
            "variables_used": variables
        }
    except Exception as e:
        return {
            "passed": False,
            "output": f"Error executing command: {str(e)}",
            "execution_time_ms": 0,
            "variables_used": variables
        }


@celery_app.task(base=DatabaseTask, bind=True)
def execute_test_case_task(
    self,
    test_result_id: int,
    test_case_data: dict,
    variables: Dict[str, str]
):
    """
    Execute a test case and store results.
    
    Args:
        test_result_id: ID of the TestResult to update
        test_case_id: ID of the TestCase to execute
        variables: Dictionary of variables for test execution
    """
    db = self.db
    test_result = None
    
    try:
        # Get test result
        test_result = db.query(TestResult).filter(
            TestResult.id == test_result_id
        ).first()
        
        if not test_result:
            logger.error(f"TestResult {test_result_id} not found")
            return {"status": "failure", "error": "TestResult not found"}
        
        # Get test case
        test_case = test_case_data
        if not test_case:
            logger.error("Test case data not provided to Celery task")
            test_result.status = TestExecutionStatus.FAILURE.value
            test_result.error = "Test case data not provided"
            db.commit()
            return {"status": "failure", "error": "Test case data not provided"}
        
        # Update status to PROGRESS
        test_result.status = TestExecutionStatus.PROGRESS.value
        test_result.celery_task_id = self.request.id
        db.commit()
        
        # Check if test is automated
        if not test_case.get("execution"):
            test_result.status = TestExecutionStatus.FAILURE.value
            test_result.error = "Test case has no execution configuration"
            db.commit()
            return {"status": "failure", "error": "Test case has no execution configuration"}
        
        # Execute test case
        execution_config = test_case.get("execution")
        if isinstance(execution_config, str):
            execution_config = json.loads(execution_config)
        
        # Extract commands - handle both array format and structured format
        commands = []
        
        if isinstance(execution_config, list):
            # Format: [{"command": "curl ..."}, ...]
            commands = [item.get("command") for item in execution_config if isinstance(item, dict) and "command" in item]
        elif isinstance(execution_config, dict):
            # Format: {"mode": "automated", "tool": {"command": [...]}}
            if execution_config.get("mode") == "automated":
                tool_config = execution_config.get("tool", {})
                commands = tool_config.get("command", [])
            else:
                # Also try to extract from top-level command array
                commands = execution_config.get("command", [])
        
        if not commands:
            raise ValueError("No commands defined for execution")
        
        # Execute all commands (typically just one)
        all_outputs = []
        all_passed = True
        total_time_ms = 0
        
        for cmd in commands:
            result = execute_command(cmd, variables)
            all_outputs.append(result.get("output", ""))
            all_passed = all_passed and result.get("passed", False)
            total_time_ms += result.get("execution_time_ms", 0)
        
        # Store result
        test_result.status = (TestExecutionStatus.SUCCESS if all_passed else TestExecutionStatus.FAILURE).value
        test_result.result = {
            "passed": all_passed,
            "output": "\n".join(all_outputs),
            "execution_time_ms": total_time_ms,
            "variables_used": variables
        }
        
        logger.info(f"Test {test_case.get('id')} executed: {'PASSED' if all_passed else 'FAILED'}")
        
    except Exception as e:
        logger.error(f"Error executing test: {str(e)}", exc_info=True)
        if test_result:
            test_result.status = TestExecutionStatus.FAILURE.value
            test_result.error = str(e)
    
    finally:
        if test_result:
            db.commit()
    
    return {
        "status": "success",
        "test_case_id": test_case.get("id"),
        "passed": test_result and test_result.result and test_result.result.get("passed", False) if test_result else False
    }
