"""
Reasoning Engine Module for Autonomous GAIA Agent

This module generates execution plans with logical steps, validates reasoning,
and handles iterative refinement based on feedback.
"""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import json

from task_parser import ParsedTask, TaskType


class StepType(Enum):
    """Types of execution steps"""
    PARSE_INPUT = "parse_input"
    FILTER_DATA = "filter_data"
    TRANSFORM_DATA = "transform_data"
    COMPUTE = "compute"
    WEB_SEARCH = "web_search"
    CODE_EXEC = "code_exec"
    VALIDATE = "validate"
    FORMAT_OUTPUT = "format_output"


@dataclass
class ExecutionStep:
    """Represents a single step in the execution plan"""
    step_id: int
    step_type: StepType
    description: str
    operation: str              # Specific operation to perform
    inputs: List[str]           # What data this step needs
    outputs: List[str]          # What data this step produces
    depends_on: List[int]       # Step IDs that must complete first
    validation_checks: List[str]  # How to verify this step succeeded
    estimated_complexity: int   # 1-5 scale
    fallback_strategy: Optional[str] = None


@dataclass
class ExecutionPlan:
    """Complete execution plan for a task"""
    task: ParsedTask
    steps: List[ExecutionStep]
    total_complexity: int
    confidence: float           # 0.0-1.0 confidence in plan correctness
    potential_issues: List[str]  # Known risks/concerns
    success_criteria: List[str]  # How to know if task succeeded


