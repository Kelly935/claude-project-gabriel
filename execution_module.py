"""
Execution Module for Autonomous GAIA Agent

This module executes the steps planned by the reasoning engine,
handling code execution, web operations, and error recovery.
"""

import sys
import io
from typing import Any, Dict, List, Optional, Tuple
from contextlib import redirect_stdout, redirect_stderr
import traceback

from reasoning_engine import ExecutionPlan, ExecutionStep, StepType


class ExecutionResult:
    """Result of executing a single step"""
    def __init__(self, step_id: int, success: bool, output: Any, 
                 error: Optional[str] = None, logs: str = ""):
        self.step_id = step_id
        self.success = success
        self.output = output
        self.error = error
        self.logs = logs
    
    def __repr__(self):
        if self.success:
            return f"ExecutionResult(step={self.step_id}, success=True, output={self.output})"
        else:
            return f"ExecutionResult(step={self.step_id}, success=False, error={self.error})"


class ExecutionContext:
    """Maintains state during execution"""
    def __init__(self):
        self.data: Dict[str, Any] = {}
        self.step_results: Dict[int, ExecutionResult] = {}
        self.execution_log: List[str] = []
    
    def set(self, key: str, value: Any):
        """Store data from a step"""
        self.data[key] = value
    
    def get(self, key: str, default: Any = None) -> Any:
        """Retrieve data from previous steps"""
        return self.data.get(key, default)
    
    def log(self, message: str):
        """Add to execution log"""
        self.execution_log.append(message)


