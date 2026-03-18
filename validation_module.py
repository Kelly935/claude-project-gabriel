"""
Validation Module for Autonomous GAIA Agent

This module validates execution results against task requirements,
providing detailed error analysis and suggestions for fixes.
"""

from typing import Any, List, Tuple, Optional, Dict
from dataclasses import dataclass

from task_parser import ParsedTask
from execution_module import ExecutionContext


@dataclass
class ValidationIssue:
    """Represents a validation failure"""
    severity: str  # 'error', 'warning', 'info'
    category: str  # 'type', 'format', 'logic', 'completeness'
    message: str
    expected: Any
    actual: Any
    suggestion: str  # How to fix


@dataclass
class ValidationReport:
    """Complete validation report"""
    is_valid: bool
    issues: List[ValidationIssue]
    score: float  # 0.0-1.0, how close to correct
    summary: str


class ValidationModule:
    """
    Validates task outputs against requirements.
    
    Validation Layers:
    1. Type validation - Correct data type
    2. Format validation - Correct structure/format
    3. Constraint validation - All constraints satisfied
    4. Logical validation - Output makes sense
    5. Completeness validation - Nothing missing
    """
    
    def validate(self, output: Any, task: ParsedTask, 
                 context: Optional[ExecutionContext] = None) -> ValidationReport:
        """
        Comprehensive validation of output.
        
        Args:
            output: The result to validate
            task: Original parsed task
            context: Execution context (optional, for detailed checks)
            
        Returns:
            ValidationReport with issues and suggestions
        """
        issues = []
        
        # Layer 1: Type validation
        type_issues = self._validate_type(output, task)
        issues.extend(type_issues)
        
        # Layer 2: Format validation
        format_issues = self._validate_format(output, task)
        issues.extend(format_issues)
        
        # Layer 3: Constraint validation
        constraint_issues = self._validate_constraints(output, task, context)
        issues.extend(constraint_issues)
        
        # Layer 4: Logical validation
        logic_issues = self._validate_logic(output, task)
        issues.extend(logic_issues)
        
        # Layer 5: Completeness validation
        completeness_issues = self._validate_completeness(output, task)
        issues.extend(completeness_issues)
        
        # Determine if valid (no errors, warnings OK)
        is_valid = not any(issue.severity == 'error' for issue in issues)
        
        # Compute score
        score = self._compute_score(output, task, issues)
        
        # Generate summary
        summary = self._generate_summary(is_valid, issues)
        
        return ValidationReport(
            is_valid=is_valid,
            issues=issues,
            score=score,
            summary=summary
        )
    
    def _validate_type(self, output: Any, task: ParsedTask) -> List[ValidationIssue]:
        """Validate output data type"""
        issues = []
        expected_type = task.expected_output_type
        
        if expected_type == 'unknown':
            # Can't validate if we don't know expected type
            return issues
        
        actual_type = type(output).__name__
        
        # Map expected type strings to Python types
        type_map = {
            'list': list,
            'dict': dict,
            'string': str,
            'str': str,
            'integer': int,
            'int': int,
            'float': float,
            'boolean': bool,
            'tuple': tuple
        }
        
        expected_python_type = type_map.get(expected_type)
        
        if expected_python_type and not isinstance(output, expected_python_type):
            issues.append(ValidationIssue(
                severity='error',
                category='type',
                message=f"Output has wrong type",
                expected=expected_type,
                actual=actual_type,
                suggestion=f"Convert output to {expected_type} or fix generation logic"
            ))
        
        return issues
    
    def _validate_format(self, output: Any, task: ParsedTask) -> List[ValidationIssue]:
        """Validate output format"""
        issues = []
        
        for constraint in task.constraints:
            if 'format: single_sentence' in constraint:
                if not isinstance(output, str):
                    issues.append(ValidationIssue(
                        severity='error',
                        category='format',
                        message="Output should be a single sentence string",
                        expected='string',
                        actual=type(output).__name__,
                        suggestion="Convert output to string and ensure it's one sentence"
                    ))
                elif isinstance(output, str):
                    # Check if it's actually a single sentence
                    sentence_count = output.count('.') + output.count('!') + output.count('?')
                    if sentence_count > 1:
                        issues.append(ValidationIssue(
                            severity='warning',
                            category='format',
                            message="Output contains multiple sentences",
                            expected='1 sentence',
                            actual=f'{sentence_count} sentences',
                            suggestion="Combine into a single sentence or take only the first"
                        ))
        
        return issues
    
    def _validate_constraints(self, output: Any, task: ParsedTask,
                             context: Optional[ExecutionContext]) -> List[ValidationIssue]:
        """
        Validate all constraints are satisfied.
        
        This is the MOST CRITICAL validation layer for catching logic errors.
        """
        issues = []
        
        for constraint in task.constraints:
            if 'filter:' in constraint:
                # Validate filtering was applied correctly
                filter_desc = constraint.split('filter:')[1].strip()
                
                if 'even' in filter_desc and isinstance(output, list):
                    # Check all output elements are from even input numbers
                    # This catches the Task 1 error (squares of ALL vs squares of EVEN)
                    non_even_squares = []
                    
                    # Need to check if the VALUES in output came from even numbers
                    # e.g., if output is [4, 16], we need to verify 2^2=4, 4^2=16 (not 1^2, 3^2)
                    if context and 'entities' in context.data:
                        entities = context.data['entities']
                        if 'example_list' in entities:
                            input_list = entities['example_list']
                            # Get even numbers from input
                            even_inputs = [x for x in input_list if isinstance(x, int) and x % 2 == 0]
                            # Expected output (for square operation)
                            expected_output = [x**2 for x in even_inputs]
                            
                            if output != expected_output:
                                issues.append(ValidationIssue(
                                    severity='error',
                                    category='logic',
                                    message="Filter constraint not satisfied: output contains squares of non-even numbers",
                                    expected=expected_output,
                                    actual=output,
                                    suggestion="Apply filter BEFORE transformation (square only the even numbers)"
                                ))
            
            elif 'transform: reverse' in constraint:
                # For Task 3: Check if words were reversed (not the list)
                if isinstance(output, list) and len(output) > 0:
                    # Check if elements look reversed
                    # This is heuristic - proper validation needs input data
                    if context and 'entities' in context.data:
                        entities = context.data['entities']
                        if 'example_list' in entities:
                            input_list = entities['example_list']
                            # Check if words were actually reversed
                            # Expected: each word reversed individually
                            expected_reversed = [str(word)[::-1] for word in input_list]
                            
                            # Check if output contains reversed words
                            output_has_reversals = any(
                                item in expected_reversed for item in output
                            )
                            
                            if not output_has_reversals:
                                issues.append(ValidationIssue(
                                    severity='error',
                                    category='logic',
                                    message="Transform constraint not satisfied: words not reversed",
                                    expected="Each word reversed",
                                    actual="Words appear unchanged or list reversed instead",
                                    suggestion="Apply reverse to EACH element (word[::-1]), not to the list"
                                ))
            
            elif 'transform: capitalize' in constraint:
                if isinstance(output, list):
                    # Check if all string elements are capitalized
                    uncapitalized = [x for x in output if isinstance(x, str) and not x[0].isupper()]
                    if uncapitalized:
                        issues.append(ValidationIssue(
                            severity='error',
                            category='logic',
                            message=f"Transform constraint not satisfied: {len(uncapitalized)} elements not capitalized",
                            expected="All elements capitalized",
                            actual=f"{uncapitalized} not capitalized",
                            suggestion="Apply .capitalize() to each string element"
                        ))
            
            elif 'sort' in constraint:
                if isinstance(output, list) and len(output) > 1:
                    # Check if sorted
                    expected_sorted = sorted(output)
                    if output != expected_sorted:
                        issues.append(ValidationIssue(
                            severity='error',
                            category='logic',
                            message="Sort constraint not satisfied",
                            expected=expected_sorted,
                            actual=output,
                            suggestion="Apply sorted() to the list"
                        ))
        
        return issues
    
    def _validate_logic(self, output: Any, task: ParsedTask) -> List[ValidationIssue]:
        """Validate logical correctness"""
        issues = []
        
        # Check for common logical issues
        
        # 1. Empty output (usually wrong)
        if output is None:
            issues.append(ValidationIssue(
                severity='error',
                category='logic',
                message="Output is None",
                expected="Non-None value",
                actual=None,
                suggestion="Check if function/code actually returns a value"
            ))
        
        elif isinstance(output, (list, str, dict)) and len(output) == 0:
            issues.append(ValidationIssue(
                severity='warning',
                category='logic',
                message="Output is empty",
                expected="Non-empty result",
                actual="Empty collection",
                suggestion="Verify logic doesn't over-filter or check for edge cases"
            ))
        
        # 2. Output same as input (might indicate no processing)
        if task.entities.get('example_list') == output:
            issues.append(ValidationIssue(
                severity='warning',
                category='logic',
                message="Output identical to input",
                expected="Transformed data",
                actual="Unchanged data",
                suggestion="Verify transformations are actually applied"
            ))
        
        return issues
    
    def _validate_completeness(self, output: Any, task: ParsedTask) -> List[ValidationIssue]:
        """Validate output is complete"""
        issues = []
        
        # Check if all required elements are present
        # This is task-specific, so we use heuristics
        
        if task.task_type.value == 'coding':
            # For coding tasks, check if output is executable code
            if isinstance(output, str) and 'def ' in output:
                # Looks like function code - good
                pass
            elif callable(output):
                # It's a function object - also good
                pass
            else:
                issues.append(ValidationIssue(
                    severity='info',
                    category='completeness',
                    message="Output doesn't appear to be a function",
                    expected="Function code or callable",
                    actual=type(output).__name__,
                    suggestion="Ensure output is the requested function"
                ))
        
        return issues
    
    def _compute_score(self, output: Any, task: ParsedTask, 
                      issues: List[ValidationIssue]) -> float:
        """
        Compute a score (0-1) for how correct the output is.
        
        Scoring:
        - Start at 1.0
        - Subtract for each issue based on severity
        """
        score = 1.0
        
        for issue in issues:
            if issue.severity == 'error':
                score -= 0.3
            elif issue.severity == 'warning':
                score -= 0.1
            # 'info' doesn't reduce score
        
        return max(0.0, score)
    
    def _generate_summary(self, is_valid: bool, issues: List[ValidationIssue]) -> str:
        """Generate human-readable summary"""
        if is_valid:
            if not issues:
                return "✓ Output is valid and meets all requirements"
            else:
                warning_count = sum(1 for i in issues if i.severity == 'warning')
                return f"✓ Output is valid with {warning_count} warning(s)"
        else:
            error_count = sum(1 for i in issues if i.severity == 'error')
            return f"✗ Output is invalid with {error_count} error(s)"
    
    def debug_task_failure(self, task: ParsedTask, agent_output: Any,
                          expected_output: Any, error: Optional[str],
                          suspected_module: str) -> Dict[str, Any]:
        """
        Analyze a failed task and provide debugging insights.
        
        This is specifically for debugging the three failed tasks.
        """
        analysis = {
            'task': task.raw_text,
            'agent_output': agent_output,
            'expected_output': expected_output,
            'error': error,
            'suspected_module': suspected_module,
            'root_cause': None,
            'diagnosis': [],
            'recommendations': []
        }
        
        # Perform validation
        if agent_output is not None:
            validation = self.validate(agent_output, task)
            analysis['validation_issues'] = [
                {
                    'severity': issue.severity,
                    'category': issue.category,
                    'message': issue.message,
                    'suggestion': issue.suggestion
                }
                for issue in validation.issues
            ]
        
        # Specific diagnosis based on error patterns
        
        # Pattern 1: Wrong values but correct type (logic error)
        if agent_output != expected_output and type(agent_output) == type(expected_output):
            analysis['root_cause'] = 'Logic Error: Incorrect operation sequence or filtering'
            analysis['diagnosis'].append(
                "Output type is correct but values are wrong - indicates constraint misinterpretation"
            )
            
            # Check if it's a filtering issue (Task 1 pattern)
            if isinstance(agent_output, list) and isinstance(expected_output, list):
                if len(agent_output) > len(expected_output):
                    analysis['diagnosis'].append(
                        "Output has more elements than expected - likely missing a filter"
                    )
                    analysis['recommendations'].append(
                        "Review filter constraints: ensure filtering happens BEFORE transformations"
                    )
                
                elif set(agent_output) != set(expected_output):
                    analysis['diagnosis'].append(
                        "Output has different values - transformation may be applied incorrectly"
                    )
                    analysis['recommendations'].append(
                        "Check order of operations in reasoning engine"
                    )
        
        # Pattern 2: TypeError indicates type confusion (Task 3 pattern)
        if error and 'TypeError' in error:
            analysis['root_cause'] = 'Type Error: Operating on wrong data type'
            analysis['diagnosis'].append(
                "TypeError indicates operation applied to wrong type - likely element vs collection confusion"
            )
            analysis['recommendations'].append(
                "Add explicit type checking in parser to identify element type"
            )
            analysis['recommendations'].append(
                "In reasoning engine, distinguish element-wise ops from collection ops"
            )
            analysis['recommendations'].append(
                "In execution module, validate data types before applying operations"
            )
        
        # Pattern 3: Correct output (Task 2 pattern) but parser suspected
        if agent_output == expected_output and suspected_module == 'parser':
            analysis['root_cause'] = 'False Positive: Parser working correctly'
            analysis['diagnosis'].append(
                "Output matches expected - parser correctly identified task as research type"
            )
            analysis['recommendations'].append(
                "Parser is functioning correctly for this task type"
            )
        
        return analysis


