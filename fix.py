tests_py = "backend/app/api/v1/endpoints/tests.py"
with open(tests_py, "r") as f:
    content = f.read()

# Update ExecuteTestRequest
old = 'class ExecuteTestRequest(BaseModel):\n    """Request model for executing a test case"""\n    pass  # Variables are passed as JSON body directly'
new = 'class ExecuteTestRequest(BaseModel):\n    """Request model for executing a test case"""\n    variables: Optional[Dict[str, Any]] = {}\n    test_case: Optional[Dict[str, Any]] = None'
content = content.replace(old, new)

with open(tests_py, "w") as f:
    f.write(content)
print("Fixed tests.py")
