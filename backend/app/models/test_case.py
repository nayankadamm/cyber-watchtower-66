"""
Test Case models - Database tables for test cases and their execution results.
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SQLEnum, JSON, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base


class TestExecutionStatus(str, enum.Enum):
    """Enum for test execution status"""
    PENDING = "pending"
    PROGRESS = "progress"
    SUCCESS = "success"
    FAILURE = "failure"


class TestCase(Base):
    """
    Test Case model - represents a security test case.
    
    Relationships:
    - Many test cases belong to one user (creator)
    - One test case can have many execution results
    """
    __tablename__ = "test_cases"

    id = Column(String, primary_key=True, index=True)  # e.g., "TC-001"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Test metadata
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    risk_level = Column(String, nullable=True, default="medium")  # critical, high, medium, low
    category = Column(String, nullable=True)  # SQL Injection, XSS, etc.
    test_type = Column(String, nullable=False, default="automated")  # automated, manual
    
    # Test execution configuration (JSON)
    # Format: {
    #   "mode": "automated",
    #   "tool": {
    #     "name": "curl",
    #     "command": ["curl {{base_url}}/api/test"]
    #   }
    # }
    execution = Column(JSON, nullable=True)
    
    # Test steps
    preconditions = Column(JSON, nullable=True)  # List of preconditions
    assertions = Column(JSON, nullable=True)      # List of assertions/validations
    expected_results = Column(Text, nullable=True)
    
    # Test source and tracking
    source = Column(String, nullable=True)  # e.g., "threat_model_report_123"
    tags = Column(JSON, nullable=True)      # List of tags for categorization
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    execution_results = relationship("TestResult", back_populates="test_case", cascade="all, delete-orphan")


class TestResult(Base):
    """
    Test Result model - represents the execution result of a test case.
    
    Stores the outcome of running a test case with specific variables/parameters.
    """
    __tablename__ = "test_results"

    id = Column(Integer, primary_key=True, index=True)
    test_case_id = Column(String, ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Task tracking (Celery)
    celery_task_id = Column(String, nullable=True, index=True)  # For polling task status
    
    # Execution status
    status = Column(SQLEnum(TestExecutionStatus), nullable=False, default=TestExecutionStatus.PENDING.value, index=True)
    
    # Execution result data
    # Format for result: {
    #   "passed": true/false,
    #   "output": "response body or error message",
    #   "execution_time_ms": 1234,
    #   "variables_used": { "base_url": "http://localhost:8000" }
    # }
    result = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)  # Error message if execution failed
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    test_case = relationship("TestCase", back_populates="execution_results")