def validate_output(output: Any, task: ParsedTask, 
                   context: Optional[ExecutionContext] = None) -> ValidationReport:
    """Convenience function for validation"""
    validator = ValidationModule()
    return validator.validate(output, task, context)


if __name__ == "__main__":
    # Test validation with the three failed tasks
    from task_parser import parse_task
    
    print("="*70)
    print("DEBUGGING FAILED TASKS")
    print("="*70)
    
    # Task 1: Wrong values (logic error)
    print("\n" + "="*70)
    print("TASK 1: Filter and Transform Error")
    print("="*70)
    task1_text = "Write a Python function that takes a list of integers and returns a list of the squares of only the even numbers."
    task1 = parse_task(task1_text)
    task1.entities['example_list'] = [1, 2, 3, 4]  # Set input
    
    agent_output1 = [1, 4, 9, 16]  # Wrong: squares of ALL
    expected_output1 = [4, 16]     # Right: squares of EVEN only
    
    validator = ValidationModule()
    
    # Create mock context
    from execution_module import ExecutionContext
    context1 = ExecutionContext()
    context1.set('entities', task1.entities)
    
    report1 = validator.validate(agent_output1, task1, context1)
    print(f"\nValidation Result: {report1.summary}")
    print(f"Score: {report1.score}")
    print(f"\nIssues Found:")
    for issue in report1.issues:
        print(f"  [{issue.severity.upper()}] {issue.message}")
        print(f"    Expected: {issue.expected}")
        print(f"    Actual: {issue.actual}")
        print(f"    Suggestion: {issue.suggestion}")
    
    # Debug analysis
    debug1 = validator.debug_task_failure(
        task1, agent_output1, expected_output1, None, "reasoning engine"
    )
    print(f"\nRoot Cause: {debug1['root_cause']}")
    print(f"Diagnosis:")
    for d in debug1['diagnosis']:
        print(f"  - {d}")
    print(f"Recommendations:")
    for r in debug1['recommendations']:
        print(f"  - {r}")
    
    # Task 3: TypeError
    print("\n" + "="*70)
    print("TASK 3: Type Error - Element vs Collection Confusion")
    print("="*70)
    task3_text = "Given a list of words, return a new list with words reversed, sorted alphabetically, and capitalized."
    task3 = parse_task(task3_text)
    task3.entities['example_list'] = ['apple', 'banana', 'orange']
    
    agent_output3 = ['Apple', 'Banana', 'Orange']  # Wrong: not reversed
    expected_output3 = ['Ananab', 'Egnaro', 'Elppa']  # Right: reversed, sorted, capitalized
    error3 = "TypeError: 'int' object is not iterable"
    
    context3 = ExecutionContext()
    context3.set('entities', task3.entities)
    
    report3 = validator.validate(agent_output3, task3, context3)
    print(f"\nValidation Result: {report3.summary}")
    print(f"Score: {report3.score}")
    print(f"\nIssues Found:")
    for issue in report3.issues:
        print(f"  [{issue.severity.upper()}] {issue.message}")
        print(f"    Suggestion: {issue.suggestion}")
    
    debug3 = validator.debug_task_failure(
        task3, agent_output3, expected_output3, error3, "reasoning engine + executor"
    )
    print(f"\nRoot Cause: {debug3['root_cause']}")
    print(f"Diagnosis:")
    for d in debug3['diagnosis']:
        print(f"  - {d}")
    print(f"Recommendations:")
    for r in debug3['recommendations']:
        print(f"  - {r}")
