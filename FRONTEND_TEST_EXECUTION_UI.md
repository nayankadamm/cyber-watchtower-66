# Frontend Test Execution UI Implementation

## Overview
Enhanced the TestCases frontend component with automated test execution capabilities, including variable collection, real-time task status polling, and result display.

## Changes Made

### 1. **API Client Enhancement** (`frontend/src/lib/api.ts`)
Added new `testsAPI` object with test execution endpoints:

```typescript
export const testsAPI = {
  executeTestCase(testCaseId, variables)      // POST /api/v1/tests/execute/{test_case_id}
  getTaskStatus(taskId)                        // GET /api/v1/tests/task-status/{task_id}
  executeTestSuite(scanId)                     // POST /api/v1/tests/execute/scan/{scan_id}
  getTestResults(scanId, page, page_size)      // GET /api/v1/tests/results/{scan_id}
  getTestStatistics(scanId)                    // GET /api/v1/tests/statistics/{scan_id}
}
```

### 2. **TestCases Component Enhancements** (`frontend/src/pages/TestCases.tsx`)

#### New Imports
- `Dialog` components from `ui/dialog` for variable collection modal
- New icons: `Play`, `CheckSquare`, `AlertTriangle` from lucide-react
- `testsAPI` from API layer

#### State Management
Added execution-related state:
- `executingTestId`: Tracks which test is currently executing
- `showVariablesModal`: Controls modal visibility
- `variables`: Stores user-entered variable values
- `requiredVariables`: Lists variables needed for current test
- `executionTaskId`: Celery task ID for polling
- `executionResult`: Current test execution result
- `isExecuting`: Loading indicator during test run
- `executionResults`: Cache of all execution results

#### New Functions

**`extractVariablesFromTestSteps(testCase: TestCase): string[]`**
- Extracts variable placeholders from test command using regex pattern `${VAR}`
- Searches in:
  - Command arguments
  - Preconditions
  - Assertion values
- Returns sorted unique variable names

**`handleOpenExecuteModal(testCase: TestCase)`**
- Opens variable collection modal for the selected test
- Extracts required variables using `extractVariablesFromTestSteps()`
- Initializes empty form fields for each variable
- Clears previous execution results

**`handleExecuteTest()`**
- Validates that all required variables are filled
- Calls `testsAPI.executeTestCase()` with collected variables
- Receives Celery task ID from backend
- Starts polling for task completion via `pollTaskStatus()`

**`pollTaskStatus(taskId: string)`**
- Polls `GET /api/v1/tests/task-status/{taskId}` every 2 seconds
- Updates `executionResult` with task status
- Continues polling while status is "PENDING" or "PROGRESS"
- Shows success/error toast when complete
- Clears poll timeout on completion

**`handleCloseExecutionModal()`**
- Cleans up polling timeout if active
- Resets all execution-related state
- Closes modal

#### UI Components

**Execute Button**
- Positioned on right side of test case header
- Only visible for automated tests: `execution?.mode === "automated"`
- Shows loading state during execution
- Prevents accordion expansion when clicked (uses `stopPropagation()`)

```jsx
{tc.execution?.mode === "automated" && (
  <Button
    size="sm"
    variant="default"
    className="ml-auto"
    onClick={(e) => {
      e.stopPropagation();
      handleOpenExecuteModal(tc);
    }}
    disabled={isExecuting && executingTestId === tc.id}
  >
    <Play className="h-3.5 w-3.5 mr-1.5" />
    {isExecuting && executingTestId === tc.id ? "Executing..." : "Execute"}
  </Button>
)}
```

**Variable Collection Modal**
- Shows before execution if variables are required
- Displays input field for each variable
- Validates all variables are filled before allowing execution
- Shows error toast if validation fails

**Execution Result Display**
- Shows loading spinner while executing
- **Success State**: Green badge + output + execution time
- **Failure State**: Red badge + error message + output
- **No Variables State**: Explains that test can be executed directly

## Feature Behavior

### Execution Flow

1. User clicks "Execute" button on an automated test case
2. Modal opens showing required variables (if any)
3. User fills in variable values
4. User clicks "Execute" in modal
5. Button shows loading state
6. Backend receives request and queues Celery task
7. Frontend polls task status every 2 seconds
8. Modal updates with execution result (pass/fail)
9. User can close modal to view other test cases

### Variable Extraction Example

If a test command is:
```
curl -X POST http://${TARGET_HOST}:${PORT}/api/login \
  -H "Authorization: Bearer ${AUTH_TOKEN}" \
  -d '{"username":"test"}'
```

The modal will show inputs for: `AUTH_TOKEN`, `PORT`, `TARGET_HOST`

### Error Handling

- **Missing Variables**: Prevents execution and shows toast
- **Network Error**: Displays error message in modal
- **Task Failure**: Shows error output in red-themed result display
- **Polling Timeout**: Error toast if status check fails

## Integration Points

- **Backend API**: `/api/v1/tests/execute/{test_case_id}` returns `{task_id}`
- **Celery Integration**: Task status available via `/api/v1/tests/task-status/{task_id}`
- **Test Case Structure**: Uses existing `execution.mode` and `execution.tool` fields
- **Authentication**: Uses existing bearer token from localStorage

## UI/UX Improvements

✅ Conditional rendering (execute button only for automated tests)
✅ Real-time feedback with loading indicators
✅ Clear variable labeling with required indicator (*)
✅ Result display with color coding (green/red)
✅ Monospace font for output/error messages
✅ Max height with scroll for long outputs
✅ Responsive modal design with proper spacing
✅ Clean state management preventing memory leaks

## Testing Recommendations

1. **No Variables Case**: Test with a case that has no `${VAR}` patterns
2. **Multiple Variables**: Test with 2-3 required variables
3. **Variable Extraction**: Verify all variable patterns are found
4. **Result Display**: Mock both success and failure responses
5. **Polling**: Verify polling stops after task completes
6. **Memory Cleanup**: Verify timeouts are cleared on unmount

## Future Enhancements

- [ ] Save variable inputs to localStorage for reuse
- [ ] Batch test execution (execute multiple tests at once)
- [ ] Test execution history / reports
- [ ] Variable presets/profiles for different environments
- [ ] Execution result export (CSV/JSON)
- [ ] Real-time test execution logs (WebSocket)
- [ ] Test scheduling / cron execution

## Files Modified

| File | Changes | Lines Added |
|------|---------|------------|
| `frontend/src/lib/api.ts` | Added testsAPI object | ~46 |
| `frontend/src/pages/TestCases.tsx` | Execute button, modal, polling logic | ~316 |
| **Total** | | **362** |

## Deployment

Push to ToRelease2 branch:
```bash
git push origin ToRelease2
```

Commit: `f9d83e7` - feat: Add automated test execution UI with variable collection