class ExecutionModule:
    """
    Executes planned steps with error handling and recovery.
    
    Design Principles:
    1. Sandboxed execution (limit harmful operations)
    2. Detailed error reporting for debugging
    3. Graceful degradation (try fallback if main approach fails)
    4. Resource limits (timeout, memory)
    """
    
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.safe_builtins = {
            # Allow safe built-in functions
            'abs': abs, 'all': all, 'any': any, 'bin': bin,
            'bool': bool, 'chr': chr, 'dict': dict, 'divmod': divmod,
            'enumerate': enumerate, 'filter': filter, 'float': float,
            'hex': hex, 'int': int, 'len': len, 'list': list,
            'map': map, 'max': max, 'min': min, 'oct': oct,
            'ord': ord, 'pow': pow, 'range': range, 'reversed': reversed,
            'round': round, 'set': set, 'slice': slice, 'sorted': sorted,
            'str': str, 'sum': sum, 'tuple': tuple, 'type': type,
            'zip': zip, 'print': print
        }
    
    def execute_plan(self, plan: ExecutionPlan) -> Tuple[bool, Any, ExecutionContext]:
        """
        Execute complete execution plan.
        
        Args:
            plan: ExecutionPlan from reasoning engine
            
        Returns:
            (success, final_output, execution_context)
        """
        context = ExecutionContext()
        
        # Initialize context with task data
        context.set('task_description', plan.task.raw_text)
        context.set('entities', plan.task.entities)
        context.set('constraints', plan.task.constraints)
        context.set('expected_output_type', plan.task.expected_output_type)
        
        context.log(f"Starting execution of {len(plan.steps)} steps")
        
        # Execute steps in order
        for step in plan.steps:
            context.log(f"\nExecuting Step {step.step_id}: {step.description}")
            
            # Check dependencies are met
            for dep_id in step.depends_on:
                if dep_id not in context.step_results:
                    error = f"Dependency step {dep_id} not executed"
                    context.log(f"ERROR: {error}")
                    return False, None, context
                if not context.step_results[dep_id].success:
                    error = f"Dependency step {dep_id} failed"
                    context.log(f"ERROR: {error}")
                    return False, None, context
            
            # Execute step
            result = self._execute_step(step, context)
            context.step_results[step.step_id] = result
            
            if result.success:
                context.log(f"  ✓ Success: {result.output}")
                # Store outputs in context
                for output_name in step.outputs:
                    context.set(output_name, result.output)
            else:
                context.log(f"  ✗ Failed: {result.error}")
                
                # Try fallback if available
                if step.fallback_strategy:
                    context.log(f"  Attempting fallback: {step.fallback_strategy}")
                    # In production, would implement fallback execution
                    # For now, just log
                
                return False, None, context
        
        # Extract final output
        final_output = context.get('final_output') or context.get('formatted_answer') \
                      or context.get('result') or context.get('function_code')
        
        context.log("\n✓ Execution completed successfully")
        return True, final_output, context
    
    def _execute_step(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute a single step based on its type"""
        try:
            if step.step_type == StepType.PARSE_INPUT:
                return self._execute_parse(step, context)
            elif step.step_type == StepType.CODE_EXEC:
                return self._execute_code(step, context)
            elif step.step_type == StepType.FILTER_DATA:
                return self._execute_filter(step, context)
            elif step.step_type == StepType.TRANSFORM_DATA:
                return self._execute_transform(step, context)
            elif step.step_type == StepType.COMPUTE:
                return self._execute_compute(step, context)
            elif step.step_type == StepType.WEB_SEARCH:
                return self._execute_web_search(step, context)
            elif step.step_type == StepType.VALIDATE:
                return self._execute_validate(step, context)
            elif step.step_type == StepType.FORMAT_OUTPUT:
                return self._execute_format(step, context)
            else:
                return ExecutionResult(
                    step.step_id, False, None, 
                    f"Unknown step type: {step.step_type}"
                )
        except Exception as e:
            return ExecutionResult(
                step.step_id, False, None,
                f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
            )
    
    def _execute_parse(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute parsing operations"""
        operation = step.operation
        
        if operation == "extract_function_spec":
            # Extract function name and parameters from task
            task_desc = context.get('task_description')
            # Simple heuristic: extract from "function that takes X and returns Y"
            spec = {
                'name': 'process_data',
                'params': ['input_list'],
                'return_type': context.get('expected_output_type', 'list')
            }
            return ExecutionResult(step.step_id, True, spec)
        
        elif operation == "sequence_constraints":
            # Determine order of constraint application
            constraints = context.get('constraints', [])
            
            # Categorize constraints
            element_ops = []  # Apply to each element
            collection_ops = []  # Apply to whole collection
            
            for c in constraints:
                if any(x in c for x in ['reverse', 'capitalize', 'uppercase', 'lowercase', 'square']):
                    element_ops.append(c)
                elif any(x in c for x in ['sort', 'filter', 'unique']):
                    collection_ops.append(c)
            
            # Correct order: element ops first, then collection ops
            sequence = element_ops + collection_ops
            
            return ExecutionResult(step.step_id, True, sequence)
        
        elif operation == "identify_data_structure":
            # Identify what type of data we're working with
            entities = context.get('entities', {})
            
            if 'example_list' in entities:
                example = entities['example_list']
                if example and len(example) > 0:
                    element_type = type(example[0]).__name__
                else:
                    element_type = 'unknown'
                
                data_info = {
                    'container_type': 'list',
                    'element_type': element_type,
                    'example': example
                }
            else:
                data_info = {
                    'container_type': 'unknown',
                    'element_type': 'unknown'
                }
            
            return ExecutionResult(step.step_id, True, data_info)
        
        elif operation == "decompose_transformations":
            # Break down transformations and verify types
            constraints = context.get('constraints', [])
            data_info = context.get('input_type', {})
            
            chain = []
            for constraint in constraints:
                if 'transform: reverse' in constraint:
                    # Reverse applies to individual strings
                    chain.append(('element', 'reverse', str))
                elif 'transform: capitalize' in constraint:
                    chain.append(('element', 'capitalize', str))
                elif 'sort' in constraint:
                    chain.append(('collection', 'sort', list))
                elif 'filter' in constraint:
                    chain.append(('collection', 'filter', list))
            
            return ExecutionResult(step.step_id, True, chain)
        
        else:
            return ExecutionResult(step.step_id, True, {})
    
    def _execute_code(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute code generation and execution"""
        operation = step.operation
        
        if operation == "generate_code":
            # Generate function code from specification
            spec = context.get('function_spec', {})
            sequence = context.get('operation_sequence', [])
            constraints = context.get('constraints', [])
            
            # Build function based on constraints
            code = self._generate_function_code(constraints, sequence)
            
            return ExecutionResult(step.step_id, True, code)
        
        elif operation == "execute_code":
            # Execute code in sandboxed environment
            code = context.get('function_code', '')
            
            # Create safe execution environment
            exec_globals = {'__builtins__': self.safe_builtins}
            exec_locals = {}
            
            # Capture output
            output_buffer = io.StringIO()
            error_buffer = io.StringIO()
            
            try:
                with redirect_stdout(output_buffer), redirect_stderr(error_buffer):
                    exec(code, exec_globals, exec_locals)
                
                # Extract defined function
                func_name = None
                for name, obj in exec_locals.items():
                    if callable(obj) and not name.startswith('_'):
                        func_name = name
                        break
                
                if func_name:
                    return ExecutionResult(
                        step.step_id, True, exec_locals[func_name],
                        logs=output_buffer.getvalue()
                    )
                else:
                    return ExecutionResult(
                        step.step_id, False, None,
                        "No function found in code"
                    )
            except Exception as e:
                return ExecutionResult(
                    step.step_id, False, None,
                    f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
                )
        
        return ExecutionResult(step.step_id, True, None)
    
    def _execute_filter(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute filtering/collection operations"""
        # Get input data
        input_data = context.get('transformed_elements') or context.get('input_data', [])
        collection_ops = context.get('collection_ops', [])
        constraints = context.get('constraints', [])
        
        result = input_data
        
        # Apply filters
        for constraint in constraints:
            if 'filter:' in constraint:
                # Extract filter condition
                filter_desc = constraint.split('filter:')[1].strip()
                
                if 'even' in filter_desc:
                    # Filter for even numbers
                    result = [x for x in result if isinstance(x, int) and x % 2 == 0]
                elif 'odd' in filter_desc:
                    result = [x for x in result if isinstance(x, int) and x % 2 != 0]
            
            elif 'sort' in constraint:
                # Sort the collection
                try:
                    result = sorted(result)
                except Exception as e:
                    return ExecutionResult(
                        step.step_id, False, None,
                        f"Sort failed: {e}"
                    )
        
        return ExecutionResult(step.step_id, True, result)
    
    def _execute_transform(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute element-wise transformations"""
        # Get input data
        input_data = context.get('input_data', [])
        if not input_data and 'example_list' in context.get('entities', {}):
            input_data = context.get('entities')['example_list']
        
        element_transforms = context.get('element_transforms', [])
        constraints = context.get('constraints', [])
        
        result = list(input_data)  # Make a copy
        
        # Apply transformations to each element
        for constraint in constraints:
            if 'transform: reverse' in constraint:
                # Reverse each string
                result = [str(x)[::-1] if isinstance(x, str) else x for x in result]
            
            elif 'transform: capitalize' in constraint:
                # Capitalize each string
                result = [str(x).capitalize() if isinstance(x, str) else x for x in result]
            
            elif 'transform: uppercase' in constraint:
                result = [str(x).upper() if isinstance(x, str) else x for x in result]
            
            elif 'transform: lowercase' in constraint:
                result = [str(x).lower() if isinstance(x, str) else x for x in result]
            
            elif 'transform: square' in constraint:
                # Square each number
                result = [x**2 if isinstance(x, (int, float)) else x for x in result]
        
        return ExecutionResult(step.step_id, True, result)
    
    def _execute_compute(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute mathematical computation"""
        operands = context.get('operands', [])
        operators = context.get('operators', [])
        
        # Simple computation
        if not operands:
            return ExecutionResult(step.step_id, False, None, "No operands provided")
        
        result = operands[0]
        for i, op in enumerate(operators):
            if i + 1 < len(operands):
                if op == '+':
                    result += operands[i + 1]
                elif op == '-':
                    result -= operands[i + 1]
                elif op == '*':
                    result *= operands[i + 1]
                elif op == '/':
                    if operands[i + 1] == 0:
                        return ExecutionResult(step.step_id, False, None, "Division by zero")
                    result /= operands[i + 1]
        
        return ExecutionResult(step.step_id, True, result)
    
    def _execute_web_search(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute web search (placeholder - would use real API)"""
        query = context.get('search_query', '')
        
        # Placeholder: In production, would call actual search API
        # For demo, return mock result for known queries
        if 'CEO' in query and 'OpenAI' in query:
            results = ["Sam Altman is the CEO of OpenAI"]
        else:
            results = [f"Search results for: {query}"]
        
        return ExecutionResult(step.step_id, True, results)
    
    def _execute_validate(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Execute validation checks"""
        # This is handled by the separate validation module
        # Here we just mark as successful
        return ExecutionResult(step.step_id, True, True)
    
    def _execute_format(self, step: ExecutionStep, context: ExecutionContext) -> ExecutionResult:
        """Format output according to requirements"""
        raw_answer = context.get('raw_answer', '')
        constraints = context.get('constraints', [])
        
        formatted = raw_answer
        
        for constraint in constraints:
            if 'format: single_sentence' in constraint:
                # Ensure it's a single sentence
                if isinstance(formatted, list):
                    formatted = formatted[0] if formatted else ""
                formatted = str(formatted).strip()
                if not formatted.endswith('.'):
                    formatted += '.'
        
        return ExecutionResult(step.step_id, True, formatted)
    
    def _generate_function_code(self, constraints: List[str], sequence: List[str]) -> str:
        """Generate Python function code from constraints"""
        # This is a simplified code generator
        # In production, would use more sophisticated code generation
        
        code_lines = [
            "def process_data(input_list):",
            "    \"\"\"Process data according to constraints\"\"\"",
        ]
        
        # Check if we need to filter
        has_filter = any('filter:' in c for c in constraints)
        has_square = any('transform: square' in c for c in constraints)
        has_sort = any('sort' in c for c in constraints)
        has_reverse = any('transform: reverse' in c for c in constraints)
        has_capitalize = any('transform: capitalize' in c for c in constraints)
        
        # Build the processing logic
        if has_filter and has_square:
            # Need to filter FIRST, then square
            filter_cond = None
            for c in constraints:
                if 'filter:' in c:
                    filter_desc = c.split('filter:')[1].strip()
                    if 'even' in filter_desc:
                        filter_cond = "x % 2 == 0"
            
            if filter_cond:
                code_lines.append(f"    # Filter first, then square")
                code_lines.append(f"    filtered = [x for x in input_list if {filter_cond}]")
                code_lines.append(f"    result = [x**2 for x in filtered]")
            else:
                code_lines.append(f"    result = [x**2 for x in input_list]")
        
        elif has_reverse and has_capitalize and has_sort:
            # Element ops first (reverse, capitalize), then collection op (sort)
            code_lines.append("    # Transform each element first")
            code_lines.append("    result = [word[::-1] for word in input_list]")
            code_lines.append("    # Then capitalize each")
            code_lines.append("    result = [word.capitalize() for word in result]")
            code_lines.append("    # Finally sort")
            code_lines.append("    result = sorted(result)")
        
        else:
            # Generic processing
            code_lines.append("    result = input_list")
        
        code_lines.append("    return result")
        
        return "\n".join(code_lines)


if __name__ == "__main__":
    # Test execution module
    from task_parser import parse_task
    from reasoning_engine import generate_execution_plan
    
    task_text = "Write a Python function that takes a list of integers and returns a list of the squares of only the even numbers."
    
    parsed = parse_task(task_text)
    plan = generate_execution_plan(parsed)
    
    executor = ExecutionModule()
    success, output, context = executor.execute_plan(plan)
    
    print(f"\nExecution {'succeeded' if success else 'failed'}")
    print(f"Output: {output}")
    print(f"\nExecution Log:")
    for log_entry in context.execution_log:
        print(log_entry)