class ReasoningEngine:
    """
    Generates execution plans from parsed tasks with logical validation.
    
    Key Design Principles:
    1. Decompose complex tasks into atomic steps
    2. Make dependencies explicit to avoid ordering errors
    3. Add validation checks at each step
    4. Identify potential failure points proactively
    5. Provide fallback strategies for uncertain steps
    
    Optimization Strategies:
    - Cache common patterns (e.g., "filter then transform")
    - Progressive refinement (start simple, add steps if needed)
    - Parallel execution where possible (independent steps)
    """
    
    def __init__(self):
        self.step_counter = 0
        # Cache of successful plans for similar tasks
        self.plan_cache: Dict[str, ExecutionPlan] = {}
    
    def generate_plan(self, task: ParsedTask) -> ExecutionPlan:
        """
        Generate an execution plan from a parsed task.
        
        Reasoning Flow:
        1. Identify the high-level strategy based on task type
        2. Break down into granular steps
        3. Validate logical dependencies
        4. Add checkpoints and validation
        5. Assess confidence and risks
        
        Args:
            task: Parsed task object
            
        Returns:
            Complete execution plan with steps and validation
        """
        self.step_counter = 0  # Reset for new plan
        
        # Step 1: Select strategy based on task type
        if task.task_type == TaskType.CODING:
            steps = self._plan_coding_task(task)
        elif task.task_type == TaskType.RESEARCH:
            steps = self._plan_research_task(task)
        elif task.task_type == TaskType.CALCULATION:
            steps = self._plan_calculation_task(task)
        elif task.task_type == TaskType.DATA_PROCESSING:
            steps = self._plan_data_processing_task(task)
        else:  # MULTI_STEP
            steps = self._plan_multi_step_task(task)
        
        # Step 2: Validate plan logic
        is_valid, issues = self._validate_plan_logic(steps)
        if not is_valid:
            # Attempt to fix issues
            steps = self._refine_plan(steps, issues)
        
        # Step 3: Add cross-cutting validation steps
        steps = self._add_validation_steps(steps, task)
        
        # Step 4: Compute confidence score
        confidence = self._compute_confidence(steps, task)
        
        # Step 5: Identify potential issues
        potential_issues = self._identify_risks(steps, task)
        
        # Step 6: Define success criteria
        success_criteria = self._define_success_criteria(task)
        
        # Calculate total complexity
        total_complexity = sum(step.estimated_complexity for step in steps)
        
        return ExecutionPlan(
            task=task,
            steps=steps,
            total_complexity=total_complexity,
            confidence=confidence,
            potential_issues=potential_issues,
            success_criteria=success_criteria
        )
    
    def _plan_coding_task(self, task: ParsedTask) -> List[ExecutionStep]:
        """
        Plan for coding tasks (write function/program).
        
        Standard pattern:
        1. Parse requirements into function signature
        2. Implement core logic
        3. Handle edge cases
        4. Test with examples
        
        Critical reasoning for coding tasks:
        - Must correctly interpret ALL constraints (this is where bugs often occur)
        - Must apply operations in correct order
        - Must handle edge cases (empty input, invalid types, etc.)
        """
        steps = []
        
        # Step 1: Design function signature
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.PARSE_INPUT,
            description="Design function signature from requirements",
            operation="extract_function_spec",
            inputs=["task_description"],
            outputs=["function_name", "parameters", "return_type"],
            depends_on=[],
            validation_checks=[
                "All parameters identified",
                "Return type matches task requirement"
            ],
            estimated_complexity=2
        ))
        
        # Step 2: Identify order of operations from constraints
        # CRITICAL: This is where Task 1 and Task 3 failed!
        # Need to ensure constraints are applied in correct sequence
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.PARSE_INPUT,
            description="Determine order of operations from constraints",
            operation="sequence_constraints",
            inputs=["constraints"],
            outputs=["operation_sequence"],
            depends_on=[steps[-1].step_id],
            validation_checks=[
                "All constraints accounted for",
                "Order produces correct output for example cases",
                "Constraints applied to correct data (e.g., filter BEFORE transform)"
            ],
            estimated_complexity=3,
            fallback_strategy="If ambiguous, apply in order mentioned in task"
        ))
        
        # Step 3: Implement core logic
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.CODE_EXEC,
            description="Write function implementation",
            operation="generate_code",
            inputs=["function_spec", "operation_sequence"],
            outputs=["function_code"],
            depends_on=[steps[-1].step_id],
            validation_checks=[
                "Syntax is valid",
                "All constraints implemented",
                "Edge cases handled (empty list, None, etc.)"
            ],
            estimated_complexity=3
        ))
        
        # Step 4: Test with provided examples (if any)
        if 'example_list' in task.entities:
            steps.append(ExecutionStep(
                step_id=self._next_step_id(),
                step_type=StepType.VALIDATE,
                description="Test function with example inputs",
                operation="execute_tests",
                inputs=["function_code", "example_inputs"],
                outputs=["test_results"],
                depends_on=[steps[-1].step_id],
                validation_checks=[
                    "Function executes without errors",
                    "Output type matches expected",
                    "Output values are reasonable"
                ],
                estimated_complexity=2
            ))
        
        return steps
    
    def _plan_research_task(self, task: ParsedTask) -> List[ExecutionStep]:
        """
        Plan for research tasks (lookup information).
        
        Standard pattern:
        1. Formulate search query
        2. Execute search
        3. Extract relevant information
        4. Format according to requirements
        """
        steps = []
        
        # Step 1: Formulate search query
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.PARSE_INPUT,
            description="Create search query from task requirements",
            operation="formulate_query",
            inputs=["task_description", "entities"],
            outputs=["search_query"],
            depends_on=[],
            validation_checks=[
                "Query includes key entities",
                "Query is specific enough"
            ],
            estimated_complexity=1
        ))
        
        # Step 2: Execute web search
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.WEB_SEARCH,
            description="Search for information",
            operation="web_search",
            inputs=["search_query"],
            outputs=["search_results"],
            depends_on=[steps[-1].step_id],
            validation_checks=[
                "Results returned",
                "Results are relevant"
            ],
            estimated_complexity=2,
            fallback_strategy="Try alternate query if no results"
        ))
        
        # Step 3: Extract answer
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.PARSE_INPUT,
            description="Extract specific answer from results",
            operation="extract_answer",
            inputs=["search_results", "task_requirements"],
            outputs=["raw_answer"],
            depends_on=[steps[-1].step_id],
            validation_checks=[
                "Answer is relevant",
                "Answer is factual"
            ],
            estimated_complexity=2
        ))
        
        # Step 4: Format output
        if any('format' in c for c in task.constraints):
            steps.append(ExecutionStep(
                step_id=self._next_step_id(),
                step_type=StepType.FORMAT_OUTPUT,
                description="Format answer per requirements",
                operation="format_answer",
                inputs=["raw_answer", "format_requirements"],
                outputs=["formatted_answer"],
                depends_on=[steps[-1].step_id],
                validation_checks=[
                    "Format matches requirement (e.g., one sentence)"
                ],
                estimated_complexity=1
            ))
        
        return steps
    
    def _plan_calculation_task(self, task: ParsedTask) -> List[ExecutionStep]:
        """Plan for pure calculation tasks."""
        steps = []
        
        # Step 1: Parse mathematical expression
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.PARSE_INPUT,
            description="Extract numbers and operations",
            operation="parse_math",
            inputs=["task_description"],
            outputs=["operands", "operators"],
            depends_on=[],
            validation_checks=["All numbers extracted"],
            estimated_complexity=1
        ))
        
        # Step 2: Execute calculation
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.COMPUTE,
            description="Perform calculation",
            operation="calculate",
            inputs=["operands", "operators"],
            outputs=["result"],
            depends_on=[steps[-1].step_id],
            validation_checks=["Result is numeric", "No division by zero"],
            estimated_complexity=1
        ))
        
        return steps
    
    def _plan_data_processing_task(self, task: ParsedTask) -> List[ExecutionStep]:
        """
        Plan for data processing tasks (transform lists/data).
        
        CRITICAL REASONING FOR TASK 3 TYPE ERRORS:
        - Must identify what data structure we're operating on
        - Must ensure each operation is compatible with current data type
        - Must apply transformations in correct order
        
        Common failure pattern:
        "reverse, sort, capitalize" on words:
        - WRONG: Reverse entire list, then sort list, then capitalize list
        - RIGHT: Reverse EACH word, then sort list, then capitalize EACH word
        """
        steps = []
        
        # Step 1: Identify input data structure
        # This prevents TypeError by ensuring we know what we're working with
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.PARSE_INPUT,
            description="Identify input data structure and type",
            operation="identify_data_structure",
            inputs=["task_description", "entities"],
            outputs=["input_type", "input_elements"],
            depends_on=[],
            validation_checks=[
                "Data type identified (list, dict, etc.)",
                "Element type identified (string, int, etc.)"
            ],
            estimated_complexity=2,
            fallback_strategy="Infer from example if provided"
        ))
        
        # Step 2: Decompose transformation constraints into atomic operations
        # CRITICAL: Identify WHAT each operation applies to
        steps.append(ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.PARSE_INPUT,
            description="Break down transformations and identify scope",
            operation="decompose_transformations",
            inputs=["constraints"],
            outputs=["transformation_chain"],
            depends_on=[steps[-1].step_id],
            validation_checks=[
                "Each transformation scope identified (element-wise vs collection)",
                "Transformations ordered correctly",
                "Data type compatibility verified for each step"
            ],
            estimated_complexity=3,
            fallback_strategy="Test with single element to determine scope"
        ))
        
        # Step 3: Apply element-wise transformations first
        # Reasoning: Operations like "reverse word" must happen before "sort list"
        element_transforms = [c for c in task.constraints 
                             if any(x in c for x in ['reverse', 'capitalize', 'uppercase', 'lowercase'])]
        
        if element_transforms:
            steps.append(ExecutionStep(
                step_id=self._next_step_id(),
                step_type=StepType.TRANSFORM_DATA,
                description="Apply element-wise transformations",
                operation="transform_elements",
                inputs=["input_data", "element_transforms"],
                outputs=["transformed_elements"],
                depends_on=[steps[-1].step_id],
                validation_checks=[
                    "Each element transformed",
                    "Type preserved or correctly changed",
                    "No errors on any element"
                ],
                estimated_complexity=2
            ))
        
        # Step 4: Apply collection-level operations (filter, sort)
        # Reasoning: These operate on the entire collection, not individual elements
        collection_ops = [c for c in task.constraints 
                         if any(x in c for x in ['filter', 'sort', 'unique'])]
        
        if collection_ops:
            steps.append(ExecutionStep(
                step_id=self._next_step_id(),
                step_type=StepType.FILTER_DATA,
                description="Apply collection-level operations",
                operation="process_collection",
                inputs=["transformed_elements" if element_transforms else "input_data", 
                       "collection_ops"],
                outputs=["processed_collection"],
                depends_on=[steps[-1].step_id],
                validation_checks=[
                    "Collection type correct (list, set, etc.)",
                    "Ordering correct if specified"
                ],
                estimated_complexity=2
            ))
        
        return steps
    
    def _plan_multi_step_task(self, task: ParsedTask) -> List[ExecutionStep]:
        """
        Plan for complex multi-step tasks.
        Combines elements from other task types.
        """
        # Analyze which sub-types are involved
        steps = []
        
        if 'web_search' in task.requires_tools:
            steps.extend(self._plan_research_task(task))
        
        if 'python_exec' in task.requires_tools:
            # Merge coding steps, adjusting dependencies
            coding_steps = self._plan_coding_task(task)
            base_id = steps[-1].step_id if steps else 0
            for step in coding_steps:
                step.step_id += base_id
                step.depends_on = [d + base_id for d in step.depends_on]
                steps.append(step)
        
        return steps
    
    def _validate_plan_logic(self, steps: List[ExecutionStep]) -> Tuple[bool, List[str]]:
        """
        Validate that the plan has sound logic.
        
        Checks:
        1. No circular dependencies
        2. All dependencies reference existing steps
        3. Inputs available when needed (from previous outputs)
        4. No orphaned steps (unreachable)
        
        Returns:
            (is_valid, list_of_issues)
        """
        issues = []
        
        # Check 1: Dependency references are valid
        step_ids = {step.step_id for step in steps}
        for step in steps:
            for dep in step.depends_on:
                if dep not in step_ids:
                    issues.append(f"Step {step.step_id} depends on non-existent step {dep}")
        
        # Check 2: Detect circular dependencies using topological sort
        if self._has_circular_dependency(steps):
            issues.append("Circular dependency detected in plan")
        
        # Check 3: Data flow validation
        available_data = {"task_description", "entities", "constraints"}
        for step in sorted(steps, key=lambda s: s.step_id):
            # Check if all inputs are available
            for input_name in step.inputs:
                if input_name not in available_data:
                    issues.append(
                        f"Step {step.step_id} requires '{input_name}' but it's not produced by any previous step"
                    )
            # Add this step's outputs to available data
            available_data.update(step.outputs)
        
        return len(issues) == 0, issues
    
    def _has_circular_dependency(self, steps: List[ExecutionStep]) -> bool:
        """Check for circular dependencies using DFS."""
        visited = set()
        rec_stack = set()
        
        def has_cycle(step_id, adj_list):
            visited.add(step_id)
            rec_stack.add(step_id)
            
            for neighbor in adj_list.get(step_id, []):
                if neighbor not in visited:
                    if has_cycle(neighbor, adj_list):
                        return True
                elif neighbor in rec_stack:
                    return True
            
            rec_stack.remove(step_id)
            return False
        
        # Build adjacency list (step -> steps that depend on it)
        adj_list = {}
        for step in steps:
            for dep in step.depends_on:
                if dep not in adj_list:
                    adj_list[dep] = []
                adj_list[dep].append(step.step_id)
        
        # Check each component
        for step in steps:
            if step.step_id not in visited:
                if has_cycle(step.step_id, adj_list):
                    return True
        
        return False
    
    def _refine_plan(self, steps: List[ExecutionStep], issues: List[str]) -> List[ExecutionStep]:
        """
        Attempt to fix issues in the plan.
        
        Simple fixes:
        - Reorder steps to resolve dependency issues
        - Add missing intermediate steps
        """
        # For now, just log issues
        # In production, would implement auto-fix logic
        print(f"WARNING: Plan has issues: {issues}")
        return steps
    
    def _add_validation_steps(self, steps: List[ExecutionStep], 
                            task: ParsedTask) -> List[ExecutionStep]:
        """
        Add validation checkpoints after critical steps.
        
        Reasoning: Early validation catches errors before they propagate.
        """
        # Add final validation step
        final_step = ExecutionStep(
            step_id=self._next_step_id(),
            step_type=StepType.VALIDATE,
            description="Validate final output",
            operation="validate_output",
            inputs=["final_output", "expected_output_type"],
            outputs=["validation_result"],
            depends_on=[steps[-1].step_id] if steps else [],
            validation_checks=[
                f"Output type is {task.expected_output_type}",
                "All constraints satisfied",
                "Output is non-empty"
            ],
            estimated_complexity=1
        )
        
        steps.append(final_step)
        return steps
    
    def _compute_confidence(self, steps: List[ExecutionStep], task: ParsedTask) -> float:
        """
        Compute confidence score for the plan.
        
        Factors:
        - Task complexity (lower = higher confidence)
        - Number of assumptions made
        - Presence of ambiguity in requirements
        - Test coverage
        """
        confidence = 1.0
        
        # Reduce confidence based on complexity
        confidence -= (task.complexity - 1) * 0.1
        
        # Reduce if there are fallback strategies (indicates uncertainty)
        fallback_count = sum(1 for step in steps if step.fallback_strategy)
        confidence -= fallback_count * 0.05
        
        # Reduce if output type is unknown
        if task.expected_output_type == 'unknown':
            confidence -= 0.15
        
        return max(0.0, min(1.0, confidence))
    
    def _identify_risks(self, steps: List[ExecutionStep], task: ParsedTask) -> List[str]:
        """Identify potential issues that could cause failure."""
        risks = []
        
        # Check for common failure patterns
        if task.task_type == TaskType.CODING:
            if len(task.constraints) > 2:
                risks.append("Multiple constraints increase risk of incorrect ordering")
        
        if task.task_type == TaskType.DATA_PROCESSING:
            if not any(step.step_type == StepType.PARSE_INPUT for step in steps):
                risks.append("Missing input type validation could cause TypeErrors")
        
        if 'example_list' in task.entities and task.expected_output_type == 'list':
            risks.append("Ensure example is for illustration, not the actual input data")
        
        return risks
    
    def _define_success_criteria(self, task: ParsedTask) -> List[str]:
        """Define how to know if task succeeded."""
        criteria = []
        
        # Type check
        if task.expected_output_type != 'unknown':
            criteria.append(f"Output is of type {task.expected_output_type}")
        
        # Constraint checks
        for constraint in task.constraints:
            criteria.append(f"Satisfies constraint: {constraint}")
        
        # No errors
        criteria.append("Executes without errors")
        
        return criteria
    
    def _next_step_id(self) -> int:
        """Generate next step ID."""
        self.step_counter += 1
        return self.step_counter


def generate_execution_plan(task: ParsedTask) -> ExecutionPlan:
    """Convenience function for generating a plan"""
    engine = ReasoningEngine()
    return engine.generate_plan(task)


if __name__ == "__main__":
    # Test with sample tasks
    from task_parser import parse_task
    
    test_tasks = [
        "Write a Python function that takes a list of integers and returns a list of the squares of only the even numbers.",
        "Given a list of words, return a new list with words reversed, sorted alphabetically, and capitalized."
    ]
    
    for i, task_text in enumerate(test_tasks, 1):
        print(f"\n{'='*70}")
        print(f"Task {i}: {task_text}")
        print('='*70)
        
        # Parse task
        parsed_task = parse_task(task_text)
        
        # Generate plan
        engine = ReasoningEngine()
        plan = engine.generate_plan(parsed_task)
        
        print(f"\nExecution Plan ({len(plan.steps)} steps):")
        print(f"Confidence: {plan.confidence:.2f}")
        print(f"Total Complexity: {plan.total_complexity}")
        
        print(f"\nSteps:")
        for step in plan.steps:
            print(f"\n  Step {step.step_id}: {step.description}")
            print(f"    Type: {step.step_type.value}")
            print(f"    Operation: {step.operation}")
            print(f"    Inputs: {step.inputs}")
            print(f"    Outputs: {step.outputs}")
            print(f"    Depends on: {step.depends_on}")
            print(f"    Validation: {step.validation_checks}")
            if step.fallback_strategy:
                print(f"    Fallback: {step.fallback_strategy}")
        
        print(f"\nPotential Issues: {plan.potential_issues}")
        print(f"\nSuccess Criteria: {plan.success_criteria}")
